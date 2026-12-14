"""Run from repo root with Dart, Chromium and Python Playwright."""
import os
import base64
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

html = Path('refilc/assets/desktop/index.html').resolve()
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
    page = browser.new_page()
    page.set_default_timeout(3000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(html.as_uri())
    assert page.locator('#items button').count() == 2
    page.fill('input[type=search]', 'koncert')
    assert 'hangpróba' in page.inner_text('article')
    for button in page.locator('nav button').all():
        button.click()
        assert page.inner_text('article')
    sample = '[["Üzenetek","2026-01-03T08:30","Ősz","Teszt","<script>alert(1)</script>"]]'
    encoded = base64.b64encode(sample.encode()).decode()
    page.goto('about:blank')
    page.set_content(html.read_text().replace('/*SNAPSHOT*/""',f'"{encoded}"'))
    assert 'Ősz' in page.inner_text('article')
    with subprocess.Popen(['dart','tests/desktop_fixture.dart'],stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE,text=True) as server:
        port, pin = server.stdout.readline().split()
        try:
            page.goto('http://127.0.0.1:'+port)
            assert page.request.get(page.url+'data').status == 403
            page.fill('input[type=password]',pin)
            page.click('form button')
            page.wait_for_selector('article h2')
            assert 'Árvíz' in page.inner_text('article')
            assert not page.locator('article img').count()
            page.click('#lock')
            assert not page.inner_text('article')
        finally:
            server.stdin.write('q\n')
            server.stdin.flush()
    assert not errors, errors
    browser.close()
