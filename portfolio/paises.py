"""Nombres legibles de países para las cabeceras CF-IPCountry de Cloudflare.

No se añade una dependencia externa: se cubren los países más habituales en
español y, para códigos desconocidos, se muestra el propio código ISO.
"""

from __future__ import annotations

PAISES = {
    "AR": "Argentina",
    "AT": "Austria",
    "AU": "Australia",
    "BE": "Bélgica",
    "BO": "Bolivia",
    "BR": "Brasil",
    "CA": "Canadá",
    "CH": "Suiza",
    "CL": "Chile",
    "CN": "China",
    "CO": "Colombia",
    "CR": "Costa Rica",
    "CU": "Cuba",
    "DE": "Alemania",
    "DK": "Dinamarca",
    "DO": "República Dominicana",
    "EC": "Ecuador",
    "ES": "España",
    "FI": "Finlandia",
    "FR": "Francia",
    "GB": "Reino Unido",
    "GT": "Guatemala",
    "HN": "Honduras",
    "IE": "Irlanda",
    "IL": "Israel",
    "IN": "India",
    "IT": "Italia",
    "JP": "Japón",
    "KR": "Corea del Sur",
    "MX": "México",
    "NI": "Nicaragua",
    "NL": "Países Bajos",
    "NO": "Noruega",
    "NZ": "Nueva Zelanda",
    "PA": "Panamá",
    "PE": "Perú",
    "PL": "Polonia",
    "PT": "Portugal",
    "PY": "Paraguay",
    "RO": "Rumanía",
    "RU": "Rusia",
    "SE": "Suecia",
    "SV": "El Salvador",
    "TR": "Turquía",
    "UA": "Ucrania",
    "US": "Estados Unidos",
    "UY": "Uruguay",
    "VE": "Venezuela",
    "ZA": "Sudáfrica",
}


def pais_nombre_para(codigo: str) -> str:
    """Devuelve el nombre del país para un código ISO de dos letras."""
    codigo = (codigo or "").strip().upper()
    if not codigo or codigo in {"XX", "T1"}:
        return ""
    return PAISES.get(codigo, codigo)
