"""Olay günlüğü: hangi kural / kullanıcı ne zaman neyi tetikledi. (Sahibi: Modül 2)"""
from typing import Literal

from fastapi import APIRouter, Depends, Query

from ..auth import require_admin
from ..deps import Repos, get_repos

router = APIRouter(prefix="/api/events", tags=["events"], dependencies=[Depends(require_admin)])


@router.get("")
def list_events(zone: str | None = Query(None, pattern=r"^zone-[A-Z]$"),
                kind: Literal["command", "alert"] | None = None,
                limit: int = Query(100, ge=1, le=1000),
                repos: Repos = Depends(get_repos)) -> list[dict]:
    return repos.events.list(zone, kind, limit)
