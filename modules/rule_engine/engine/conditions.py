"""Interpreter + Composite deseni: kural koşulları küçük bir dil, her koşul bir nesne ağacıdır.

JSON'daki koşul:                       Kurulan nesne ağacı:
    {"all": [                              AndCondition
       {"sensor": "humidity",  ...},  ──▶     ├── Comparison(humidity < 40)
       {"sensor": "temperature", ...}         └── Comparison(temperature > 30)
    ]}

- Composite: AndCondition / OrCondition / NotCondition başka koşulları içerir; Comparison yapraktır.
  Hepsi aynı arayüze (Condition) sahip olduğu için ağaç ne kadar derin olursa olsun
  `kosul.evaluate(values)` tek çağrıyla değerlendirilir.
- Interpreter: her düğüm kendi kuralını kendisi "yorumlar" (evaluate) ve açıklar (explain).
- parse(): JSON sözlüğünü ağaca çeviren ayrıştırıcı. compile_condition() sonucu önbelleğe alır;
  böylece saniyede yüzlerce telemetride aynı koşul tekrar tekrar ayrıştırılmaz.

Yeni bir operatör (örn. "son 60 sn ortalaması") eklemek = yeni bir Condition sınıfı + parse'a bir satır.
"""
import operator
from abc import ABC, abstractmethod

OPS = {
    "<": operator.lt, "<=": operator.le, ">": operator.gt,
    ">=": operator.ge, "==": operator.eq, "!=": operator.ne,
}


class Condition(ABC):
    """Tüm koşulların ortak arayüzü."""

    @abstractmethod
    def evaluate(self, values: dict[str, float]) -> bool:
        """values: {"humidity": 38.1, ...} -> koşul sağlanıyor mu?"""

    @abstractmethod
    def explain(self, values: dict[str, float]) -> str:
        """Komut/alarm 'reason' alanı için okunabilir açıklama."""


class Comparison(Condition):
    """Yaprak: tek bir sensör karşılaştırması, örn. temperature > 32."""

    def __init__(self, sensor: str, op: str, value: float) -> None:
        if op not in OPS:
            raise ValueError(f"Bilinmeyen operatör: {op}")
        self.sensor, self.op, self.value = sensor, op, value
        self._fn = OPS[op]            # Strategy: operatör tablodan seçilir

    def evaluate(self, values):
        v = values.get(self.sensor)
        if v is None:                 # gerekli sensör değeri yok -> güvenli varsayılan: False
            return False
        return self._fn(v, self.value)

    def explain(self, values):
        return f"{self.sensor}={values.get(self.sensor)} {self.op} {self.value}"

    def __repr__(self) -> str:
        return f"Comparison({self.sensor} {self.op} {self.value})"


class AndCondition(Condition):
    """Bileşik: alt koşulların HEPSİ sağlanmalı (JSON'da "all")."""

    def __init__(self, children: list[Condition]) -> None:
        self.children = children

    def evaluate(self, values):
        return all(c.evaluate(values) for c in self.children)

    def explain(self, values):
        return " AND ".join(c.explain(values) for c in self.children)

    def __repr__(self) -> str:
        return f"AndCondition({self.children})"


class OrCondition(Condition):
    """Bileşik: alt koşullardan EN AZ BİRİ sağlanmalı (JSON'da "any")."""

    def __init__(self, children: list[Condition]) -> None:
        self.children = children

    def evaluate(self, values):
        return any(c.evaluate(values) for c in self.children)

    def explain(self, values):
        return "(" + " OR ".join(c.explain(values) for c in self.children) + ")"

    def __repr__(self) -> str:
        return f"OrCondition({self.children})"


class NotCondition(Condition):
    """Bileşik: alt koşulun tersi (JSON'da "not")."""

    def __init__(self, child: Condition) -> None:
        self.child = child

    def evaluate(self, values):
        return not self.child.evaluate(values)

    def explain(self, values):
        return "NOT (" + self.child.explain(values) + ")"

    def __repr__(self) -> str:
        return f"NotCondition({self.child!r})"


def parse(cond: dict) -> Condition:
    """JSON koşulunu (rule.schema.json#/$defs/condition) nesne ağacına çevirir."""
    if "all" in cond:
        return AndCondition([parse(c) for c in cond["all"]])
    if "any" in cond:
        return OrCondition([parse(c) for c in cond["any"]])
    if "not" in cond:
        return NotCondition(parse(cond["not"]))
    return Comparison(cond["sensor"], cond["op"], cond["value"])


# id(sözlük) -> (sözlük, ağaç). Sözlüğün kendisi de tutulur: böylece bellekte kalır, id'si başka
# bir nesneye geçemez ve `is` kontrolüyle önbelleğin gerçekten aynı sözlüğe ait olduğu doğrulanır.
_cache: dict[int, tuple[dict, Condition]] = {}
_CACHE_MAX = 1024   # kural seti her değiştiğinde yeni sözlükler gelir; sınırsız büyümesin


def compile_condition(cond: dict) -> Condition:
    """parse() + önbellek: aynı koşul sözlüğü için ağaç bir kez kurulur."""
    hit = _cache.get(id(cond))
    if hit is not None and hit[0] is cond:
        return hit[1]
    if len(_cache) >= _CACHE_MAX:
        _cache.clear()
    tree = parse(cond)
    _cache[id(cond)] = (cond, tree)
    return tree
