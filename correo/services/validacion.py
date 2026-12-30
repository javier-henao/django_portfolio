"""Validaciones y normalizadores compartidos por los servicios del panel."""

from __future__ import annotations

import re
from datetime import UTC, datetime

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils import timezone

EMAIL_RE = re.compile(
    r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$"
)


def verdadero(value) -> bool:
    """Interpreta valores de checkbox/booleano enviados por formularios."""
    return str(value or "").strip().lower() in {"1", "on", "true", "si", "sí"}


def normalizar_email(value: str) -> str:
    return (value or "").strip().lower()


def valores_lista(post_data, clave: str) -> list:
    """Lee una lista de un QueryDict de Django o de un dict plano."""
    if hasattr(post_data, "getlist"):
        return post_data.getlist(clave)
    valor = post_data.get(clave)
    if valor is None:
        return []
    if isinstance(valor, (list, tuple)):
        return list(valor)
    return [valor]


def parse_addresses(raw: str) -> list[str]:
    """Valida y normaliza una lista de destinatarios (con o sin nombre visible).

    Acepta separadores coma o punto y coma y formato ``Nombre <correo>``.
    Lanza ``ValueError`` con un mensaje en español ante cualquier dirección
    inválida. Es una función pura para poder probarla con propiedades.
    """
    items = []
    for chunk in re.split(r"[;,]\s*", raw or ""):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "<" in chunk or ">" in chunk:
            match = re.match(r"^([^<>]*)<([^<>]+)>$", chunk)
            if not match:
                raise ValueError(f"Correo inválido: {chunk}")
            name = match.group(1).strip()
            addr = match.group(2).strip()
            if any(ch in chunk for ch in "\r\n"):
                raise ValueError(f"Correo inválido: {chunk}")
        else:
            if any(ch.isspace() for ch in chunk):
                raise ValueError(f"Correo inválido: {chunk}")
            name = ""
            addr = chunk
        if (
            not addr
            or any(ch.isspace() for ch in addr)
            or ".." in addr
            or addr.startswith(".")
            or addr.split("@", 1)[0].endswith(".")
            or not EMAIL_RE.fullmatch(addr)
        ):
            raise ValueError(f"Correo inválido: {chunk}")
        try:
            validate_email(addr)
        except ValidationError as exc:
            raise ValueError(f"Correo inválido: {chunk}") from exc
        items.append(f"{name} <{addr}>" if name else addr)
    return items


def parse_dt(value):
    """Convierte fechas ISO de Resend/JSON a datetime con zona horaria."""
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, UTC)
    return dt


def fmt_dt(value) -> str:
    dt = parse_dt(value)
    if not dt:
        return value or ""
    return timezone.localtime(dt).strftime("%d/%m/%Y %H:%M")


def formatear_fecha_hora(value) -> str:
    if not value:
        return ""
    return timezone.localtime(value).strftime("%d/%m/%Y %H:%M")


def color_seguro(value: str) -> str:
    value = (value or "").strip()
    return value if re.match(r"^#[0-9a-fA-F]{6}$", value) else "#E39A4C"


def labels_seguras(labels) -> list[dict]:
    safe = []
    for label in labels or []:
        item = dict(label)
        item["color"] = color_seguro(item.get("color", ""))
        safe.append(item)
    return safe
