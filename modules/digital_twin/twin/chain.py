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

from sera_common import ranges_of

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
        reason = checks.guard(ctx.act.kind, ctx.cmd["action"], agg, ranges_of(ctx.act.zone))
        if reason:
            return [ctx.gh.alert(ctx.act.zone, "twin-guard", "WARNING",
                                 f"{ctx.act.actuator_id}: {reason} (komut: {ctx.who})",
                                 {k: v["avg"] for k, v in agg.items()})]
        return super().handle(ctx)


# --- Yetki halkası --------------------------------------------------------------------
class ModeGate(Handler):
    """MANUAL'de sadece kullanıcı, AUTO'da sadece kural motoru söz sahibidir (State deseni ile).
    İstisna: MANUEL'deki cihaz bölgeyi hedef dışında bırakıyorsa kural devralır (Güvenlik > Manuel)."""

    def handle(self, ctx):
        if not ctx.act.accepts(ctx.cmd):
            problem = self._must_take_over(ctx)
            if problem is None:
                return self._tell_user(ctx)
            return ctx.gh.take_over(ctx.act, problem) + super().handle(ctx)
        return super().handle(ctx)


    @staticmethod
    def _must_take_over(ctx) -> str | None:
        """Kural eşiği de aşıldıysa ve cihaz sorunu gidermiyorsa beklenmez: AUTO'ya alınıp komut uygulanır."""
        if ctx.gh.manual_grace_sec <= 0 or "ruleId" not in ctx.cmd["source"] or ctx.cmd["action"] == "OFF":
            return None
        return checks.manual_problem(ctx.act.kind, ctx.act.state, ctx.act.level,
                                     ctx.gh.aggregates(ctx.act.zone), ranges_of(ctx.act.zone))

    @staticmethod
    def _tell_user(ctx) -> Out:
        """Cihaz MANUAL'de diye uygulanmayan kural komutunu, kural başına bir kez bildirir. Yoksa
        panelde "vana açıldı" uyarısı çıkar ama vana kapalı durur ve nedeni anlaşılmaz."""
        rule = ctx.cmd["source"].get("ruleId")
        if rule is None or ctx.cmd["action"] == "OFF" or rule in ctx.act.muted_rules:
            return []
        ctx.act.muted_rules.add(rule)
        return [ctx.gh.alert(ctx.act.zone, "twin-mode", "INFO",
                             f"{ctx.act.actuator_id} MANUEL modda: '{rule}' komutu uygulanmadı. "
                             "Kuralların yönetmesi için AUTO'ya alın.")]


# --- Son halka ------------------------------------------------------------------------
class Execute(Handler):
    """Komutu uygular, durumu yayınlar, etki doğrulamasını zamanlar."""

    def handle(self, ctx):
        agg = ctx.gh.aggregates(ctx.act.zone)
        was_on = ctx.act.state == "ON"
        ctx.act.apply(ctx.cmd, ctx.now)
        ctx.gh.schedule_check(ctx.act, agg, ctx.cmd["commandId"], ctx.now, was_on)
        return [ctx.gh.state_msg(ctx.act)]


def default_chain() -> Handler:
    head = BlindZoneGuard()
    head.then(FaultGuard()).then(SanityGuard()).then(ModeGate()).then(Execute())
    return head
