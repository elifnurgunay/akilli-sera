// Canlı panel: özet, bölge kartları, sensör değerleri, cihazlar, son uyarılar (Sahibi: Modül 1)
// Cihaz kontrolü bileşeni ActuatorControl.jsx (Sahibi: Modül 3)
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, SENSORS } from '../api.js'
import ActuatorControl from '../components/ActuatorControl.jsx'
import { SEVERITY } from '../components/Toasts.jsx'

const HEALTH = { OK: ['ok', 'Normal'], WARNING: ['warn', 'Uyarı'], CRITICAL: ['crit', 'Kritik'] }
const fmt = (type, v) => (type === 'ph' || type === 'temperature' ? (+v).toFixed(1) : Math.round(v))

function SensorTile({ type, agg, target }) {
  const s = SENSORS[type]
  const [lo, hi] = target              // ürüne göre değişir (sera_common/crops.py)
  if (!agg) {
    return (
      <div className="tile">
        <div className="tile-top"><span>{s.label}</span><span>hedef {lo}–{hi}</span></div>
        <div className="tile-val" style={{ color: 'var(--muted)' }}>—</div>
        <div className="bar" />
      </div>
    )
  }
  const v = +agg.avg
  const out = v < lo || v > hi
  const pad = (hi - lo) * 0.5
  const pct = Math.max(4, Math.min(100, ((v - (lo - pad)) / (hi - lo + 2 * pad)) * 100))
  return (
    <div className={`tile ${out ? 'out' : ''}`} title={`min ${agg.min} · maks ${agg.max} · ${agg.count} sensör`}>
      <div className="tile-top"><span>{s.label}</span><span>hedef {lo}–{hi}</span></div>
      <div className="tile-val">{fmt(type, v)}<small>{s.unit}</small></div>
      <div className="bar"><i style={{ width: `${pct}%` }} /></div>
    </div>
  )
}

export default function LivePage({ twins, connected, liveAlerts }) {
  const [zones, setZones] = useState([])
  const [rules, setRules] = useState([])
  const [recent, setRecent] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    api('/api/zones').then(setZones).catch((e) => setError(e.message))
    api('/api/rules').then(setRules).catch(() => {})
    api('/api/events?kind=alert&limit=5').then(setRecent).catch(() => {})
  }, [])

  const current = zones.map((z) => twins[z.zone] || z.twin).filter(Boolean)
  const acts = current.flatMap((t) => Object.values(t.actuators || {}))
  const alertCount = current.filter((t) => t.health && t.health !== 'OK').length
  const alerts = [
    ...liveAlerts.map((a) => ({ ts: a.ts, zone: a.zone, severity: a.severity, message: a.message, source: a.ruleId })),
    ...recent,
  ].slice(0, 5)

  return (
    <>
      <header className="page-head">
        <div><div className="eyebrow">Sera durumu</div><h1>Canlı Panel</h1></div>
        <span className={`chip ${connected ? 'ok' : 'info'}`}>{connected ? '● Canlı' : 'Bağlanıyor…'}</span>
      </header>
      {error && <div className="error" role="alert">{error}</div>}

      <section className="stats" aria-label="Özet">
        <div className="stat dark"><div className="label">Uyarıdaki bölge</div><div className="value">{alertCount}</div></div>
        <div className="stat"><div className="label">Çalışan cihaz</div>
          <div className="value">{acts.filter((a) => a.state === 'ON').length} <small>/ {acts.length}</small></div></div>
        <div className="stat lime"><div className="label">Manuel moddaki cihaz</div>
          <div className="value">{acts.filter((a) => a.mode === 'MANUAL').length}</div></div>
        <div className="stat"><div className="label">Aktif kural</div><div className="value">{rules.filter((r) => r.enabled).length}</div></div>
      </section>

      <section className="zones" aria-label="Bölgeler">
        {zones.map((z) => {
          const t = twins[z.zone] || z.twin
          const [hcls, htext] = t ? HEALTH[t.health] || HEALTH.OK : ['info', 'Veri yok']
          return (
            <article key={z.zone} className="card zone">
              <header className="zone-head">
                <div className="zone-id">
                  <div className="zone-letter">{z.zone.slice(-1)}</div>
                  <div><h2>{z.crop}</h2><span>{z.name} · {z.zone}</span></div>
                </div>
                <span className={`chip ${hcls}`}>{htext}</span>
              </header>
              <div className="tiles">
                {Object.keys(SENSORS).map((type) => <SensorTile key={type} type={type} agg={t?.sensors?.[type]} target={z.targets[type]} />)}
              </div>
              {t && (
                <div className="acts">
                  {Object.entries(t.actuators).map(([id, a]) => <ActuatorControl key={id} id={id} state={a} />)}
                </div>
              )}
            </article>
          )
        })}
      </section>

      <section className="card" aria-label="Son uyarılar" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h2 className="section-title">Son uyarılar</h2>
          <Link to="/events" style={{ fontSize: 14, fontWeight: 600 }}>Tüm olaylar</Link>
        </div>
        <div className="alerts-list">
          {alerts.map((a, i) => {
            const [cls, label] = SEVERITY[a.severity] || SEVERITY.INFO
            return (
              <div key={i} className="alert-row">
                <span className={`chip ${cls}`}>{label}</span><b>{a.zone}</b>{a.message}
                <span className="meta">{a.ts ? new Date(a.ts).toLocaleTimeString('tr-TR') : ''}{a.source ? ` · ${a.source}` : ''}</span>
              </div>
            )
          })}
          {!alerts.length && <div className="empty">Henüz uyarı yok.</div>}
        </div>
      </section>
    </>
  )
}
