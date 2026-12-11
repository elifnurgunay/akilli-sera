"""Ayarlar sadece ortam değişkenlerinden okunur (12-Factor). Şifre/anahtar için varsayılan YOK:
eksikse uygulama açılışta anlaşılır bir hatayla durur."""
import os
from dataclasses import dataclass, field


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} ortam değişkeni tanımlı değil (.env dosyasını kontrol edin)")
    return value


@dataclass(frozen=True)
class Settings:
    db_dsn: str
    admin_username: str
    admin_password: str
    jwt_secret: str
    jwt_hours: int = 12
    seed_rules_dir: str | None = None
    pdf_font: str = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:5173"])

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            db_dsn=_required("DB_DSN"),
            admin_username=os.getenv("ADMIN_USERNAME", "admin"),
            admin_password=_required("ADMIN_PASSWORD"),
            jwt_secret=_required("JWT_SECRET"),
            jwt_hours=int(os.getenv("JWT_HOURS", "12")),
            seed_rules_dir=os.getenv("SEED_RULES_DIR"),
            pdf_font=os.getenv("PDF_FONT", cls.pdf_font),
            cors_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
        )
