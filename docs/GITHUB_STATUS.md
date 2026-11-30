# GitHub-ellenőrzés – 2026-11-28

## Kiadások és frissítés

- Aktuális Windows: [1.131](https://github.com/x10ilaci/SynoStream/releases/tag/v1.131), 5 ellenőrzött melléklettel.
- Aktuális Android: [0.5.33](https://github.com/x10ilaci/SynoStream/releases/tag/android-v0.5.33), 7 ellenőrzött melléklettel. A release APK nem debuggable és nem testOnly, a korábbi tanúsítvánnyal aláírt.
- A GitHub Latest Windows 1.131-ra mutat. Android külön csatornán marad.
- A nyilvános EXE és APK letöltési címe működik. A fájlméretek és a GitHub által tárolt SHA256-értékek egyeznek a helyi ellenőrzött csomagokkal. Mindkét kiadási tag az ellenőrzött fordítási commitra mutat.
- Mindkét online frissítési leíró pontosan egyezik a kiadási mellékletével. A magyar és angol főoldal letöltőgombjai az aktuális verziókra mutatnak.

## CI és forrás

A [Windows 1.131 kiadási futása](https://github.com/x10ilaci/SynoStream/actions/runs/46171669045) sikeres: forráselőzmény-ellenőrzés, verzióellenőrzés, regressziós tesztek, Android kiadási előellenőrzés, fordítás és csomagvizsgálat. Az előző három friss futás is sikeres; a régebbi sikertelen futások megmaradnak történeti adatokként.

A kiadás előtt helyben 978 Windows-teszt és 38 Android kiadási Python-teszt sikeres, 6 Windows-teszt környezeti feltételek miatt kihagyva. A release APK-hoz 673 JVM-teszt és lintRelease is sikeres. A Git-előzmény és a terjesztési csomagok adatvédelmi ellenőrzése sikeres.

## Talált és javított eltérések

- A fejlesztői útmutató törölt indítófájlra hivatkozott. Most a release_version.txt alapján választja az aktuális belépőfájlt.
- A Windows tesztparancsa az Android Python-teszteket is rossz munkakönyvtárból gyűjtötte. A dokumentált parancs most kifejezetten a tests könyvtárat futtatja.
- Az Android ellenőrzési oldal és a legutóbbi teszteredmények oldala elavult verziót mutatott. Az aktuális eredmények külön szerepelnek; a történeti jelentések megmaradtak.
- Az Android 0.5.18, 0.5.19, 0.5.20, 0.5.22 és 0.5.23 APK-ját letöltve a manifest hibakereshető buildet igazolt. Ezek a kiadások nem nyilvános, egyértelműen jelölt archív piszkozatba kerültek. A fájlok és tagek nem lettek törölve vagy átírva; a friss, nem gyorsítótárazott nyilvános letöltési kérések már nem szolgálják ki az APK-kat. A meglévő telepítések a jelenlegi aláírással tovább frissíthetők.
- A Dependabot sebezhetőségi értesítések ki voltak kapcsolva; most be vannak kapcsolva. Automatikus kódmódosító frissítést nem kapcsoltunk be.

A korábban nyilvános letöltési linkek gyorsítótárazott átirányítása rövid ideig még működhet; az ellenőrzéskor ezt is tapasztaltuk. A visszavonás a kiadások nyilvános státuszát változtatta meg, nem távoli gépeken már meglévő másolatokat.

## Beállítások és ellenőrzési határok

A privát sérülékenység-bejelentés, a secret scanning és a push protection be van kapcsolva. Az ellenőrzéskor nem volt nyitott secret-scanning riasztás. Az Actions alapértelmezett jogosultsága csak olvasás; a kiadási workflow külön kér írási jogot.

A főágon nincs kötelező PR-védelem, és nincs CodeQL-elemzés. Ezek a jelenlegi karbantartási folyamat beállításai, nem sikeresen lefuttatott ellenőrzések. A frissen bekapcsolt függőségi elemzés még új riasztásokat adhat. A GitHub közösségi profil pontszáma nem hibamentességi vagy biztonsági minősítés.

Ez a jelentés a fenti GitHub-beállításokra és kiadási ellenőrzésekre vonatkozik. Nem jelent teljes kódbiztonsági auditot, vírusvédelmi minősítést vagy fizikai eszközön végzett új alkalmazástesztet. A Windows EXE továbbra sincs Authenticode-aláírással ellátva; az Android tanúsítványának történeti neve változatlan. Részletek: [kiadási és aláírási politika](../CODE_SIGNING_POLICY.md).
