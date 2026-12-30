# Arquitectura UI/UX del portafolio

Esta carpeta aplica la guía `arquitectura-ui-ux-general.md` al portafolio de
Javier Henao (sitio público + panel privado). No sustituye la identidad visual
Darkroom documentada en [`DESIGN.md`](../../DESIGN.md) ni el contexto de producto
de [`PRODUCT.md`](../../PRODUCT.md): los complementa con principios, contenido,
componentes, accesibilidad y gobernanza.

## Artefactos

| Documento | Qué contiene |
|---|---|
| [`principios.md`](principios.md) | Principios UX, perfiles, tareas y métricas de experiencia sin rastreo de terceros |
| [`mapa-informacion.md`](mapa-informacion.md) | Mapa de rutas públicas y privadas, navegación, filtros y flujos críticos |
| [`voz-y-tono.md`](voz-y-tono.md) | Voz, patrones de microcopy y mensajes clave en español e inglés |
| [`componentes.md`](componentes.md) | Catálogo de componentes con anatomía, estados y accesibilidad |
| [`accesibilidad-qa.md`](accesibilidad-qa.md) | Checklist WCAG 2.2 AA, matriz de QA, pruebas manuales y automatizadas |
| [`decisiones.md`](decisiones.md) | Decisiones de diseño y deuda de diseño priorizada |

## Reglas de cambio

1. Detectar la necesidad real (soporte, revisión de accesibilidad, bug o nueva
   función del panel).
2. Revisar si existe un patrón, token o componente reutilizable antes de crear
   otro.
3. Diseñar estados (vacío, carga, error, éxito, sin permisos), contenido y
   comportamiento responsive.
4. Implementar con los tokens y clases existentes (`main.css` y
   `correo/static/correo/panel.css`).
5. Probar con teclado, lector de pantalla cuando aplique, móvil, zoom 200 % y
   `prefers-reduced-motion`.
6. Documentar la decisión o la deuda en [`decisiones.md`](decisiones.md) y
   actualizar estas guías si cambia el patrón.

## Capas del sistema

```text
Estrategia y perfiles (principios.md)
        │
        ▼
Información y flujos (mapa-informacion.md)
        │
        ▼
Contenido (voz-y-tono.md) ── Accesibilidad (accesibilidad-qa.md)
        │
        ▼
Sistema visual y componentes (DESIGN.md + componentes.md + tokens CSS)
        │
        ▼
Implementación (plantillas Django, panel.js, site.js, servicios)
        │
        ▼
QA automatizado (pytest, axe-core, Playwright) y revisión manual
```
