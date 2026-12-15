"""Akıllı Sera API — dashboard için REST + WebSocket katmanı.

uvicorn --factory app.main:create_app --reload   (ortam değişkenleri: DB_DSN, ADMIN_PASSWORD, JWT_SECRET, MQTT_HOST)
Dokümantasyon: http://localhost:8000/docs

Bu katman iş kuralı içermez: kurallar kural motorunda, cihaz mantığı dijital ikizde.
API sadece (1) MQTT'ye sözleşmeye uygun mesaj yayınlar, (2) veritabanından okur. Bu yüzden
her router'ın sahibi o verinin sahibi olan modüldür (bkz. docs/ROLLER.md).
"""
import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import auth
from .bus import MqttBus
from .config import Settings
from .db import make_pool
from .deps import Repos
from .repositories.events import EventRepository
from .repositories.harvests import HarvestRepository
from .repositories.history import HistoryRepository
from .repositories.rules import RuleRepository
from .repositories.zones import ZoneRepository
from .routers import control, events, harvests, history, live, reports, rules

log = logging.getLogger("api")


def seed_rules(repo, seed_dir: str | None) -> None:
    """Kurallar tablosu boşsa rule_engine/rules/*.json ile doldur (ilk açılış)."""
    if repo.list() or not seed_dir:
        return
    from sera_common import validate
    for path in sorted(Path(seed_dir).glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for rule in data if isinstance(data, list) else [data]:
            repo.create(validate("rule", rule))
    log.info("kurallar tablosu %s ile dolduruldu", seed_dir)


def create_app(settings: Settings | None = None, repos: Repos | None = None, bus=None,
               start_background: bool = True) -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    logging.getLogger("fontTools").setLevel(logging.WARNING)   # PDF font alt kümeleme logları çok gürültülü
    settings = settings or Settings.from_env()
    pool = None
    if repos is None:
        pool = make_pool(settings.db_dsn)
        repos = Repos(rules=RuleRepository(pool), events=EventRepository(pool),
                      zones=ZoneRepository(pool), history=HistoryRepository(pool),
                      harvests=HarvestRepository(pool))
    bus = bus or MqttBus()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if start_background:
            if pool is not None:
                for attempt in range(30):   # DB henüz hazır değilse bekle
                    try:
                        pool.open(wait=True, timeout=5)
                        break
                    except Exception as e:  # noqa: BLE001
                        log.warning("DB bekleniyor (%s) deneme %d", e, attempt + 1)
                        await asyncio.sleep(2)   # time.sleep tüm sunucuyu kilitlerdi
            seed_rules(repos.rules, settings.seed_rules_dir)
            bus.start()
            rules.publish_rule_set(bus, repos.rules.list())   # kural motoru güncel seti alsın
        try:
            yield
        finally:   # uygulama hata ile kapansa da MQTT ve DB bağlantıları kapatılır
            if start_background:
                bus.stop()
                if pool is not None:
                    pool.close()

    app = FastAPI(title="Akıllı Sera API", version="1.0", lifespan=lifespan)
    app.state.settings, app.state.repos, app.state.bus = settings, repos, bus
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                       allow_methods=["*"], allow_headers=["*"])
    for r in (auth.router, live.router, control.router, rules.router, events.router,
              history.router, harvests.router, reports.router):
        app.include_router(r)

    @app.get("/api/health", tags=["health"])
    def health() -> dict:
        return {"status": "ok"}

    return app
