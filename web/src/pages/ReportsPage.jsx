// Rapor indirme: CSV ve PDF (Sahibi: Modül 4)
import { useState } from 'react'
import { download, ZONES } from '../api.js'

const iso = (d) => new Date(d).toISOString()

export default function ReportsPage() {
  const now = new Date()
  const [q, setQ] = useState({
    zone: '', start: new Date(now - 864e5).toISOString().slice(0, 16), end: now.toISOString().slice(0, 16),
  })
  const [error, setError] = useState('')

  const get = async (file) => {
    setError('')
    const p = new URLSearchParams({ start: iso(q.start), end: iso(q.end), ...(q.zone && { zone: q.zone }) })
    try { await download(`/api/reports/${file}?${p}`) } catch (e) { setError(e.message) }
  }

  return (
    <>
      <h2>Raporlar</h2>
      <div className="card form-grid">
        <label>Bölge
          <select value={q.zone} onChange={(e) => setQ({ ...q, zone: e.target.value })}>
            <option value="">Tümü</option>{ZONES.map((z) => <option key={z}>{z}</option>)}
          </select>
        </label>
        <label>Başlangıç<input type="datetime-local" value={q.start} onChange={(e) => setQ({ ...q, start: e.target.value })} /></label>
        <label>Bitiş<input type="datetime-local" value={q.end} onChange={(e) => setQ({ ...q, end: e.target.value })} /></label>
        <div className="row">
          <button onClick={() => get('telemetry.csv')}>CSV indir</button>
          <button onClick={() => get('summary.pdf')}>PDF özet indir</button>
        </div>
      </div>
      <p className="muted small">CSV: 10 dakikalık ortalama/min/max (Excel'de açılır). PDF: sensör özetleri, alarm/komut sayıları ve dönemdeki hasatlar. En fazla 31 gün.</p>
      {error && <div className="error">{error}</div>}
    </>
  )
}
