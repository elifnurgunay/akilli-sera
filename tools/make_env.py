""".env.example'dan .env üretir veya mevcut .env'i tamamlar.

python tools/make_env.py          # .env yoksa oluşturur; varsa yalnızca EKSİK değişkenleri ekler
python tools/make_env.py --force  # tüm şifreleri yeniden üretir (DB şifresi değişir: docker compose down -v gerekir)

Boş bırakılmış her değer rastgele güçlü bir değerle doldurulur. Mevcut değerlere dokunulmaz,
böylece yeni bir değişken eklendiğinde (örn. MQTT_PASS_*) veritabanı şifresi değişmez.
Üretilen şifreler sadece .env'de durur (git'e girmez).
"""
import secrets
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
src, dst = root / ".env.example", root / ".env"
force = "--force" in sys.argv


def parse(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.partition("=")
        if sep and not line.lstrip().startswith("#"):
            out[key.strip()] = value.strip()
    return out


existing = parse(dst) if dst.exists() and not force else {}
added = []
lines = []
example_keys = set()
for line in src.read_text(encoding="utf-8").splitlines():
    key, sep, value = line.partition("=")
    if sep and not line.lstrip().startswith("#"):
        key = key.strip()
        example_keys.add(key)
        if existing.get(key):
            line = f"{key}={existing[key]}"
        elif value.strip() == "":
            line = f"{key}={secrets.token_urlsafe(24)}"
            added.append(key)
    lines.append(line)

# .env'de olup örnekte olmayan (elle eklenmiş) değişkenleri koru
extra = [f"{k}={v}" for k, v in existing.items() if k not in example_keys]
if extra:
    lines += ["", "# --- .env.example'da olmayan, elle eklenmiş değişkenler ---", *extra]

dst.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"{dst.name} yazıldı. Yeni üretilen: {', '.join(added) or 'yok'}")
print("Admin şifresi .env içindeki ADMIN_PASSWORD satırında.")