# Ürünlere göre hedef değerler ve kurallar

Dört ürünün hedefleri `common/sera_common/crops.py` dosyasında tutulur. Dijital ikiz, simülatör, panel,
hasat raporu ve varsayılan kurallar aynı tabloyu kullanır. Bir değeri değiştirince
`python tools/make_crop_rules.py` çalıştırın.

| Bölge · ürün | Sıcaklık (°C) | Kritik (°C) | Bağıl nem (%) | CO₂ (ppm) | pH |
|---|---|---|---|---|---|
| A · Domates | 18–26 | 29 | 60–80 | 400–1000 | 5,5–6,1 |
| B · Marul | 18–24 | 28 | 50–70 | 400–1000 | 5,6–6,0 |
| C · Biber | 18–25 | 27 | 65–85 | 400–900 | 5,5–6,0 |
| D · Çilek | 15–24 | 27 | 40–60 | 400–1500 | 5,5–6,0 |

## Değerlerin dayanağı

| Ürün | Dayanak | Bizim kararımız olan kısım |
|---|---|---|
| Domates | [OMAFA Pub. 836C](https://www.publications.gov.on.ca/store/20170501121/Free_Download_Files/302001.pdf): CO₂ verilirken havalandırma 26°C, 29°C üstünde çiçek zarar görür, CO₂ güneşli günde ~1000 ppm, çözelti pH 5,8. [Shamshiri vd. 2018](https://doi.org/10.1515/intag-2017-0005): çiçeklenme-meyve döneminde nem %60–80 | pH 5,8 için ±0,3 tolerans |
| Marul | [Kentucky CCD-CP-63](https://ccd.uky.edu/sites/default/files/2026-02/ccd-cp-63_hydrolettuce-updated_accessible.pdf): gündüz en çok 24°C, gece en çok 18°C, nem %50–70. [Rutgers](https://horteng.envsci.rutgers.edu/fhenv.htm): CO₂ 1000 ppm, pH 5,8 ± 0,2. [USDA ARS](https://ars.usda.gov/ARSUserFiles/50820500/GPRG/2004PublicationsandSummaries/MaximisingHydroponicLettuceYields.pdf): 28°C üstünden kaçının | – |
| Biber | [Alberta](https://www1.agric.gov.ab.ca/$department/deptdocs.nsf/all/opp2902): büyüme 21–23°C, gece 16–18°C, 25°C'de fotosentez düşmeye başlar, CO₂ 700–900 ppm, pH 5,5–6,0. [Alberta üretim sayfası](https://www.alberta.ca/production-of-sweet-bell-peppers): 27°C üstünde meyve tutumu azalır | Nem %65–85, kaynaktaki genel VPD aralığından (3–7 g/m³) 22°C için hesaplandı |
| Çilek | [Ohio State CEBPI](https://ohceac.osu.edu/CEBPI-Environment): gündüz 20–24°C, gündüz nem %40–60, CO₂ 1000–1500 ppm; [pH 5,5–6,0](https://ohceac.osu.edu/CEBPI-Fertigation). [Arizona](https://cales.arizona.edu/strawberry/Hydroponic_Strawberry_Information_Website/Env._Control.html): 15–27°C arasında fotosentez yüksek | Alt sınır 15°C (24 saat ortalaması ~18°C ve gece 10–12°C olduğu için gündüz alt sınırı düşük tutuldu) |

CO₂ alt sınırı 400 ppm dış hava düzeyidir. Değerler gündüz ve tam gelişmiş bitki içindir; çeşide, ışığa ve
büyüme dönemine göre değişir. Gerçek üretimde bir ziraat mühendisine doğrulatılmalıdır.

## Kurallar (her ürün için 8)

| Kural | Ne zaman | Ne yapar | Ne zaman bırakır | Öncelik |
|---|---|---|---|---|
| `<ürün>-sicaklik-kritik` | Kritik sıcaklığın üstü | Fan %100, kritik uyarı | Hedef üst sınırının altı | 5 |
| `<ürün>-sicaklik-yuksek` | Hedefin üstü, 10 sn | Fan %80 | Üst sınır − 2°C | 10 |
| `<ürün>-sicaklik-dusuk` | Hedefin altı, 10 sn | Isı veren lamba | Alt sınır + 1°C | 10 |
| `<ürün>-nem-dusuk` | Hedefin altı | Vana 45 sn | Süre dolunca | 10 |
| `<ürün>-nem-yuksek` | Hedefin üstü, 10 sn (sıcaklık alt sınırın üstündeyse) | Fan %80 | Üst sınır − 4 puan | 15 |
| `<ürün>-co2-yuksek` | Hedefin üstü, 10 sn | Fan %60 | Üst sınır − 100 ppm | 20 |
| `<ürün>-ph-aralik-disi` | Hedefin altı ya da üstü | Dozaj 10 sn | Süre dolunca | 30 |
| `<ürün>-co2-dusuk` | 350 ppm altı, 10 sn | Fan %60 (temiz hava) | 375 ppm üstü | 40 |

Fanı daha güçlü isteyen kural daha küçük öncelik sayısı alır; böylece hakem fanı gerekenden düşük güce
çekmez. Güçlü kural bırakınca fan, hâlâ aktif olan kuralın istediği güce iner.

**Bilinen sınır:** Serada ısıtıcı ve CO₂ tüpü yok. Isıtma için ısı veren lamba kullanılır; CO₂ düşükse fan
onu en fazla dış hava düzeyine çıkarabilir.
