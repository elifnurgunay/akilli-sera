// Rapor indirme: CSV ve PDF (Sahibi: Modül 4)
import { useState } from 'react'
import { download, ZONES } from '../api.js'
import { IconDoc, IconDownload, IconTable } from '../components/Icons.jsx'

const CROPS = { 'zone-A': 'Domates', 'zone-B': 'Marul', 'zone-C': 'Biber', 'zone-D': 'Çilek' }
const day = (d) => d.toISOString().slice(0, 10)
const QUICK = [['1', 'Son 24 saat'], ['7', 'Son 7 gün'], ['30', 'Son 30 gün']]

export default function ReportsPage() {
  const now = new Date()
  const [q, setQ] = useState({ zone: '', start: day(new Date(now - 30 * 864e5)), end: day(now), quick: '30' })
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')

  const days = (new Date(q.end) - new Date(q.start)) / 864e5
  const tooLong = days > 31
  const pickQuick = (n) => setQ({ ...q, quick: n, start: day(new Date(Date.now() - n * 864e5)), end: day(new Date()) })

  const get = async (file) => {
    setError(''); setBusy(file)
    const start = new Date(`${q.start}T00:00:00`).toISOString()
    const end = new Date(`${q.end}T23:59:59`).toISOString()
    const p = new URLSearchParams({ start, end, ...(q.zone && { zone: q.zone }) })
    try { await download(`/api/reports/${file}?${p}`) } catch (e) { setError(e.message) } finally { setBusy('') }
  }

  return (
    <>
      <header className="page-head">
        <div><div className="eyebrow">Dışa aktarma</div><h1>Raporlar</h1>
          <p>Bir tarih aralığı seçin, ham veriyi CSV olarak ya da özeti PDF olarak indirin.</p></div>
      </header>

      <section className="card" aria-label="Rapor aralığı" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div className="form-grid">
          <label className="field">Bölge
            <select value={q.zone} onChange={(e) => setQ({ ...q, zone: e.target.value })}>
              <option value="">Tüm bölgeler</option>{ZONES.map((z) => <option key={z} value={z}>{z} · {CROPS[z]}</option>)}
            </select>
          </label>
          <label className="field">Başlangıç<input type="date" value={q.start} max={q.end} onChange={(e) => setQ({ ...q, start: e.target.value, quick: '' })} /></label>
          <label className="field">Bitiş<input type="date" value={q.end} min={q.start} onChange={(e) => setQ({ ...q, end: e.target.value, quick: '' })} /></label>
        </div>
        <div className="quick">
          Hızlı seçim:
          {QUICK.map(([n, label]) => (
            <button key={n} className="btn ghost sm" type="button" aria-pressed={q.quick === n} onClick={() => pickQuick(n)}>{label}</button>
          ))}
          <span style={{ marginLeft: 'auto', color: tooLong ? 'var(--crit-ink)' : undefined }}>En fazla 31 günlük aralık seçilebilir.</span>
        </div>
      </section>
      {error && <div className="error" role="alert">{error}</div>}

      <div className="dl-grid">
        <section className="card dl">
          <div className="dl-head">
            <div className="dl-icon"><IconTable /></div>
            <div><h2 className="section-title">Ham veri · CSV</h2><div className="hint">telemetry.csv</div></div>
          </div>
          <p>10 dakikalık ortalama, en düşük ve en yüksek değerler; her satırda zaman, bölge ve sensör türü. Excel'de Türkçe karakterler bozulmadan açılır.</p>
          <button className="btn" type="button" style={{ alignSelf: 'flex-start' }} disabled={tooLong || !!busy} onClick={() => get('telemetry.csv')}>
            <IconDownload />{busy === 'telemetry.csv' ? 'Hazırlanıyor…' : 'CSV indir'}
          </button>
        </section>
        <section className="card dl">
          <div className="dl-head">
            <div className="dl-icon lime"><IconDoc /></div>
            <div><h2 className="section-title">Özet · PDF</h2><div className="hint">summary.pdf</div></div>
          </div>
          <ul>
            <li>Bölge ve sensör başına ortalama, en düşük, en yüksek</li>
            <li>Uyarı sayıları (seviyeye göre) ve kural / manuel komut sayıları</li>
            <li>Dönem içindeki hasat kayıtları</li>
          </ul>
          <button className="btn" type="button" style={{ alignSelf: 'flex-start' }} disabled={tooLong || !!busy} onClick={() => get('summary.pdf')}>
            <IconDownload />{busy === 'summary.pdf' ? 'Hazırlanıyor…' : 'PDF indir'}
          </button>
        </section>
      </div>
    </>
  )
}
