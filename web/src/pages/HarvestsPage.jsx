// Hasat kaydı + iklim kıyası (verim analizi 1. aşama) (Sahibi: Modül 4)
// TODO(storage, 2. aşama): ML tahmini için "Tahmini verim" sütunu
import { useEffect, useState } from 'react'
import { api, ZONES } from '../api.js'

const CROPS = { 'zone-A': 'Domates', 'zone-B': 'Marul', 'zone-C': 'Biber', 'zone-D': 'Çilek' }
const day = (ms) => new Date(ms).toLocaleDateString('sv-SE')      // yerel gün, YYYY-AA-GG
const today = () => day(Date.now())
const monthAgo = () => day(Date.now() - 30 * 864e5)
const num = (v, d = 1) => (v === null || v === undefined ? '—' : (+v).toLocaleString('tr-TR', { minimumFractionDigits: d, maximumFractionDigits: d }))
const withUnit = (v, d, f) => (v === null || v === undefined ? '—' : f(num(v, d)))
const dshort = (s) => new Date(s).toLocaleDateString('tr-TR', { day: 'numeric', month: 'short', timeZone: 'UTC' })  // UTC kaydedilir: gün kaymasın

// Aynı bölgede en az iki hasat varsa son ikisini karşılaştırır (gerçek kayıtlardan)
function compare(rows) {
  const byZone = {}
  rows.forEach((h) => { (byZone[h.zone] ||= []).push(h) })
  const pairs = Object.values(byZone).filter((l) => l.length >= 2)
    .map((l) => l.sort((a, b) => new Date(b.period_end) - new Date(a.period_end)).slice(0, 2))
  if (!pairs.length) return null
  const [last, prev] = pairs.sort((a, b) => new Date(b[0].period_end) - new Date(a[0].period_end))[0]
  const dy = last.yield_kg - prev.yield_kg
  // İklim kıyası ancak iki dönemin de sensör verisi varsa anlamlıdır (veri yok ≠ "0 saat hedef dışı")
  return { last, prev, dy, climate: !!(last.hours_with_data && prev.hours_with_data) }
}

export default function HarvestsPage() {
  const [rows, setRows] = useState([])
  const [form, setForm] = useState({ zone: 'zone-A', crop: CROPS['zone-A'], period_start: monthAgo(), period_end: today(), yield_kg: '', note: '' })
  const [error, setError] = useState('')

  const load = () => api('/api/harvests').then(setRows).catch((e) => setError(e.message))
  useEffect(() => { void load() }, [])

  const submit = async (e) => {
    e.preventDefault(); setError('')
    try {
      await api('/api/harvests', {
        method: 'POST',
        body: { ...form, yield_kg: +form.yield_kg, note: form.note || null,
          period_start: `${form.period_start}T00:00:00Z`, period_end: `${form.period_end}T23:59:59Z` },
      })
      setForm({ ...form, yield_kg: '', note: '' }); await load()
    } catch (err) { setError(err.message) }
  }
  const remove = async (id) => {
    if (!window.confirm('Hasat kaydı silinsin mi? Bu işlem geri alınamaz.')) return
    try { await api(`/api/harvests/${id}`, { method: 'DELETE' }); await load() } catch (e) { setError(e.message) }
  }
  const cmp = compare(rows)

  return (
    <>
      <header className="page-head">
        <div>
          <div className="eyebrow">Verim analizi</div><h1>Hasat</h1>
          <p>Hasat miktarını girin; sistem o dönemin iklim ortalamalarını yanına koyar. Hangi koşulların daha iyi verim getirdiğini buradan karşılaştırırsınız.</p>
        </div>
      </header>

      <form className="card" onSubmit={submit} style={{ display: 'flex', flexDirection: 'column', gap: 16 }} aria-label="Hasat ekle">
        <h2 className="section-title">Hasat ekle</h2>
        <div className="form-grid">
          <label className="field">Bölge
            <select value={form.zone} onChange={(e) => setForm({ ...form, zone: e.target.value, crop: CROPS[e.target.value] })}>
              {ZONES.map((z) => <option key={z} value={z}>{z} · {CROPS[z]}</option>)}
            </select>
          </label>
          <label className="field">Ürün<input value={form.crop} onChange={(e) => setForm({ ...form, crop: e.target.value })} required /></label>
          <label className="field">Dönem başı<input type="date" value={form.period_start} onChange={(e) => setForm({ ...form, period_start: e.target.value })} required /></label>
          <label className="field">Dönem sonu<input type="date" value={form.period_end} onChange={(e) => setForm({ ...form, period_end: e.target.value })} required /></label>
          <label className="field">Miktar (kg)<input type="number" min="0" step="0.1" value={form.yield_kg} onChange={(e) => setForm({ ...form, yield_kg: e.target.value })} required /></label>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: 14 }}>
          <label className="field" style={{ flex: '1 1 320px' }}>Not (isteğe bağlı)
            <input value={form.note} placeholder="ör. hasattan önce 3 gün sıcak hava dalgası" onChange={(e) => setForm({ ...form, note: e.target.value })} />
          </label>
          <button type="submit" className="btn" style={{ minHeight: 44, minWidth: 140 }}>Kaydet</button>
        </div>
      </form>
      {error && <div className="error" role="alert">{error}</div>}

      <section style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'baseline', gap: 10 }}>
          <h2 className="section-title">Hasatlar ve dönem iklimi</h2>
          <span className="hint">Hedef dışı süre: herhangi bir sensörün ürünün hedef aralığı dışında geçirdiği saat (sensör·saat)</span>
        </div>
        <div className="table-box">
          <table className="t" style={{ minWidth: 960 }}>
            <thead><tr>
              <th scope="col" style={{ width: '15%' }}>Bölge</th><th scope="col" style={{ width: '13%' }}>Dönem</th>
              <th scope="col" className="num" style={{ width: '10%' }}>Miktar</th><th scope="col" className="num" style={{ width: '10%' }}>Ort. sıcaklık</th>
              <th scope="col" className="num" style={{ width: '9%' }}>Ort. nem</th><th scope="col" className="num" style={{ width: '10%' }}>Ort. CO₂</th>
              <th scope="col" className="num" style={{ width: '8%' }}>Ort. pH</th><th scope="col" style={{ width: '17%' }}>Hedef dışı süre</th>
              <th scope="col" style={{ width: '8%' }}><span className="sr-only">İşlem</span></th>
            </tr></thead>
            <tbody>
              {rows.map((h) => {
                const share = h.hours_with_data ? Math.round((100 * h.hours_out_of_range) / h.hours_with_data) : 0
                return (
                  <tr key={h.id}>
                    <td><b>{h.zone} · {h.crop}</b>{h.note && <div className="hint">{h.note}</div>}</td>
                    <td>{dshort(h.period_start)} – {dshort(h.period_end)}</td>
                    <td className="num"><b>{num(h.yield_kg)} kg</b></td>
                    <td className="num">{withUnit(h.avg_temperature, 1, (v) => `${v} °C`)}</td>
                    <td className="num">{withUnit(h.avg_humidity, 0, (v) => `%${v}`)}</td>
                    <td className="num">{withUnit(h.avg_co2, 0, (v) => `${v} ppm`)}</td>
                    <td className="num">{num(h.avg_ph, 2)}</td>
                    <td>{h.hours_with_data
                      ? <><span className={`chip ${share >= 3 ? 'warn' : 'ok'}`}>{h.hours_out_of_range} sa</span> <span className="hint">%{share}</span></>
                      : <span className="chip info">Sensör verisi yok</span>}</td>
                    <td><button className="btn danger-text sm" type="button" onClick={() => remove(h.id)}>Sil</button></td>
                  </tr>
                )
              })}
              {!rows.length && <tr><td colSpan={9} className="empty" style={{ padding: 16 }}>Henüz hasat kaydı yok. Yukarıdaki formdan ilk hasadı ekleyin.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>

      <section className="insight">
        {cmp && (
          <div className="dark">
            <small>{cmp.last.crop} · {dshort(cmp.prev.period_end)} → {dshort(cmp.last.period_end)}</small>
            <div className="big">
              Verim {num(Math.abs(cmp.dy))} kg {cmp.dy >= 0 ? 'arttı' : 'düştü'}{cmp.climate && `; hedef dışı süre ${cmp.prev.hours_out_of_range} saatten ${cmp.last.hours_out_of_range} saate ${cmp.last.hours_out_of_range >= cmp.prev.hours_out_of_range ? 'çıktı' : 'indi'}`}.
            </div>
            <small>{cmp.climate
              ? `Ortalama sıcaklık ${num(cmp.prev.avg_temperature)} °C → ${num(cmp.last.avg_temperature)} °C`
              : 'Dönemlerden birinde sensör verisi yok; iklim kıyası yapılamıyor.'}</small>
          </div>
        )}
        <div className="light">
          <b>SONRAKİ AŞAMA</b>
          <div style={{ fontSize: 15, lineHeight: 1.5 }}>Yeterli hasat kaydı birikince bu tablodan haftalık verim tahmini (makine öğrenmesi) eklenebilir.</div>
        </div>
      </section>
    </>
  )
}
