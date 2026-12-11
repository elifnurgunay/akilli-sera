"""Manuel kontrol: Otomatik/Manuel mod anahtarı ve manuel komut. (Sahibi: Modül 3)

Kural: aktüatör AUTO iken manuel komut kabul edilmez (409). Önce MANUAL'e alınmalı.
Aynı kural dijital ikizde de uygulanır (State deseni); API'deki kontrol kullanıcıya
anlaşılır hata vermek içindir, asıl koruma ikizdedir.
"""
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, status
from pydantic import BaseModel, Field, model_validator

from sera_common import now_iso, topics

from ..auth import require_admin
from ..deps import get_bus

router = APIRouter(prefix="/api/actuators", tags=["control"])
AID = Path(..., pattern=r"^zone-[A-Z]-(valve|lamp|fan|doser)-[0-9]{2}$")


class ModeIn(BaseModel):
    mode: Literal["AUTO", "MANUAL"]


class CommandIn(BaseModel):
    action: Literal["ON", "OFF", "SET"]
    level: float | None = Field(None, ge=0, le=100)
    durationSec: int | None = Field(None, ge=1, le=3600)

    @model_validator(mode="after")
    def _level_for_set(self):
        if self.action == "SET" and self.level is None:
            raise ValueError("SET için level (0-100) gerekli")
        return self


@router.put("/{actuator_id}/mode")
def set_mode(body: ModeIn, actuator_id: str = AID, user: str = Depends(require_admin),
             bus=Depends(get_bus)) -> dict:
    zone = topics.zone_of_actuator(actuator_id)
    msg = {"schemaVersion": 1, "actuatorId": actuator_id, "zone": zone,
           "mode": body.mode, "by": user, "ts": now_iso()}
    bus.publish(topics.mode(zone, actuator_id), msg, retain=True)
    return msg


@router.post("/{actuator_id}/command", status_code=status.HTTP_202_ACCEPTED)
def command(body: CommandIn, actuator_id: str = AID, user: str = Depends(require_admin),
            bus=Depends(get_bus)) -> dict:
    if bus.live.mode_of(actuator_id) != "MANUAL":
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "Cihaz otomatik modda. Elle kontrol için önce Manuel moda alın.")
    zone = topics.zone_of_actuator(actuator_id)
    msg = {"schemaVersion": 1, "commandId": str(uuid.uuid4()), "actuatorId": actuator_id,
           "zone": zone, "action": body.action, "ts": now_iso(),
           "source": {"user": user, "reason": "dashboard manuel kontrol"}}
    if body.level is not None:
        msg["level"] = body.level
    if body.durationSec is not None:
        msg["durationSec"] = body.durationSec
    bus.publish(topics.command(zone, actuator_id), msg)
    return msg
