"""Kural koşullarını değerlendiren saf (yan etkisiz) fonksiyonlar.

Motorun geri kalanı (rule_states.py, core.py) koşulları hâlâ JSON sözlüğü olarak verir;
bu iki fonksiyon onları Interpreter/Composite ağacına çevirip (bkz. conditions.py) ağaca sorar.
"""
from .conditions import OPS, compile_condition

__all__ = ["OPS", "evaluate", "explain"]


def evaluate(cond: dict, values: dict[str, float]) -> bool:
    """cond: rule.schema.json#/$defs/condition. values: {"humidity": 38.1, ...}
    Gerekli sensör değeri yoksa koşul False sayılır (güvenli varsayılan)."""
    return compile_condition(cond).evaluate(values)


def explain(cond: dict, values: dict[str, float]) -> str:
    """Komut/alarm 'reason' alanı için okunabilir açıklama."""
    return compile_condition(cond).explain(values)
