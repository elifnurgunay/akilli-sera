"""Bölge → ürün profili: her ürünün hedef aralıkları. Tüm modüller hedefi buradan okur.

Dijital ikiz (sağlık, komut denetimi, manuel gözetim), simülatör (normal koşul), API (panelin gösterdiği
hedefler) ve varsayılan kurallar (tools/make_crop_rules.py) aynı tabloyu kullanır. Veritabanındaki
zone_targets tablosu da buradan üretilir. Bir değeri değiştirince: python tools/make_crop_rules.py

Değerler gündüz koşulu içindir. Kaynaklar (ayrıntı: docs/URUN-DEGERLERI.md):
  Domates: OMAFA Pub. 836C (sıcaklık, CO2, pH); Shamshiri vd. 2018, Tablo 4 (nem)
  Marul:   Univ. of Kentucky CCD-CP-63; Mattson 2016 (Cornell); Rutgers (CO2, pH 5,8 ± 0,2)
  Biber:   Alberta Agriculture, Management of the Greenhouse Environment (nem: VPD 3-7 g/m3'ten hesap)
  Çilek:   Ohio State Univ. CEBPI (nem, CO2, pH); Univ. of Arizona (sıcaklık)
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class CropProfile:
    zone: str
    crop: str
    slug: str                                    # kural id'lerinin başı
    ranges: dict[str, tuple[float, float]]       # sensör türü -> (alt, üst) hedef
    temp_critical: float                         # bu sıcaklığın üstü verime/çiçeğe zarar verir
    irrigation_sec: int = 45                     # nem düşünce vana kaç sn açılsın


CROPS: dict[str, CropProfile] = {p.zone: p for p in (
    CropProfile("zone-A", "Domates", "domates", {
        "temperature": (18.0, 26.0), "humidity": (60.0, 80.0), "co2": (400.0, 1000.0), "ph": (5.5, 6.1)},
        temp_critical=29.0),
    CropProfile("zone-B", "Marul", "marul", {
        "temperature": (18.0, 24.0), "humidity": (50.0, 70.0), "co2": (400.0, 1000.0), "ph": (5.6, 6.0)},
        temp_critical=28.0),
    CropProfile("zone-C", "Biber", "biber", {
        "temperature": (18.0, 25.0), "humidity": (65.0, 85.0), "co2": (400.0, 900.0), "ph": (5.5, 6.0)},
        temp_critical=27.0),
    CropProfile("zone-D", "Çilek", "cilek", {
        "temperature": (15.0, 24.0), "humidity": (40.0, 60.0), "co2": (400.0, 1500.0), "ph": (5.5, 6.0)},
        temp_critical=27.0),
)}

# Profili olmayan (yeni eklenmiş) bölge için genel aralık
DEFAULT_RANGES: dict[str, tuple[float, float]] = {
    "humidity": (50.0, 80.0), "temperature": (18.0, 28.0), "co2": (400.0, 1200.0), "ph": (5.5, 6.5)}


def ranges_of(zone: str) -> dict[str, tuple[float, float]]:
    """Bölgedeki ürünün hedef aralıkları: {"temperature": (18.0, 26.0), ...}"""
    profile = CROPS.get(zone)
    return profile.ranges if profile else DEFAULT_RANGES
