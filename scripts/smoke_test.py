#!/usr/bin/env python3
"""Smoke test E2E con Playwright contra una instancia local o de CI.

Uso:
    python scripts/smoke_test.py [BASE_URL]

Comprueba rutas públicas ES/EN en escritorio y móvil (sin overflow, sin
errores de consola, un solo h1, footer y dock despejados), el cambio de tema
persistente, la validación de correo del formulario de contacto y /healthz/.
No envía correos ni escribe en la base de datos.
"""

from __future__ import annotations

import sys
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

PAGES = [
    "/",
    "/perfil/",
    "/docencia/",
    "/trayectoria/",
    "/proyectos/",
    "/aprendamos/",
    "/contacto/",
    "/en/",
    "/en/perfil/",
    "/en/docencia/",
    "/en/trayectoria/",
    "/en/proyectos/",
    "/en/aprendamos/",
    "/en/contacto/",
]
VIEWPORTS = [(1280, 800), (390, 844)]
REQUIRED_FOOTER_PAGES = [
    "Inicio",
    "Perfil",
    "Docencia",
    "Trayectoria",
    "Proyectos",
    "Aprendamos",
    "Contacto",
]


class Checks:
    def __init__(self) -> None:
        self.failures: list[str] = []
        self.passed = 0

    def ok(self, condition: bool, message: str) -> None:
        if condition:
            self.passed += 1
        else:
            self.failures.append(message)


def check_pages(page, base_url: str, checks: Checks) -> None:
    console_errors: list[str] = []
    page.on(
        "console",
        lambda message: console_errors.append(message.text)
        if message.type == "error"
        else None,
    )
    page.on("pageerror", lambda error: console_errors.append(str(error)))

    for width, height in VIEWPORTS:
        page.set_viewport_size({"width": width, "height": height})
        for path in PAGES:
            console_errors.clear()
            label = f"{path} @ {width}px"
            response = page.goto(base_url + path, wait_until="networkidle")
            checks.ok(
                response is not None and response.status == 200,
                f"{label}: HTTP {response.status if response else 'sin respuesta'}",
            )
            snapshot = page.evaluate(
                """() => ({
                    h1: document.querySelectorAll("h1").length,
                    overflow: document.documentElement.scrollWidth > window.innerWidth,
                    canonical: document.querySelector('link[rel="canonical"]')?.href || "",
                    missingAlt: Array.from(document.querySelectorAll("img"))
                        .filter((img) => !img.hasAttribute("alt")).length,
                    closeBand: Boolean(document.querySelector(".close")),
                    footerPages: document.querySelectorAll(".footer-pages-list a").length,
                    footerExternal: document.querySelectorAll(".footer-links-list a").length,
                    dockItems: document.querySelectorAll(".section-dock .dock-item").length,
                    footerBase: document.querySelector(".footer-base")?.innerText || "",
                    panelLink: document.querySelector(".panel-access")?.getAttribute("href") || "",
                    panelLabel: document.querySelector(".panel-access")?.getAttribute("aria-label") || "",
                })"""
            )
            checks.ok(
                snapshot["panelLink"] == "/panel/",
                f"{label}: botón de acceso al panel ausente o incorrecto ({snapshot['panelLink']!r})",
            )
            checks.ok(
                bool(snapshot["panelLabel"]),
                f"{label}: botón de acceso sin nombre accesible",
            )
            checks.ok(snapshot["h1"] == 1, f"{label}: h1={snapshot['h1']}")
            checks.ok(not snapshot["overflow"], f"{label}: overflow horizontal")
            checks.ok(bool(snapshot["canonical"]), f"{label}: falta canonical")
            checks.ok(snapshot["missingAlt"] == 0, f"{label}: imagen sin alt")
            checks.ok(not snapshot["closeBand"], f"{label}: reaparece la banda .close")
            checks.ok(
                snapshot["footerPages"] >= len(REQUIRED_FOOTER_PAGES),
                f"{label}: footer con {snapshot['footerPages']} páginas",
            )
            checks.ok(
                snapshot["footerExternal"] == 3,
                f"{label}: footer con {snapshot['footerExternal']} enlaces externos",
            )
            checks.ok(
                snapshot["dockItems"] >= len(REQUIRED_FOOTER_PAGES),
                f"{label}: dock con {snapshot['dockItems']} elementos",
            )
            checks.ok(
                "©" in snapshot["footerBase"], f"{label}: falta copyright en el footer"
            )
            checks.ok(
                not console_errors,
                f"{label}: errores de consola: {console_errors[:3]}",
            )


def check_home_layout(page, base_url: str, checks: Checks) -> None:
    for width, height in VIEWPORTS:
        page.set_viewport_size({"width": width, "height": height})
        page.goto(base_url + "/", wait_until="networkidle")
        page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
        page.wait_for_timeout(250)
        info = page.evaluate(
            """() => {
                const note = document.querySelector(".footer-note")?.getBoundingClientRect();
                const dock = document.querySelector(".section-dock")?.getBoundingClientRect();
                const activeLabel = document
                    .querySelector('.dock-item[aria-current] .dock-label')
                    ?.getBoundingClientRect();
                const current = document.querySelector('.footer-pages-list a[aria-current="page"]');
                return {
                    noteBottom: note ? note.bottom : null,
                    dockTop: dock ? dock.top : null,
                    labelTop: activeLabel ? activeLabel.top : null,
                    pages: Array.from(document.querySelectorAll(".footer-pages-list a"))
                        .map((link) => link.innerText.trim()),
                    external: Array.from(document.querySelectorAll(".footer-links-list a"))
                        .map((link) => link.innerText.replace(/\\s+/g, " ").trim()),
                    current: current ? current.innerText.trim() : null,
                };
            }"""
        )
        label = f"home @ {width}px"
        checks.ok(
            info["noteBottom"] is not None
            and info["labelTop"] is not None
            and info["noteBottom"] <= info["labelTop"] + 1,
            f"{label}: el copyright queda tapado por el dock ({info})",
        )
        for text in REQUIRED_FOOTER_PAGES:
            checks.ok(text in info["pages"], f"{label}: falta «{text}» en el footer")
        checks.ok(
            all("↗" in text for text in info["external"]),
            f"{label}: enlaces externos sin flecha: {info['external']}",
        )
        checks.ok(
            info["current"] == "Inicio", f"{label}: aria-current en {info['current']!r}"
        )


def check_theme_toggle(page, base_url: str, checks: Checks) -> None:
    page.set_viewport_size({"width": 1280, "height": 800})
    page.emulate_media(color_scheme="dark")
    page.goto(base_url + "/", wait_until="networkidle")
    initial = page.evaluate("document.documentElement.dataset.theme")
    checks.ok(initial == "dark", f"tema inicial inesperado: {initial!r}")
    page.click("[data-theme-toggle]")
    toggled = page.evaluate("document.documentElement.dataset.theme")
    checks.ok(toggled == "light", f"el toggle no cambió a claro: {toggled!r}")
    page.reload(wait_until="networkidle")
    persisted = page.evaluate("document.documentElement.dataset.theme")
    checks.ok(persisted == "light", f"el tema no persistió: {persisted!r}")
    checks.ok(
        page.evaluate("document.documentElement.classList.contains('js')"),
        "html sin clase .js",
    )


def check_contact_validation(page, base_url: str, checks: Checks) -> None:
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(base_url + "/contacto/", wait_until="networkidle")
    page.fill('input[name="name"]', "Prueba CI")
    page.fill('input[name="email"]', "correo@invalido")
    page.fill('textarea[name="message"]', "Mensaje de prueba sin envío.")
    page.click('.contact-form button[type="submit"]')
    page.wait_for_timeout(150)
    invalid = page.evaluate(
        """() => ({
            path: window.location.pathname,
            custom: document.querySelector('input[name="email"]').validity.customError,
            message: document.querySelector('input[name="email"]').validationMessage,
        })"""
    )
    checks.ok(
        invalid["path"] == "/contacto/", "el formulario inválido navegó fuera de /contacto/"
    )
    checks.ok(invalid["custom"], "el correo inválido no marcó error de validez")
    checks.ok(bool(invalid["message"]), "el correo inválido no muestra mensaje")

    page.fill('input[name="email"]', "nombre@dominio.com")
    cleared = page.evaluate(
        """() => {
            const field = document.querySelector('input[name="email"]');
            field.dispatchEvent(new Event("input", { bubbles: true }));
            return { custom: field.validity.customError, message: field.validationMessage };
        }"""
    )
    checks.ok(
        not cleared["custom"] and not cleared["message"],
        f"el error no se limpia al corregir el correo: {cleared}",
    )


def check_healthz(context, base_url: str, checks: Checks) -> None:
    response = context.request.get(base_url + "/healthz/")
    checks.ok(response.status == 200, f"/healthz/ devolvió {response.status}")
    try:
        payload = response.json()
    except Exception:  # noqa: BLE001
        payload = None
    checks.ok(payload == {"status": "ok"}, f"/healthz/ inesperado: {payload!r}")


def check_panel_private(context, base_url: str, checks: Checks) -> None:
    response = context.request.get(base_url + "/panel/", max_redirects=0)
    checks.ok(response.status == 302, f"/panel/ sin sesión devolvió {response.status}")
    checks.ok(
        "/panel/login/" in response.headers.get("location", ""),
        f"/panel/ no redirige al login privado: {response.headers.get('location')!r}",
    )
    login = context.request.get(base_url + "/panel/login/")
    checks.ok(login.status == 200, f"/panel/login/ devolvió {login.status}")
    checks.ok(
        "noindex" in login.headers.get("x-robots-tag", ""),
        "/panel/login/ sin cabecera X-Robots-Tag noindex",
    )
    body = login.text()
    checks.ok("Acceso privado" in body, "/panel/login/ no muestra el formulario privado")
    robots = context.request.get(base_url + "/robots.txt").text()
    checks.ok("Disallow: /panel/" in robots, "robots.txt no bloquea /panel/")
    checks.ok("Disallow: /admin/" in robots, "robots.txt no bloquea /admin/")


def main() -> int:
    base_url = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
    parsed = urlparse(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        print(f"URL base inválida: {base_url}")
        return 2

    checks = Checks()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(
            viewport={"width": 1280, "height": 800}, color_scheme="dark"
        )
        page = context.new_page()
        try:
            check_pages(page, base_url, checks)
            check_home_layout(page, base_url, checks)
            check_theme_toggle(page, base_url, checks)
            check_contact_validation(page, base_url, checks)
            check_healthz(context, base_url, checks)
            check_panel_private(context, base_url, checks)
        finally:
            context.close()
            browser.close()

    print(f"{checks.passed} comprobaciones OK, {len(checks.failures)} fallos")
    for failure in checks.failures:
        print(f"  FALLO: {failure}")
    return 1 if checks.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
