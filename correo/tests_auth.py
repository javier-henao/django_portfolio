from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

User = get_user_model()


@override_settings(RESEND_INBOX_API_KEY="", RESEND_INBOX_ID="")
class PanelAccessTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("root", "root@example.com", "Clave-Muy-Segura-123")
        self.staff = User.objects.create_user("staff", "staff@example.com", "Otra-Clave-123")

    def test_anonymous_redirected_to_private_login(self):
        for path in ("/panel/", "/panel/correo/", "/panel/contactos/", "/panel/tareas/", "/panel/calendario/", "/panel/archivos/"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response["Location"].startswith("/panel/login/?next="))

    def test_non_superuser_forbidden(self):
        self.client.force_login(self.staff)
        response = self.client.get("/panel/")
        self.assertEqual(response.status_code, 403)
        self.assertNotContains(response, "Cuota de correo", status_code=403)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get("/panel/contactos/").status_code, 403)

    def test_superuser_uses_same_session_as_admin(self):
        self.client.force_login(self.admin)
        response = self.client.get("/panel/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Panel privado")
        self.assertContains(response, "Cuota de correo")
        self.assertIn("noindex", response["X-Robots-Tag"])
        self.assertIn("private", response["Cache-Control"])
        # La misma sesión entra al admin
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_robots_disallows_panel(self):
        body = self.client.get("/robots.txt").content.decode()
        self.assertIn("Disallow: /panel/", body)
        self.assertIn("Disallow: /admin/", body)

    def test_login_with_superuser_credentials(self):
        response = self.client.post(
            "/panel/login/", {"username": "root", "password": "Clave-Muy-Segura-123"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/panel/")
        self.assertEqual(self.client.get("/panel/").status_code, 200)

    def test_login_rejects_non_superuser_credentials(self):
        response = self.client.post(
            "/panel/login/", {"username": "staff", "password": "Otra-Clave-123"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "no tiene acceso al panel")
        self.assertEqual(self.client.get("/panel/").status_code, 302)

    def test_logout_requires_post(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/panel/logout/").status_code, 405)
        response = self.client.post("/panel/logout/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/panel/").status_code, 302)

    def test_login_page_has_noindex(self):
        response = self.client.get("/panel/login/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Acceso privado")
        self.assertIn("noindex", response["X-Robots-Tag"])

    def test_idle_logout_redirects_with_expired_message(self):
        self.client.force_login(self.admin)
        response = self.client.post("/panel/logout/", {"motivo": "inactividad"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/panel/login/?expirado=1")
        page = self.client.get("/panel/login/?expirado=1")
        self.assertContains(page, "Tu sesión se cerró automáticamente por inactividad")
        self.assertEqual(self.client.get("/panel/").status_code, 302)

    def test_panel_includes_idle_timeout_configuration(self):
        self.client.force_login(self.admin)
        response = self.client.get("/panel/")
        self.assertContains(response, 'name="session-idle-seconds" content="900"')
        self.assertContains(response, "data-logout-reason")

    def test_session_expires_after_idle_age(self):
        from datetime import timedelta

        from django.contrib.sessions.models import Session
        from django.utils import timezone

        self.client.force_login(self.admin)
        session_key = self.client.cookies["sessionid"].value
        Session.objects.filter(session_key=session_key).update(
            expire_date=timezone.now() - timedelta(seconds=1)
        )
        response = self.client.get("/panel/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/panel/login/", response["Location"])

    def test_session_settings_use_15_minutes_sliding(self):
        from django.conf import settings

        self.assertEqual(settings.SESSION_IDLE_MINUTES, 15)
        self.assertEqual(settings.SESSION_COOKIE_AGE, 900)
        self.assertTrue(settings.SESSION_SAVE_EVERY_REQUEST)


@override_settings(
    RESEND_INBOX_API_KEY="",
    RESEND_INBOX_ID="",
    AXES_FAILURE_LIMIT=5,
    AXES_COOLOFF_TIME=timedelta(minutes=15),
    AXES_LOCKOUT_PARAMETERS=[["username", "ip_address"]],
    AXES_IPWARE_META_PRECEDENCE_ORDER=["REMOTE_ADDR"],
)
class PanelLoginThrottleTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("root", "root@example.com", "Clave-Muy-Segura-123")
        from axes.models import AccessAttempt
        AccessAttempt.objects.all().delete()

    def _attempt(self, password, ip="203.0.113.10"):
        return self.client.post(
            "/panel/login/",
            {"username": "root", "password": password},
            REMOTE_ADDR=ip,
        )

    def test_lockout_after_five_failed_attempts(self):
        statuses = [self._attempt("mala").status_code for _ in range(5)]
        self.assertTrue(all(status in (200, 429) for status in statuses), statuses)
        # Tras 5 fallos, incluso la contraseña correcta queda bloqueada
        blocked = self._attempt("Clave-Muy-Segura-123")
        self.assertEqual(blocked.status_code, 429)
        self.assertContains(blocked, "Demasiados intentos fallidos", status_code=429)
        self.assertIn("Retry-After", blocked)
        self.assertEqual(self.client.get("/panel/").status_code, 302)

    def test_other_ip_not_blocked(self):
        for _ in range(5):
            self._attempt("mala", ip="203.0.113.10")
        ok = self._attempt("Clave-Muy-Segura-123", ip="203.0.113.99")
        self.assertEqual(ok.status_code, 302)
