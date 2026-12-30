#!/usr/bin/env python3
"""Pruebas de accesibilidad y experiencia con Playwright + axe-core.

Uso local (con el servidor Django levantado en http://127.0.0.1:8000):

    uv run --with playwright python scripts/a11y_test.py http://127.0.0.1:8000

El script:
- escanea con axe-core (WCAG 2.2 AA) páginas públicas ES/EN y páginas del panel;
- falla ante violaciones ``serious`` o ``critical``;
- comprueba ausencia de scroll horizontal en 320, 390, 768, 1024 y 1440 px;
- prueba el diálogo de confirmación (foco en Cancelar, Esc y retorno de foco);
- prueba el aviso de sesión y «Extender sesión» (simulando una sesión corta);
- comprueba `prefers-reduced-motion` y zoom 200 % (viewport 640 px).

Si el servidor es local y hay acceso a la base de datos, crea un superusuario
temporal y un contacto temporal, y los elimina al terminar. Contra un dominio
remoto solo escanea páginas públicas salvo que se pasen --panel-user y
--panel-password.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AXE_PATH = ROOT / "scripts" / "vendor" / "axe.min.js"
AXE_SOURCE = AXE_PATH.read_text(encoding="utf-8")

PUBLIC_PAGES_ES = [
    "/",
    "/perfil/",
    "/docencia/",
    "/trayectoria/",
    "/proyectos/",
    "/aprendamos/",
    "/contacto/",
]
PUBLIC_PAGES_EN = ["/en/", "/en/perfil/", "/en/contacto/"]
PUBLIC_MOBILE_PAGES = ["/", "/contacto/"]
PANEL_PAGES = [
    "/panel/",
    "/panel/visitas/",
    "/panel/contactos/",
    "/panel/contactos/nuevo/",
    "/panel/tareas/",
    "/panel/tareas/nueva/",
    "/panel/calendario/",
    "/panel/archivos/",
]
PANEL_MOBILE_PAGES = ["/panel/", "/panel/contactos/nuevo/"]
OVERFLOW_PUBLIC = ["/", "/contacto/", "/proyectos/"]
OVERFLOW_PANEL = ["/panel/", "/panel/visitas/", "/panel/calendario/"]
VIEWPORTS = [
    ("320", 320, 800),
    ("390", 390, 844),
    ("768", 768, 1024),
    ("1024", 1024, 768),
    ("1440", 1440, 900),
]
AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]


class Checks:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.messages: list[str] = []

    def ok(self, condition: bool, message: str) -> bool:
        if condition:
            self.passed += 1
        else:
            self.failed += 1
            self.messages.append(message)
            print(f"  FALLO: {message}", flush=True)
        return bool(condition)

    def failure(self, message: str) -> None:
        self.failed += 1
        self.messages.append(message)
        print(f"  FALLO: {message}", flush=True)


def _is_local(base_url: str) -> bool:
    return any(h in base_url for h in ("127.0.0.1", "localhost"))


def _preparar_django_local():
    """Devuelve (User, Contacto, limpiar) si es local y hay BD accesible."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "django_portfolio.settings")
    try:
        import django

        django.setup()
        from django.contrib.auth import get_user_model

        from correo.models import Contacto
    except Exception as exc:  # noqa: BLE001
        print(f"Aviso: sin acceso a Django/BD local ({exc}); solo páginas públicas.")
        return None

    User = get_user_model()
    username = "a11y_audit_tmp"
    email = "a11y-contacto-tmp@example.org"
    password = f"A11y-{uuid.uuid4().hex[:10]}-Segura!9"
    User.objects.filter(username=username).delete()
    Contacto.objects.filter(email=email).delete()
    admin = User.objects.create_superuser(username, "a11y@example.org", password)
    contacto = Contacto.objects.create(
        nombre="Contacto temporal accesibilidad", email=email
    )

    def limpiar():
        User.objects.filter(pk=admin.pk).delete()
        Contacto.objects.filter(pk=contacto.pk).delete()

    return {"username": username, "password": password, "contacto_pk": contacto.pk, "limpiar": limpiar}


def _cargar_axe(page, checks: Checks, url: str) -> None:
    page.wait_for_timeout(200)
    try:
        page.evaluate(AXE_SOURCE)
    except Exception as exc:  # noqa: BLE001
        checks.failure(f"axe-core no se pudo ejecutar en {url}: {exc}")
        raise


def _scan_axe(page, checks: Checks, url: str, label: str) -> None:
    _cargar_axe(page, checks, url)
    results = page.evaluate(
        """async (tags) => {
            return await axe.run(document, {
                runOnly: { type: 'tag', values: tags },
                resultTypes: ['violations']
            });
        }""",
        AXE_TAGS,
    )
    violations = results.get("violations", []) or []
    graves = [v for v in violations if v.get("impact") in {"serious", "critical"}]
    for v in violations:
        if v.get("impact") in {"serious", "critical"}:
            nodos = ", ".join(
                str(n.get("target", "")) for n in (v.get("nodes") or [])[:3]
            )
            checks.failure(
                f"axe {label} [{v.get('impact')}] {v.get('id')}: {v.get('help')} → {nodos}"
            )
        else:
            print(
                f"  aviso axe {label} [{v.get('impact')}] {v.get('id')}: {v.get('help')}",
                flush=True,
            )
    if not graves:
        checks.ok(True, f"axe {label}")
    print(f"  {label}: {len(violations)} violaciones ({len(graves)} graves)", flush=True)


def _sin_overflow(page, checks: Checks, url: str, label: str) -> None:
    overflow = page.evaluate(
        """() => ({
            scroll: document.documentElement.scrollWidth,
            inner: window.innerWidth,
            body: document.body ? document.body.scrollWidth : 0
        })"""
    )
    ok = overflow["scroll"] <= overflow["inner"] + 1 and overflow["body"] <= overflow["inner"] + 1
    checks.ok(ok, f"scroll horizontal en {label} ({url}): {overflow}")


def _login(page, base_url: str, username: str, password: str, checks: Checks) -> bool:
    page.goto(f"{base_url}/panel/login/", wait_until="domcontentloaded")
    page.fill('input[name="username"]', username)
    page.fill('input[name="password"]', password)
    page.click('button[type="submit"]')
    # Esperar redirección al panel o error visible
    try:
        page.wait_for_url(re.compile(r".*/panel/(?!login/).*"), timeout=5000)
    except Exception:  # noqa: BLE001
        pass
    ok = "/panel/login/" not in page.url
    checks.ok(ok, f"login del panel falló (url={page.url})")
    return ok


def _public_checks(browser, base_url: str, checks: Checks) -> None:
    print("== Páginas públicas ==", flush=True)
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    page.set_default_timeout(8000)
    for path in PUBLIC_PAGES_ES + PUBLIC_PAGES_EN:
        page.goto(base_url + path, wait_until="domcontentloaded")
        _scan_axe(page, checks, base_url + path, path)
    # Móvil: axe en las páginas clave y overflow en todos los viewports.
    for name, width, height in VIEWPORTS:
        page.set_viewport_size({"width": width, "height": height})
        for path in OVERFLOW_PUBLIC:
            page.goto(base_url + path, wait_until="domcontentloaded")
            _sin_overflow(page, checks, base_url + path, f"{name}px")
            if width == 390 and path in PUBLIC_MOBILE_PAGES:
                _scan_axe(page, checks, base_url + path, f"{path}@{name}")
    # Zoom 200 % aproximado en escritorio: viewport CSS de 640 px.
    page.set_viewport_size({"width": 640, "height": 900})
    for path in OVERFLOW_PUBLIC:
        page.goto(base_url + path, wait_until="domcontentloaded")
        _sin_overflow(page, checks, base_url + path, "zoom-200%")
    context.close()


def _reduced_motion_check(browser, base_url: str, checks: Checks) -> None:
    print("== Movimiento reducido ==", flush=True)
    context = browser.new_context(
        viewport={"width": 1280, "height": 900}, reduced_motion="reduce"
    )
    page = context.new_page()
    page.goto(base_url + "/", wait_until="domcontentloaded")
    page.wait_for_timeout(350)
    coincide = page.evaluate(
        "window.matchMedia('(prefers-reduced-motion: reduce)').matches"
    )
    activas = page.evaluate(
        "document.getAnimations().filter(a => a.playState === 'running').length"
    )
    checks.ok(bool(coincide), "prefers-reduced-motion no está activo en el contexto")
    checks.ok(activas == 0, f"hay {activas} animaciones activas con movimiento reducido")
    context.close()


def _panel_checks(browser, base_url: str, panel_info, checks: Checks) -> None:
    if not panel_info:
        print("== Panel privado omitido (sin credenciales locales) ==", flush=True)
        return
    print("== Panel privado ==", flush=True)
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    page.set_default_timeout(8000)
    # Login como página pública privada
    page.goto(base_url + "/panel/login/", wait_until="domcontentloaded")
    _scan_axe(page, checks, base_url + "/panel/login/", "/panel/login/")
    if not _login(page, base_url, panel_info["username"], panel_info["password"], checks):
        context.close()
        return

    for path in PANEL_PAGES:
        page.goto(base_url + path, wait_until="domcontentloaded")
        _scan_axe(page, checks, base_url + path, path)
    # Overflow en viewports y móvil
    for name, width, height in VIEWPORTS:
        page.set_viewport_size({"width": width, "height": height})
        for path in OVERFLOW_PANEL:
            page.goto(base_url + path, wait_until="domcontentloaded")
            _sin_overflow(page, checks, base_url + path, f"panel {name}px")
            if width == 390 and path in PANEL_MOBILE_PAGES:
                _scan_axe(page, checks, base_url + path, f"{path}@{name}")
    page.set_viewport_size({"width": 640, "height": 900})
    for path in OVERFLOW_PANEL:
        page.goto(base_url + path, wait_until="domcontentloaded")
        _sin_overflow(page, checks, base_url + path, "panel zoom-200%")

    # Confirmación accesible: foco en Cancelar, Esc cierra y devuelve el foco.
    page.set_viewport_size({"width": 1280, "height": 900})
    contacto_url = f"{base_url}/panel/contactos/{panel_info['contacto_pk']}/"
    page.goto(contacto_url, wait_until="domcontentloaded")
    trigger = page.locator(".danger-zone button[type='submit']")
    trigger.click()
    page.wait_for_timeout(150)
    checks.ok(page.locator("[data-confirm-dialog]").evaluate("el => el.open"), "diálogo de confirmación no abrió")
    foco = page.evaluate("document.activeElement ? document.activeElement.textContent.trim() : ''")
    checks.ok(foco == "Cancelar", f"foco inicial del diálogo es «{foco}» en vez de Cancelar")
    checks.ok(
        "no se podrá" in page.locator("[data-confirm-detail]").inner_text().lower()
        or "eliminar" in page.locator("[data-confirm-detail]").inner_text().lower(),
        "el diálogo no muestra la consecuencia de la acción",
    )
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)
    checks.ok(not page.locator("[data-confirm-dialog]").evaluate("el => el.open"), "Esc no cerró el diálogo")
    foco_vuelto = page.evaluate(
        "document.activeElement ? document.activeElement.textContent.trim() : ''"
    )
    checks.ok("Eliminar contacto" in foco_vuelto, f"el foco no volvió al disparador (es «{foco_vuelto}»)")

    # Aviso de sesión y Extender sesión con una sesión corta simulada en el HTML.
    page2 = context.new_page()
    page2.set_default_timeout(8000)

    def _acortar_sesion(route):
        response = route.fetch()
        body = response.text()
        body = re.sub(
            r'(<meta name="session-idle-seconds" content=")\d+(")',
            r"\g<1>6\g<2>",
            body,
        )
        body = re.sub(
            r'(<meta name="session-idle-warn-seconds" content=")\d+(")',
            r"\g<1>2\g<2>",
            body,
        )
        route.fulfill(response=response, body=body)

    page2.route(re.compile(r".*/panel/?$"), _acortar_sesion)
    page2.goto(base_url + "/panel/", wait_until="domcontentloaded")
    page2.wait_for_selector("[data-session-warning]:not([hidden])", timeout=5000)
    checks.ok(True, "aviso de sesión visible")
    page2.click("[data-session-extend]")
    page2.wait_for_function(
        "() => document.querySelector('[data-session-status]') && document.querySelector('[data-session-status]').textContent.includes('Sesión extendida')",
        timeout=4000,
    )
    checks.ok(
        page2.locator("[data-session-warning]").evaluate("el => el.hidden"),
        "el aviso de sesión no se ocultó tras extender",
    )
    page2.wait_for_url(re.compile(r".*/panel/login/\?expirado=1.*"), timeout=9000)
    checks.ok("expirado=1" in page2.url, f"no redirigió con expirado=1 tras inactividad ({page2.url})")
    page2.close()
    context.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_url", nargs="?", default="http://127.0.0.1:8000")
    parser.add_argument("--panel-user", default="")
    parser.add_argument("--panel-password", default="")
    args = parser.parse_args(argv)
    base_url = args.base_url.rstrip("/")
    checks = Checks()

    local_info = None
    panel_info = None
    if _is_local(base_url):
        local_info = _preparar_django_local()
        if local_info:
            panel_info = local_info
    elif args.panel_user and args.panel_password:
        panel_info = {"username": args.panel_user, "password": args.panel_password}

    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                _public_checks(browser, base_url, checks)
                _reduced_motion_check(browser, base_url, checks)
                if panel_info:
                    _panel_checks(browser, base_url, panel_info, checks)
            finally:
                browser.close()
    finally:
        if local_info:
            try:
                local_info["limpiar"]()
            except Exception as exc:  # noqa: BLE001
                print(f"Aviso: no se pudo limpiar el usuario temporal: {exc}")

    print(f"\n{checks.passed} comprobaciones OK, {checks.failed} fallos", flush=True)
    return 1 if checks.failed else 0


if __name__ == "__main__":
    sys.exit(main())
