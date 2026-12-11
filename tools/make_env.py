""".env.example'dan .env üretir; boş bırakılmış her değeri rastgele güçlü bir değerle doldurur.

python tools/make_env.py          # .env yoksa oluşturur
python tools/make_env.py --force  # var olanın üzerine yazar

Üretilen şifreler sadece .env'de durur (git'e girmez). Dashboard admin şifresini
öğrenmek için .env dosyasındaki ADMIN_PASSWORD satırına bakın.
"""
import secrets
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
src, dst = root / ".env.example", root / ".env"
if dst.exists() and "--force" not in sys.argv:
    sys.exit(".env zaten var (üzerine yazmak için --force)")

# Bu anahtarlar dışarıdan alınan token'lardır; rastgele üretilmez, boş bırakılır.
KEEP_EMPTY = {"SONAR_TOKEN"}

lines = []
for line in src.read_text(encoding="utf-8").splitlines():
    key, sep, value = line.partition("=")
    if sep and not line.lstrip().startswith("#") and value.strip() == "" and key.strip() not in KEEP_EMPTY:
        line = f"{key}={secrets.token_urlsafe(24)}"
    lines.append(line)
dst.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"{dst.name} oluşturuldu. Admin şifresi .env içindeki ADMIN_PASSWORD satırında.")
