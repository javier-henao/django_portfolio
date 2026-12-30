# Backups y restauración de PostgreSQL

Esta guía cubre el respaldo de la base de datos de producción (Railway,
PostgreSQL 17) y la forma de verificar que un respaldo se puede restaurar.

## Capas de respaldo

1. **Backups nativos de Railway** (primera capa): sirven para recuperaciones
   rápidas desde el panel de Railway. No sustituyen a un respaldo externo.
2. **Respaldo lógico externo** (segunda capa): `pg_dump --format=custom
   --no-owner --no-privileges`, verificado con `pg_restore --list`, guardado
   en un bucket S3/R2 privado con retención de 30 días.
3. **Archivos privados del correo** (`PRIVATE_MAIL_ROOT` en el volumen
   `/data/private_mail`): no están en PostgreSQL. Si se necesita recuperarlos,
   hay que respaldar el volumen aparte; el comando
   `python manage.py limpiar_correo_privado` aplica la retención de 30 días
   sobre las copias locales.

## Respaldo manual

Con `pg_dump` de la misma versión mayor que el servidor (17):

```bash
DATABASE_URL="postgresql://usuario:clave@host:puerto/base?sslmode=require" \
  ./scripts/backup_postgres.sh
```

El script crea `backups/postgres_<UTC>.dump`, comprueba que `pg_restore --list`
puede leerlo y genera su huella SHA-256. Si trabajas contra un PostgreSQL local
con variables `PG*`:

```bash
PGHOST=127.0.0.1 PGDATABASE=django_portfolio ./scripts/backup_postgres.sh
```

## Respaldo automático diario (GitHub Actions + S3/R2)

El workflow `.github/workflows/backup-postgres.yml` se ejecuta todos los días a
las 07:00 UTC (02:00 en Colombia) y también de forma manual. Usa la imagen
`postgres:17-alpine` para que `pg_dump` coincida con la versión mayor de
Railway, sube el dump y su `.sha256` con `scripts/upload_backup_s3.py` y
elimina los objetos del prefijo con más de 30 días.

Configura estos **secretos** del repositorio en GitHub:

| Secreto | Descripción |
|---|---|
| `BACKUP_DATABASE_URL` | URL pública de PostgreSQL de Railway (`DATABASE_PUBLIC_URL`); añade `?sslmode=require` si no lo trae. No uses la URL interna `*.railway.internal`, no es accesible desde GitHub. |
| `BACKUP_S3_BUCKET` | Bucket privado de backups. |
| `BACKUP_S3_ACCESS_KEY_ID` | Access key del bucket (S3 o R2). |
| `BACKUP_S3_SECRET_ACCESS_KEY` | Secret key del bucket. |
| `BACKUP_S3_ENDPOINT_URL` | Opcional. Para Cloudflare R2: `https://<cuenta>.r2.cloudflarestorage.com`. |
| `BACKUP_S3_REGION` | Opcional. Por defecto `us-east-1` (R2 usa `auto`). |
| `BACKUP_S3_PREFIX` | Opcional. Por defecto `backups/postgres`. |

Mientras falten secretos, el workflow termina con un aviso y no falla; cuando
estén todos configurados, comienza a respaldar y retener automáticamente.

También puedes subir un dump local:

```bash
pip install boto3
python scripts/upload_backup_s3.py backups/postgres_20261230T070000Z.dump \
  --bucket mi-bucket --prefijo backups/postgres --retention-days 30
```

## Restauración y prueba de restauración

Nunca restaures directamente sobre producción sin haber probado antes el dump
en una base temporal.

```bash
# 1. Descargar el dump y verificar su huella
sha256sum -c postgres_20261230T070000Z.dump.sha256

# 2. Crear una base temporal (nunca la de producción)
createdb -h "$PGHOST" -U "$PGUSER" destino_restore

# 3. Restaurar sin propietario ni privilegios
pg_restore --clean --if-exists --no-owner --no-privileges \
  -h "$PGHOST" -U "$PGUSER" -d destino_restore \
  postgres_20261230T070000Z.dump

# 4. Verificar que la app puede leer la base restaurada
DATABASE_URL="postgresql://$PGUSER@$PGHOST:5432/destino_restore" \
  python manage.py migrate --check
DATABASE_URL="postgresql://$PGUSER@$PGHOST:5432/destino_restore" \
  python manage.py shell -c "from correo.models import Contacto, EnvioCorreo; from django.contrib.auth import get_user_model; print('usuarios', get_user_model().objects.count(), 'contactos', Contacto.objects.count(), 'envios', EnvioCorreo.objects.count())"

# 5. Borrar la base temporal al terminar
dropdb -h "$PGHOST" -U "$PGUSER" destino_restore
```

La auditoría (`correo_auditoria`) tiene un trigger de PostgreSQL que bloquea
`UPDATE`/`DELETE`; `pg_restore` recrea la tabla, sus datos y el trigger. Si se
restaura en un servidor sin permisos para crear funciones/triggers, hay que
revisar el resultado antes de dar la restauración por válida.

## Frecuencia de prueba

- Validar automáticamente el catálogo del dump en cada ejecución del workflow.
- Hacer una restauración de prueba en una base temporal al menos una vez al
  mes y registrar la fecha y el resultado.
- Revisar que la retención de 30 días conserva al menos 30 copias diarias y que
  los objetos más antiguos se eliminan.
- Los secretos del workflow deben rotarse si se filtran o cambia el bucket.
