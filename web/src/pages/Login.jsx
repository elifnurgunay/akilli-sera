// Giriş sayfası (Sahibi: Modül 1)
import { useState } from 'react'
import { api } from '../api.js'
import { Logo } from '../components/Icons.jsx'

export default function Login({ onLogin }) {
  const [form, setForm] = useState({ username: 'admin', password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const r = await api('/api/auth/login', { method: 'POST', body: form })
      onLogin(r.access_token)
    } catch (err) {
      setError(err.status === 401 ? 'Kullanıcı adı veya şifre hatalı.' : err.message)
    } finally { setBusy(false) }
  }

  return (
    <div className="login">
      <section className="login-hero">
        <div className="brand login-brand" style={{ fontSize: 22, padding: 0 }}><Logo size={40} />Akıllı Sera</div>
        <div>
          <h1>Dört bölge, tek ekran.</h1>
          <p>Sıcaklık, nem, CO₂ ve pH değerlerini canlı izleyin; kurallar fanı ve vanayı sizin yerinize yönetsin, gerektiğinde kontrolü elinize alın.</p>
        </div>
        <svg className="deco" viewBox="0 0 400 400" aria-hidden="true">
          <circle cx="200" cy="200" r="190" fill="none" stroke="#4E8D9C" strokeWidth="1.5" opacity=".55" />
          <circle cx="200" cy="200" r="140" fill="none" stroke="#4E8D9C" strokeWidth="1.5" opacity=".45" />
          <circle cx="200" cy="200" r="90" fill="#85C79A" opacity=".18" />
          <path d="M150 260c0-70 45-115 120-115 0 80-45 120-100 120M175 240l50-50" fill="none" stroke="#85C79A"
            strokeWidth="10" strokeLinecap="round" strokeLinejoin="round" opacity=".7" />
        </svg>
      </section>
      <section className="login-form-wrap">
        <form className="login-form" onSubmit={submit}>
          <div>
            <h2>Giriş yap</h2>
            <p className="hint" style={{ margin: '8px 0 0', fontSize: 15 }}>Yönetici hesabınızla devam edin.</p>
          </div>
          <label className="field">Kullanıcı adı
            <input value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} autoComplete="username" required />
          </label>
          <label className="field">Şifre
            <input type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })}
              autoComplete="current-password" required />
            <span className="hint">Şifre, proje klasöründeki .env dosyasında ADMIN_PASSWORD satırındadır.</span>
          </label>
          {error && <div className="error" role="alert">{error}</div>}
          <button type="submit" className="btn" disabled={busy}>{busy ? 'Giriş yapılıyor…' : 'Giriş yap'}</button>
        </form>
      </section>
    </div>
  )
}
