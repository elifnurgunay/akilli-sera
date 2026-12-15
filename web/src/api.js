// API istemcisi (Sahibi: Modül 1). Tüm sayfalar sunucuyla sadece buradan konuşur.
const KEY = 'sera.token'

export const auth = {
  get() {
    try { return localStorage.getItem(KEY) } catch { return null }
  },
  set(token) {
    try { token ? localStorage.setItem(KEY, token) : localStorage.removeItem(KEY) } catch { /* yoksay */ }
  },
}

export class ApiError extends Error {
  constructor(status, message) { super(message); this.status = status }
}

let onUnauthorized = () => {}
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn }

export async function api(path, { method = 'GET', body, raw = false } = {}) {
  const headers = {}
  const token = auth.get()
  if (token) headers.Authorization = `Bearer ${token}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  const res = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
  if (res.status === 401 && path !== '/api/auth/login') onUnauthorized()
  if (!res.ok) {
    let msg = res.statusText
    try {
      const data = await res.json()
      msg = typeof data.detail === 'string' ? data.detail
        : Array.isArray(data.detail) ? data.detail.map((d) => d.msg).join('; ') : msg
    } catch { /* gövde JSON değil */ }
    throw new ApiError(res.status, msg)
  }
  if (raw) return res
  return res.status === 204 ? null : res.json()
}

// Yetki başlığı gerektiren dosya indirme (CSV/PDF)
export async function download(path) {
  const res = await api(path, { raw: true })
  const name = /filename="([^"]+)"/.exec(res.headers.get('Content-Disposition') || '')?.[1] || 'rapor'
  const url = URL.createObjectURL(await res.blob())
  const a = Object.assign(document.createElement('a'), { href: url, download: name })
  a.click()
  URL.revokeObjectURL(url)
}

export function liveSocketUrl() {
  // Göreli adres: tarayıcı sayfanın kendi adresine (ws/wss) bağlanır, başka bir sunucuya yönlendirilemez.
  return `/api/ws?token=${encodeURIComponent(auth.get() || '')}`
}

export const SENSORS = {
  temperature: { label: 'Sıcaklık', unit: '°C', range: [18, 28] },
  humidity: { label: 'Nem', unit: '%', range: [50, 80] },
  co2: { label: 'CO₂', unit: 'ppm', range: [400, 1200] },
  ph: { label: 'pH', unit: '', range: [5.5, 6.5] },
}
export const ACTUATORS = { valve: 'Sulama vanası', fan: 'Fan', lamp: 'Büyüme lambası', doser: 'pH dozaj pompası' }
export const ZONES = ['zone-A', 'zone-B', 'zone-C', 'zone-D']
