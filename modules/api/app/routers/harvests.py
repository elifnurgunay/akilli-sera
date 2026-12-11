"""Hasat kaydı ve iklim kıyası (verim analizi 1. aşama). (Sahibi: Modül 4)"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, model_validator

from ..auth import require_admin
from ..deps import Repos, get_repos

router = APIRouter(prefix="/api/harvests", tags=["harvests"], dependencies=[Depends(require_admin)])


class HarvestIn(BaseModel):
    zone: str = Field(..., pattern=r"^zone-[A-Z]$")
    crop: str = Field(..., min_length=1, max_length=50)
    period_start: datetime
    period_end: datetime
    yield_kg: float = Field(..., ge=0, le=100000)
    note: str | None = Field(None, max_length=500)

    @model_validator(mode="after")
    def _period(self):
        if self.period_end <= self.period_start:
            raise ValueError("Dönem bitişi başlangıçtan sonra olmalı")
        return self


@router.get("")
def list_harvests(zone: str | None = Query(None, pattern=r"^zone-[A-Z]$"),
                  repos: Repos = Depends(get_repos)) -> list[dict]:
    return repos.harvests.list_with_climate(zone)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_harvest(body: HarvestIn, repos: Repos = Depends(get_repos)) -> dict:
    return {"id": repos.harvests.create(body.model_dump())}


@router.delete("/{harvest_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_harvest(harvest_id: int, repos: Repos = Depends(get_repos)) -> None:
    if not repos.harvests.delete(harvest_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Hasat kaydı bulunamadı")
