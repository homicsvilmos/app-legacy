"""Loopback-only desktop client. Requires an approved public OAuth client."""
import base64
import hashlib
import json
import os
import re
import secrets
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError

HOST = '127.0.0.1:8766'
ROOT = 'http://' + HOST
IDP = 'https://idp.e-kreta.hu/connect/'
MAIL = 'https://eugyintezes.e-kreta.hu/api/v1/kommunikacio/postaladaelemek/'
CLIENT = os.getenv('KRETA_CLIENT_ID')
HTML = (Path(__file__).resolve().parents[1]/'refilc/assets/desktop/index.html').read_text()
session = {}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, form=None):
    headers = {'Accept': 'application/json'}
    if form is None:
        headers['Authorization'] = 'Bearer ' + session['token']
    req = Request(url, urlencode(form).encode() if form else None, headers)
    with build_opener(NoRedirect()).open(req, timeout=10) as response:
        return json.load(response)


def load():
    now = datetime.now()
    monday = (now - timedelta(days=now.weekday())).date()
    base = 'https://' + session['school'] + '.e-kreta.hu/ellenorzo/V3/Sajat/'
    routes = {
        'Üzenetek': MAIL + 'beerkezett',
        'Órarend': base + 'OrarendElemek?' + urlencode(dict(datumTol=monday, datumIg=monday+timedelta(days=6))),
        'Jegyek': base + 'Ertekelesek',
        'Házi feladat': base + 'HaziFeladatok?datumTol=' + str(now.date()-timedelta(days=30)),
        'Dolgozatok': base + 'BejelentettSzamonkeresek',
        'Hiányzások': base + 'Mulasztasok',
    }
    partial = set()
    deadline = time.monotonic() + 38
    def section(name):
        rows = []
        def add(*values):
            rows.append([name]+[str(v if v is not None else '') for v in values])
        items = request(routes[name])
        if not isinstance(items, list):
            raise ValueError()
        for x in items:
            if not isinstance(x,dict):
                partial.add(name)
                continue
            subject = (x.get('Tantargy') or {}).get('Nev') or x.get('TantargyNeve')
            if name == 'Üzenetek':
                if not str(x.get('azonosito','')).isdecimal():
                    partial.add(name)
                    continue
                key = str(x['azonosito'])
                m = x.get('uzenet') or {}
                if not isinstance(m,dict):
                    m = {}
                if m.get('szoveg') is None:
                    if key not in session['messages']:
                        try:
                            if time.monotonic() > deadline:
                                raise TimeoutError()
                            detail = request(MAIL+key)['uzenet']
                            if not isinstance(detail,dict):
                                raise ValueError()
                            session['messages'][key] = detail
                        except (OSError, KeyError, TypeError, ValueError) as exc:
                            if isinstance(exc,HTTPError) and exc.code == 401:
                                raise
                            partial.add(name)
                            m = dict(m, szoveg='A levél nem tölthető be. Próbáld újra a frissítést.')
                    m = session['messages'].get(key, m)
                add(m.get('kuldesDatum'), m.get('targy'), m.get('feladoNev'), m.get('szoveg'))
            elif name == 'Órarend':
                add(x.get('KezdetIdopont'), subject or x.get('Nev'), x.get('TeremNeve'), x.get('TanarNeve'))
            elif name == 'Jegyek':
                add(x.get('KeszitesDatuma'), subject, x.get('SzamErtek') or x.get('SzovegesErtek'), x.get('Tema'))
            elif name == 'Házi feladat':
                add(x.get('HataridoDatuma'), subject, x.get('RogzitoTanarNeve'), x.get('Szoveg'))
            elif name == 'Dolgozatok':
                add(x.get('Datum'), subject, x.get('RogzitoTanarNeve'), x.get('Temaja'))
            else:
                add(x.get('Datum'), subject, x.get('IgazolasAllapota'), x.get('RogzitoTanarNeve'))
        return rows
    errors = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for name, result in {n: pool.submit(section,n) for n in routes}.items():
            try:
                session['cache'][name] = result.result()
            except HTTPError as exc:
                if exc.code == 401:
                    raise
                errors.append(name)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                errors.append(name)
    return dict(rows=sum(session['cache'].values(), []), errors=sorted(set(errors) | partial), time=now.isoformat())


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Never log authorization codes.

    def reply(self, body='', status=200, location=None, mime='text/html'):
        self.send_response(status)
        for k,v in {'Cache-Control':'no-store','Referrer-Policy':'no-referrer',
                    'X-Frame-Options':'DENY','Content-Type':mime+'; charset=utf-8'}.items():
            self.send_header(k,v)
        if location:
            self.send_header('Location',location)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        if self.headers.get('Host') != HOST:
            return self.reply(status=403)
        url = urlsplit(self.path)
        q = parse_qs(url.query)
        try:
            if url.path == '/callback':
                if not session.get('state') or not secrets.compare_digest(session['state'], q['state'][0]):
                    return self.reply(status=403)
                session.pop('state')
                if 'error' in q or 'code' not in q:
                    session.clear()
                    return self.reply('A KRÉTA nem engedélyezte a belépést. <a href="/">Újra</a>',400)
                res = request(IDP+'token',dict(client_id=CLIENT,code=q['code'][0],
                    grant_type='authorization_code',code_verifier=session.pop('verifier'),
                    redirect_uri=ROOT+'/callback'))
                token = res['access_token']
                school = json.loads(base64.urlsafe_b64decode(token.split('.')[1]+'==='))['kreta:institute_code']
                if not re.fullmatch('[a-zA-Z0-9-]{1,63}', school):
                    raise ValueError()
                session.update(token=token,school=school,expires=time.time()+int(res['expires_in'])-10,
                               key=secrets.token_urlsafe(32),cache={},messages={})
                return self.reply(status=303,location=ROOT)
            if time.time() >= session.get('expires',0):
                if 'token' in session:
                    session.clear()
                if url.path != '/':
                    return self.reply(status=401)
                session.clear()
                session.update(state=secrets.token_urlsafe(32),verifier=secrets.token_urlsafe(48))
                challenge = base64.urlsafe_b64encode(hashlib.sha256(session['verifier'].encode()).digest()).decode().rstrip('=')
                link = IDP+'authorize?'+urlencode(dict(client_id=CLIENT,redirect_uri=ROOT+'/callback',
                    response_type='code',state=session['state'],code_challenge_method='S256',
                    code_challenge=challenge,scope='kreta-ellenorzo-webapi.public kreta-eugyintezes-webapi.public'))
                return self.reply('<meta charset=utf-8><title>Firka</title><h1>Firka</h1><a href="'+link+'">Belépés a KRÉTA felületén</a>')
            if url.path == '/':
                page = HTML.replace("if(version===v){lock();","if(version===v){$('#mode').textContent='Kapcsolati hiba';return;")
                page = page.replace('else{lock();setInterval', 'else{pin='+json.dumps(session['key'])+';refresh();setInterval')
                page = page.replace("$('#lock').onclick=lock", """$('#lock').onclick=async()=>{await fetch('/logout',{headers:{'X-Firka-Pin':pin}});location.replace('/')}""")
                return self.reply(page)
            if not secrets.compare_digest(self.headers.get('X-Firka-Pin',''),session['key']):
                return self.reply(status=403)
            if url.path == '/logout':
                session.clear()
                return self.reply()
            if url.path == '/data':
                return self.reply(json.dumps(load()),mime='application/json')
            return self.reply(status=404)
        except HTTPError as exc:
            if exc.code == 401:
                session.clear()
            return self.reply('KRÉTA hozzáférési hiba. <a href="/">Újra</a>',401 if exc.code==401 else 502)
        except (KeyError, IndexError, TypeError, ValueError, OSError):
            return self.reply('Sikertelen kapcsolódás. <a href="/">Újra</a>',502)


if __name__ == '__main__':
    if not CLIENT:
        raise SystemExit('Hiányzik az engedélyezett KRETA_CLIENT_ID. Lásd desktop/README.md')
    with HTTPServer(('127.0.0.1',8766),Handler) as server:
        print(ROOT)
        webbrowser.open(ROOT)
        server.serve_forever()
