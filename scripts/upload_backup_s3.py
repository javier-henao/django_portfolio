#!/usr/bin/env python3
"""Sube un respaldo de PostgreSQL a S3/R2 y aplica retención por antigüedad.

Uso:
    python scripts/upload_backup_s3.py backups/postgres_20261230T070000Z.dump \
        --bucket mi-bucket --prefix backups/postgres --retention-days 30

Para Cloudflare R2, añade --endpoint-url https://<cuenta>.r2.cloudflarestorage.com.
Requiere boto3 y credenciales AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
from pathlib import Path


def _cliente(endpoint_url: str, region: str):
    import boto3

    kwargs = {"region_name": region}
    if endpoint_url:
        kwargs["endpoint_url"] = endpoint_url
    return boto3.client("s3", **kwargs)


def subir_y_limpiar(
    archivo: Path,
    *,
    bucket: str,
    prefijo: str = "backups/postgres",
    endpoint_url: str = "",
    region: str = "us-east-1",
    retencion_dias: int = 30,
    ahora: dt.datetime | None = None,
) -> dict:
    """Sube el dump y su .sha256 si existe; borra objetos antiguos del prefijo."""
    archivo = Path(archivo)
    if not archivo.is_file():
        raise FileNotFoundError(archivo)
    cliente = _cliente(endpoint_url, region)
    prefijo = prefijo.strip("/")
    clave_base = f"{prefijo}/{archivo.name}" if prefijo else archivo.name

    subidos = []
    for ruta in (archivo, Path(f"{archivo}.sha256")):
        if not ruta.is_file():
            continue
        clave = f"{prefijo}/{ruta.name}" if prefijo else ruta.name
        cliente.upload_file(str(ruta), bucket, clave)
        subidos.append(clave)

    ahora = ahora or dt.datetime.now(dt.UTC)
    limite = ahora - dt.timedelta(days=retencion_dias)
    borrados = []
    paginador = cliente.get_paginator("list_objects_v2")
    for pagina in paginador.paginate(Bucket=bucket, Prefix=f"{prefijo}/" if prefijo else ""):
        for objeto in pagina.get("Contents", []):
            modificado = objeto.get("LastModified")
            clave = objeto.get("Key", "")
            if modificado and modificado < limite and clave != clave_base:
                cliente.delete_object(Bucket=bucket, Key=clave)
                borrados.append(clave)
    return {"subidos": subidos, "borrados": borrados, "clave_principal": clave_base}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo", type=Path)
    parser.add_argument("--bucket", default=os.getenv("BACKUP_S3_BUCKET", ""))
    parser.add_argument("--prefijo", default=os.getenv("BACKUP_S3_PREFIX", "backups/postgres"))
    parser.add_argument("--endpoint-url", default=os.getenv("BACKUP_S3_ENDPOINT_URL", ""))
    parser.add_argument("--region", default=os.getenv("BACKUP_S3_REGION", "us-east-1"))
    parser.add_argument(
        "--retention-days",
        type=int,
        default=int(os.getenv("BACKUP_RETENTION_DAYS", "30")),
    )
    args = parser.parse_args(argv)
    if not args.bucket:
        parser.error("Define --bucket o BACKUP_S3_BUCKET.")
    resultado = subir_y_limpiar(
        args.archivo,
        bucket=args.bucket,
        prefijo=args.prefijo,
        endpoint_url=args.endpoint_url,
        region=args.region,
        retencion_dias=args.retention_days,
    )
    print(f"Subido: {resultado['clave_principal']}")
    for clave in resultado["borrados"]:
        print(f"Retirado por retención: {clave}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
