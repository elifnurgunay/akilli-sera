// Geçmiş grafikleri: 24 saat / 7 gün / 30 gün (Sahibi: Modül 4)
import { useEffect, useState } from 'react'
import { Area, CartesianGrid, ComposedChart, Line, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, SENSORS, ZONES } from '../api.js'

const RANGES = { '24h': 'Son 24 saat', '7d': 'Son 7 gün', '30d': 'Son 30 gün' }

export default function HistoryPage() {
  const [q, setQ] = useState({ zone: 'zone-A', type: 'temperature', range: '24h' })
  const [data, setData] = useState([])
  const [error, setError] = useState('')
  const s = SENSORS[q.type]

  useEffect(() => {
    setError('')
    api(`/api/history?${new URLSearchParams(q)}`)
      .then((rows) => setData(rows.map((r) => ({
        t: new Date(r.ts).getTime(), avg: +(+r.avg).toFixed(2), band: [+(+r.min).toFixed(2), +(+r.max).toFixed(2)],
      }))))
      .catch((e) => setError(e.message))
  }, [q])

  const fmt = (t) => new Date(t).toLocaleString('tr-TR', q.range === '24h'
    ? { hour: '2-digit', minute: '2-digit' } : { day: '2-digit', month: '2-digit', hour: '2-digit' })

  return (
    <>
      <h2>Geçmiş</h2>
      <div className="row">
        <select value={q.zone} onChange={(e) => setQ({ ...q, zone: e.target.value })}>{ZONES.map((z) => <option key={z}>{z}</option>)}</select>
        <select value={q.type} onChange={(e) => setQ({ ...q, type: e.target.value })}>
          {Object.entries(SENSORS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
        </select>
        <select value={q.range} onChange={(e) => setQ({ ...q, range: e.target.value })}>
          {Object.entries(RANGES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </div>
      {error && <div className="error">{error}</div>}
      <div className="card chart">
        {data.length ? (
          <ResponsiveContainer width="100%" height={380}>
            <ComposedChart data={data} margin={{ top: 10, right: 20, bottom: 0, left: 0 }}>
              <CartesianGrid stroke="var(--line)" vertical={false} />
              <XAxis dataKey="t" type="number" domain={['dataMin', 'dataMax']} scale="time" tickFormatter={fmt} stroke="var(--muted)" />
              <YAxis stroke="var(--muted)" unit={s.unit ? ` ${s.unit}` : ''} width={70} domain={['auto', 'auto']} />
              <ReferenceArea y1={s.range[0]} y2={s.range[1]} fill="var(--ok)" fillOpacity={0.08} />
              <Tooltip labelFormatter={(t) => new Date(t).toLocaleString('tr-TR')}
                formatter={(v, n) => [Array.isArray(v) ? `${v[0]} – ${v[1]}` : v, n === 'band' ? 'Min–Max' : 'Ortalama']} />
              <Area dataKey="band" stroke="none" fill="var(--accent)" fillOpacity={0.15} isAnimationActive={false} />
              <Line dataKey="avg" stroke="var(--accent)" strokeWidth={2} dot={false} isAnimationActive={false} />
            </ComposedChart>
          </ResponsiveContainer>
        ) : <div className="muted">Bu aralıkta veri yok</div>}
        <div className="muted small">Yeşil bant: normal aralık ({s.range[0]}–{s.range[1]} {s.unit}). Açık mavi alan: o zaman aralığındaki min–max.</div>
      </div>
    </>
  )
}
