# Principios UX, perfiles y métricas

## Perfiles y permisos

| Perfil | Puede hacer | Validación |
|---|---|---|
| Visitante | Leer páginas públicas ES/EN, descargar CV, ver clases, enviar el formulario de contacto. | Formulario validado en servidor; sin acceso a `/panel/` ni `/admin/`. |
| Superusuario | Todo lo anterior y gestionar el panel privado (`/panel/`) y Django admin (`/admin/`): correo, agenda, contactos, tareas, archivos, firmas, auditoría y contenido del sitio. | Sesión de Django compartida con `/admin/`; `superuser_required` en cada vista del panel; `django-axes` bloquea fuerza bruta; cierre por inactividad de 15 min con aviso previo. |

No hay roles intermedios. La UI oculta lo que no aplica al visitante (por
ejemplo, el contador de no leídos solo aparece si tiene valor), pero el servidor
siempre valida permisos y datos.

## Principios UX del producto

1. **La acción principal es evidente.** Cada página pública tiene una acción
   clara (descargar CV, ver clases, escribir) y cada pantalla del panel tiene un
   objetivo único (Hoy, Bandeja, Redactar, Calendario…).
2. **Nunca se pierden datos por un error.** El compositor autoguarda borradores;
   los formularios conservan lo escrito tras un error; las acciones destructivas
   se confirman o se pueden ocultar sin eliminar.
3. **Nada se elimina sin salida.** Papelera y borradores se pueden ocultar y
   reactivar desde el admin; “Descartar” es la única eliminación definitiva y
   siempre se confirma con consecuencia explícita.
4. **El sistema explica qué pasó y qué sigue.** Errores con causa y corrección,
   estados vacíos accionables, mensajes flash tras cada acción y sesión avisada
   antes de expirar.
5. **Accesible por defecto, no como extra.** WCAG 2.2 AA como piso: teclado,
   foco visible, contraste, zoom, movimiento reducido y semántica correcta.
6. **Consistencia sobre novedad.** Un solo sistema visual Darkroom, un solo
   patrón de campos/alertas/diálogos y un solo término por concepto.

## Tareas críticas

- **Visitante:** entender el perfil en menos de un minuto → descargar el CV,
  ver una clase o enviar un mensaje.
- **Superusuario:** revisar correo y cuota → leer/responder un hilo → ocultar lo
  que ya no necesita ver; crear contactos, tareas y eventos; analizar adjuntos.
- **Superusuario (administración):** reactivar correos/borradores ocultos,
  editar firma y contenido del sitio, revisar auditoría.

## Métricas de experiencia

Sin analítica de terceros ni cookies de rastreo. Las visitas públicas se
registran en PostgreSQL de primera parte (ruta, fecha/hora, país/ciudad de
Cloudflare y hash diario, sin IP ni User-Agent completos) y solo se ven en
`/panel/visitas/`. Las métricas de calidad se verifican en CI y revisión manual:

| Métrica | Objetivo | Cómo se comprueba |
|---|---|---|
| Violaciones de accesibilidad | 0 `serious`/`critical` | `scripts/a11y_test.py` con axe-core sobre rutas públicas y del panel |
| Desbordamiento horizontal | 0 en 320, 390, 768, 1024 y 1440 px | Smoke y prueba de accesibilidad con Playwright |
| Tasa de finalización de tarea | Flujos críticos completados en escritorio y móvil | `scripts/smoke_test.py` + pruebas E2E del panel |
| Errores de validación conservan datos | 100 % de formularios revisados | Pruebas Django y Playwright |
| Foco y teclado | Sin trampas; foco visible y retorno al cerrar diálogos | Pruebas de teclado en Playwright + revisión manual |
| Cierre por inactividad | Aviso antes de los 15 min y cierre seguro | Pruebas de endpoint, JS y revisión manual |
| Core Web Vitals | LCP ≤ 2,5 s, CLS ≤ 0,1, INP ≤ 200 ms (móvil) | Comprobación local documentada con Lighthouse; no bloquea CI |
| Defectos de accesibilidad manuales | 0 abiertos por release | Checklist de `accesibilidad-qa.md` |

No se inventan métricas de negocio (conversiones, clientes, testimonios). Las
visitas públicas son la única medición de tráfico: no hay scripts de terceros,
no se guardan IP ni User-Agent completos y la retención es de 90 días por
defecto (`VISITAS_RETENCION_DIAS`, comando `limpiar_visitas`). No se incluyen
datos sensibles ni query strings en las rutas registradas.
