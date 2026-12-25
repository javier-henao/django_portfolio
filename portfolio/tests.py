from django.test import TestCase
from django.urls import reverse

from .models import Project


class CasinProjectTests(TestCase):
    def test_casin_project_is_featured_and_linked_from_home(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CASIN: Sistema de gestión de citas")
        self.assertContains(response, "https://casin.javierhenao.com")

    def test_casin_project_has_updated_content_and_image(self):
        project = Project.objects.get(title="CASIN: Sistema de gestión de citas")

        self.assertEqual(project.url, "https://casin.javierhenao.com")
        self.assertTrue(project.featured)
        self.assertIn("Django", project.context)
        self.assertIn("PostgreSQL", project.context)
        self.assertIn("Railway", project.description)
        self.assertTrue(project.image.name.endswith("casin-menu.jpg"))

        page = self.client.get(reverse("projects"))
        self.assertContains(page, "casin-menu.jpg")
        self.assertContains(page, "Comité de Asistencia Social Independiente de Yumbo")


class HomeFeaturedProjectsTests(TestCase):
    def test_home_features_three_projects_and_links_to_catalogue(self):
        response = self.client.get("/")

        self.assertContains(response, 'href="/proyectos/"')
        self.assertContains(response, "CASIN: Sistema de gestión de citas")
        self.assertContains(response, "EmoScope: análisis de sentimiento y emoción")
        self.assertContains(response, "Portafolio Personal")
        self.assertNotContains(response, "Predicción de fuga de clientes (Churn)")


class CvProjectsTests(TestCase):
    def test_projects_page_lists_cv_projects_and_portfolio_projects(self):
        response = self.client.get("/proyectos/")

        self.assertEqual(response.status_code, 200)
        for title in (
            "CASIN: Sistema de gestión de citas",
            "EmoScope: análisis de sentimiento y emoción",
            "Predicción de fuga de clientes (Churn)",
            "Laboratorios de Cloud Computing",
            "App de lista de chequeo industrial (PTM)",
            "Propuesta de automatización industrial",
            "Portafolio Personal",
            "Proyecto Web App",
        ):
            self.assertContains(response, title)

        self.assertContains(response, "F1 = 0.94")
        self.assertContains(response, "AUC = 0.98")
        self.assertContains(response, "RoBERTuito/pysentimiento")
        self.assertEqual(Project.objects.count(), 8)

    def test_cv_projects_without_capture_use_a_typographic_plate(self):
        response = self.client.get("/proyectos/")

        self.assertContains(response, "plate-fallback")
        self.assertContains(response, "Product Owner / Tech Lead")

    def test_projects_page_english_translations(self):
        response = self.client.get("/en/proyectos/")

        self.assertContains(response, "Customer churn prediction")
        self.assertContains(response, "Cloud Computing Labs")
        self.assertContains(response, "Full-stack development")
        self.assertContains(response, "IEEE-format paper")
        self.assertContains(response, "Code on GitHub")

    def test_projects_link_their_public_github_repositories(self):
        response = self.client.get("/proyectos/")

        for repo in (
            "https://github.com/javier-henao/emoscope",
            "https://github.com/javier-henao/churn_predictor",
            "https://github.com/javier-henao/ptm",
            "https://github.com/javier-henao/django_portfolio",
            "https://github.com/javier-henao/ProyectoWeb",
        ):
            self.assertContains(response, f'href="{repo}"')
        self.assertContains(response, "Código en GitHub")

        emoscope = Project.objects.get(title__icontains="EmoScope")
        self.assertEqual(emoscope.repo_url, "https://github.com/javier-henao/emoscope")
        self.assertEqual(emoscope.url, "")
        web_app = Project.objects.get(title="Proyecto Web App")
        self.assertEqual(web_app.repo_url, "https://github.com/javier-henao/ProyectoWeb")
        self.assertEqual(web_app.url, "")
