# Decisiones de diseño y deuda

Registro breve de decisiones UI/UX tomadas al adoptar
`arquitectura-ui-ux-general.md`. Las decisiones visuales de marca siguen en
[`DESIGN.md`](../../DESIGN.md).

## Decisiones

| Fecha | Decisión | Motivo | Consecuencia |
|---|---|---|---|
| 2026-12-30 | Adoptar `docs/ui-ux/` como gobierno de experiencia sin reemplazar Darkroom/Hallmark. | El proyecto ya tiene identidad visual madura y documentada; la guía aporta procesos, contenido, estados y QA. | Se preservan tokens, tipografía y componentes visuales; los cambios se limitan a brechas reales. |
| 2026-12-30 | Sin analítica de terceros ni rastreadores; visitas públicas de primera parte visibles solo en el panel (sustituye la decisión inicial de no registrar visitas). | El propietario pidió contador, país/ciudad y fecha/hora de visitantes; se hace sin cookies, sin IP/User-Agent almacenados y sin servicios externos. | `VisitaPublica` guarda ruta pública, fecha/hora, país/ciudad de cabeceras Cloudflare y hash diario HMAC; middleware solo en páginas públicas; retención de 90 días con `limpiar_visitas`. |
| 2026-12-30 | Confirmaciones destructivas con `<dialog>` nativo y mejora progresiva. | Reemplaza `window.confirm()`, que no permite explicar consecuencias ni controlar foco/estilo. | Sin JS el formulario sigue enviándose; con JS se muestra título, consecuencia y botón con verbo, Cancelar enfocado y retorno de foco. |
| 2026-12-30 | Mantener cierre por inactividad de 15 min y añadir aviso + **Extender sesión**. | Seguridad del panel sin perder sesión mientras el usuario trabaja. | Aviso 60 s antes (configurable con `SESSION_WARN_SECONDS`), endpoint `POST /panel/sesion/extender/` y sincronización silenciosa limitada cuando hay actividad real. |
| 2026-12-30 | Formularios del panel con parciales `_field.html` y `_form_errors.html`. | Unificar etiquetas, ayuda, `aria-invalid`, `aria-describedby`, resumen de errores y foco. | Los formularios conservan datos y mejoran lectores de pantalla; el servidor sigue siendo autoritativo. |
| 2026-12-30 | Ocultar en Papelera/Borradores es reversible desde admin; Descartar sigue siendo definitivo. | Evitar pérdida accidental de correos y borradores. | `CorreoOculto` y `BorradorCorreo.oculto`; contadores y búsquedas excluyen lo oculto; acciones de admin auditadas. |
| 2026-12-30 | `axe-core` en CI; Lighthouse/Core Web Vitals documentado como comprobación local. | Detectar regresiones graves de accesibilidad sin añadir un servicio externo ni umbrales ruidosos de rendimiento. | CI falla con violaciones `serious`/`critical`; rendimiento se revisa manualmente antes de releases relevantes. |

## Deuda de diseño conocida y prioridad

| Deuda | Impacto | Prioridad | Plan |
|---|---|---|---|
| `window.confirm()` en acciones del panel | Confirmaciones sin explicar consecuencias ni control de foco | Alta | Resuelto en esta iteración con diálogo reutilizable. |
| Sin aviso previo de expiración de sesión | El usuario puede perder lo que estaba escribiendo | Alta | Resuelto en esta iteración con aviso + extender. |
| Formularios del panel sin resumen de errores ni ARIA consistente | Errores menos claros con lector de pantalla | Alta | Resuelto en esta iteración con parciales de campo/errores. |
| Sin pruebas axe-core en CI | Regresiones de accesibilidad no detectadas | Alta | Resuelto en esta iteración con `scripts/a11y_test.py`. |
| Sin estilos de impresión | Se imprimen navegación, dock y botones | Media | Resuelto en esta iteración con `@media print`. |
| Algunos estilos de componentes siguen duplicados entre `main.css` y `panel.css` | Mantenimiento y riesgo de divergencia visual | Media | Tokens compartidos y clases alineadas; extracción completa de todos los componentes queda pendiente si crece el panel. |
| Sin tema oscuro/claro independiente por panel | El panel sigue la preferencia global del navegador | Baja | Mantener consistencia con el sitio; revisar si se necesita preferencia separada. |
| Sin historial visual de cambios de diseño | Las decisiones se dispersan | Baja | Este registro y `DESIGN.md` como fuentes; añadir ADR numeradas si crece el equipo. |
