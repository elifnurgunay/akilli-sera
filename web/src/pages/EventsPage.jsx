// Olay günlüğü: kural/manuel komutlar ve uyarılar (Sahibi: Modül 2)
import { useEffect, useState } from 'react'
import { ACTUATORS, api, ZONES } from '../api.js'
import { SEVERITY } from '../components/Toasts.jsx'
import { IconDownload } from '../components/Icons.jsx'
import { Link } from 'react-router-dom'

const CROPS = { 'zone-A': 'Domates', 'zone-B': 'Marul', 'zone-C': 'Biber', 'zone-D': 'Çilek' }
const PAGE = 25

function target(r) {
  if (!r.target) return '—'
  const kind = r.target.split('-')[2]
  const [action, level] = (r.detail || '').split(' ')
  const verb = { ON: 'aç', OFF: 'kapat', SET: level ? `seviye %${level}` : 'seviye' }[action] || r.detail
  return `${ACTUATORS[kind] || r.target} → ${verb}`
}

export default function EventsPage() {
  const [filter, setFilter] = useState({ zone: '', kind: '', source: '' })
  const [rows, setRows] = useState([])
  const [page, setPage] = useState(0)
  const [error, setError] = useState('')

  useEffect(() => {
    const q = new URLSearchParams({ limit: 500, ...(filter.zone && { zone: filter.zone }), ...(filter.kind && { kind: filter.kind }) })
    const load = () => api(`/api/events?${q}`).then((r) => { setRows(r); setError('') }).catch((e) => setError(e.message))
    void load()
    const t = setInterval(load, 10000)
    return () => clearInterval(t)
  }, [filter.zone, filter.kind])
  useEffect(() => setPage(0), [filter])

  const shown = rows.filter((r) => !filter.source
    || (filter.source === 'manual' ? String(r.source).startsWith('manuel') : !String(r.source).startsWith('manuel')))
  const pages = Math.max(1, Math.ceil(shown.length / PAGE))
  const slice = shown.slice(page * PAGE, page * PAGE + PAGE)

  return (
    <>
      <header className="page-head">
        <div>
          <div className="eyebrow">Günlük</div><h1>Olaylar</h1>
          <p>Kuralların ürettiği uyarılar ve cihazlara giden tüm komutlar, kaynaklarıyla. Liste 10 saniyede bir yenilenir.</p>
        </div>
        <Link className="btn ghost" to="/reports"><IconDownload />Dışa aktar</Link>
      </header>

      <div className="card filters" role="search" aria-label="Filtreler" style={{ padding: 16, borderRadius: 16 }}>
        <label className="field">Bölge
          <select value={filter.zone} onChange={(e) => setFilter({ ...filter, zone: e.target.value })}>
            <option value="">Tüm bölgeler</option>{ZONES.map((z) => <option key={z} value={z}>{z} · {CROPS[z]}</option>)}
          </select>
        </label>
        <label className="field">Kaynak
          <select value={filter.source} onChange={(e) => setFilter({ ...filter, source: e.target.value })}>
            <option value="">Hepsi</option><option value="rule">Kural motoru</option><option value="manual">Kullanıcı (manuel)</option>
          </select>
        </label>
        <div className="seg lg" role="group" aria-label="Tür">
          {[['', 'Hepsi'], ['alert', 'Uyarılar'], ['command', 'Komutlar']].map(([k, label]) => (
            <button key={k} type="button" aria-pressed={filter.kind === k} onClick={() => setFilter({ ...filter, kind: k })}>{label}</button>
          ))}
        </div>
      </div>
      {error && <div className="error" role="alert">{error}</div>}

      <div className="table-box">
        <table className="t" style={{ minWidth: 860 }}>
          <thead><tr>
            <th scope="col" style={{ width: '14%' }}>Zaman</th><th scope="col" style={{ width: '10%' }}>Bölge</th>
            <th scope="col" style={{ width: '10%' }}>Tür</th><th scope="col" style={{ width: '18%' }}>Kaynak</th>
            <th scope="col" style={{ width: '36%' }}>Ayrıntı</th><th scope="col" style={{ width: '12%' }}>Seviye</th>
          </tr></thead>
          <tbody>
            {slice.map((r, i) => {
              const manual = String(r.source).startsWith('manuel')
              const [cls, label] = r.kind === 'alert' ? SEVERITY[r.severity] || SEVERITY.INFO : manual ? ['manual', 'MANUEL'] : ['cmd', 'KOMUT']
              return (
                <tr key={`${r.ts}-${i}`}>
                  <td className="num" style={{ textAlign: 'left', whiteSpace: 'nowrap' }}>{new Date(r.ts).toLocaleString('tr-TR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' })}</td>
                  <td>{r.zone}</td>
                  <td>{r.kind === 'alert' ? 'Uyarı' : 'Komut'}</td>
                  <td>{manual ? r.source.replace('manuel: ', '') : <code>{r.source}</code>}</td>
                  <td>{r.kind === 'alert' ? r.message : <>{target(r)}{r.message ? <span className="hint"> · {r.message}</span> : null}</>}</td>
                  <td><span className={`chip ${cls}`}>{label}</span></td>
                </tr>
              )
            })}
            {!slice.length && <tr><td colSpan={6} className="empty" style={{ padding: 16 }}>Bu filtrelerle olay yok.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="pager">
        <span>{shown.length} olay{pages > 1 ? ` · sayfa ${page + 1}/${pages}` : ''}</span>
        <div style={{ display: 'flex', gap: 8 }}>
          <button className="btn ghost" type="button" disabled={page === 0} onClick={() => setPage(page - 1)}>Önceki</button>
          <button className="btn ghost" type="button" disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>Sonraki</button>
        </div>
      </div>
    </>
  )
}
