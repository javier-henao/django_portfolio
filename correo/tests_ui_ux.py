"""Pruebas de la arquitectura UI/UX: sesión avisada, formularios, diálogos y CSS."""

from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Contacto, EventoCalendario, Tarea

User = get_user_model()


@override_settings(RESEND_INBOX_API_KEY="", RESEND_INBOX_ID="")
class PanelUiUxBase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            "root", "root@example.com", "Clave-Muy-Segura-123"
        )


class SessionWarningAndExtendTests(PanelUiUxBase):
    def test_panel_incluye_aviso_de_sesion_y_dialogo_de_confirmacion(self):
        self.client.force_login(self.admin)
        response = self.client.get("/panel/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="session-idle-seconds" content="900"')
        self.assertContains(response, 'name="session-idle-warn-seconds" content="60"')
        self.assertContains(response, 'name="csrf-token"')
        self.assertContains(response, "data-session-warning")
        self.assertContains(response, "data-session-extend")
        self.assertContains(response, "Extender sesión")
        self.assertContains(response, "Cerrar sesión ahora")
        self.assertContains(response, 'data-confirm-dialog')
        self.assertContains(response, 'data-confirm-cancel')
        self.assertContains(response, 'data-confirm-accept')
        self.assertContains(response, "aria-labelledby=\"confirm-dialog-title\"")
        self.assertContains(response, "aria-describedby=\"confirm-dialog-detail\"")

    def test_aviso_se_limita_cuando_la_sesion_es_muy_corta(self):
        self.client.force_login(self.admin)
        with override_settings(SESSION_COOKIE_AGE=5, SESSION_WARN_SECONDS=60):
            response = self.client.get("/panel/")
        self.assertContains(response, 'name="session-idle-seconds" content="5"')
        self.assertContains(response, 'name="session-idle-warn-seconds" content="2"')

    def test_endpoint_extender_sesion_renueva_caducidad(self):
        self.client.force_login(self.admin)
        url = reverse("correo:extender_sesion")
        antes = timezone.now()
        response = self.client.post(url, HTTP_X_REQUESTED_WITH="fetch")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(), {"ok": True, "idle_seconds": settings.SESSION_COOKIE_AGE}
        )
        session_key = self.client.cookies[settings.SESSION_COOKIE_NAME].value
        sesion = Session.objects.get(session_key=session_key)
        self.assertGreater(
            sesion.expire_date, antes + timedelta(seconds=settings.SESSION_COOKIE_AGE - 30)
        )
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertIn("noindex", response["X-Robots-Tag"])

    def test_endpoint_extender_sesion_requiere_post_y_superusuario(self):
        url = reverse("correo:extender_sesion")
        anon = self.client.post(url)
        self.assertEqual(anon.status_code, 302)
        self.assertIn("/panel/login/", anon["Location"])

        normal = User.objects.create_user("normal", "n@example.com", "Clave-Muy-Segura-123")
        self.client.force_login(normal)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(url).status_code, 405)

    def test_login_tiene_mostrar_contrasena_y_errores_asociados(self):
        page = self.client.get("/panel/login/")
        self.assertContains(page, "data-password-toggle")
        self.assertContains(page, 'aria-controls="id_password"')
        self.assertContains(page, 'aria-pressed="false"')
        self.assertContains(page, 'aria-label="Mostrar contraseña"')
        failed = self.client.post(
            "/panel/login/", {"username": "root", "password": "mala"}
        )
        self.assertEqual(failed.status_code, 200)
        self.assertContains(failed, 'id="login-error"')
        self.assertContains(failed, 'aria-describedby="login-error"')
        self.assertContains(failed, 'aria-invalid="true"')
        # El error de acceso es genérico y no revela si el usuario existe.
        self.assertContains(failed, "correctos")
        self.assertNotContains(failed, "no existe")

    def test_login_expirado_mantiene_mensaje_e_id(self):
        page = self.client.get("/panel/login/?expirado=1")
        self.assertContains(page, 'id="login-expirado"')
        self.assertContains(page, "Tu sesión se cerró automáticamente por inactividad")


class PanelFormAccessibilityTests(PanelUiUxBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def test_contacto_invalido_muestra_resumen_foco_y_aria(self):
        response = self.client.post(
            "/panel/contactos/nuevo/",
            {
                "nombre": "Ada",
                "email": "no-es-correo",
                "telefono": "+57 300 000 0000",
                "etiquetas": "clientes",
                "notas": "nota conservada",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="form-errors"')
        self.assertContains(response, "data-form-errors")
        self.assertContains(response, "Revisa los campos marcados.")
        self.assertContains(response, 'href="#id_email"')
        self.assertContains(response, 'aria-invalid="true"')
        self.assertContains(response, 'aria-describedby="id_email_error"')
        self.assertContains(response, 'id="id_email_error"')
        self.assertContains(response, 'value="Ada"')
        self.assertContains(response, "nota conservada")
        self.assertEqual(Contacto.objects.count(), 0)

    def test_ayuda_de_campo_se_asocia_con_aria_describedby(self):
        response = self.client.get("/panel/contactos/nuevo/")
        self.assertContains(response, 'id="id_etiquetas_helptext"')
        self.assertContains(response, "Separadas por comas.")
        self.assertContains(response, 'aria-describedby="id_etiquetas_helptext"')

    def test_tarea_invalida_muestra_resumen_y_conserva_datos(self):
        response = self.client.post(
            "/panel/tareas/nueva/",
            {
                "titulo": "",
                "notas": "No perder esta nota",
                "prioridad": "alta",
                "vence": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="form-errors"')
        self.assertContains(response, 'href="#id_titulo"')
        self.assertContains(response, "No perder esta nota")
        self.assertEqual(Tarea.objects.count(), 0)

    def test_evento_con_fin_anterior_muestra_error_asociado(self):
        response = self.client.post(
            "/panel/calendario/nuevo/",
            {
                "titulo": "Reunión",
                "inicio": "2026-12-30T10:00",
                "fin": "2026-12-30T09:00",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="form-errors"')
        self.assertContains(response, 'href="#id_fin"')
        self.assertContains(response, "El fin debe ser posterior al inicio.")
        self.assertContains(response, 'aria-describedby="id_fin_error"')
        self.assertEqual(EventoCalendario.objects.count(), 0)


class UiUxAssetsTests(TestCase):
    def test_css_tiene_tokens_semanticos_y_estilos_de_impresion(self):
        main_css = (Path(settings.BASE_DIR) / "portfolio/static/main.css").read_text(encoding="utf-8")
        panel_css = (Path(settings.BASE_DIR) / "correo/static/correo/panel.css").read_text(encoding="utf-8")
        self.assertIn("--color-info:", main_css)
        self.assertIn("--color-warning:", main_css)
        self.assertIn("@media print", main_css)
        for selector in (".site-header", ".section-dock", ".site-footer", ".panel-header", ".panel-sidebar", ".panel-actions", ".panel-session-warning"):
            self.assertIn(selector, main_css)
        self.assertIn(".panel-session-warning", panel_css)
        self.assertIn(".password-toggle", panel_css)
        self.assertIn(".panel-form-errors", panel_css)
        self.assertIn("prefers-reduced-motion", main_css)

    def test_panel_js_usa_dialogo_accesible_y_extiende_sesion(self):
        panel_js = (Path(settings.BASE_DIR) / "correo/static/correo/panel.js").read_text(encoding="utf-8")
        self.assertNotIn("window.confirm(", panel_js)
        self.assertIn("data-confirm-dialog", panel_js)
        self.assertIn("showModal", panel_js)
        self.assertIn("restoreFocus", panel_js)
        self.assertIn("/panel/sesion/extender/", panel_js)
        self.assertIn("initPasswordToggle", panel_js)
        self.assertIn("initFormErrors", panel_js)
        self.assertIn("Extendiendo sesión", panel_js)

    def test_paginas_privadas_conservan_noindex_y_no_store(self):
        admin = User.objects.create_superuser("u", "u@example.com", "Clave-Muy-Segura-123")
        self.client.force_login(admin)
        with override_settings(RESEND_INBOX_API_KEY="", RESEND_INBOX_ID=""):
            response = self.client.get("/panel/")
        self.assertIn("noindex", response["X-Robots-Tag"])
        self.assertEqual(response["Cache-Control"], "private, no-store")
