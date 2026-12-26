from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from blog.models import Post

from .models import Profile, Project


class LanguageRoutingTests(TestCase):
    def test_spanish_home_stays_at_root(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Descargar CV")
        self.assertContains(response, "Explora")
        self.assertContains(response, 'href="/en/"')

    def test_english_home_is_served_under_en(self):
        response = self.client.get("/en/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Download CV")
        self.assertContains(response, "View projects")
        self.assertContains(response, "Profile")
        self.assertContains(response, "Teaching")
        self.assertContains(response, 'hreflang="es"')
        self.assertContains(response, 'hreflang="en"')

    def test_pages_exist_in_both_languages(self):
        for path in (
            "/perfil/",
            "/docencia/",
            "/trayectoria/",
            "/proyectos/",
            "/aprendamos/",
            "/contacto/",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
                self.assertEqual(self.client.get(f"/en{path}").status_code, 200)

    def test_language_switcher_preserves_the_path(self):
        blog = self.client.get("/en/blog/")
        self.assertContains(blog, 'href="/blog/"')
        self.assertContains(blog, ">Español</a>")

        profile = self.client.get("/en/perfil/")
        self.assertContains(profile, 'href="/perfil/"')
        self.assertContains(profile, ">Español</a>")

    def test_blog_paths_exist_in_both_languages(self):
        self.assertEqual(self.client.get("/blog/").status_code, 200)
        self.assertEqual(self.client.get("/en/blog/").status_code, 200)


class LocalizedContentTests(TestCase):
    def test_project_uses_english_title_and_falls_back_to_spanish(self):
        Project.objects.create(
            title="Proyecto solo español",
            description="Descripción en español",
            image="portfolio/images/x.jpg",
            title_en="English project",
            description_en="English description",
        )
        Project.objects.create(
            title="Proyecto sin inglés",
            description="Solo español",
            image="portfolio/images/y.jpg",
        )

        english = self.client.get("/en/proyectos/")
        self.assertContains(english, "English project")
        self.assertContains(english, "English description")
        self.assertContains(english, "Proyecto sin inglés")

        spanish = self.client.get("/proyectos/")
        self.assertContains(spanish, "Proyecto solo español")
        self.assertNotContains(spanish, "English project")

    def test_profile_english_fields(self):
        Profile.objects.create(
            name="Javier Henao",
            role="Cargo en español",
            role_en="English role",
            hero_sentence="Frase en español",
            hero_sentence_en="English sentence",
        )

        english = self.client.get("/en/")
        self.assertContains(english, "English role")
        self.assertContains(english, "English sentence")

        spanish = self.client.get("/")
        self.assertContains(spanish, "Cargo en español")
        self.assertContains(spanish, "Frase en español")

    def test_repository_cv_pdfs_exist(self):
        from pathlib import Path

        from django.conf import settings

        for name in (
            "Javier_Henao_CV_Docencia.pdf",
            "Javier_Henao_CV_Docencia_EN.pdf",
        ):
            with self.subTest(name=name):
                path = Path(settings.BASE_DIR) / "portfolio/static/portfolio" / name
                self.assertTrue(path.exists(), name)
                data = path.read_bytes()
                self.assertEqual(data[:5], b"%PDF-")
                self.assertEqual(data.count(b"/MediaBox [0 0 612 792]"), 2)
                self.assertNotIn(b"/MediaBox [0 0 595", data)

    def test_default_cv_depends_on_language(self):
        spanish = self.client.get("/")
        self.assertRegex(
            spanish.content.decode(),
            r"/static/portfolio/Javier_Henao_CV_Docencia(\.[0-9a-f]{12})?\.pdf",
        )
        self.assertNotRegex(
            spanish.content.decode(),
            r"/static/portfolio/Javier_Henao_CV_Docencia_EN(\.[0-9a-f]{12})?\.pdf",
        )

        english = self.client.get("/en/")
        self.assertRegex(
            english.content.decode(),
            r"/static/portfolio/Javier_Henao_CV_Docencia_EN(\.[0-9a-f]{12})?\.pdf",
        )
        self.assertNotRegex(
            english.content.decode(),
            r'href="/static/portfolio/Javier_Henao_CV_Docencia(\.[0-9a-f]{12})?\.pdf"',
        )

    @patch("django.core.files.storage.FileSystemStorage.exists", return_value=True)
    def test_uploaded_cv_files_are_used_when_they_exist(self, exists):
        Profile.objects.create(
            name="Javier Henao",
            cv="cv/spanish.pdf",
            cv_en="cv/english.pdf",
        )

        english = self.client.get("/en/")
        self.assertContains(english, "/media/cv/english.pdf")
        spanish = self.client.get("/")
        self.assertContains(spanish, "/media/cv/spanish.pdf")

    @patch("django.core.files.storage.FileSystemStorage.exists", return_value=True)
    def test_english_without_cv_en_uses_the_english_repo_pdf(self, exists):
        Profile.objects.create(name="Javier Henao", cv="cv/spanish.pdf")

        english = self.client.get("/en/")
        self.assertRegex(
            english.content.decode(),
            r"/static/portfolio/Javier_Henao_CV_Docencia_EN(\.[0-9a-f]{12})?\.pdf",
        )
        spanish = self.client.get("/")
        self.assertContains(spanish, "/media/cv/spanish.pdf")

    @patch("django.core.files.storage.FileSystemStorage.exists", return_value=False)
    def test_missing_uploaded_cv_falls_back_to_repo_pdfs(self, exists):
        Profile.objects.create(
            name="Javier Henao",
            cv="cv/missing.pdf",
            cv_en="cv/missing_en.pdf",
        )

        spanish = self.client.get("/")
        self.assertRegex(
            spanish.content.decode(),
            r"/static/portfolio/Javier_Henao_CV_Docencia(\.[0-9a-f]{12})?\.pdf",
        )
        self.assertNotContains(spanish, "/media/cv/missing.pdf")

        english = self.client.get("/en/")
        self.assertRegex(
            english.content.decode(),
            r"/static/portfolio/Javier_Henao_CV_Docencia_EN(\.[0-9a-f]{12})?\.pdf",
        )
        self.assertNotContains(english, "/media/cv/missing_en.pdf")

    def test_post_english_title_and_fallback(self):
        post_en = Post.objects.create(
            title="Entrada en español",
            title_en="English post",
            description="Contenido en español",
            description_en="English content",
            image="blog/images/x.jpg",
        )
        post_es = Post.objects.create(
            title="Solo español",
            description="Contenido",
            image="blog/images/y.jpg",
        )

        response = self.client.get(f"/en/blog/{post_en.id}")
        self.assertContains(response, "English post")
        self.assertContains(response, "English content")

        fallback = self.client.get(f"/en/blog/{post_es.id}")
        self.assertContains(fallback, "Solo español")

        spanish = self.client.get(f"/blog/{post_en.id}")
        self.assertContains(spanish, "Entrada en español")


class AdminEnglishFieldsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(
            "tester", "tester@example.com", "test-pass-123"
        )
        self.client.force_login(self.user)

    def test_profile_admin_shows_english_fields(self):
        response = self.client.get("/admin/portfolio/profile/add/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="role_en"')
        self.assertContains(response, 'name="bio_en"')
        self.assertContains(response, 'name="cv_en"')

    def test_project_admin_shows_english_fields(self):
        project = Project.objects.create(
            title="Proyecto",
            description="Descripción",
            image="portfolio/images/x.jpg",
        )
        response = self.client.get(f"/admin/portfolio/project/{project.id}/change/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="title_en"')
        self.assertContains(response, 'name="description_en"')

    def test_post_admin_shows_english_fields(self):
        post = Post.objects.create(
            title="Entrada", description="Texto", image="blog/images/x.jpg"
        )
        response = self.client.get(f"/admin/blog/post/{post.id}/change/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="title_en"')
        self.assertContains(response, 'name="description_en"')
