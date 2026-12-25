# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Recruiters, potential clients and collaborators in software development and
cybersecurity, readers of the blog, and people looking for free video classes
on programming, data, AI, cybersecurity and robotics. They arrive from a CV,
LinkedIn, GitHub or YouTube, often on a phone, in Spanish or English, in light
or dark conditions.

## Product Purpose

Personal portfolio, blog and free class catalog of Javier Henao. It presents
who he is (portrait, bio, profile sheet), the projects he has built and is
building, his writing, his classes in Aprendamos (embedded YouTube videos kept
unlisted on YouTube), and gives visitors the CV as a PDF and a direct way to
get in touch. Success is a visitor understanding the work in the first minute
and downloading the CV, watching a class or sending a message.

## Positioning

A personal site, not a template: a printed-portfolio identity (the work-in-
progress plates printed in black and white, the amber safelight on their
numbers) with everything editable from the Django admin, in Spanish and
English, with a functional contact form and WhatsApp. The factual copy belongs
to Javier; no metrics, testimonials or client logos are invented.

## Operating Context

- Public routes: `/`, `/aprendamos/` and `/blog/` in Spanish; `/en/`,
  `/en/aprendamos/` and `/en/blog/` in English.
- Content edited at `/admin/`: site content (singleton), projects, posts,
  Aprendamos topics (`Temas de Aprendamos`) and videos (`Videos de Aprendamos`),
  contact messages, and the CV PDF (English CV optional).
- Aprendamos is a section on the home page and a catalog page. Videos live on
  YouTube as **unlisted** (`No listado`, not private) and are pasted by URL;
  thumbnails come from YouTube, no image upload is needed. The section, its
  dock station, nav links and sitemap entry appear only when `show_training` is
  on and at least one video is published.
- Contact form posts to the home, stores a `ContactMessage`, and sends to
  `contacto@javierhenao.com` through Resend (HTTPS API). A WhatsApp link
  (`wa.me/573104293734`) is shown next to the form.
- Deployed on Railway with PostgreSQL; assets are versioned with
  `ASSET_VERSION` to survive the CDN/browser cache.
- The site is used on small phones and large desktops; both themes follow the
  system preference until the visitor uses the nav toggle.

## Capabilities and Constraints

- Django 6, Python 3.13, PostgreSQL, WhiteNoise, Gunicorn, Resend, Railway.
- Dark and light themes; Spanish and English UI plus bilingual content fields
  with fallback to Spanish.
- Constraints: keep routes, content truth and admin editability; do not
  replace the established visual world without an explicit request; no
  fabricated proof; the admin stays in Spanish.
- Accessibility target: WCAG 2.2 AA (keyboard, focus visible, skip link, error
  summary, sufficient contrast, reduced motion, reduced transparency, language
  attributes). The video player is a native modal `<dialog>`; filter tabs are
  buttons with `aria-pressed`; all classes remain visible and linked to YouTube
  without JavaScript.
- Home navigation: a fixed section dock (`Inicio · Perfil · Trayectoria ·
  Proyectos · Aprendamos · Contacto`) with scroll spy, smooth anchors, and
  pointer/focus magnification on fine pointers; on phones it becomes an icon
  bar with the active station's label above it.
- Project plates: real capture of this portfolio, real CASIN capture, and a
  designed brand cover for Proyecto Web App (still in progress); replace the
  cover with a real capture when available.
- The blog is hidden from the navigation until real entries exist
  (`show_blog` in the admin); the routes remain available.
- Career content (experience, certifications, skills, languages) is sourced
  from Javier's CV and editable in the admin. GitHub profile is linked; no
  LinkedIn URL was supplied.

## Brand Commitments

- Name: Javier Henao. Rol: Python FullStack Developer.
- Visual world: Darkroom — warm print black, fibre-white ink, one amber
  safelight, grayscale photographs, zero radius, hairline rules, Sofia Sans
  Extra Condensed capitals over Barlow.
- Voice: direct, lab-note and collector's-sheet exact; no marketing adjectives.
- Motion: the page stays still while scrolling like a print; motion answers a
  visitor action only — dock magnification, topic-tab crossfade, shared-element
  title and frame from card to player, and a blurred scrim that focuses the
  video. Every spatial motion has a reduced-motion path.
