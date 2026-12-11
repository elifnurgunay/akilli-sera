"""Geçmiş grafikleri (24 saat / 7 gün / 30 gün). (Sahibi: Modül 4)"""
from typing import Literal

from fastapi import APIRouter, Depends, Query

from ..auth import require_admin
from ..deps import Repos, get_repos

router = APIRouter(prefix="/api/history", tags=["history"], dependencies=[Depends(require_admin)])


@router.get("")
def history(zone: str = Query(..., pattern=r"^zone-[A-Z]$"),
            type: Literal["humidity", "temperature", "co2", "ph"] = "temperature",  # noqa: A002
            range: Literal["24h", "7d", "30d"] = "24h",  # noqa: A002
            repos: Repos = Depends(get_repos)) -> list[dict]:
    return repos.history.series(zone, type, range)
