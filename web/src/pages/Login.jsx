// Giriş sayfası (Sahibi: Modül 1)
import { useState } from 'react'
import { api } from '../api.js'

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
      setError(err.message)
    } finally { setBusy(false) }
  }

  return (
    <div className="login">
      <form className="card login-card" onSubmit={submit}>
        <h1>🌱 Akıllı Sera</h1>
        <label>Kullanıcı adı
          <input value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} autoComplete="username" />
        </label>
        <label>Şifre
          <input type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} autoComplete="current-password" />
        </label>
        {error && <div className="error">{error}</div>}
        <button disabled={busy}>{busy ? 'Giriş yapılıyor…' : 'Giriş yap'}</button>
      </form>
    </div>
  )
}
