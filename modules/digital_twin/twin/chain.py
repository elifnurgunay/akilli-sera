"""Komut işleme zinciri (Chain of Responsibility).

Her komut aynı sıradan geçer. Her halka ya komutu durdurur (reddeder) ya da bir sonrakine iletir:

    KörBölge → Arıza → MantıkKontrolü  →  Mod (MANUAL/AUTO)  →  Uygula
    └────────── GÜVENLİK ───────────┘     └─ kimin sözü? ─┘

Sıra, öncelik hiyerarşisinin kendisidir: Güvenlik > Manuel > Otomatik.
Güvenlik halkaları moddan önce gelir, yani MANUAL'deki kullanıcı da güvenlik kuralını aşamaz.
Yeni bir kural (örn. bakım modu) eklemek için zincire bir halka eklemek yeter; diğer halkalar değişmez.
"""
from dataclasses import dataclass
from typing import TYPE_CHECKING

from . import checks

if TYPE_CHECKING:
    from .model import Actuator, Greenhouse

Out = list[tuple[str, dict]]


@dataclass
class CommandContext:
    gh: "Greenhouse"
    act: "Actuator"
    cmd: dict
    now: float

    @property
    def who(self) -> str:
        src = self.cmd["source"]
        return src.get("ruleId") or src.get("user") or "?"


class Handler:
    """Zincirin bir halkası."""

    def __init__(self) -> None:
        self._next: Handler | None = None

    def then(self, nxt: "Handler") -> "Handler":
        """Bir sonraki halkayı bağlar ve onu döndürür: a.then(b).then(c)"""
        self._next = nxt
        return nxt

    def handle(self, ctx: CommandContext) -> Out:
        return self._next.handle(ctx) if self._next else []


# --- Güvenlik halkaları -------------------------------------------------------------
class BlindZoneGuard(Handler):
    """Bölgenin hiçbir sensöründen taze veri yoksa su/kimyasal veren cihaz açılmaz."""

    def handle(self, ctx):
        if (ctx.cmd["action"] != "OFF" and ctx.act.kind in checks.SAFE_OFF_KINDS
                and ctx.gh.is_blind(ctx.act.zone)):
            return [ctx.gh.alert(ctx.act.zone, "twin-safety", "WARNING",
                                 f"{ctx.act.actuator_id}: bölgeden sensör verisi gelmiyor, "
                                 f"körlemesine açılmadı (komut: {ctx.who})")]
        return super().handle(ctx)


class FaultGuard(Handler):
    """Arızalı cihaz hiçbir komutu uygulayamaz."""

    def handle(self, ctx):
        if ctx.act.state == "FAULT":
            return [ctx.gh.alert(ctx.act.zone, "twin-guard", "CRITICAL",
                                 f"{ctx.act.actuator_id} arızalı, '{ctx.who}' komutu "
                                 f"({ctx.cmd['action']}) uygulanamadı")]
        return super().handle(ctx)


class SanityGuard(Handler):
    """Mevcut sensör değerlerine göre mantıksız komutu reddeder (checks.guard)."""

    def handle(self, ctx):
        agg = ctx.gh.aggregates(ctx.act.zone)
        reason = checks.guard(ctx.act.kind, ctx.cmd["action"], agg)
        if reason:
            return [ctx.gh.alert(ctx.act.zone, "twin-guard", "WARNING",
                                 f"{ctx.act.actuator_id}: {reason} (komut: {ctx.who})",
                                 {k: v["avg"] for k, v in agg.items()})]
        return super().handle(ctx)


# --- Yetki halkası --------------------------------------------------------------------
class ModeGate(Handler):
    """MANUAL'de sadece kullanıcı, AUTO'da sadece kural motoru söz sahibidir (State deseni ile)."""

    def handle(self, ctx):
        if not ctx.act.accepts(ctx.cmd):
            return []   # sahibi olmayan kaynaktan gelen komut: sessizce yok sayılır (log'a yazılır)
        return super().handle(ctx)


# --- Son halka ------------------------------------------------------------------------
class Execute(Handler):
    """Komutu uygular, durumu yayınlar, etki doğrulamasını zamanlar."""

    def handle(self, ctx):
        agg = ctx.gh.aggregates(ctx.act.zone)
        ctx.act.apply(ctx.cmd, ctx.now)
        ctx.gh.schedule_check(ctx.act, agg, ctx.cmd["commandId"], ctx.now)
        return [ctx.gh.state_msg(ctx.act)]


def default_chain() -> Handler:
    head = BlindZoneGuard()
    head.then(FaultGuard()).then(SanityGuard()).then(ModeGate()).then(Execute())
    return head
