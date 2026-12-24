"""İkizin komutları denetlediği iki yer: komut ÖNCESİ koruma, komut SONRASI doğrulama.

Her ikisi de aktüatör türüne göre seçilen küçük fonksiyonlardır (Strategy). Yeni bir cihaz
türü eklemek için bu iki sözlüğe bir satır eklemek yeter; model.py değişmez.
"""
from dataclasses import dataclass

# Hedef aralıkları ürüne göre değişir; çağıran bölgenin aralıklarını verir: ranges_of(zone)
Ranges = dict[str, tuple[float, float]]

# --- Komut koruması (twin-guard) ----------------------------------------------------
# Sadece ON/SET komutlarına bakılır; OFF her zaman güvenlidir.
# Ortalama değil min/max kullanılır: kural motoru TEK bir sensör eşik dışındaysa da tetiklenir,
# o yüzden "bütün sensörler zaten iyi durumda" diyemiyorsak komutu engellemeyiz.
# Böylece koruma, doğru veriyle tetiklenmiş bir kural komutunu asla reddetmez.


def _valve(agg: dict, rng: Ranges) -> str | None:
    h = agg.get("humidity")
    if h and h["min"] >= rng["humidity"][1]:
        return f"nem zaten yüksek (en düşük %{h['min']:.0f}), vana açılmadı"
    return None


def _fan(agg: dict, rng: Ranges) -> str | None:
    t, c = agg.get("temperature"), agg.get("co2")
    if t and c and t["max"] < rng["temperature"][0] and c["max"] < rng["co2"][1]:
        return f"sera soğuk ({t['max']:.1f}°C) ve CO₂ normal, fan çalıştırılmadı"
    return None


def _doser(agg: dict, rng: Ranges) -> str | None:
    p = agg.get("ph")
    lo, hi = rng["ph"]
    if p and lo <= p["min"] and p["max"] <= hi:
        return f"pH zaten aralıkta ({p['min']:.2f}–{p['max']:.2f}), dozaj yapılmadı"
    return None


GUARDS = {"valve": _valve, "fan": _fan, "doser": _doser}  # lamba: ışık sensörü yok, koruma yok

# Güvenli durum: bölge "kör" kalınca (taze sensör verisi yok) kapatılan cihazlar.
# Su ve kimyasal veren cihazlar körlemesine çalışmamalı; fan ve lamba zarar vermez, olduğu gibi kalır.
SAFE_OFF_KINDS = ("valve", "doser")


def guard(kind: str, action: str, agg: dict, rng: Ranges) -> str | None:
    """Komut mantıksızsa reddetme gerekçesini, değilse None döner."""
    if action == "OFF" or kind not in GUARDS:
        return None
    return GUARDS[kind](agg, rng)


# --- Manuel mod gözetimi (twin-takeover) ----------------------------------------------
def manual_problem(kind: str, state: str, level: float, agg: dict, rng: Ranges) -> str | None:
    """MANUEL'deki cihaz bölgeyi hedef dışında bırakıyorsa açıklamasını, değilse None döner.

    İki durum: (1) değer hedef dışında ve onu düzeltecek cihaz kapalı, (2) cihaz açık unutulmuş ve
    değeri hedefin öbür tarafına itiyor. Kullanıcı doğru cihazı açmışsa sorun yoktur, karışılmaz."""
    avg = {s: a["avg"] for s, a in agg.items()}
    t, h, c, p = (avg.get(s) for s in ("temperature", "humidity", "co2", "ph"))
    (t_lo, t_hi), (h_lo, h_hi) = rng["temperature"], rng["humidity"]
    c_hi, (p_lo, p_hi) = rng["co2"][1], rng["ph"]
    on = state == "ON"
    if kind == "valve":
        if h is not None and not on and h < h_lo:
            return f"nem %{h:.0f} (hedef en az %{h_lo:.0f}) ama vana kapalı"
        if h is not None and on and h > h_hi:
            return f"nem %{h:.0f} (hedef en çok %{h_hi:.0f}) ama vana hâlâ açık"
    elif kind == "fan":
        weak = not on or level < 50
        if t is not None and weak and t > t_hi:
            return f"sıcaklık {t:.1f}°C (hedef en çok {t_hi:.0f}°C) ama fan {'düşük güçte' if on else 'kapalı'}"
        if c is not None and weak and c > c_hi:
            return f"CO₂ {c:.0f} ppm (hedef en çok {c_hi:.0f}) ama fan {'düşük güçte' if on else 'kapalı'}"
        if h is not None and weak and h > h_hi:
            return f"nem %{h:.0f} (hedef en çok %{h_hi:.0f}) ama fan {'düşük güçte' if on else 'kapalı'}"
        if t is not None and on and t < t_lo and (c is None or c <= c_hi):
            return f"sıcaklık {t:.1f}°C (hedef en az {t_lo:.0f}°C) ama fan hâlâ açık"
    elif kind == "lamp":
        if t is not None and on and t > t_hi:
            return f"sıcaklık {t:.1f}°C (hedef en çok {t_hi:.0f}°C) ama ısı veren lamba açık"
        if t is not None and not on and t < t_lo:
            return f"sıcaklık {t:.1f}°C (hedef en az {t_lo:.0f}°C) ama ısı veren lamba kapalı"
    elif kind == "doser" and p is not None and not on and not p_lo <= p <= p_hi:
        return f"pH {p:.2f} (hedef {p_lo}–{p_hi}) ama dozaj pompası kapalı"
    return None


# --- Sonuç doğrulama (twin-verify) --------------------------------------------------
@dataclass(frozen=True)
class Effect:
    """Cihaz açılınca beklenen etki: sensörlerden en az biri bu yönde en az bu kadar değişmeli."""
    sensors: tuple[str, ...]
    direction: int          # +1 artmalı, -1 azalmalı, 0 hedefe (aralığın ortasına) yaklaşmalı
    min_delta: float
    text: str


EFFECTS = {
    "valve": Effect(("humidity",), +1, 2.0, "nem artmalıydı"),
    "fan": Effect(("temperature", "co2"), -1, 0.5, "sıcaklık ya da CO₂ düşmeliydi"),
    "doser": Effect(("ph",), 0, 0.1, "pH hedefe yaklaşmalıydı"),
    # lamba: ışık sensörü olmadığı için doğrulanamıyor
}


def _target(sensor: str, rng: Ranges) -> float:
    lo, hi = rng[sensor]
    return (lo + hi) / 2


def baseline(kind: str, agg: dict) -> dict[str, float]:
    """Komut anındaki değerler (sonra karşılaştırmak için)."""
    eff = EFFECTS.get(kind)
    if not eff:
        return {}
    return {s: agg[s]["avg"] for s in eff.sensors if s in agg}


def effect_seen(kind: str, before: dict[str, float], agg: dict, rng: Ranges) -> bool | None:
    """True: etki görüldü, False: görülmedi, None: karar verilemez (veri yok)."""
    eff = EFFECTS[kind]
    judged = False
    for s, b in before.items():
        if s not in agg:
            continue
        lo, hi = rng[s]
        if (eff.direction > 0 and b >= hi) or (eff.direction < 0 and b <= lo):
            continue   # değer zaten sınırdaydı: değişmemesi arıza değildir
        judged = True
        now = agg[s]["avg"]
        if eff.direction == 0:
            change = abs(b - _target(s, rng)) - abs(now - _target(s, rng))   # hedefe ne kadar yaklaştı
        else:
            change = (now - b) * eff.direction
        if change >= eff.min_delta:
            return True
    return False if judged else None
