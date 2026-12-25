# Portafolio personal — Django

Portafolio y blog personal desarrollado con Django y desplegado en Railway.

## Stack

- Python 3.13 + Django 6
- PostgreSQL (Railway) o SQLite
- Gunicorn + WhiteNoise
- Tema claro y oscuro con preferencia guardada en el navegador

## Desarrollo local

```bash
uv venv --python 3.13
source .venv/bin/activate
uv pip install -r requirements.txt

cp .env.example .env          # ajusta SECRET_KEY y DEBUG=True
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Sin `DATABASE_URL` la aplicación usa `db.sqlite3`, así que no necesitas
PostgreSQL para trabajar localmente. Las migraciones de datos crean los
proyectos y el primer post de ejemplo.

## Despliegue en Railway

El arranque lo hace [`start.sh`](start.sh): aplica migraciones, ejecuta
`collectstatic`, crea el superusuario si hace falta y levanta Gunicorn en
`0.0.0.0:$PORT`. `Procfile` y `railway.json` apuntan a ese script.

Variables de entorno recomendadas en el servicio:

| Variable                      | Valor                                                        |
| ----------------------------- | ------------------------------------------------------------ |
| `SECRET_KEY`                  | Clave larga y aleatoria (obligatoria)                        |
| `DEBUG`                       | `False`                                                      |
| `DATABASE_URL`                | Referencia `${{Postgres.DATABASE_URL}}` (recomendado)        |
| `DJANGO_SUPERUSER_USERNAME`   | Usuario del admin que se crea al arrancar                    |
| `DJANGO_SUPERUSER_PASSWORD`   | Contraseña de ese usuario                                    |
| `DJANGO_SUPERUSER_EMAIL`      | Correo del usuario                                           |

`ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS` detectan el dominio de Railway
(`RAILWAY_PUBLIC_DOMAIN`) y el dominio propio `javierhenao.com`.

### Persistencia de datos (importante)

Si no hay PostgreSQL ni volumen, Railway usa un disco efímero y **lo que se
edite en `/admin` se pierde en cada despliegue**. Hay dos formas de evitarlo:

1. **PostgreSQL** (recomendado): conecta el servicio de Postgres y referencia
   `DATABASE_URL = ${{Postgres.DATABASE_URL}}` en las variables del servicio
   web. Los datos quedan en la base.
2. **Volumen de Railway**: añade un volumen al servicio con mount path
   `/data`. Railway inyecta `RAILWAY_VOLUME_MOUNT_PATH`; la app guarda ahí
   `db.sqlite3` y los medios. En el primer arranque copia las imágenes del
   repositorio al volumen; los archivos subidos desde `/admin` se conservan.

El proyecto usa PostgreSQL si existe `DATABASE_URL` (o `DATABASE_PUBLIC_URL`,
o las variables `PGHOST`/`PGUSER`/…). En caso contrario cae en SQLite dentro
de `RAILWAY_VOLUME_MOUNT_PATH` o, si no hay volumen, en el directorio de la
app.

## Contenido editable

Desde `/admin/` se gestiona todo el contenido visible sin tocar código:

- **Contenido del sitio** (fila única): nombre, cargo, retrato, frase de
  portada, bio, ficha del perfil (rol, formación, especialidad, en curso y
  enfoque), introducción de proyectos, texto y PDF del CV y meta descripción.
  Deja vacía una fila de la ficha para ocultarla.
- **Proyectos**: título, descripción, imagen y enlace (con título y descripción en inglés).
- **Experiencias** y **Certificaciones**: la sección Trayectoria de la home; se editan como listas.
- **Temas de Aprendamos** y **Videos de Aprendamos**: la sección Aprendamos (clases gratuitas en video). Ver más abajo.
- **Blog**: entradas con fecha, imagen y contenido (con título y descripción en inglés). El enlace Blog del nav está oculto por defecto (`Contenido del sitio → Mostrar Blog en la navegación`); actívalo cuando haya entradas reales.
- **Mensajes de contacto**: copia de cada mensaje recibido, estado del envío y acción para reenviar.
- **Contenido del sitio**: incluye habilidades, idiomas, perfiles GitHub/LinkedIn y la configuración de Aprendamos (interruptor, introducción ES/EN y canal de YouTube), que alimentan Trayectoria, Contacto, Aprendamos y el JSON-LD `Person`.

Los botones «Descargar CV» usan el PDF subido; si no hay ninguno, sirven el
del repositorio (`portfolio/static/portfolio/Javier_Henao_Software_Cybersecurity_CV.pdf`).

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
4. La miniatura se toma de YouTube (`i.ytimg.com`); no se suben imágenes, así
   los videos no dependen del disco efímero de Railway. Si la miniatura no
   carga, queda el marco con el botón de play.
5. La sección, el enlace del nav/dock/footer, la página y su entrada en
   `sitemap.xml` aparecen en cuanto hay **al menos un video publicado** y el
   interruptor `Mostrar Aprendamos` está activo (`Contenido del sitio`). El
   bloque del home muestra los tres primeros videos; el catálogo muestra todos
   con filtros por tema.

El reproductor es un `<dialog>` nativo: el iframe de YouTube (`youtube-nocookie.com`)
solo se crea al abrir y se elimina al cerrar (corta el audio), se abre con
`?v=<slug>` para enlazar un video concreto y respeta Esc, clic fuera y foco.
Sin JavaScript, las tarjetas de la página enlazan directo a YouTube y todos los
videos quedan visibles.

### Contacto

La sección `#contacto` de la home envía un correo al `contact_email` del
contenido del sitio (por defecto `contacto@javierhenao.com`) y muestra el
WhatsApp y el correo directos. El envío usa la **API HTTPS de Resend**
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

### Idiomas (ES / EN)

- Español en `/`, `/aprendamos/` y `/blog/`; inglés en `/en/`,
  `/en/aprendamos/` y `/en/blog/`. El cambio de idioma está en el nav y conserva
  la página actual.
- Textos de la interfaz en `locale/en/LC_MESSAGES/django.po` (y `.mo`
  compilado, que es el que se commitea). Tras cambiarlos:

  ```bash
  python manage.py makemessages -l en --ignore=.venv
  # editar locale/en/LC_MESSAGES/django.po
  python manage.py compilemessages --ignore=.venv
  ```

- El contenido dinámico tiene campos `_en` en **Contenido del sitio**,
  **Proyectos**, **Temas/Videos de Aprendamos** y **Blog**. Si un campo en
  inglés está vacío, se muestra el texto en español. Los proyectos y el post
  inicial ya traen traducción; los nuevos se traducen desde el admin.
- El CV en inglés es opcional (`CV en inglés` en el admin); si está vacío se
  sirve el PDF en español.
- `hreflang` y `<html lang>` se generan en `layout.html`.

### Modo claro y oscuro

El tema sigue la preferencia del sistema y el botón del nav la cambia; la
elección se guarda en `localStorage`. Todos los colores salen de
`portfolio/static/tokens.css` (bloque `:root` para oscuro y
`html[data-theme="light"]` para claro).

Al cambiar CSS o JS, sube `ASSET_VERSION` en `django_portfolio/settings.py`
(o define la variable `ASSET_VERSION`): las URLs llevan `?v=` para romper la
caché del navegador.

### Diseño y accesibilidad

- [`DESIGN.md`](DESIGN.md) es el sistema bloqueado: tokens de `tokens.css`,
  tipografía, layout, componentes, movimiento y reglas de accesibilidad.
  [`PRODUCT.md`](PRODUCT.md) guarda el contexto de producto y
  `.impeccable/design.json` el sidecar de tokens/componentes.
- El mundo visual es **Darkroom** (sello de Hallmark en `main.css`): negro de
  imprenta, ámbar de cuarto oscuro, placas en gris y papel claro. No añadir
  sombras, radios, degradados ni un segundo acento sin actualizar `DESIGN.md`.
  El blur solo se usa en el dock y en el scrim del reproductor (ver la
  «Focus Blur Rule» en `DESIGN.md`).
- Fuentes autoalojadas en `portfolio/static/fonts/` (`fonts.css`, subsets latin y
  latin-ext, `font-display: swap`, preload del display 200 y Barlow 400); sin
  peticiones a Google Fonts.
- Metadatos sociales y SEO: Open Graph con imagen 1200×630 (`static/portfolio/og-image.jpg`), `canonical`, `hreflang`, JSON-LD `Person`, `sitemap.xml` con alternates ES/EN, `robots.txt`; páginas 404 y 500 propias.
- El hero es un Corridor con una tira de contacto en el primer pantallazo:
  retrato de 200 px con el rol y el índice de los tres proyectos;
  en móvil se apila un retrato de 160 px arriba y el índice abajo.
- Accesibilidad WCAG 2.2 AA: skip link, `aria-current` en el blog, foco visible,
  resumen de errores con foco al enviar, panel de éxito enfocado, objetivos
  táctiles de 44 px en el nav, `prefers-contrast`/`forced-colors`, y
  `prefers-reduced-motion` por componente (sin reglas globales de `0.01ms`).
- Movimiento (Darkroom 2.0): dock de secciones con magnificación y scroll spy
  en el home (`site.js`), pestañas de tema con crossfade (View Transitions),
  título y marco que viajan de la tarjeta al reproductor (elemento compartido) y
  scrim con blur de foco. Todo el movimiento espacial está bajo
  `prefers-reduced-motion: no-preference` y se desactiva por JS; el blur del
  dock y del scrim tiene respaldo sólido y `prefers-reduced-transparency`.
- Verificación: `python manage.py test` (incluye `tests_a11y.py` y
  `tests_training.py`), el `sloplint` de Hallmark, `axe-core` en navegador y el
  `audit_html.py` de la skill de accesibilidad.

### Diagnóstico

`GET /healthz/` devuelve `{"status": "ok", "database": "sqlite3"}` (o `503`
si la base no responde).

## Comprobaciones

```bash
python manage.py check --deploy
```
