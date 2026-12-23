from django.test import TestCase
from django.urls import reverse

from .models import Project


class CasinProjectTests(TestCase):
    def test_casin_project_is_linked_from_home(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CASIN — Sistema de gestión de citas")
        self.assertContains(response, "https://casin.javierhenao.com")
        self.assertContains(response, "casin-menu.jpg")

    def test_casin_project_has_updated_description(self):
        project = Project.objects.get(title="CASIN — Sistema de gestión de citas")

        self.assertEqual(project.url, "https://casin.javierhenao.com")
        self.assertIn("Django + PostgreSQL", project.description)
        self.assertTrue(project.image.name.endswith("casin-menu.jpg"))
