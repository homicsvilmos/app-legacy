import base64
import hashlib
import json
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import sync_playwright
import os
import kreta


class SyncTests(unittest.TestCase):
    def setUp(self):
        kreta.session.clear()
        self.addCleanup(kreta.session.clear)

    def test_partial_and_expired(self):
        kreta.session.update(school='test',messages={},cache={})
        def service(url):
            if url.endswith('beerkezett'):
                return [{'azonosito':1}, {'azonosito':2}, None]
            if url.endswith('/1'):
                return {'uzenet':{'targy':'Valid'}}
            if url.endswith('/2'):
                raise HTTPError(url,status,'failure',{},None)
            return []
        with patch.object(kreta,'request',side_effect=service):
            status=503
            result=kreta.load()
            self.assertEqual(result['errors'],['Üzenetek'])
            self.assertEqual(result['rows'][0][2],'Valid')
            status=401
            with self.assertRaises(HTTPError):
                kreta.load()

    def test_callback_and_refresh(self):
        def service(url,form=None):
            if form:
                digest=hashlib.sha256(form['code_verifier'].encode()).digest()
                self.assertEqual(base64.urlsafe_b64encode(digest).decode().rstrip('='),query['code_challenge'][0])
                payload=base64.urlsafe_b64encode(json.dumps({'kreta:institute_code':'test'}).encode()).decode()
                return {'access_token':f'test.{payload}.test','expires_in':120}
            if url.endswith('beerkezett'):
                return [{'azonosito':1,'uzenet':{'szoveg':'teszt','targy':'Próba','kuldesDatum':'2026-01-01'}}]
            return [{'Tantargy':{'Nev':'Matek'},'Datum':'2026-01-01','SzamErtek':5}]
        with patch.object(kreta,'CLIENT','test'), patch.object(kreta,'request',side_effect=service), kreta.HTTPServer(('127.0.0.1',8766),kreta.Handler) as server, sync_playwright() as pw:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
                page=browser.new_page()
                page.set_default_timeout(4000)
                page.goto(kreta.ROOT)
                query=parse_qs(urlsplit(page.locator('a').get_attribute('href')).query)
                callback=kreta.ROOT+'/callback?state='
                self.assertEqual(page.request.get(callback+'bad&code=x').status,403)
                page.goto(callback+query['state'][0]+'&code=test')
                page.wait_for_selector('article h2')
                for button in page.locator('nav button').all():
                    button.click()
                    self.assertTrue(page.inner_text('article'))
                kreta.session['expires']=time.time()-1
                page.click('#refresh')
                page.wait_for_selector('a')
                self.assertNotIn('token',kreta.session)
                browser.close()
            finally:
                server.shutdown()
                thread.join()


if __name__ == '__main__':
    unittest.main()
