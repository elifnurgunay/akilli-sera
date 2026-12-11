"""Kural yönetimi (dashboard'dan ekle/düzenle/sil). (Sahibi: Modül 2)

Doğruluk kaynağı JSON Schema'dır (contracts/schemas/rule.schema.json); burada ayrı bir
Pydantic modeli yazılmaz ki iki yerde iki farklı kural tanımı oluşmasın.
Her değişiklikten sonra kural setinin tamamı sera/config/rules'a (retained) yayınlanır;
kural motoru bunu dinleyip yeniden başlatmadan kendini günceller (hot reload).
"""
from fastapi import APIRouter, Body, Depends, HTTPException, status

from sera_common import SchemaError, now_iso, topics, validate

from ..auth import require_admin
from ..deps import Repos, get_bus, get_repos

router = APIRouter(prefix="/api/rules", tags=["rules"], dependencies=[Depends(require_admin)])


def publish_rule_set(bus, rules: list[dict]) -> None:
    bus.publish(topics.CONFIG_RULES, {"schemaVersion": 1, "ts": now_iso(), "rules": rules}, retain=True)


def _validated(rule: dict) -> dict:
    try:
        return validate("rule", rule)
    except SchemaError as e:
        where = "/".join(str(p) for p in e.absolute_path) or "kök"
        raise HTTPException(422,
                            f"Kural geçersiz ({where}): {e.message}") from e


@router.get("")
def list_rules(repos: Repos = Depends(get_repos)) -> list[dict]:
    return repos.rules.list()


@router.get("/{rule_id}")
def get_rule(rule_id: str, repos: Repos = Depends(get_repos)) -> dict:
    rule = repos.rules.get(rule_id)
    if rule is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kural bulunamadı")
    return rule


@router.post("", status_code=status.HTTP_201_CREATED)
def create_rule(rule: dict = Body(...), repos: Repos = Depends(get_repos), bus=Depends(get_bus)) -> dict:
    rule = _validated(rule)
    if not repos.rules.create(rule):
        raise HTTPException(status.HTTP_409_CONFLICT, f"'{rule['id']}' id'li kural zaten var")
    publish_rule_set(bus, repos.rules.list())
    return rule


@router.put("/{rule_id}")
def update_rule(rule_id: str, rule: dict = Body(...), repos: Repos = Depends(get_repos),
                bus=Depends(get_bus)) -> dict:
    rule = _validated(rule)
    if rule["id"] != rule_id:
        raise HTTPException(422, "Kural id'si değiştirilemez")
    if not repos.rules.update(rule):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kural bulunamadı")
    publish_rule_set(bus, repos.rules.list())
    return rule


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(rule_id: str, repos: Repos = Depends(get_repos), bus=Depends(get_bus)) -> None:
    if not repos.rules.delete(rule_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kural bulunamadı")
    publish_rule_set(bus, repos.rules.list())
