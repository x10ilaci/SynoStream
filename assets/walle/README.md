A letölthető csomag három ZIP-ből áll. Mindhármat ugyanabba a mappába csomagold ki; azonos WALLE_HQ alkönyvtárba kerülnek. A képkockák változatlan minőségűek. A videóelőnézet nem része ennek a változatnak.

# WALL·E – 15 másodperces HQ változat

A jelenet 15 másodperc hosszú, 24 fps, 360 időzített képkockával.
WALL·E lassabban érkezik és távozik, nagyobb méretben jelenik meg,
a kameranézet pedig jobban mutatja az arcát és a szemeit.

A be- és kigördülésnél a test iránya 8 fokkal közelebb áll a képernyőn látható
haladási irányhoz. Beérkezéskor a fej kamera felé fordulása is 8 fokkal kisebb.
A korrekció az ütközés előtt finoman visszaáll a gombhoz igazított pózra.
A gombbal végzett mozgás megmarad.

## Képminőség

- A 3D figura forrásrenderje 704 × 704, a korábbi 352 × 352 helyett.
- A robot alap megjelenítési magassága 200 logikai pixel a 1280 × 720-as példában.
- A videó 1920 × 1080, a böngészős előnézet kétszeres rajzfelületet használ.
- A teljesen azonos 3D pózok ugyanarra a veszteségmentes PNG-re hivatkoznak;
  a 360 bejegyzést nem szükséges 360 külön képként betölteni.

## Megtekintés

- `Megnyitas.html`: a teljes csomag kibontása után megnyitható, tekerhető előnézet.

## Időzítés

- 0–5 mp: lassabb begurulás.
- 5–6,3 mp: ütközés, megtorpanás és lenézés a gombra.
- 6,3–7,8 mp: a kéz odanyúl a megdőlt gombhoz.
- 7,8–10,2 mp: a gomb kézzel történő visszaigazítása.
- 10,2–12 mp: elengedés és megfordulás.
- 12–15 mp: lassabb elgurulás.

## Beépítés

A teljes látható alkalmazásablak a játéktér (`coordinate_space: window_client`).
A robot képsora és a gomb pillanatképének mozgatása külön réteg.
A gomb és a bemutató háttérképe nincs beleégetve a robot PNG-ibe.

A `scene.js` a jóváhagyott mozgás és méretezés referenciája. A robot méretét
ebben a változatban a kívánt karaktermagasság adja, nem a gomb magassága.
A `foot` és `grip` pontokkal a kéz érintkezése továbbra is pontos marad.
A méretezés és az érintkezés alapja a `neutral_frame` által megadott állapot;
a `reference_actor_pixels` a megjelenítési magasság állandó viszonyítási alapja.
A kerekeknek és a fejnek a mozgása a 3D renderelt képek része.

Az animációhoz olyan látható felületelemet válassz, amely mellett a legalább
160 logikai pixel magas figura elfér, és amely fölött és alatt is van hely.
A `stateAt` eredményének `eligible` mezője jelzi, hogy a figura elfér-e.
Ha nem fér el, válassz másik alkalmas látható elemet vagy másik visual componentset;
ne zsugorítsd ismét alig felismerhető méretűre a karaktert.

A `crop` értékek a körbevágott PNG-t az eredeti 704 × 704-es rajzfelülethez
viszonyítják. A PNG-ket a `foot` ponthoz igazítva rajzold. Aktuális index:
min(359, floor(eltelt_másodperc × 24)).

Használj jó minőségű kicsinyítést és fájlnév szerinti közös képkocka-cache-t.
A képek aszinkron előkészítése ne blokkolja a felületet; az azonos fájlnevek
ugyanarra a dekódolt képre hivatkozzanak. Futás közbeni Blender nem szükséges.

A csomag `settings_button.png` képe csak az előnézethez készült. Az alkalmazásban
minden indításkor az aktuális valódi gombot rögzítsd, az aktuális téma,
felirat és DPI figyelembevételével. A gomb téglalapját az ablak fölötti
átlátszó animációs réteg koordinátáira kell átvezetni.

Az eredeti widget helye, mérete és helyfoglalása maradjon meg; csak a
pillanatkép mozogjon. Az eredeti gomb festését vagy átlátszóságát ideiglenesen
módosítsd, ne távolítsd el a layoutból. Megszakításkor és befejezéskor az eredeti
megjelenés maradéktalanul álljon vissza. A réteg engedje át a felhasználói
eseményeket; felhasználói interakció vagy ablakméret-váltás szakítsa meg a
jelenetet, és azonnal állítsa vissza az eredeti gombot.

Az 5 perces automatikus indítás maradjon változatlan. Ennek a jelenetnek
a hosszát az új metaadat `duration: 15` értéke adja; a többi visual components
időtartamát ez a változtatás nem érinti.

Credit: WALL·E model: Juliestrator (CC BY 4.0). Részletek: MODEL_CREDITS.md.
