// Geçmiş grafikleri: 24 saat / 7 gün / 30 gün (Sahibi: Modül 4)
import { useEffect, useState } from 'react'
import { Area, CartesianGrid, ComposedChart, Line, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, SENSORS, ZONES } from '../api.js'

const RANGES = {
  '24h': ['24 saat', '10 dakikalık ortalamalar · ham veriden'],
  '7d': ['7 gün', 'Saatlik ortalamalar · telemetry_hourly'],
  '30d': ['30 gün', '6 saatlik ortalamalar · telemetry_hourly'],
}
const CROPS = { 'zone-A': 'Domates', 'zone-B': 'Marul', 'zone-C': 'Biber', 'zone-D': 'Çilek' }
const dec = (type) => (type === 'ph' ? 2 : type === 'co2' ? 0 : 1)

export default function HistoryPage() {
  const [q, setQ] = useState({ zone: 'zone-A', type: 'temperature', range: '24h' })
  const [data, setData] = useState([])
  const [error, setError] = useState('')
  const [targets, setTargets] = useState({})           // zone -> { sensör: [alt, üst] }
  useEffect(() => {
    api('/api/zones').then((zs) => setTargets(Object.fromEntries(zs.map((z) => [z.zone, z.targets])))).catch((e) => setError(e.message))
  }, [])
  const s = SENSORS[q.type]
  const [lo, hi] = targets[q.zone]?.[q.type] || [Number.NaN, Number.NaN]

  useEffect(() => {
    setError('')
    api(`/api/history?${new URLSearchParams(q)}`)
      .then((rows) => setData(rows.map((r) => ({
        t: new Date(r.ts).getTime(), avg: +(+r.avg).toFixed(2), band: [+(+r.min).toFixed(2), +(+r.max).toFixed(2)],
      }))))
      .catch((e) => setError(e.message))
  }, [q])

  const fmtX = (t) => new Date(t).toLocaleString('tr-TR', q.range === '24h'
    ? { hour: '2-digit', minute: '2-digit' } : { day: 'numeric', month: 'short' })
  const avgs = data.map((d) => d.avg)
  const out = data.filter((d) => d.avg < lo || d.avg > hi).length
  const step = { '24h': 10 / 60, '7d': 1, '30d': 6 }[q.range]
  const f = (v) => (Number.isFinite(v) ? `${v.toFixed(dec(q.type))}${s.unit ? ` ${s.unit}` : ''}` : '—')
  const stats = [
    ['En düşük', f(Math.min(...avgs))], ['Ortalama', f(avgs.reduce((a, b) => a + b, 0) / (avgs.length || Number.NaN))],
    ['En yüksek', f(Math.max(...avgs))], ['Hedef dışında', data.length ? `${Math.round(out * step * 10) / 10} saat` : '—'],
  ]

  return (
    <>
      <header className="page-head">
        <div><div className="eyebrow">Analiz</div><h1>Geçmiş</h1><p>{RANGES[q.range][1]}</p></div>
        <label className="field" style={{ minWidth: 220 }}>Bölge
          <select value={q.zone} onChange={(e) => setQ({ ...q, zone: e.target.value })}>
            {ZONES.map((z) => <option key={z} value={z}>{z} · {CROPS[z]}</option>)}
          </select>
        </label>
      </header>

      <div className="controls">
        <div className="seg lg white" role="group" aria-label="Sensör">
          {Object.entries(SENSORS).map(([k, v]) => (
            <button key={k} type="button" aria-pressed={q.type === k} onClick={() => setQ({ ...q, type: k })}>{v.label}</button>
          ))}
        </div>
        <div className="seg lg white" role="group" aria-label="Zaman aralığı">
          {Object.entries(RANGES).map(([k, [label]]) => (
            <button key={k} type="button" aria-pressed={q.range === k} onClick={() => setQ({ ...q, range: k })}>{label}</button>
          ))}
        </div>
      </div>
      {error && <div className="error" role="alert">{error}</div>}

      <section className="card">
        <div className="chart-head">
          <h2 className="section-title">{s.label}{s.unit ? ` (${s.unit})` : ''} · {q.zone} · son {RANGES[q.range][0]}</h2>
          <div className="legend">
            <span><i />Ortalama</span><span><i style={{ opacity: 0.35, height: 10 }} />En düşük–en yüksek</span>
            <span><i className="band" />Hedef aralık {Number.isFinite(lo) ? `${lo}–${hi}` : '…'}{s.unit ? ` ${s.unit}` : ''}</span>
          </div>
        </div>
        {data.length ? (
          <ResponsiveContainer width="100%" height={340}>
            <ComposedChart data={data} margin={{ top: 10, right: 16, bottom: 0, left: 0 }}>
              <CartesianGrid stroke="#E6EDE3" vertical={false} />
              <XAxis dataKey="t" type="number" domain={['dataMin', 'dataMax']} scale="time" tickFormatter={fmtX}
                stroke="#4A5F72" tick={{ fontSize: 13 }} tickLine={false} axisLine={{ stroke: '#DCE6D8' }} minTickGap={40} tickMargin={10} height={36} />
              <YAxis stroke="#4A5F72" tick={{ fontSize: 13 }} tickLine={false} axisLine={false} width={56} domain={['auto', 'auto']} />
              {Number.isFinite(lo) && <ReferenceArea y1={lo} y2={hi} fill="#EDF7BD" fillOpacity={0.9} ifOverflow="extendDomain" />}
              <Tooltip labelFormatter={(t) => new Date(t).toLocaleString('tr-TR')}
                formatter={(v, n) => [Array.isArray(v) ? `${v[0]} – ${v[1]}` : v, n === 'band' ? 'En düşük–en yüksek' : 'Ortalama']}
                contentStyle={{ borderRadius: 12, border: '1px solid #DCE6D8' }} />
              <Area dataKey="band" stroke="none" fill="#4E8D9C" fillOpacity={0.14} isAnimationActive={false} />
              <Line dataKey="avg" stroke="#4E8D9C" strokeWidth={2.5} dot={false} isAnimationActive={false} />
            </ComposedChart>
          </ResponsiveContainer>
        ) : <div className="empty" style={{ padding: '60px 0', textAlign: 'center' }}>Bu aralıkta veri yok.</div>}
      </section>

      <section className="stats" aria-label="Özet">
        {stats.map(([label, value]) => (
          <div key={label} className="stat"><div className="label">{label}</div><div className="value" style={{ fontSize: 28 }}>{value}</div></div>
        ))}
      </section>
    </>
  )
}
