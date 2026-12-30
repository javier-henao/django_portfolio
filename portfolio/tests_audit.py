import re
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.middleware.csp import ContentSecurityPolicyMiddleware
from django.test import RequestFactory, TestCase

from django_portfolio import urls

from . import views


class SecurityHeadersTests(TestCase):
    def test_csp_header_uses_a_nonce_shared_with_inline_scripts(self):
        response = self.client.get("/")
        csp = response["Content-Security-Policy"]
        body = response.content.decode()

        self.assertIn("default-src 'self'", csp)
        self.assertIn("script-src 'self' 'nonce-", csp)
        self.assertIn("frame-src https://www.youtube-nocookie.com", csp)
        self.assertIn("object-src 'none'", csp)
        self.assertIn("frame-ancestors 'none'", csp)

        nonce = re.search(r"'nonce-([A-Za-z0-9_-]+)'", csp).group(1)
        self.assertGreaterEqual(body.count(f'nonce="{nonce}"'), 3)
        self.assertIn(f'<script type="application/ld+json" nonce="{nonce}">', body)
        self.assertIn(f'<script nonce="{nonce}">', body)

    def test_hsts_permissions_policy_and_nosniff_on_https(self):
        response = self.client.get("/", secure=True)

        self.assertEqual(
            response["Strict-Transport-Security"], "max-age=31536000"
        )
        self.assertEqual(
            response["Permissions-Policy"],
            "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
        )
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["X-Frame-Options"], "DENY")

    def test_404_has_csp_nonce_and_manifest_assets(self):
        response = self.client.get("/esta-pagina-no-existe/")
        body = response.content.decode()
        csp = response["Content-Security-Policy"]
        nonce = re.search(r"'nonce-([A-Za-z0-9_-]+)'", csp).group(1)

        self.assertEqual(response.status_code, 404)
        self.assertIn(f'<script nonce="{nonce}">', body)
        self.assertNotIn("?v=", body)
        self.assertNotIn("fonts.css", body)
        self.assertRegex(
            body,
            r'<link rel="stylesheet" href="/static/main(\.[0-9a-f]{12})?\.css">',
        )

    def test_500_view_renders_nonce_and_contact_without_database(self):
        request = RequestFactory().get("/")
        middleware = ContentSecurityPolicyMiddleware(views.server_error)
        response = middleware(request)
        body = response.content.decode()
        nonce = re.search(r"'nonce-([A-Za-z0-9_-]+)'", response["Content-Security-Policy"]).group(1)

        self.assertEqual(response.status_code, 500)
        self.assertEqual(urls.handler500, "portfolio.views.server_error")
        self.assertIn(f'<script nonce="{nonce}">', body)
        self.assertIn("Error interno del servidor", body)
        self.assertIn("Internal server error", body)
        self.assertIn(
            'href="mailto:contacto@javierhenao.com">contacto@javierhenao.com</a>',
            body,
        )
        self.assertNotIn("Estamos revisando el problema", body)
        self.assertNotIn("?v=", body)

    def test_canonical_host_redirects_railway_and_www(self):
        for host in (
            "web-production-1ee9b.up.railway.app",
            "www.javierhenao.com",
            "otro-host.example",
        ):
            with self.subTest(host=host):
                response = self.client.get(
                    "/perfil/?desde=auditoria", HTTP_HOST=host
                )
                self.assertEqual(response.status_code, 301)
                self.assertEqual(
                    response["Location"],
                    "https://javierhenao.com/perfil/?desde=auditoria",
                )

    def test_healthz_and_testserver_are_not_redirected(self):
        health = self.client.get(
            "/healthz/", HTTP_HOST="web-production-1ee9b.up.railway.app"
        )
        self.assertEqual(health.status_code, 200)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_healthz_only_reports_status(self):
        response = self.client.get("/healthz/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        self.assertEqual(response["Cache-Control"], "max-age=0, no-cache, no-store, must-revalidate, private")

    def test_readyz_checks_database_and_is_exempt_from_canonical_redirect(self):
        response = self.client.get("/readyz/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        railway = self.client.get(
            "/readyz/", HTTP_HOST="web-production-1ee9b.up.railway.app"
        )
        self.assertEqual(railway.status_code, 200)

    def test_healthz_is_liveness_without_database_and_readyz_fails_sin_bd(self):
        with patch("portfolio.views.connection.cursor", side_effect=RuntimeError("db caída")):
            self.assertEqual(self.client.get("/healthz/").status_code, 200)
            ready = self.client.get("/readyz/")
        self.assertEqual(ready.status_code, 503)
        self.assertEqual(ready.json(), {"status": "error"})


class JsonLdLocalizationTests(TestCase):
    def test_english_jsonld_uses_english_skills(self):
        body = self.client.get("/en/").content.decode()

        self.assertIn('"Cybersecurity"', body)
        self.assertIn('"Virtual teaching"', body)
        self.assertNotIn('"Ciberseguridad"', body)
        self.assertNotIn('"Docencia virtual"', body)

    def test_spanish_jsonld_keeps_spanish_skills(self):
        body = self.client.get("/").content.decode()

        self.assertIn('"Ciberseguridad"', body)
        self.assertIn('"Docencia virtual"', body)


class StaticAssetTests(TestCase):
    def test_single_hashed_stylesheet_without_query_version(self):
        body = self.client.get("/").content.decode()

        self.assertNotIn("?v=", body)
        self.assertNotIn("fonts.css", body)
        self.assertNotIn("tokens.css", body)
        self.assertNotIn("base.css", body)
        self.assertRegex(
            body,
            r'<link rel="stylesheet" href="/static/main(\.[0-9a-f]{12})?\.css">',
        )
        self.assertRegex(
            body,
            r'<script src="/static/site(\.[0-9a-f]{12})?\.js" defer></script>',
        )

    def test_css_accessibility_and_motion_guards(self):
        css = (
            Path(settings.BASE_DIR) / "portfolio/static/main.css"
        ).read_text()
        availability = re.search(r"\.hero-availability \{[^}]+\}", css).group(0)

        self.assertIn("scroll-padding-bottom: calc(104px", css)
        self.assertIn("scroll-padding-bottom: calc(88px", css)
        self.assertIn("font-size: var(--text-sm)", availability)
        self.assertRegex(css, r"a\.wordmark \{[^}]*min-height: 44px")
        self.assertRegex(css, r"\.work-link \{[^}]*min-height: 32px")
        self.assertRegex(
            css,
            r"\.section-dock\[data-tracking=\"true\"\] \.dock-item \{[^}]*will-change: transform",
        )
        self.assertNotRegex(
            css,
            r"\.section-dock\[data-magnify=\"true\"\] \.dock-item \{[^}]*will-change",
        )


class SearchPresentationTests(TestCase):
    def test_home_titles_and_descriptions_are_role_led(self):
        spanish = self.client.get("/")
        self.assertContains(
            spanish,
            "<title>Javier Henao | Ingeniero de Software y Docente de Tecnología</title>",
        )
        self.assertContains(
            spanish,
            'content="Javier Henao, ingeniero de software y docente de tecnología en El Cerrito, Valle del Cauca. Proyectos con Python y Django, docencia en datos e IA."',
        )
        self.assertContains(
            spanish, '<meta name="application-name" content="Javier Henao">'
        )
        self.assertContains(spanish, '<meta name="author" content="Javier Henao">')

        english = self.client.get("/en/")
        self.assertContains(
            english,
            "<title>Javier Henao | Software Engineer and Technology Teacher</title>",
        )
        self.assertContains(
            english,
            'content="Javier Henao, software engineer and technology teacher in El Cerrito, Valle del Cauca, Colombia. Python and Django projects, teaching in data and AI."',
        )

    def test_jsonld_declares_website_and_person_with_alternate_name(self):
        import json

        body = self.client.get("/").content.decode()
        raw = re.search(
            r'<script type="application/ld\+json" nonce="[^"]+">(.*?)</script>',
            body,
            re.S,
        ).group(1)
        data = json.loads(raw)
        graph = {item["@type"]: item for item in data["@graph"]}

        self.assertEqual(data["@context"], "https://schema.org")
        self.assertEqual(graph["WebSite"]["name"], "Javier Henao")
        self.assertEqual(graph["WebSite"]["alternateName"], "Javier Henao Hernández")
        self.assertEqual(graph["Person"]["alternateName"], "Javier Henao Hernández")
        self.assertEqual(
            graph["Person"]["jobTitle"],
            "Ingeniero de Software | Docente de tecnología y robótica",
        )
        self.assertEqual(graph["WebSite"]["author"]["@id"], graph["Person"]["@id"])

    def test_inner_page_titles_and_descriptions_are_current(self):
        cases = [
            (
                "/perfil/",
                "Perfil profesional | Javier Henao",
                "docente de tecnología y robótica",
            ),
            (
                "/docencia/",
                "Docencia en tecnología y robótica | Javier Henao",
                "programación, datos e IA, ciberseguridad, robótica",
            ),
            (
                "/trayectoria/",
                "Trayectoria y experiencia | Javier Henao",
                "docente de tecnología.",
            ),
            (
                "/proyectos/",
                "Proyectos de software, datos e IA | Javier Henao",
                "software, datos e inteligencia artificial",
            ),
            (
                "/contacto/",
                "Contacto | Javier Henao",
                "proyectos de software, docencia",
            ),
        ]
        for path, title, description in cases:
            with self.subTest(path=path):
                response = self.client.get(path)
                body = response.content.decode()
                self.assertIn(f"<title>{title}</title>", body)
                self.assertIn('name="description" content="', body)
                self.assertIn(description, body)
                self.assertNotIn("docente universitario", body)
                self.assertNotIn("Docencia universitaria", body)

        english = self.client.get("/en/docencia/")
        self.assertContains(
            english,
            "<title>Teaching technology and robotics | Javier Henao</title>",
        )
        self.assertContains(
            english,
            "Teaching by Javier Henao: programming, data and AI, cybersecurity, robotics, virtual teaching and teacher training.",
        )

    def test_sitemap_includes_lastmod(self):
        sitemap = self.client.get("/sitemap.xml")
        self.assertRegex(
            sitemap.content.decode(),
            r"<lastmod>\d{4}-\d{2}-\d{2}</lastmod>",
        )


class InteractionEnhancementTests(TestCase):
    def test_home_hero_ctas_request_magnetic_enhancement(self):
        body = self.client.get("/").content.decode()
        self.assertEqual(body.count("data-magnetic"), 2)

    def test_contact_submit_has_progress_markup(self):
        body = self.client.get("/contacto/").content.decode()
        self.assertIn('data-sending-label="Enviando…"', body)
        self.assertIn('class="btn-progress-label"', body)
        self.assertIn('class="btn-progress-bar"', body)
        self.assertIn('aria-hidden="true"', body)

    def test_projects_images_use_handoff_wrapper(self):
        body = self.client.get("/proyectos/").content.decode()
        self.assertIn('class="plate-media"', body)
        self.assertIn("data-image-handoff", body)
        self.assertIn('width="1024" height="768"', body)

    def test_training_tabs_include_sliding_indicator(self):
        from .models import TrainingTopic, TrainingVideo

        topic = TrainingTopic.objects.create(name="Programación")
        TrainingVideo.objects.create(
            topic=topic,
            title="Clase",
            youtube_url="https://youtu.be/dQw4w9WgXcQ",
        )
        body = self.client.get("/aprendamos/").content.decode()
        self.assertIn('class="topic-tab-indicator"', body)
        self.assertIn('aria-hidden="true"', body)

    def test_css_motion_patterns_are_guarded(self):
        css = (
            Path(settings.BASE_DIR) / "portfolio/static/main.css"
        ).read_text()
        self.assertIn("@keyframes toggle-squash", css)
        self.assertIn("@keyframes btn-progress", css)
        self.assertIn(".btn[data-magnetic]", css)
        self.assertIn(".topic-tab-indicator", css)
        self.assertNotIn('.topic-tab[aria-pressed="true"]::after', css)
        self.assertIn(".plate-media img.is-loading", css)
        self.assertIn(".btn-progress-bar", css)


class PanelAccessButtonTests(TestCase):
    def test_spanish_pages_link_to_private_panel(self):
        for path in ("/", "/perfil/", "/en/"):
            with self.subTest(path=path):
                body = self.client.get(path).content.decode()
                self.assertIn('class="panel-access" href="/panel/"', body)

    def test_spanish_button_text_and_label(self):
        body = self.client.get("/").content.decode()
        self.assertIn('aria-label="Acceso al panel privado"', body)
        self.assertIn('<span class="panel-access-label">Acceso</span>', body)

    def test_english_button_text_and_label(self):
        body = self.client.get("/en/").content.decode()
        self.assertIn('aria-label="Access to private panel"', body)
        self.assertIn('<span class="panel-access-label">Access</span>', body)


class FooterAndCloseBandTests(TestCase):
    def test_home_has_no_redundant_cv_close_band(self):
        body = self.client.get("/").content.decode()
        self.assertNotIn('class="close', body)
        self.assertNotIn("El CV completo, en PDF", body)
        self.assertNotIn("grained", body)

    def test_footer_groups_pages_and_external_links(self):
        spanish = self.client.get("/")
        self.assertContains(spanish, 'class="footer-pages"')
        self.assertContains(spanish, 'aria-label="Páginas del sitio"')
        self.assertContains(spanish, 'class="footer-pages-list"')
        self.assertContains(spanish, 'class="footer-links-list"')
        self.assertContains(spanish, 'class="container footer-base"')
        self.assertContains(spanish, "Páginas")
        self.assertContains(spanish, "Enlaces")
        self.assertContains(spanish, "El Cerrito, Valle del Cauca")
        english = self.client.get("/en/")
        self.assertContains(english, "Pages")
        self.assertContains(english, "Links")

    def test_profile_admin_no_longer_exposes_cv_heading(self):
        user = User.objects.create_superuser(
            "tester", "tester@example.com", "test-pass-123"
        )
        self.client.force_login(user)
        response = self.client.get("/admin/portfolio/profile/add/")
        self.assertNotContains(response, 'name="cv_heading"')
        self.assertNotContains(response, 'name="cv_heading_en"')


class ProfileSkillsAdminTests(TestCase):
    def test_profile_admin_exposes_english_skills(self):
        user = User.objects.create_superuser(
            "tester", "tester@example.com", "test-pass-123"
        )
        self.client.force_login(user)

        response = self.client.get("/admin/portfolio/profile/add/")
        self.assertContains(response, 'name="skills"')
        self.assertContains(response, 'name="skills_en"')
        self.assertContains(response, 'name="full_name"')
