"""Kural koşullarını değerlendiren saf (yan etkisiz) fonksiyonlar."""
import operator

OPS = {
    "<": operator.lt, "<=": operator.le, ">": operator.gt,
    ">=": operator.ge, "==": operator.eq, "!=": operator.ne,
}


def evaluate(cond: dict, values: dict[str, float]) -> bool:
    """cond: rule.schema.json#/$defs/condition. values: {"humidity": 38.1, ...}
    Gerekli sensör değeri yoksa koşul False sayılır (güvenli varsayılan)."""
    if "all" in cond:
        return all(evaluate(c, values) for c in cond["all"])
    if "any" in cond:
        return any(evaluate(c, values) for c in cond["any"])
    if "not" in cond:
        return not evaluate(cond["not"], values)
    v = values.get(cond["sensor"])
    if v is None:
        return False
    return OPS[cond["op"]](v, cond["value"])


def explain(cond: dict, values: dict[str, float]) -> str:
    """Komut/alarm 'reason' alanı için okunabilir açıklama."""
    if "all" in cond:
        return " AND ".join(explain(c, values) for c in cond["all"])
    if "any" in cond:
        return "(" + " OR ".join(explain(c, values) for c in cond["any"]) + ")"
    if "not" in cond:
        return "NOT (" + explain(cond["not"], values) + ")"
    return f'{cond["sensor"]}={values.get(cond["sensor"])} {cond["op"]} {cond["value"]}'
