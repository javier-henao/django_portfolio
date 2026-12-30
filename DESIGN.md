---
name: Javier Henao — Portafolio
description: Portafolio y blog personal de Javier Henao, ingeniero de software y especialista en ciberseguridad.
colors:
  printBlack: "oklch(12.5% 0.008 55)"
  wellDark: "oklch(16% 0.009 55)"
  surfaceDark: "oklch(20.5% 0.01 55)"
  fibreInkDark: "oklch(92% 0.012 78)"
  inkSoftDark: "oklch(80% 0.012 75)"
  mutedDark: "oklch(64% 0.012 65)"
  ruleDark: "oklch(29% 0.01 55)"
  safelightAmber: "oklch(73% 0.15 58)"
  amberDeep: "oklch(50% 0.11 52)"
  amberInk: "oklch(12.5% 0.008 55)"
  paperLight: "oklch(96% 0.004 230)"
  paper2Light: "oklch(92.5% 0.005 230)"
  paper3Light: "oklch(88% 0.007 230)"
  inkLight: "oklch(15% 0.006 240)"
  inkSoftLight: "oklch(30% 0.006 245)"
  mutedLight: "oklch(45% 0.007 245)"
  ruleLight: "oklch(80% 0.008 230)"
  amberLight: "oklch(60% 0.15 58)"
  amberTextLight: "oklch(46% 0.13 58)"
  amberInkLight: "oklch(12% 0.006 240)"
  errorDark: "oklch(72% 0.15 27)"
  errorLight: "oklch(50% 0.19 27)"
  barGlass: "color-mix(in oklab, var(--color-paper) 90%, transparent)"
  scrimDark: "oklch(12.5% 0.008 55 / 0.55)"
  scrimLight: "oklch(15% 0.006 240 / 0.45)"
typography:
  display:
    fontFamily: "Sofia Sans Extra Condensed, ui-sans-serif, sans-serif"
    fontSize: "clamp(3.25rem, 11vw, 10rem)"
    fontWeight: 200
    lineHeight: 1
    letterSpacing: "-0.005em"
  headline:
    fontFamily: "Sofia Sans Extra Condensed, ui-sans-serif, sans-serif"
    fontSize: "clamp(2rem, 2.5vw + 1rem, 3.5rem)"
    fontWeight: 200
    lineHeight: 1
  title:
    fontFamily: "Sofia Sans Extra Condensed, ui-sans-serif, sans-serif"
    fontSize: "clamp(1.25rem, 0.75vw + 0.875rem, 1.625rem)"
    fontWeight: 400
    lineHeight: 1.05
  body:
    fontFamily: "Barlow, ui-sans-serif, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.6
  lede:
    fontFamily: "Barlow, ui-sans-serif, sans-serif"
    fontSize: "clamp(1.125rem, 0.35vw + 1rem, 1.375rem)"
    fontWeight: 300
    lineHeight: 1.5
rounded:
  none: "0px"
spacing:
  xs: "8px"
  sm: "12px"
  md: "16px"
  lg: "24px"
  xl: "40px"
  "2xl": "64px"
  "3xl": "96px"
  "4xl": "144px"
components:
  button-primary:
    backgroundColor: "{colors.safelightAmber}"
    textColor: "{colors.amberInk}"
    typography: "title"
    rounded: "{rounded.none}"
    padding: "0 24px"
    height: "48px"
  button-outline:
    backgroundColor: "transparent"
    textColor: "{colors.fibreInkDark}"
    typography: "title"
    rounded: "{rounded.none}"
    padding: "0 24px"
    height: "48px"
  theme-toggle:
    backgroundColor: "transparent"
    textColor: "{colors.fibreInkDark}"
    rounded: "{rounded.none}"
    size: "44px"
  skip-link:
    backgroundColor: "{colors.safelightAmber}"
    textColor: "{colors.amberInk}"
    typography: "body"
    padding: "12px 16px"
  field-input:
    backgroundColor: "transparent"
    textColor: "{colors.fibreInkDark}"
    typography: "body"
    padding: "12px 16px"
    height: "48px"
---

# Design System: Javier Henao — Portafolio

## Overview

**Creative North Star: "The Darkroom Print"**

The site is a print room with the lights off. A warm black ground sits a step
lighter than a print's own black so photographs and type read as objects on
it; the ink is fibre white; one amber safelight marks the action and the plate
numbers. Light mode is the same system printed on cool proof paper, not a second
theme.

The work is the content: a large name in hairline condensed capitals, a
collector's sheet for the profile, the projects printed as grayscale
plates under full-width hairlines, and Aprendamos as the projection room
where video stills wait in gray until the player opens. Amber is scarce.
There are no cards, no rounded corners, no shadows and no glow; depth comes
from lightness steps and rules. The page stays still
like a print: scroll never animates. Motion answers an action — a tab
crossfades its class, a player's title and frame travel from the card into
the dialog, the section dock magnifies under the pointer or focus, the theme
toggle squashes on press, the hero CTAs lean a few pixels toward a fine
pointer, the active Aprendamos topic underline slides, the submit button shows
a progress bar while sending, lazy project plates hand off from a tonal ground
to the image, and a blurred scrim concentrates the eye on the video.

**Key Characteristics:**
- Warm print-black and fibre-white in dark mode; cool proof paper and near-black ink in light mode.
- One amber safelight, used on the single primary action, plate numbers, the play glyph, the active dock station and the active topic tab.
- Zero radius, 1px hairlines, flat tonal surfaces, no shadows.
- Grayscale photographs and video stills printed deep; the construction-sign plates are the signature.
- Bilingual (ES/EN) and editable from the Django admin.
- Authored interaction motion: crossfade tabs, shared-element player, magnifying dock, blurred focus; all reduced-motion and no-JS friendly.

## Colors

A single amber signal on a near-neutral print palette; all colour roles have a
dark and a light value in the token block at the top of `portfolio/static/main.css`.

### Primary
- **Safelight Amber** (`oklch(73% 0.15 58)` dark / `oklch(60% 0.15 58)` light): the single filled primary action, the plate numbers (via the readable text token `oklch(46% 0.13 58)` in light mode), hover accents, the play glyph, the active dock station and the active topic tab.
- **Amber Deep** (`oklch(50% 0.11 52)` dark / `oklch(45% 0.12 55)` light): the quieter amber fill; never a head colour.

### Neutral
- **Print Black** (`oklch(12.5% 0.008 55)`), **Well** (`oklch(16% 0.009 55)`), **Surface** (`oklch(20.5% 0.01 55)`): the dark ground, tonal wells and the raised step.
- **Fibre Ink** (`oklch(92% 0.012 78)`), **Soft Ink** (`oklch(80% 0.012 75)`), **Muted** (`oklch(64% 0.012 65)`), **Rule** (`oklch(29% 0.01 55)`): text hierarchy and hairlines in dark mode.
- **Proof Paper** (`oklch(96% 0.004 230)`), **Paper 2/3** (`oklch(92.5% 0.005 230)`, `oklch(88% 0.007 230)`), **Ink** (`oklch(15% 0.006 240)`), **Soft Ink** (`oklch(30% 0.006 245)`), **Muted** (`oklch(45% 0.007 245)`), **Rule** (`oklch(80% 0.008 230)`): the light-mode cool proof-paper flip.
- **Error** (`oklch(72% 0.15 27)` dark / `oklch(50% 0.19 27)` light): field and summary errors only.

**The Safelight Rule.** The safelight lights a control or a number: one filled
primary per view, the plate numerals, the play glyph and the active station
mark (dock item, topic tab). Never an amber heading, band, glow, gradient or
section field.

**The Paper Flip Rule.** Light mode swaps the dark ground for cool proof paper
and darkens the ink and amber for contrast; it never introduces a second accent
or a warm cream-and-terracotta palette.

## Typography

**Display Font:** Sofia Sans Extra Condensed (200 and 400 only; fallback
`ui-sans-serif, sans-serif`). **Body Font:** Barlow (300 and 400 only; fallback
`ui-sans-serif, sans-serif`). **Code Font:** the system monospace stack
(`--font-mono`: `ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace`),
used only inside code blocks, the practice editor and its output well; the
body face carries labels, captions and controls' small copy.

**Character:** hairline condensed capitals at poster scale over a plain,
slightly literary grotesque. The contrast between the two is the voice. Both
families are **self-hosted** from `portfolio/static/fonts/` through the
`@font-face` rules at the top of `main.css` (latin and latin-ext subsets,
`font-display: swap`), with the hero display and body 400 preloaded; there is
no Google Fonts request.

### Hierarchy
- **Display** (200, `clamp(3.25rem, 8.5vw, 8rem)`, line-height 1): the name in the hero, set in capitals.
- **Headline** (200, `clamp(2rem, 2.5vw + 1rem, 3.5rem)`, line-height 1): section heads (`Perfil`, `Proyectos`, `Contacto`, blog head).
- **Title** (400, `clamp(1.25rem, 0.75vw + 0.875rem, 1.625rem)`, line-height 1.05): project titles, plate numerals, sheet values, display controls.
- **Body** (400, `1.0625rem`, line-height 1.6): reading text, labels at `0.875rem` in the body face, sentence case, untracked.
- **Lede** (300, `clamp(1.125rem, 0.35vw + 1rem, 1.375rem)`, line-height 1.5): hero sentence and profile bio, max 44–62ch.
- **Error code** (200, `clamp(5rem, 18vw, 12rem)`, line-height 1): the large 404/500 numeral on the error pages.

### Named Rules
**The Hairline Caps Rule.** Sofia Sans Extra Condensed is used only in capitals,
200 for display and section heads and 400 for item titles and controls. Labels,
captions, nav links, form labels and meta stay in Barlow, sentence case,
untracked, at `0.875rem` or above.

**The Reading Measure Rule.** Prose sits at 58–62ch, the lede at 44ch; body
text is never under `1rem` and prose never below 1.3 line-height.

## Layout

- **Container:** `1440px` max, centred, gutters `64px` / `24px` (`≤60rem`) / `16px` (`≤40rem`); 12-column grid `repeat(12, minmax(0, 1fr))` with `32px` column gap (`16px` on phones).
- **Vertical rhythm:** section gaps `176px` / `144px` / `120px` on the dark ground; the hero is a compact Corridor capped at `34rem` (`min(calc(100dvh - 77px), 34rem)`) with the name at `clamp(3.25rem, 8.5vw, 8rem)`, one sentence at 54ch, the editable availability line as an inline status with a 6px amber square (`.hero-availability`, Barlow `0.875rem`, `ink-2`), two actions and a **contact-sheet strip** inside the first screen: a 13rem stretched square grayscale portrait with hairline border beside a `Trabajo destacado` module (Barlow `0.875rem` muted label) holding the three featured projects. Each project row is a three-column grid: amber tabular numeral, title (`--text-title` display capitals) over its context line (Barlow `0.875rem` muted from the project's editable `context`) and a trailing arrow (`↗` external, `→` internal) that shifts 2px on hover/focus. The strip is 62rem wide and aligns portrait and list to the same height. At `≤60rem` the hero drops its full-viewport height; at `≤40rem` the name grows to `clamp(4rem, 21vw, 5.5rem)`, the sentence runs at 19px/400, the availability line tightens its margin, the two buttons share the full width, the portrait is a 96px square above the full-width featured list, the `Trabajo destacado` label is hidden, rows compress to 50px minimum, and the Explora heading sits clear above the dock.
- **Page map (multi-page):** `/` = Hero (name, sentence, availability, actions + portrait/featured-project strip) → Explora (page index ordered for the two audiences: Docencia, Proyectos, Perfil, Trayectoria, Aprendamos, Blog when enabled, Contacto) → Aprendamos teaser (only when there are published videos) → footer. Inner pages: `/perfil/` (bio in two paragraphs, sheet with teacher training, availability, location and languages, technical competencies), `/docencia/` (teaching areas, virtual teaching, teacher training, teaching experience), `/trayectoria/` (professional experience, academic background, certifications), `/proyectos/` (all projects with context, description, GitHub/live links and plate), `/contacto/` (availability, Resend form and direct links), `/aprendamos/` (training head, topic tabs, video grid and native dialog player, or the coming-soon state when there are no videos); `/blog/` = featured entry + rows; `/blog/<id>` = title/date/plate hero + 58ch prose; `/en/...` mirrors the same routes with the same slugs.
- **Nav:** the top bar is minimal, `76px` high: wordmark left; right side theme toggle, language link and CV download. At `≤40rem` the CV button is hidden from the bar (it remains in the hero and the footer).
- **Page dock (site-wide):** a fixed bar at the bottom center of the viewport with the page stations (`Inicio · Perfil · Docencia · Trayectoria · Proyectos · Aprendamos · Blog` when `show_blog` is on `· Contacto`), 44px targets, icon + Barlow label. The current page is rendered server-side with `aria-current="page"` and marked by an amber baseline; blog listing and post routes mark Blog as current. On `≤60rem` the bar spans the viewport width with icons only; the active station's label floats above it as a small framed tag. On narrow screens (`≤24.375rem`, enough for eight stations) the items share the width without overflowing (~35–44px each, above the 24px WCAG minimum, 44px tall). The footer reserves bottom space (`has-dock`) so the bar never hides its links. Old one-page hashes (`/#perfil`, `/#contacto`...) redirect to their page in JS.
- **Footer:** three columns — wordmark + role, links to every page (Inicio, Perfil, Docencia, Trayectoria, Proyectos, Aprendamos, Contacto, Blog when enabled), CV, GitHub and LinkedIn, copyright.
- **CV download:** Spanish pages link to `static/portfolio/Javier_Henao_CV_Docencia.pdf`; English pages link to `static/portfolio/Javier_Henao_CV_Docencia_EN.pdf`. An admin upload (CV / CV inglés) is used only when its file exists in storage; otherwise the repository PDF is served.
- **Spacing tokens:** `2, 4, 8, 12, 16, 24, 40, 64, 96, 144px` (`--space-3xs` … `--space-4xl`).

## Elevation & Depth

No shadows. Depth is tonal: ground (`paper`), well (`paper-2`) and surface
(`paper-3`), separated by 1px `--color-rule` hairlines. No surface is textured.
Elevation is never faked with blur, glow or a drop shadow.

**The Focus Blur Rule.** `backdrop-filter` is allowed in exactly two functional
places: the section dock (so the page passing beneath stays legible) and the
video dialog's `::backdrop` scrim (so the eye goes to the player). Both pair a
translucent surface with a solid fallback under `@supports not`, switch to an
opaque surface under `prefers-reduced-transparency: reduce`, and never carry
text on a blurred ground without checking contrast in both themes.

## Shapes

Zero border-radius everywhere (`--radius-card: 0`, `--radius-pill: 0`): buttons,
inputs, focus rings, plates and wells are square. Surfaces are separated by
full-width 1px rules, never by cards inside cards. Photographs and plates are
4:3 or 1:1 rectangles printed to the columns. Controls are rectangles from
`44px` (icon buttons) to `48px` (buttons and fields) tall.

## Components

### Buttons
- **Shape:** square (`0` radius), `48px` min-height, `0 24px` inline padding, display capitals at 400, untracked, `white-space: nowrap`.
- **Primary:** amber fill (`--color-accent`) with dark ink (`--color-accent-ink`); one per view.
- **Secondary:** transparent ground, 1px ink border; hover fills with ink and swaps text to paper.
- **Hover / Focus / Active:** colour transitions at `220ms` ease-out; `:focus-visible` is an instant `2px` outline at `--color-focus` with `2px` offset; `:active` shifts `1px` with transform; `disabled` shows `opacity: 0.6`, `cursor: not-allowed` and the native attribute.

### Navigation
- **Style:** `76px` minimal masthead over a 1px rule; wordmark in display capitals; right side: theme toggle, language link and the CV button (`Descargar CV` / `Download CV`). The page dock carries the main navigation; the footer groups the page links and external links in a compact closing block.
- **States:** the dock and footer mark the current page with `aria-current="page"` plus an ink colour and the dock's 2px amber baseline, never colour alone. Blog gets its footer `aria-current="page"` when enabled.

### Footer
- **Shape:** quiet paper ground under a 1px top rule, then a 12-column grid: brand 4 columns (wordmark, role, optional location), `Páginas` 5 columns in a two-column × four-row list, `Enlaces` 3 columns (CV, GitHub, LinkedIn with `↗`); a full-width `.footer-base` bar under a hairline holds the copyright.
- **Type and states:** block headings in Barlow `0.875rem` muted; links in Barlow `1rem` `ink-2`, 32px minimum height, hover/focus in amber-text; the current page is ink with an underline and `aria-current="page"`. Arrows sit in muted ink and nudge `1px` diagonally on hover/focus.
- **Mobile (`≤60rem`):** brand spans the width; pages and links share the next row. At `≤40rem` all three blocks stack, page links stay in two columns, external links wrap in a row, and the footer keeps the dock clearance (`104px` desktop, `88px + safe-area` mobile) with no extra grained close band.
- **Theme toggle:** `44 × 44px` square with a 20px sun/moon SVG (decorative, `aria-hidden`); `aria-label` is set from data attributes in the page language; the choice is stored in `localStorage`, defaults to the system preference, and the inline head script prevents a flash of the wrong theme.
- **Language link:** one text link showing the other language (`English` / `Español`) with `hreflang` and `lang`; keeps the current path and query string (updated by JS when the training filter or player changes `?tema` / `?v`).

### Page dock
- **Shape:** fixed bottom-center bar (`z-sticky`) on every page, 1px rule, square corners, `--color-bar` translucent paper with `backdrop-filter: blur(14px) saturate(0.9)`; solid `--color-paper-2` fallback without support or with `prefers-reduced-transparency`. Items are 44px-min icon + Barlow label links to `/`, `/perfil/`, `/docencia/`, `/trayectoria/`, `/proyectos/`, `/aprendamos/` (when `show_training` is on), `/blog/` (when `show_blog` is on) and `/contacto/`; the current page carries `aria-current="page"`.
- **Magnification:** pointer-fine devices with motion allowed get a macOS-style scale on `transform` only (`--dock-scale`, focus or nearest pointer wins, neighbours 1.06, hovered 1.15, `transform-origin: bottom center`); tracking transitions at 60ms, release at 220ms ease-out. Keyboard focus drives the same function; touch and reduced-motion users keep colour and underline only.
- **Mobile (`≤60rem`):** full-width bar inset by the gutter and `env(safe-area-inset-bottom)`, icons evenly distributed; the active label becomes a small framed tag above its station so the bar never shifts width. It works as plain links without JS.

### Hero contact strip
- **Shape:** two-up grid under the hero actions, 62rem wide and centred; left: 13rem square grayscale portrait (`figure`, hairline border, no caption); right: a `Trabajo destacado` label over an ordered list of up to three featured projects, full width, 1px rules top and bottom of each row, amber tabular numerals (`01`), title in display 400 at `--text-title`, a muted Barlow context line below, and a leading arrow; 60px minimum row height; rows stretch evenly to match the portrait height.
- **Links:** the row links to the project URL when present (with `↗`), or to the project's row on `/proyectos/` (`#proyecto-<id>`, with `→`) otherwise; hover/focus turns the title and arrow amber-text and nudges the arrow 2px. The list is named for assistive tech with `aria-label="Proyectos"`.
- **Mobile:** at `≤40rem` the strip stacks (96px portrait above the full-width index, 16px gap; 72–80px portrait and tighter type in narrow phones) and the `Trabajo destacado` label is hidden.

### Inner page frame
- **Page head:** big display `h1` at `--text-display` (200 capitals), optional `.page-note` (muted Barlow, 52ch) or `.page-lede` (300, 58ch), `120px` bottom margin at desktop (`64px` at `≤60rem`).
- **Home page index (Explora):** hairline rows with amber plate numeral, display 400 page title at `--text-2xl` and a 52ch description; the whole row is the link; order is Docencia, Proyectos, Perfil, Trayectoria, Aprendamos, Blog (when `show_blog` is on), Contacto so the two audiences (teaching and software) come first; at `≤60rem` it collapses to one column. The Aprendamos row reads «Próximamente: clases gratuitas en video, sin registro» until the first video is published; plate numerals stay sequential as optional rows appear or disappear.
- **Perfil (`/perfil/`):** portrait + 62ch bio in two paragraphs (`linebreaks`, first person) + collector's sheet (role, education, teacher training, specialty, in progress, focus, availability, location, languages, empty rows hidden); below, a `Competencias técnicas` display section head and a `dl` of six competency rows (display label left, 62ch detail right).
- **Docencia (`/docencia/`):** 7/4 grid: main column `Áreas de docencia` (5 detail rows) and `Experiencia docente` (experience rows); aside `Docencia virtual` (4 detail rows), `Formación en docencia` (education rows) and an optional link to Aprendamos. At `≤60rem` both columns stack.
- **Trayectoria (`/trayectoria/`):** 7/4 grid: main column `Experiencia profesional` (3 roles with period, display role, company and description at 58ch) and `Formación académica` (5 education rows); aside `Certificaciones` (6 rows with issuer and year). At `≤60rem` both columns stack.
- **Proyectos (`/proyectos/`):** page head with editable intro; one row per project under hairlines: amber plate numeral, display title at `--text-2xl` (linked to the live URL, otherwise to the GitHub repo, otherwise plain), muted context line, 58ch description, `Ver proyecto` when a live URL exists and `Código en GitHub` when a public repo exists (inline links under `.work-links`); right column 4:3 plate.

### Plates (signature)
- **Shape:** 4:3 image, grayscale `contrast(1.18) brightness(0.97)`, caption `Placa 01` in muted Barlow. Projects without a real capture use a **typographic brand plate** (`.plate-fallback`): flat `paper-3` field, amber plate numeral, display title and muted context; no invented screenshots.
- **Index row:** 12-column row separated by hairlines; amber plate numeral (`01`, `02`, tabular) on the left, title/context/description/link in the middle, plate on the right. On phones the numeral and copy sit above the plate, full width.
- **Hover:** linked title and `Ver proyecto` turn amber-text; no image zoom, no lift.

### Trayectoria, Docencia and Perfil data
- **Admin lists:** `Experiencias` (kind Profesional/Docente, role, company, period, description ES/EN), `Formación` (kind Académica/Formación docente, title, institution, period, note ES/EN), `Certificaciones` (name ES/EN, issuer, year), `Competencias técnicas` (name, detail ES/EN), `Contenidos de docencia` (kind Área de docencia/Docencia virtual, name, detail ES/EN). All seeded from Javier's CV in migration 0017 and editable afterwards.
- **Collector's sheet (Perfil):** rows under 1px rules: muted Barlow label on the left, display capitals value on the right; empty values hide the row. Includes `Formación docente` (UNAL + UNAD) and `Disponibilidad`; availability is editable in the admin and disappears from hero, sheet and Contacto when blank. Portrait at `300px` max, square, grayscale, with a caption.

### Contact form
- **Fields:** `48px` min-height inputs/textarea, 1px `--color-muted` border, transparent ground, labels in Barlow `0.875rem` muted; grid is two columns for name/email, one for message. Lives on `/contacto/` with direct email, WhatsApp, LinkedIn, GitHub and location beside it.
- **States:** invalid fields take `--color-error` border; inline error text sits under the field and is linked with `aria-describedby`; a failed submit renders an error summary (`role="alert"`, `tabindex="-1"`) at the top with links to each invalid field, and focus moves to it.
- **Success:** a `role="status"` panel replaces the form, receives focus, and reveals once with a 420ms translate/fade only when `prefers-reduced-motion: no-preference`; otherwise it is static and visible.
- **Submit:** the button is disabled after a valid submit and swaps its label to `Enviando…` / `Sending…` with an indeterminate 2px progress bar along its bottom edge (static centred bar under reduced motion) to prevent double-posts; the server also throttles one message per 60s per session and keeps a honeypot field.

### Aprendamos
- **Home teaser:** on the home page after the Explora index, only when `show_training` is on and at least one video is published. `Aprendamos` headline, editable intro note beside it (it states that the classes are free), up to three video cards (first featured wide, two smaller) and the button `Ver todas las clases`.
- **Video cards:** 3 columns (`2` at `≤60rem`, `1` at `≤40rem`); 16:9 grayscale YouTube still with a 48px square amber play glyph; topic + optional duration in muted Barlow `0.875rem`; title in display 400 capitals (`--text-title`, `h3` on the home teaser, `h2` on the catalog page); optional summary at 46ch. Hover turns the title amber-text and the glyph ink; no zoom, no lift.
- **Catalog page (`/aprendamos/`, `/en/aprendamos/`):** H1 `Aprendamos` (`Let's learn`), free-class lede, class count and optional channel link; no eyebrow label before the heading. Topic filter buttons (`aria-pressed`, `role="group"`) above a single grid with one square amber underline that slides between the active tabs (transform/width, 220ms `ease-out`; snaps under reduced motion and reprojects on resize/font load); a topic-lede line appears only when a topic is active. Cards carry a hairline amber `Práctica incluida` badge when they have practice. Without JS the filter bar stays hidden and every card remains visible, linking to its lesson page.
- **Lesson page (`/aprendamos/<slug>/`, `/en/aprendamos/<slug>/`):** max 64rem column: back link, meta line (topic, duration, estimated minutes, level), display H1, summary, 16:9 video frame that loads the `youtube-nocookie.com` iframe only on play (link fallback without JS), then hairline-separated sections: `Antes de empezar`, `Práctica` (numbered steps in amber display numerals, monospace code blocks, `<details>` hints, success-criteria list), `Zona de práctica` and `Archivos de la clase` (rows with kind, title, description and square Download button; solution rows use a quieter kind label). The practice area uses a square monospace textarea on `paper` inside a `paper-2` hairline box, with outline buttons `Copiar`, `Descargar archivo`, `Restablecer` and a primary `Ejecutar` for Python; output appears in a bordered `Salida` well. All controls are 44px+, work without JS where applicable, and the editor saves per lesson in `localStorage`. `Ejecutar` loads Pyodide from jsDelivr on demand and runs only in the student's browser.
- **Coming-soon state:** while `show_training` is on and there are no published videos, the page keeps its header and shows `Próximamente` (`Coming soon`) as an H2 in display capitals, a short note saying the first free classes are being prepared, and an outline button to Contact. The dock, footer and Explora link already point here; the home teaser and video dialog stay hidden until a video exists.
- **Player:** a native modal `<dialog>` (`aria-labelledby`, `closedby="any"`, no ARIA role overrides, no manual focus trap). Cards open it via JS, deep-linkable with `?v=<slug>`; the YouTube iframe is created only while open, uses `youtube-nocookie.com`, and is removed on close to stop playback. `Cerrar`, topic, title, summary and `Ver en YouTube` are inside. Esc, backdrop click and the close button all dismiss; focus lands on the dialog title and returns to the card.
- **Admin:** `Temas de Aprendamos` (order, name/description ES+EN, auto slug) and `Videos de Aprendamos` (title, slug, summary ES+EN, topic, YouTube URL parsed to an 11-character ID for watch, youtu.be, shorts, embed and live links, duration, order, published, level, estimated minutes, prerequisites, practice brief, success criteria, starter code/language/filename, plus inline `LessonStep` and `TrainingResource` blocks). Thumbnails come from YouTube (`i.ytimg.com`, with a framed play fallback if they fail). Lesson resources (≤25 MB, safe extensions) are uploaded from admin and served as attachments by the app; they require persistent media storage (Railway volume `/data` or S3/R2). Videos must be published on YouTube as **unlisted** (`No listado`), never private.

### Skip link
- Visually hidden above the viewport, fixed top-left, amber fill with dark ink; appears instantly on focus and targets `<main id="contenido" tabindex="-1">`.

### Blog entries
- Rows under hairlines with date (`DATE_FORMAT`), title at headline size, truncated description, 4:3 plate; the first entry is featured with a larger title. Long-form body is 58ch at `1.0625rem` / 1.65 (about 78–80 rendered characters per line).

## Do's and Don'ts

### Do:
- **Do** keep every colour and font through the tokens at the top of `portfolio/static/main.css` (`:root` dark, `html[data-theme="light"]` light); never literal colours or fonts in components.
- **Do** keep amber to the single filled primary, plate numerals, hover accents and active station markers (the Safelight Rule).
- **Do** separate groups with 1px hairlines and tonal wells; keep `0` radius and no shadows.
- **Do** keep the display face in capitals at 200/400 only and all labels, nav links and meta in Barlow sentence case.
- **Do** keep the 58–62ch prose measure, 44ch lede, `16px+` labels and `17px` reading body.
- **Do** ship keyboard focus visible (instant `2px` outline), a skip link, `aria-current` for the current page/blog/dock station, error summary focus, `role="status"` success focus, `lang`/`hreflang`, and image width/height attributes.
- **Do** keep motion tied to an action: colour transitions, one authored success reveal, the dock magnification, the topic-tab crossfade and sliding underline, the toggle squash, the subtle fine-pointer magnetic hero CTAs (≤5px), the submit progress bar, the lazy plate handoff, and the shared-element player (title + frame via `view-transition-name`, cleaned up after `finished`). Guard spatial motion with `@media (prefers-reduced-motion: no-preference)` and skip pointer/magnetic effects and `startViewTransition` under reduced motion; keep every view readable and usable without JS.
- **Do** use the native `<dialog>` for the player (`showModal()`, `aria-labelledby`, `closedby="any"`, native focus return, no manual focus trap) and remove the iframe on close to stop playback.
- **Do** keep the focus blur to the dock and dialog scrim, with a solid fallback and a reduced-transparency path.
- **Do** keep Spanish at `/` and English under `/en/`, with content fields `_en` falling back to Spanish.
- **Do** serve the Spanish CV (`Javier_Henao_CV_Docencia.pdf`) on Spanish pages and the English CV (`Javier_Henao_CV_Docencia_EN.pdf`) on English pages; an admin upload is used only if its file exists (`storage.exists`), otherwise the repository PDF is linked.
- **Do** keep page bodies thin: home is a landing with an index; each section lives on its own route (`/perfil/`, `/docencia/`, `/trayectoria/`, `/proyectos/`, `/contacto/`) and every page declares its own title, description, canonical and hreflang.
- **Do** let Django's manifest storage fingerprint `main.css` and `site.js` on `collectstatic` (hashed names, immutable cache); never reintroduce `?v=` query versions.
- **Do** keep inline scripts scoped by the Django CSP nonce and keep the fixed dock from covering keyboard focus (`scroll-padding-bottom` plus focus clearance on tab).

### Don't:
- **Don't** add shadows, glows, gradients, amber sections, coloured halos or rounded cards.
- **Don't** use amber for headings or large fields; don't introduce a second accent or a green WhatsApp button.
- **Don't** use the condensed display face for small labels, captions, nav links or form labels; never tracked-out uppercase labels.
- **Don't** animate layout properties, scroll-reveal every section, add parallax, bouncing hovers or image zoom; never apply a global `animation-duration: 0.01ms` reduced-motion hack.
- **Don't** put blur anywhere except the dock and the dialog scrim; don't load YouTube iframes on page load or autoplay from a deep link; don't leave a `view-transition-name` on elements after a transition finishes.
- **Don't** let the player restyle itself as a rounded card or show controls outside the dialog; the video is the only colour on the page, inside its frame.
- **Don't** replace errors with colour-only borders or remove focus outlines without a replacement.
- **Don't** invent numbers, testimonials, logos or client names; don't rewrite Javier's bio or project facts without approval.
- **Don't** turn the layout into identical card grids or scatter the hero into icon tiles; the poster name, the contact strip and the plates carry the work.
- **Don't** add a Figma-only or sketch illustration; use real captures, or the brand plate cover for work still in progress.
- **Don't** invent feedback or testimonials; the Trayectoria rows come from the CV and are edited in the admin.

## UI/UX architecture

Behavior, content, accessibility, components and governance follow the
[`docs/ui-ux/`](docs/ui-ux/README.md) guides built on top of this visual system.
They add: explicit UX principles and privacy-safe metrics, voice and tone,
information architecture, a stateful component catalog, WCAG 2.2 AA QA with
axe-core in CI, accessible `<dialog>` confirmations, a pre-expiry session
warning with **Extender sesión**, ARIA-connected panel forms, semantic
info/warning tokens and print styles. The Darkroom tokens, zero radius,
hairline rules, amber safelight and typography above remain the single visual
source of truth.
