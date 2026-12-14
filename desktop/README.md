# KRÉTA böngészőből

## Telefon nélkül

A helyi Python 3.10+ szerverhez a KRÉTA szolgáltató által engedélyezett nyilvános OAuth kliens kell. A visszatérési cím pontosan `http://127.0.0.1:8766/callback`. Az engedélyezési kódos folyamat PKCE S256-ot, a mobilapp két olvasott API-jának jogosultságát és az intézménykódot tartalmazó JWT-t igényel. A projekt mobilos azonosítójához eltérő visszatérési cím tartozik. A repó nem tartalmaz működő asztali kliensazonosítót.

PowerShellben a projekt gyökeréből:

```powershell
$env:KRETA_CLIENT_ID = "az engedélyezett kliensazonosító"
py desktop/kreta.py
```

Linuxon: `KRETA_CLIENT_ID="az engedélyezett kliensazonosító" python3 desktop/kreta.py`.

A megnyíló oldalon kattints a belépésre. Csak az idp.e-kreta.hu oldalon add meg az adataidat. A helyi kiszolgáló egy felhasználóra készült, csak saját, megbízható gépen használd. A munkamenet memóriában marad. A Bezárás gomb a helyi munkamenetet törli. Használat után állítsd le Ctrl+C-vel a szervert. Lejárat után új belépés kell.

## Telefonnal

A módosított mobilapp [USB-nézete](../DESKTOP.md) külön kliensazonosító nélkül is használja a telefon belépését. A PIN megadása után, a Frissítés gombbal és kétpercenként a mobilapp új adatokat kér a KRÉTA-tól. 15 másodpercen belüli ismétléskor a legutóbbi eredményt adja vissza. A hibás nézetek nevét az oldalsáv jelzi. Az offline HTML továbbra is pillanatkép.
