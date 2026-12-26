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

    def test_dock_marks_the_current_page_and_blog_when_enabled(self):
        home_without_blog = self.client.get("/")
        self.assertNotContains(home_without_blog, 'data-dock-link="blog"')

        Profile.objects.update_or_create(pk=1, defaults={"show_blog": True})

        blog = self.client.get("/blog/")
        self.assertContains(
            blog, 'href="/blog/" data-dock-link="blog" aria-current="page"'
        )
        self.assertContains(blog, 'href="/blog/" aria-current="page"')

        home = self.client.get("/")
        self.assertContains(
            home,
            'href="/" data-dock-link="inicio" aria-current="page"',
        )
        self.assertContains(home, 'href="/blog/" data-dock-link="blog"')
        self.assertNotContains(home, 'data-dock-link="blog" aria-current="page"')

    def test_blog_dock_item_marks_english_blog_and_post_as_current(self):
        Profile.objects.update_or_create(pk=1, defaults={"show_blog": True})
        for url in ("/en/blog/", "/en/blog/1", "/blog/1"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(
                    response,
                    'data-dock-link="blog" aria-current="page"',
                )

    def test_dock_marks_each_section_page_as_current(self):
        for url, dock_link in (
            ("/", "inicio"),
            ("/perfil/", "perfil"),
            ("/docencia/", "docencia"),
            ("/trayectoria/", "trayectoria"),
            ("/proyectos/", "proyectos"),
            ("/contacto/", "contacto"),
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(
                    response,
                    f'data-dock-link="{dock_link}" aria-current="page"',
                )

    def test_error_summary_links_to_invalid_fields(self):
        response = self.client.post(
            "/contacto/",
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
            "/en/contacto/",
            {"name": "", "email": "no-es-correo", "message": "", "website": ""},
        )

        self.assertContains(response, "Check the marked fields")
        self.assertContains(response, 'href="#id_email"')

    def test_success_panel_receives_focus(self):
        response = self.client.get("/contacto/?enviado=1")
        self.assertContains(response, 'id="form-success"')
        self.assertContains(response, 'tabindex="-1"')
        self.assertContains(response, "Mensaje enviado")

        english = self.client.get("/en/contacto/?enviado=1")
        self.assertContains(english, "Message sent")

    def test_submit_button_has_loading_label(self):
        self.assertContains(
            self.client.get("/contacto/"), 'data-sending-label="Enviando…"'
        )
        self.assertContains(
            self.client.get("/en/contacto/"), 'data-sending-label="Sending…"'
        )

    def test_images_declare_intrinsic_size(self):
        home = self.client.get("/")
        self.assertContains(home, 'width="288" height="288"')

        projects = self.client.get("/proyectos/")
        self.assertContains(projects, 'width="1024" height="768"')

        blog = self.client.get("/blog/")
        self.assertContains(blog, 'width="1024" height="768"')


class ProjectIntroCopyTests(TestCase):
    def test_default_intro_matches_the_new_projects_copy(self):
        site = Profile()
        self.assertIn("Proyectos de software", site.project_intro)
        self.assertIn("contexto", site.project_intro)
