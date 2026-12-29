from datetime import date, datetime, timedelta
from datetime import timezone as dt_timezone

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import Contacto, EventoCalendario, Tarea

User = get_user_model()


@override_settings(RESEND_INBOX_API_KEY="", RESEND_INBOX_ID="")
class AgendaBase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("root", "root@example.com", "Clave-Muy-Segura-123")
        self.client.force_login(self.admin)


class ContactsTests(AgendaBase):
    def test_create_edit_search_and_delete_contact(self):
        response = self.client.post(
            "/panel/contactos/nuevo/",
            {
                "nombre": "Ada Lovelace",
                "email": "ada@example.org",
                "telefono": "+57 300 000 0000",
                "organizacion": "Analytical Engines",
                "etiquetas": "clientes, amigos",
                "notas": "Primera programadora.",
                "favorito": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        contacto = Contacto.objects.get()
        self.assertEqual(contacto.nombre, "Ada Lovelace")
        self.assertTrue(contacto.favorito)
        detail = self.client.get(f"/panel/contactos/{contacto.pk}/")
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Ada Lovelace")
        self.assertContains(detail, "Escribir correo")
        self.assertEqual(self.client.get("/panel/contactos/?q=Analytical").status_code, 200)
        self.assertContains(self.client.get("/panel/contactos/?q=Analytical"), "Ada Lovelace")
        self.assertNotContains(self.client.get("/panel/contactos/?q=Nadie"), "Ada Lovelace")

        # Editar
        response = self.client.post(
            f"/panel/contactos/{contacto.pk}/",
            {
                "nombre": "Ada Byron",
                "email": "ada@example.org",
                "telefono": "",
                "organizacion": "Analytical Engines",
                "etiquetas": "",
                "notas": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        contacto.refresh_from_db()
        self.assertEqual(contacto.nombre, "Ada Byron")
        self.assertFalse(contacto.favorito)

        # Eliminar
        response = self.client.post(f"/panel/contactos/{contacto.pk}/eliminar/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Contacto.objects.count(), 0)

    def test_save_sender_as_contact_idempotent_and_next(self):
        response = self.client.post(
            "/panel/contactos/guardar-remitente/",
            {"remitente": "Ada Lovelace <ada@example.org>", "next": "/panel/correo/hilo/th-1/"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/panel/correo/hilo/th-1/")
        contacto = Contacto.objects.get()
        self.assertEqual(contacto.nombre, "Ada Lovelace")
        self.assertEqual(contacto.email, "ada@example.org")
        # Segundo intento no duplica
        self.client.post("/panel/contactos/guardar-remitente/", {"remitente": "Ada <ADA@example.org>"})
        self.assertEqual(Contacto.objects.count(), 1)
        # Next externo no se respeta
        response = self.client.post(
            "/panel/contactos/guardar-remitente/",
            {"remitente": "otro@example.org", "next": "https://evil.example/"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/panel/"))

    def test_invalid_contact_email(self):
        response = self.client.post(
            "/panel/contactos/nuevo/",
            {"nombre": "Malo", "email": "no-es-correo"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Contacto.objects.count(), 0)
        self.assertContains(response, "dirección de correo electrónico válida")


class TasksTests(AgendaBase):
    def test_create_from_thread_prefills_contact(self):
        contacto = Contacto.objects.create(nombre="Ada", email="ada@example.org")
        response = self.client.get(
            "/panel/tareas/nueva/?hilo_id=th-1&hilo_asunto=Consulta&titulo=Responder&contacto=ada@example.org"
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Responder")
        self.assertContains(response, "Consulta")
        response = self.client.post(
            "/panel/tareas/nueva/",
            {
                "titulo": "Responder a Ada",
                "notas": "Enviar propuesta",
                "vence": timezone.localdate().isoformat(),
                "prioridad": "alta",
                "contacto": contacto.pk,
                "hilo_id": "th-1",
                "hilo_asunto": "Consulta",
            },
        )
        self.assertEqual(response.status_code, 302)
        tarea = Tarea.objects.get()
        self.assertEqual(tarea.titulo, "Responder a Ada")
        self.assertEqual(tarea.contacto, contacto)
        self.assertEqual(tarea.hilo_id, "th-1")
        self.assertEqual(tarea.prioridad, "alta")
        self.assertEqual(tarea.vence, timezone.localdate())

    def test_filters_toggle_and_delete(self):
        hoy = timezone.localdate()
        pendiente = Tarea.objects.create(titulo="Futura XYZ", vence=hoy + timedelta(days=2))
        vencida = Tarea.objects.create(titulo="Vencida XYZ", vence=hoy - timedelta(days=1))
        de_hoy = Tarea.objects.create(titulo="Hoy XYZ", vence=hoy)
        completada = Tarea.objects.create(titulo="Hecha XYZ", completada=True)
        self.assertIsNotNone(completada.completada_en)

        self.assertContains(self.client.get("/panel/tareas/?filtro=pendientes"), "Futura XYZ")
        self.assertContains(self.client.get("/panel/tareas/?filtro=vencidas"), "Vencida XYZ")
        self.assertNotContains(self.client.get("/panel/tareas/?filtro=vencidas"), "Futura XYZ")
        self.assertContains(self.client.get("/panel/tareas/?filtro=hoy"), "Hoy XYZ")
        self.assertContains(self.client.get("/panel/tareas/?filtro=completadas"), "Hecha XYZ")
        self.assertNotContains(self.client.get("/panel/tareas/?filtro=completadas"), "Hoy XYZ")

        response = self.client.post(
            f"/panel/tareas/{pendiente.pk}/alternar/", {"next": "/panel/tareas/?filtro=pendientes"}
        )
        self.assertEqual(response.status_code, 302)
        pendiente.refresh_from_db()
        self.assertTrue(pendiente.completada)
        self.assertIsNotNone(pendiente.completada_en)
        self.client.post(f"/panel/tareas/{pendiente.pk}/alternar/")
        pendiente.refresh_from_db()
        self.assertFalse(pendiente.completada)
        self.assertIsNone(pendiente.completada_en)

        response = self.client.post(f"/panel/tareas/{vencida.pk}/eliminar/")
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Tarea.objects.filter(pk=vencida.pk).exists())

    def test_edit_task(self):
        tarea = Tarea.objects.create(titulo="Original")
        response = self.client.post(
            f"/panel/tareas/{tarea.pk}/editar/",
            {"titulo": "Editada", "prioridad": "baja", "vence": "", "notas": ""},
        )
        self.assertEqual(response.status_code, 302)
        tarea.refresh_from_db()
        self.assertEqual(tarea.titulo, "Editada")
        self.assertEqual(tarea.prioridad, "baja")


class CalendarTests(AgendaBase):
    def test_create_event_timezone_and_month_view(self):
        response = self.client.post(
            "/panel/calendario/nuevo/",
            {
                "titulo": "Reunión con Ada",
                "descripcion": "Revisar propuesta",
                "ubicacion": "Videollamada",
                "inicio": "2026-12-30T09:00",
                "fin": "2026-12-30T10:30",
                "contacto": "",
                "hilo_id": "",
                "hilo_asunto": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("anio=2026", response["Location"])
        self.assertIn("mes=12", response["Location"])
        ev = EventoCalendario.objects.get()
        self.assertEqual(ev.titulo, "Reunión con Ada")
        # 09:00 en America/Bogota (UTC-5) = 14:00 UTC
        self.assertEqual(ev.inicio.astimezone(dt_timezone.utc).hour, 14)
        self.assertEqual(ev.fin.astimezone(dt_timezone.utc).hour, 15)
        month = self.client.get("/panel/calendario/?anio=2026&mes=12")
        self.assertEqual(month.status_code, 200)
        self.assertContains(month, "Diciembre 2026")
        self.assertContains(month, "Reunión con Ada")
        self.assertContains(month, "Descargar .ics")

    def test_event_validation_fin_before_inicio(self):
        response = self.client.post(
            "/panel/calendario/nuevo/",
            {
                "titulo": "Malo",
                "inicio": "2026-12-30T10:00",
                "fin": "2026-12-30T09:00",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "El fin debe ser posterior al inicio")
        self.assertEqual(EventoCalendario.objects.count(), 0)

    def test_edit_export_ics_and_delete_event(self):
        inicio = timezone.make_aware(datetime(2026, 12, 31, 9, 0), timezone.get_current_timezone())
        ev = EventoCalendario.objects.create(
            titulo="Cierre de año",
            descripcion="Balance",
            ubicacion="Oficina",
            inicio=inicio,
            fin=inicio + timedelta(hours=1),
        )
        self.assertEqual(self.client.get(f"/panel/calendario/{ev.pk}/editar/").status_code, 200)
        response = self.client.post(
            f"/panel/calendario/{ev.pk}/editar/",
            {
                "titulo": "Cierre actualizado",
                "inicio": "2026-12-31T09:00",
                "fin": "2026-12-31T10:00",
                "descripcion": "Balance",
                "ubicacion": "Oficina",
            },
        )
        self.assertEqual(response.status_code, 302)
        ev.refresh_from_db()
        self.assertEqual(ev.titulo, "Cierre actualizado")

        ics = self.client.get(f"/panel/calendario/{ev.pk}/ics/")
        self.assertEqual(ics.status_code, 200)
        self.assertEqual(ics["Content-Type"], "text/calendar; charset=utf-8")
        self.assertIn("attachment", ics["Content-Disposition"])
        body = ics.content.decode()
        self.assertIn("BEGIN:VCALENDAR", body)
        self.assertIn("SUMMARY:Cierre actualizado", body)
        self.assertIn("DTSTART", body)

        response = self.client.post(f"/panel/calendario/{ev.pk}/eliminar/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(EventoCalendario.objects.count(), 0)

    def test_calendar_navigation_and_new_prefill(self):
        response = self.client.get("/panel/calendario/?anio=2026&mes=1")
        self.assertContains(response, "Enero 2026")
        self.assertContains(response, "anio=2025&amp;mes=12")
        response = self.client.get("/panel/calendario/nuevo/?titulo=Idea&inicio=2026-12-30T09:00&fin=2026-12-30T10:00")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Idea")
        self.assertContains(response, 'value="2026-12-30T09:00"')
