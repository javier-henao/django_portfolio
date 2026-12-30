from django.test import Client

from . import contadores
from .models import BorradorCorreo, ContadorCache
from .tests_mail import PanelMailBase


class CountersTests(PanelMailBase):
    def _limpiar_llamadas(self):
        self.fake.calls.clear()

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

    def test_counts_are_cached_in_database_between_requests(self):
        self.client.get("/panel/correo/")
        calls_before = [c for c in self.fake.calls if c[0] == "list_threads" and c[1]["folder"] == "sent"]
        self.client.get("/panel/correo/")
        calls_after = [c for c in self.fake.calls if c[0] == "list_threads" and c[1]["folder"] == "sent"]
        self.assertEqual(len(calls_before), 1)
        self.assertEqual(len(calls_after), 1)
        self.assertTrue(ContadorCache.objects.exists())

    def test_invalidate_forces_recompute_and_reflects_new_state(self):
        self.assertEqual(contadores.contar_no_leidos(), 1)
        self._limpiar_llamadas()
        # Caché en BD: no vuelve a llamar a Resend
        self.assertEqual(contadores.contar_no_leidos(), 1)
        self.assertEqual(len([c for c in self.fake.calls if c[0] == "list_threads"]), 0)
        # El correo se marca leído en Resend (otro worker/proceso)
        self.fake.threads[0]["read"] = True
        for email in self.fake.emails["th-1"]:
            email["read"] = True
        # Sin invalidar aún se mantiene el valor cacheado
        self.assertEqual(contadores.contar_no_leidos(), 1)
        contadores.invalidar()
        self.assertEqual(contadores.contar_no_leidos(), 0)

    def test_unread_count_and_public_header_badge_for_all_visitors(self):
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
        self.assertIn("panel-access-badge", anon_body)
        self.assertIn("Acceso al panel privado (1 sin leer)", anon_body)

    def test_reading_threads_clears_badge_and_invalidates_cache(self):
        self.assertEqual(contadores.contar_no_leidos(), 1)
        self.client.get("/panel/correo/hilo/th-1/")
        self.assertEqual(contadores.contar_no_leidos(), 0)
        body = self.client.get("/").content.decode()
        self.assertNotIn("panel-access-badge", body)
        self.assertIn('aria-label="Acceso al panel privado"', body)

    def test_webhook_invalidates_cached_unread_count(self):
        # Caché con 1 no leído
        self.assertEqual(contadores.contar_no_leidos(), 1)
        self.assertTrue(ContadorCache.objects.exists())
        # Simula que el correo se leyó y el webhook de Resend avisa de otro evento inbox
        self.fake.threads[0]["read"] = True
        for email in self.fake.emails["th-1"]:
            email["read"] = True
        import base64
        import hashlib
        import hmac
        import json
        import time

        from .tests_mail import INBOX_SETTINGS

        body = json.dumps({"type": "inbox.email.received", "data": {"email_id": "em-x"}}).encode()
        secret = INBOX_SETTINGS["RESEND_WEBHOOK_SECRET"]
        ts = str(int(time.time()))
        event_id = "evt-counter-1"
        key = base64.b64decode(secret[6:])
        signed = f"{event_id}.{ts}.".encode() + body
        signature = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode()
        response = self.client.post(
            "/panel/correo/webhooks/resend/",
            data=body,
            content_type="application/json",
            HTTP_SVIX_ID=event_id,
            HTTP_SVIX_TIMESTAMP=ts,
            HTTP_SVIX_SIGNATURE=f"v1,{signature}",
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ContadorCache.objects.exists())
        self.assertEqual(contadores.contar_no_leidos(), 0)

    def test_no_badge_when_resend_not_configured(self):
        with self.settings(RESEND_INBOX_API_KEY="", RESEND_INBOX_ID=""):
            self.assertEqual(contadores.contar_no_leidos(), 0)
            body = self.client.get("/").content.decode()
        self.assertNotIn("panel-access-badge", body)
