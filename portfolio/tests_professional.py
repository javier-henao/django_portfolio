from django.contrib.auth.models import User
from django.test import RequestFactory, TestCase, override_settings
from django.views.defaults import server_error

from blog.models import Post

from .models import (
    Certification,
    Education,
    Experience,
    Profile,
    SkillGroup,
    TeachingArea,
)


class CareerContentTests(TestCase):
    def test_spanish_career_page_shows_experience_and_certifications(self):
        response = self.client.get("/trayectoria/")

        self.assertContains(response, "Trayectoria")
        self.assertContains(response, "Experiencia profesional")
        self.assertContains(response, "Smurfit Westrock")
        self.assertContains(response, "Segundo Operario, Planta de Tratamiento de Madera")
        self.assertContains(response, "Ayudante de Almacén")
        self.assertContains(response, "Ayudante General de Planta")
        self.assertContains(response, "Formación académica")
        self.assertContains(response, "Especialización en Inteligencia Artificial")
        self.assertContains(response, "grado previsto en marzo de 2027")
        self.assertContains(response, "Junior Cybersecurity Analyst Career Path")
        self.assertContains(response, "Ethical Hacker")
        self.assertContains(response, "Cisco")
        self.assertContains(response, "Planeta Formación y Universidades")
        self.assertNotContains(response, "Scrum SFPC")
        self.assertNotContains(response, "DevTalles")

    def test_spanish_profile_page_shows_new_sheet_and_competencies(self):
        response = self.client.get("/perfil/")

        self.assertContains(
            response, "Ingeniero de Software | Docente de tecnología y robótica"
        )
        self.assertContains(response, "Formación docente")
        self.assertContains(response, "Diplomado en Docencia Universitaria (UNAL)")
        self.assertContains(response, "Disponibilidad")
        self.assertContains(
            response, "Abierto a oportunidades en desarrollo de software y docencia."
        )
        self.assertContains(response, "El Cerrito, Valle del Cauca")
        self.assertContains(response, "Español (nativo) · Inglés B1 (lectura técnica)")
        self.assertContains(response, "Competencias técnicas")
        self.assertContains(response, "Python, Django, FastAPI")
        self.assertContains(response, "Ciberseguridad")
        self.assertContains(response, 'href="https://www.linkedin.com/in/javier-henao"')
        self.assertContains(response, "19 años en la industria")
        self.assertContains(response, "Desarrollo software con Python y enseño tecnología.")

    def test_new_presentation_copy_on_home_teaching_and_contact(self):
        home = self.client.get("/")
        self.assertContains(
            home,
            "Soy ingeniero de software y docente de tecnología. Desarrollo con Python",
        )
        self.assertContains(
            home, "Abierto a oportunidades en desarrollo de software y docencia."
        )
        # Explora puts the two main audiences first: Docencia and Proyectos.
        content = home.content.decode()
        explora = content[content.index('id="explora-title"'):]
        explora = explora[:explora.index("</section>")]
        self.assertLess(
            explora.index('href="/docencia/"'),
            explora.index('href="/perfil/"'),
        )
        self.assertLess(
            explora.index('href="/proyectos/"'),
            explora.index('href="/perfil/"'),
        )

        english = self.client.get("/en/")
        self.assertContains(
            english,
            "I&#x27;m a software engineer and technology teacher. I build with Python",
        )
        self.assertContains(
            english, "Open to opportunities in software development and teaching."
        )

        teaching = self.client.get("/docencia/")
        self.assertContains(
            teaching,
            "Mi formación en docencia incluye el Diplomado en Docencia Universitaria (UNAL)",
        )

        contact = self.client.get("/contacto/")
        self.assertContains(
            contact, "Abierto a oportunidades en desarrollo de software y docencia."
        )
        self.assertContains(
            contact,
            "¿Buscas un desarrollador para tu proyecto, un docente para tu programa o una colaboración?",
        )
        english_contact = self.client.get("/en/contacto/")
        self.assertContains(
            english_contact,
            "Looking for a developer for your project, a teacher for your program or a collaboration?",
        )

    def test_home_hero_featured_work_shows_projects_with_context(self):
        response = self.client.get("/")
        self.assertContains(response, 'class="hero-featured-label">Trabajo destacado</p>')
        self.assertContains(
            response, "Desarrollo full-stack · Django + PostgreSQL · 2026"
        )
        self.assertContains(response, "Proyecto académico · UAO · Product Owner / Tech Lead")
        self.assertContains(response, "Django · PostgreSQL · Railway")
        body = response.content.decode()
        strip = body[body.index('class="hero-strip"'):body.index("</section>", body.index('class="hero-strip"'))]
        self.assertEqual(strip.count('class="hero-project-context"'), 3)
        self.assertEqual(strip.count('class="hero-project-arrow"'), 3)
        self.assertNotIn("<figcaption>", strip)

        english = self.client.get("/en/")
        self.assertContains(english, "Featured work")

    def test_spanish_teaching_page_shows_areas_virtual_and_training(self):
        response = self.client.get("/docencia/")

        self.assertContains(response, "Docencia")
        self.assertContains(response, "Áreas de docencia")
        self.assertContains(response, "Programación y desarrollo de software")
        self.assertContains(response, "Docencia virtual")
        self.assertContains(response, "Moodle, Canvas, Google Classroom")
        self.assertContains(response, "Formación en docencia")
        self.assertContains(response, "Diplomado en Docencia Universitaria")
        self.assertContains(response, "Universidad Nacional de Colombia")
        self.assertContains(response, "Experiencia docente")
        self.assertContains(response, "Docente de robótica")
        self.assertContains(response, "Colegio Providencia")

    def test_english_pages_translate_cv_content(self):
        teaching = self.client.get("/en/docencia/")
        self.assertContains(teaching, "Teaching areas")
        self.assertContains(teaching, "Virtual teaching")
        self.assertContains(teaching, "Platforms")
        self.assertContains(teaching, "Teacher training")
        self.assertContains(teaching, "Diploma in University Teaching")
        self.assertContains(teaching, "Teaching experience")
        self.assertContains(teaching, "Robotics Teacher")

        career = self.client.get("/en/trayectoria/")
        self.assertContains(career, "Career")
        self.assertContains(career, "Professional experience")
        self.assertContains(career, "Second Operator, Wood Treatment Plant")
        self.assertContains(career, "Academic background")
        self.assertContains(career, "Specialization in Artificial Intelligence")
        self.assertContains(career, "Certifications")
        self.assertContains(career, "Ethical Hacker")

        profile = self.client.get("/en/perfil/")
        self.assertContains(profile, "Software Engineer | Technology and Robotics Teacher")
        self.assertContains(profile, "English B1 (technical reading)")
        self.assertContains(profile, "Location")
        self.assertContains(profile, "Technical skills")
        self.assertContains(profile, "Teacher training")
        self.assertContains(profile, "Diploma in University Teaching (UNAL)")
        self.assertContains(profile, "Availability")
        self.assertContains(
            profile, "Open to opportunities in software development and teaching."
        )

    def test_cv_structures_match_the_cv(self):
        self.assertEqual(Experience.objects.filter(kind="work").count(), 3)
        self.assertEqual(Experience.objects.filter(kind="teaching").count(), 1)
        self.assertEqual(Education.objects.filter(kind="academic").count(), 5)
        self.assertEqual(Education.objects.filter(kind="teaching").count(), 3)
        self.assertEqual(SkillGroup.objects.count(), 6)
        self.assertEqual(TeachingArea.objects.filter(kind="area").count(), 5)
        self.assertEqual(TeachingArea.objects.filter(kind="virtual").count(), 4)
        self.assertEqual(Certification.objects.count(), 6)

    def test_career_models_are_editable_in_admin(self):
        user = User.objects.create_superuser(
            "tester", "tester@example.com", "test-pass-123"
        )
        self.client.force_login(user)

        experience = Experience.objects.first()
        for url in (
            "/admin/portfolio/experience/",
            "/admin/portfolio/experience/add/",
            f"/admin/portfolio/experience/{experience.pk}/change/",
            "/admin/portfolio/certification/",
            "/admin/portfolio/certification/add/",
            "/admin/portfolio/education/",
            "/admin/portfolio/education/add/",
            "/admin/portfolio/skillgroup/",
            "/admin/portfolio/skillgroup/add/",
            "/admin/portfolio/teachingarea/",
            "/admin/portfolio/teachingarea/add/",
            "/admin/portfolio/project/",
            "/admin/portfolio/project/add/",
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)

        profile_add = self.client.get("/admin/portfolio/profile/add/")
        self.assertContains(profile_add, 'name="location"')
        self.assertContains(profile_add, 'name="availability"')
        self.assertContains(profile_add, 'name="availability_en"')
        self.assertContains(profile_add, 'name="sheet_teaching"')
        self.assertContains(profile_add, 'name="sheet_teaching_en"')
        self.assertContains(profile_add, 'name="show_training"')


class BlogVisibilityTests(TestCase):
    def test_blog_link_is_hidden_until_enabled(self):
        home = self.client.get("/")
        self.assertNotContains(home, 'href="/blog/"')

        Profile.objects.update_or_create(pk=1, defaults={"show_blog": True})
        with_blog = self.client.get("/")
        self.assertContains(with_blog, 'href="/blog/"')

    def test_explora_lists_blog_when_enabled_with_sequential_numbers(self):
        home = self.client.get("/")
        explora = home.content.decode()
        explora = explora[explora.index('id="explora-title"'):]
        explora = explora[:explora.index("</section>")]
        self.assertNotIn('href="/blog/"', explora)
        self.assertIn('<span class="plate-number">05</span>', explora)
        self.assertIn('<span class="plate-number">06</span>', explora)

        Profile.objects.update_or_create(pk=1, defaults={"show_blog": True})
        with_blog = self.client.get("/")
        content = with_blog.content.decode()
        explora = content[content.index('id="explora-title"'):]
        explora = explora[:explora.index("</section>")]
        self.assertIn('href="/blog/"', explora)
        self.assertIn("Notas sobre desarrollo de software", explora)
        self.assertIn('<span class="plate-number">06</span>', explora)
        self.assertIn('<span class="plate-number">07</span>', explora)
        self.assertLess(explora.index('href="/aprendamos/"'), explora.index('href="/blog/"'))
        self.assertLess(explora.index('href="/blog/"'), explora.index('href="/contacto/"'))

        english = self.client.get("/en/")
        self.assertContains(
            english,
            "Notes on software development, cybersecurity and artificial intelligence.",
        )

    def test_blog_routes_still_answer_when_hidden(self):
        self.assertEqual(self.client.get("/blog/").status_code, 200)
        self.assertEqual(self.client.get("/en/blog/").status_code, 200)


class SeoTests(TestCase):
    def test_home_has_canonical_open_graph_and_person_jsonld(self):
        response = self.client.get("/en/")

        self.assertContains(response, '<link rel="canonical" href="http://testserver/en/">')
        self.assertRegex(
            response.content.decode(),
            r'property="og:image" content="http://testserver/static/portfolio/og-image(\.[0-9a-f]{12})?\.jpg"',
        )
        self.assertContains(response, 'property="og:locale" content="en_US"')
        self.assertContains(response, 'name="twitter:card" content="summary_large_image"')
        self.assertContains(response, "application/ld+json")
        self.assertContains(response, '"@type": "Person"')
        self.assertContains(response, "https://github.com/javier-henao")
        self.assertContains(response, "https://www.linkedin.com/in/javier-henao")

    def test_inner_pages_have_their_own_canonical_and_social_meta(self):
        response = self.client.get("/perfil/")
        self.assertContains(
            response, '<link rel="canonical" href="http://testserver/perfil/">'
        )
        self.assertContains(
            response,
            '<link rel="alternate" hreflang="en" href="http://testserver/en/perfil/">',
        )
        self.assertContains(response, "og:title")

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

    def test_sitemap_lists_pages_with_alternates(self):
        sitemap = self.client.get("/sitemap.xml")
        self.assertEqual(sitemap.status_code, 200)
        for path in (
            "/",
            "/perfil/",
            "/docencia/",
            "/trayectoria/",
            "/proyectos/",
            "/contacto/",
        ):
            self.assertContains(sitemap, f"<loc>http://testserver{path}</loc>")
            self.assertContains(sitemap, f"<loc>http://testserver/en{path}</loc>")
        self.assertContains(sitemap, 'hreflang="es"')
        self.assertContains(sitemap, 'hreflang="en"')
        self.assertContains(sitemap, 'hreflang="x-default"')

    def test_sitemap_hides_blog_until_enabled(self):
        hidden = self.client.get("/sitemap.xml")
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
        body = response.content.decode()
        self.assertIn("Error interno del servidor", body)
        self.assertIn("Internal server error", body)
        self.assertIn("contacto@javierhenao.com", body)
