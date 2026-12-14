import kreta
import time
import threading
import unittest
from unittest.mock import patch
from playwright.sync_api import sync_playwright
import os


class LiveTest(unittest.TestCase):
    def test_browser(self):
        def api(url):
            if url.endswith('beerkezett'):
                return [{'azonosito':1}]
            if url.endswith('/1'):
                return {'uzenet':{'targy':'Próba','kuldesDatum':'2026-01-01'}}
            return [{'Tantargy':{'Nev':'Matek'},'Datum':'2026-01-01'}]
        kreta.session.update(key='test',school='test',expires=time.time()+180,cache={},messages={})
        with patch.object(kreta,'request',side_effect=api), kreta.HTTPServer(('127.0.0.1',8766),kreta.Handler) as server, sync_playwright() as pw:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            self.addCleanup(server.shutdown)
            browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
            page=browser.new_page()
            page.set_default_timeout(4000)
            page.goto(kreta.ROOT)
            page.wait_for_selector('article h2')
            self.assertIn('Próba',page.inner_text('article'))
            page.click('text=Jegyek')
            self.assertIn('Matek',page.inner_text('article'))
            page.click('#lock')
            page.wait_for_selector('a')
            self.assertNotIn('key',kreta.session)
            browser.close()


if __name__ == '__main__':
    unittest.main()
