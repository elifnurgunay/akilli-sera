// Canlı panel: bölge kartları, sensör değerleri, cihaz durumları (Sahibi: Modül 1)
// Cihaz kontrolü bileşeni ActuatorControl.jsx (Sahibi: Modül 3)
import { useEffect, useState } from 'react'
import { api, SENSORS } from '../api.js'
import ActuatorControl from '../components/ActuatorControl.jsx'

const HEALTH = { OK: 'Normal', WARNING: 'Uyarı', CRITICAL: 'Kritik' }

function SensorValue({ type, agg }) {
  const s = SENSORS[type]
  if (!agg) return <div className="sensor muted"><span>{s.label}</span><b>—</b></div>
  const out = agg.avg < s.range[0] || agg.avg > s.range[1]
  return (
    <div className={`sensor ${out ? 'out' : ''}`} title={`Normal: ${s.range[0]}–${s.range[1]} ${s.unit} · min ${agg.min} / max ${agg.max} · ${agg.count} sensör`}>
      <span>{s.label}</span>
      <b>{agg.avg}<small> {s.unit}</small></b>
    </div>
  )
}

export default function LivePage({ twins }) {
  const [zones, setZones] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    api('/api/zones').then(setZones).catch((e) => setError(e.message))
  }, [])

  return (
    <>
      <h2>Canlı Panel</h2>
      {error && <div className="error">{error}</div>}
      <div className="zones">
        {zones.map((z) => {
          const t = twins[z.zone] || z.twin
          return (
            <section key={z.zone} className={`card zone ${t ? t.health.toLowerCase() : ''}`}>
              <header>
                <div>
                  <h3>{z.name}</h3>
                  <span className="muted">{z.crop} · {z.zone}</span>
                </div>
                <span className={`badge ${t ? t.health.toLowerCase() : ''}`}>{t ? HEALTH[t.health] : 'Veri yok'}</span>
              </header>
              <div className="sensors">
                {Object.keys(SENSORS).map((type) => <SensorValue key={type} type={type} agg={t?.sensors?.[type]} />)}
              </div>
              <div className="actuators">
                {t && Object.entries(t.actuators).map(([id, a]) => <ActuatorControl key={id} id={id} state={a} />)}
              </div>
            </section>
          )
        })}
      </div>
    </>
  )
}
