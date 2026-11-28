# SynoStream 1.114

- Javítva az L+E+G+O előhívás valódi Windows-bemenetnél jelentkező azonnali megszakadása.
- A Windows utolsó bemeneti időbélyegének és a Qt billentyűfelengedési eseményeinek sorrendeltérése nem szakítja meg a jelenetet.
- Valódi, az operációs rendszeren keresztül érkező billentyűeseményekkel ellenőrizve; új regressziós teszt a késleltetett Qt-eseménykézbesítésre.
- A normál felhasználói esemény továbbra is azonnal megszakít. Az alkalmazáson kívüli bemenet felismerésénél rövid eseménykézbesítési türelmi idő van.
- Androidon nincs változtatás; a legutóbbi Android-csomag 0.5.31.
