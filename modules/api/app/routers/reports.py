"""Rapor indirme: CSV (10 dk'lık ortalamalar), PDF (özet) ve su/enerji tasarrufu (JSON). (Sahibi: Modül 4)"""
import csv
import io
import os
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from fpdf import FPDF

from ..auth import require_admin
from ..deps import Repos, get_repos

router = APIRouter(prefix="/api/reports", tags=["reports"], dependencies=[Depends(require_admin)])
MAX_SPAN = timedelta(days=31)
LABELS = {"humidity": "Nem (%)", "temperature": "Sıcaklık (°C)", "co2": "CO2 (ppm)", "ph": "pH"}
DEVICES = {"valve": "Sulama vanası", "fan": "Fan", "lamp": "Lamba", "doser": "Dozaj pompası"}


def _period(start: datetime | None, end: datetime | None) -> tuple[datetime, datetime]:
    end = end or datetime.now(UTC)
    start = start or end - timedelta(hours=24)
    if end <= start or end - start > MAX_SPAN:
        raise HTTPException(422, "Aralık 0-31 gün arasında olmalı")
    return start, end


@router.get("/telemetry.csv")
def telemetry_csv(zone: str | None = Query(None, pattern=r"^zone-[A-Z]$"),
                  start: datetime | None = None, end: datetime | None = None,
                  repos: Repos = Depends(get_repos)) -> Response:
    start, end = _period(start, end)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["zaman", "bolge", "sensor", "ortalama", "min", "max", "olcum_sayisi"])
    for r in repos.history.csv_rows(zone, start, end):
        w.writerow([r["ts"].isoformat() if hasattr(r["ts"], "isoformat") else r["ts"],
                    r["zone"], r["type"], r["avg"], r["min"], r["max"], r["n"]])
    name = f"sera-{zone or 'tum'}-{start:%Y%m%d}-{end:%Y%m%d}.csv"
    # utf-8-sig: Excel Türkçe karakterleri doğru açsın
    return Response(buf.getvalue().encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/savings")
def savings(zone: str | None = Query(None, pattern=r"^zone-[A-Z]$"),
            start: datetime | None = None, end: datetime | None = None,
            repos: Repos = Depends(get_repos)) -> dict:
    """Seçilen dönemde cihazların gerçek tüketimi ile sabit zamanlayıcı senaryosunun kıyası.
    Tüketim oranları ölçüm değil varsayımdır (savings_settings tablosu)."""
    start, end = _period(start, end)
    rows = repos.history.savings(zone, start, end)
    totals: dict[str, dict] = {}
    for r in rows:
        t = totals.setdefault(r["resource"], {"resource": r["resource"], "unit": r["unit"],
                                              "actual": 0.0, "timer": 0.0})
        t["actual"] += r["actual"]
        t["timer"] += r["timer"]
    for t in totals.values():
        t["actual"], t["timer"] = round(t["actual"], 1), round(t["timer"], 1)
        t["saved"] = round(t["timer"] - t["actual"], 1)
        t["saved_pct"] = round(100 * t["saved"] / t["timer"], 1) if t["timer"] else None
    return {"start": start, "end": end, "rows": rows, "totals": list(totals.values())}


class _Pdf(FPDF):
    def __init__(self, font_path: str) -> None:
        super().__init__()
        self.unicode = os.path.exists(font_path)
        if self.unicode:
            self.add_font("DejaVu", "", font_path)
        self.base = "DejaVu" if self.unicode else "Helvetica"

    def txt(self, s: str) -> str:
        if self.unicode:
            return s
        return s.translate(str.maketrans("ıİşŞğĞçÇöÖüÜ°", "iIsSgGcCoOuU "))

    def row(self, cells: list, widths: list[int], header: bool = False) -> None:
        self.set_font(self.base, size=9 if not header else 10)
        for c, w in zip(cells, widths, strict=True):
            self.cell(w, 7, self.txt(str(c)), border=1, fill=header)
        self.ln()


@router.get("/summary.pdf")
def summary_pdf(request: Request, zone: str | None = Query(None, pattern=r"^zone-[A-Z]$"),
                start: datetime | None = None, end: datetime | None = None,
                repos: Repos = Depends(get_repos)) -> Response:
    start, end = _period(start, end)
    data = repos.history.summary(zone, start, end)
    harvests = [h for h in repos.harvests.list_with_climate(zone)
                if h["period_end"] >= start and h["period_start"] <= end]

    pdf = _Pdf(request.app.state.settings.pdf_font)
    pdf.add_page()
    pdf.set_fill_color(230, 240, 230)
    pdf.set_font(pdf.base, size=16)
    pdf.cell(0, 10, pdf.txt("Akıllı Sera — Özet Rapor"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(pdf.base, size=10)
    pdf.cell(0, 6, pdf.txt(f"Bölge: {zone or 'Tümü'}   Dönem: {start:%d.%m.%Y %H:%M} – "
                           f"{end:%d.%m.%Y %H:%M} (UTC)"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.set_font(pdf.base, size=12)
    pdf.cell(0, 8, pdf.txt("Sensör özetleri"), new_x="LMARGIN", new_y="NEXT")
    widths = [30, 45, 35, 35, 35]
    pdf.row(["Bölge", "Sensör", "Ortalama", "Min", "Max"], widths, header=True)
    for s in data["sensors"]:
        pdf.row([s["zone"], LABELS.get(s["type"], s["type"]), s["avg"], s["min"], s["max"]], widths)
    if not data["sensors"]:
        pdf.row(["Bu dönemde veri yok", "", "", "", ""], widths)
    pdf.ln(4)

    pdf.set_font(pdf.base, size=12)
    pdf.cell(0, 8, pdf.txt("Alarmlar ve komutlar"), new_x="LMARGIN", new_y="NEXT")
    alerts = ", ".join(f"{a['severity']}: {a['n']}" for a in data["alerts"]) or "yok"
    cmds = data["commands"] or {"by_rule": 0, "manual": 0}
    pdf.set_font(pdf.base, size=10)
    pdf.cell(0, 6, pdf.txt(f"Alarm sayısı — {alerts}"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, pdf.txt(f"Komutlar — kural: {cmds['by_rule']}, manuel: {cmds['manual']}"),
             new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.set_font(pdf.base, size=12)
    pdf.cell(0, 8, pdf.txt("Hasatlar ve iklim kıyası"), new_x="LMARGIN", new_y="NEXT")
    widths = [22, 25, 22, 25, 25, 25, 40]
    pdf.row(["Bölge", "Ürün", "kg", "Ort. °C", "Ort. nem", "Ort. pH", "Aralık dışı saat"], widths, header=True)
    for h in harvests:
        pdf.row([h["zone"], h["crop"], h["yield_kg"], h["avg_temperature"] or "-",
                 h["avg_humidity"] or "-", h["avg_ph"] or "-", h["hours_out_of_range"]], widths)
    if not harvests:
        pdf.row(["Bu dönemde hasat yok", "", "", "", "", "", ""], widths)
    pdf.ln(4)

    pdf.set_font(pdf.base, size=12)
    pdf.cell(0, 8, pdf.txt("Su ve enerji (sabit zamanlayıcıya göre)"), new_x="LMARGIN", new_y="NEXT")
    widths = [22, 38, 25, 30, 35, 35]
    pdf.row(["Bölge", "Cihaz", "Açık (sa)", "Gerçek", "Zamanlayıcı", "Tasarruf"], widths, header=True)
    for s in repos.history.savings(zone, start, end):
        pct = f" (%{s['saved_pct']})" if s["saved_pct"] is not None else ""
        pdf.row([s["zone"], DEVICES.get(s["kind"], s["kind"]), s["on_hours"], f"{s['actual']} {s['unit']}",
                 f"{s['timer']} {s['unit']}", f"{s['saved']} {s['unit']}{pct}"], widths)
    pdf.set_font(pdf.base, size=8)
    pdf.cell(0, 6, pdf.txt("Tüketim oranları varsayımdır (savings_settings tablosu)."), new_x="LMARGIN", new_y="NEXT")

    name = f"sera-ozet-{zone or 'tum'}-{end:%Y%m%d}.pdf"
    return Response(bytes(pdf.output()), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
