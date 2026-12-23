from django.test import TestCase

from .models import Profile


class AccessibilityMarkupTests(TestCase):
    def test_skip_link_and_main_target(self):
        spanish = self.client.get("/")
        self.assertContains(spanish, 'class="skip-link" href="#contenido"')
        self.assertContains(spanish, 'id="contenido" tabindex="-1"')
        self.assertContains(spanish, "Saltar al contenido")

        english = self.client.get("/en/")
        self.assertContains(english, "Skip to content")

    def test_blog_is_marked_as_current_page(self):
        Profile.objects.update_or_create(pk=1, defaults={"show_blog": True})
        blog = self.client.get("/blog/")
        self.assertContains(blog, 'aria-current="page"')

        home = self.client.get("/")
        self.assertNotContains(home, 'aria-current="page"')

    def test_error_summary_links_to_invalid_fields(self):
        response = self.client.post(
            "/",
            {"name": "", "email": "no-es-correo", "message": "", "website": ""},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="form-errors"')
        self.assertContains(response, 'role="alert"')
        self.assertContains(response, 'tabindex="-1"')
        self.assertContains(response, "Revisa los campos marcados")
        self.assertContains(response, 'href="#id_email"')
        self.assertContains(response, 'href="#id_name"')
        self.assertContains(response, 'href="#id_message"')

    def test_error_summary_is_translated(self):
        response = self.client.post(
            "/en/",
            {"name": "", "email": "no-es-correo", "message": "", "website": ""},
        )

        self.assertContains(response, "Check the marked fields")
        self.assertContains(response, 'href="#id_email"')

    def test_success_panel_receives_focus(self):
        response = self.client.get("/?enviado=1")
        self.assertContains(response, 'id="form-success"')
        self.assertContains(response, 'tabindex="-1"')
        self.assertContains(response, "Mensaje enviado")

        english = self.client.get("/en/?enviado=1")
        self.assertContains(english, "Message sent")

    def test_submit_button_has_loading_label(self):
        self.assertContains(self.client.get("/"), 'data-sending-label="Enviando…"')
        self.assertContains(
            self.client.get("/en/"), 'data-sending-label="Sending…"'
        )

    def test_images_declare_intrinsic_size(self):
        home = self.client.get("/")
        self.assertContains(home, 'width="1024" height="768"')

        blog = self.client.get("/blog/")
        self.assertContains(blog, 'width="1024" height="768"')


class ProjectIntroCopyTests(TestCase):
    def test_default_intro_is_fixed(self):
        site = Profile()
        self.assertIn("encontrarás", site.project_intro)
        self.assertNotIn("encontraras", site.project_intro)
