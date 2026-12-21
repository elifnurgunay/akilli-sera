"""Ürün profillerinden (sera_common/crops.py) varsayılan kuralları ve veritabanı hedeflerini üretir.

python tools/make_crop_rules.py          # rules/default.json ve migration dosyasını yazar
python tools/make_crop_rules.py --check  # dosyalar güncel mi? (testler bunu kullanır)

Üretilen kurallar başlangıç setidir; panelden değiştirilebilir. Bu araç çalışan veritabanındaki
düzenlenmiş kurallara dokunmaz.
"""
import json
import sys
from pathlib import Path

from sera_common.crops import CROPS, CropProfile

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "modules/rule_engine/rules/default.json"
MIGRATION = ROOT / "infra/timescaledb/migrations/2026-12-22-urun-kurallari.sql"
OLD_IDS = ("co2-critical", "drought-open-valve", "heat-fan-on", "ph-out-of-range")

CO2_LOW, CO2_LOW_RELEASE = 350, 375      # dış havanın altı: havalandırma ancak dış hava düzeyine çıkarabilir


def _cond(sensor: str, op: str, value: float) -> dict:
    return {"sensor": sensor, "op": op, "value": int(value) if float(value).is_integer() else round(value, 2)}


def _alert(severity: str, message: str) -> dict:
    return {"alert": {"severity": severity, "message": message}}


def _hysteresis(p: CropProfile, name: str, desc: str, prio: int, when: dict, release: dict, cmd: dict,
                alert: dict, for_sec: int = 10) -> dict:
    return {"id": f"{p.slug}-{name}", "description": desc, "enabled": True, "zone": p.zone, "priority": prio,
            "cooldownSec": 30, "forSec": for_sec, "when": when, "release": release,
            "then": [{"command": cmd}, alert],
            "onRelease": [{"command": {"actuator": cmd["actuator"], "action": "OFF"}}]}


def _pulse(p: CropProfile, name: str, desc: str, prio: int, when: dict, actuator: str, sec: int,
           alert: dict) -> dict:
    return {"id": f"{p.slug}-{name}", "description": desc, "enabled": True, "zone": p.zone, "priority": prio,
            "cooldownSec": 60, "when": when,
            "then": [{"command": {"actuator": actuator, "action": "ON", "durationSec": sec}}, alert]}


def rules_for(p: CropProfile) -> list[dict]:
    """Bir ürünün 8 kuralı. Fanı isteyen kurallarda güçlü istek küçük öncelik sayısı alır (100 > 80 > 60),
    böylece hakem hiçbir zaman fanı gerekenden düşük güce çekmez."""
    (t_lo, t_hi), (h_lo, h_hi) = p.ranges["temperature"], p.ranges["humidity"]
    c_hi, (ph_lo, ph_hi) = p.ranges["co2"][1], p.ranges["ph"]
    fan = {"actuator": "fan", "action": "SET"}
    c_rel = c_hi - 100
    return [
        _hysteresis(p, "sicaklik-kritik", f"{p.crop}: {p.temp_critical:g}°C üstü verime zarar verir, fan tam güç", 5,
                    _cond("temperature", ">", p.temp_critical), _cond("temperature", "<", t_hi),
                    fan | {"level": 100}, _alert("CRITICAL", f"{p.crop}: sıcaklık kritik, fan tam güçte"), 0),
        _hysteresis(p, "sicaklik-yuksek",
                    f"{p.crop} hedefi en çok {t_hi:g}°C: fan %80, {t_hi - 2:g}°C altında kapat", 10,
                    _cond("temperature", ">", t_hi), _cond("temperature", "<", t_hi - 2),
                    fan | {"level": 80}, _alert("WARNING", f"{p.crop}: sıcaklık yüksek, fan açılıyor")),
        _hysteresis(p, "sicaklik-dusuk",
                    f"{p.crop} hedefi en az {t_lo:g}°C: ısı veren lamba, {t_lo + 1:g}°C üstünde kapat", 10,
                    _cond("temperature", "<", t_lo), _cond("temperature", ">", t_lo + 1),
                    {"actuator": "lamp", "action": "ON"},
                    _alert("WARNING", f"{p.crop}: sıcaklık düşük, lamba ısıtıyor")),
        _pulse(p, "nem-dusuk", f"{p.crop} hedefi en az %{h_lo:g} nem: vana {p.irrigation_sec} sn", 10,
               _cond("humidity", "<", h_lo), "valve", p.irrigation_sec,
               _alert("WARNING", f"{p.crop}: nem düşük, sulama başlıyor")),
        _hysteresis(p, "nem-yuksek", f"{p.crop} hedefi en çok %{h_hi:g} nem: fan %80, %{h_hi - 4:g} altında kapat", 15,
                    {"all": [_cond("humidity", ">", h_hi), _cond("temperature", ">", t_lo)]},
                    _cond("humidity", "<", h_hi - 4), fan | {"level": 80},
                    _alert("WARNING", f"{p.crop}: nem yüksek, fan açılıyor")),
        _hysteresis(p, "co2-yuksek", f"{p.crop} hedefi en çok {c_hi:g} ppm CO2: fan %60, {c_rel:g} altında kapat", 20,
                    _cond("co2", ">", c_hi), _cond("co2", "<", c_rel), fan | {"level": 60},
                    _alert("WARNING", f"{p.crop}: CO2 yüksek, fan açılıyor")),
        _hysteresis(p, "co2-dusuk",
                    f"{p.crop}: CO2 {CO2_LOW} ppm altında (dış havanın altı), temiz hava için fan %60", 40,
                    _cond("co2", "<", CO2_LOW), _cond("co2", ">", CO2_LOW_RELEASE), fan | {"level": 60},
                    _alert("WARNING", f"{p.crop}: CO2 düşük, havalandırılıyor")),
        _pulse(p, "ph-aralik-disi", f"{p.crop} hedefi pH {ph_lo:g}-{ph_hi:g}: dozaj 10 sn", 30,
               {"any": [_cond("ph", "<", ph_lo), _cond("ph", ">", ph_hi)]}, "doser", 10,
               _alert("WARNING", f"{p.crop}: pH hedef dışında, dozaj yapılıyor")),
    ]


def default_rules() -> list[dict]:
    return [r for p in CROPS.values() for r in rules_for(p)]


def _rule_json() -> str:
    return "[\n" + ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in default_rules()) + "\n]\n"


def targets_sql() -> str:
    rows = ",\n".join(f"    ('{p.zone}', '{t}', {lo:g}, {hi:g})"
                      for p in CROPS.values() for t, (lo, hi) in p.ranges.items())
    return (f"INSERT INTO zone_targets (zone, type, lo, hi) VALUES\n{rows}\n"
            "ON CONFLICT (zone, type) DO UPDATE SET lo = excluded.lo, hi = excluded.hi;\n")


def _migration() -> str:
    init = (ROOT / "infra/timescaledb/init.sql").read_text(encoding="utf-8")
    table = init[init.index("CREATE TABLE IF NOT EXISTS zone_targets"):init.index("-- <zone_targets son>")]
    view = init[init.index("CREATE OR REPLACE VIEW harvest_climate"):init.index("-- ===================== Su / enerji")]
    rules = ",\n".join(f"    ('{r['id']}', $kural${json.dumps(r, ensure_ascii=False)}$kural$)" for r in default_rules())
    ids = ", ".join(f"'{i}'" for i in OLD_IDS)
    return ("-- Ürüne özel hedefler ve kurallar. tools/make_crop_rules.py üretir, elle düzenlemeyin.\n"
            "-- Çalışan veritabanına bir kez uygulanır; tekrar çalıştırmak zararsızdır (panelden düzenlenen yeni\n"
            "-- kurallara dokunmaz). Sonra: docker compose restart api  (kural motoru yeni seti alsın)\n\n"
            f"{table}\n{view}\n"
            "-- Bütün bölgelere aynı eşiği uygulayan eski dört kuralın yerine ürün başına 8 kural\n"
            f"DELETE FROM rules WHERE id IN ({ids});\n"
            f"INSERT INTO rules (id, body) VALUES\n{rules}\nON CONFLICT (id) DO NOTHING;\n")


def outputs() -> dict[Path, str]:
    return {RULES: _rule_json(), MIGRATION: _migration()}


if __name__ == "__main__":
    stale = [p for p, text in outputs().items() if not p.exists() or p.read_text(encoding="utf-8") != text]
    if targets_sql() not in (ROOT / "infra/timescaledb/init.sql").read_text(encoding="utf-8"):
        sys.exit("init.sql içindeki zone_targets değerleri crops.py ile aynı değil; şunu yapıştırın:\n" + targets_sql())
    if "--check" in sys.argv:
        for p in stale:
            print("güncel değil:", p.relative_to(ROOT))
        sys.exit(bool(stale))
    for p, text in outputs().items():
        p.write_text(text, encoding="utf-8", newline="\n")
        print("yazıldı:", p.relative_to(ROOT))
