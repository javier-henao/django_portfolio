# Accesibilidad y QA

Base mínima: **WCAG 2.2 nivel AA**. El objetivo es que el sitio público y el
panel privado sean usables con teclado, lector de pantalla, zoom y movimiento
reducido, sin depender de un ratón ni de animaciones.

## Checklist técnico

- [x] `lang` correcto en `<html>` (`es` / `en`).
- [x] Un solo `<h1>` por página y jerarquía de encabezados coherente.
- [x] Landmarks semánticos: `header`, `nav`, `main`, `footer`.
- [x] Enlace “Saltar al contenido” visible al recibir foco.
- [x] Foco visible (`:focus-visible`) en todos los interactivos.
- [x] Navegación completa por teclado, sin trampas de foco.
- [x] Diálogos con `<dialog>` nativo: foco atrapado, `Esc` cierra y el foco vuelve al disparador.
- [x] Confirmaciones destructivas con título, consecuencia, Cancelar enfocado por defecto y botón con verbo.
- [x] Contraste mínimo 4.5:1 en texto y 3:1 en UI/iconos; modo claro y oscuro.
- [x] No usar color como única señal de estado: siempre texto/icono.
- [x] Inputs con etiqueta, ayuda y error asociados (`aria-describedby`, `aria-invalid`).
- [x] Errores resumidos y enfocados al fallar el envío; datos conservados.
- [x] Imágenes con `alt` significativo o `alt=""` si son decorativas; `width` y `height` declarados.
- [x] Iconos decorativos con `aria-hidden="true"`; iconos con significado con texto o `aria-label`.
- [x] Objetivos táctiles de 44 × 44 px en navegación y controles principales.
- [x] Zoom 200 % y 400 % sin pérdida de contenido ni scroll horizontal.
- [x] `prefers-reduced-motion`, `prefers-contrast`, `forced-colors` y `prefers-reduced-transparency` respetados.
- [x] Mensajes dinámicos con `role="status"` / `aria-live` cuando corresponde.
- [x] Sin contenido que parpadee o se mueva automáticamente de forma molesta.
- [x] Páginas privadas con `X-Robots-Tag: noindex` y `Cache-Control: private, no-store`.
- [x] Aviso previo de expiración de sesión con opción de extenderla y cierre seguro.
- [x] Estilos de impresión: ocultar navegación, botones y elementos flotantes.
- [x] `prefers-reduced-motion` desactiva animaciones y transiciones decorativas.

## Matriz de QA

| Dimensión | Qué se prueba | Cómo |
|---|---|---|
| Viewports | 320, 390, 768, 1024, 1440 px | `scripts/smoke_test.py`, `scripts/a11y_test.py` |
| Navegadores | Chrome/Chromium (CI); Safari, Firefox, Edge en revisión manual | Playwright + revisión |
| Teclado | Skip link, foco visible, orden lógico, `Esc`, confirmación y aviso de sesión | Playwright + revisión manual |
| Lector de pantalla | Flujo crítico, formularios, errores, diálogos | VoiceOver/NVDA/TalkBack (manual) |
| Zoom | 200 % y 400 % sin pérdida de contenido | Navegador + Playwright `deviceScaleFactor`/CSS zoom |
| Movimiento | `prefers-reduced-motion: reduce` desactiva animaciones | `scripts/a11y_test.py` + CSS |
| Contraste | Texto, botones, alertas y foco en claro/oscuro | axe-core + revisión manual |
| Estados | Vacío, carga, error, éxito, sin permisos, sesión expirada | Pruebas Django + Playwright |
| Datos | Textos largos, caracteres especiales, muchos resultados | Pruebas de plantillas y smoke |
| Rendimiento | LCP, INP, CLS y peso de página | Lighthouse local (documentado abajo) |

## Pruebas automatizadas

- `pytest --cov`: lógica, plantillas, accesibilidad de marcado, sesión,
  formularios, ocultación/reactivación, auditoría y estilos (`tests_a11y.py`,
  `tests_audit.py`, `tests_ocultos.py`).
- `scripts/a11y_test.py` (Playwright + axe-core): escanea rutas públicas ES/EN,
  login, panel privado y `/panel/visitas/` (con superusuario temporal) en escritorio y móvil;
  falla con violaciones `serious` o `critical`; comprueba ausencia de scroll
  horizontal, foco de confirmación, aviso de sesión, `prefers-reduced-motion`
  y zoom.
- `scripts/smoke_test.py`: 401 comprobaciones públicas ES/EN, temas, consola,
  overflow, formulario de contacto y `/healthz/`.
- CI (`.github/workflows/ci.yml`): PostgreSQL 17, `ruff`, migraciones, `check`,
  `pytest` con cobertura mínima 85 %, `pip-audit`, smoke y accesibilidad
  (Chromium + axe-core).

## Pruebas manuales mínimas por release

1. Recorrer el flujo crítico público (inicio → perfil/proyectos → contacto) solo
   con teclado.
2. Revisar con lector de pantalla el formulario de contacto y el login.
3. Probar zoom 200 % y 400 % en inicio, contacto y una pantalla del panel.
4. Activar `prefers-reduced-motion` y comprobar que no hay movimiento
   decorativo.
5. Revisar estados de error y carga con teclado.
6. Abrir un formulario del panel con error, comprobar que el foco va al resumen
   y que los datos siguen ahí.
7. Probar confirmación destructiva: foco inicial en Cancelar, `Esc` no ejecuta,
   el foco vuelve al botón.
8. Dejar la sesión inactiva: aparece el aviso, **Extender sesión** la mantiene,
   no hacer nada cierra la sesión y redirige con el mensaje de expiración.
9. Imprimir una página pública: sin cabecera, dock, botones ni footer; contenido
   legible.

## Core Web Vitals (comprobación local)

Sin analítica de terceros ni rastreo de usuarios (solo el registro propio de
visitas descrito en `decisiones.md`), la comprobación de rendimiento es local y
no bloquea CI:

```bash
# Con el servidor local levantado en http://127.0.0.1:8000
npx lighthouse http://127.0.0.1:8000/ --only-categories=performance,accessibility,best-practices,seo --view
npx lighthouse http://127.0.0.1:8000/en/ --only-categories=performance,accessibility,best-practices,seo --view
```

Objetivos en móvil: LCP ≤ 2,5 s, CLS ≤ 0,1, INP ≤ 200 ms. Revisar también
`/perfil/`, `/proyectos/` y una lección de Aprendamos si hay videos publicados.

## Criterios de aceptación de UI

- La acción principal es evidente en menos de 5 segundos.
- Todos los formularios muestran errores claros y conservan los datos.
- No hay trampas de teclado ni foco perdido.
- Los estados de carga, vacío y error están diseñados.
- No hay scroll horizontal en 320 px.
- Los contrastes cumplen AA en claro y oscuro.
- El flujo crítico se completa en móvil y escritorio.
- Las rutas privadas no aparecen en buscadores y no comparten caché.
