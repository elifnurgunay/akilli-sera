// Cihaz kontrolü: AUTO / MANUEL anahtarı + manuel Aç / Kapat / seviye (Sahibi: Modül 3)
// Otomatik modda manuel düğmeler gösterilmez; sunucu da (API + dijital ikiz) manuel komutu reddeder.
import { useState } from 'react'
import { ACTUATORS, api } from '../api.js'

const LEVELED = new Set(['fan', 'lamp'])     // seviye (%) ayarlanabilen cihazlar

function stateText(s) {
  if (s.state === 'FAULT') return 'Arızalı'
  if (s.state !== 'ON') return 'Kapalı'
  return s.level !== undefined && s.level !== null && s.level < 100 ? `Açık · %${s.level}` : 'Açık'
}

export default function ActuatorControl({ id, state }) {
  const kind = id.split('-')[2]
  const name = ACTUATORS[kind] || kind
  const manual = state.mode === 'MANUAL'
  const [level, setLevel] = useState(state.level || 50)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const call = async (path, body) => {
    setError(''); setBusy(true)
    try { await api(`/api/actuators/${id}/${path}`, { method: path === 'mode' ? 'PUT' : 'POST', body }) }
    catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }
  const setMode = (mode) => { if ((mode === 'MANUAL') !== manual) void call('mode', { mode }) }

  return (
    <div className="act">
      <div className="act-name">
        <span className={`dot ${state.state === 'ON' ? 'on' : state.state === 'FAULT' ? 'fault' : ''}`} />
        {name}<small>{stateText(state)}</small>
      </div>
      <div className="act-ctrl">
        {manual && (
          <>
            <button className="btn ghost sm" type="button" disabled={busy} onClick={() => call('command', { action: 'ON' })}>Aç</button>
            <button className="btn ghost sm" type="button" disabled={busy} onClick={() => call('command', { action: 'OFF' })}>Kapat</button>
            {LEVELED.has(kind) && (
              <>
                <input type="range" min="0" max="100" step="10" value={level} aria-label={`${name} seviyesi`}
                  onChange={(e) => setLevel(+e.target.value)} />
                <button className="btn ghost sm" type="button" disabled={busy}
                  onClick={() => call('command', { action: 'SET', level })}>%{level}</button>
              </>
            )}
          </>
        )}
        <div className="seg" role="group" aria-label={`${name} modu`}>
          <button type="button" aria-pressed={!manual} disabled={busy} onClick={() => setMode('AUTO')}
            title="Otomatik: kurallar yönetir">AUTO</button>
          <button type="button" className="manual" aria-pressed={manual} disabled={busy} onClick={() => setMode('MANUAL')}
            title="Manuel: siz yönetirsiniz; değerler hedef dışında kalırsa uyarı verilir ve otomatiğe döner">MANUEL</button>
        </div>
      </div>
      {error && <div className="error" role="alert">{error}</div>}
    </div>
  )
}
