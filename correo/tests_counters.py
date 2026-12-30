from django.test import Client

from . import contadores
from .models import BorradorCorreo
from .tests_mail import PanelMailBase


class CountersTests(PanelMailBase):
    def test_folder_counts_and_draft_count(self):
        BorradorCorreo.objects.create(modo="nuevo", to_texto="ada@example.org", asunto="Borrador")
        response = self.client.get("/panel/correo/")
        self.assertEqual(response.status_code, 200)
        menu = {item["clave"]: item["count"] for item in response.context["carpetas_menu"]}
        self.assertEqual(menu["inbox"], 3)  # 2 + 1 correos en los dos hilos del fake
        self.assertEqual(menu["borradores"], 1)
        self.assertEqual(menu["sent"], 0)
        self.assertEqual(menu["archive"], 0)
        self.assertEqual(menu["spam"], 0)
        self.assertEqual(menu["trash"], 0)
        self.assertContains(response, 'aria-label="3 correos"')
        body = response.content.decode()
        self.assertIn('aria-label="1 correo"', body)
        self.assertIn('aria-label="0 correos"', body)

    def test_counts_are_cached_between_requests(self):
        self.client.get("/panel/correo/")
        calls_before = [c for c in self.fake.calls if c[0] == "list_threads" and c[1]["folder"] == "sent"]
        self.client.get("/panel/correo/")
        calls_after = [c for c in self.fake.calls if c[0] == "list_threads" and c[1]["folder"] == "sent"]
        self.assertEqual(len(calls_before), 1)
        self.assertEqual(len(calls_after), 1)

    def test_unread_count_and_public_header_badge_for_superuser_only(self):
        self.assertEqual(contadores.contar_no_leidos(), 1)
        home = self.client.get("/")
        body = home.content.decode()
        self.assertIn("panel-access-badge", body)
        self.assertIn("Acceso al panel privado (1 sin leer)", body)
        english = self.client.get("/en/")
        self.assertContains(english, "Access to private panel (1 unread)")
        self.assertContains(english, "panel-access-badge")

        anonymous = Client().get("/")
        anon_body = anonymous.content.decode()
        self.assertNotIn("panel-access-badge", anon_body)
        self.assertNotIn("sin leer", anon_body)
        self.assertIn('aria-label="Acceso al panel privado"', anon_body)

    def test_reading_threads_clears_badge_and_invalidates_cache(self):
        self.assertEqual(contadores.contar_no_leidos(), 1)
        self.client.get("/panel/correo/hilo/th-1/")
        self.assertEqual(contadores.contar_no_leidos(), 0)
        body = self.client.get("/").content.decode()
        self.assertNotIn("panel-access-badge", body)
        self.assertIn('aria-label="Acceso al panel privado"', body)

    def test_no_badge_when_resend_not_configured(self):
        with self.settings(RESEND_INBOX_API_KEY="", RESEND_INBOX_ID=""):
            self.assertEqual(contadores.contar_no_leidos(), 0)
            body = self.client.get("/").content.decode()
        self.assertNotIn("panel-access-badge", body)
