from django.contrib.auth.models import User
from django.test import RequestFactory, TestCase, override_settings
from django.views.defaults import server_error

from blog.models import Post

from .models import Certification, Experience, Profile


class CareerContentTests(TestCase):
    def test_spanish_home_shows_experience_and_certifications(self):
        response = self.client.get("/")

        self.assertContains(response, "Trayectoria")
        self.assertContains(response, "Smurfit Westrock Colombia")
        self.assertContains(response, "Junior Cybersecurity Analyst")
        self.assertContains(response, "Cisco")
        self.assertContains(response, "Python, Django, SQL")
        self.assertContains(response, "Inglés A2")
        self.assertContains(response, "GitHub")

    def test_english_home_translates_career_section(self):
        response = self.client.get("/en/")

        self.assertContains(response, "Career")
        self.assertContains(response, "Experience")
        self.assertContains(response, "Second Operator, Wood Treatment Plant")
        self.assertContains(response, "Certifications")
        self.assertContains(response, "English A2")
        self.assertContains(response, "Smurfit Westrock Colombia")

    def test_experience_and_certification_are_editable_in_admin(self):
        user = User.objects.create_superuser(
            "tester", "tester@example.com", "test-pass-123"
        )
        self.client.force_login(user)

        for url in (
            "/admin/portfolio/experience/",
            "/admin/portfolio/experience/add/",
            "/admin/portfolio/certification/",
            "/admin/portfolio/certification/add/",
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)

        self.assertGreaterEqual(Experience.objects.count(), 2)
        self.assertGreaterEqual(Certification.objects.count(), 5)


class BlogVisibilityTests(TestCase):
    def test_blog_link_is_hidden_until_enabled(self):
        home = self.client.get("/")
        self.assertNotContains(home, 'href="/blog/"')

        Profile.objects.update_or_create(pk=1, defaults={"show_blog": True})
        with_blog = self.client.get("/")
        self.assertContains(with_blog, 'href="/blog/"')

    def test_blog_routes_still_answer_when_hidden(self):
        self.assertEqual(self.client.get("/blog/").status_code, 200)
        self.assertEqual(self.client.get("/en/blog/").status_code, 200)


class SeoTests(TestCase):
    def test_home_has_canonical_open_graph_and_person_jsonld(self):
        response = self.client.get("/en/")

        self.assertContains(response, '<link rel="canonical" href="http://testserver/en/">')
        self.assertContains(response, 'property="og:image" content="http://testserver/static/portfolio/og-image.jpg"')
        self.assertContains(response, 'property="og:locale" content="en_US"')
        self.assertContains(response, 'name="twitter:card" content="summary_large_image"')
        self.assertContains(response, "application/ld+json")
        self.assertContains(response, '"@type": "Person"')
        self.assertContains(response, "https://github.com/javier-henao")

    def test_post_uses_article_open_graph(self):
        post = Post.objects.first()
        response = self.client.get(f"/en/blog/{post.pk}")

        self.assertContains(response, 'property="og:type" content="article"')
        self.assertContains(response, "Welcome to the blog")

    def test_robots_txt_points_to_sitemap(self):
        response = self.client.get("/robots.txt")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sitemap: http://testserver/sitemap.xml")
        self.assertContains(response, "Disallow: /admin/")

    def test_sitemap_hides_blog_until_enabled(self):
        hidden = self.client.get("/sitemap.xml")

        self.assertEqual(hidden.status_code, 200)
        self.assertContains(hidden, "<loc>http://testserver/</loc>")
        self.assertContains(hidden, "<loc>http://testserver/en/</loc>")
        self.assertNotContains(hidden, "/en/blog/")

        Profile.objects.update_or_create(pk=1, defaults={"show_blog": True})
        shown = self.client.get("/sitemap.xml")
        self.assertContains(shown, "/en/blog/")
        self.assertContains(shown, 'hreflang="en"')


@override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver", "localhost"])
class ErrorPageTests(TestCase):
    def test_custom_404_page(self):
        response = self.client.get("/esta-pagina-no-existe/")

        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Page not found", status_code=404)
        self.assertContains(response, "error-page", status_code=404)

    def test_custom_500_page(self):
        response = server_error(RequestFactory().get("/"))

        self.assertEqual(response.status_code, 500)
        self.assertIn("Something went wrong", response.content.decode())
