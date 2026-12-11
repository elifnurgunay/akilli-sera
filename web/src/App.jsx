// Uygulama iskeleti: giriş, menü, canlı uyarılar (Sahibi: Modül 1)
import { useCallback, useEffect, useState } from 'react'
import { NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { auth, setUnauthorizedHandler } from './api.js'
import { useLive } from './useLive.js'
import Toasts from './components/Toasts.jsx'
import Login from './pages/Login.jsx'
import LivePage from './pages/LivePage.jsx'
import RulesPage from './pages/RulesPage.jsx'
import HistoryPage from './pages/HistoryPage.jsx'
import EventsPage from './pages/EventsPage.jsx'
import HarvestsPage from './pages/HarvestsPage.jsx'
import ReportsPage from './pages/ReportsPage.jsx'

const NAV = [
  ['/', 'Canlı Panel'], ['/rules', 'Kurallar'], ['/history', 'Geçmiş'],
  ['/events', 'Olaylar'], ['/harvests', 'Hasat'], ['/reports', 'Raporlar'],
]

function Shell({ onLogout }) {
  const [toasts, setToasts] = useState([])
  const onAlert = useCallback((a) => {
    setToasts((t) => [...t.slice(-4), a])
    setTimeout(() => setToasts((t) => t.filter((x) => x.alertId !== a.alertId)), 8000)
  }, [])
  const { twins, connected } = useLive(onAlert)

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">🌱 Akıllı Sera</div>
        <nav>
          {NAV.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === '/'}>{label}</NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          <span className={`dot ${connected ? 'ok' : 'off'}`} /> {connected ? 'Canlı bağlantı' : 'Bağlanıyor…'}
          <button className="link" onClick={onLogout}>Çıkış</button>
        </div>
      </aside>
      <main className="content">
        <Routes>
          <Route path="/" element={<LivePage twins={twins} />} />
          <Route path="/rules" element={<RulesPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/events" element={<EventsPage />} />
          <Route path="/harvests" element={<HarvestsPage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
      </main>
      <Toasts items={toasts} />
    </div>
  )
}

export default function App() {
  const [token, setToken] = useState(auth.get())
  const logout = useCallback(() => { auth.set(null); setToken(null) }, [])
  useEffect(() => setUnauthorizedHandler(logout), [logout])

  if (!token) return <Login onLogin={(t) => { auth.set(t); setToken(t) }} />
  return <Shell onLogout={logout} />
}
