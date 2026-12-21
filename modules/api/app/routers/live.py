"""Canlı durum: bölge listesi + WebSocket ile anlık ikiz/alarm akışı. (Sahibi: Modül 3)"""
import asyncio
import contextlib

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status

from sera_common import ranges_of

from ..auth import decode_token, require_admin
from ..deps import Repos, get_bus, get_repos

router = APIRouter(prefix="/api", tags=["live"])


@router.get("/zones", dependencies=[Depends(require_admin)])
def zones(repos: Repos = Depends(get_repos), bus=Depends(get_bus)) -> list[dict]:
    """Bölge adı/bitkisi (DB) + ürünün hedef aralıkları + son ikiz görüntüsü (bellek)."""
    return [z | {"targets": ranges_of(z["zone"]), "twin": bus.live.twins.get(z["zone"])} for z in repos.zones.list()]


@router.websocket("/ws")
async def ws(websocket: WebSocket, token: str = "") -> None:
    """Tarayıcı WebSocket'e header ekleyemediği için token sorgu parametresiyle gelir: /api/ws?token=..."""
    try:
        decode_token(websocket.app.state.settings, token)
    except Exception:  # noqa: BLE001
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await websocket.accept()
    bus = websocket.app.state.bus
    q = bus.hub.subscribe()
    try:
        await websocket.send_json({"type": "snapshot", "twins": list(bus.live.twins.values())})
        while True:
            try:
                event = await asyncio.wait_for(q.get(), timeout=15)
            except TimeoutError:
                event = {"type": "ping"}      # bağlantıyı canlı tut
            await websocket.send_json(event)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        bus.hub.unsubscribe(q)
        with contextlib.suppress(RuntimeError):
            await websocket.close()
