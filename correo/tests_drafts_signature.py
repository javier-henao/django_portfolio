import base64
from pathlib import Path
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from ._test_fakes import fake_unconfigured
from .models import AdjuntoBorrador, BorradorCorreo, FirmaCorreo
from .tests_mail import PanelMailBase


class DraftsTests(PanelMailBase):
    def _autosave(self, url="/panel/correo/redactar/", **data):
        payload = {"accion": "borrador", "html": "", "text": ""}
        payload.update(data)
        return self.client.post(url, payload, HTTP_X_REQUESTED_WITH="fetch")

    def test_partial_autosave_and_resume(self):
        response = self._autosave(
            to="mal@",
            subject="Solo asunto",
            html="<p>Texto del borrador</p>",
            text="Texto del borrador",
            cv_en="1",
            solicitar_lectura="1",
            incluir_firma="1",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["draft_id"].isdigit())
        borrador = BorradorCorreo.objects.get(pk=int(data["draft_id"]))
        self.assertEqual(borrador.to_texto, "mal@")
        self.assertEqual(borrador.asunto, "Solo asunto")
        self.assertTrue(borrador.cv_en)
        self.assertTrue(borrador.solicitar_lectura)
        self.assertTrue(borrador.incluir_firma)
        self.assertEqual(len(self.fake.sent), 0)

        response = self.client.get(f"/panel/correo/redactar/?borrador={borrador.pk}")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="mal@"')
        self.assertContains(response, 'value="Solo asunto"')
        self.assertContains(response, 'value="&lt;p&gt;Texto del borrador&lt;/p&gt;"')
        self.assertContains(response, 'name="cv_en" value="1" checked')
        self.assertContains(response, 'name="solicitar_lectura" value="1" checked')

    def test_autosave_updates_same_local_draft(self):
        first = self._autosave(to="ada@example.org", subject="Uno", html="<p>Hola</p>").json()
        second = self._autosave(
            draft_id=first["draft_id"], to="ada@example.org", subject="Dos", html="<p>Adiós</p>"
        ).json()
        self.assertEqual(first["draft_id"], second["draft_id"])
        self.assertEqual(BorradorCorreo.objects.count(), 1)
        borrador = BorradorCorreo.objects.get()
        self.assertEqual(borrador.asunto, "Dos")
        self.assertIn("Adiós", borrador.html)
        self.assertEqual(len([c for c in self.fake.calls if c[0] == "create_draft"]), 0)

    def test_uploaded_attachment_persists_remove_and_send_cleans_draft(self):
        upload = SimpleUploadedFile("nota.txt", b"hola", content_type="text/plain")
        response = self._autosave(
            to="ada@example.org",
            subject="Con adjunto",
            html="<p>Hola</p>",
            archivos=upload,
        )
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertEqual([a["nombre"] for a in data["adjuntos"]], ["nota.txt"])
        borrador = BorradorCorreo.objects.get(pk=int(data["draft_id"]))
        adj = AdjuntoBorrador.objects.get(borrador=borrador)
        ruta = Path(self.tmp.name) / adj.ruta
        self.assertTrue(ruta.is_file())

        # Un guardado posterior sin archivos conserva el adjunto
        second = self._autosave(
            draft_id=str(borrador.pk), to="ada@example.org", subject="Con adjunto", html="<p>Hola 2</p>"
        ).json()
        self.assertEqual([a["nombre"] for a in second["adjuntos"]], ["nota.txt"])
        self.assertEqual(borrador.adjuntos.count(), 1)

        # La vista de reanudación lo muestra con casilla para quitar
        resume = self.client.get(f"/panel/correo/redactar/?borrador={borrador.pk}")
        self.assertContains(resume, "nota.txt")
        self.assertContains(resume, f'name="quitar_adjuntos" value="{adj.pk}"')

        # Quitar adjunto lo elimina del borrador y del disco
        third = self._autosave(
            draft_id=str(borrador.pk),
            to="ada@example.org",
            subject="Con adjunto",
            html="<p>Hola 3</p>",
            quitar_adjuntos=str(adj.pk),
        ).json()
        self.assertEqual(third["adjuntos"], [])
        self.assertFalse(ruta.exists())
        self.assertEqual(borrador.adjuntos.count(), 0)

        # Nuevo adjunto en el borrador y envío con CV + firma
        otro = SimpleUploadedFile("dato.csv", b"a,b\n1,2\n", content_type="text/csv")
        self._autosave(
            draft_id=str(borrador.pk),
            to="ada@example.org",
            subject="Envío final",
            html="<p>Hola final</p>",
            archivos=otro,
        )
        adj2 = borrador.adjuntos.get(nombre="dato.csv")
        ruta2 = Path(self.tmp.name) / adj2.ruta
        self.assertTrue(ruta2.is_file())
        response = self.client.post(
            "/panel/correo/redactar/",
            {
                "accion": "enviar",
                "draft_id": str(borrador.pk),
                "to": "ada@example.org",
                "subject": "Envío final",
                "html": "<p>Hola final</p>",
                "cv_es": "1",
                "incluir_firma": "1",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(self.fake.sent), 1)
        draft = self.fake.sent[0][1]
        nombres = [a["filename"] for a in draft["attachments"]]
        self.assertEqual(nombres, ["dato.csv", "Javier_Henao_CV_Docencia.pdf"])
        self.assertEqual(base64.b64decode(draft["attachments"][0]["content"]), b"a,b\n1,2\n")
        self.assertIn("©", draft["html"])
        self.assertIn("Javier Henao", draft["html"])
        self.assertFalse(BorradorCorreo.objects.exists())
        self.assertFalse(ruta2.exists())

    def test_discard_draft_deletes_files(self):
        upload = SimpleUploadedFile("borrame.txt", b"x", content_type="text/plain")
        data = self._autosave(to="ada@example.org", subject="Borrar", html="<p>x</p>", archivos=upload).json()
        borrador = BorradorCorreo.objects.get(pk=int(data["draft_id"]))
        ruta = Path(self.tmp.name) / borrador.adjuntos.get().ruta
        self.assertTrue(ruta.is_file())
        response = self.client.post(
            f"/panel/correo/borrador/{borrador.pk}/descartar/",
            {"next": "/panel/correo/?carpeta=borradores"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/panel/correo/?carpeta=borradores")
        self.assertFalse(BorradorCorreo.objects.exists())
        self.assertFalse(ruta.exists())

    def test_drafts_folder_lists_drafts_even_without_resend(self):
        borrador = BorradorCorreo.objects.create(
            modo="nuevo", to_texto="ada@example.org", asunto="Borrador visible", html="<p>Hola</p>"
        )
        with override_settings(RESEND_INBOX_API_KEY="", RESEND_INBOX_ID=""), patch(
            "correo.resend_client.client", return_value=fake_unconfigured()
        ):
            response = self.client.get("/panel/correo/?carpeta=borradores")
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Borrador visible")
            self.assertContains(response, "Continuar editando")
            self.assertContains(response, "Borradores")
            pending = self.client.get("/panel/correo/")
            self.assertContains(pending, "Falta conectar Resend Inboxes")
        self.assertEqual(borrador.pk, BorradorCorreo.objects.get().pk)

    def test_forward_draft_redirects_to_reply_route_and_resumes(self):
        data = self._autosave(
            url="/panel/correo/reenviar/th-1/em-1/",
            to="nuevo@example.org",
            subject="Fw: Consulta",
            html="<p>Nota de reenvío</p>",
        ).json()
        borrador = BorradorCorreo.objects.get(pk=int(data["draft_id"]))
        self.assertEqual(borrador.modo, "reenviar")
        self.assertEqual(borrador.thread_id, "th-1")
        self.assertEqual(borrador.email_id, "em-1")
        # Desde /redactar/ redirige a la ruta de reenvío con el borrador
        response = self.client.get(f"/panel/correo/redactar/?borrador={borrador.pk}")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response["Location"],
            f"/panel/correo/reenviar/th-1/em-1/?borrador={borrador.pk}",
        )
        resume = self.client.get(response["Location"])
        self.assertEqual(resume.status_code, 200)
        self.assertContains(resume, 'value="nuevo@example.org"')
        self.assertContains(resume, 'value="Fw: Consulta"')
        self.assertContains(resume, "Se reenviarán también los adjuntos originales")


class SignatureTests(PanelMailBase):
    def test_default_signature_rendered_in_composer(self):
        FirmaCorreo.objects.all().delete()
        firma = FirmaCorreo.load()
        self.assertIn("Javier Henao", firma.linea1)
        self.assertIn("javierhenao.com", [e["texto"] for e in firma.enlaces])
        html_sig = firma.render_html()
        self.assertIn('align="center"', html_sig)
        self.assertIn("icono-linkedin", html_sig)
        self.assertIn("https://javierhenao.com/static/correo/firma/", html_sig)
        self.assertIn("mailto:contacto@javierhenao.com", html_sig)
        texto = firma.render_text()
        self.assertIn("Javier Henao", texto)
        self.assertIn("GitHub", texto)

        response = self.client.get("/panel/correo/redactar/")
        self.assertContains(response, "Incluir firma al final del correo")
        self.assertContains(response, "Editar firma")
        self.assertContains(response, "data-signature-dialog")
        self.assertContains(response, "data-signature-html")
        self.assertContains(response, "icono-linkedin")

    def test_send_includes_signature_when_checked_and_omits_when_unchecked(self):
        self.client.post(
            "/panel/correo/redactar/",
            {
                "to": "ada@example.org",
                "subject": "Con firma",
                "html": "<p>Hola</p>",
                "incluir_firma": "1",
                "accion": "enviar",
            },
        )
        draft = self.fake.sent[0][1]
        self.assertIn("©", draft["html"])
        self.assertIn("Javier Henao", draft["html"])
        self.assertIn('role="presentation"', draft["html"])
        self.assertIn("mailto:contacto@javierhenao.com", draft["html"])
        self.assertIn("-- \n", draft["text"])
        self.assertIn("GitHub:", draft["text"])

        self.client.post(
            "/panel/correo/redactar/",
            {
                "to": "ada@example.org",
                "subject": "Sin firma",
                "html": "<p>Hola</p>",
                "accion": "enviar",
            },
        )
        draft2 = self.fake.sent[1][1]
        self.assertNotIn("©", draft2["html"])
        self.assertNotIn("-- \n", draft2["text"])

    def test_edit_signature_preview_validation_and_save(self):
        payload = {
            "linea1": "© 2026 Javier Henao · Prueba",
            "linea2": "El Cerrito, Valle del Cauca",
            "enlace1_texto": "Web",
            "enlace1_url": "https://javierhenao.com",
            "enlace2_texto": "GitHub",
            "enlace2_url": "https://github.com/javier-henao",
            "enlace3_texto": "",
            "enlace3_url": "",
            "enlace4_texto": "",
            "enlace4_url": "",
            "icono_linkedin": "1",
            "icono_github": "1",
            "icono_web": "1",
        }
        # Vista previa: no guarda
        preview = self.client.post(
            "/panel/correo/firma/", {**payload, "accion": "preview"}, HTTP_X_REQUESTED_WITH="fetch"
        )
        self.assertEqual(preview.status_code, 200)
        self.assertTrue(preview.json()["ok"])
        self.assertIn("© 2026 Javier Henao · Prueba", preview.json()["html"])
        self.assertIn("https://github.com/javier-henao", preview.json()["html"])
        self.assertFalse(preview.json()["guardado"])
        self.assertEqual(FirmaCorreo.objects.count(), 0)

        # Guardar
        saved = self.client.post(
            "/panel/correo/firma/", {**payload, "accion": "guardar"}, HTTP_X_REQUESTED_WITH="fetch"
        )
        self.assertEqual(saved.status_code, 200)
        self.assertTrue(saved.json()["guardado"])
        firma = FirmaCorreo.objects.get()
        self.assertEqual(firma.linea1, "© 2026 Javier Henao · Prueba")
        self.assertEqual(len(firma.enlaces_validos()), 2)
        self.assertFalse(firma.icono_email)

        # URL inválida rechazada
        bad = self.client.post(
            "/panel/correo/firma/",
            {**payload, "enlace2_url": "javascript:alert(1)", "accion": "guardar"},
            HTTP_X_REQUESTED_WITH="fetch",
        )
        self.assertEqual(bad.status_code, 400)
        self.assertFalse(bad.json()["ok"])
        firma.refresh_from_db()
        self.assertEqual(firma.enlaces_validos()[1]["url"], "https://github.com/javier-henao")

        # El compositor muestra la firma guardada
        composer = self.client.get("/panel/correo/redactar/")
        self.assertContains(composer, "© 2026 Javier Henao · Prueba")

    def test_signature_rendered_after_sanitized_body(self):
        FirmaCorreo.objects.create(
            pk=1,
            linea1="© 2026 Javier Henao",
            linea2="El Cerrito",
            enlaces=[{"texto": "Web", "url": "https://javierhenao.com"}],
            icono_linkedin=False,
            icono_github=False,
            icono_web=True,
            icono_email=False,
        )
        self.client.post(
            "/panel/correo/redactar/",
            {
                "to": "ada@example.org",
                "subject": "Prueba",
                "html": "<p>Hola</p><script>alert(1)</script>",
                "incluir_firma": "1",
                "accion": "enviar",
            },
        )
        html = self.fake.sent[0][1]["html"]
        self.assertNotIn("<script", html)
        self.assertIn("Hola", html)
        self.assertIn("© 2026 Javier Henao", html)
        self.assertIn("icono-web", html)
        self.assertNotIn("icono-linkedin", html)
        # El cuerpo saneado va antes que la firma
        self.assertLess(html.index("Hola"), html.index("© 2026 Javier Henao"))
