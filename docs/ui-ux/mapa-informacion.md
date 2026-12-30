# Arquitectura de información y flujos

## Mapa del sitio público

| Ruta ES | Ruta EN | Contenido | Navegación |
|---|---|---|---|
| `/` | `/en/` | Inicio: hero, Explora, avance de Aprendamos | Dock (Inicio, `aria-current`) |
| `/perfil/` | `/en/perfil/` | Perfil, ficha y competencias | Dock |
| `/docencia/` | `/en/docencia/` | Áreas, docencia virtual, formación y experiencia docente | Dock |
| `/trayectoria/` | `/en/trayectoria/` | Experiencia, formación y certificaciones | Dock |
| `/proyectos/` | `/en/proyectos/` | Catálogo de proyectos | Dock |
| `/aprendamos/` | `/en/aprendamos/` | Catálogo o “Próximamente” | Dock (si está activo) |
| `/aprendamos/<slug>/` | `/en/aprendamos/<slug>/` | Clase: video, pasos, archivos, editor | Enlace desde el catálogo |
| `/contacto/` | `/en/contacto/` | Formulario y vías directas | Dock |
| `/blog/` y `/blog/<id>` | `/en/blog/…` | Blog (oculto hasta activarlo) | Dock/footer solo si `show_blog` |
| `/admin/` | — | Django admin | Enlace contextual del panel |
| `/healthz/`, `/readyz/` | — | Liveness y readiness | Solo plataforma |
| 404 / 500 | — | Errores con salida útil y contacto | — |

La cabecera pública es mínima: marca, tema, idioma, Acceso al panel y CV. El
footer agrupa páginas y enlaces externos. El dock inferior marca la página actual
con `aria-current="page"`.

## Mapa del panel privado (`/panel/`)

| Ruta | Función | Acceso |
|---|---|---|
| `/panel/login/` | Acceso de superusuario; aviso de bloqueo o sesión expirada | Público (noindex) |
| `/panel/` | Hoy: correo reciente, cuota, tarjeta de visitas, tareas y eventos | Superusuario |
| `/panel/visitas/` | Visitas públicas: contadores, únicos del día, países/ciudades y tabla por periodo (`7/30/90/todo`) | Superusuario |
| `/panel/correo/` | Bandeja: carpetas, etiquetas, búsqueda y filtros en URL | Superusuario |
| `/panel/correo/hilo/<id>/` | Hilo, línea de tiempo, acciones y etiquetas | Superusuario |
| `/panel/correo/redactar/` (y responder/reenviar) | Compositor, firma, adjuntos, borrador automático | Superusuario |
| `/panel/contactos/` y formularios | CRUD de contactos y remitentes | Superusuario |
| `/panel/tareas/` | Filtros de tareas, crear/editar/alternar/eliminar | Superusuario |
| `/panel/calendario/` | Mes, próximos eventos, ICS | Superusuario |
| `/panel/archivos/` | Análisis determinista de archivos y adjuntos | Superusuario |
| `/panel/correo/etiquetas/` | Gestión de etiquetas de Resend | Superusuario |
| `/panel/correo/firma/` | Edición/preview de firma (POST) | Superusuario |
| `/panel/correo/cuota/` | JSON de cuota (`refresh=1`) | Superusuario |
| `/panel/sesion/extender/` | Renueva la sesión deslizante (POST) | Superusuario |
| Webhooks Resend/Worker | Entrada firmada de eventos | Firma HMAC/Svix |

## Reglas de URL y orientación

- URLs legibles y estables; español en la raíz e inglés bajo `/en/`.
- Filtros del panel (`carpeta`, `etiqueta`, `q`, `sin_leer`, `filtro`,
  `anio`, `mes`) viven en la URL y se conservan al volver desde un detalle
  cuando aplica.
- Las rutas privadas no llevan datos sensibles en el path; el panel añade
  `X-Robots-Tag: noindex, nofollow, noarchive` y `Cache-Control: private, no-store`.
- Cada vista tiene salida visible: “Volver”, “Cancelar”, migas contextuales
  (“← Bandeja”, “← Contactos”) o enlace al inicio en login/404/500.
- `/healthz/` y `/readyz/` quedan exentos del redirect al host canónico.

## Flujos críticos

### 1. Contacto público
Entrada en `/contacto/` → validación en vivo y en servidor → si falla, resumen
de errores enfocado + errores por campo conservando datos → si funciona,
redirección `?enviado=1` con panel de éxito enfocado. Antispam por honeypot y
límite de 60 s por sesión.

### 2. Leer y responder correo (panel)
Bandeja → abrir hilo (se marca leído, se registra `leido_panel`) → Responder /
Reenviar → compositor con borrador local automático → Enviar (validación de
destinatarios y cuerpo) → confirmación y redirección al hilo o bandeja. Si
Resend falla, se conserva el borrador local y se muestra el error.

### 3. Ocultar y recuperar
Papelera/Borradores → **Ocultar** (no borra; desaparece de lista, búsqueda y
contador) → aviso con enlace a `/admin/` → **Reactivar** u ocultar de nuevo
desde `CorreoOcultoAdmin` o `BorradorCorreoAdmin`. “Descartar” es la única
eliminación definitiva de un borrador y pide confirmación con consecuencia.

### 4. Sesión privada
Login → panel con sesión deslizante de 15 min → aviso 60 s antes de expirar con
**Extender sesión** (renueva en servidor) o **Cerrar sesión ahora** → si no se
extiende, logout automático y login con mensaje `?expirado=1`. La actividad
real del usuario sincroniza la sesión del servidor de forma silenciosa y
limitada; la inactividad real no la renueva.

### 5. Sesión expirada / sin permisos
Tras expirar, cualquier ruta privada redirige al login sin mostrar datos; un
usuario autenticado no superusuario recibe `403` con explicación.
