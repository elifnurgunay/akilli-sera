// Cihaz kontrolü: Otomatik/Manuel anahtarı + manuel AÇ/KAPAT/seviye (Sahibi: Modül 3)
// Otomatik modda butonlar kapalıdır; sunucu da (API + dijital ikiz) manuel komutu reddeder.
import { useState } from 'react'
import { ACTUATORS, api } from '../api.js'

export default function ActuatorControl({ id, state }) {
  const kind = id.split('-')[2]
  const manual = state.mode === 'MANUAL'
  const [level, setLevel] = useState(50)
  const [error, setError] = useState('')

  const call = async (path, body) => {
    setError('')
    try { await api(`/api/actuators/${id}/${path}`, { method: path === 'mode' ? 'PUT' : 'POST', body }) }
    catch (e) { setError(e.message) }
  }

  return (
    <div className="actuator">
      <div className="act-head">
        <span className={`dot ${state.state === 'ON' ? 'ok' : state.state === 'FAULT' ? 'bad' : 'off'}`} />
        <span className="act-name">{ACTUATORS[kind] || kind}</span>
        <span className="muted">{state.state}{state.state === 'ON' && state.level < 100 ? ` %${state.level}` : ''}</span>
        <button className={`mode ${manual ? 'manual' : ''}`} onClick={() => call('mode', { mode: manual ? 'AUTO' : 'MANUAL' })}
          title="Otomatik: kurallar yönetir · Manuel: sadece siz">
          {manual ? 'Manuel' : 'Otomatik'}
        </button>
      </div>
      {manual && (
        <div className="act-controls">
          <button onClick={() => call('command', { action: 'ON' })}>Aç</button>
          <button onClick={() => call('command', { action: 'OFF' })}>Kapat</button>
          <input type="range" min="0" max="100" value={level} onChange={(e) => setLevel(+e.target.value)} />
          <button onClick={() => call('command', { action: 'SET', level })}>%{level}</button>
        </div>
      )}
      {error && <div className="error small">{error}</div>}
    </div>
  )
}
