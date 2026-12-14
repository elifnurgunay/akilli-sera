// Uygulama iskeleti: giriş, açılış animasyonu, yan menü, canlı uyarılar (Sahibi: Modül 1)
import { useCallback, useEffect, useState } from 'react'
import { NavLink, Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { auth, setUnauthorizedHandler } from './api.js'
import { useLive } from './useLive.js'
import Toasts from './components/Toasts.jsx'
import { IconEvents, IconHarvest, IconHistory, IconLive, IconReports, IconRules, Logo } from './components/Icons.jsx'
import Login from './pages/Login.jsx'
import Intro from './pages/Intro.jsx'
import LivePage from './pages/LivePage.jsx'
import RulesPage from './pages/RulesPage.jsx'
import HistoryPage from './pages/HistoryPage.jsx'
import EventsPage from './pages/EventsPage.jsx'
import HarvestsPage from './pages/HarvestsPage.jsx'
import ReportsPage from './pages/ReportsPage.jsx'

const NAV = [
  ['/', 'Canlı Panel', IconLive], ['/rules', 'Kurallar', IconRules], ['/events', 'Olaylar', IconEvents],
  ['/history', 'Geçmiş', IconHistory], ['/harvests', 'Hasat', IconHarvest], ['/reports', 'Raporlar', IconReports],
]

function Shell({ onLogout }) {
  const [toasts, setToasts] = useState([])
  const [liveAlerts, setLiveAlerts] = useState([])
  const onAlert = useCallback((a) => {
    setToasts((t) => [...t.slice(-3), a])
    setLiveAlerts((l) => [a, ...l].slice(0, 10))
    setTimeout(() => setToasts((t) => t.filter((x) => x.alertId !== a.alertId)), 8000)
  }, [])
  const { twins, connected } = useLive(onAlert)

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand"><Logo />Akıllı Sera</div>
        <nav className="nav" aria-label="Ana menü">
          {NAV.map(([to, label, Icon]) => (
            <NavLink key={to} to={to} end={to === '/'}><Icon />{label}</NavLink>
          ))}
        </nav>
        <div className="side-foot">
          <div className="conn"><span className={`dot ${connected ? 'on' : ''}`} />{connected ? 'Canlı veri bağlı' : 'Bağlanıyor…'}</div>
          <div className="user"><span>admin</span><button type="button" onClick={onLogout}>Çıkış</button></div>
        </div>
      </aside>
      <main className="content">
        <Routes>
          <Route path="/" element={<LivePage twins={twins} connected={connected} liveAlerts={liveAlerts} />} />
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
  const [intro, setIntro] = useState(false)          // sadece girişten hemen sonra gösterilir
  const navigate = useNavigate()
  const logout = useCallback(() => { auth.set(null); setToken(null) }, [])
  useEffect(() => setUnauthorizedHandler(logout), [logout])

  if (!token) {
    return <Login onLogin={(t) => { auth.set(t); setToken(t); setIntro(true); navigate('/') }} />
  }
  if (intro) return <Intro onDone={() => setIntro(false)} />
  return <Shell onLogout={logout} />
}
