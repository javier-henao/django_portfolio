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
from lightness steps, rules and a fine grain on wells. The page stays still
like a print: scroll never animates. Motion answers an action — a tab
crossfades its class, a player's title and frame travel from the card into
the dialog, the section dock magnifies under the pointer or focus, and a
blurred scrim concentrates the eye on the video.

**Key Characteristics:**
- Warm print-black and fibre-white in dark mode; cool proof paper and near-black ink in light mode.
- One amber safelight, used on the single primary action, plate numbers, the play glyph, the active dock station and the active topic tab.
- Zero radius, 1px hairlines, flat tonal surfaces, no shadows.
- Grayscale photographs and video stills printed deep; the construction-sign plates are the signature.
- Bilingual (ES/EN) and editable from the Django admin.
- Authored interaction motion: crossfade tabs, shared-element player, magnifying dock, blurred focus; all reduced-motion and no-JS friendly.

## Colors

A single amber signal on a near-neutral print palette; all colour roles have a
dark and a light value in `portfolio/static/tokens.css`.

### Primary
- **Safelight Amber** (`oklch(73% 0.15 58)` dark / `oklch(60% 0.15 58)` light): the single filled primary action, the plate numbers (via the readable text token `oklch(46% 0.13 58)` in light mode), hover accents, the play glyph, the active dock station and the active topic tab.
- **Amber Deep** (`oklch(50% 0.11 52)` dark / `oklch(45% 0.12 55)` light): the quieter amber fill; never a head colour.

### Neutral
- **Print Black** (`oklch(12.5% 0.008 55)`), **Well** (`oklch(16% 0.009 55)`), **Surface** (`oklch(20.5% 0.01 55)`): the dark ground, the grained close band and the raised tonal step.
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
`ui-sans-serif, sans-serif`). One outlier role does not exist; the body face
carries labels, captions and controls' small copy.

**Character:** hairline condensed capitals at poster scale over a plain,
slightly literary grotesque. The contrast between the two is the voice. Both
families are **self-hosted** from `portfolio/static/fonts/` through
`fonts.css` (latin and latin-ext subsets, `font-display: swap`), with the hero
display and body 400 preloaded; there is no Google Fonts request.

### Hierarchy
- **Display** (200, `clamp(3.25rem, 11vw, 10rem)`, line-height 1): the name in the hero, set in capitals.
- **Headline** (200, `clamp(2rem, 2.5vw + 1rem, 3.5rem)`, line-height 1): section heads (`Perfil`, `Proyectos`, `Contacto`, blog head).
- **Title** (400, `clamp(1.25rem, 0.75vw + 0.875rem, 1.625rem)`, line-height 1.05): project titles, plate numerals, sheet values, display controls.
- **Body** (400, `1.0625rem`, line-height 1.6): reading text, labels at `0.875rem` in the body face, sentence case, untracked.
- **Lede** (300, `clamp(1.125rem, 0.35vw + 1rem, 1.375rem)`, line-height 1.5): hero sentence and profile bio, max 44–62ch.

### Named Rules
**The Hairline Caps Rule.** Sofia Sans Extra Condensed is used only in capitals,
200 for display and section heads and 400 for item titles and controls. Labels,
captions, nav links, form labels and meta stay in Barlow, sentence case,
untracked, at `0.875rem` or above.

**The Reading Measure Rule.** Prose sits at 58–62ch, the lede at 44ch; body
text is never under `1rem` and prose never below 1.3 line-height.

## Layout

- **Container:** `1440px` max, centred, gutters `64px` / `24px` (`≤60rem`) / `16px` (`≤40rem`); 12-column grid `repeat(12, minmax(0, 1fr))` with `32px` column gap (`16px` on phones).
- **Vertical rhythm:** section gaps `176px` / `144px` / `120px` on the dark ground; the hero is a full-height Corridor (`calc(100dvh - 77px)`) with the name at poster scale, one sentence, two actions, and a **contact-sheet strip** inside the first screen: a 200px square grayscale portrait with the role caption beside the three-project index (hairline rows, amber numerals, 17px titles). At `≤40rem` the strip stacks a 160px portrait above the index; the close band is a grained well.
- **Page map:** `/` = Hero (name, sentence, actions + portrait/project strip) → Perfil → Trayectoria → Proyectos → Aprendamos (only when there are published videos) → CV close → Contacto; `/aprendamos/` and `/en/aprendamos/` = training head, topic tabs, video grid and native dialog player; `/blog/` = featured entry + rows; `/blog/<id>` = title/date/plate hero + 58ch prose; `/en/...` mirrors the same routes.
- **Nav:** one line, `76px` high, wordmark left; right side: theme toggle, language link, Blog (when enabled), Aprendamos (when available), Contacto, CV. At `≤40rem` the nav wraps and the CV button is hidden from the bar (it remains in the hero and the close band).
- **Section dock (home only):** a fixed bar at the bottom center of the viewport with the six section stations (`Inicio · Perfil · Trayectoria · Proyectos · Aprendamos · Contacto`), 44px targets, icon + Barlow label. The active station is tracked while scrolling with `aria-current="location"` and marked by an amber baseline. On `≤60rem` the bar spans the viewport width with icons only; the active station's label floats above it as a small framed tag. The footer reserves bottom space (`has-dock`) so the bar never hides its links.
- **Footer:** three columns — wordmark + role, real links (Inicio, Aprendamos, Contacto, Blog, CV, GitHub, LinkedIn), copyright.
- **Spacing tokens:** `2, 4, 8, 12, 16, 24, 40, 64, 96, 144px` (`--space-3xs` … `--space-4xl`).

## Elevation & Depth

No shadows. Depth is tonal: ground (`paper`), well (`paper-2`) and surface
(`paper-3`), separated by 1px `--color-rule` hairlines. The close band carries a
fine grain (`--grain: 0.07` dark, `0.05` inverted in light mode) and no other
surface is textured. Elevation is never faked with blur, glow or a drop shadow.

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
- **Style:** `76px` masthead over a 1px rule; wordmark in display capitals; links in Barlow `1rem` with `44px` minimum hit height.
- **States:** current page (Blog inside the blog) gets `aria-current="page"` plus an underline, never colour alone; hover moves ink to full brightness.
- **Theme toggle:** `44 × 44px` square with a 20px sun/moon SVG (decorative, `aria-hidden`); `aria-label` is set from data attributes in the page language; the choice is stored in `localStorage`, defaults to the system preference, and the inline head script prevents a flash of the wrong theme.
- **Language link:** one text link showing the other language (`English` / `Español`) with `hreflang` and `lang`; keeps the current path.

### Section dock
- **Shape:** fixed bottom-center bar (`z-sticky`), 1px rule, square corners, `--color-bar` translucent paper with `backdrop-filter: blur(14px) saturate(0.9)`; solid `--color-paper-2` fallback without support or with `prefers-reduced-transparency`. Items are 44px-min icon + Barlow label links; the active station carries `aria-current="location"`, ink colour and a 2px amber baseline.
- **Magnification:** pointer-fine devices with motion allowed get a macOS-style scale on `transform` only (`--dock-scale`, focus or nearest pointer wins, neighbours 1.06, hovered 1.15, `transform-origin: bottom center`); tracking transitions at 60ms, release at 220ms ease-out. Keyboard focus drives the same function; touch and reduced-motion users keep colour and underline only.
- **Scroll spy:** a rAF-throttled scroll listener marks the section crossing 35% of the viewport; `Inicio` scrolls to the top, other stations scroll to their section with `scroll-margin-top`. Without JS the bar remains as plain anchor links.
- **Mobile (`≤60rem`):** full-width bar inset by the gutter and `env(safe-area-inset-bottom)`, icons evenly distributed; the active label becomes a small framed tag above its station so the bar never shifts width.

### Hero contact strip
- **Shape:** two-up row under the hero actions, centred; left: 200px square grayscale portrait (`figure` with role caption in Barlow `0.875rem` muted); right: an ordered list of up to three projects, 22rem wide, 1px rules top and bottom of each row, amber tabular numerals (`01`), display 400 capitals at `1.0625rem`, 44px minimum row height.
- **Links:** the row links to the project URL when present (same destination as the index below); hover turns the title amber-text. No images, no arrows, no eyebrow label: the list is named for assistive tech with `aria-label="Proyectos"`.
- **Mobile:** at `≤40rem` the strip stacks (portrait above the index, 24px gap) and the index takes the full column width.

### Plates (signature)
- **Shape:** 4:3 square image, grayscale `contrast(1.18) brightness(0.97)`, caption `Placa 01` in muted Barlow.
- **Index row:** 12-column row separated by hairlines; amber plate numeral (`01`, `02`, `03`, tabular) on the left, title/description/link in the middle, plate on the right. On phones the numeral sits above the title and the plate spans the column.
- **Hover:** linked title and `Ver proyecto` turn amber-text; no image zoom, no lift.

### Trayectoria
- **Layout:** 12-column section between Perfil and Proyectos; left 7 columns hold the experience list (rows under 1px rules: muted period, display 400 role at `--text-xl`, company, short description at 58ch); right 4 columns hold certifications (rows under rules: name + issuer/year in parentheses), skills and languages as short lines. Subheads (`Experiencia`, `Certificaciones`, `Habilidades`, `Idiomas`) are `h3` set in Barlow `1rem` muted, sentence case, untracked. At `≤60rem` both columns stack full width.
- **Admin:** `Experiencia` and `Certificaciones` are editable lists; `Habilidades`, `Idiomas` and the GitHub/LinkedIn URLs live in **Contenido del sitio**.

### Collector's sheet (Perfil)
- Rows under 1px rules: muted Barlow label on the left, display capitals value on the right; empty values hide the row. Portrait at `300px` max, square, grayscale, with a caption.

### Contact form
- **Fields:** `48px` min-height inputs/textarea, 1px `--color-muted` border, transparent ground, labels in Barlow `0.875rem` muted; grid is two columns for name/email, one for message.
- **States:** invalid fields take `--color-error` border; inline error text sits under the field and is linked with `aria-describedby`; a failed submit renders an error summary (`role="alert"`, `tabindex="-1"`) at the top with links to each invalid field, and focus moves to it.
- **Success:** a `role="status"` panel replaces the form, receives focus, and reveals once with a 420ms translate/fade only when `prefers-reduced-motion: no-preference`; otherwise it is static and visible.
- **Submit:** the button is disabled after a valid submit and swaps its label to `Enviando…` / `Sending…` to prevent double-posts; the server also throttles one message per 60s per session and keeps a honeypot field.

### Aprendamos
- **Home teaser:** between Proyectos and the CV close, only when `show_training` is on and at least one video is published. `Aprendamos` headline, editable intro note beside it (it states that the classes are free), up to three video cards and the button `Ver todas las clases`.
- **Video cards:** 3 columns (`2` at `≤60rem`, `1` at `≤40rem`); 16:9 grayscale YouTube still with a 48px square amber play glyph; topic + optional duration in muted Barlow `0.875rem`; title in display 400 capitals (`--text-title`, `h3` on the home teaser, `h2` on the catalog page); optional summary at 46ch. Hover turns the title amber-text and the glyph ink; no zoom, no lift.
- **Catalog page (`/aprendamos/`, `/en/aprendamos/`):** H1 `Aprendamos` (`Let's learn`), free-class lede, class count and optional channel link; no eyebrow label before the heading. Topic filter buttons (`aria-pressed`, `role="group"`) above a single grid; a topic-lede line appears only when a topic is active. Without JS the filter bar stays hidden and every card remains visible, linking directly to YouTube.
- **Player:** a native modal `<dialog>` (`aria-labelledby`, `closedby="any"`, no ARIA role overrides, no manual focus trap). Cards open it via JS, deep-linkable with `?v=<slug>`; the YouTube iframe is created only while open, uses `youtube-nocookie.com`, and is removed on close to stop playback. `Cerrar`, topic, title, summary and `Ver en YouTube` are inside. Esc, backdrop click and the close button all dismiss; focus lands on the dialog title and returns to the card.
- **Admin:** `Temas de Aprendamos` (order, name/description ES+EN, auto slug) and `Videos de Aprendamos` (title, slug, summary ES+EN, topic, YouTube URL parsed to an 11-character ID for watch, youtu.be, shorts, embed and live links, duration, order, published). Thumbnails come from YouTube (`i.ytimg.com`, with a framed play fallback if they fail); no image uploads, so nothing depends on ephemeral media storage. Videos must be published on YouTube as **unlisted** (`No listado`), never private.

### Skip link
- Visually hidden above the viewport, fixed top-left, amber fill with dark ink; appears instantly on focus and targets `<main id="contenido" tabindex="-1">`.

### Blog entries
- Rows under hairlines with date (`DATE_FORMAT`), title at headline size, truncated description, 4:3 plate; the first entry is featured with a larger title. Long-form body is 58ch at `1.0625rem` / 1.65 (about 78–80 rendered characters per line).

## Do's and Don'ts

### Do:
- **Do** keep every colour and font through the tokens in `portfolio/static/tokens.css` (`:root` dark, `html[data-theme="light"]` light); never literal colours or fonts in components.
- **Do** keep amber to the single filled primary, plate numerals, hover accents and active station markers (the Safelight Rule).
- **Do** separate groups with 1px hairlines and tonal wells; keep `0` radius and no shadows.
- **Do** keep the display face in capitals at 200/400 only and all labels, nav links and meta in Barlow sentence case.
- **Do** keep the 58–62ch prose measure, 44ch lede, `16px+` labels and `17px` reading body.
- **Do** ship keyboard focus visible (instant `2px` outline), a skip link, `aria-current` for the current page/blog/dock station, error summary focus, `role="status"` success focus, `lang`/`hreflang`, and image width/height attributes.
- **Do** keep motion tied to an action: colour transitions, one authored success reveal, the dock magnification, the topic-tab crossfade and the shared-element player (title + frame via `view-transition-name`, cleaned up after `finished`). Guard spatial motion with `@media (prefers-reduced-motion: no-preference)` and skip `startViewTransition` under reduced motion; keep every view readable and usable without JS.
- **Do** use the native `<dialog>` for the player (`showModal()`, `aria-labelledby`, `closedby="any"`, native focus return, no manual focus trap) and remove the iframe on close to stop playback.
- **Do** keep the focus blur to the dock and dialog scrim, with a solid fallback and a reduced-transparency path.
- **Do** keep Spanish at `/` and English under `/en/`, with content fields `_en` falling back to Spanish.
- **Do** bump `ASSET_VERSION` whenever CSS or JS changes.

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
