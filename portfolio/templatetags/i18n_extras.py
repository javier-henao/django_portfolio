from django import template
from django.urls import translate_url
from django.utils.html import escape
from django.utils.safestring import mark_safe
from django.utils.translation import get_language

register = template.Library()


@register.filter
def role_lines(value):
    """Parte un cargo con «|» en dos líneas centradas (para el pie del retrato)."""
    return mark_safe(escape(str(value)).replace(" | ", "<br>"))


@register.filter
def localized(obj, field):
    """Devuelve el campo en el idioma activo; si falta o está vacío, el español."""
    if obj is None:
        return ""
    lang = (get_language() or "es").split("-")[0]
    if lang != "es":
        value = getattr(obj, f"{field}_{lang}", "")
        if value:
            return value
    return getattr(obj, field, "")


@register.simple_tag(takes_context=True)
def language_url(context, lang_code):
    """URL de la página actual en otro idioma."""
    request = context.get("request")
    if request is None:
        return "/"
    return translate_url(request.get_full_path(), lang_code)


@register.simple_tag(takes_context=True)
def language_absolute_url(context, lang_code):
    """URL absoluta de la página actual en otro idioma (para hreflang)."""
    request = context.get("request")
    if request is None:
        return "/"
    return request.build_absolute_uri(translate_url(request.get_full_path(), lang_code))
