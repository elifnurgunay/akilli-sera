// Girişten sonra 5 saniyelik açılış animasyonu (Sahibi: Modül 1)
// Değerler hedefe gelir, lamba yanar, çiçek açar; bitince panele geçilir.
// Esc tuşu veya "Geç" düğmesi animasyonu atlar. "Hareketi azalt" ayarında hiç oynatılmaz.
import { useEffect, useRef, useState } from 'react'

const DURATION_MS = 5000
const clamp = (x) => (x < 0 ? 0 : x > 1 ? 1 : x)
const ease = (x) => { const c = clamp(x); return c * c * (3 - 2 * c) }
const mix = (c1, c2, f) => {
  const h = (c) => [1, 3, 5].map((i) => Number.parseInt(c.slice(i, i + 2), 16))
  const A = h(c1), B = h(c2)
  return `rgb(${A.map((x, i) => Math.round(x + (B[i] - x) * f)).join(',')})`
}

// [ad, başlangıç, hedef, başlangıç zamanı, bitiş zamanı] — zamanlar 0..1 arası
const SENSORS = [
  ['Sıcaklık', 34.6, 24.0, 0.10, 0.40],
  ['Nem', 36, 65, 0.20, 0.48],
  ['CO₂', 1580, 780, 0.30, 0.56],
  ['pH', 7.3, 6.0, 0.38, 0.60],
  ['Işık', 1800, 12000, 0.46, 0.66],
]
const DROP = 'M24 6 C24 6 6 30 6 46 a18 18 0 0 0 36 0 C42 30 24 6 24 6 Z'

function GaugeIcon({ idx, v, ok, running }) {
  const color = ok ? '#85C79A' : '#F2C266'
  if (idx === 0) {
    const mercH = 6 + 44 * clamp((v - 10) / 30)
    return (
      <svg width="40" height="64" viewBox="0 0 40 72" aria-hidden="true">
        <rect x="14" y="4" width="12" height="52" rx="6" fill="rgba(237,247,189,.08)" stroke="#D8E6C8" strokeWidth="1.5" />
        <rect x="17" y={56 - mercH} width="6" height={mercH} rx="3" fill={color} />
        <circle cx="20" cy="60" r="9" fill={color} stroke="#D8E6C8" strokeWidth="1.5" />
        <path d="M28 14h5M28 24h4M28 34h5M28 44h4" stroke="#D8E6C8" strokeWidth="1.2" opacity=".6" />
      </svg>
    )
  }
  if (idx === 1) {
    return (
      <svg width="48" height="64" viewBox="0 0 48 72" aria-hidden="true">
        <defs><clipPath id="intro-drop"><path d={DROP} /></clipPath></defs>
        <path d={DROP} fill="rgba(237,247,189,.08)" />
        <rect x="0" y={6 + 58 * (1 - clamp(v / 100))} width="48" height="72" fill="#9FD3DF" clipPath="url(#intro-drop)" />
        <path d={DROP} fill="none" stroke="#D8E6C8" strokeWidth="1.5" />
        <path d="M15 46a9 9 0 0 0 6 8" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" opacity=".55" />
      </svg>
    )
  }
  if (idx === 2) {
    const ang = -90 + 180 * clamp((v - 300) / 1500)
    return (
      <svg width="76" height="56" viewBox="0 0 76 56" aria-hidden="true">
        <path d="M10 46 A28 28 0 0 1 38 18" fill="none" stroke="#85C79A" strokeWidth="7" strokeLinecap="round" />
        <path d="M38 18 A28 28 0 0 1 58 26" fill="none" stroke="#F2C266" strokeWidth="7" />
        <path d="M58 26 A28 28 0 0 1 66 46" fill="none" stroke="#E07A5F" strokeWidth="7" strokeLinecap="round" />
        <g transform="translate(38 46)">
          <g transform={`rotate(${ang.toFixed(1)})`}><path d="M0 0 L0 -24" stroke="#EDF7BD" strokeWidth="3" strokeLinecap="round" /></g>
          <circle r="5" fill="#EDF7BD" />
        </g>
      </svg>
    )
  }
  if (idx === 3) {
    const liquid = mix('#4FA8C0', '#B9D86A', clamp((7.3 - v) / 1.3))
    return (
      <svg width="48" height="64" viewBox="0 0 48 72" aria-hidden="true">
        <path d="M18 34 L8 60 a6 6 0 0 0 5.5 8 h21 a6 6 0 0 0 5.5 -8 L30 34 Z" fill={liquid} />
        <path d="M18 6 h12 M19 6 v26 L7 60 a7 7 0 0 0 6.5 9.5 h21 a7 7 0 0 0 6.5 -9.5 L29 32 V6" fill="none" stroke="#D8E6C8"
          strokeWidth="1.6" strokeLinejoin="round" />
        <circle cx="20" cy="54" r="2.5" fill="#fff" opacity={running ? 0.8 : 0} />
        <circle cx="27" cy="46" r="1.8" fill="#fff" opacity={running ? 0.8 : 0} />
      </svg>
    )
  }
  const f = clamp((v - 1800) / 10200)
  return (
    <svg width="56" height="64" viewBox="0 0 56 72" aria-hidden="true">
      <circle cx="28" cy="28" r={10 + 16 * f} fill="#FFF6C8" opacity={0.45 * f} />
      <g stroke="#FFF6C8" strokeWidth="2.2" strokeLinecap="round" opacity={f}><path d="M28 2v6M6 28h6M44 28h6M12 12l4 4M44 12l-4 4" /></g>
      <path d="M28 12a16 16 0 0 0-9 29c2 1.6 3 3.5 3 6h12c0-2.5 1-4.4 3-6a16 16 0 0 0-9-29z" fill={mix('#6F8F9A', '#FFF3B0', f)}
        stroke="#D8E6C8" strokeWidth="1.5" />
      <rect x="22" y="49" width="12" height="9" rx="2" fill="#4E8D9C" />
      <path d="M22 53h12" stroke="#123458" strokeWidth="1.2" />
    </svg>
  )
}

export default function Intro({ onDone }) {
  const [t, setT] = useState(0)
  const doneRef = useRef(onDone)
  doneRef.current = onDone
  const skipRef = useRef(null)

  useEffect(() => {
    let raf = 0, timer = 0, finished = false
    const finish = (delay) => {
      if (finished) return
      finished = true
      cancelAnimationFrame(raf)
      timer = setTimeout(() => doneRef.current(), delay)
    }
    const onKey = (e) => { if (e.key === 'Escape') finish(0) }
    window.addEventListener('keydown', onKey)
    skipRef.current?.focus({ preventScroll: true })

    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    if (reduce) { setT(1); finish(0) } else {
      const t0 = performance.now()
      const step = (now) => {
        const x = Math.min(1, (now - t0) / DURATION_MS)
        setT(x)
        if (x < 1) raf = requestAnimationFrame(step)
        else finish(500)          // son kareyi yarım saniye göster, sonra panele geç
      }
      raf = requestAnimationFrame(step)
    }
    return () => { window.removeEventListener('keydown', onKey); cancelAnimationFrame(raf); clearTimeout(timer) }
  }, [])

  const win = (a, b) => ease((t - a) / (b - a))
  const hum = win(0.20, 0.48)
  const lamp = win(0.46, 0.56)
  const bloom = win(0.68, 0.92)
  const allIdeal = win(0.46, 0.66) >= 1
  const headline = t >= 1 ? 'Sera hazır' : allIdeal ? 'Koşullar ideal' : 'Sera hazırlanıyor'
  const leaf = `scale(${(0.3 + 0.7 * bloom).toFixed(2)})`
  const fan = `rotate(${Math.round(t * 1440 * (1 - win(0.4, 0.55)))})`

  return (
    <div className="intro">
      <div className="intro-skip"><button ref={skipRef} type="button" onClick={() => doneRef.current()}>Geç</button></div>
      <div className="intro-head">
        <div className="kicker">Akıllı Sera</div>
        <h1 aria-live="polite">{headline}</h1>
      </div>

      <div className="intro-stage">
        <svg className="ring" viewBox="0 0 720 640" aria-hidden="true">
          <circle cx="360" cy="320" r="250" fill="none" stroke="#4E8D9C" strokeWidth="1.5" strokeDasharray="4 8" opacity=".5" />
        </svg>
        <svg className="house" viewBox="0 0 600 420" role="img" aria-label="Sera içinde açan çiçek">
          <polygon points="282,166 318,166 360,250 240,250" fill="#F6FBDA" opacity={0.55 * lamp} />
          <line x1="40" y1="392" x2="560" y2="392" stroke="#4E8D9C" strokeWidth="2" opacity=".6" />
          <path d="M110 392 V200 L300 96 L490 200 V392 Z" fill="#4E8D9C" fillOpacity=".10" stroke="#4E8D9C" strokeWidth="3" strokeLinejoin="round" />
          <path d="M110 200 H490 M173 392 V165 M236 392 V131 M300 392 V96 M364 392 V131 M427 392 V165 M110 296 H490" fill="none"
            stroke="#4E8D9C" strokeWidth="1.5" opacity=".55" />
          <line x1="300" y1="96" x2="300" y2="146" stroke="#4E8D9C" strokeWidth="2" />
          <path d="M280 166 Q300 140 320 166 Z" fill="#4E8D9C" />
          <ellipse cx="300" cy="166" rx="12" ry="4" fill={lamp > 0.3 ? '#FFF6C8' : '#8FB4BE'} />
          <g opacity={hum * (1 - win(0.55, 0.7) * 0.6)}>
            <circle cx="150" cy="235" r="3" fill="#EDF7BD" /><circle cx="190" cy="262" r="2.5" fill="#EDF7BD" /><circle cx="160" cy="290" r="2" fill="#EDF7BD" />
            <circle cx="445" cy="240" r="3" fill="#EDF7BD" /><circle cx="410" cy="270" r="2.5" fill="#EDF7BD" /><circle cx="450" cy="300" r="2" fill="#EDF7BD" />
          </g>
          <g transform="translate(140 340)">
            <circle r="18" fill="none" stroke="#85C79A" strokeWidth="2" opacity=".7" />
            <g transform={fan}><path d="M0 0 L0 -14 M0 0 L12 7 M0 0 L-12 7" stroke="#85C79A" strokeWidth="3" strokeLinecap="round" /></g>
          </g>
          <path d="M300 372 C298 330 304 300 300 262" fill="none" stroke="#85C79A" strokeWidth="5" strokeLinecap="round" />
          <g transform="translate(300 330)">
            <g transform={leaf}><path d="M0 0 C-14 -18 -44 -20 -58 -6 C-40 6 -16 8 0 0 Z" fill="#85C79A" /></g>
            <g transform={leaf}><path d="M0 -14 C14 -32 44 -34 58 -20 C40 -8 16 -6 0 -14 Z" fill="#6FB386" /></g>
          </g>
          <g transform="translate(300 252)">
            <circle r={20 + 50 * bloom} fill="#EDF7BD" opacity={0.18 * bloom} />
            {Array.from({ length: 8 }, (_, i) => {
              const ang = i * 45 * bloom + (1 - bloom) * (i % 2 ? 6 : -6)
              return (
                <g key={i} transform={`rotate(${ang.toFixed(1)}) scale(${(0.42 + 0.58 * bloom).toFixed(3)})`}>
                  <ellipse cx="0" cy="-26" rx="13" ry="28" fill={bloom > 0.15 ? (i % 2 ? '#EDF7BD' : '#F6FBDA') : '#85C79A'}
                    stroke="#123458" strokeWidth="1.2" strokeOpacity=".25" />
                </g>
              )
            })}
            <circle r={5 + 7 * bloom} fill="#E8A33D" />
          </g>
          <path d="M262 372 H338 L330 404 H270 Z" fill="#4E8D9C" />
          <rect x="256" y="364" width="88" height="12" rx="4" fill="#5FA0B0" />
        </svg>

        {SENSORS.map(([label, from, to, a, b], idx) => {
          const k = win(a, b)
          const ok = k >= 1, running = k > 0 && !ok
          return (
            <div key={label} className="gauge">
              <div className="g-icon"><GaugeIcon idx={idx} v={from + (to - from) * k} ok={ok} running={running} /></div>
              <div className="g-label">{label}</div>
              <span className={`g-badge ${ok ? 'ok' : ''}`}>{ok ? 'İdeal' : running ? 'Ayarlanıyor' : 'Hedef dışı'}</span>
            </div>
          )
        })}
      </div>
    </div>
  )
}
