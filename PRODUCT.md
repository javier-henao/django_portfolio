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

Personal multi-page portfolio, teaching profile, blog and free class catalog
of Javier Henao. It presents who he is (profile and technical competencies),
his teaching (areas, virtual teaching, teacher training and experience), his
career (professional experience, academic background and certifications), the
projects he has built, his writing, his classes in Aprendamos (embedded YouTube
videos kept unlisted), and gives visitors the CV as a PDF (Spanish or English by
language) and a direct way to get in touch. Success is a visitor understanding
the work in the first minute and downloading the CV, watching a class or
sending a message.

## Positioning

A personal site, not a template: a printed-portfolio identity (the work-in-
progress plates printed in black and white, the amber safelight on their
numbers) with everything editable from the Django admin, in Spanish and
English, with a functional contact form and WhatsApp. The factual copy belongs
to Javier; no metrics, testimonials or client logos are invented.

## Operating Context

- Public routes (multi-page): `/`, `/perfil/`, `/docencia/`, `/trayectoria/`,
  `/proyectos/`, `/aprendamos/`, `/contacto/` and `/blog/` in Spanish; the same
  slugs under `/en/` in English.
- Content edited at `/admin/`: site content (singleton incl. location and CV),
  projects, posts, experiences (professional and teaching), education (academic
  and teacher training), certifications, technical competencies, teaching
  contents (areas and virtual teaching), Aprendamos topics and videos, and
  contact messages.
- Aprendamos is a catalog page, a home teaser once videos exist, and a
  coming-soon page while there are none. Videos live on YouTube as **unlisted**
  (`No listado`, not private) and are pasted by URL; thumbnails come from
  YouTube. While `show_training` is on, the page, its dock station, the Explora
  row and sitemap entry are visible; with no published videos the page shows
  **Próximamente / Coming soon** with a link to Contact. The home teaser
  appears only when at least one video is published.
- Each published video has an in-app lesson page (`/aprendamos/<slug>/`, ES/EN)
  with the video loaded on play, prerequisites, practice steps with hints,
  success criteria, downloadable starter/dataset/notebook/solution files served
  by the app, and an in-browser code editor that saves to `localStorage`,
  copies, downloads and resets code. Python lessons can run code in the browser
  with Pyodide on demand; no student code runs on the server. Uploaded lesson
  files require persistent media storage (Railway volume `/data` or S3/R2).
- Contact form lives on `/contacto/`, stores a `ContactMessage`, and sends to
  `contacto@javierhenao.com` through Resend (HTTPS API). WhatsApp, email,
  LinkedIn, GitHub and location are shown next to the form.
- CV downloads: Spanish pages serve `Javier_Henao_CV_Docencia.pdf`; English
  pages serve `Javier_Henao_CV_Docencia_EN.pdf` (generated from the same CV).
  Admin uploads (CV / CV inglés) are used only while their files exist in
  storage; otherwise the repository PDFs are linked (no broken media links).
- Deployed on Railway with PostgreSQL; one CSS file and `site.js` are
  fingerprinted by the staticfiles manifest and served with immutable caching,
  so CDN/browser caches cannot pin an old asset. CSP (nonce scripts), HSTS,
  Permissions-Policy and canonical-host redirects protect the public domain.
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
- Navigation: a minimal top bar (wordmark, theme, language, CV) plus a fixed
  page dock (`Inicio · Perfil · Docencia · Trayectoria · Proyectos · Aprendamos ·
  Blog` when enabled `· Contacto`) on every page with `aria-current="page"`, pointer/focus
  magnification on fine pointers, and an icon bar with the active label above
  it on phones. The footer groups every page link in a two-column block plus a
  short links block (CV, GitHub, LinkedIn) and a copyright bar. Old one-page
  hashes (`/#perfil`, `/#contacto`...) redirect to their pages in JS.
- Home is a short landing (compact hero with Trabajo destacado, Explora page
  index, Aprendamos teaser when available) — not a single long page, and no
  repeated CV close band. Explora puts Docencia and Proyectos first for the two
  target audiences.
- Voice: first person, warm and precise; no marketing adjectives. The hero,
  Perfil sheet and Contacto show an editable availability line ("Abierto a
  oportunidades en desarrollo de software y docencia." / EN "Open to
  opportunities in software development and teaching.").
- Projects: CASIN, EmoScope, Churn, Cloud Computing Labs, PTM checklist and
  industrial automation from the CV plus Personal Portfolio and Web App
  Project. Real captures exist for CASIN, Personal Portfolio and Web App
  Project; the other five use a typographic brand plate. Public GitHub
  repositories are linked where they exist (EmoScope, churn_predictor, PTM,
  django_portfolio, ProyectoWeb) via `repo_url`, shown as `Código en GitHub`; no
  repository URL is invented for projects without a real link.
- The blog is hidden from the footer/dock until real entries exist
  (`show_blog` in the admin); the routes remain available.
- Content is sourced from Javier's CV Docencia (Dec 2026): profile, teaching
  areas, virtual teaching, teacher training, teaching experience, three
  Smurfit Westrock roles (2007–present), five academic programs, three
  teacher-training items, six certifications, six technical competency groups
  and languages (Spanish native, English B1 technical reading); all editable in
  the admin. Location El Cerrito, Valle del Cauca; LinkedIn and GitHub linked.
- Content truth decisions: AI specialization is in progress with expected
  graduation March 2027; teaching/technical competencies are kept out of the
  Smurfit job duties; Scrum SFPC and DevTalles were removed from certifications
  per the CV.

## Brand Commitments

- Name: Javier Henao. Rol: Ingeniero de Software | Docente de tecnología y
  robótica (EN: Software Engineer | Technology and Robotics Teacher). La docencia
  universitaria se presenta como formación (Diplomado UNAL y curso UNAD), no
  como cargo ejercido.
- Visual world: Darkroom — warm print black, fibre-white ink, one amber
  safelight, grayscale photographs, zero radius, hairline rules, Sofia Sans
  Extra Condensed capitals over Barlow.
- Voice: direct, lab-note and collector's-sheet exact; no marketing adjectives.
- Motion: the page stays still while scrolling like a print; motion answers a
  visitor action only — dock magnification, topic-tab crossfade, shared-element
  title and frame from card to player, and a blurred scrim that focuses the
  video. Every spatial motion has a reduced-motion path.

## UX architecture

- UI/UX governance lives in [`docs/ui-ux/`](docs/ui-ux/README.md): UX
  principles, information map, voice and tone, component catalog,
  accessibility/QA checklist and design decisions.
- Privacy: no user analytics or tracking. Experience metrics are CI checks
  (axe-core, overflow, keyboard/focus flows) and local Lighthouse checks
  documented in `docs/ui-ux/accesibilidad-qa.md`.
- Private panel conventions: accessible destructive confirmations, form error
  summaries with focus, password visibility toggle, sliding 15-minute session
  with a 60-second warning and **Extender sesión** (`SESSION_WARN_SECONDS`), and
  reversible hide/restore for trash threads and drafts.
