"""State deseni: her (kural, zone) çiftinin durum makinesi.

    IdleState --koşul sağlandı--> PendingState --forSec doldu--> TETİKLE
                                                                   |
        darbeli kural (release yok): PendingState'te kalır, cooldownSec sonra tekrar tetiklenebilir
        histerezisli kural (release var): ActiveState'e geçer; release sağlanınca BIRAK + IdleState

Her durum sınıfı tek bir soruyu cevaplar: "bu adımda ne yapılmalı ve sıradaki durum ne?"
Böylece motor (core.py) `if phase == ...` zinciri yerine sadece `run.state.step(...)` çağırır.

Durum nesneleri veri tutmaz (tekil/singleton); değişen veriler (since, last_fired) bağlamda,
yani RuleRun'dadır. Bu sayede binlerce (kural, zone) çifti aynı üç nesneyi paylaşır.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from .evaluator import evaluate

# step() sonucu: motor bu karara göre komut/alarm üretir
FIRE = "FIRE"         # rule["then"] çalıştırılsın
RELEASE = "RELEASE"   # rule["onRelease"] çalıştırılsın


class RuleState(ABC):
    name: str

    @abstractmethod
    def step(self, run: "RuleRun", rule: dict, values: dict, now: float) -> str | None:
        """Bu adımın kararını (FIRE / RELEASE / None) döndürür, gerekirse run.state'i değiştirir."""

    def __repr__(self) -> str:
        return self.name


class IdleState(RuleState):
    """PASİF: koşul sağlanmıyor. Koşul sağlanınca saymaya başla ve BEKLİYOR'a geç."""
    name = "IDLE"

    def step(self, run, rule, values, now):
        if not evaluate(rule["when"], values):
            return None
        run.since = now
        run.state = PENDING_STATE
        # Aynı adımda devam et: forSec=0 olan kural beklemeden tetiklenir
        return run.state.step(run, rule, values, now)


class PendingState(RuleState):
    """BEKLİYOR: koşul sağlanıyor; forSec dolmasını ve cooldown'un bitmesini bekle."""
    name = "PENDING"

    def step(self, run, rule, values, now):
        if not evaluate(rule["when"], values):
            run.state = IDLE_STATE           # koşul bozuldu -> sayaç sıfırlanır
            return None
        if now - run.since < rule.get("forSec", 0):
            return None                      # henüz yeterince uzun sürmedi (titreşim önleme)
        if run.last_fired is not None and now - run.last_fired < rule.get("cooldownSec", 30):
            return None                      # az önce tetiklendi, bekle
        run.last_fired = now
        if "release" in rule:
            run.state = ACTIVE_STATE         # histerezisli kural: bırakılana kadar AKTİF
        return FIRE


class ActiveState(RuleState):
    """AKTİF: histerezisli kural tetiklendi; sadece release koşuluna bakılır."""
    name = "ACTIVE"

    def step(self, run, rule, values, now):
        if evaluate(rule["release"], values):
            run.state = IDLE_STATE
            return RELEASE
        return None


IDLE_STATE = IdleState()
PENDING_STATE = PendingState()
ACTIVE_STATE = ActiveState()


@dataclass
class RuleRun:
    """State deseninin bağlamı (context): bir (kural, zone) çiftinin güncel durumu ve verileri."""
    state: RuleState = field(default=IDLE_STATE)
    since: float = 0.0            # koşulun kesintisiz sağlanmaya başladığı an
    last_fired: float | None = None

    @property
    def phase(self) -> str:
        """Log ve testler için okunabilir durum adı: IDLE / PENDING / ACTIVE."""
        return self.state.name
