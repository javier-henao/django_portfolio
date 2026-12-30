"""Pruebas de integridad en PostgreSQL, auditoría inmutable y servicios."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from . import tracking
from .models import (
    AdjuntoEntrante,
    Auditoria,
    BorradorCorreo,
    Contacto,
    EnvioCorreo,
    EventoCalendario,
    EventoCorreo,
    EventoWebhook,
    MensajeEntrante,
    Tarea,
)
from .services import auditoria as auditoria_service
from .tests_mail import PanelMailBase

User = get_user_model()


class IntegridadPostgresTests(TestCase):
    def test_contacto_email_unico_sin_mayusculas(self):
        contacto = Contacto.objects.create(nombre="Ada", email="  Ada@Example.ORG ")
        self.assertEqual(contacto.email, "ada@example.org")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Contacto.objects.create(nombre="Otra", email="ADA@example.org")

    def test_contacto_clean_y_formulario_detectan_duplicado(self):
        Contacto.objects.create(nombre="Ada", email="ada@example.org")
        duplicado = Contacto(nombre="Otra", email="ADA@EXAMPLE.ORG")
        with self.assertRaises(ValidationError):
            duplicado.full_clean()

        admin = User.objects.create_superuser("root", "root@example.com", "Clave-Muy-Segura-123")
        self.client.force_login(admin)
        response = self.client.post(
            "/panel/contactos/nuevo/",
            {"nombre": "Otra", "email": "Ada@Example.org"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ya existe un contacto con ese correo electrónico.")
        self.assertEqual(Contacto.objects.count(), 1)

        # El propio contacto puede guardarse sin chocar consigo mismo.
        response = self.client.post(
            f"/panel/contactos/{Contacto.objects.get().pk}/",
            {"nombre": "Ada Lovelace", "email": "ADA@example.org"},
        )
        self.assertEqual(response.status_code, 302)
        contacto = Contacto.objects.get()
        self.assertEqual(contacto.email, "ada@example.org")
        self.assertEqual(contacto.nombre, "Ada Lovelace")

    def test_evento_fin_anterior_al_inicio_rechazado_por_bd_y_modelo(self):
        inicio = timezone.now()
        with self.assertRaises(IntegrityError), transaction.atomic():
            EventoCalendario.objects.create(
                titulo="Inválido", inicio=inicio, fin=inicio - timedelta(hours=1)
            )
        evento = EventoCalendario(titulo="Inválido", inicio=inicio, fin=inicio - timedelta(hours=1))
        with self.assertRaises(ValidationError):
            evento.full_clean()
        valido = EventoCalendario.objects.create(titulo="Igual", inicio=inicio, fin=inicio)
        self.assertEqual(valido.fin_efectivo, inicio)

    def test_mensaje_entrante_idempotente_por_message_id_y_sobre(self):
        MensajeEntrante.objects.create(
            message_id="<m1@example.org>", envelope_to="contacto@javierhenao.com"
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            MensajeEntrante.objects.create(
                message_id="<m1@example.org>", envelope_to="contacto@javierhenao.com"
            )
        # Otro destinatario de sobre sí puede guardar el mismo mensaje.
        MensajeEntrante.objects.create(
            message_id="<m1@example.org>", envelope_to="otro@javierhenao.com"
        )
        # Sin Message-ID se deduplica por huella + sobre.
        huella = "a" * 64
        MensajeEntrante.objects.create(
            message_id="", huella=huella, envelope_to="contacto@javierhenao.com"
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            MensajeEntrante.objects.create(
                message_id="", huella=huella, envelope_to="contacto@javierhenao.com"
            )
        MensajeEntrante.objects.create(
            message_id="", huella=huella, envelope_to="otro@javierhenao.com"
        )

    def test_indices_compuestos_de_correo_declarados(self):
        indices_envio = {idx.name for idx in EnvioCorreo._meta.indexes}
        indices_evento = {idx.name for idx in EventoCorreo._meta.indexes}
        self.assertTrue({"correo_envio_estado_idx", "correo_envio_hilo_idx"} <= indices_envio)
        self.assertTrue(
            {
                "correo_evento_envio_idx",
                "correo_evento_hilo_idx",
                "correo_evento_email_idx",
            }
            <= indices_evento
        )


class AuditoriaInmutableTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("root", "root@example.com", "Clave-Muy-Segura-123")

    def test_registrar_guarda_actor_y_metadatos(self):
        evento = auditoria_service.registrar(
            self.admin,
            accion="correo.enviar",
            objeto_tipo="EnvioCorreo",
            objeto_id="abc-1",
            resumen="Prueba",
            metadatos={"origen": "nuevo"},
        )
        self.assertIsNotNone(evento)
        self.assertEqual(evento.actor, self.admin)
        self.assertEqual(evento.metadatos, {"origen": "nuevo"})

    def test_orm_bloquea_update_y_delete(self):
        evento = Auditoria.objects.create(
            accion="prueba", objeto_tipo="X", objeto_id="1"
        )
        evento.resumen = "cambiado"
        with self.assertRaises(ValueError):
            evento.save()
        with self.assertRaises(PermissionError):
            evento.delete()
        with self.assertRaises(PermissionError):
            Auditoria.objects.filter(pk=evento.pk).update(resumen="masivo")
        with self.assertRaises(PermissionError):
            Auditoria.objects.filter(pk=evento.pk).delete()

    def test_trigger_postgres_bloquea_sql_directo(self):
        evento = Auditoria.objects.create(
            accion="prueba", objeto_tipo="X", objeto_id="1"
        )
        with self.assertRaises(DatabaseError), transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE correo_auditoria SET resumen = 'hack' WHERE id = %s",
                    [evento.pk],
                )
        with self.assertRaises(DatabaseError), transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("DELETE FROM correo_auditoria WHERE id = %s", [evento.pk])
        evento.refresh_from_db()
        self.assertEqual(evento.resumen, "")


class AuditoriaAccionesPanelTests(PanelMailBase):
    def test_envio_firma_hilo_borrador_adjunto_generan_auditoria(self):
        # Envío de correo
        response = self.client.post(
            "/panel/correo/redactar/",
            {
                "to": "ada@example.org",
                "subject": "Auditoría",
                "html": "<p>Hola</p>",
                "accion": "enviar",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Auditoria.objects.filter(
                accion="correo.enviar", actor=self.admin, objeto_tipo="EnvioCorreo"
            ).exists()
        )

        # Firma: vista previa no audita; guardar sí
        preview = self.client.post(
            "/panel/correo/firma/",
            {"linea1": "© 2026", "accion": "preview"},
            HTTP_X_REQUESTED_WITH="fetch",
        )
        self.assertEqual(preview.status_code, 200)
        self.assertFalse(Auditoria.objects.filter(accion="correo.firma.actualizar").exists())
        self.client.post(
            "/panel/correo/firma/",
            {"linea1": "© 2026", "accion": "guardar"},
            HTTP_X_REQUESTED_WITH="fetch",
        )
        self.assertTrue(
            Auditoria.objects.filter(accion="correo.firma.actualizar", actor=self.admin).exists()
        )

        # Mover y etiquetar hilo
        self.client.post("/panel/correo/hilo/th-1/", {"accion": "archivar"})
        self.assertTrue(Auditoria.objects.filter(accion="correo.hilo.mover").exists())
        self.client.post(
            "/panel/correo/hilo/th-1/",
            {"accion": "etiquetas", "etiquetas": ["lbl-1"]},
        )
        self.assertTrue(Auditoria.objects.filter(accion="correo.hilo.etiquetar").exists())

        # Descartar borrador
        saved = self.client.post(
            "/panel/correo/redactar/",
            {"accion": "borrador", "to": "ada@example.org", "subject": "Borrar", "html": "<p>x</p>"},
            HTTP_X_REQUESTED_WITH="fetch",
        ).json()
        self.client.post(f"/panel/correo/borrador/{saved['draft_id']}/descartar/")
        self.assertTrue(
            Auditoria.objects.filter(accion="correo.borrador.descartar", actor=self.admin).exists()
        )

        # Descargar adjunto
        _msg, adj = self.crear_adjunto_local()
        response = self.client.get(f"/panel/correo/adjunto/{adj.pk}/descargar/")
        b"".join(response.streaming_content)
        self.assertTrue(
            Auditoria.objects.filter(
                accion="correo.adjunto.descargar", objeto_id=str(adj.pk), actor=self.admin
            ).exists()
        )

    def test_webhook_entrante_audita_copia_creada(self):
        import hashlib
        import hmac
        from email.message import EmailMessage

        msg = EmailMessage()
        msg["From"] = "ada@example.org"
        msg["To"] = "contacto@javierhenao.com"
        msg["Subject"] = "Copia auditada"
        msg["Message-ID"] = "<audit-1@example.org>"
        msg.set_content("Hola")
        raw = msg.as_bytes()
        signature = hmac.new(b"inbound-secret", raw, hashlib.sha256).hexdigest()
        response = self.client.post(
            "/panel/correo/webhooks/inbound/",
            data=raw,
            content_type="message/rfc822",
            HTTP_X_MAIL_SIGNATURE=signature,
            HTTP_X_MAIL_ENVELOPE_TO="contacto@javierhenao.com",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            Auditoria.objects.filter(
                accion="correo.entrante.guardar", objeto_tipo="MensajeEntrante"
            ).exists()
        )

    def test_importar_ics_audita(self):
        ics = (
            b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\n"
            b"SUMMARY:Reunion ICS\r\nDTSTART:20261230T150000Z\r\nDTEND:20261230T160000Z\r\n"
            b"END:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        msg = MensajeEntrante.objects.create(message_id="<ics@example.org>", asunto="ICS")
        rel = "inbound/test/inv.ics"
        from pathlib import Path

        path = Path(self.tmp.name) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(ics)
        adj = AdjuntoEntrante.objects.create(
            mensaje=msg, nombre="inv.ics", content_type="text/calendar", tamano=len(ics), ruta=rel
        )
        response = self.client.post(f"/panel/correo/adjunto/{adj.pk}/importar-ics/")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(EventoCalendario.objects.filter(titulo="Reunion ICS").exists())
        self.assertTrue(
            Auditoria.objects.filter(
                accion="evento.importar", objeto_id=str(adj.pk), actor=self.admin
            ).exists()
        )


@override_settings(RESEND_INBOX_API_KEY="", RESEND_INBOX_ID="")
class AuditoriaAgendaEliminarTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("root", "root@example.com", "Clave-Muy-Segura-123")
        self.client.force_login(self.admin)

    def test_eliminar_contacto_tarea_y_evento_audita(self):
        contacto = Contacto.objects.create(nombre="Ada", email="ada@example.org")
        tarea = Tarea.objects.create(titulo="Llamar", contacto=contacto)
        inicio = timezone.now()
        evento = EventoCalendario.objects.create(
            titulo="Reunión", inicio=inicio, fin=inicio + timedelta(hours=1)
        )
        self.client.post(f"/panel/contactos/{contacto.pk}/eliminar/")
        self.client.post(f"/panel/tareas/{tarea.pk}/eliminar/")
        self.client.post(f"/panel/calendario/{evento.pk}/eliminar/")
        self.assertEqual(Contacto.objects.count(), 0)
        self.assertEqual(Tarea.objects.count(), 0)
        self.assertEqual(EventoCalendario.objects.count(), 0)
        self.assertEqual(
            set(Auditoria.objects.values_list("accion", flat=True)),
            {"contacto.eliminar", "tarea.eliminar", "evento.eliminar"},
        )

    def test_alternar_tarea_audita(self):
        tarea = Tarea.objects.create(titulo="Llamar")
        self.client.post(f"/panel/tareas/{tarea.pk}/alternar/")
        tarea.refresh_from_db()
        self.assertTrue(tarea.completada)
        self.assertTrue(
            Auditoria.objects.filter(
                accion="tarea.alternar", objeto_id=str(tarea.pk), actor=self.admin
            ).exists()
        )


class ConcurrenciaTrackingTests(TestCase):
    def test_aplicar_apertura_bloquea_e_incrementa(self):
        envio = EnvioCorreo.objects.create(
            resend_email_id="em-lock",
            asunto="Lock",
            enviado_en=timezone.now(),
        )
        ahora = timezone.now()
        tracking._aplicar_apertura(envio, ahora)
        tracking._aplicar_apertura(envio, ahora + timedelta(seconds=5))
        envio.refresh_from_db()
        self.assertEqual(envio.aperturas, 2)
        self.assertEqual(envio.abierto_en, ahora)
        self.assertEqual(envio.ultima_apertura_en, ahora + timedelta(seconds=5))

    def test_estado_no_degrada_entregado_a_retrasado(self):
        envio = EnvioCorreo.objects.create(
            resend_email_id="em-estado",
            estado=EnvioCorreo.ESTADO_ENTREGADO,
            enviado_en=timezone.now(),
        )
        tracking._aplicar_estado(envio, "retrasado", timezone.now())
        envio.refresh_from_db()
        self.assertEqual(envio.estado, EnvioCorreo.ESTADO_ENTREGADO)


class EnvioErroresResendTests(PanelMailBase):
    def test_error_al_crear_borrador_en_resend_se_muestra_sin_500(self):
        from unittest.mock import patch

        from .resend_client import ResendError

        with patch.object(
            self.fake,
            "create_draft",
            side_effect=ResendError("Resend caído al crear borrador", status=500),
        ):
            response = self.client.post(
                "/panel/correo/redactar/",
                {
                    "to": "ada@example.org",
                    "subject": "Fallo",
                    "html": "<p>Hola</p>",
                    "accion": "enviar",
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Resend caído al crear borrador")
        self.assertEqual(len(self.fake.sent), 0)
        self.assertFalse(Auditoria.objects.filter(accion="correo.enviar").exists())

    def test_error_al_enviar_borrador_conserva_borrador_local(self):
        from unittest.mock import patch

        from .resend_client import ResendError

        saved = self.client.post(
            "/panel/correo/redactar/",
            {
                "accion": "borrador",
                "to": "ada@example.org",
                "subject": "Fallo al enviar",
                "html": "<p>Hola</p>",
            },
            HTTP_X_REQUESTED_WITH="fetch",
        ).json()
        with patch.object(
            self.fake,
            "send_draft",
            side_effect=ResendError("Resend caído al enviar", status=500),
        ):
            response = self.client.post(
                "/panel/correo/redactar/",
                {
                    "draft_id": saved["draft_id"],
                    "to": "ada@example.org",
                    "subject": "Fallo al enviar",
                    "html": "<p>Hola</p>",
                    "accion": "enviar",
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Resend caído al enviar")
        self.assertTrue(BorradorCorreo.objects.filter(pk=int(saved["draft_id"])).exists())


class WebhookValidacionTests(PanelMailBase):
    def _firmar_svix(self, body: bytes, event_id="evt_1", ts=None):
        import base64
        import hashlib
        import hmac
        import time

        from .tests_mail import INBOX_SETTINGS

        secret = INBOX_SETTINGS["RESEND_WEBHOOK_SECRET"]
        key = base64.b64decode(secret[6:])
        timestamp = str(ts or int(time.time()))
        signed = f"{event_id}.{timestamp}.".encode() + body
        signature = base64.b64encode(
            hmac.new(key, signed, hashlib.sha256).digest()
        ).decode()
        return {
            "HTTP_SVIX_ID": event_id,
            "HTTP_SVIX_TIMESTAMP": timestamp,
            "HTTP_SVIX_SIGNATURE": f"v1,{signature}",
        }

    def test_resend_json_invalido_con_firma_valida_devuelve_400(self):
        body = b"no-es-json"
        headers = self._firmar_svix(body, "evt-json-malo")
        response = self.client.post(
            "/panel/correo/webhooks/resend/",
            data=body,
            content_type="application/json",
            **headers,
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(EventoWebhook.objects.count(), 0)

    def test_inbound_demasiado_grande_devuelve_413(self):
        import hashlib
        import hmac

        raw = b"x" * 20
        signature = hmac.new(b"inbound-secret", raw, hashlib.sha256).hexdigest()
        with self.settings(PRIVATE_MAIL_MAX_BYTES=10):
            response = self.client.post(
                "/panel/correo/webhooks/inbound/",
                data=raw,
                content_type="message/rfc822",
                HTTP_X_MAIL_SIGNATURE=signature,
            )
        self.assertEqual(response.status_code, 413)

    def test_firma_con_formato_invalido_o_ajena_se_rechaza(self):
        from .services.webhooks import verificar_svix

        body = b"{}"
        raw_headers = self._firmar_svix(body, "evt-firma")
        headers = {
            "svix-id": raw_headers["HTTP_SVIX_ID"],
            "svix-timestamp": raw_headers["HTTP_SVIX_TIMESTAMP"],
            "svix-signature": raw_headers["HTTP_SVIX_SIGNATURE"],
        }
        valid, _ = verificar_svix(headers, body)
        self.assertTrue(valid)
        headers_plain = {**headers, "svix-signature": "v1,otra-firma"}
        valid, reason = verificar_svix(headers_plain, body, secret="secreto-sin-prefijo")
        self.assertFalse(valid)
        self.assertEqual(reason, "Firma inválida.")
        self.assertFalse(verificar_svix({}, body)[0])
        self.assertFalse(verificar_svix(headers, body, secret="")[0])
        headers_ts = dict(headers_plain)
        headers_ts["svix-timestamp"] = "no-numero"
        self.assertEqual(verificar_svix(headers_ts, body)[1], "Timestamp inválido.")


class ImagenRemotaTests(TestCase):
    def test_servicio_rechaza_urls_privadas(self):
        from .services import imagenes

        for url in (
            "",
            "http://127.0.0.1/x.png",
            "http://169.254.169.254/latest",
            "file:///etc/passwd",
            "ftp://example.org/x.png",
            "https://example.org:8443/x.png",
        ):
            with self.subTest(url=url):
                status, data, _ctype = imagenes.descargar_imagen_remota(url)
                self.assertEqual(status, 400)
                self.assertEqual(data, b"")



