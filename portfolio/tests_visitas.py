"""Pruebas de visitas públicas: middleware, panel privado y retención."""

from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from correo import visitas as visitas_panel
from portfolio.middleware import (
    generar_hash_visitante,
    geolocalizacion_desde_cabeceras,
)
from portfolio.models import VisitaPublica

User = get_user_model()


@override_settings(RESEND_INBOX_API_KEY="", RESEND_INBOX_ID="")
class VisitasBase(TestCase):
    def setUp(self):
        VisitaPublica.objects.all().delete()
        self.admin = User.objects.create_superuser(
            "root", "root@example.com", "Clave-Muy-Segura-123"
        )

    def _crear(self, *, cuando=None, pais="Colombia", codigo="CO", ciudad="Bogotá", hash_="h1", ruta="/"):
        return VisitaPublica.objects.create(
            visitado_en=cuando or timezone.now(),
            ruta=ruta,
            pais_codigo=codigo,
            pais_nombre=pais,
            ciudad=ciudad,
            visitante_hash=hash_,
        )


class RegistroVisitasMiddlewareTests(VisitasBase):
    def test_visita_publica_registra_pais_ciudad_ruta_y_hash_sin_ip(self):
        response = self.client.get(
            "/",
            HTTP_USER_AGENT="Navegador de prueba",
            HTTP_CF_CONNECTING_IP="203.0.113.10",
            HTTP_CF_IPCOUNTRY="CO",
            HTTP_CF_IPREGION="Cundinamarca",
            HTTP_CF_IPCITY="Bogot%C3%A1",
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Set-Cookie", response)
        visita = VisitaPublica.objects.get()
        self.assertEqual(visita.ruta, "/")
        self.assertEqual(visita.pais_codigo, "CO")
        self.assertEqual(visita.pais_nombre, "Colombia")
        self.assertEqual(visita.ciudad, "Bogotá")
        self.assertEqual(visita.region, "Cundinamarca")
        self.assertEqual(len(visita.visitante_hash), 64)
        self.assertNotIn("203.0.113.10", visita.visitante_hash)
        self.assertNotEqual(visita.visitante_hash, "203.0.113.10")
        self.assertNotIn("Navegador de prueba", visita.visitante_hash)

    def test_misma_ip_y_ua_mismo_dia_mismo_hash_y_otro_dia_cambia(self):
        h1 = generar_hash_visitante("203.0.113.10", "UA", date(2026, 12, 30))
        h2 = generar_hash_visitante("203.0.113.10", "UA", date(2026, 12, 30))
        h3 = generar_hash_visitante("203.0.113.10", "UA", date(2026, 12, 31))
        h4 = generar_hash_visitante("203.0.113.11", "UA", date(2026, 12, 30))
        self.assertEqual(h1, h2)
        self.assertNotEqual(h1, h3)
        self.assertNotEqual(h1, h4)

    def test_excluye_panel_admin_estaticos_salud_robots_y_sitemap(self):
        for url in (
            "/healthz/",
            "/readyz/",
            "/robots.txt",
            "/sitemap.xml",
            "/panel/login/",
            "/admin/login/",
            "/static/main.css",
            "/no-existe/",
        ):
            with self.subTest(url=url):
                self.client.get(url)
        self.assertEqual(VisitaPublica.objects.count(), 0)

    def test_no_cuenta_post_head_ni_bots_ni_prefetch(self):
        self.client.post("/contacto/", {"name": "x"})
        self.client.head("/")
        self.client.get("/", HTTP_USER_AGENT="Googlebot/2.1 (+http://www.google.com/bot.html)")
        self.client.get("/", HTTP_USER_AGENT="Mozilla/5.0 Chrome-Lighthouse")
        self.client.get("/", HTTP_SEC_PURPOSE="prefetch")
        self.client.get("/", HTTP_PURPOSE="prerender")
        self.assertEqual(VisitaPublica.objects.count(), 0)

    def test_no_cuenta_al_superusuario_autenticado(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(VisitaPublica.objects.count(), 0)
        self.client.logout()
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(VisitaPublica.objects.count(), 1)

    def test_cloudflare_headers_ausentes_o_desconocidos(self):
        self.client.get("/")
        visita = VisitaPublica.objects.get()
        self.assertEqual(visita.pais_codigo, "")
        self.assertEqual(visita.pais_nombre, "")
        self.assertEqual(visita.ciudad, "")
        self.assertEqual(visita.pais_legible, "No disponible")
        self.assertEqual(visita.ciudad_legible, "No disponible")
        self.assertEqual(visita.ubicacion_legible, "No disponible")
        geo = geolocalizacion_desde_cabeceras({"CF-IPCountry": "XX", "CF-IPCity": "unknown"})
        self.assertEqual(geo["pais_codigo"], "")
        self.assertEqual(geo["ciudad"], "")
        geo2 = geolocalizacion_desde_cabeceras({"CF-IPCountry": "US"})
        self.assertEqual(geo2["pais_nombre"], "Estados Unidos")

    def test_cloudflare_connecting_ip_y_otro_user_agent_cambian_hash(self):
        self.client.get("/", HTTP_CF_CONNECTING_IP="203.0.113.10", HTTP_USER_AGENT="UA1")
        self.client.get("/", HTTP_CF_CONNECTING_IP="203.0.113.10", HTTP_USER_AGENT="UA1")
        self.client.get("/", HTTP_CF_CONNECTING_IP="203.0.113.11", HTTP_USER_AGENT="UA1")
        self.client.get("/", HTTP_CF_CONNECTING_IP="203.0.113.10", HTTP_USER_AGENT="UA2")
        hashes = list(
            VisitaPublica.objects.order_by("id").values_list("visitante_hash", flat=True)
        )
        self.assertEqual(len(hashes), 4)
        self.assertEqual(hashes[0], hashes[1])
        self.assertEqual(len(set(hashes)), 3)

    def test_ruta_no_guarda_query_string(self):
        self.client.get("/?buscar=algo&email=privado@example.org")
        self.assertEqual(VisitaPublica.objects.get().ruta, "/")

    def test_fallo_al_registrar_no_rompe_la_pagina_publica(self):
        with patch.object(
            VisitaPublica.objects, "create", side_effect=RuntimeError("BD caída")
        ):
            response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json() if response.get("Content-Type", "").startswith("application/json") else None, None)
        self.assertContains(response, "Javier Henao")


class PanelVisitasTests(VisitasBase):
    def test_pagina_privada_requiere_superusuario(self):
        self.assertEqual(self.client.get("/panel/visitas/").status_code, 302)
        normal = User.objects.create_user("normal", "n@example.com", "Clave-Muy-Segura-123")
        self.client.force_login(normal)
        self.assertEqual(self.client.get("/panel/visitas/").status_code, 403)
        self.client.force_login(self.admin)
        response = self.client.get("/panel/visitas/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No hay visitas registradas en este periodo.")
        self.assertContains(response, "Retención: 90 días.")
        self.assertIn("noindex", response["X-Robots-Tag"])
        self.assertEqual(response["Cache-Control"], "private, no-store")

    def test_contadores_unicos_desglose_y_filtros_de_periodo(self):
        ahora = timezone.now()
        self._crear(cuando=ahora, hash_="a", pais="Colombia", codigo="CO", ciudad="Bogotá", ruta="/")
        self._crear(cuando=ahora - timedelta(minutes=5), hash_="a", pais="Colombia", codigo="CO", ciudad="Bogotá", ruta="/perfil/")
        self._crear(cuando=ahora - timedelta(minutes=10), hash_="b", pais="México", codigo="MX", ciudad="Ciudad de México", ruta="/contacto/")
        self._crear(cuando=ahora - timedelta(days=3), hash_="c", pais="España", codigo="ES", ciudad="Madrid", ruta="/")
        self._crear(cuando=ahora - timedelta(days=20), hash_="d", pais="Estados Unidos", codigo="US", ciudad="", ruta="/en/")
        self._crear(cuando=ahora - timedelta(days=60), hash_="e", pais="Colombia", codigo="CO", ciudad="Cali", ruta="/blog/")
        self._crear(cuando=ahora - timedelta(days=120), hash_="f", pais="Chile", codigo="CL", ciudad="Santiago", ruta="/")
        self.client.force_login(self.admin)

        response = self.client.get("/panel/visitas/")
        self.assertEqual(response.status_code, 200)
        resumen = response.context["resumen"]
        self.assertEqual(resumen["hoy"], 3)
        self.assertEqual(resumen["unicos_hoy"], 2)
        self.assertEqual(resumen["ultimos_7"], 4)
        self.assertEqual(resumen["ultimos_30"], 5)
        self.assertEqual(resumen["total"], 7)
        self.assertEqual(response.context["total_periodo"], 4)  # 7 días por defecto
        self.assertEqual(response.context["periodo"], "7")
        self.assertContains(response, "Bogotá, Colombia")
        self.assertContains(response, "Ciudad de México, México")
        self.assertContains(response, "/perfil/")
        self.assertContains(response, "Países principales")
        self.assertContains(
            self.client.get("/panel/visitas/?periodo=30"),
            "Sin ciudad · Estados Unidos",
        )
        # Filtros en URL
        conteos = {}
        for periodo in ("7", "30", "90", "todo", "invalido"):
            page = self.client.get(f"/panel/visitas/?periodo={periodo}")
            self.assertEqual(page.status_code, 200)
            conteos[periodo] = page.context["total_periodo"]
        self.assertEqual(conteos, {"7": 4, "30": 5, "90": 6, "todo": 7, "invalido": 4})

    def test_desglose_paises_y_ciudades_ordenado_por_total(self):
        ahora = timezone.now()
        for i in range(3):
            self._crear(cuando=ahora, hash_=f"co-{i}", pais="Colombia", codigo="CO", ciudad="Bogotá")
        for i in range(2):
            self._crear(cuando=ahora, hash_=f"mx-{i}", pais="México", codigo="MX", ciudad="Puebla")
        self._crear(cuando=ahora, hash_="us", pais="Estados Unidos", codigo="US", ciudad="")
        ctx = visitas_panel.contexto_panel("7", 1)
        self.assertEqual(ctx["por_pais"][0]["nombre"], "Colombia")
        self.assertEqual(ctx["por_pais"][0]["total"], 3)
        self.assertEqual(ctx["por_ciudad"][0]["nombre"], "Bogotá, Colombia")
        self.assertEqual(ctx["por_ciudad"][0]["total"], 3)
        self.assertEqual(ctx["por_ciudad"][1]["nombre"], "Puebla, México")
        self.assertEqual(ctx["por_ciudad"][2]["nombre"], "Sin ciudad · Estados Unidos")

    def test_paginacion_y_orden_reciente(self):
        ahora = timezone.now()
        for i in range(55):
            self._crear(cuando=ahora - timedelta(minutes=i), hash_=f"h{i}", ruta=f"/pagina-{i}/")
        self.client.force_login(self.admin)
        page1 = self.client.get("/panel/visitas/?periodo=todo")
        self.assertEqual(len(page1.context["visitas"]), 50)
        self.assertEqual(page1.context["visitas"][0].ruta, "/pagina-0/")
        self.assertContains(page1, "Página 1 de 2")
        self.assertContains(page1, "?periodo=todo&amp;pagina=2")
        page2 = self.client.get("/panel/visitas/?periodo=todo&pagina=2")
        self.assertEqual(len(page2.context["visitas"]), 5)
        self.assertEqual(page2.context["page_obj"].number, 2)
        # Página fuera de rango no da error
        self.assertEqual(self.client.get("/panel/visitas/?pagina=999").status_code, 200)
        self.assertEqual(self.client.get("/panel/visitas/?pagina=abc").status_code, 200)

    def test_hoy_muestra_tarjeta_y_enlace_a_visitas(self):
        self._crear(cuando=timezone.now(), pais="Colombia", codigo="CO", ciudad="Bogotá")
        self.client.force_login(self.admin)
        response = self.client.get("/panel/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="/panel/visitas/"')
        self.assertContains(response, "Visitas hoy")
        self.assertContains(response, "Últimos 7 días")
        self.assertContains(response, "Bogotá, Colombia")
        self.assertContains(response, "data-visitas")

    def test_visitas_no_se_expone_en_paginas_publicas(self):
        self._crear(cuando=timezone.now(), pais="Colombia", codigo="CO", ciudad="Bogotá")
        home = self.client.get("/")
        self.assertNotContains(home, "/panel/visitas/")
        self.assertNotContains(home, "Países principales")
        self.assertNotContains(home, "Bogotá, Colombia")

    @override_settings(VISITAS_RETENCION_DIAS=45)
    def test_resumen_incluye_retencion_configurada(self):
        ctx = visitas_panel.contexto_panel("7", 1)
        self.assertEqual(ctx["retencion_dias"], 45)


class LimpiezaVisitasCommandTests(VisitasBase):
    def test_elimina_visitas_antiguas_y_conserva_recientes(self):
        ahora = timezone.now()
        vieja = self._crear(cuando=ahora - timedelta(days=100), hash_="old")
        reciente = self._crear(cuando=ahora - timedelta(days=5), hash_="new")
        call_command("limpiar_visitas", dias=90, verbosity=0)
        self.assertFalse(VisitaPublica.objects.filter(pk=vieja.pk).exists())
        self.assertTrue(VisitaPublica.objects.filter(pk=reciente.pk).exists())

    def test_dias_invalidos_no_borra_nada(self):
        self._crear(cuando=timezone.now() - timedelta(days=200))
        call_command("limpiar_visitas", dias=0, verbosity=0)
        self.assertEqual(VisitaPublica.objects.count(), 1)
