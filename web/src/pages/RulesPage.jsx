// Kural yönetimi: liste + form tabanlı editör + JSON görünümü (Sahibi: Modül 2)
// Kaydedilen kural API'de JSON Schema ile doğrulanır; hata mesajı aynen gösterilir.
// Form; tek/çoklu basit koşul (TÜMÜ/HERHANGİ BİRİ), bir komut, bir uyarı ve histerezis bırakma koşulunu destekler.
// Bunun dışındaki kurallar (iç içe koşul, birden çok komut) JSON görünümünde düzenlenir.
import { useEffect, useMemo, useState } from 'react'
import { ACTUATORS, api, SENSORS, ZONES } from '../api.js'
import { IconClose, IconPlus } from '../components/Icons.jsx'

const OPS = { '>': '>', '<': '<', '>=': '≥', '<=': '≤', '==': '=', '!=': '≠' }
const ACTIONS = { SET: 'Seviye ayarla', ON: 'Aç', OFF: 'Kapat' }
const SEVERITIES = { '': 'Uyarı yok', INFO: 'INFO', WARNING: 'WARNING', CRITICAL: 'CRITICAL' }
const sensorLabel = (s) => SENSORS[s]?.label || s
const unit = (s) => (SENSORS[s]?.unit ? ` ${SENSORS[s].unit}` : '')

function describe(c) {
  if (!c) return ''
  if (c.all) return c.all.map(describe).join(' VE ')
  if (c.any) return c.any.map(describe).join(' VEYA ')
  if (c.not) return `DEĞİL (${describe(c.not)})`
  return `${sensorLabel(c.sensor)} ${OPS[c.op] || c.op} ${c.value}${unit(c.sensor)}`
}
function cmdText(a) {
  const c = a?.command
  if (!c) return ''
  const name = ACTUATORS[c.actuator] || c.actuator
  if (c.action === 'SET') return `${name} %${c.level}`
  return `${name} ${c.action === 'ON' ? 'aç' : 'kapat'}${c.durationSec ? ` ${c.durationSec} sn` : ''}`
}
function summary(r) {
  const cmd = r.then?.find((a) => a.command)
  return `${describe(r.when)}${r.forSec ? ` (${r.forSec} sn boyunca)` : ''} → ${cmdText(cmd) || 'uyarı'}${r.release ? ` · ${describe(r.release)} olunca bırak` : ''}`
}

const isSimple = (c) => c && 'sensor' in c && 'op' in c && 'value' in c
const blankCond = () => ({ sensor: 'temperature', op: '>', value: 30 })
const blankCmd = () => ({ actuator: 'fan', action: 'ON', level: 80, durationSec: '' })

// kural JSON -> form durumu (desteklenmeyen yapıda null döner)
function toForm(r) {
  let join = 'all', conds
  if (isSimple(r.when)) conds = [r.when]
  else if (r.when?.all?.every(isSimple)) conds = r.when.all
  else if (r.when?.any?.every(isSimple)) { join = 'any'; conds = r.when.any }
  else return null
  const cmds = (r.then || []).filter((a) => a.command), alerts = (r.then || []).filter((a) => a.alert)
  if (cmds.length > 1 || alerts.length > 1 || (!cmds.length && !alerts.length)) return null
  if (r.release && !isSimple(r.release)) return null
  const relCmds = (r.onRelease || []).filter((a) => a.command)
  if (relCmds.length > 1) return null
  const c = cmds[0]?.command
  return {
    id: r.id, description: r.description || '', enabled: r.enabled !== false, zone: r.zone || '*',
    priority: r.priority ?? 100, forSec: r.forSec ?? 0, cooldownSec: r.cooldownSec ?? 30,
    join, conds: conds.map((x) => ({ ...x })),
    hasCmd: !!c, cmd: c ? { ...blankCmd(), ...c, durationSec: c.durationSec ?? '' } : blankCmd(),
    severity: alerts[0]?.alert.severity || '', message: alerts[0]?.alert.message || '',
    useRelease: !!r.release, release: r.release ? { ...r.release } : blankCond(),
    relCmd: relCmds[0] ? { ...relCmds[0].command } : { actuator: c?.actuator || 'fan', action: 'OFF' },
    relExtra: (r.onRelease || []).filter((a) => !a.command),            // ör. bırakınca INFO uyarısı: korunur
  }
}

// form durumu -> kural JSON
function fromForm(f) {
  const conds = f.conds.map((c) => ({ sensor: c.sensor, op: c.op, value: Number(c.value) }))
  const then = []
  if (f.hasCmd) {
    const cmd = { actuator: f.cmd.actuator, action: f.cmd.action }
    if (f.cmd.action === 'SET') cmd.level = Number(f.cmd.level)
    if (f.cmd.action === 'ON' && f.cmd.durationSec !== '' && f.cmd.durationSec !== null) cmd.durationSec = Number(f.cmd.durationSec)
    then.push({ command: cmd })
  }
  if (f.severity) then.push({ alert: { severity: f.severity, message: f.message } })
  const rule = {
    id: f.id, description: f.description, enabled: f.enabled, zone: f.zone,
    priority: Number(f.priority), cooldownSec: Number(f.cooldownSec),
    when: conds.length === 1 ? conds[0] : { [f.join]: conds }, then, // NOSONAR: kural formatındaki "then" alanı (koşul → eylem), Promise değil
  }
  if (Number(f.forSec) > 0) rule.forSec = Number(f.forSec)
  if (f.useRelease) {
    rule.release = { sensor: f.release.sensor, op: f.release.op, value: Number(f.release.value) }
    rule.onRelease = [{ command: { actuator: f.relCmd.actuator, action: f.relCmd.action } }, ...f.relExtra]
  }
  return rule
}

const NEW_RULE = {
  id: 'yeni-kural', description: 'Sıcaklık 3 dk boyunca 32°C üstündeyse fanı aç, 29°C altına inince kapat',
  enabled: true, zone: '*', priority: 50, cooldownSec: 60, forSec: 180,
  when: { sensor: 'temperature', op: '>', value: 32 }, release: { sensor: 'temperature', op: '<', value: 29 },
  then: [{ command: { actuator: 'fan', action: 'SET', level: 80 } }, { alert: { severity: 'WARNING', message: 'Sıcaklık yüksek' } }], // NOSONAR: kural formatındaki alan, Promise değil
  onRelease: [{ command: { actuator: 'fan', action: 'OFF' } }],
}

const Sel = ({ label, value, onChange, options }) => (
  <label className="field">{label}
    <select value={value} onChange={(e) => onChange(e.target.value)}>
      {Object.entries(options).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
    </select>
  </label>
)
const Num = ({ label, value, onChange, step = 'any', min }) => (
  <label className="field">{label}<input type="number" step={step} min={min} value={value} onChange={(e) => onChange(e.target.value)} /></label>
)
const SENSOR_OPTS = Object.fromEntries(Object.entries(SENSORS).map(([k, v]) => [k, `${v.label}${v.unit ? ` (${v.unit})` : ''}`]))
const ZONE_OPTS = { '*': 'Tüm bölgeler', ...Object.fromEntries(ZONES.map((z) => [z, z])) }

const CROPS = { 'zone-A': 'Domates', 'zone-B': 'Marul', 'zone-C': 'Biber', 'zone-D': 'Çilek' }
const FILTERS = [['', 'Hepsi'], ...ZONES.map((z) => [z, CROPS[z]])]

export default function RulesPage() {
  const [rules, setRules] = useState([])
  const [zone, setZone] = useState('')          // liste filtresi; '*' kuralları her bölgede görünür
  const [sel, setSel] = useState(null)          // { original: id | null, form, json, mode: 'form' | 'json' }
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const open = (rule, original) => {
    const form = toForm(rule)
    setSel({ original, form, json: JSON.stringify(rule, null, 2), mode: form ? 'form' : 'json' })
    setError(''); setNotice('')
  }
  const load = (selectId) => api('/api/rules').then((rs) => {
    setRules(rs)
    const pick = rs.find((r) => r.id === selectId) || (!selectId && rs[0])
    if (pick) open(pick, pick.id)
  }).catch((e) => setError(e.message))
  useEffect(() => { void load() }, [])

  const f = sel?.form
  const setF = (patch) => setSel((s) => ({ ...s, form: { ...s.form, ...patch } }))
  const setCond = (i, patch) => setF({ conds: f.conds.map((c, j) => (j === i ? { ...c, ...patch } : c)) })

  const current = useMemo(() => {
    if (!sel) return null
    if (sel.mode === 'form' && sel.form) return fromForm(sel.form)
    try { return JSON.parse(sel.json) } catch { return null }
  }, [sel])

  const switchMode = () => {
    if (sel.mode === 'form') { setSel({ ...sel, mode: 'json', json: JSON.stringify(fromForm(sel.form), null, 2) }); return }
    let parsed
    try { parsed = JSON.parse(sel.json) } catch (e) { setError(`JSON hatalı: ${e.message}`); return }
    const form = toForm(parsed)
    if (!form) { setError('Bu kural formla düzenlenemiyor (iç içe koşul veya birden çok komut var). JSON görünümünde düzenleyin.'); return }
    setError(''); setSel({ ...sel, mode: 'form', form })
  }

  const save = async () => {
    setError(''); setNotice('')
    if (!current) { setError('JSON hatalı, kaydedilmedi.'); return }
    try {
      if (sel.original) await api(`/api/rules/${sel.original}`, { method: 'PUT', body: current })
      else await api('/api/rules', { method: 'POST', body: current })
      await load(current.id)
      setNotice('Kaydedildi. Kural motoru yeni kuralı hemen kullanıyor.')
    } catch (e) { setError(e.message) }
  }
  const remove = async () => {
    if (!window.confirm(`"${sel.original}" kuralı silinsin mi? Bu işlem geri alınamaz.`)) return
    try { await api(`/api/rules/${sel.original}`, { method: 'DELETE' }); setSel(null); await load() } catch (e) { setError(e.message) }
  }

  return (
    <>
      <header className="page-head">
        <div>
          <div className="eyebrow">Otomasyon</div><h1>Kurallar</h1>
          <p>Kaydettiğiniz değişiklik kural motoruna hemen gider; servisi yeniden başlatmak gerekmez.</p>
        </div>
        <button className="btn" type="button" onClick={() => open(NEW_RULE, null)}><IconPlus />Yeni kural</button>
      </header>

      <div className="rules-wrap">
        <section className="rule-list" aria-label="Kural listesi">
          <div className="seg" role="group" aria-label="Ürüne göre filtrele" style={{ alignSelf: 'flex-start' }}>
            {FILTERS.map(([k, label]) => (
              <button key={k} type="button" aria-pressed={zone === k} onClick={() => setZone(k)}>{label}</button>
            ))}
          </div>
          {rules.filter((r) => !zone || r.zone === zone || r.zone === '*').map((r) => {
            const crit = r.then?.some((a) => a.alert?.severity === 'CRITICAL')
            return (
              <button key={r.id} type="button" className={`rule-item ${r.enabled ? '' : 'off'}`}
                aria-pressed={sel?.original === r.id} onClick={() => open(r, r.id)}>
                <span className="top"><b>{r.id}</b>
                  <span className={`chip ${!r.enabled ? 'info' : crit ? 'crit' : 'info'}`}>{r.enabled ? `Öncelik ${r.priority ?? 100}` : 'Kapalı'}</span>
                </span>
                <span className="sum">{summary(r)}</span>
              </button>
            )
          })}
          {!rules.length && <div className="empty">Henüz kural yok.</div>}
          <p className="hint" style={{ margin: '6px 4px 0', lineHeight: 1.5 }}>Aynı cihazı iki kural isterse küçük öncelik numarası kazanır.</p>
        </section>

        {sel && (
          <section className="card editor" aria-label="Kural düzenleyici">
            <div className="ed-head">
              <h2>{sel.original || 'Yeni kural'}</h2>
              {sel.mode === 'form' && f && (
                <label className="check"><input type="checkbox" checked={f.enabled} onChange={(e) => setF({ enabled: e.target.checked })} />Etkin</label>
              )}
            </div>

            {sel.mode === 'json' || !f ? (
              <label className="field">Kural (JSON)
                <textarea spellCheck={false} value={sel.json} onChange={(e) => setSel({ ...sel, json: e.target.value })} />
              </label>
            ) : (
              <>
                <div className="grid4">
                  <label className="field">Kural adı (id)
                    <input value={f.id} disabled={!!sel.original} pattern="[a-z0-9-]+" onChange={(e) => setF({ id: e.target.value })} />
                  </label>
                  <label className="field wide">Açıklama<input value={f.description} onChange={(e) => setF({ description: e.target.value })} /></label>
                  <Sel label="Bölge" value={f.zone} onChange={(zone) => setF({ zone })} options={ZONE_OPTS} />
                  <Num label="Öncelik" value={f.priority} step="1" onChange={(priority) => setF({ priority })} />
                  <Num label="Koşul süresi (sn)" value={f.forSec} step="1" min="0" onChange={(forSec) => setF({ forSec })} />
                  <Num label="Bekleme (sn)" value={f.cooldownSec} step="1" min="0" onChange={(cooldownSec) => setF({ cooldownSec })} />
                </div>

                <fieldset className="box">
                  <legend>Ne zaman? <span>— koşul</span></legend>
                  {f.conds.length > 1 && (
                    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, fontSize: 14 }}>Şunlardan
                      <span className="seg" role="group" aria-label="Birleştirme">
                        <button type="button" aria-pressed={f.join === 'all'} onClick={() => setF({ join: 'all' })}>TÜMÜ</button>
                        <button type="button" aria-pressed={f.join === 'any'} onClick={() => setF({ join: 'any' })}>HERHANGİ BİRİ</button>
                      </span>sağlanırsa
                    </div>
                  )}
                  {f.conds.map((c, i) => (
                    <div key={i} className="cond-row">
                      <Sel label="Sensör" value={c.sensor} onChange={(sensor) => setCond(i, { sensor })} options={SENSOR_OPTS} />
                      <Sel label="Karşılaştırma" value={c.op} onChange={(op) => setCond(i, { op })} options={OPS} />
                      <Num label="Değer" value={c.value} onChange={(value) => setCond(i, { value })} />
                      <button type="button" className="icon-btn" aria-label="Koşulu sil" disabled={f.conds.length === 1}
                        onClick={() => setF({ conds: f.conds.filter((_, j) => j !== i) })}><IconClose /></button>
                    </div>
                  ))}
                  <button type="button" className="add-btn" onClick={() => setF({ conds: [...f.conds, blankCond()] })}>+ Koşul ekle</button>
                </fieldset>

                <fieldset className="box">
                  <legend>Ne yapsın?</legend>
                  <label className="check" style={{ minHeight: 32 }}>
                    <input type="checkbox" checked={f.hasCmd} onChange={(e) => setF({ hasCmd: e.target.checked })} />Cihaza komut gönder
                  </label>
                  {f.hasCmd && (
                    <div className="act-row">
                      <Sel label="Cihaz" value={f.cmd.actuator} onChange={(actuator) => setF({ cmd: { ...f.cmd, actuator } })} options={ACTUATORS} />
                      <Sel label="İşlem" value={f.cmd.action} onChange={(action) => setF({ cmd: { ...f.cmd, action } })} options={ACTIONS} />
                      {f.cmd.action === 'SET' && (
                        <Num label="Seviye (%)" value={f.cmd.level} min="0" onChange={(level) => setF({ cmd: { ...f.cmd, level } })} />
                      )}
                      {f.cmd.action === 'ON' && (
                        <Num label="Süre (sn, boş = sürekli)" value={f.cmd.durationSec} step="1" min="0"
                          onChange={(durationSec) => setF({ cmd: { ...f.cmd, durationSec } })} />
                      )}
                    </div>
                  )}
                  <div className="alert-row2">
                    <Sel label="Uyarı" value={f.severity} onChange={(severity) => setF({ severity })} options={SEVERITIES} />
                    {f.severity && <label className="field">Uyarı mesajı<input value={f.message} onChange={(e) => setF({ message: e.target.value })} /></label>}
                  </div>
                </fieldset>

                <fieldset className="box soft">
                  <legend>Ne zaman bıraksın? <span>— histerezis</span></legend>
                  <label className="check" style={{ minHeight: 32 }}>
                    <input type="checkbox" checked={f.useRelease} onChange={(e) => setF({ useRelease: e.target.checked })} />Bırakma koşulu kullan
                  </label>
                  {f.useRelease ? (
                    <>
                      <div className="rel-row">
                        <Sel label="Sensör" value={f.release.sensor} onChange={(sensor) => setF({ release: { ...f.release, sensor } })} options={SENSOR_OPTS} />
                        <Sel label="Karşılaştırma" value={f.release.op} onChange={(op) => setF({ release: { ...f.release, op } })} options={OPS} />
                        <Num label="Değer" value={f.release.value} onChange={(value) => setF({ release: { ...f.release, value } })} />
                        <Sel label="Bırakınca" value={`${f.relCmd.actuator}:${f.relCmd.action}`}
                          onChange={(v) => { const [actuator, action] = v.split(':'); setF({ relCmd: { actuator, action } }) }}
                          options={Object.fromEntries(Object.entries(ACTUATORS).flatMap(([k, n]) => [[`${k}:OFF`, `${n}: kapat`], [`${k}:ON`, `${n}: aç`]]))} />
                      </div>
                      <p className="hint" style={{ margin: 0 }}>
                        Koşul sağlanınca bir kez tetiklenir, bırakma koşulu gelene kadar aktif kalır; arada aç-kapa titreşimi olmaz.
                      </p>
                    </>
                  ) : (
                    <p className="hint" style={{ margin: 0 }}>Bırakma koşulu yoksa kural darbelidir: koşul sürdükçe bekleme süresi aralıklarla tekrar tetiklenir.</p>
                  )}
                </fieldset>
              </>
            )}

            {error && <div className="error" role="alert">{error}</div>}
            {notice && <div className="chip ok" role="status" style={{ alignSelf: 'flex-start', padding: '8px 12px', fontSize: 13 }}>{notice}</div>}
            <div className="ed-actions">
              <button className="btn" type="button" onClick={save}>Kaydet</button>
              <button className="btn ghost" type="button" onClick={switchMode}>{sel.mode === 'form' ? "JSON'u göster" : 'Formu göster'}</button>
              {!sel.original && <button className="btn ghost" type="button" onClick={() => { setSel(null); setError('') }}>Vazgeç</button>}
              {sel.original && <button className="btn danger-text push" type="button" onClick={remove}>Kuralı sil</button>}
            </div>
          </section>
        )}
      </div>
    </>
  )
}
