"""Recorrido local con dos contextos y subdirectorio de Pages."""

import os
import re
import subprocess
import sys
import time
from contextlib import contextmanager

import httpx
from playwright.sync_api import expect, sync_playwright
from test_api import PW, address

URL = "http://localhost:5500/kanban/"


@contextmanager
def servers(tmp_path):
    import shutil

    shutil.copytree("../frontend", tmp_path / "kanban")
    api = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--no-access-log"],
        env={**os.environ, "FRONTEND_URL": URL},
    )
    web = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "http.server",
            "5500",
            "--bind",
            "127.0.0.1",
            "--directory",
            str(tmp_path),
        ],
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(60):
            time.sleep(0.15)
            assert api.poll() is None and web.poll() is None
            try:
                if httpx.get("http://localhost:8000/api/v1/ready").is_success:
                    break
            except httpx.HTTPError:
                pass
        yield
    finally:
        for proc in (api, web):
            proc.terminate()
            proc.wait()


def click(p, name):
    p.get_by_role("button", name=name, exact=True).click()


def fill(p, name, value):
    p.get_by_label(name, exact=True).fill(value)


def mail_link(email, kind):
    with httpx.Client(base_url="http://localhost:8025/api/v1/") as client:
        for msg in client.get("messages").json()["messages"]:
            if msg["To"][0]["Address"] != email:
                continue
            body = client.get("message/" + msg["ID"]).json()["Text"]
            match = re.search(
                re.escape(URL + "#" + kind) + r"(?:=[A-Za-z0-9_-]+)?", body
            )
            if match:
                return match.group()
    raise AssertionError("Falta el enlace en el subdirectorio esperado")


def register(p, email, name):
    p.goto(URL)
    click(p, "Crear cuenta")
    fill(p, "Nombre", name)
    fill(p, "Correo", email)
    fill(p, "Contraseña (mínimo 15 caracteres)", PW)
    fill(p, "Confirmar contraseña", PW)
    click(p, "Crear cuenta")
    expect(p.get_by_text("Si corresponde", exact=False)).to_be_visible()
    p.goto(mail_link(email, "verify"))
    p.reload()
    click(p, "Verificar correo")
    expect(p.get_by_text("Cambio confirmado", exact=False)).to_be_visible()
    assert p.url == URL


def login(p, email):
    fill(p, "Correo", email)
    fill(p, "Contraseña (mínimo 15 caracteres)", PW)
    click(p, "Iniciar sesión")
    expect(p.get_by_text("Mis tableros")).to_be_visible()


def test_p12_p13_p15_p16_p17_p18(tmp_path):
    with servers(tmp_path), sync_playwright() as pw:
        browser = pw.chromium.launch()
        a, b = [
            browser.new_page(viewport=dict(width=w, height=900)) for w in (1440, 360)
        ]
        for p in (a, b):
            p.set_default_timeout(4500)
            p.on("pageerror", lambda e: print("JS", e))
            p.on("dialog", lambda d: d.accept())
        x, y = address(), address()
        register(a, x, "Carlos")
        login(a, x)
        click(a, "+ Crear equipo")
        fill(a, "Nombre", "Lanzamiento")
        click(a, "Guardar")
        click(a, "Miembros · 1")
        fill(a, "Correo", y)
        click(a, "Invitar")
        expect(a.get_by_text("Enviada", exact=False)).to_be_visible()
        a.keyboard.press("Escape")
        register(b, y, "Ana")
        b.goto(mail_link(y, "invitaciones"))
        b.reload()
        login(b, y)
        click(b, "Aceptar")
        b.get_by_role("button", name="Lanzamiento").click()
        click(a, "Inicio")
        a.get_by_role("button", name="Lanzamiento").click()
        a.get_by_text("+ Agregar tarea").first.click()
        title = "Revisar página <b>hola</b>"
        fill(a, "Título", title)
        fill(a, "Fecha límite", "2020-01-01")
        a.get_by_label("Responsable").last.select_option(label="Ana")
        click(a, "Guardar")
        click(a, title)
        for k in range(3):
            fill(a, "Nueva subtarea", str(k))
            click(a, "Agregar subtarea")
            expect(a.get_by_role("checkbox")).to_have_count(k + 1)
        for k in range(2):
            a.get_by_role("checkbox").nth(k).check()
            expect(a.locator("article")).to_contain_text(str(k + 1) + "/3")
        a.keyboard.press("Escape")
        assert not a.locator("article b").count()
        fill(a, "Buscar", "Revisar")
        a.get_by_label("Responsable").select_option(label="Ana")
        a.get_by_label("Vencimiento").select_option(label="Vencida")
        expect(a.locator("article")).to_have_count(1)
        click(a, "Limpiar")
        expect(b.locator("article")).to_contain_text("2/3", timeout=15000)
        for p in (a, b):
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        click(b, title)
        fill(b, "Descripción", "Borrador")
        click(a, "Mover a")
        a.get_by_role("combobox", name="Columna", exact=True).select_option(
            label="Doing"
        )
        click(a, "Mover")
        expect(a.locator(".column").nth(1)).to_contain_text(title)
        click(b, "Guardar")
        expect(b.get_by_text("Ver cambios")).to_be_visible()
        expect(b.get_by_label("Descripción")).to_have_value("Borrador")
        click(b, "Guardar")
        expect(b.locator("dialog")).not_to_be_visible()
        b.get_by_role("button", name="Mover a").press("Enter")
        b.get_by_role("combobox", name="Columna", exact=True).select_option(
            label="To Do"
        )
        b.get_by_role("button", name="Mover", exact=True).press("Enter")
        expect(a.locator(".column").first).to_contain_text(title, timeout=15000)
        click(a, title)
        click(a, "Archivar")
        expect(a.locator("article")).to_have_count(0)
        click(a, "Archivo")
        click(a, "Restaurar")
        expect(a.locator("article")).to_have_count(1)
        a.locator("article").drag_to(a.locator(".column").nth(1))
        expect(a.locator(".column").nth(1)).to_contain_text(title)
        a.reload()
        login(a, x)
        a.get_by_role("button", name="Lanzamiento").click()
        expect(a.locator("article")).to_contain_text("2/3")
        expect(b.locator(".column").nth(1)).to_contain_text(title, timeout=15000)
        click(b, title)
        b.context.set_offline(True)
        fill(b, "Descripción", "Sin conexión")
        click(b, "Guardar")
        expect(b.locator("dialog [role=status]")).to_contain_text("Sin conexión")
        b.context.set_offline(False)
        click(b, "Guardar")
        expect(b.locator("dialog")).not_to_be_visible()
        expect(b.locator("article")).to_have_count(1)
        click(b, title)
        expect(b.get_by_label("Descripción")).to_have_value("Sin conexión")
        b.keyboard.press("Escape")
        expect(b.get_by_role("button", name=title)).to_be_focused()
        click(a, "Inicio")
        a.get_by_role("button", name="Lanzamiento").click()
        click(a, "Miembros · 2")
        click(a, "Retirar")
        expect(b.get_by_text("Mis tableros")).to_be_visible(timeout=15000)
        assert not b.locator("article").count()
        click(b, "Cerrar sesión")
        click(b, "Recuperar contraseña")
        fill(b, "Correo", y)
        click(b, "Recuperar contraseña")
        expect(b.get_by_text("Si corresponde", exact=False)).to_be_visible()
        b.goto(mail_link(y, "reset"))
        b.reload()
        fill(b, "Contraseña (mínimo 15 caracteres)", PW + "!")
        fill(b, "Confirmar contraseña", PW + "!")
        assert b.url == URL
        click(b, "Restablecer contraseña")
        expect(b.get_by_text("Cambio confirmado", exact=False)).to_be_visible()
        fill(b, "Correo", y)
        fill(b, "Contraseña (mínimo 15 caracteres)", PW + "!")
        click(b, "Iniciar sesión")
        expect(b.get_by_text("Mis tableros")).to_be_visible()
        browser.close()


def test_p12_keyboard_order(tmp_path):
    """El índice del menú se calcula tras extraer la tarjeta de su columna."""
    with servers(tmp_path), sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width in (360, 1440):
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.set_default_timeout(5000)
            email = address()
            register(page, email, "Mar")
            login(page, email)
            personal = page.get_by_role("button", name="Mi tablero")
            personal.press("Enter")
            columns = page.locator(".column")
            for title in "ABC":
                columns.first.get_by_role("button", name="+ Agregar tarea").press(
                    "Enter"
                )
                fill(page, "Título", title)
                page.get_by_role("button", name="Guardar").press("Enter")
                expect(page.locator("dialog")).not_to_be_visible()

            def move_card(title, selector, key):
                card = page.locator("article").filter(
                    has=page.get_by_role("button", name=title, exact=True)
                )
                card.get_by_role("button", name="Mover a").press("Enter")
                page.get_by_role("combobox", name=selector, exact=True).press(key)
                page.get_by_role("button", name="Mover", exact=True).press("Enter")
                expect(page.locator("dialog")).not_to_be_visible()

            move_card("C", "Posición", "Home")
            expect(columns.first.locator(".title")).to_have_text(["C", "A", "B"])
            move_card("B", "Columna", "ArrowDown")
            page.reload()
            login(page, email)
            personal.press("Enter")
            expect(columns.first.locator(".title")).to_have_text(["C", "A"])
            expect(columns.nth(1).locator(".title")).to_have_text(["B"])
            page.context.close()
        browser.close()
