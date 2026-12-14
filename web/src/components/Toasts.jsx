// Anlık alarm bildirimleri (Sahibi: Modül 1)
export const SEVERITY = {
  CRITICAL: ['crit', 'KRİTİK'], WARNING: ['warn', 'UYARI'], INFO: ['info', 'BİLGİ'],
}

export default function Toasts({ items }) {
  return (
    <div className="toasts" role="status" aria-live="polite">
      {items.map((a) => {
        const [cls, label] = SEVERITY[a.severity] || SEVERITY.INFO
        return (
          <div key={a.alertId} className="toast">
            <div className="top"><span className={`chip ${cls}`}>{label}</span>{a.zone}</div>
            <div>{a.message}</div>
          </div>
        )
      })}
    </div>
  )
}
