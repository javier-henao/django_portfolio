import shutil
import tempfile
from types import SimpleNamespace

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from .models import (
    LessonStep,
    Profile,
    TrainingResource,
    TrainingTopic,
    TrainingVideo,
    validate_training_file_size,
)


class LessonPageTests(TestCase):
    def setUp(self):
        self.media_dir = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media_dir)
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.addCleanup(shutil.rmtree, self.media_dir, ignore_errors=True)

        self.topic = TrainingTopic.objects.create(
            name="Programación", name_en="Programming"
        )
        self.video = TrainingVideo.objects.create(
            topic=self.topic,
            title="Primera clase de Python",
            title_en="First Python class",
            summary="Variables y tipos.",
            summary_en="Variables and types.",
            youtube_url="https://youtu.be/dQw4w9WgXcQ",
            duration="12:40",
            level=TrainingVideo.LEVEL_BEGINNER,
            estimated_minutes=15,
            prerequisites="Tener Python 3 instalado.",
            prerequisites_en="Have Python 3 installed.",
            practice_intro="Completa el programa para saludar y sumar.",
            practice_intro_en="Complete the program to greet and add.",
            success_criteria="Imprime el saludo.\nSuma los dos números.",
            success_criteria_en="Prints the greeting.\nAdds the two numbers.",
            starter_code="nombre = 'Ada'\nprint('Hola', nombre)\n",
            starter_language=TrainingVideo.LANGUAGE_PYTHON,
            starter_filename="saludo.py",
        )
        self.step = LessonStep.objects.create(
            video=self.video,
            order=1,
            title="Escribe el saludo",
            title_en="Write the greeting",
            instruction="Abre saludo.py y escribe el print.",
            instruction_en="Open saludo.py and write the print.",
            code="print('Hola', nombre)",
            hint="Usa la función print.",
            hint_en="Use the print function.",
        )
        self.starter = TrainingResource.objects.create(
            video=self.video,
            order=1,
            kind=TrainingResource.KIND_STARTER,
            title="Archivo inicial",
            title_en="Starter file",
            description="Código para empezar.",
            description_en="Code to get started.",
            file=SimpleUploadedFile(
                "starter.zip", b"PK\x03\x04starter", content_type="application/zip"
            ),
        )
        self.solution = TrainingResource.objects.create(
            video=self.video,
            order=2,
            kind=TrainingResource.KIND_SOLUTION,
            title="Solución",
            title_en="Solution",
            description="Propuesta de solución.",
            description_en="Suggested solution.",
            file=SimpleUploadedFile(
                "solucion.py", b"print('Hola', 'Ada')\n", content_type="text/x-python"
            ),
        )

    def test_video_has_practice_property(self):
        self.assertTrue(self.video.has_practice)
        plain = TrainingVideo.objects.create(
            topic=self.topic,
            title="Solo video",
            youtube_url="https://youtu.be/aqz-KE-bpKQ",
        )
        self.assertFalse(plain.has_practice)

    def test_spanish_lesson_page_shows_video_practice_and_resources(self):
        response = self.client.get("/aprendamos/primera-clase-de-python/")
        body = response.content.decode()

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Primera clase de Python")
        self.assertContains(response, "Programación")
        self.assertContains(response, "12:40")
        self.assertContains(response, "15 minutos")
        self.assertContains(response, "Principiante")
        self.assertContains(response, "Tener Python 3 instalado.")
        self.assertContains(response, "data-lesson-video")
        self.assertContains(response, 'data-video-id="dQw4w9WgXcQ"')
        self.assertContains(response, "Práctica")
        self.assertContains(response, "Escribe el saludo")
        self.assertContains(response, "Abre saludo.py y escribe el print.")
        self.assertContains(response, "Ver pista")
        self.assertContains(response, "Criterios de éxito")
        self.assertContains(response, "<li>Imprime el saludo.</li>", html=True)
        self.assertContains(response, "Zona de práctica")
        self.assertContains(response, "data-practice")
        self.assertContains(response, 'data-filename="saludo.py"')
        self.assertContains(response, "data-practice-run")
        self.assertContains(response, "data-practice-download")
        self.assertContains(response, "print(&#x27;Hola&#x27;, nombre)")
        self.assertContains(response, "Archivos de la clase")
        self.assertContains(response, "Archivo inicial")
        self.assertContains(response, "Solución")
        self.assertContains(
            response,
            f'href="/aprendamos/primera-clase-de-python/archivos/{self.starter.pk}/"',
        )
        self.assertContains(response, f'archivos/{self.solution.pk}/')
        self.assertIn("/static/main.", body)

    def test_english_lesson_page_uses_english_content(self):
        response = self.client.get("/en/aprendamos/primera-clase-de-python/")
        body = response.content.decode()

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<title>First Python class · Let's learn | Javier Henao</title>")
        self.assertContains(response, "Programming")
        self.assertContains(response, "Beginner")
        self.assertContains(response, "Before you start")
        self.assertContains(response, "Have Python 3 installed.")
        self.assertContains(response, "Practice")
        self.assertContains(response, "Write the greeting")
        self.assertContains(response, "Open saludo.py and write the print.")
        self.assertContains(response, "Show hint")
        self.assertContains(response, "Success criteria")
        self.assertContains(response, "Practice area")
        self.assertContains(response, "Class files")
        self.assertContains(response, "Starter file")
        self.assertContains(response, "Solution")
        self.assertContains(response, "Download")
        self.assertEqual(body.count("Leer más"), 0)

    def test_unpublished_or_hidden_lesson_returns_404(self):
        self.video.is_published = False
        self.video.save()
        self.assertEqual(
            self.client.get("/aprendamos/primera-clase-de-python/").status_code,
            404,
        )
        self.video.is_published = True
        self.video.save()
        Profile.objects.update_or_create(pk=1, defaults={"show_training": False})
        self.assertEqual(
            self.client.get("/aprendamos/primera-clase-de-python/").status_code,
            404,
        )

    def test_catalog_cards_link_to_lesson_and_show_practice_badge(self):
        page = self.client.get("/aprendamos/")
        self.assertContains(page, "Práctica incluida")
        self.assertContains(page, "/aprendamos/primera-clase-de-python/")
        self.assertContains(
            page,
            'data-video-lesson="/aprendamos/primera-clase-de-python/"',
        )
        self.assertContains(page, "data-video-dialog-lesson")
        home = self.client.get("/")
        self.assertContains(home, 'href="/aprendamos/primera-clase-de-python/"')
        self.assertNotContains(home, "data-video-open=")

    def test_sitemap_lists_published_lessons(self):
        sitemap = self.client.get("/sitemap.xml")
        self.assertContains(
            sitemap,
            "<loc>http://testserver/aprendamos/primera-clase-de-python/</loc>",
        )
        self.assertContains(
            sitemap,
            "<loc>http://testserver/en/aprendamos/primera-clase-de-python/</loc>",
        )
        self.video.is_published = False
        self.video.save()
        hidden = self.client.get("/sitemap.xml")
        self.assertNotContains(hidden, "/aprendamos/primera-clase-de-python/")

    def test_resource_download_returns_file_as_attachment(self):
        response = self.client.get(
            f"/aprendamos/primera-clase-de-python/archivos/{self.starter.pk}/"
        )
        payload = b"".join(response.streaming_content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload, b"PK\x03\x04starter")
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertIn("starter.zip", response["Content-Disposition"])
        self.assertIn("no-store", response["Cache-Control"])

        english = self.client.get(
            f"/en/aprendamos/primera-clase-de-python/archivos/{self.solution.pk}/"
        )
        self.assertEqual(english.status_code, 200)
        self.assertIn("solucion.py", english["Content-Disposition"])

    def test_resource_download_respects_publication_and_hidden_section(self):
        self.video.is_published = False
        self.video.save()
        hidden = self.client.get(
            f"/aprendamos/primera-clase-de-python/archivos/{self.starter.pk}/"
        )
        self.assertEqual(hidden.status_code, 404)

        self.video.is_published = True
        self.video.save()
        Profile.objects.update_or_create(pk=1, defaults={"show_training": False})
        settings_hidden = self.client.get(
            f"/aprendamos/primera-clase-de-python/archivos/{self.starter.pk}/"
        )
        self.assertEqual(settings_hidden.status_code, 404)

    def test_resource_download_404_for_missing_file_or_wrong_video(self):
        self.starter.file.delete(save=False)
        self.assertEqual(
            self.client.get(
                f"/aprendamos/primera-clase-de-python/archivos/{self.starter.pk}/"
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                f"/aprendamos/otra-clase/archivos/{self.solution.pk}/"
            ).status_code,
            404,
        )

    def test_resource_file_validation(self):
        bad_ext = TrainingResource(
            video=self.video,
            title="Ejecutable",
            file=SimpleUploadedFile("script.exe", b"MZ"),
        )
        with self.assertRaises(ValidationError) as ctx:
            bad_ext.full_clean()
        self.assertIn("file", ctx.exception.message_dict)

        with self.assertRaises(ValidationError):
            validate_training_file_size(
                SimpleNamespace(size=26 * 1024 * 1024)
            )
        validate_training_file_size(SimpleNamespace(size=1024))

    def test_video_admin_shows_practice_fields_and_inlines(self):
        user = User.objects.create_superuser(
            "tester", "tester@example.com", "test-pass-123"
        )
        self.client.force_login(user)
        response = self.client.get(
            f"/admin/portfolio/trainingvideo/{self.video.pk}/change/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="level"')
        self.assertContains(response, 'name="estimated_minutes"')
        self.assertContains(response, 'name="practice_intro"')
        self.assertContains(response, 'name="success_criteria"')
        self.assertContains(response, 'name="starter_code"')
        self.assertContains(response, 'name="steps-0-title"')
        self.assertContains(response, 'name="resources-0-file"')
