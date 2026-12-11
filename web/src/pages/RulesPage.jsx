// Kural yönetimi: listele, aç/kapat, ekle, düzenle, sil (Sahibi: Modül 2)
// Kaydedilen kural API'de JSON Schema ile doğrulanır; hata mesajı aynen gösterilir.
// TODO(rule-engine): JSON yerine alan alan form (sensör / operatör / değer seçimi)
import { useEffect, useState } from 'react'
import { api } from '../api.js'

const OPS = { '<': '<', '<=': '≤', '>': '>', '>=': '≥', '==': '=', '!=': '≠' }

function describe(c) {
  if (!c) return ''
  if (c.all) return c.all.map(describe).join(' VE ')
  if (c.any) return '(' + c.any.map(describe).join(' VEYA ') + ')'
  if (c.not) return 'DEĞİL (' + describe(c.not) + ')'
  return `${c.sensor} ${OPS[c.op]} ${c.value}`
}

const TEMPLATES = {
  'Histerezisli (aç/kapat eşiği)': {
    id: 'yeni-kural', description: 'Sıcaklık 3 dk boyunca > 32 ise fanı aç, 29 altına inince kapat',
    enabled: true, zone: '*', priority: 50, cooldownSec: 60, forSec: 180,
    when: { sensor: 'temperature', op: '>', value: 32 },
    release: { sensor: 'temperature', op: '<', value: 29 },
    then: [{ command: { actuator: 'fan', action: 'SET', level: 80 } },
      { alert: { severity: 'WARNING', message: 'Sıcaklık yüksek' } }],
    onRelease: [{ command: { actuator: 'fan', action: 'OFF' } }],
  },
  'Darbeli (süreli komut)': {
    id: 'yeni-kural', description: 'Nem < 40 ise vanayı 60 sn aç',
    enabled: true, zone: '*', priority: 50, cooldownSec: 120,
    when: { sensor: 'humidity', op: '<', value: 40 },
    then: [{ command: { actuator: 'valve', action: 'ON', durationSec: 60 } }],
  },
}

export default function RulesPage() {
  const [rules, setRules] = useState([])
  const [editing, setEditing] = useState(null)      // { original: id | null, text }
  const [error, setError] = useState('')

  const load = () => api('/api/rules').then(setRules).catch((e) => setError(e.message))
  useEffect(() => { load() }, [])

  const save = async () => {
    setError('')
    let rule
    try { rule = JSON.parse(editing.text) } catch (e) { setError('JSON hatalı: ' + e.message); return }
    try {
      if (editing.original) await api(`/api/rules/${editing.original}`, { method: 'PUT', body: rule })
      else await api('/api/rules', { method: 'POST', body: rule })
      setEditing(null); load()
    } catch (e) { setError(e.message) }
  }

  const toggle = async (r) => {
    try { await api(`/api/rules/${r.id}`, { method: 'PUT', body: { ...r, enabled: !r.enabled } }); load() }
    catch (e) { setError(e.message) }
  }

  const remove = async (r) => {
    if (!window.confirm(`"${r.id}" kuralı silinsin mi?`)) return
    try { await api(`/api/rules/${r.id}`, { method: 'DELETE' }); load() } catch (e) { setError(e.message) }
  }

  return (
    <>
      <h2>Kurallar</h2>
      <p className="muted">Değişiklikler kaydedilince kural motoru yeniden başlatılmadan güncellenir. Küçük öncelik numarası = daha önemli kural; aynı cihazı isteyen kurallardan önceliği yüksek olan kazanır.</p>
      {error && <div className="error">{error}</div>}
      {editing ? (
        <div className="card">
          <h3>{editing.original ? `Düzenle: ${editing.original}` : 'Yeni kural'}</h3>
          {!editing.original && (
            <div className="row">
              {Object.entries(TEMPLATES).map(([name, t]) => (
                <button key={name} className="secondary" onClick={() => setEditing({ ...editing, text: JSON.stringify(t, null, 2) })}>Şablon: {name}</button>
              ))}
            </div>
          )}
          <textarea className="code" rows={22} value={editing.text} onChange={(e) => setEditing({ ...editing, text: e.target.value })} spellCheck={false} />
          <div className="row">
            <button onClick={save}>Kaydet</button>
            <button className="secondary" onClick={() => { setEditing(null); setError('') }}>Vazgeç</button>
          </div>
        </div>
      ) : (
        <button onClick={() => setEditing({ original: null, text: JSON.stringify(Object.values(TEMPLATES)[0], null, 2) })}>+ Yeni kural</button>
      )}
      <table className="table">
        <thead><tr><th>Öncelik</th><th>Kural</th><th>Koşul</th><th>Bırakma (histerezis)</th><th>Bölge</th><th>Durum</th><th /></tr></thead>
        <tbody>
          {rules.map((r) => (
            <tr key={r.id} className={r.enabled ? '' : 'disabled'}>
              <td>{r.priority ?? 100}</td>
              <td><b>{r.id}</b><div className="muted small">{r.description}</div></td>
              <td>{describe(r.when)}{r.forSec ? ` · ${r.forSec} sn boyunca` : ''}</td>
              <td>{r.release ? describe(r.release) : <span className="muted">— (darbeli, {r.cooldownSec ?? 30} sn ara)</span>}</td>
              <td>{r.zone === '*' ? 'Tümü' : r.zone}</td>
              <td><button className={`mode ${r.enabled ? '' : 'manual'}`} onClick={() => toggle(r)}>{r.enabled ? 'Açık' : 'Kapalı'}</button></td>
              <td className="nowrap">
                <button className="secondary" onClick={() => setEditing({ original: r.id, text: JSON.stringify(r, null, 2) })}>Düzenle</button>
                <button className="danger" onClick={() => remove(r)}>Sil</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  )
}
