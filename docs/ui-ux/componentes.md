# Catálogo de componentes

Tokens y reglas visuales: [`DESIGN.md`](../../DESIGN.md). Los estilos viven en
`portfolio/static/main.css` (sitio público + tokens) y
`correo/static/correo/panel.css` (panel privado, que reutiliza los tokens).
Todos los componentes respetan foco visible (`:focus-visible`), contraste AA y
`prefers-reduced-motion`.

## Fundamentos

- **Tokens de color:** `--color-paper*`, `--color-ink*`, `--color-muted`,
  `--color-rule`, `--color-accent*`, `--color-focus`, `--color-error`,
  `--color-success`, `--color-info`, `--color-warning` (los dos últimos con
  variantes oscura/clara).
- **Tipografía:** `--font-display` (Sofia Sans Extra Condensed), `--font-body`
  (Barlow), `--font-mono`; escala `--text-xs`…`--text-3xl` y fluidas
  `--text-display*`.
- **Espaciado:** escala de 4/8 px `--space-2xs`…`--space-4xl`.
- **Movimiento:** `--dur-micro` (120 ms), `--dur-short` (220 ms),
  `--dur-view` (320 ms), `--ease-out`, `--ease-in`, `--ease-in-out`.
- **Capas:** `--z-dropdown`, `--z-sticky`, `--z-sticky-nav`, `--z-modal`,
  `--z-toast`, `--z-tooltip`.

## Componentes

| Componente | Clases / selector | Estados | Accesibilidad y notas |
|---|---|---|---|
| Skip link | `.skip-link` | normal, focus | Visible al recibir foco; primer elemento del `body`; apunta a `#contenido` / `#panel-main` con `tabindex="-1"`. |
| Cabecera pública | `.site-header`, `.site-nav` | normal, scrolled | `header` semántico; tema, idioma, acceso y CV con nombres accesibles. Se oculta al imprimir. |
| Dock público | `.section-dock`, `.dock-item` | normal, hover, focus, `aria-current="page"` | `nav` con etiqueta; iconos decorativos `aria-hidden="true"`; foco con `scroll-padding-bottom`. Se oculta al imprimir. |
| Menú de panel | `.panel-nav a` | normal, hover, focus, `aria-current="page"` | Enlace real con `aria-current`; altura mínima 44 px. |
| Botón | `.btn`, `.btn--primary`, `.btn--sm`, `.btn--block`, `.btn--danger` | default, hover, focus, active, disabled, loading | `type` explícito; nunca `div`; en envío se deshabilita y conserva texto/progreso; `disabled` con opacidad y `cursor: not-allowed`. |
| Enlace de texto | `.panel-link`, `.panel-link--danger`, enlaces de contenido | normal, visited, hover, focus | Subrayado; no depende solo del color; texto descriptivo. |
| Campo de texto / textarea / select | `.panel-field`, `input`, `select`, `textarea` | default, focus, filled, error, disabled, readonly | `<label for>`, ayuda con `id` y `aria-describedby`, error con `role="alert"` y `aria-invalid="true"` vía `{% panel_field %}`. |
| Checkbox / radio | `.panel-check`, `.attach-toggle` | unchecked, checked, focus, disabled | Etiqueta clicable completa; agrupados en `fieldset`/`legend` cuando son opciones relacionadas. |
| Resumen de errores | `.panel-form-errors`, `[data-form-errors]` | visible al fallar | `role="alert"`, `tabindex="-1"`, foco automático al cargar; lista de enlaces a cada campo inválido; conserva los valores enviados. |
| Alerta / mensaje | `.panel-alert`, `.panel-alert--error`, `--info`, `--success`, `--warning`, `.panel-error` | info, success, warning, error | `role="alert"` para errores; mensajes flash en `role="status"` + `aria-live="polite"`. |
| Tarjeta | `.panel-card`, `.email-card`, `.thread-row` | default, hover, seleccionada/unread | Superficies con borde hairline; sin sombras decorativas; `min-width: 0` en hijos flex/grid. |
| Fila de hilo / borrador | `.thread-row`, `.thread-row-shell`, `.draft-actions` | leído/no leído, hover, acciones | Enlace principal + formularios de acción separados (HTML válido); en Papelera botón **Ocultar**. |
| Badge | `.badge`, `.badge--accent`, `.badge--muted`, `.badge--danger` | estático | Texto además de color; no es la única señal de estado. |
| Diálogo | `<dialog class="panel-dialog">`, `.panel-dialog--confirm` | abierto, cerrado, confirmación, destructivo | `<dialog>` nativo con `showModal()`, título y descripción asociados, `Esc` cierra, foco inicial en **Cancelar** en acciones destructivas y retorno de foco al disparador. |
| Confirmación de acción | `form[data-confirm]` + `[data-confirm-dialog]` | pendiente, abierto, confirmado, cancelado | El texto de `data-confirm` explica la consecuencia; el botón confirma con el verbo del disparador; sin JS el formulario sigue funcionando. |
| Aviso de sesión | `[data-session-warning]` | oculto, visible, extendiendo, extendido, error | Aviso no modal 60 s antes de expirar; texto anunciado con `role="status"`, cuenta atrás visual, botones **Extender sesión** y **Cerrar sesión ahora**. |
| Visor de imágenes remotas | `.email-remote-bar`, `[data-show-images]` | bloqueado, cargando, visible, error | Las imágenes remotas se cargan solo a petición mediante proxy autenticado; botón con texto explícito. |
| Etiquetas / chips | `.label-chip`, `.label-dot`, `.label-checks` | normal, seleccionada | Texto + punto de color; checkboxes reales. |
| Timeline de correo | `.email-timeline` | paso pendiente, info, ok, error | Lista semántica; estado con texto e icono, no solo color. |
| Cuota | `.quota-*` | ok, aviso, crítico, agotado | Valores numéricos con `tabular-nums`; estado con texto; enlace para actualizar. |
| Visitas | `.visitas-metrics`, `.visitas-mini`, `.visitas-table`, `.visitas-rank`, `.panel-tabs` | vacío, con datos, filtros, paginado | Solo panel privado; `dl` con contadores `tabular-nums`, tabla con `caption` y `scope="col"`, enlaces de periodo con `aria-current="page"`, nota de privacidad y retención visible. |
| Firma de correo | `.signature-preview`, `.signature-canvas` | preview, guardada, oculta | Vista previa en vivo; iconos PNG con `alt`; reordenar enlaces con ↑/↓ y estado `aria-live`. |
| Archivos y adjuntos | `.attachment-list`, `.attachment-item`, `.attach-box` | vacío, cargado, error, analizado | Tamaño permitido visible; nombre del archivo escapado; análisis determinista; descargas auditadas. |
| Tabs | `.panel-tabs`, `.panel-tab`, `.is-active` | activa, inactiva, hover, focus | Enlaces reales con `aria-current="page"`; no sustituyen la acción primaria. |
| Calendario | `.calendar-grid`, `.calendar-cell` | día normal, hoy, fuera de mes, con eventos | Tabla/cuadrícula con encabezados; eventos enlazados; navegación por URL (`anio`, `mes`). |
| Estado vacío | `.panel-empty`, `.empty-state` | vacío, sin resultados | Explica por qué está vacío y ofrece la siguiente acción o enlace para limpiar filtros. |
| Login | `.panel-login`, `.password-field` | default, error, bloqueado, expirado, cargando | Etiquetas visibles, `autocomplete`, botón mostrar/ocultar contraseña con `aria-pressed`, error genérico asociado con `aria-describedby`. |
| Skeleton / carga | `[aria-busy="true"]`, `.panel-loading` | cargando | Reserva espacio; no se usa como sustituto de un estado de error real. |
| Iconos | SVG inline con `aria-hidden="true"` | — | Decorativos ocultos a AT; si son la única información llevan `aria-label` o texto visible. |

## Reglas para nuevos componentes

- Reutilizar tokens y clases existentes antes de crear variantes.
- Documentar propósito, anatomía, variantes, estados, accesibilidad y contenido.
- Incluir estados vacío, carga, error y éxito cuando el componente los tenga.
- Probar teclado, foco, zoom 200 %, móvil y `prefers-reduced-motion`.
- Si se repite tres veces sin clase común, extraerlo y documentarlo aquí.
