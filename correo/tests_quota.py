from datetime import datetime, timedelta, timezone as dt_timezone
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from . import quota
from ._test_fakes import FakeResend
from .models import EventoCuota


class QuotaLocalTests(TestCase):
    def setUp(self):
        cache.clear()

    @override_settings(
        RESEND_INBOX_API_KEY="",
        RESEND_INBOX_ID="",
        RESEND_DAILY_LIMIT=100,
        RESEND_MONTHLY_LIMIT=3000,
    )
    def test_local_counter_daily_and_monthly(self):
        ahora = timezone.now()
        EventoCuota.objects.create(tipo="enviado", origen="formulario", cantidad=1, ocurrido=ahora)
        EventoCuota.objects.create(tipo="recibido", origen="resend", cantidad=1, ocurrido=ahora)
        EventoCuota.objects.create(tipo="enviado", origen="panel", cantidad=3, ocurrido=ahora)
        # Del mes pasado: solo cuenta al mensual si el mes actual no es el primero
        primero_mes = ahora.astimezone(dt_timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        mes_pasado = primero_mes - timedelta(days=2)
        EventoCuota.objects.create(tipo="enviado", origen="panel", cantidad=10, ocurrido=mes_pasado)

        data = quota.resumen()
        self.assertEqual(data["fuente"], "local")
        self.assertEqual(data["diaria"]["usado"], 5)
        self.assertEqual(data["diaria"]["enviados"], 4)
        self.assertEqual(data["diaria"]["recibidos"], 1)
        self.assertEqual(data["diaria"]["restante"], 95)
        self.assertEqual(data["diaria"]["porcentaje"], 5)
        self.assertEqual(data["diaria"]["reinicio"], "7:00 p. m.")
        self.assertEqual(data["estado"], "ok")
        self.assertEqual(data["mensual"]["usado"], 5)
        self.assertEqual(data["mensual"]["enviados"], 4)
        self.assertEqual(data["mensual"]["recibidos"], 1)
        self.assertIn("proyeccion", data["mensual"])
        self.assertIn("promedio", data["mensual"])

    @override_settings(
        RESEND_INBOX_API_KEY="",
        RESEND_INBOX_ID="",
        RESEND_DAILY_LIMIT=20,
        RESEND_MONTHLY_LIMIT=1000,
    )
    def test_states_aviso_critico_agotado(self):
        ahora = timezone.now()
        ev = EventoCuota.objects.create(tipo="enviado", origen="panel", cantidad=16, ocurrido=ahora)
        self.assertEqual(quota.resumen()["estado"], "aviso")
        ev.cantidad = 19
        ev.save()
        self.assertEqual(quota.resumen()["estado"], "critico")
        ev.cantidad = 20
        ev.save()
        self.assertEqual(quota.resumen()["estado"], "agotado")
        # El porcentaje se limita a 100 en la barra si se supera
        EventoCuota.objects.create(tipo="recibido", origen="resend", cantidad=5, ocurrido=ahora)
        data = quota.resumen()
        self.assertEqual(data["diaria"]["usado"], 25)
        self.assertEqual(data["diaria"]["porcentaje"], 100)
        self.assertEqual(data["diaria"]["restante"], 0)
        self.assertEqual(data["estado"], "agotado")

    def test_registrar_evento_idempotente_con_externo_id(self):
        a = quota.registrar_evento("recibido", origen="resend", externo_id="resend:evt-1")
        b = quota.registrar_evento("recibido", origen="resend", externo_id="resend:evt-1")
        self.assertEqual(a.pk, b.pk)
        self.assertEqual(EventoCuota.objects.count(), 1)
        quota.registrar_evento("enviado", origen="formulario")
        quota.registrar_evento("enviado", origen="formulario")
        self.assertEqual(EventoCuota.objects.count(), 3)


class QuotaResendTests(TestCase):
    def setUp(self):
        cache.clear()
        self.fake = FakeResend()

    @override_settings(
        RESEND_INBOX_API_KEY="re_key",
        RESEND_INBOX_ID="inbox-1",
        RESEND_DAILY_LIMIT=100,
        RESEND_MONTHLY_LIMIT=3000,
    )
    def test_metrics_use_explicit_utc_datetime_ranges(self):
        calls = []

        class RecordingMetrics:
            def metrics(self, **kwargs):
                calls.append(kwargs)
                return {"totals": {"sent": 1, "received": 0}}

        fixed_now = datetime(2026, 12, 30, 0, 22, tzinfo=dt_timezone.utc)
        with patch("correo.resend_client.client", return_value=RecordingMetrics()):
            data = quota.resumen(now=fixed_now, use_cache=False)
        self.assertEqual(len(calls), 2)
        daily, monthly = calls
        self.assertEqual(daily["start_date"], "2026-12-30T00:00:00Z")
        self.assertEqual(daily["end_date"], "2026-12-30T00:22:00Z")
        self.assertEqual(monthly["start_date"], "2026-12-01T00:00:00Z")
        self.assertEqual(monthly["end_date"], "2026-12-30T00:22:00Z")
        self.assertEqual(data["fuente"], "resend")
        self.assertEqual(data["diaria"]["usado"], 1)
        self.assertEqual(data["mensual"]["usado"], 1)

    @override_settings(
        RESEND_INBOX_API_KEY="re_key",
        RESEND_INBOX_ID="inbox-1",
        RESEND_DAILY_LIMIT=100,
        RESEND_MONTHLY_LIMIT=3000,
    )
    def test_refresh_stores_fresh_value_in_cache(self):
        class MutableMetrics:
            def __init__(self):
                self.sent = 1
                self.calls = 0

            def metrics(self, **kwargs):
                self.calls += 1
                return {"totals": {"sent": self.sent, "received": 0}}

        fake = MutableMetrics()
        fixed_now = datetime(2026, 12, 30, 0, 22, tzinfo=dt_timezone.utc)
        with patch("correo.resend_client.client", return_value=fake):
            first = quota.resumen(now=fixed_now)
            self.assertEqual(first["diaria"]["usado"], 1)
            self.assertEqual(fake.calls, 2)
            # El usuario pulsa Actualizar (use_cache=False): valor nuevo
            fake.sent = 3
            refreshed = quota.resumen(now=fixed_now, use_cache=False)
            self.assertEqual(refreshed["diaria"]["usado"], 3)
            self.assertEqual(fake.calls, 4)
            # La siguiente carga debe usar la caché recién actualizada
            after = quota.resumen(now=fixed_now)
            self.assertEqual(after["diaria"]["usado"], 3)
            self.assertEqual(after["mensual"]["usado"], 3)
            self.assertEqual(fake.calls, 4)

    @override_settings(
        RESEND_INBOX_API_KEY="re_key",
        RESEND_INBOX_ID="inbox-1",
        RESEND_DAILY_LIMIT=100,
        RESEND_MONTHLY_LIMIT=3000,
    )
    def test_uses_resend_metrics_and_caches(self):
        with patch("correo.resend_client.client", return_value=self.fake):
            data = quota.resumen()
        self.assertEqual(data["fuente"], "resend")
        self.assertEqual(data["diaria"]["usado"], 8)
        self.assertEqual(data["mensual"]["usado"], 8)
        self.assertEqual(data["diaria"]["restante"], 92)
        self.assertIn("Métricas de Resend", data["nota"])
        # Segunda llamada: caché (no vuelve a pedir métricas)
        with patch("correo.resend_client.client", side_effect=AssertionError("no debería llamar")):
            cached = quota.resumen()
        self.assertEqual(cached["diaria"]["usado"], 8)

    @override_settings(
        RESEND_INBOX_API_KEY="re_key",
        RESEND_INBOX_ID="inbox-1",
        RESEND_DAILY_LIMIT=100,
        RESEND_MONTHLY_LIMIT=3000,
    )
    def test_falls_back_to_local_on_api_error(self):
        from .resend_client import ResendError

        EventoCuota.objects.create(tipo="enviado", origen="formulario", cantidad=2)
        class Broken:
            def metrics(self, **kwargs):
                raise ResendError("Resend caído", status=503)

        with patch("correo.resend_client.client", return_value=Broken()):
            data = quota.resumen(use_cache=False)
        self.assertEqual(data["fuente"], "local")
        self.assertEqual(data["diaria"]["usado"], 2)
        self.assertIn("Resend caído", data["error"])
        self.assertIn("contador local", data["nota"])
