// Olay günlüğü: kural/manuel komutlar ve alarmlar (Sahibi: Modül 2)
import { useEffect, useState } from 'react'
import { api, ZONES } from '../api.js'

export default function EventsPage() {
  const [filter, setFilter] = useState({ zone: '', kind: '' })
  const [rows, setRows] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    const q = new URLSearchParams({ limit: 200, ...(filter.zone && { zone: filter.zone }), ...(filter.kind && { kind: filter.kind }) })
    const load = () => api(`/api/events?${q}`).then(setRows).catch((e) => setError(e.message))
    load()
    const t = setInterval(load, 10000)
    return () => clearInterval(t)
  }, [filter])

  return (
    <>
      <h2>Olaylar</h2>
      <div className="row">
        <select value={filter.zone} onChange={(e) => setFilter({ ...filter, zone: e.target.value })}>
          <option value="">Tüm bölgeler</option>{ZONES.map((z) => <option key={z}>{z}</option>)}
        </select>
        <select value={filter.kind} onChange={(e) => setFilter({ ...filter, kind: e.target.value })}>
          <option value="">Komut + alarm</option><option value="command">Sadece komutlar</option><option value="alert">Sadece alarmlar</option>
        </select>
      </div>
      {error && <div className="error">{error}</div>}
      <table className="table">
        <thead><tr><th>Zaman</th><th>Tür</th><th>Bölge</th><th>Cihaz / seviye</th><th>Kaynak</th><th>Açıklama</th></tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              <td className="nowrap">{new Date(r.ts).toLocaleString('tr-TR')}</td>
              <td>{r.kind === 'alert' ? <span className={`badge ${r.severity.toLowerCase()}`}>{r.severity}</span> : 'Komut'}</td>
              <td>{r.zone}</td>
              <td>{r.target ? `${r.target} → ${r.detail}` : '—'}</td>
              <td>{r.source}</td>
              <td>{r.message}</td>
            </tr>
          ))}
          {!rows.length && <tr><td colSpan={6} className="muted">Henüz olay yok</td></tr>}
        </tbody>
      </table>
    </>
  )
}
