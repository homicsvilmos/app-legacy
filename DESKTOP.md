# Firka asztali nézet

A [bemutató HTML](refilc/assets/desktop/index.html) letöltve, böngészőben megnyitva mintaadatokat mutat. A saját adataidhoz a módosított mobilappot kell lefordítani és telepíteni. Az eredeti kiadásban nincs asztali gomb.

A mobilon nyisd meg az Üzenetek oldalt, frissítsd lehúzással, majd nyomd meg a monitor ikont. A nézet a kiválasztott fiók telefonon mentett adatait olvassa. A böngészőben nincs külön KRÉTA-belépés, levélküldés vagy csatolmányletöltés.

## Offline

Válaszd az Offline HTML mentése opciót és vidd át a fájlt a saját gépedre. Nyisd meg böngészőben. A mentés nem frissül. A fájl titkosítatlanul tartalmazza a bejövő üzeneteket, csatolmányneveket, jegyeket, órarendet, házikat, dolgozatokat és hiányzásokat. Ne tedd közzé, használat után töröld.

## USB

1. Csatlakoztasd a saját gépedhez a feloldott telefont. Válaszd az USB-kapcsolatot. Hagyd az appot előtérben.
2. iPhone esetén a libusbmuxd iproxy segédprogramjával futtasd az `iproxy 8765:8765` parancsot. Régebbi kiadásoknál `iproxy 8765 8765` lehet a szintaxis. Androidon engedélyezett USB-hibakeresés mellett használd az `adb forward tcp:8765 tcp:8765` parancsot.
3. Nyisd meg a http://127.0.0.1:8765 címet és írd be a telefonon látható nyolc számjegyet. Öt hibás próbálkozás után indíts új kapcsolatot.
4. A böngésző 30 másodpercenként újraolvassa a telefon helyi adatait. A levelek listája a telefon Üzenetek oldalán kétpercenként frissül. A többi nézet a mobilapp legutóbbi szinkronját mutatja.
5. A böngészőben nyomj Bezárást, a telefonon Leállítást. Állítsd le az iproxyt vagy futtasd az `adb forward --remove tcp:8765` parancsot.

## Telefonos ellenőrzés

Engedélyezd az értesítéseket és a háttérfrissítést. Az aktív fióknál nyisd meg az üzeneteket, majd küldess magadnak egy új levelet. Ellenőrizd a lehúzásos frissítést és a háttérből visszatérést is. A háttérben az operációs rendszer időzíti az ellenőrzést. Az első ellenőrzés korábbi adatok nélkül csak rögzíti az aktuális állapotot. Ez nem azonnali push szolgáltatás.

## Fejlesztői tesztek

A gyökérből futtasd a `python tests/desktop.py` parancsot Dart SDK, Python Playwright és Chromium mellett. A CHROMIUM változóval külön böngésző adható meg. A mobilprojekt függőségeinek telepítése után a levélbetöltő próbája `dart --enable-asserts --packages=refilc/.dart_tool/package_config.json tests/mailbox.dart`.
