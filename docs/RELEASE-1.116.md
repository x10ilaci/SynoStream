# SynoStream 1.116 / Android 0.5.32

A filmes plakátnézet új, néma plakátragasztó easter egget kapott. A jóváhagyott figurát valódi térbeli modellből előre rendereltük: a karok vállból mozognak, a fordulás térbeli, a nagyobb simító minden képkockában teljesen látszik. A két platform ugyanazt a 244 helyi képkockát használja; nincs futás közbeni 3D vagy új függőség.

A jelenet 10 perc inaktivitás után indulhat, 10 másodpercig tart. Aktivitás megszakítja; háttérben, lejátszás vagy párbeszédablak alatt tiltott. Windowson az aktív filmes nézetben gyors L E G O vagy a négy gomb együttes lenyomása indítja a próbát. Látható filmplakát szükséges. A NAS- és lejátszási logika ebben a fejlesztésben nem változott.

## Letöltés

- [Windows kiadás: EXE, ZIP és forrás](https://github.com/x10ilaci/SynoStream/releases/tag/v1.116)
- [Android kiadás: release APK és forrás](https://github.com/x10ilaci/SynoStream/releases/tag/android-v0.5.32)

## Ellenőrzés

A teljes Windows-regresszió 978 sikeres és 6 környezetfüggően kihagyott teszttel zárult. Ezen belül 40 célzott Windows-teszt az új funkciót ellenőrzi. 673 Android JVM-teszt, 38 Android kiadási Python-teszt és Android lintRelease sikeres. A képkockák egyezése, átlátszósága és levágásmentessége ellenőrzött. A csomagolt EXE offscreen és natív Windows módban elkülönített tesztprofillal elindult. Az APK nem debuggable és nem testOnly, aláírása a korábbi hivatalos verziókéval egyezik. A csomagok, forrás és Git-előzmény adatvédelmi vizsgálatot kapnak a publikálás előtt.

Ebben a körben fizikai Android-készülék, valódi 10 perces kivárás, képernyőzár/alvás és többmonitoros DPI-váltás nem volt tesztelve. Élő NAS-teszt nem történt. Részletek és módosított fájlok: [PLAKATRAGASZTO_ELLENORZES.txt](../PLAKATRAGASZTO_ELLENORZES.txt).
