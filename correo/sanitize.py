"""Saneamiento de HTML para leer correo entrante y enviar correo saliente."""

from __future__ import annotations

import html as html_lib
import re
from html.parser import HTMLParser

import nh3

INCOMING_TAGS = {
    "p", "br", "div", "span", "a", "strong", "b", "em", "i", "u", "s",
    "ul", "ol", "li", "h1", "h2", "h3", "h4", "blockquote", "pre", "code",
    "img", "table", "thead", "tbody", "tfoot", "tr", "td", "th", "hr",
    "small", "sup", "sub", "figure", "figcaption", "center", "dl", "dt", "dd",
}

INCOMING_ATTRIBUTES = {
    "*": {"style", "dir", "lang"},
    "a": {"href", "title"},
    "img": {"src", "alt", "width", "height", "border"},
    "table": {
        "border", "cellpadding", "cellspacing", "width", "height", "bgcolor",
        "align", "role",
    },
    "thead": {"align", "valign"},
    "tbody": {"align", "valign"},
    "tfoot": {"align", "valign"},
    "tr": {"align", "valign", "bgcolor", "height"},
    "td": {
        "colspan", "rowspan", "align", "valign", "width", "height", "bgcolor",
    },
    "th": {
        "colspan", "rowspan", "align", "valign", "width", "height", "bgcolor",
    },
    "div": {"align"},
    "p": {"align"},
    "hr": {"width", "align"},
}

# Propiedades CSS inline permitidas en correo entrante. nh3 elimina cualquier
# propiedad fuera de esta lista (position, z-index, background-image/url, etc.).
INCOMING_STYLE_PROPS = {
    "color",
    "background-color",
    "font-family",
    "font-size",
    "font-weight",
    "font-style",
    "text-decoration",
    "text-transform",
    "text-align",
    "line-height",
    "letter-spacing",
    "white-space",
    "word-break",
    "overflow-wrap",
    "vertical-align",
    "display",
    "width",
    "min-width",
    "max-width",
    "height",
    "min-height",
    "max-height",
    "margin",
    "margin-top",
    "margin-right",
    "margin-bottom",
    "margin-left",
    "padding",
    "padding-top",
    "padding-right",
    "padding-bottom",
    "padding-left",
    "border",
    "border-top",
    "border-right",
    "border-bottom",
    "border-left",
    "border-color",
    "border-width",
    "border-style",
    "border-radius",
    "border-collapse",
    "border-spacing",
    "table-layout",
    "list-style-type",
    "box-sizing",
}

OUTGOING_TAGS = {
    "p", "br", "h1", "h2", "h3", "h4", "strong", "b", "em", "i", "u", "s",
    "strike", "ul", "ol", "li", "blockquote", "pre", "code", "hr", "a",
    "span", "div",
}

OUTGOING_STYLE_PROPS = {
    "color",
    "background-color",
    "font-family",
    "font-size",
    "font-weight",
    "font-style",
    "text-decoration",
    "text-align",
    "line-height",
    "display",
    "padding",
    "border-radius",
    "margin-left",
    "margin-right",
    "letter-spacing",
}

OUTGOING_ATTRIBUTES = {
    "a": {"href", "style", "target"},
    "span": {"style"},
    "p": {"style"},
    "h1": {"style"},
    "h2": {"style"},
    "h3": {"style"},
    "h4": {"style"},
    "div": {"style"},
    "li": {"style"},
    "blockquote": {"style"},
    "code": {"style"},
    "pre": {"style"},
}

_IMG_TAG_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
_SRC_RE = re.compile(r"""\bsrc=(["'])(.*?)\1""", re.IGNORECASE)
_URL_RE = re.compile(r"(https?://[^\s<]+|mailto:[^\s<]+)")


def sanitize_incoming_html(raw_html: str) -> str:
    """Limpia HTML de un remitente y bloquea imágenes remotas por defecto."""
    if not raw_html:
        return ""
    cleaned = nh3.clean(
        raw_html,
        tags=INCOMING_TAGS,
        clean_content_tags={
            "script", "style", "iframe", "object", "embed", "form", "input",
            "button", "textarea", "select", "video", "audio", "svg", "math",
            "link", "meta", "noscript", "template",
        },
        attributes=INCOMING_ATTRIBUTES,
        filter_style_properties=INCOMING_STYLE_PROPS,
        url_schemes={"http", "https", "mailto", "tel"},
        link_rel="noopener noreferrer nofollow",
        set_tag_attribute_values={"a": {"target": "_blank"}},
    )

    def _block_remote(match):
        tag = match.group(0)
        src_match = _SRC_RE.search(tag)
        if not src_match:
            return tag
        src = src_match.group(2)
        if src.lower().startswith(("http://", "https://")):
            without = _SRC_RE.sub("", tag, count=1)
            return without.replace(
                "<img", f'<img data-remote-src="{src}"', 1
            )
        if src.lower().startswith("data:image/"):
            return tag
        return _SRC_RE.sub('alt=""', tag, count=1)

    return _IMG_TAG_RE.sub(_block_remote, cleaned)


def _plain_to_html(text: str) -> str:
    escaped = html_lib.escape(text or "")
    paragraphs = [
        block.strip() for block in re.split(r"\n\s*\n", escaped) if block.strip()
    ]
    rendered = []
    for block in paragraphs:
        linked = _URL_RE.sub(
            lambda m: f'<a href="{m.group(1)}" target="_blank" rel="noopener noreferrer nofollow">{m.group(1)}</a>',
            block.replace("\n", "<br>"),
        )
        rendered.append(f"<p>{linked}</p>")
    return "".join(rendered)


def incoming_body_to_html(html_body: str, text_body: str = "") -> str:
    cleaned = sanitize_incoming_html(html_body or "")
    if cleaned.strip():
        return cleaned
    return _plain_to_html(text_body or "")


class _TextExtractor(HTMLParser):
    BLOCKS = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "blockquote", "pre", "hr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCKS:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("- ")
        if tag == "img":
            alt = dict(attrs).get("alt")
            if alt:
                self.parts.append(f"[{alt}]")

    def handle_endtag(self, tag):
        if tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def html_to_text(html: str) -> str:
    parser = _TextExtractor()
    try:
        parser.feed(html or "")
        parser.close()
    except Exception:  # noqa: BLE001
        return re.sub(r"<[^>]+>", " ", html or "")
    text = "".join(parser.parts)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    out = []
    blank = False
    for line in lines:
        if not line:
            if not blank and out:
                out.append("")
            blank = True
        else:
            out.append(line)
            blank = False
    return "\n".join(out).strip()


def sanitize_outgoing_html(raw_html: str) -> str:
    """Devuelve HTML seguro y con estilos inline permitidos para enviar."""
    if not raw_html or not raw_html.strip():
        return ""
    cleaned = nh3.clean(
        raw_html,
        tags=OUTGOING_TAGS,
        clean_content_tags={"script", "style", "iframe", "object", "embed", "form"},
        attributes=OUTGOING_ATTRIBUTES,
        attribute_filter=_outgoing_attr_filter,
        filter_style_properties=OUTGOING_STYLE_PROPS,
        url_schemes={"http", "https", "mailto", "tel"},
        link_rel="noopener noreferrer nofollow",
    )
    if not cleaned.strip():
        return ""
    return (
        '<div style="font-family:Arial,Helvetica,sans-serif;font-size:15px;'
        'line-height:1.55;color:#1f1f1f;">' + cleaned + "</div>"
    )


def _outgoing_attr_filter(tag, attr, value):
    if tag == "a" and attr == "href":
        value = (value or "").strip()
        if value and not re.match(r"^(https?://|mailto:|tel:)", value, re.I):
            return None
        return value
    return value


def outgoing_text(text: str, html: str) -> str:
    manual = (text or "").strip()
    if manual:
        return manual
    return html_to_text(html or "")
