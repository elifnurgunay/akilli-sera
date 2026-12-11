"""Kural yükleme ve doğrulama (dosyadan veya sera/config/rules mesajından)."""
import json
from pathlib import Path

from sera_common import validate


def validate_rules(rules: list[dict]) -> list[dict]:
    """Her kuralı rule.schema.json'a göre doğrular, tekrarlanan id'yi reddeder.
    Geçersizse hata fırlatır: bozuk bir kural seti hiç uygulanmaz (eski set çalışmaya devam eder)."""
    for rule in rules:
        validate("rule", rule)
    ids = [r["id"] for r in rules]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        raise ValueError(f"Tekrarlanan kural id: {dup}")
    return rules


def load_rules(rules_dir: str | Path) -> list[dict]:
    """rules/*.json içindeki tüm kurallar (enabled=false olanlar dahil; motor kendisi filtreler)."""
    rules: list[dict] = []
    for path in sorted(Path(rules_dir).glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        rules.extend(data if isinstance(data, list) else [data])
    return validate_rules(rules)
