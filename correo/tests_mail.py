import base64
import hashlib
import hmac
import json
import tempfile
import time
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from ._test_fakes import FakeResend
from .models import (
    AdjuntoEntrante,
    BorradorCorreo,
    EventoCuota,
    EventoWebhook,
    MensajeEntrante,
)

User = get_user_model()
INBOX_SETTINGS = {
    "RESEND_INBOX_API_KEY": "re_test_key",
    "RESEND_INBOX_ID": "inbox-1",
    "RESEND_WEBHOOK_SECRET": "whsec_" + base64.b64encode(b"test-webhook-secret").decode(),
    "MAIL_INBOUND_SECRET": "inbound-secret",
    "RESEND_DAILY_LIMIT": 100,
    "RESEND_MONTHLY_LIMIT": 3000,
}


class PanelMailBase(TestCase):
    def setUp(self):
        cache.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings_override = override_settings(
            PRIVATE_MAIL_ROOT=Path(self.tmp.name), **INBOX_SETTINGS
        )
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.admin = User.objects.create_superuser("root", "root@example.com", "Clave-Muy-Segura-123")
        self.client.force_login(self.admin)
        self.fake = FakeResend()
        self.patcher = patch("correo.resend_client.client", return_value=self.fake)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def crear_adjunto_local(self):
        msg = MensajeEntrante.objects.create(
            message_id="<msg-1@example.org>",
            remitente="Ada Lovelace <ada@example.org>",
            destinatarios="contacto@javierhenao.com",
            asunto="Consulta de proyecto",
            cuerpo_texto="Hola",
        )
        rel = "inbound/test/propuesta.pdf"
        path = Path(self.tmp.name) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"%PDF-1.4 fake")
        adj = AdjuntoEntrante.objects.create(
            mensaje=msg,
            nombre="propuesta.pdf",
            content_type="application/pdf",
            tamano=13,
            ruta=rel,
        )
        return msg, adj


class PanelConfigTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("root", "root@example.com", "Clave-Muy-Segura-123")
        self.client.force_login(self.admin)

    @override_settings(RESEND_INBOX_API_KEY="", RESEND_INBOX_ID="")
    def test_mail_views_show_setup_when_not_configured(self):
        response = self.client.get("/panel/correo/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Falta conectar Resend Inboxes")
        self.assertContains(response, "RESEND_INBOX_API_KEY")
        self.assertContains(response, "RESEND_INBOX_ID")
        self.assertEqual(self.client.get("/panel/correo/redactar/").status_code, 200)
        self.assertContains(self.client.get("/panel/correo/redactar/"), "Falta conectar Resend Inboxes")

    @override_settings(RESEND_INBOX_API_KEY="", RESEND_INBOX_ID="")
    def test_agenda_and_analyzer_work_without_resend(self):
        for path in ("/panel/", "/panel/contactos/", "/panel/tareas/", "/panel/calendario/", "/panel/archivos/"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)


class PanelMailViewsTests(PanelMailBase):
    def test_bandeja_lists_threads_labels_and_filters(self):
        response = self.client.get("/panel/correo/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Consulta de proyecto")
        self.assertContains(response, "Ada Lovelace")
        self.assertContains(response, "Clientes")
        self.assertContains(response, "2 mensajes")
        self.assertContains(response, "No leído")

        self.client.get("/panel/correo/?carpeta=archive&etiqueta=lbl-1&sin_leer=1")
        self.assertEqual(
            self.fake.calls[-1],
            ("list_threads", {"folder": "archive", "label": "lbl-1", "read": False, "limit": 50}),
        )
        self.client.get("/panel/correo/?q=proyecto")
        self.assertEqual(self.fake.calls[-1][0], "search_threads")

    def test_bandeja_shows_resend_error(self):
        from .resend_client import ResendError

        with patch.object(self.fake, "list_threads", side_effect=ResendError("Resend caído", status=500)):
            response = self.client.get("/panel/correo/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Resend caído")

    def test_hilo_sanitizes_html_blocks_images_and_matches_local_attachment(self):
        msg, adj = self.crear_adjunto_local()
        response = self.client.get("/panel/correo/hilo/th-1/")
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn("Consulta de proyecto", body)
        self.assertNotIn("<script>alert(1)</script>", body)
        self.assertNotIn("onclick", body)
        self.assertIn('data-remote-src="https://tracker.example/pixel.png"', body)
        self.assertNotIn('<img src="https://tracker.example/pixel.png"', body)
        self.assertIn("Mostrar imágenes", body)
        self.assertIn(f"/panel/archivos/?adjunto={adj.pk}", body)
        self.assertIn("Solo en Resend", body)  # el segundo mensaje no tiene adjuntos locales
        # Se marcó como leído
        self.assertIn(("th-1", {"read": True}), self.fake.updated_threads)

    def test_hilo_actions(self):
        response = self.client.post("/panel/correo/hilo/th-1/", {"accion": "no_leido"})
        self.assertEqual(response.status_code, 302)
        self.assertIn(("th-1", {"read": False}), self.fake.updated_threads)

        response = self.client.post("/panel/correo/hilo/th-1/", {"accion": "archivar"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/panel/correo/")
        self.assertIn(("th-1", {"folder": "archive"}), self.fake.updated_threads)

        self.client.post("/panel/correo/hilo/th-1/", {"accion": "etiquetas", "etiquetas": ["lbl-1", "lbl-2"]})
        self.assertEqual(self.fake.labels_set[-1], ("th-1", ["lbl-1", "lbl-2"]))

    def test_compose_get_and_send_new_with_cv_and_file(self):
        response = self.client.get("/panel/correo/redactar/?para=ada@example.org")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Adjuntar CV (Español)")
        self.assertContains(response, "Adjuntar CV (English)")
        self.assertContains(response, "value=\"ada@example.org\"")

        uploaded = SimpleUploadedFile("nota.txt", b"hola", content_type="text/plain")
        response = self.client.post(
            "/panel/correo/redactar/",
            {
                "to": "ada@example.org, bob@example.org",
                "cc": "copia@example.org",
                "subject": "Propuesta",
                "html": "<p><strong>Hola</strong></p><script>alert(1)</script>",
                "text": "",
                "cv_es": "1",
                "archivos": uploaded,
                "accion": "enviar",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/panel/correo/")
        self.assertEqual(len(self.fake.sent), 1)
        draft_id, draft = self.fake.sent[0]
        self.assertEqual(draft_id, "draft-1")
        self.assertEqual(draft["to"], ["ada@example.org", "bob@example.org"])
        self.assertEqual(draft["cc"], ["copia@example.org"])
        self.assertEqual(draft["subject"], "Propuesta")
        self.assertNotIn("<script>", draft["html"])
        self.assertIn("<strong>Hola</strong>", draft["html"])
        self.assertTrue(draft["text"])
        self.assertEqual(len(draft["attachments"]), 2)
        cv = draft["attachments"][0]
        self.assertEqual(cv["filename"], "Javier_Henao_CV_Docencia.pdf")
        self.assertEqual(cv["content_type"], "application/pdf")
        self.assertTrue(base64.b64decode(cv["content"]).startswith(b"%PDF"))
        nota = draft["attachments"][1]
        self.assertEqual(nota["filename"], "nota.txt")
        self.assertEqual(base64.b64decode(nota["content"]), b"hola")
        evento = EventoCuota.objects.get(tipo=EventoCuota.TIPO_ENVIADO)
        self.assertEqual(evento.cantidad, 3)
        self.assertEqual(evento.origen, "panel")

    def test_compose_cv_english(self):
        response = self.client.post(
            "/panel/correo/redactar/",
            {
                "to": "ada@example.org",
                "subject": "CV",
                "html": "<p>Adjunto CV en inglés.</p>",
                "cv_en": "1",
                "accion": "enviar",
            },
        )
        self.assertEqual(response.status_code, 302)
        draft = self.fake.sent[0][1]
        self.assertEqual(draft["attachments"][0]["filename"], "Javier_Henao_CV_Docencia_EN.pdf")

    def test_compose_validation_errors(self):
        response = self.client.post(
            "/panel/correo/redactar/",
            {"to": "no-es-correo", "subject": "Hola", "html": "<p>Hola</p>", "accion": "enviar"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Correo inválido")
        self.assertEqual(len(self.fake.sent), 0)

        response = self.client.post(
            "/panel/correo/redactar/",
            {
                "to": "ada@example.org",
                "subject": "Hola",
                "html": "<p>Hola</p>",
                "archivos": SimpleUploadedFile("virus.exe", b"MZ", content_type="application/octet-stream"),
                "accion": "enviar",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Por seguridad no se permite adjuntar")
        self.assertEqual(len(self.fake.sent), 0)

        response = self.client.post(
            "/panel/correo/redactar/",
            {"to": "ada@example.org", "subject": "Hola", "html": "", "text": "", "accion": "enviar"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Escribe el mensaje antes de enviar")
        self.assertEqual(len(self.fake.sent), 0)

    def test_compose_autosave_draft_and_send(self):
        get_response = self.client.get("/panel/correo/responder/th-1/em-1/")
        self.assertEqual(get_response.status_code, 200)
        self.assertContains(get_response, "ada@example.org")
        self.assertContains(get_response, "Re: Consulta de proyecto")

        response = self.client.post(
            "/panel/correo/responder/th-1/em-1/",
            {"accion": "borrador", "html": "<p>Primera versión</p>", "draft_id": ""},
            HTTP_X_REQUESTED_WITH="fetch",
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertTrue(str(payload["draft_id"]).isdigit())
        borrador = BorradorCorreo.objects.get(pk=int(payload["draft_id"]))
        self.assertEqual(borrador.modo, "responder")
        self.assertEqual(borrador.thread_id, "th-1")
        self.assertEqual(borrador.email_id, "em-1")
        # El autosave es local: todavía no se llama a Resend
        self.assertEqual(len([c for c in self.fake.calls if c[0] == "create_draft"]), 0)

        response = self.client.post(
            "/panel/correo/responder/th-1/em-1/",
            {
                "accion": "borrador",
                "html": "<p>Segunda versión</p>",
                "draft_id": str(borrador.pk),
            },
            HTTP_X_REQUESTED_WITH="fetch",
        )
        self.assertEqual(response.json()["draft_id"], str(borrador.pk))
        borrador.refresh_from_db()
        self.assertIn("Segunda versión", borrador.html)

        response = self.client.post(
            "/panel/correo/responder/th-1/em-1/",
            {
                "accion": "enviar",
                "html": "<p>Respuesta final</p>",
                "draft_id": str(borrador.pk),
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/panel/correo/hilo/th-1/")
        self.assertEqual(len(self.fake.sent), 1)
        self.assertEqual(self.fake.sent[0][0], "draft-1")
        create_call = [c for c in self.fake.calls if c[0] == "create_draft"][0][1]
        self.assertEqual(create_call["thread_id"], "th-1")
        self.assertEqual(create_call["reply_to_email_id"], "em-1")
        self.assertEqual(EventoCuota.objects.get(tipo="enviado").cantidad, 1)
        self.assertEqual(BorradorCorreo.objects.count(), 0)

    def test_compose_autosave_saves_partial_draft_without_body(self):
        response = self.client.post(
            "/panel/correo/redactar/",
            {"accion": "borrador", "html": "", "to": "ada@example.org"},
            HTTP_X_REQUESTED_WITH="fetch",
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["draft_id"].isdigit())
        borrador = BorradorCorreo.objects.get(pk=int(payload["draft_id"]))
        self.assertEqual(borrador.to_texto, "ada@example.org")
        self.assertEqual(borrador.html, "")
        self.assertEqual(len([c for c in self.fake.calls if c[0] == "create_draft"]), 0)

    def test_compose_autosave_skips_completely_empty(self):
        response = self.client.post(
            "/panel/correo/redactar/",
            {"accion": "borrador", "html": ""},
            HTTP_X_REQUESTED_WITH="fetch",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "skipped": True})
        self.assertEqual(BorradorCorreo.objects.count(), 0)

    def test_compose_forward_endpoint(self):
        response = self.client.get("/panel/correo/reenviar/th-1/em-1/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "propuesta.pdf")
        self.assertContains(response, "Fw: Consulta de proyecto")

        response = self.client.post(
            "/panel/correo/reenviar/th-1/em-1/",
            {
                "to": "nuevo@example.org",
                "subject": "Fw: Consulta de proyecto",
                "html": "<p>Te reenvío esto.</p>",
                "cv_en": "1",
                "accion": "enviar",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/panel/correo/hilo/th-1/")
        self.assertEqual(len(self.fake.forwarded), 1)
        fwd = self.fake.forwarded[0]
        self.assertEqual(fwd["to"], ["nuevo@example.org"])
        self.assertEqual(len(fwd["attachments"]), 1)
        self.assertEqual(fwd["attachments"][0]["filename"], "Javier_Henao_CV_Docencia_EN.pdf")
        self.assertEqual(EventoCuota.objects.get(tipo="enviado").origen, "panel")

    def test_discard_draft(self):
        response = self.client.post("/panel/correo/borrador/draft-9/descartar/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/panel/correo/")

    def test_labels_page_create_delete(self):
        self.assertEqual(self.client.get("/panel/correo/etiquetas/").status_code, 200)
        response = self.client.post(
            "/panel/correo/etiquetas/", {"accion": "crear", "nombre": "Proveedores", "color": "#112233"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(any(label["name"] == "Proveedores" and label["color"] == "#112233" for label in self.fake.labels))
        self.client.post("/panel/correo/etiquetas/", {"accion": "eliminar", "label_id": "lbl-1"})
        self.assertFalse(any(label["id"] == "lbl-1" for label in self.fake.labels))

    def test_dashboard_and_quota_json(self):
        response = self.client.get("/panel/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Correo reciente")
        self.assertContains(response, "Consulta de proyecto")
        self.assertContains(response, "Cuota de correo")
        response = self.client.get("/panel/correo/cuota/?refresh=1")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["fuente"], "resend")
        self.assertEqual(data["diaria"]["usado"], 8)
        self.assertEqual(data["diaria"]["restante"], 92)
        self.assertEqual(data["mensual"]["usado"], 8)
        self.assertEqual(data["mensual"]["limite"], 3000)

    def test_attachment_analysis_view_and_download(self):
        msg, adj = self.crear_adjunto_local()
        response = self.client.get(f"/panel/archivos/?adjunto={adj.pk}")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Resultado: propuesta.pdf")

        response = self.client.get(f"/panel/correo/adjunto/{adj.pk}/descargar/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        # Consumir el streaming sin llamar a response.close(): en PostgreSQL de
        # pruebas, cerrar la respuesta emite request_finished y cierra la conexión.
        contenido = b"".join(response.streaming_content)
        self.assertTrue(contenido.startswith(b"%PDF-1.4"))

    def test_remote_image_proxy_rejects_private_urls(self):
        for url in ("http://127.0.0.1/x.png", "http://169.254.169.254/latest", "file:///etc/passwd", "ftp://example.org/x"):
            with self.subTest(url=url):
                response = self.client.get("/panel/correo/imagen/", {"url": url})
                self.assertEqual(response.status_code, 400)

    def test_remote_image_proxy_fetches_public_images(self):
        class FakeResponse:
            headers = {"Content-Type": "image/png"}

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, n=-1):
                return b"\x89PNG\r\n\x1a\n"

        with patch("correo.services.imagenes.url_publica", return_value=True), patch(
            "correo.services.imagenes.urllib.request.build_opener"
        ) as build:
            opener = build.return_value
            opener.open.return_value = FakeResponse()
            response = self.client.get("/panel/correo/imagen/", {"url": "https://example.org/a.png"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertEqual(response.content, b"\x89PNG\r\n\x1a\n")


class WebhookTests(PanelMailBase):
    def _firmar_svix(self, body: bytes, event_id="evt_1", ts=None):
        secret = INBOX_SETTINGS["RESEND_WEBHOOK_SECRET"]
        key = base64.b64decode(secret[6:])
        timestamp = str(ts or int(time.time()))
        signed = f"{event_id}.{timestamp}.".encode() + body
        signature = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode()
        return {
            "HTTP_SVIX_ID": event_id,
            "HTTP_SVIX_TIMESTAMP": timestamp,
            "HTTP_SVIX_SIGNATURE": f"v1,{signature}",
        }

    def test_resend_webhook_signature_and_idempotent_quota(self):
        body = json.dumps({"type": "inbox.email.received", "data": {"email_id": "em-9"}}).encode()
        headers = self._firmar_svix(body, "evt_1")
        response = self.client.post(
            "/panel/correo/webhooks/resend/", data=body, content_type="application/json", **headers
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(EventoWebhook.objects.count(), 1)
        self.assertEqual(EventoCuota.objects.filter(tipo="recibido").count(), 1)
        # Reintento idéntico: no duplica cuota
        response = self.client.post(
            "/panel/correo/webhooks/resend/", data=body, content_type="application/json", **headers
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(EventoCuota.objects.filter(tipo="recibido").count(), 1)

    def test_resend_webhook_rejects_bad_signature(self):
        body = b'{"type":"inbox.email.received"}'
        headers = self._firmar_svix(body, "evt_bad")
        headers["HTTP_SVIX_SIGNATURE"] = "v1,invalid"
        response = self.client.post(
            "/panel/correo/webhooks/resend/", data=body, content_type="application/json", **headers
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(EventoWebhook.objects.count(), 0)

    def _mime_con_adjunto(self):
        msg = EmailMessage()
        msg["From"] = "Ada Lovelace <ada@example.org>"
        msg["To"] = "contacto@javierhenao.com"
        msg["Subject"] = "Reporte mensual"
        msg["Message-ID"] = "<reporte-1@example.org>"
        msg.set_content("Adjunto el reporte en CSV.")
        msg.add_attachment(b"col1,col2\n1,2\n", maintype="text", subtype="csv", filename="reporte.csv")
        return msg.as_bytes()

    def test_inbound_webhook_hmac_parse_and_dedupe(self):
        raw = self._mime_con_adjunto()
        signature = hmac.new(b"inbound-secret", raw, hashlib.sha256).hexdigest()
        headers = {
            "HTTP_X_MAIL_SIGNATURE": signature,
            "HTTP_X_MAIL_ENVELOPE_FROM": "ada@example.org",
            "HTTP_X_MAIL_ENVELOPE_TO": "contacto@javierhenao.com",
        }
        response = self.client.post(
            "/panel/correo/webhooks/inbound/", data=raw, content_type="message/rfc822", **headers
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["created"])
        self.assertEqual(payload["adjuntos"], 1)
        mensaje = MensajeEntrante.objects.get()
        self.assertEqual(mensaje.message_id, "<reporte-1@example.org>")
        self.assertEqual(mensaje.asunto, "Reporte mensual")
        self.assertIn("Adjunto el reporte en CSV", mensaje.cuerpo_texto)
        adj = mensaje.adjuntos.get()
        self.assertEqual(adj.nombre, "reporte.csv")
        self.assertTrue((Path(self.tmp.name) / adj.ruta).is_file())

        # Reintento: deduplicado
        response = self.client.post(
            "/panel/correo/webhooks/inbound/", data=raw, content_type="message/rfc822", **headers
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["created"])
        self.assertEqual(MensajeEntrante.objects.count(), 1)

    def test_inbound_webhook_rejects_invalid_signature(self):
        raw = self._mime_con_adjunto()
        response = self.client.post(
            "/panel/correo/webhooks/inbound/",
            data=raw,
            content_type="message/rfc822",
            HTTP_X_MAIL_SIGNATURE="mala",
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(MensajeEntrante.objects.count(), 0)

    def test_cleanup_command_removes_old_inbound_copies(self):
        from datetime import timedelta

        from django.core.management import call_command
        from django.utils import timezone

        msg, adj = self.crear_adjunto_local()
        old = MensajeEntrante.objects.create(asunto="Viejo", remitente="x@example.org")
        rel = "inbound/old/viejo.eml"
        path = Path(self.tmp.name) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"raw")
        old.archivo_crudo = rel
        old.save(update_fields=["archivo_crudo"])
        MensajeEntrante.objects.filter(pk=msg.pk).update(creado=timezone.now() - timedelta(days=45))
        MensajeEntrante.objects.filter(pk=old.pk).update(creado=timezone.now() - timedelta(days=45))
        call_command("limpiar_correo_privado", dias=30, verbosity=0)
        self.assertFalse(MensajeEntrante.objects.exists())
        self.assertFalse((Path(self.tmp.name) / adj.ruta).exists())
        self.assertFalse(path.exists())

    @override_settings(MAIL_INBOUND_SECRET="", RESEND_WEBHOOK_SECRET="")
    def test_webhooks_return_503_without_secret(self):
        self.assertEqual(
            self.client.post("/panel/correo/webhooks/inbound/", data=b"x", content_type="message/rfc822").status_code,
            503,
        )
        self.assertEqual(
            self.client.post("/panel/correo/webhooks/resend/", data=b"{}", content_type="application/json").status_code,
            503,
        )
