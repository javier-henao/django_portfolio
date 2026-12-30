"""Pruebas de propiedades (Hypothesis) para normalizadores y validadores puros."""

from hypothesis import given, settings
from hypothesis import strategies as st

from . import mime
from .services.validacion import normalizar_email, parse_addresses, verdadero

# Correos ASCII válidos y sencillos para el validador de Django.
_LOCAL = st.from_regex(r"[a-z][a-z0-9]{0,10}", fullmatch=True)
_DOMINIO = st.from_regex(
    r"[a-z](?:[a-z0-9-]{0,10}[a-z0-9])?\.(com|org|net|edu)", fullmatch=True
)
_CORREO = st.builds(lambda local, dominio: f"{local}@{dominio}", _LOCAL, _DOMINIO)


@settings(max_examples=60, deadline=None)
@given(_CORREO)
def test_parse_addresses_acepta_direccion_simple_y_con_nombre(correo):
    assert parse_addresses(f"  {correo}  ") == [correo]
    assert parse_addresses(f"Ada Lovelace <{correo}>") == [f"Ada Lovelace <{correo}>"]


@settings(max_examples=40, deadline=None)
@given(st.lists(_CORREO, min_size=1, max_size=4, unique=True))
def test_parse_addresses_lista_mixta_con_coma_o_punto_y_coma(correos):
    entrada = "; ".join(correos)
    assert parse_addresses(entrada) == correos
    assert parse_addresses(entrada.replace("; ", ", ")) == correos


@settings(max_examples=80, deadline=None)
@given(st.text(max_size=120))
def test_parse_addresses_rechaza_o_devuelve_lista_limpia(texto):
    try:
        resultado = parse_addresses(texto)
    except ValueError as exc:
        assert "Correo inválido" in str(exc)
        return
    for direccion in resultado:
        assert "@" in direccion
        assert "\n" not in direccion and "\r" not in direccion
        assert direccion == direccion.strip()


@settings(max_examples=80, deadline=None)
@given(st.text(max_size=120))
def test_normalizar_email_es_idempotente_y_minusculas(texto):
    normalizado = normalizar_email(texto)
    assert normalizado == texto.strip().lower()
    assert normalizar_email(normalizado) == normalizado


@settings(max_examples=80, deadline=None)
@given(st.text(max_size=120))
def test_safe_filename_no_escapa_rutas_ni_deja_vacio(texto):
    nombre = mime.safe_filename(texto)
    assert nombre
    assert len(nombre) <= 180
    assert "/" not in nombre and "\\" not in nombre
    assert not any(ord(ch) < 32 or ord(ch) == 127 for ch in nombre)


@given(st.sampled_from(["1", "on", "true", "si", "sí", "TRUE", " on ", "0", "", "no", "false"]))
def test_verdadero_reconoce_valores_de_checkbox(valor):
    assert isinstance(verdadero(valor), bool)
