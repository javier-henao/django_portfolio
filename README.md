# Portafolio personal — Django

Portafolio, perfil docente, blog y clases en video de Javier Henao, desarrollado con Django y desplegado en Railway.

## Páginas

- `/` Inicio: hero, índice **Explora**, avance de Aprendamos (si hay videos) y descarga del CV.
- `/perfil/` Perfil: bio, ficha (ubicación e idiomas incluidos) y competencias técnicas.
- `/docencia/` Docencia: áreas de docencia, docencia virtual, formación en docencia y experiencia docente.
- `/trayectoria/` Trayectoria: experiencia profesional, formación académica y certificaciones.
- `/proyectos/` Proyectos: catálogo completo con contexto, descripción y placa (captura real o portada tipográfica).
- `/aprendamos/` Aprendamos: clases gratuitas en video desde YouTube (no listado) o estado **Próximamente** mientras no haya videos.
- `/contacto/` Contacto: formulario Resend, correo, WhatsApp, LinkedIn, GitHub y ubicación.
- `/blog/` Blog (oculto hasta activar `Mostrar Blog` en el admin).

Cada ruta existe también bajo `/en/` con el mismo slug (`/en/perfil/`, `/en/docencia/`…).
La navegación principal es el dock inferior de páginas; la cabecera superior es mínima (marca, tema, idioma y CV) y el footer agrupa los enlaces de páginas en dos columnas y los enlaces externos (CV, GitHub, LinkedIn) en un bloque corto con barra de copyright. El Blog aparece en el dock, el footer y el índice **Explora** del inicio cuando activas **Mostrar Blog** en `Contenido del sitio`; sin esa opción, `/blog/` sigue respondiendo pero queda fuera de la navegación y del sitemap.

## Stack

- Python 3.13 + Django 6
- PostgreSQL 17 obligatorio en local, tests, CI y producción (sin fallback a SQLite)
- Gunicorn + WhiteNoise
- Capas explícitas: vistas delgadas, servicios de aplicación, selectores de lectura, modelos y constraints de dominio
- Tema claro y oscuro con preferencia guardada en el navegador

## Desarrollo local

Requisitos: Python 3.13, [uv](https://docs.astral.sh/uv/) y PostgreSQL (17 recomendado;
en macOS `brew install postgresql@17` o `docker compose up -d db`).

```bash
# 1. Base de datos local (elige una opción)
docker compose up -d db
#   → DATABASE_URL=postgresql://app:app@127.0.0.1:5432/app
# o con Homebrew:
createdb django_portfolio
#   → DATABASE_URL=postgresql://TU_USUARIO@127.0.0.1:5432/django_portfolio

# 2. Entorno y dependencias
uv venv --python 3.13
source .venv/bin/activate
uv pip install -r requirements-dev.txt   # incluye runtime + pytest, ruff, hypothesis, coverage

# 3. Configuración y arranque
cp .env.example .env          # ajusta SECRET_KEY, DEBUG=True y DATABASE_URL
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

`SECRET_KEY` y `DATABASE_URL` son obligatorias: la aplicación falla con un
mensaje claro si faltan y no cae a SQLite. `DATABASE_URL` debe ser una URL de
PostgreSQL (`postgresql://…`); en Railway se usa la URL interna del plugin.
Las migraciones de datos crean los proyectos y el primer post de ejemplo.

### Calidad y pruebas

```bash
ruff check .                              # lint (configuración en pyproject.toml)
pytest --cov --cov-report=term-missing    # suite + cobertura mínima 85 %
python manage.py makemigrations --check --dry-run
python manage.py check
pre-commit install                         # opcional: ruff y comprobaciones básicas antes de commit
```

Las pruebas usan PostgreSQL real (no SQLite) y cubren modelos/constraints,
servicios, vistas, webhooks, auditoría y propiedades con Hypothesis. El
umbral de cobertura y la configuración de `pytest`/`coverage` viven en
[`pyproject.toml`](pyproject.toml).

## Despliegue en Railway

El arranque lo hace [`start.sh`](start.sh): aplica migraciones, ejecuta
`collectstatic`, crea el superusuario si hace falta y levanta Gunicorn en
`0.0.0.0:$PORT`. `Procfile` y `railway.json` apuntan a ese script.

Variables de entorno recomendadas en el servicio:

| Variable                      | Valor                                                        |
| ----------------------------- | ------------------------------------------------------------ |
| `SECRET_KEY`                  | Clave larga y aleatoria (obligatoria)                        |
| `DEBUG`                       | `False`                                                      |
| `DATABASE_URL`                | Referencia `${{Postgres.DATABASE_URL}}` (obligatoria)        |
| `DJANGO_SUPERUSER_USERNAME`   | Usuario del admin que se crea al arrancar                    |
| `DJANGO_SUPERUSER_PASSWORD`   | Contraseña de ese usuario                                    |
| `DJANGO_SUPERUSER_EMAIL`      | Correo del usuario                                           |

`ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS` detectan el dominio de Railway
(`RAILWAY_PUBLIC_DOMAIN`) y el dominio propio `javierhenao.com`.

### Persistencia de datos (importante)

**PostgreSQL es la única base de datos** (Railway PostgreSQL 17). Conecta el
servicio de Postgres y referencia `DATABASE_URL = ${{Postgres.DATABASE_URL}}`
en el servicio web; sin esa variable la app no arranca. `DATABASE_PUBLIC_URL`
y las variables `PGHOST`/`PGUSER`/… quedan como respaldo de configuración.

El volumen de Railway (`/data`) ya no guarda SQLite: se usa para los medios
subidos desde `/admin` y para `PRIVATE_MAIL_ROOT/data/private_mail` (copias
locales de correo y adjuntos). En el primer arranque `start.sh` copia las
imágenes del repositorio al volumen.

**Backups:** configura los secretos `BACKUP_DATABASE_URL` (URL pública de
PostgreSQL) y `BACKUP_S3_*` para activar el respaldo diario automático con
retención de 30 días (`.github/workflows/backup-postgres.yml`). El runbook de
respaldo, restauración y prueba de restauración está en
[`docs/runbook-backups-postgres.md`](docs/runbook-backups-postgres.md).
Railway también ofrece backups nativos como primera capa.

Las imágenes y archivos subidos se sirven desde `/media/` con
`django.views.static.serve` y caché corta. Para más tráfico conviene servir
esos medios con WhiteNoise o un storage de objetos (S3/R2) y caché larga; si
se cambia, usar nombres de archivo versionados para no servir versiones
antiguas.

## Contenido editable

Desde `/admin/` se gestiona todo el contenido visible sin tocar código:

- **Contenido del sitio** (fila única): nombre, nombre completo para buscadores, cargo (ES/EN), ubicación,
  disponibilidad (ES/EN, se oculta si está vacía), retrato, frase de portada,
  bio en dos párrafos, ficha del perfil (rol, formación, formación docente,
  especialidad, en curso, enfoque, disponibilidad, ubicación, idiomas),
  introducción de proyectos, PDF del CV (ES/EN), meta descripción y
  configuración de Aprendamos (interruptor, introducción ES/EN y canal de
  YouTube). Deja vacía una fila de la ficha para ocultarla.
- **Proyectos**: orden, título, contexto o rol (ES/EN), descripción larga
  (ES/EN), imagen opcional, enlace del proyecto, repositorio (GitHub) y
  «destacado en el inicio». Si no hay imagen, la placa se dibuja con el título y
  el contexto (portada tipográfica Darkroom). El título enlaza al proyecto o al
  repositorio; debajo se muestran «Ver proyecto» y «Código en GitHub» cuando
  existen. Repositorios enlazados: EmoScope (`emoscope`), Churn
  (`churn_predictor`), App PTM (`ptm`), Portafolio Personal (`django_portfolio`)
  y Proyecto Web App (`ProyectoWeb`).
- **Experiencias**: tipo Profesional o Docente, cargo, empresa o institución,
  periodo y descripción (ES/EN).
- **Formación**: tipo Académica o Formación docente, título, institución,
  periodo y nota (ES/EN).
- **Certificaciones**: nombre (ES/EN), emisor y año.
- **Competencias técnicas**: grupos con nombre y detalle (ES/EN) para Perfil.
- **Contenidos de docencia**: tipo Área de docencia o Docencia virtual, nombre y
  detalle (ES/EN) para Docencia.
- **Temas de Aprendamos** y **Videos de Aprendamos**: la sección Aprendamos (clases gratuitas en video). Ver más abajo.
- **Blog**: entradas con fecha, imagen y contenido (con título y descripción en inglés). El enlace Blog del footer está oculto por defecto (`Contenido del sitio → Mostrar Blog en la navegación`); actívalo cuando haya entradas reales.
- **Mensajes de contacto**: copia de cada mensaje recibido, estado del envío y acción para reenviar.
- **Contenido del sitio**: incluye habilidades (para el JSON-LD `Person`), idiomas y perfiles GitHub/LinkedIn, que alimentan Perfil, Contacto, el footer y el JSON-LD.

### CV (ES / EN)

- En páginas en español, «Descargar CV» enlaza
  `portfolio/static/portfolio/Javier_Henao_CV_Docencia.pdf`.
- En páginas en inglés enlaza
  `portfolio/static/portfolio/Javier_Henao_CV_Docencia_EN.pdf` (traducción al
  inglés del CV docente, 2 páginas).
- Si subes un PDF en **Contenido del sitio → CV** o **CV en inglés**, se usa
  solo mientras el archivo exista en el almacenamiento (`storage.exists`). Si el
  archivo se perdió en un redeploy, se sirve automáticamente el PDF del
  repositorio correspondiente al idioma, nunca un enlace 404.
- El CV antiguo (`Javier_Henao_Software_Cybersecurity_CV.pdf`) se conserva como
  archivo histórico, pero ya no es el enlace por defecto.

### Aprendamos (clases en video)

Sección y página propia (`/aprendamos/`, `/en/aprendamos/`) para publicar
clases gratuitas con videos de YouTube.

1. En YouTube, sube cada video como **«No listado»** (no «Privado»): no aparece
   en tu canal ni en búsquedas, pero se reproduce incrustado en tu web. Deja
   permitida la opción de insertar el video.
2. En `/admin/` crea el **Tema de Aprendamos** (nombre y descripción ES/EN;
   el slug se genera solo) o usa los temas iniciales de la migración
   (`Programación`, `Datos e IA`, `Ciberseguridad y cloud`, `Robótica
   educativa`, `Docencia y aprendizaje`).
3. Crea el **Video de Aprendamos**: título y resumen ES/EN, tema, enlace de
   YouTube (watch, youtu.be, shorts, embed o live; el ID se extrae y valida
   solo), duración opcional, orden y «publicado».
4. En el mismo formulario completa **Práctica**: nivel, duración estimada,
   prerrequisitos ES/EN, consigna, criterios de éxito ES/EN, lenguaje, nombre
   de archivo y código inicial. Añade los **pasos de práctica** y los
   **archivos de la clase** (starter, dataset, notebook, hoja, solución) en
   sus bloques inline. Los archivos permitidos (hasta 25 MB) se suben desde
   el admin y se descargan desde la propia app.
5. Cada video publicado tiene su página `/aprendamos/<slug>/` (y
   `/en/aprendamos/<slug>/`) con el video bajo demanda, la práctica paso a
   paso, la zona de escritura de código, los criterios de éxito y las
   descargas. La zona de práctica guarda el código en `localStorage` y permite
   copiarlo, descargarlo o restablecerlo; en clases de Python, **Ejecutar**
   carga Pyodide (Python en el navegador, desde jsDelivr) bajo demanda.
6. La miniatura se toma de YouTube (`i.ytimg.com`); si no carga, queda el
   marco con el botón de play. Los archivos de la clase sí necesitan
   persistencia: en Railway debe existir un volumen montado en `/data` (o
   almacenamiento S3/R2), porque el disco sin volumen es efímero.
7. Mientras `Mostrar Aprendamos` esté activo (`Contenido del sitio`), la
   página, su enlace en el nav/dock/footer, la fila de Explora y su entrada en
   `sitemap.xml` están visibles. Si aún no hay videos publicados, `/aprendamos/`
   muestra un estado **Próximamente** con enlace a Contacto; al publicar el
   primer video aparece el catálogo con filtros por tema, las tarjetas con la
   insignia «Práctica incluida» y el bloque del home con los tres primeros
   videos. Desmarca el interruptor para ocultar todo.

El reproductor del catálogo es un `<dialog>` nativo: el iframe de YouTube
(`youtube-nocookie.com`) solo se crea al abrir y se elimina al cerrar (corta el
audio), se abre con `?v=<slug>` para enlazar un video concreto y respeta Esc,
clic fuera y foco. Al abrir desde una tarjeta empuja una entrada al historial:
**Atrás** cierra el reproductor y **Adelante** lo reabre; cerrar con el botón
deshace esa entrada. El diálogo incluye un acceso a **Práctica y archivos**.
En la página de la clase el video también se carga solo al pulsar play. Sin
JavaScript, las tarjetas del catálogo enlazan a la página de la clase, donde el
video enlaza a YouTube y las descargas siguen disponibles.

### Contacto

La página `/contacto/` (y `/en/contacto/`) envía un correo al `contact_email`
del contenido del sitio (por defecto `contacto@javierhenao.com`) y muestra
correo, WhatsApp, LinkedIn, GitHub y ubicación. El envío usa la **API HTTPS de Resend**
(Railway bloquea SMTP salvo en el plan Pro):

1. Crea una cuenta en Resend y verifica `javierhenao.com` (añade en Cloudflare
   los registros DKIM/SPF que indique Resend; no toques los MX de Email
   Routing).
2. Crea una API key con permiso de envío.
3. Define en Railway:

| Variable               | Valor                                        |
| ---------------------- | -------------------------------------------- |
| `RESEND_API_KEY`       | `re_...`                                     |
| `DEFAULT_FROM_EMAIL`   | `Portafolio <no-reply@javierhenao.com>`      |
| `CONTACT_EMAIL`        | `contacto@javierhenao.com` (respaldo)        |

Cada mensaje se guarda en **Mensajes de contacto** (admin), con el estado del
envío y el error si falla; desde ahí se puede reenviar. Hay un límite de un
envío cada 60 s por sesión y un campo trampa antispam.

Si existe `EMAIL_HOST` se usa SMTP como respaldo (por ejemplo en desarrollo
con Mailpit). Sin `RESEND_API_KEY` ni `EMAIL_HOST`, en producción el formulario
muestra un aviso y deja a la vista el correo y el WhatsApp; con `DEBUG=True`
los correos se imprimen en la consola.

## Panel privado (correo, agenda y archivos)

Rutas bajo `/panel/` (solo superusuario, `noindex`, `Disallow: /panel/` en
`robots.txt` y cabecera `Cache-Control: private, no-store`). Usa la misma
cuenta y sesión que `/admin/`; el login propio está en `/panel/login/`. La
cabecera pública incluye un botón **Acceso** (`Access` en inglés, icono de
candado en móvil) que enlaza a `/panel/`; sin sesión redirige al login. Cuando
hay correos sin leer en Resend, junto al botón aparece una burbuja con el número
de no leídos; el contador se cachea 45 s en base de datos (compartido entre
workers) y se invalida al leer, mover, enviar o recibir correo.
En la bandeja, cada carpeta de la barra lateral (**Recibidos**, **Borradores**,
**Enviados**, **Archivo**, **Spam**, **Papelera**) muestra su cantidad de
correos (los borradores se cuentan desde la base local).

- **Límite de intentos:** `django-axes` bloquea 5 minutos tras 5 fallos por
  usuario + IP (configurable con `AXES_FAILURE_LIMIT`, `AXES_COOLOFF_MINUTES`),
  tanto en `/panel/login/` como en `/admin/login/`. La IP del cliente se toma
  de `CF-Connecting-IP` (Cloudflare) o `REMOTE_ADDR`.
- **Cierre por inactividad:** la sesión (compartida por panel y admin) caduca
  tras **15 minutos sin uso** (`SESSION_IDLE_MINUTES`, por defecto 15, o
  `SESSION_COOKIE_AGE` en segundos) con renovación deslizante en cada petición
  (`SESSION_SAVE_EVERY_REQUEST=True`). El panel además cierra la sesión en la
  pestaña abierta al cumplirse la inactividad y redirige al login con el aviso
  correspondiente.
- **Correo:** integración con **Resend Inboxes** (`/panel/correo/`): bandeja
  por carpetas y etiquetas, búsqueda, hilos, lectura con HTML saneado que
  conserva estilos inline seguros sobre un lienzo blanco (sin `<style>`,
  scripts ni iframes) e imágenes remotas bloqueadas tras proxy privado,
  respuestas, reenvíos,
  borradores con autosave, envío, etiquetas y adjuntos.
- **Seguimiento y línea de tiempo:** cada mensaje del hilo muestra su línea de
  tiempo. En enviados: **Enviado → Entregado / Retrasado / Rebotado / Fallido →
  Confirmación de lectura solicitada → Abierto (estimado) → Lectura confirmada**.
  En recibidos: **Recibido → Copia local guardada → Leído en el panel →
  Respondido**. La entrega se actualiza con los webhooks de Resend
  (`email.delivered`, `email.delivery_delayed`, `email.bounced`, `email.failed`,
  `email.suppressed`, `email.opened`, `email.clicked` e `inbox.email.sent`).
- **Confirmación de lectura:** casilla opcional en el compositor que añade la
  cabecera `Disposition-Notification-To`; si el cliente del destinatario envía
  el recibo MDN, se cruza por `Original-Message-ID` y se marca la lectura
  confirmada. Gmail normalmente lo ignora; Outlook/Apple pueden preguntar. La
  apertura estimada por píxel solo aparece si activas Open Tracking en Resend.
- **Validación de destinatarios:** en el compositor (Para/CC/CCO) se valida el
  formato en vivo, se marca `aria-invalid` con el motivo y se bloquea **Enviar**
  hasta que todas las direcciones sean válidas y haya mensaje; el servidor repite
  la validación con la misma regla (acepta `Nombre <correo@dominio.com>`).
- **Borradores automáticos:** lo escrito en el compositor se guarda en Django
  (cada segundo y al salir de la página con `keepalive`), aunque falten
  destinatario, asunto o cuerpo. La carpeta **Borradores** permite continuar
  editando (restaura texto, formato, CV, adjuntos subidos, firma, confirmación
  de lectura y contexto de respuesta/reenvío) o descartar; al enviar se limpia.
  Los adjuntos del borrador viven en `PRIVATE_MAIL_ROOT/drafts/` y se borran con
  el borrador.
- **Ocultar sin eliminar (Papelera y Borradores):** en la carpeta **Papelera**,
  el botón **Ocultar** (en la lista y dentro del hilo) guarda el hilo en
  `CorreoOculto` sin borrarlo de Resend; en **Borradores**, **Ocultar** marca
  `BorradorCorreo.oculto` conservando texto, metadatos y adjuntos en disco. Los
  elementos ocultos desaparecen de la lista, de las búsquedas y de los
  contadores (la papelera muestra cuántos hay ocultos) y no se pueden abrir ni
  autoguardar desde el panel. Se vuelven a habilitar desde `/admin/`
  (**Correos ocultos de la papelera** o **Borradores de correo**): casilla
  `oculto` o acciones **Reactivar** / **Ocultar**. **Descartar** un borrador
  sigue siendo la única acción que lo elimina definitivamente. Estas acciones
  quedan registradas en `Auditoria`.
- **Firma editable:** bloque centrado estilo pie de correo (copyright/título,
  ubicación, fila de enlaces con `|` —hasta 5— e iconos circulares PNG con
  glifos oficiales de LinkedIn, GitHub y WhatsApp y glifos tipo Material para
  web y correo, en círculos grises). Los iconos se muestran **en el mismo orden
  que los enlaces superiores**; el diálogo de edición permite subir/bajar cada
  enlace (↑/↓) y activar o desactivar tipos de icono. La firma por defecto
  incluye el enlace de WhatsApp tomado de `Profile` y una migración lo añade a
  la firma guardada si aún no lo tenía. Se activa o desactiva por correo con
  **Incluir firma** y se edita desde el compositor con vista previa en vivo; se
  guarda en `FirmaCorreo` (también editable en `/admin/`), con valores
  iniciales tomados de `Profile`. El servidor la añade tras el cuerpo saneado,
  en HTML y texto plano, con URLs absolutas para los clientes de correo.
- **Compositor:** editor TipTap autoalojado con fuentes seguras para correo,
  tamaños, colores, listas, citas, alineación, enlaces y botón CTA. Incluye
  botones **Adjuntar CV (Español)** y **Adjuntar CV (English)** (usan
  `Profile.cv` / `Profile.cv_en` o los PDF del repositorio) y cualquier otro
  archivo hasta 25 MB (se bloquean ejecutables y scripts).
- **Cuota Resend:** widget en el panel con consumo diario (100) y mensual
  (3.000) del plan Free, desglose enviados/recibidos, restantes, hora de
  reinicio (00:00 UTC = 7:00 p. m. Colombia) y proyección mensual. Usa
  `GET /emails/metrics` con caché de 5 minutos y un contador local de respaldo
  alimentado por el formulario de contacto, los envíos del panel y el webhook
  `inbox.email.received`. Límites configurables con `RESEND_DAILY_LIMIT` y
  `RESEND_MONTHLY_LIMIT`.
- **Visitas (`/panel/visitas/`):** visible solo en el panel privado. Muestra
  contador de visitas y visitantes únicos del día, últimos 7/30 días, total,
  países y ciudades principales y una tabla paginada con fecha/hora, país,
  ciudad/región y página pública visitada (filtros `7/30/90/todo`). Un
  middleware de primera parte registra solo páginas HTML públicas `GET`
  exitosas (excluye panel, admin, estáticos, salud, bots, prefetch y al
  superusuario) con la ruta sin query string, fecha/hora, país/ciudad de las
  cabeceras de Cloudflare y un hash diario HMAC para únicos; **no guarda IP ni
  User-Agent completos, no usa cookies ni servicios de terceros**. Se muestra
  también una tarjeta resumen en **Hoy**. Para ciudad/región hay que activar en
  Cloudflare **Managed Transform → Add visitor location headers**; `CF-IPCountry`
  suele llegar automáticamente. Sin cabecera se muestra «No disponible».
- **Archivos (`/panel/archivos/`):** análisis determinista sin IA de PDF,
  DOCX, XLSX, PPTX, CSV, texto, imágenes, ZIP e ICS: metadatos, extracción de
  texto, tablas, lista de ZIP y avisos (ejecutables, macros, PDF cifrados,
  discrepancias de tipo, posibles bombas ZIP). Los adjuntos de correo se
  analizan desde la copia local y las invitaciones `.ics` se importan al
  calendario.
- **Agenda:** contactos (CRUD, búsqueda, etiquetas, favoritos, autocompletado
  de remitentes), tareas (vencimiento, prioridad, filtros, vínculo a hilo y
  contacto) y calendario (mes y agenda, zona `America/Bogota`, exportar e
  importar `.ics`).
- **Webhooks:** `/panel/correo/webhooks/inbound/` recibe la copia cruda del
  Worker de Cloudflare firmada con HMAC-SHA256 (`MAIL_INBOUND_SECRET`);
  `/panel/correo/webhooks/resend/` verifica la firma Svix
  (`RESEND_WEBHOOK_SECRET`) y registra eventos y recepciones para la cuota.
- **Variables de Railway:** `RESEND_INBOX_API_KEY` (clave Full access solo
  servidor), `RESEND_INBOX_ID`, `MAIL_INBOUND_SECRET`,
  `RESEND_WEBHOOK_SECRET`; opcionales `RESEND_INBOX_ADDRESS`,
  `RESEND_DAILY_LIMIT`, `RESEND_MONTHLY_LIMIT`, `PRIVATE_MAIL_MAX_BYTES`
  (10 MiB), `PRIVATE_MAIL_RETENTION_DAYS` (30), `VISITAS_RETENCION_DIAS` (90)
  y `SESSION_WARN_SECONDS` (60).
- **Configuración externa:** pasos detallados en
  [`cloudflare/email-worker/README.md`](cloudflare/email-worker/README.md)
  (Inbox de Resend en modo forwarding, clave Full access, Worker de Cloudflare
  con doble reenvío, webhook de Resend y DMARC). Sin esas variables el panel
  muestra una guía de configuración y el resto de secciones sigue operativo.
- **Privacidad:** las copias locales de correo y adjuntos se guardan en
  `PRIVATE_MAIL_ROOT` (`/data/private_mail` en Railway), fuera de `/media/`
  público; no se sirven sin sesión de superusuario.
- **Limpieza:** `python manage.py limpiar_correo_privado --dias 30` borra las
  copias locales y adjuntos antiguos (no toca Resend ni tu correo personal).
  `python manage.py limpiar_visitas` aplica la retención de `VisitaPublica`
  (90 días por defecto; `--dias N` para cambiarla). Pueden programarse como
  cron en Railway o ejecutarse desde `railway ssh`.

### Idiomas (ES / EN)

- Español en `/`, `/perfil/`, `/docencia/`, `/trayectoria/`, `/proyectos/`,
  `/aprendamos/`, `/contacto/` y `/blog/`; inglés con los mismos slugs bajo
  `/en/`. El cambio de idioma está en el nav y conserva la página y la query
  actual (`?tema`, `?v`).
- Textos de la interfaz en `locale/en/LC_MESSAGES/django.po` (y `.mo`
  compilado, que es el que se commitea). Tras cambiarlos:

  ```bash
  python manage.py makemessages -l en --ignore=.venv
  # editar locale/en/LC_MESSAGES/django.po
  python manage.py compilemessages --ignore=.venv
  ```

- El contenido dinámico tiene campos `_en` en **Contenido del sitio**,
  **Proyectos**, **Experiencias**, **Formación**, **Certificaciones**,
  **Competencias técnicas**, **Contenidos de docencia**, **Temas/Videos de
  Aprendamos** y **Blog**. Si un campo en inglés está vacío, se muestra el texto
  en español. El contenido de la migración 0017 ya trae ambas traducciones.
- El CV en inglés se sirve desde el repositorio; si subes uno propio en
  `CV en inglés` y el archivo existe, tiene prioridad.
- `hreflang`, `canonical` y `<html lang>` se generan en `layout.html` por página.

### Modo claro y oscuro

El tema sigue la preferencia del sistema y el botón del nav la cambia; la
elección se guarda en `localStorage`. Todos los colores salen del bloque de
tokens al inicio de `portfolio/static/main.css` (`:root` para oscuro y
`html[data-theme="light"]` para claro).

Todo el CSS y el JS del sitio viven en dos archivos (`main.css` y `site.js`);
`main.css` reúne fuentes, tokens, base y componentes en una sola petición.
`collectstatic` usa `PortfolioManifestStaticFilesStorage`: Django añade un hash
de contenido al nombre de cada estático y WhiteNoise los sirve con caché
inmutable de un año, así que ya no hay que subir `ASSET_VERSION` ni usar `?v=`.
El manifiesto se regenera en cada despliegue porque `start.sh` ejecuta
`collectstatic`; en local conviene ejecutarlo tras cambiar CSS/JS.

### Diseño y accesibilidad

- [`DESIGN.md`](DESIGN.md) es el sistema bloqueado: tokens de `main.css`,
  tipografía, layout, componentes, movimiento y reglas de accesibilidad.
  [`PRODUCT.md`](PRODUCT.md) guarda el contexto de producto y
  `.impeccable/design.json` el sidecar de tokens/componentes.
- El mundo visual es **Darkroom** (sello de Hallmark en `main.css`): negro de
  imprenta, ámbar de cuarto oscuro, placas en gris y papel claro. No añadir
  sombras, radios, degradados ni un segundo acento sin actualizar `DESIGN.md`.
  El blur solo se usa en el dock y en el scrim del reproductor (ver la
  «Focus Blur Rule» en `DESIGN.md`).
- Fuentes autoalojadas en `portfolio/static/fonts/` mediante las reglas
  `@font-face` al inicio de `main.css` (subsets latin y latin-ext,
  `font-display: swap`, preload del display 200 y Barlow 400); sin peticiones
  a Google Fonts.
- Metadatos sociales y SEO: títulos y descripciones orientados al rol profesional (`Javier Henao | Ingeniero de Software y Docente de Tecnología` en Inicio), Open Graph con imagen 1200×630 (`static/portfolio/og-image.jpg`), `canonical`, `hreflang`, JSON-LD `WebSite` + `Person` con nombre alternativo (`Javier Henao Hernández`), `sitemap.xml` con alternates ES/EN y `lastmod`, `robots.txt`; páginas 404 y 500 propias.
- El hero es un Corridor compacto con una tira de contacto en el primer
  pantallazo: nombre contenido, frase a 54ch, disponibilidad editable con marca
  ámbar, dos acciones y el bloque **Trabajo destacado** con los tres proyectos
  visibles, cada uno con su contexto editable y flecha. El retrato va con borde
  hairline a la izquierda del bloque. En móvil (`≤40rem`) el nombre crece a
  ~21vw, los botones ocupan el ancho completo, el retrato baja a 96 px sobre el
  índice, el hero no fuerza altura de pantalla completa y el encabezado
  **Explora** queda libre por encima del dock. Debajo, el índice **Explora**
  (Docencia, Proyectos, Perfil, Trayectoria, Aprendamos, Blog cuando está
  activo, Contacto) lleva a las páginas interiores.
- Accesibilidad WCAG 2.2 AA: skip link, `aria-current="page"` en el dock y el
  footer, foco visible, resumen de errores con foco al enviar, panel de éxito
  enfocado, objetivos táctiles de 44 px en el dock, nav, wordmark y campos
  (32 px en enlaces de texto como «Ver proyecto»), foco nunca tapado por el
  dock (`scroll-padding-bottom` más `initFocusClearance` en `site.js`),
  `prefers-contrast`/`forced-colors`, y `prefers-reduced-motion` por componente
  (sin reglas globales de `0.01ms`).
- Movimiento (Darkroom 2.0): dock de páginas con magnificación bajo puntero o
  foco (`site.js`), pestañas de tema con crossfade (View Transitions) e
  indicador deslizante, título y marco que viajan de la tarjeta al reproductor
  (elemento compartido), scrim con blur de foco, squash del botón de tema,
  atracción magnética leve de los CTA del hero solo con puntero fino, barra de
  progreso en el botón de envío de Contacto y handoff tonal de las imágenes
  lazy de Proyectos. Todo el movimiento espacial está bajo
  `prefers-reduced-motion: no-preference` y se desactiva por JS; el blur del
  dock y del scrim tiene respaldo sólido y `prefers-reduced-transparency`.
  Los enlaces antiguos `/#perfil`, `/#contacto`, etc. redirigen a su página.
- Verificación: `python manage.py test` (incluye `tests_a11y.py`,
  `tests_audit.py`, `tests_contact.py`, `tests_i18n.py`, `tests_lessons.py`,
  `tests_professional.py` y `tests_training.py`), el `sloplint` de Hallmark,
  `axe-core` en navegador y el `audit_html.py` de la skill de accesibilidad.

### Seguridad y despliegue

- **CSP con nonce** (`django.middleware.csp.ContentSecurityPolicyMiddleware`):
  los scripts inline del tema y el JSON-LD llevan el nonce de Django; solo se
  permiten recursos propios, miniaturas `i.ytimg.com`, el iframe
  `youtube-nocookie.com` y `cdn.jsdelivr.net` para cargar Pyodide bajo demanda
  en la práctica Python (`wasm-unsafe-eval`). `style-src` permite
  `'unsafe-inline'` únicamente por el `<style>` mínimo del admin; el sitio no
  usa estilos inline.
- **HSTS** de un año sin `includeSubDomains` (CASIN vive en un subdominio
  aparte) y **Permissions-Policy** restrictiva para cámara, micrófono,
  geolocalización, pagos y USB.
- **Host canónico:** `CanonicalHostMiddleware` redirige con 301 el dominio
  `*.up.railway.app`, `www.javierhenao.com` y cualquier otro host a
  `https://javierhenao.com` conservando ruta y query; `/healthz/` y `/readyz/`
  quedan exentos para los chequeos de la plataforma.
- **Integridad y auditoría:** constraints en PostgreSQL (correo de contacto
  único sin distinguir mayúsculas, `fin >= inicio` en eventos, idempotencia de
  copias entrantes), transacciones con `select_for_update` en webhooks,
  envíos, borradores y agenda, y bitácora `Auditoria` append-only protegida por
  ORM y por un trigger PostgreSQL que bloquea `UPDATE`/`DELETE`. Se auditan
  envíos, descartes de borrador, firma, movimiento/etiquetado de hilos,
  descargas de adjuntos, copias entrantes y borrados de contactos/tareas/eventos.
- **HTTPS:** `SECURE_SSL_REDIRECT` se activa por defecto fuera de tests y
  desarrollo (`DEBUG=True` o `SECURE_SSL_REDIRECT=False` lo desactivan).
- **`SECRET_KEY`:** debe ser larga y aleatoria en Railway (variable ya
  configurada). `SECURE_HSTS_SECONDS` e `SECURE_HSTS_INCLUDE_SUBDOMAINS` son
  opcionales para ajustar HSTS.
- **robots.txt:** nuestra vista sirve el archivo limpio, pero Cloudflare puede
  anteponer su bloque gestionado con `Content-Signal` (directiva que Lighthouse
  marca como desconocida). Para servir solo el de la app, desactiva
  **Bot Preference Sync** en Cloudflare → dominio → **Security → Settings**.
- Páginas 404/500 propias; la 500 usa un handler que no consulta la base de
  datos, explica el fallo, ofrece reintento y correo de contacto, y comparte el
  nonce CSP.

### Arquitectura UI/UX

La experiencia de usuario, el contenido, los componentes, la accesibilidad y su
gobernanza están documentados en [`docs/ui-ux/`](docs/ui-ux/README.md)
(principios, mapa de información, voz y tono, catálogo de componentes,
checklist WCAG 2.2 AA/QA y decisiones). Se apoya en el sistema visual Darkroom
de [`DESIGN.md`](DESIGN.md) y el contexto de [`PRODUCT.md`](PRODUCT.md).

- **Confirmaciones accesibles:** las acciones con `data-confirm` usan un
  `<dialog>` nativo con título, consecuencia, **Cancelar** enfocado, `Esc` y
  retorno de foco; sin JS el formulario sigue enviándose.
- **Sesión avisada:** 15 min de inactividad con aviso 60 s antes
  (`SESSION_WARN_SECONDS`) y **Extender sesión**
  (`POST /panel/sesion/extender/`). La actividad real sincroniza la sesión del
  servidor de forma silenciosa y limitada; la inactividad real cierra la sesión.
- **Formularios del panel:** parciales `_field.html` y `_form_errors.html` con
  etiquetas, ayuda (`aria-describedby`), errores (`aria-invalid`, `role=alert`)
  y resumen de errores enfocado que enlaza a cada campo.
- **Login:** botón mostrar/ocultar contraseña accesible y error genérico
  asociado al campo.
- **Impresión:** `@media print` oculta cabecera, dock, footer, botones, barras
  laterales y avisos; el contenido se imprime limpio.
- **QA automatizado:** `scripts/a11y_test.py` ejecuta **axe-core** (WCAG 2.2
  AA) y comprobaciones Playwright sobre páginas públicas ES/EN y del panel
  (crea y elimina un superusuario temporal en local), incluyendo overflow
  320–1440 px, zoom 200 %, movimiento reducido, confirmación y aviso de sesión.
  CI falla ante violaciones `serious`/`critical`. Core Web Vitals/Lighthouse se
  revisan en local según [`docs/ui-ux/accesibilidad-qa.md`](docs/ui-ux/accesibilidad-qa.md);
  sin analítica de terceros ni rastreo: solo el registro propio de visitas
  descrito arriba, visible en el panel privado.

### Diagnóstico

- `GET /healthz/` es el **liveness** de Railway: devuelve `{"status": "ok"}` sin
  consultar la base de datos ni servicios lentos.
- `GET /readyz/` es el **readiness**: comprueba PostgreSQL con `SELECT 1` y
  devuelve `200 {"status": "ok"}` o `503 {"status": "error"}`. Ninguno expone
  motor de base de datos ni detalles de almacenamiento.

## Comprobaciones

```bash
ruff check .
python manage.py makemigrations --check --dry-run
python manage.py check
python manage.py check --deploy
pytest --cov --cov-report=term-missing
pip-audit -r requirements.txt --ignore-vuln CVE-2026-137940
playwright install chromium
python scripts/smoke_test.py http://127.0.0.1:8000
python scripts/a11y_test.py http://127.0.0.1:8000
```

`manage.py test` sigue funcionando como alternativa a `pytest` (ambos usan
PostgreSQL real; define `DATABASE_URL` y `SECRET_KEY` en `.env` o en el
entorno). El smoke test necesita el servidor levantado y haber ejecutado
`migrate` y `collectstatic` antes.

`pip-audit` ignora solo `CVE-2026-137940` (Pillow 13.0.0): todavía no existe
una versión corregida publicada y afecta a `ImageMath`, que la app no usa.
Revisa el aviso cuando Pillow publique un parche. `manage.py check --deploy`
solo debe mostrar `W005` y `W021` (HSTS sin `includeSubDomains`/`preload`,
intencional por el subdominio CASIN).

El smoke test Playwright recorre las 14 rutas públicas ES/EN en escritorio y
móvil (sin overflow, sin errores de consola, footer y dock despejados), el
tema persistente, la validación del correo de contacto y `/healthz/`; no envía
correos ni modifica datos.

El repositorio incluye CI en [`.github/workflows/ci.yml`](.github/workflows/ci.yml):
levanta PostgreSQL 17 como servicio y ejecuta `ruff check`,
`makemigrations --check`, `manage.py check`, `pytest` con cobertura mínima del
85 %, `pip-audit`, el smoke test Playwright y `scripts/a11y_test.py`
(axe-core + Playwright) en cada push a `main` y en cada pull request. El workflow
[`.github/workflows/backup-postgres.yml`](.github/workflows/backup-postgres.yml)
programa el respaldo diario cuando están configurados los secretos de backup.
