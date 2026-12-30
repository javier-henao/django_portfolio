#!/usr/bin/env bash
# Respaldo lógico de PostgreSQL con verificación básica del archivo.
#
# Uso con URL:
#   DATABASE_URL="postgresql://usuario:clave@host:5432/base?sslmode=require" \
#     ./scripts/backup_postgres.sh
#
# Uso con variables PG* (PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE):
#   PGHOST=127.0.0.1 PGDATABASE=django_portfolio ./scripts/backup_postgres.sh
#
# Variables opcionales:
#   BACKUP_DIR=backups        Directorio destino (se crea si no existe)
#   BACKUP_STAMP=20261230T070000Z  Sello del nombre (por defecto UTC actual)
#   PG_DUMP_BIN=pg_dump       Binario de pg_dump (misma versión mayor que el servidor)
#   PGRESTORE_BIN=pg_restore  Binario para verificar el archivo
#
# Imprime la ruta del .dump generado. Genera también <archivo>.sha256.
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-backups}"
STAMP="${BACKUP_STAMP:-$(date -u +%Y%m%dT%H%M%SZ)}"
PG_DUMP_BIN="${PG_DUMP_BIN:-pg_dump}"
PGRESTORE_BIN="${PGRESTORE_BIN:-pg_restore}"
OUT="$BACKUP_DIR/postgres_${STAMP}.dump"

mkdir -p "$BACKUP_DIR"

if [ -n "${DATABASE_URL:-}" ]; then
  "$PG_DUMP_BIN" \
    --format=custom \
    --no-owner \
    --no-privileges \
    --file "$OUT" \
    "$DATABASE_URL"
else
  : "${PGDATABASE:?Define DATABASE_URL o PGDATABASE (con PGHOST/PGUSER/PGPASSWORD)}"
  "$PG_DUMP_BIN" \
    --format=custom \
    --no-owner \
    --no-privileges \
    --host "${PGHOST:-127.0.0.1}" \
    --port "${PGPORT:-5432}" \
    --username "${PGUSER:-postgres}" \
    --dbname "$PGDATABASE" \
    --file "$OUT"
fi

# Un backup no verificado no es un backup: comprobar que pg_restore puede
# leer el catálogo del archivo recién creado.
if command -v "$PGRESTORE_BIN" >/dev/null 2>&1; then
  "$PGRESTORE_BIN" --list "$OUT" >/dev/null
fi

if command -v sha256sum >/dev/null 2>&1; then
  sha256sum "$OUT" > "$OUT.sha256"
else
  shasum -a 256 "$OUT" > "$OUT.sha256"
fi

echo "$OUT"
