import base64
import hashlib
import hmac
import json
import tempfile
import time
from datetime import timedelta
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone

from . import tracking
from ._test_fakes import FakeResend
from .models import EnvioCorreo, EventoCorreo, EventoCuota, MensajeEntrante
from .tests_mail import INBOX_SETTINGS, PanelMailBase

User = get_user_model()


class TrackingBase(PanelMailBase):
    def _firmar_svix(self, body: bytes, event_id, ts=None):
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

    def post_webhook(self, payload, event_id):
        body = json.dumps(payload).encode()
        return self.client.post(
            "/panel/correo/webhooks/resend/",
            data=body,
            content_type="application/json",
            **self._firmar_svix(body, event_id),
        )

    def add_outbound_email(self, envio, received_at="2026-12-29T17:00:00.000Z"):
        self.fake.emails["th-1"].append(
            {
                "id": envio.resend_email_id,
                "thread_id": "th-1",
                "direction": "outbound",
                "from": "Javier Henao <contacto@javierhenao.com>",
                "to": ["ada@example.org"],
                "cc": [],
                "bcc": [],
                "reply_to": [],
                "subject": envio.asunto or "Seguimiento",
                "message_id": envio.message_id or "",
                "html": "<p>Hola Ada</p>",
                "text": "Hola Ada",
                "attachments": [],
                "read": True,
                "received_at": received_at,
            }
        )
        self.fake.threads[0]["email_count"] = len(self.fake.emails["th-1"])


class SendTrackingTests(TrackingBase):
    def test_send_records_envio_receipt_request_and_pending_timeline(self):
        response = self.client.post(
            "/panel/correo/redactar/",
            {
                "to": "ada@example.org",
                "subject": "Seguimiento de prueba",
                "html": "<p>Hola Ada</p>",
                "solicitar_lectura": "1",
                "accion": "enviar",
            },
        )
        self.assertEqual(response.status_code, 302)
        envio = EnvioCorreo.objects.get()
        self.assertEqual(envio.origen, "nuevo")
        self.assertTrue(envio.lectura_solicitada)
        self.assertEqual(envio.estado, "enviado")
        self.assertTrue(envio.message_id.startswith("<email-"))
        self.assertEqual(envio.destinatarios, "ada@example.org")
        # Cabecera MDN enviada al endpoint de envío
        draft_id = self.fake.sent[0][0]
        self.assertEqual(
            self.fake.sent_headers[draft_id],
            {"Disposition-Notification-To": "contacto@javierhenao.com"},
        )
        tipos = set(EventoCorreo.objects.values_list("tipo", flat=True))
        self.assertIn("enviado", tipos)
        self.assertIn("lectura_solicitada", tipos)

        self.add_outbound_email(envio)
        page = self.client.get("/panel/correo/hilo/th-1/")
        body = page.content.decode()
        self.assertIn('class="email-timeline"', body)
        self.assertIn('data-timeline-step="enviado"', body)
        self.assertIn('data-timeline-step="entrega_pendiente"', body)
        self.assertIn("Esperando entrega", body)
        self.assertIn("Confirmación de lectura solicitada", body)
        self.assertIn("Solicitada · sin confirmación", body)

    def test_send_without_receipt_request_has_no_mdn_header_or_step(self):
        self.client.post(
            "/panel/correo/redactar/",
            {"to": "ada@example.org", "subject": "Sin recibo", "html": "<p>Hola</p>", "accion": "enviar"},
        )
        envio = EnvioCorreo.objects.get()
        self.assertFalse(envio.lectura_solicitada)
        self.assertEqual(self.fake.sent_headers[self.fake.sent[0][0]], {})
        self.assertFalse(EventoCorreo.objects.filter(tipo="lectura_solicitada").exists())

    def test_forward_with_receipt_request_sets_header_and_envio(self):
        response = self.client.post(
            "/panel/correo/reenviar/th-1/em-1/",
            {
                "to": "nuevo@example.org",
                "subject": "Fw: Consulta",
                "html": "<p>Te lo reenvío.</p>",
                "solicitar_lectura": "1",
                "accion": "enviar",
            },
        )
        self.assertEqual(response.status_code, 302)
        envio = EnvioCorreo.objects.get()
        self.assertEqual(envio.origen, "reenviar")
        self.assertEqual(envio.thread_id, "th-1")
        self.assertTrue(envio.lectura_solicitada)
        self.assertEqual(
            self.fake.forward_headers[envio.resend_email_id],
            {"Disposition-Notification-To": "contacto@javierhenao.com"},
        )


class WebhookTrackingTests(TrackingBase):
    def _envio(self, email_id="em-out-1", **extra):
        defaults = {
            "resend_email_id": email_id,
            "thread_id": "th-1",
            "message_id": f"<{email_id}@javierhenao.com>",
            "destinatarios": "ada@example.org",
            "asunto": "Seguimiento",
            "lectura_solicitada": True,
            "enviado_en": timezone.now() - timedelta(minutes=5),
        }
        defaults.update(extra)
        return EnvioCorreo.objects.create(**defaults)

    def test_delivered_opened_events_update_timeline(self):
        envio = self._envio()
        self.add_outbound_email(envio)
        base = {"data": {"email_id": "em-out-1"}}
        self.assertEqual(self.post_webhook({**base, "type": "email.delivered", "created_at": "2026-12-29T17:00:05Z"}, "evt-del-1").status_code, 200)
        envio.refresh_from_db()
        self.assertEqual(envio.estado, "entregado")
        self.assertIsNotNone(envio.entregado_en)

        self.post_webhook({**base, "type": "email.opened", "created_at": "2026-12-29T17:02:00Z"}, "evt-open-1")
        self.post_webhook({**base, "type": "email.opened", "created_at": "2026-12-29T17:03:00Z"}, "evt-open-2")
        envio.refresh_from_db()
        self.assertEqual(envio.aperturas, 2)
        self.assertIsNotNone(envio.abierto_en)
        self.assertGreaterEqual(envio.ultima_apertura_en, envio.abierto_en)
        self.assertEqual(EventoCorreo.objects.filter(tipo="abierto").count(), 1)

        page = self.client.get("/panel/correo/hilo/th-1/")
        body = page.content.decode()
        self.assertIn('data-timeline-step="entregado"', body)
        self.assertIn('data-timeline-step="abierto"', body)
        self.assertIn("Abierto (estimado)", body)
        self.assertIn("2 aperturas", body)
        self.assertNotIn('data-timeline-step="entrega_pendiente"', body)
        self.assertIn("Solicitada · sin confirmación", body)

    def test_bounced_and_failed_events_set_error_state(self):
        envio = self._envio("em-out-bounce")
        self.add_outbound_email(envio, received_at="2026-12-29T17:10:00.000Z")
        response = self.post_webhook(
            {"type": "email.bounced", "created_at": "2026-12-29T17:11:00Z", "data": {"email_id": "em-out-bounce", "reason": "Mailbox not found"}},
            "evt-bounce-1",
        )
        self.assertEqual(response.status_code, 200)
        envio.refresh_from_db()
        self.assertEqual(envio.estado, "rebotado")
        self.assertIsNotNone(envio.rebotado_en)
        body = self.client.get("/panel/correo/hilo/th-1/").content.decode()
        self.assertIn('data-timeline-step="rebotado"', body)
        self.assertIn("Rebotado", body)
        self.assertIn("Mailbox not found", body)
        self.assertNotIn('data-timeline-step="entrega_pendiente"', body)

    def test_unknown_email_id_events_are_stored_for_future_matching(self):
        response = self.post_webhook(
            {"type": "email.delivered", "created_at": "2026-12-29T17:00:05Z", "data": {"email_id": "em-desconocido"}},
            "evt-unknown-1",
        )
        self.assertEqual(response.status_code, 200)
        ev = EventoCorreo.objects.get(tipo="entregado")
        self.assertEqual(ev.resend_email_id, "em-desconocido")
        self.assertIsNone(ev.envio)

    def test_inbox_email_sent_updates_envio_metadata(self):
        envio = self._envio("em-sent-meta", thread_id="", message_id="", lectura_solicitada=False)
        payload = {
            "type": "inbox.email.sent",
            "created_at": "2026-12-29T17:00:00Z",
            "data": {
                "thread_id": "th-1",
                "email_id": "em-sent-meta",
                "email": {
                    "id": "em-sent-meta",
                    "message_id": "<real-msg@javierhenao.com>",
                    "subject": "Seguimiento",
                    "to": ["ada@example.org"],
                    "received_at": "2026-12-29T17:00:00Z",
                },
            },
        }
        self.assertEqual(self.post_webhook(payload, "evt-inbox-sent-1").status_code, 200)
        envio.refresh_from_db()
        self.assertEqual(envio.thread_id, "th-1")
        self.assertEqual(envio.message_id, "<real-msg@javierhenao.com>")


class MdnReceiptTests(TrackingBase):
    def _mdn_raw(self, original_message_id):
        report = MIMEMultipart("report", report_type="disposition-notification")
        report["From"] = "Ada Lovelace <ada@example.org>"
        report["To"] = "contacto@javierhenao.com"
        report["Subject"] = "Read: Seguimiento"
        report["Message-ID"] = "<mdn-1@example.org>"
        report["Date"] = formatdate(usegmt=True)
        report.attach(MIMEText("Tu mensaje fue mostrado.", "plain", "utf-8"))
        part = MIMEBase("message", "disposition-notification")
        part.set_payload(
            "Reporting-UA: mail.example.org; AdaMail 1.0\r\n"
            "Final-Recipient: rfc822; ada@example.org\r\n"
            f"Original-Message-ID: {original_message_id}\r\n"
            "Disposition: manual-action/MDN-sent-manually; displayed\r\n\r\n"
        )
        report.attach(part)
        return report.as_bytes()

    def _post_inbound(self, raw):
        signature = hmac.new(b"inbound-secret", raw, hashlib.sha256).hexdigest()
        return self.client.post(
            "/panel/correo/webhooks/inbound/",
            data=raw,
            content_type="message/rfc822",
            HTTP_X_MAIL_SIGNATURE=signature,
            HTTP_X_MAIL_ENVELOPE_FROM="ada@example.org",
            HTTP_X_MAIL_ENVELOPE_TO="contacto@javierhenao.com",
        )

    def test_mdn_receipt_marks_read_confirmation(self):
        envio = EnvioCorreo.objects.create(
            resend_email_id="em-out-mdn",
            thread_id="th-1",
            message_id="<out-mdn@javierhenao.com>",
            destinatarios="ada@example.org",
            asunto="Seguimiento",
            lectura_solicitada=True,
            estado="entregado",
        )
        self.add_outbound_email(envio)
        response = self._post_inbound(self._mdn_raw("<out-mdn@javierhenao.com>"))
        self.assertEqual(response.status_code, 200)
        mensaje = MensajeEntrante.objects.get()
        self.assertTrue(mensaje.es_confirmacion_lectura)
        self.assertEqual(mensaje.original_message_id, "<out-mdn@javierhenao.com>")
        self.assertIn("displayed", mensaje.disposicion)
        envio.refresh_from_db()
        self.assertIsNotNone(envio.lectura_confirmada_en)
        self.assertIn("Confirmación manual", envio.lectura_detalle)
        self.assertIn("mensaje mostrado", envio.lectura_detalle)
        ev = EventoCorreo.objects.get(tipo="lectura_confirmada")
        self.assertEqual(ev.envio_id, envio.pk)
        self.assertEqual(ev.origen, "mdn")

        body = self.client.get("/panel/correo/hilo/th-1/").content.decode()
        self.assertIn('data-timeline-step="lectura_confirmada"', body)
        self.assertIn("Lectura confirmada por el destinatario", body)
        self.assertNotIn("Solicitada · sin confirmación", body)

    def test_mdn_without_matching_envio_is_recorded_but_not_linked(self):
        response = self._post_inbound(self._mdn_raw("<otro@javierhenao.com>"))
        self.assertEqual(response.status_code, 200)
        mensaje = MensajeEntrante.objects.get()
        self.assertTrue(mensaje.es_confirmacion_lectura)
        self.assertEqual(EventoCorreo.objects.filter(tipo="lectura_confirmada").count(), 0)


class InboundTimelineTests(TrackingBase):
    def test_inbound_timeline_received_copy_read_and_replied(self):
        # Evento de recepción desde webhook de Resend
        payload = {
            "type": "inbox.email.received",
            "created_at": "2026-12-29T15:30:00Z",
            "data": {
                "thread_id": "th-1",
                "email_id": "em-1",
                "message_id": "<msg-1@example.org>",
                "from": "ada@example.org",
                "subject": "Consulta de proyecto",
                "email": {
                    "id": "em-1",
                    "message_id": "<msg-1@example.org>",
                    "received_at": "2026-12-29T15:30:00Z",
                    "from": "Ada Lovelace <ada@example.org>",
                    "subject": "Consulta de proyecto",
                },
            },
        }
        self.assertEqual(self.post_webhook(payload, "evt-received-1").status_code, 200)
        self.assertEqual(EventoCuota.objects.filter(tipo="recibido").count(), 1)
        # Copia local guardada
        msg = MensajeEntrante.objects.create(
            message_id="<msg-1@example.org>",
            remitente="Ada Lovelace <ada@example.org>",
            asunto="Consulta de proyecto",
            cuerpo_texto="Hola",
        )
        tracking.registrar_copia_local(msg, 1)
        # Abrir el hilo marca leído en el panel y registra el evento
        response = self.client.get("/panel/correo/hilo/th-1/")
        body = response.content.decode()
        self.assertIn('data-timeline-step="recibido"', body)
        self.assertIn('data-timeline-step="copia_local"', body)
        self.assertIn("Copia local guardada", body)
        self.assertIn('data-timeline-step="leido_panel"', body)
        self.assertIn("Leído en el panel", body)
        self.assertIn('data-timeline-step="respondido"', body)
        self.assertIn("Respondido", body)
        # Reabrir no duplica el evento de leído
        self.client.get("/panel/correo/hilo/th-1/")
        self.assertEqual(EventoCorreo.objects.filter(tipo="leido_panel").count(), 1)


class RecipientValidationTests(TrackingBase):
    def _post(self, **data):
        payload = {"subject": "Prueba", "html": "<p>Hola</p>", "accion": "enviar"}
        payload.update(data)
        return self.client.post("/panel/correo/redactar/", payload)

    def test_invalid_recipient_formats_are_rejected(self):
        for bad in (
            "ada@example",
            "ada@",
            "@example.com",
            "ada@example.c",
            "ada@example.com, mala",
            "ada@exa mple.com",
            "ada@@example.com",
            "ada@example..com",
        ):
            with self.subTest(bad=bad):
                EventoCuota.objects.all().delete()
                self.fake.sent.clear()
                response = self._post(to=bad)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Correo inválido")
                self.assertEqual(len(self.fake.sent), 0)

    def test_valid_display_name_and_multiple_addresses_are_accepted(self):
        response = self._post(to="Ada Lovelace <ada@example.org>, grace@example.org")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(self.fake.sent), 1)
        self.assertEqual(
            self.fake.sent[0][1]["to"],
            ["Ada Lovelace <ada@example.org>", "grace@example.org"],
        )

    def test_invalid_cc_rejects_send(self):
        response = self._post(to="ada@example.org", cc="copia@invalido")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Correo inválido")
        self.assertEqual(len(self.fake.sent), 0)
