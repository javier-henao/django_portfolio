"""Análisis determinista y seguro de archivos (sin IA ni ejecución de contenido)."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import mimetypes
import os
import re
import zipfile
from datetime import date, datetime
from pathlib import Path

import puremagic
from django.conf import settings
from django.utils import timezone

from .mime import safe_join

EXTENSIONES_PELIGROSAS = {
    "exe", "bat", "cmd", "com", "scr", "pif", "vbs", "vbe", "js", "jse",
    "jar", "msi", "ps1", "psm1", "hta", "lnk", "reg", "dll", "sh", "bash",
    "cpl", "inf", "wsf", "wsh", "gadget", "application", "app",
}
EXTENSIONES_MACRO = {"docm", "xlsm", "pptm", "dotm", "xlam", "ppam"}
MAX_TEXTO = 15000
MAX_PREVIA_TEXTO = 4000
MAX_PAGINAS_PDF = 40


def tamano_legible(num_bytes: int) -> str:
    value = float(num_bytes or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def _extension(filename: str) -> str:
    return os.path.splitext(filename or "")[1].lower().lstrip(".")


def _detectar_tipo(data: bytes, filename: str, content_type: str) -> tuple[str, str]:
    mime = ""
    try:
        mime = puremagic.from_string(data, mime=True) or ""
    except Exception:  # noqa: BLE001
        mime = ""
    if not mime and data:
        sample = data[:2048]
        if b"\x00" not in sample:
            try:
                sample.decode("utf-8")
                mime = "text/plain"
            except UnicodeDecodeError:
                pass
    if not mime:
        mime = mimetypes.guess_type(filename or "")[0] or content_type or ""
    mime = (mime or "").split(";")[0].strip().lower()
    ext = _extension(filename)
    guessed = mimetypes.guess_type(filename or "")[0] or ""
    ooxml = {
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    }
    if ext in ooxml and mime in {"application/zip", "application/x-zip-compressed", *ooxml.values()}:
        mime = ooxml[ext]
    if ext == "zip" and mime in set(ooxml.values()):
        mime = "application/zip"
    return mime or "application/octet-stream", (guessed.split(";")[0] or "")


def _base(data: bytes, filename: str, content_type: str) -> dict:
    mime, guessed = _detectar_tipo(data, filename, content_type)
    ext = _extension(filename)
    coincide = True
    if guessed and mime and guessed != mime:
        coincide = False
    texto_conocido = {"txt", "md", "csv", "ics", "json", "log", "xml", "yaml", "yml"}
    if mime == "text/plain" and ext in texto_conocido:
        coincide = True
    return {
        "archivo": filename or "archivo",
        "tamano": len(data),
        "tamano_legible": tamano_legible(len(data)),
        "sha256": hashlib.sha256(data).hexdigest(),
        "tipo_detectado": mime,
        "tipo_extension": guessed or content_type or "",
        "extension": ext,
        "coincide_tipo": coincide,
        "categoria": "desconocido",
        "resumen": "",
        "metadatos": {},
        "vista_previa": {"tipo": "ninguna"},
        "texto": "",
        "texto_truncado": False,
        "avisos": [],
        "eventos_ics": [],
    }


def _recortar_texto(result, text: str):
    text = text or ""
    result["texto_truncado"] = len(text) > MAX_TEXTO
    result["texto"] = text[:MAX_TEXTO]
    return result


def _analizar_pdf(data: bytes, result: dict):
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        result["resumen"] = "No se pudo leer el PDF."
        result["avisos"].append(
            {"nivel": "medio", "mensaje": f"PDF ilegible o dañado ({type(exc).__name__})."}
        )
        return result
    result["categoria"] = "documento"
    if getattr(reader, "is_encrypted", False):
        result["metadatos"] = {"cifrado": True}
        result["resumen"] = "PDF cifrado o protegido con contraseña."
        result["avisos"].append(
            {"nivel": "alto", "mensaje": "PDF protegido/cifrado: no se extrajo el texto."}
        )
        return result
    pages = list(getattr(reader, "pages", []) or [])
    result["metadatos"] = {"paginas": len(pages)}
    try:
        info = reader.metadata or {}
        for key, label in (("/Title", "titulo"), ("/Author", "autor"), ("/Producer", "productor")):
            value = info.get(key)
            if value:
                result["metadatos"][label] = str(value)[:200]
    except Exception:  # noqa: BLE001
        pass
    texts = []
    for page in pages[:MAX_PAGINAS_PDF]:
        try:
            texts.append(page.extract_text() or "")
        except Exception:  # noqa: BLE001
            continue
    text = "\n\n".join(t for t in texts if t.strip())
    _recortar_texto(result, text)
    result["resumen"] = (
        f"PDF de {len(pages)} página{'s' if len(pages) != 1 else ''}"
        + (f" · {len(text)} caracteres extraídos" if text else " · sin texto extraíble")
    )
    result["vista_previa"] = {
        "tipo": "texto",
        "contenido": result["texto"][:MAX_PREVIA_TEXTO],
    }
    if not text.strip():
        result["avisos"].append(
            {
                "nivel": "bajo",
                "mensaje": "El PDF no contiene texto extraíble (puede ser escaneado; OCR no disponible).",
            }
        )
    if len(pages) > MAX_PAGINAS_PDF:
        result["avisos"].append(
            {"nivel": "bajo", "mensaje": f"Solo se extrajeron las primeras {MAX_PAGINAS_PDF} páginas."}
        )
    return result


def _analizar_docx(data: bytes, result: dict):
    from docx import Document

    doc = Document(io.BytesIO(data))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    tables_text = []
    for table in doc.tables:
        for row in table.rows:
            tables_text.append(" | ".join(cell.text.strip() for cell in row.cells))
    text = "\n".join(paragraphs + tables_text)
    result["categoria"] = "documento"
    result["metadatos"] = {
        "parrafos": len(paragraphs),
        "tablas": len(doc.tables),
        "secciones": len(doc.sections),
    }
    _recortar_texto(result, text)
    result["resumen"] = f"DOCX con {len(paragraphs)} párrafos y {len(doc.tables)} tablas."
    result["vista_previa"] = {"tipo": "texto", "contenido": result["texto"][:MAX_PREVIA_TEXTO]}
    return result


def _analizar_xlsx(data: bytes, result: dict):
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        names = list(wb.sheetnames)
        preview_rows = []
        text_rows = []
        for name in names[:8]:
            ws = wb[name]
            for idx, row in enumerate(ws.iter_rows(values_only=True)):
                if idx >= 30:
                    break
                cells = ["" if v is None else str(v) for v in row[:12]]
                if any(c.strip() for c in cells):
                    text_rows.append(f"[{name}] " + " | ".join(cells))
                    if len(preview_rows) < 15:
                        preview_rows.append(cells[:8])
        result["categoria"] = "hoja de cálculo"
        result["metadatos"] = {"hojas": names, "total_hojas": len(names)}
        _recortar_texto(result, "\n".join(text_rows))
        result["resumen"] = (
            f"Libro XLSX con {len(names)} hoja{'s' if len(names) != 1 else ''}: "
            + ", ".join(names[:5])
        )
        result["vista_previa"] = {"tipo": "tabla", "filas": preview_rows}
    finally:
        wb.close()
    return result


def _analizar_pptx(data: bytes, result: dict):
    from pptx import Presentation

    prs = Presentation(io.BytesIO(data))
    slides_text = []
    for i, slide in enumerate(prs.slides, start=1):
        parts = []
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False) and shape.text.strip():
                parts.append(shape.text.strip())
        if parts:
            slides_text.append(f"Diapositiva {i}: " + " ".join(parts))
    text = "\n".join(slides_text)
    result["categoria"] = "presentación"
    result["metadatos"] = {"diapositivas": len(prs.slides)}
    _recortar_texto(result, text)
    result["resumen"] = f"Presentación PPTX con {len(prs.slides)} diapositivas."
    result["vista_previa"] = {"tipo": "texto", "contenido": result["texto"][:MAX_PREVIA_TEXTO]}
    return result


def _analizar_csv(data: bytes, result: dict):
    decoded = data.decode("utf-8-sig", errors="replace")
    sample = decoded[:20000]
    delimiter = ","
    try:
        delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except Exception:  # noqa: BLE001
        delimiter = ";" if sample.count(";") > sample.count(",") else ","
    rows = []
    total = 0
    for row in csv.reader(io.StringIO(decoded), delimiter=delimiter):
        total += 1
        if len(rows) < 20:
            rows.append(row[:10])
        if total > 5000:
            break
    result["categoria"] = "texto tabular"
    result["metadatos"] = {"filas": total, "columnas": max((len(r) for r in rows), default=0), "delimitador": delimiter}
    _recortar_texto(result, "\n".join(" | ".join(r) for r in rows))
    result["resumen"] = (
        f"CSV con {total}{'+' if total > 5000 else ''} filas y "
        f"{result['metadatos']['columnas']} columnas."
    )
    result["vista_previa"] = {"tipo": "tabla", "filas": rows[:15]}
    return result


def _analizar_texto(data: bytes, result: dict, nombre: str):
    decoded = data.decode("utf-8-sig", errors="replace")
    result["categoria"] = "texto"
    lines = decoded.splitlines()
    result["metadatos"] = {"lineas": len(lines)}
    _recortar_texto(result, decoded)
    result["resumen"] = f"Texto con {len(lines)} líneas."
    result["vista_previa"] = {"tipo": "texto", "contenido": decoded[:MAX_PREVIA_TEXTO]}
    return result


def _analizar_zip(data: bytes, result: dict):
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except Exception:  # noqa: BLE001
        result["resumen"] = "Archivo comprimido no válido."
        result["avisos"].append({"nivel": "medio", "mensaje": "ZIP dañado o no soportado."})
        return result
    infos = zf.infolist()[:100]
    total = sum(i.file_size for i in infos)
    entries = []
    for info in infos[:40]:
        entries.append({"nombre": info.filename[:160], "tamano": tamano_legible(info.file_size)})
        ext = _extension(info.filename)
        if ext in EXTENSIONES_PELIGROSAS or ext in EXTENSIONES_MACRO:
            result["avisos"].append(
                {"nivel": "alto", "mensaje": f"El ZIP contiene un archivo potencialmente peligroso: {info.filename[:120]}"}
            )
        if info.flag_bits & 0x1:
            result["avisos"].append({"nivel": "medio", "mensaje": "El ZIP contiene archivos cifrados."})
    result["categoria"] = "archivo comprimido"
    result["metadatos"] = {"entradas": len(zf.infolist()), "tamano_descomprimido": tamano_legible(total)}
    result["resumen"] = f"ZIP con {len(zf.infolist())} archivos ({tamano_legible(total)} descomprimidos)."
    result["vista_previa"] = {"tipo": "lista", "elementos": entries}
    if total > 50 * 1024 * 1024 or (len(data) and total / len(data) > 200 and total > 5 * 1024 * 1024):
        result["avisos"].append(
            {"nivel": "alto", "mensaje": "Posible bomba de descompresión (ZIP con gran expansión)."}
        )
    return result


def _serializar_fecha(valor):
    if isinstance(valor, datetime):
        if valor.tzinfo is None:
            valor = valor.replace(tzinfo=timezone.get_current_timezone())
        return valor
    if isinstance(valor, date):
        return datetime(valor.year, valor.month, valor.day, tzinfo=timezone.get_current_timezone())
    return None


def _analizar_ics(data: bytes, result: dict):
    from icalendar import Calendar

    try:
        cal = Calendar.from_ical(data)
    except Exception:  # noqa: BLE001
        result["resumen"] = "Invitación iCalendar no válida."
        result["avisos"].append({"nivel": "medio", "mensaje": "No se pudo interpretar el archivo .ics."})
        return result
    eventos = []
    preview = []
    for component in cal.walk("VEVENT"):
        summary = str(component.get("SUMMARY") or "Evento sin título")[:180]
        dtstart = component.get("DTSTART").dt if component.get("DTSTART") else None
        dtend = component.get("DTEND").dt if component.get("DTEND") else None
        inicio = _serializar_fecha(dtstart)
        fin = _serializar_fecha(dtend)
        if inicio is None:
            continue
        todo_el_dia = isinstance(dtstart, date) and not isinstance(dtstart, datetime)
        eventos.append(
            {
                "titulo": summary,
                "descripcion": str(component.get("DESCRIPTION") or "")[:1000],
                "ubicacion": str(component.get("LOCATION") or "")[:200],
                "inicio": inicio.isoformat(),
                "fin": fin.isoformat() if fin else "",
                "todo_el_dia": todo_el_dia,
            }
        )
        preview.append(f"{inicio.strftime('%Y-%m-%d %H:%M')} · {summary}")
    result["categoria"] = "calendario"
    result["eventos_ics"] = eventos
    result["metadatos"] = {"eventos": len(eventos)}
    result["resumen"] = f"Invitación iCalendar con {len(eventos)} evento{'s' if len(eventos) != 1 else ''}."
    result["vista_previa"] = {"tipo": "lista", "elementos": [{"nombre": p, "tamano": ""} for p in preview[:20]]}
    return result


def _analizar_imagen(data: bytes, result: dict):
    from PIL import Image

    try:
        with Image.open(io.BytesIO(data)) as img:
            width, height = img.size
            fmt = img.format or ""
            mode = img.mode
            result["categoria"] = "imagen"
            result["metadatos"] = {"ancho": width, "alto": height, "formato": fmt, "modo": mode}
            result["resumen"] = f"Imagen {fmt} de {width}×{height} px ({mode})."
            exif = {}
            try:
                for tag, label in ((271, "fabricante"), (272, "modelo"), (306, "fecha_captura")):
                    val = img.getexif().get(tag)
                    if val:
                        exif[label] = str(val)[:80]
            except Exception:  # noqa: BLE001
                pass
            if exif:
                result["metadatos"]["exif"] = exif
    except Exception as exc:  # noqa: BLE001
        result["resumen"] = "No se pudo abrir la imagen."
        result["avisos"].append({"nivel": "medio", "mensaje": f"Imagen ilegible ({type(exc).__name__})."})
    return result


def analyze_bytes(data: bytes, filename: str = "", content_type: str = "") -> dict:
    result = _base(data, filename, content_type)
    ext = result["extension"]
    mime = result["tipo_detectado"]

    avisos = result["avisos"]
    if ext in EXTENSIONES_PELIGROSAS:
        avisos.append({"nivel": "alto", "mensaje": f"Extensión ejecutable o de script (.{ext}); no se ejecutó ni abrió."})
    if ext in EXTENSIONES_MACRO:
        avisos.append({"nivel": "alto", "mensaje": f"Documento con macros habilitadas (.{ext}); trátalo con precaución."})
    if not result["coincide_tipo"]:
        avisos.append(
            {
                "nivel": "medio",
                "mensaje": f"La extensión (.{ext or 'sin extensión'}) no coincide con el tipo real ({mime}).",
            }
        )

    try:
        if mime == "application/pdf" or ext == "pdf":
            _analizar_pdf(data, result)
        elif mime == "application/vnd.openxmlformats-officedocument.wordprocessingml.document" or ext == "docx":
            _analizar_docx(data, result)
        elif mime == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" or ext == "xlsx":
            _analizar_xlsx(data, result)
        elif mime == "application/vnd.openxmlformats-officedocument.presentationml.presentation" or ext == "pptx":
            _analizar_pptx(data, result)
        elif mime.startswith("image/"):
            _analizar_imagen(data, result)
        elif mime == "text/csv" or ext == "csv":
            _analizar_csv(data, result)
        elif mime == "text/calendar" or ext == "ics":
            _analizar_ics(data, result)
        elif mime == "application/zip" or ext == "zip":
            _analizar_zip(data, result)
        elif mime.startswith("text/") or ext in {"txt", "md", "json", "log", "xml", "yaml", "yml"}:
            _analizar_texto(data, result, filename)
        else:
            result["resumen"] = f"Archivo {mime}; sin vista previa especializada."
            if ext in EXTENSIONES_MACRO:
                result["resumen"] = f"Documento con macros (.{ext}); no se abrió."
    except Exception as exc:  # noqa: BLE001
        result["resumen"] = result["resumen"] or "No se pudo analizar el contenido."
        result["avisos"].append(
            {"nivel": "medio", "mensaje": f"No se pudo procesar el archivo ({type(exc).__name__})."}
        )
    return result


def analizar_adjunto(adjunto, force=False):
    if adjunto.analisis_json and adjunto.analizado_en and not force:
        return adjunto.analisis_json
    if not adjunto.ruta:
        data = {
            "archivo": adjunto.nombre,
            "tamano": adjunto.tamano,
            "tamano_legible": tamano_legible(adjunto.tamano),
            "resumen": "El archivo no se guardó en la copia local.",
            "avisos": [],
            "vista_previa": {"tipo": "ninguna"},
            "metadatos": {},
            "texto": "",
            "eventos_ics": [],
        }
        return data
    try:
        path = safe_join(adjunto.ruta)
        data_bytes = path.read_bytes()
    except Exception as exc:  # noqa: BLE001
        return {
            "archivo": adjunto.nombre,
            "tamano": adjunto.tamano,
            "tamano_legible": tamano_legible(adjunto.tamano),
            "resumen": f"No se pudo leer el adjunto ({type(exc).__name__}).",
            "avisos": [],
            "vista_previa": {"tipo": "ninguna"},
            "metadatos": {},
            "texto": "",
            "eventos_ics": [],
        }
    data = analyze_bytes(data_bytes, adjunto.nombre, adjunto.content_type)
    adjunto.analisis_json = data
    adjunto.analizado_en = timezone.now()
    adjunto.save(update_fields=["analisis_json", "analizado_en"])
    return data
