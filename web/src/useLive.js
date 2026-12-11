// Canlı veri: WebSocket ile ikiz durumları ve alarmlar (Sahibi: Modül 1)
import { useEffect, useRef, useState } from 'react'
import { liveSocketUrl } from './api.js'

export function useLive(onAlert) {
  const [twins, setTwins] = useState({})
  const [connected, setConnected] = useState(false)
  const alertRef = useRef(onAlert)
  alertRef.current = onAlert

  useEffect(() => {
    let ws
    let stopped = false
    let retry

    const connect = () => {
      ws = new WebSocket(liveSocketUrl())
      ws.onopen = () => setConnected(true)
      ws.onclose = () => {
        setConnected(false)
        if (!stopped) retry = setTimeout(connect, 3000)   // kopunca yeniden bağlan
      }
      ws.onmessage = (e) => {
        const ev = JSON.parse(e.data)
        if (ev.type === 'snapshot') {
          setTwins(Object.fromEntries(ev.twins.map((t) => [t.zone, t])))
        } else if (ev.type === 'twin_state') {
          setTwins((prev) => ({ ...prev, [ev.data.zone]: ev.data }))
        } else if (ev.type === 'actuator_state') {
          const a = ev.data
          setTwins((prev) => {
            const t = prev[a.zone]
            if (!t) return prev
            const actuators = { ...t.actuators, [a.actuatorId]: { state: a.state, level: a.level, mode: a.mode } }
            return { ...prev, [a.zone]: { ...t, actuators } }
          })
        } else if (ev.type === 'alert') {
          alertRef.current?.(ev.data)
        }
      }
    }
    connect()
    return () => { stopped = true; clearTimeout(retry); ws?.close() }
  }, [])

  return { twins, connected }
}
