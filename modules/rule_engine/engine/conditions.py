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

Zaman penceresi: karşılaştırma {"window": {"sec": 60, "agg": "avg"}} taşıyabilir. O zaman anlık değer
yerine "son 60 sn ortalaması" karşılaştırılır. Pencere değerlerini motor hesaplar ve values sözlüğüne
"temperature:avg60" gibi bir anahtarla koyar (window_key); koşul sadece o anahtarı okur, saf kalır.
Hangi pencerelerin hesaplanacağını ağacın kendisi söyler: kosul.windows() (Composite: çocukların birleşimi).
"""
import operator
from abc import ABC, abstractmethod
from typing import NamedTuple

OPS = {
    "<": operator.lt, "<=": operator.le, ">": operator.gt,
    ">=": operator.ge, "==": operator.eq, "!=": operator.ne,
}
AGG_TEXT = {"avg": "ort.", "min": "en düşük", "max": "en yüksek"}


class Window(NamedTuple):
    """Bir koşulun ihtiyaç duyduğu pencere: hangi sensör, kaç saniye, nasıl özetlenecek."""
    sensor: str
    sec: int
    agg: str = "avg"

    @property
    def key(self) -> str:
        return window_key(self.sensor, self.sec, self.agg)


def window_key(sensor: str, sec: int, agg: str = "avg") -> str:
    """values sözlüğündeki pencere anahtarı: ("temperature", 60, "avg") -> "temperature:avg60"."""
    return f"{sensor}:{agg}{sec}"


class Condition(ABC):
    """Tüm koşulların ortak arayüzü."""

    @abstractmethod
    def evaluate(self, values: dict[str, float]) -> bool:
        """values: {"humidity": 38.1, ...} -> koşul sağlanıyor mu?"""

    @abstractmethod
    def explain(self, values: dict[str, float]) -> str:
        """Komut/alarm 'reason' alanı için okunabilir açıklama."""

    def windows(self) -> set[Window]:
        """Bu koşulun (ve alt koşullarının) ihtiyaç duyduğu zaman pencereleri."""
        return set()


class Comparison(Condition):
    """Yaprak: tek bir sensör karşılaştırması, örn. temperature > 32
    veya pencereli: son 60 sn ortalaması temperature > 32."""

    def __init__(self, sensor: str, op: str, value: float, window: dict | None = None) -> None:
        if op not in OPS:
            raise ValueError(f"Bilinmeyen operatör: {op}")
        self.sensor, self.op, self.value = sensor, op, value
        self._fn = OPS[op]            # Strategy: operatör tablodan seçilir
        self.window = Window(sensor, window["sec"], window.get("agg", "avg")) if window else None
        self._key = self.window.key if self.window else sensor   # values'tan okunacak anahtar

    def evaluate(self, values):
        v = values.get(self._key)
        if v is None:                 # değer yok (veya pencere dolmadı) -> güvenli varsayılan: False
            return False
        return self._fn(v, self.value)

    def explain(self, values):
        name = self.sensor
        if self.window:
            name += f"(son {self.window.sec} sn {AGG_TEXT[self.window.agg]})"
        return f"{name}={values.get(self._key)} {self.op} {self.value}"

    def windows(self):
        return {self.window} if self.window else set()

    def __repr__(self) -> str:
        w = f" [{self.window.agg} {self.window.sec}s]" if self.window else ""
        return f"Comparison({self.sensor}{w} {self.op} {self.value})"


class AndCondition(Condition):
    """Bileşik: alt koşulların HEPSİ sağlanmalı (JSON'da "all")."""

    def __init__(self, children: list[Condition]) -> None:
        self.children = children

    def evaluate(self, values):
        return all(c.evaluate(values) for c in self.children)

    def explain(self, values):
        return " AND ".join(c.explain(values) for c in self.children)

    def windows(self):
        return set().union(*(c.windows() for c in self.children))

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

    def windows(self):
        return set().union(*(c.windows() for c in self.children))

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

    def windows(self):
        return self.child.windows()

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
    return Comparison(cond["sensor"], cond["op"], cond["value"], cond.get("window"))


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
