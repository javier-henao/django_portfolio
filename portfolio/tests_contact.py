import json
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from django.test import TestCase, override_settings
from django.utils import translation

from .emails import send_contact_email
from .models import ContactMessage


class ResendEmailTests(TestCase):
    @override_settings(
        RESEND_API_KEY="re_test_123",
        DEFAULT_FROM_EMAIL="Portafolio <no-reply@javierhenao.com>",
        EMAIL_TIMEOUT=10,
    )
    @patch("portfolio.emails.urllib.request.urlopen")
    def test_resend_payload(self, urlopen):
        response = MagicMock()
        response.read.return_value = b'{"id": "email-123"}'
        response.__enter__.return_value = response
        response.__exit__.return_value = False
        urlopen.return_value = response

        ok, error = send_contact_email(
            name="Ana",
            email="ana@example.com",
            message="Hola, quiero hablar contigo.",
            recipient="contacto@javierhenao.com",
        )

        self.assertTrue(ok)
        self.assertEqual(error, "")
        request = urlopen.call_args[0][0]
        self.assertEqual(request.full_url, "https://api.resend.com/emails")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer re_test_123")
        self.assertEqual(request.get_header("User-agent"), "javierhenao-portfolio/1.0")
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["from"], "Portafolio <no-reply@javierhenao.com>")
        self.assertEqual(payload["to"], ["contacto@javierhenao.com"])
        self.assertEqual(payload["reply_to"], ["ana@example.com"])
        self.assertIn("Hola, quiero hablar contigo.", payload["text"])
        self.assertIn("Contacto desde el portafolio", payload["subject"])

    @override_settings(RESEND_API_KEY="re_test_123", EMAIL_TIMEOUT=10)
    @patch("portfolio.emails.urllib.request.urlopen")
    def test_resend_english_subject(self, urlopen):
        response = MagicMock()
        response.read.return_value = b'{"id": "email-456"}'
        response.__enter__.return_value = response
        response.__exit__.return_value = False
        urlopen.return_value = response

        with translation.override("en"):
            ok, _ = send_contact_email(
                name="Ana",
                email="ana@example.com",
                message="Hello there",
                recipient="contacto@javierhenao.com",
            )

        self.assertTrue(ok)
        payload = json.loads(urlopen.call_args[0][0].data.decode("utf-8"))
        self.assertEqual(payload["subject"], "Contact from the portfolio: Ana")
        self.assertIn("Name: Ana", payload["text"])

    @override_settings(RESEND_API_KEY="re_test_123", EMAIL_TIMEOUT=10)
    @patch("portfolio.emails.urllib.request.urlopen")
    def test_resend_http_error_is_reported(self, urlopen):
        error = HTTPError(
            url="https://api.resend.com/emails",
            code=403,
            msg="Forbidden",
            hdrs=None,
            fp=None,
        )
        error.read = lambda: b'{"message": "The domain is not verified"}'
        urlopen.side_effect = error

        ok, message = send_contact_email(
            name="Ana",
            email="ana@example.com",
            message="Hola",
            recipient="contacto@javierhenao.com",
        )

        self.assertFalse(ok)
        self.assertIn("403", message)


@override_settings(RESEND_API_KEY="re_test_123")
class ContactViewTests(TestCase):
    @patch("portfolio.views.send_contact_email", return_value=(True, ""))
    def test_valid_submission_sends_and_redirects(self, send_mock):
        response = self.client.post(
            "/contacto/",
            {"name": "Ana", "email": "ana@example.com", "message": "Hola", "website": ""},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/contacto/?enviado=1#contacto")
        send_mock.assert_called_once()
        message = ContactMessage.objects.get()
        self.assertEqual(message.name, "Ana")
        self.assertTrue(message.email_sent)
        self.assertEqual(message.error, "")

    @patch("portfolio.views.send_contact_email", return_value=(False, "Resend HTTP 403"))
    def test_failed_send_keeps_message_and_shows_error(self, send_mock):
        response = self.client.post(
            "/contacto/",
            {"name": "Ana", "email": "ana@example.com", "message": "Hola", "website": ""},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No se pudo enviar el mensaje")
        message = ContactMessage.objects.get()
        self.assertFalse(message.email_sent)
        self.assertIn("403", message.error)

    @patch("portfolio.views.send_contact_email", return_value=(True, ""))
    def test_honeypot_is_silently_ignored(self, send_mock):
        response = self.client.post(
            "/contacto/",
            {
                "name": "Bot",
                "email": "bot@example.com",
                "message": "spam",
                "website": "https://spam.example.com",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(ContactMessage.objects.count(), 0)
        send_mock.assert_not_called()

    @patch("portfolio.views.send_contact_email", return_value=(True, ""))
    def test_english_submission_redirects_to_english_url(self, send_mock):
        response = self.client.post(
            "/en/contacto/",
            {"name": "Ana", "email": "ana@example.com", "message": "Hello", "website": ""},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/en/contacto/?enviado=1#contacto")

    @patch("portfolio.views.send_contact_email", return_value=(True, ""))
    def test_second_submission_is_throttled(self, send_mock):
        payload = {"name": "Ana", "email": "ana@example.com", "message": "Hola", "website": ""}
        first = self.client.post("/contacto/", payload)
        second = self.client.post("/contacto/", payload)

        self.assertEqual(first.status_code, 302)
        self.assertEqual(second.status_code, 200)
        self.assertContains(second, "Espera un momento antes de enviar otro mensaje.")
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertEqual(send_mock.call_count, 1)

    @patch("portfolio.views.send_contact_email", return_value=(True, ""))
    def test_invalid_form_does_not_send(self, send_mock):
        response = self.client.post(
            "/contacto/", {"name": "", "email": "no-es-correo", "message": ""}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)
        send_mock.assert_not_called()

    @patch("portfolio.views.send_contact_email", return_value=(True, ""))
    def test_email_field_rejects_non_email_formats(self, send_mock):
        for value in (
            "hola",
            "hola@",
            "@dominio.com",
            "hola@dominio",
            "hola@dominio.c",
            "a@localhost",
            "hola@dominio..com",
            "con espacio@dominio.com",
        ):
            with self.subTest(email=value):
                response = self.client.post(
                    "/contacto/",
                    {
                        "name": "Ana",
                        "email": value,
                        "message": "Hola",
                        "website": "",
                    },
                )
                self.assertEqual(response.status_code, 200)
                self.assertContains(
                    response, "Introduce un correo válido"
                )
        self.assertEqual(ContactMessage.objects.count(), 0)
        send_mock.assert_not_called()

    def test_contact_validation_help_messages_follow_page_language(self):
        english = self.client.get("/en/contacto/")
        self.assertContains(english, 'data-required-message="Enter your name."')
        self.assertContains(english, 'data-required-message="Enter your email."')
        self.assertContains(english, 'data-required-message="Enter your message."')
        self.assertContains(
            english,
            'data-email-message="Enter a valid email address, for example name@domain.com."',
        )
        spanish = self.client.get("/contacto/")
        self.assertContains(spanish, 'data-required-message="Escribe tu nombre."')
        self.assertContains(spanish, 'data-required-message="Escribe tu correo."')
        self.assertContains(spanish, 'data-required-message="Escribe tu mensaje."')

    @patch("portfolio.views.send_contact_email", return_value=(True, ""))
    def test_invalid_email_message_in_english(self, send_mock):
        response = self.client.post(
            "/en/contacto/",
            {
                "name": "Ana",
                "email": "hola@dominio",
                "message": "Hello",
                "website": "",
            },
        )
        self.assertContains(
            response,
            "Enter a valid email address, for example name@domain.com.",
        )
        send_mock.assert_not_called()

    def test_email_input_is_type_email_with_strict_validation(self):
        response = self.client.get("/contacto/")
        body = response.content.decode()
        self.assertIn('type="email"', body)
        self.assertIn('inputmode="email"', body)
        self.assertIn('data-email-message="Introduce un correo válido', body)
        self.assertIn('placeholder="nombre@dominio.com"', body)
        self.assertNotIn('pattern="[A-Za-z0-9._%+-]+@', body)

    def test_home_does_not_render_the_contact_form(self):
        home = self.client.get("/")
        self.assertNotContains(home, 'class="contact-form"')
        self.assertContains(self.client.get("/contacto/"), 'class="contact-form"')
        self.assertContains(self.client.get("/en/contacto/"), 'class="contact-form"')
