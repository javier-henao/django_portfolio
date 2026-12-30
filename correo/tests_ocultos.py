"""Pruebas de ocultar correos de Papelera y borradores sin eliminarlos."""

from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from .models import AdjuntoBorrador, Auditoria, BorradorCorreo, CorreoOculto
from .tests_mail import PanelMailBase


class CorreoOcultoPapeleraTests(PanelMailBase):
    def setUp(self):
        super().setUp()
        for thread in self.fake.threads:
            thread["folder"] = "trash"
            thread["read"] = True

    def _menu(self, response):
        return {item["clave"]: item["count"] for item in response.context["carpetas_menu"]}

    def test_ocultar_en_papelera_no_borra_y_admin_puede_reactivar(self):
        page = self.client.get("/panel/correo/?carpeta=trash")
        self.assertContains(page, "Consulta de proyecto")
        self.assertContains(page, "Ocultar")
        self.assertContains(page, 'action="/panel/correo/papelera/th-1/ocultar/"')
        self.assertEqual(self._menu(page)["trash"], 3)  # th-1 (2) + th-2 (1)

        response = self.client.post(
            "/panel/correo/papelera/th-1/ocultar/",
            {
                "asunto": "Consulta de proyecto",
                "remitente": "Ada Lovelace <ada@example.org>",
                "next": "/panel/correo/?carpeta=trash",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/panel/correo/?carpeta=trash")
        registro = CorreoOculto.objects.get(thread_id="th-1")
        self.assertTrue(registro.oculto)
        self.assertIsNotNone(registro.oculto_en)
        self.assertIsNone(registro.reactivado_en)
        self.assertEqual(registro.asunto, "Consulta de proyecto")
        # Sigue existiendo en Resend (no se llamó a ningún borrado)
        self.assertTrue(
            any(t["id"] == "th-1" and t["folder"] == "trash" for t in self.fake.threads)
        )
        self.assertFalse(any(c[0] == "delete_thread" for c in self.fake.calls))
        self.assertTrue(
            Auditoria.objects.filter(
                accion="correo.papelera.ocultar", objeto_id="th-1", actor=self.admin
            ).exists()
        )

        page = self.client.get("/panel/correo/?carpeta=trash")
        self.assertNotContains(page, "Consulta de proyecto")
        self.assertContains(page, "Sin asunto")
        self.assertContains(page, "1 correo oculto en la papelera")
        self.assertContains(page, "reactívalos desde el admin")
        self.assertContains(page, "/admin/correo/correooculto/")
        self.assertEqual(self._menu(page)["trash"], 1)

        # El hilo oculto no se puede abrir directamente desde el panel.
        redirect = self.client.get("/panel/correo/hilo/th-1/")
        self.assertEqual(redirect.status_code, 302)
        self.assertEqual(redirect["Location"], "/panel/correo/?carpeta=trash")

        # Reactivar desde la acción del admin
        changelist = reverse("admin:correo_correooculto_changelist")
        self.assertEqual(self.client.get(changelist).status_code, 200)
        response = self.client.post(
            changelist,
            {"action": "reactivar_seleccionados", "_selected_action": [str(registro.pk)]},
        )
        self.assertEqual(response.status_code, 302)
        registro.refresh_from_db()
        self.assertFalse(registro.oculto)
        self.assertIsNone(registro.oculto_en)
        self.assertIsNotNone(registro.reactivado_en)
        self.assertTrue(
            Auditoria.objects.filter(
                accion="correo.papelera.reactivar", actor=self.admin
            ).exists()
        )
        page = self.client.get("/panel/correo/?carpeta=trash")
        self.assertContains(page, "Consulta de proyecto")
        self.assertEqual(self._menu(page)["trash"], 3)
        self.assertEqual(self.client.get("/panel/correo/hilo/th-1/").status_code, 200)

        # Volver a ocultarlo desde la acción del admin
        response = self.client.post(
            changelist,
            {"action": "ocultar_seleccionados", "_selected_action": [str(registro.pk)]},
        )
        self.assertEqual(response.status_code, 302)
        registro.refresh_from_db()
        self.assertTrue(registro.oculto)
        self.assertIsNone(registro.reactivado_en)
        self.assertNotContains(self.client.get("/panel/correo/?carpeta=trash"), "Consulta de proyecto")

    def test_hilo_en_papelera_muestra_boton_ocultar(self):
        page = self.client.get("/panel/correo/hilo/th-1/")
        self.assertContains(page, "Ocultar de la papelera")
        self.assertContains(page, 'action="/panel/correo/papelera/th-1/ocultar/"')
        # Un hilo en Recibidos no muestra la acción de ocultar en papelera.
        self.fake.threads[0]["folder"] = "inbox"
        page = self.client.get("/panel/correo/hilo/th-1/")
        self.assertNotContains(page, "Ocultar de la papelera")

    def test_ocultar_es_idempotente_y_no_duplica_auditoria(self):
        url = "/panel/correo/papelera/th-1/ocultar/"
        self.client.post(url, {"asunto": "Consulta", "remitente": "Ada"})
        self.client.post(url, {"asunto": "Consulta", "remitente": "Ada"})
        self.assertEqual(CorreoOculto.objects.filter(thread_id="th-1").count(), 1)
        self.assertEqual(
            Auditoria.objects.filter(
                accion="correo.papelera.ocultar", objeto_id="th-1"
            ).count(),
            1,
        )

    def test_modelo_correo_oculto_actualiza_fechas_al_guardar(self):
        registro = CorreoOculto.objects.create(thread_id="th-x", asunto="X")
        self.assertTrue(registro.oculto)
        self.assertIsNotNone(registro.oculto_en)
        self.assertIsNone(registro.reactivado_en)
        registro.oculto = False
        registro.save()
        registro.refresh_from_db()
        self.assertIsNone(registro.oculto_en)
        self.assertIsNotNone(registro.reactivado_en)


class BorradoresOcultosTests(PanelMailBase):
    def _crear_borrador_con_adjunto(self):
        upload = SimpleUploadedFile("oculto.txt", b"contenido", content_type="text/plain")
        payload = self.client.post(
            "/panel/correo/redactar/",
            {
                "accion": "borrador",
                "to": "ada@example.org",
                "subject": "Borrador ocultable",
                "html": "<p>Hola</p>",
                "archivos": upload,
            },
            HTTP_X_REQUESTED_WITH="fetch",
        ).json()
        borrador = BorradorCorreo.objects.get(pk=int(payload["draft_id"]))
        adjunto = borrador.adjuntos.get()
        return borrador, adjunto, Path(self.tmp.name) / adjunto.ruta

    def _menu(self, response):
        return {item["clave"]: item["count"] for item in response.context["carpetas_menu"]}

    def test_ocultar_borrador_conserva_archivos_y_admin_lo_reactiva(self):
        borrador, adjunto, ruta = self._crear_borrador_con_adjunto()
        self.assertTrue(ruta.is_file())
        page = self.client.get("/panel/correo/?carpeta=borradores")
        self.assertContains(page, "Borrador ocultable")
        self.assertContains(page, "Ocultar")
        self.assertContains(page, f'action="/panel/correo/borrador/{borrador.pk}/ocultar/"')
        self.assertEqual(self._menu(page)["borradores"], 1)

        response = self.client.post(
            f"/panel/correo/borrador/{borrador.pk}/ocultar/",
            {"next": "/panel/correo/?carpeta=borradores"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/panel/correo/?carpeta=borradores")
        borrador.refresh_from_db()
        self.assertTrue(borrador.oculto)
        self.assertIsNotNone(borrador.oculto_en)
        # No se borró nada: ni el borrador, ni su adjunto, ni el archivo
        self.assertTrue(ruta.is_file())
        self.assertTrue(AdjuntoBorrador.objects.filter(pk=adjunto.pk).exists())
        self.assertTrue(
            Auditoria.objects.filter(
                accion="correo.borrador.ocultar",
                objeto_id=str(borrador.pk),
                actor=self.admin,
            ).exists()
        )

        page = self.client.get("/panel/correo/?carpeta=borradores")
        self.assertNotContains(page, "Borrador ocultable")
        self.assertContains(page, "No hay borradores guardados")
        self.assertContains(page, "1 borrador oculto")
        self.assertContains(page, "reactívalos desde el admin")
        self.assertContains(page, "/admin/correo/borradorcorreo/")
        self.assertEqual(self._menu(page)["borradores"], 0)
        self.assertEqual(page.context["panel_borradores_count"], 0)

        # No se puede reanudar, autoguardar ni descartar desde el panel.
        resume = self.client.get(f"/panel/correo/redactar/?borrador={borrador.pk}")
        self.assertEqual(resume.status_code, 302)
        self.assertEqual(resume["Location"], "/panel/correo/?carpeta=borradores")
        autosave = self.client.post(
            "/panel/correo/redactar/",
            {
                "accion": "borrador",
                "draft_id": str(borrador.pk),
                "to": "otra@example.org",
                "html": "<p>Cambio</p>",
            },
            HTTP_X_REQUESTED_WITH="fetch",
        )
        self.assertEqual(autosave.status_code, 400)
        self.assertIn("oculto", autosave.json()["error"])
        self.client.post(f"/panel/correo/borrador/{borrador.pk}/descartar/")
        self.assertTrue(BorradorCorreo.objects.filter(pk=borrador.pk, oculto=True).exists())
        self.assertTrue(ruta.is_file())

        # Reactivar desde la acción del admin
        changelist = reverse("admin:correo_borradorcorreo_changelist")
        self.assertEqual(self.client.get(changelist).status_code, 200)
        response = self.client.post(
            changelist,
            {"action": "reactivar_seleccionados", "_selected_action": [str(borrador.pk)]},
        )
        self.assertEqual(response.status_code, 302)
        borrador.refresh_from_db()
        self.assertFalse(borrador.oculto)
        self.assertIsNone(borrador.oculto_en)
        self.assertTrue(ruta.is_file())
        self.assertTrue(
            Auditoria.objects.filter(
                accion="correo.borrador.reactivar",
                objeto_id=str(borrador.pk),
                actor=self.admin,
            ).exists()
        )
        page = self.client.get("/panel/correo/?carpeta=borradores")
        self.assertContains(page, "Borrador ocultable")
        self.assertEqual(self._menu(page)["borradores"], 1)
        self.assertEqual(page.context["panel_borradores_count"], 1)
        resume = self.client.get(f"/panel/correo/redactar/?borrador={borrador.pk}")
        self.assertEqual(resume.status_code, 200)
        self.assertContains(resume, "Borrador ocultable")
        self.assertContains(resume, "oculto.txt")

        # Ocultar de nuevo desde el admin sin borrar archivos
        response = self.client.post(
            changelist,
            {"action": "ocultar_seleccionados", "_selected_action": [str(borrador.pk)]},
        )
        self.assertEqual(response.status_code, 302)
        borrador.refresh_from_db()
        self.assertTrue(borrador.oculto)
        self.assertTrue(ruta.is_file())

    def test_borrador_oculto_no_aparece_en_busqueda_ni_en_contador(self):
        borrador, _adjunto, _ruta = self._crear_borrador_con_adjunto()
        self.client.post(f"/panel/correo/borrador/{borrador.pk}/ocultar/")
        page = self.client.get("/panel/correo/?carpeta=borradores&q=ocultable")
        self.assertNotContains(page, "Borrador ocultable")
        self.assertEqual(self._menu(page)["borradores"], 0)
