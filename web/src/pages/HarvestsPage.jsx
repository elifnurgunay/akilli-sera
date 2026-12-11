// Hasat kaydı + iklim kıyası (verim analizi 1. aşama) (Sahibi: Modül 4)
// TODO(storage, 2. aşama): ML tahmini için "Tahmini verim" sütunu
import { useEffect, useState } from 'react'
import { api, ZONES } from '../api.js'

const CROPS = { 'zone-A': 'Domates', 'zone-B': 'Marul', 'zone-C': 'Biber', 'zone-D': 'Çilek' }
const today = () => new Date().toISOString().slice(0, 10)
const monthAgo = () => new Date(Date.now() - 30 * 864e5).toISOString().slice(0, 10)
const num = (v, d = 1) => (v === null || v === undefined ? '—' : (+v).toFixed(d))

export default function HarvestsPage() {
  const [rows, setRows] = useState([])
  const [form, setForm] = useState({ zone: 'zone-A', crop: CROPS['zone-A'], period_start: monthAgo(), period_end: today(), yield_kg: '', note: '' })
  const [error, setError] = useState('')

  const load = () => api('/api/harvests').then(setRows).catch((e) => setError(e.message))
  useEffect(() => { load() }, [])

  const submit = async (e) => {
    e.preventDefault(); setError('')
    try {
      await api('/api/harvests', {
        method: 'POST',
        body: { ...form, yield_kg: +form.yield_kg, note: form.note || null,
          period_start: `${form.period_start}T00:00:00Z`, period_end: `${form.period_end}T23:59:59Z` },
      })
      setForm({ ...form, yield_kg: '', note: '' }); load()
    } catch (err) { setError(err.message) }
  }

  const remove = async (id) => {
    if (!window.confirm('Hasat kaydı silinsin mi?')) return
    try { await api(`/api/harvests/${id}`, { method: 'DELETE' }); load() } catch (e) { setError(e.message) }
  }

  return (
    <>
      <h2>Hasat ve İklim Kıyası</h2>
      <p className="muted">Hasat miktarını girin; sistem o dönemin iklim ortalamalarını ve normal aralık dışında geçen saatleri yanına koyar.</p>
      <form className="card form-grid" onSubmit={submit}>
        <label>Bölge
          <select value={form.zone} onChange={(e) => setForm({ ...form, zone: e.target.value, crop: CROPS[e.target.value] })}>
            {ZONES.map((z) => <option key={z}>{z}</option>)}
          </select>
        </label>
        <label>Ürün<input value={form.crop} onChange={(e) => setForm({ ...form, crop: e.target.value })} required /></label>
        <label>Dönem başı<input type="date" value={form.period_start} onChange={(e) => setForm({ ...form, period_start: e.target.value })} required /></label>
        <label>Dönem sonu (hasat)<input type="date" value={form.period_end} onChange={(e) => setForm({ ...form, period_end: e.target.value })} required /></label>
        <label>Verim (kg)<input type="number" min="0" step="0.1" value={form.yield_kg} onChange={(e) => setForm({ ...form, yield_kg: e.target.value })} required /></label>
        <label>Not<input value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} /></label>
        <button>Hasadı kaydet</button>
      </form>
      {error && <div className="error">{error}</div>}
      <table className="table">
        <thead><tr><th>Bölge</th><th>Ürün</th><th>Dönem</th><th>Verim</th><th>Ort. sıcaklık</th><th>Ort. nem</th><th>Ort. CO₂</th><th>Ort. pH</th><th title="Her sensör tipinin her saati bir sayılır">Aralık dışı (sensör·saat)</th><th /></tr></thead>
        <tbody>
          {rows.map((h) => (
            <tr key={h.id}>
              <td>{h.zone}</td><td>{h.crop}</td>
              <td className="nowrap">{new Date(h.period_start).toLocaleDateString('tr-TR')} – {new Date(h.period_end).toLocaleDateString('tr-TR')}</td>
              <td><b>{num(h.yield_kg)} kg</b></td>
              <td>{num(h.avg_temperature)} °C</td><td>%{num(h.avg_humidity)}</td><td>{num(h.avg_co2, 0)}</td><td>{num(h.avg_ph, 2)}</td>
              <td className={h.hours_out_of_range > 0 ? 'warn' : ''}>{h.hours_out_of_range} / {h.hours_with_data}</td>
              <td><button className="danger" onClick={() => remove(h.id)}>Sil</button></td>
            </tr>
          ))}
          {!rows.length && <tr><td colSpan={10} className="muted">Henüz hasat kaydı yok</td></tr>}
        </tbody>
      </table>
    </>
  )
}
