# GitHub-ellenőrzés – 2026-11-30

## Kiadások

- Windows: [1.131](https://github.com/x10ilaci/SynoStream/releases/tag/v1.131), EXE, ZIP, forrás és ellenőrzőösszegek.
- Android: [0.5.33](https://github.com/x10ilaci/SynoStream/releases/tag/android-v0.5.33), nem hibakereshető release APK, a korábbi aláíró tanúsítvánnyal.
- A főoldal magyar és angol letöltőgombjai az aktuális csomagokra mutatnak. A Windows és Android külön frissítési csatornát használ.

## Tényleges helyi ellenőrzések

- 1115 Windows-teszt sikeres; 6 környezeti feltétel miatt kihagyva.
- 679 Android JVM-teszt, lintRelease és 38 kiadási Python-teszt sikeres.
- APK-manifest, verziókód, aláírás, fordítási commit és SHA256 ellenőrizve.
- A csomagolt EXE elindítása natív Windows és képernyő nélküli ellenőrzési módban sikeres.
- A terjesztési csomagok és a nyilvános forrás adatvédelmi ellenőrzése sikeres.

Az automatizált [kiadási futás részletes eredménye itt olvasható](https://github.com/x10ilaci/SynoStream/actions/runs/46411572789).

Ez kiadási ellenőrzés, nem teljes biztonsági audit vagy vírusvédelmi minősítés. Ebben a körben új fizikai Android-eszközös vagy élő NAS-teszt nem történt. A Windows EXE Authenticode-aláírás nélküli; a release APK ellenőrzése nem garantál Play Protect-jóváhagyást.
