"""Senaryolar (Strategy deseni): iklimin hangi yöne kayacağını söyler.

Her senaryo `apply(fleet, tick)` fonksiyonudur ve sadece `sensor.offset` (hedef sapma) yazar.
Değerin oraya ne hızda gideceği ve cihazların etkisi sensors.py'dedir; böylece vana, fan, lamba ve
dozaj her senaryoda aynı fiziğe göre çalışır.

Ürünlerin hedefleri farklı olduğu için sapmalar "hedef aralığının yarısı" cinsinden de verilebilir:
_half(-2.0) nemi her üründe alt sınırın bir o kadar daha altına iter.
"""
from collections.abc import Callable

from .sensors import VirtualSensor

Scenario = Callable[[list[VirtualSensor], int], None]
Shift = Callable[[VirtualSensor], float]


def _half(k: float) -> Shift:
    """Hedef aralığının yarısının k katı kadar sapma (±1 = tam sınır)."""
    return lambda s: k * (s.target[1] - s.target[0]) / 2


def _to(value: float) -> Shift:
    """Bölge ortalamasını verilen değere götüren sapma."""
    return lambda s: value - sum(s.target) / 2


def _push(fleet: list[VirtualSensor], targets: dict[str, float | Shift], zone: str | None = None) -> None:
    """zone'daki (None = tüm bölgeler) sensörlere tür -> hedef sapma uygular."""
    for s in fleet:
        if s.type in targets and zone in (None, s.zone):
            shift = targets[s.type]
            s.offset = shift(s) if callable(shift) else shift


def normal(fleet: list[VirtualSensor], tick: int) -> None:
    """Her şey hedef aralıkta."""
    for s in fleet:
        s.offset = 0.0


def drought(fleet: list[VirtualSensor], tick: int, zone: str | None = "zone-A") -> None:
    """Nem hedefin altına iner → <ürün>-nem-dusuk (vana)."""
    _push(fleet, {"humidity": _half(-2.0), "temperature": 2.0}, zone)


def humid(fleet: list[VirtualSensor], tick: int, zone: str | None = None) -> None:
    """Nem hedefin üstüne çıkar → <ürün>-nem-yuksek (fan %80)."""
    _push(fleet, {"humidity": _half(1.5)}, zone)


def heatwave(fleet: list[VirtualSensor], tick: int, zone: str | None = None) -> None:
    """Sıcaklık 10°C artar → <ürün>-sicaklik-yuksek (fan %80)."""
    _push(fleet, {"temperature": 10.0}, zone)


def heat_extreme(fleet: list[VirtualSensor], tick: int, zone: str | None = None) -> None:
    """Sıcaklık 20°C artar: fan %80 yetmez → <ürün>-sicaklik-kritik (fan %100, kritik uyarı)."""
    _push(fleet, {"temperature": 20.0}, zone)


def cold(fleet: list[VirtualSensor], tick: int, zone: str | None = None) -> None:
    """Sıcaklık 6°C düşer → <ürün>-sicaklik-dusuk (ısı veren lamba)."""
    _push(fleet, {"temperature": -6.0}, zone)


def ph_drift(fleet: list[VirtualSensor], tick: int, zone: str | None = "zone-B") -> None:
    """pH yavaşça 1 birim yükselir → <ürün>-ph-aralik-disi (dozaj 10 sn)."""
    _push(fleet, {"ph": 1.0}, zone)


def ph_low(fleet: list[VirtualSensor], tick: int, zone: str | None = "zone-B") -> None:
    """pH yavaşça 1 birim düşer → aynı kural, ters yön."""
    _push(fleet, {"ph": -1.0}, zone)


def co2_high(fleet: list[VirtualSensor], tick: int, zone: str | None = "zone-C") -> None:
    """CO2 hedefin üstüne çıkar → <ürün>-co2-yuksek (fan %60)."""
    _push(fleet, {"co2": _half(1.8), "temperature": 1.0}, zone)


def co2_low(fleet: list[VirtualSensor], tick: int, zone: str | None = "zone-C") -> None:
    """Bitkiler kapalı serada CO2'yi tüketir → <ürün>-co2-dusuk (temiz hava için fan %60)."""
    _push(fleet, {"co2": _to(320.0), "temperature": 1.0}, zone)


def demo(fleet: list[VirtualSensor], tick: int) -> None:
    """Sunum: her bölgede bir sorun. Domates kuraklık, marul pH, biber CO2, çilek sıcak hava."""
    drought(fleet, tick, "zone-A")
    ph_drift(fleet, tick, "zone-B")
    co2_high(fleet, tick, "zone-C")
    heatwave(fleet, tick, "zone-D")


SCENARIOS: dict[str, Scenario] = {
    "normal": normal,
    "drought": drought,
    "humid": humid,
    "heatwave": heatwave,
    "heat_extreme": heat_extreme,
    "cold": cold,
    "ph_drift": ph_drift,
    "ph_low": ph_low,
    "co2_high": co2_high,
    "co2_low": co2_low,
    "demo": demo,
}
