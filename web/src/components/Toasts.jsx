// Anlık alarm bildirimleri (Sahibi: Modül 1)
export default function Toasts({ items }) {
  return (
    <div className="toasts">
      {items.map((a) => (
        <div key={a.alertId} className={`toast ${a.severity.toLowerCase()}`}>
          <strong>{a.zone} · {a.severity}</strong>
          <div>{a.message}</div>
        </div>
      ))}
    </div>
  )
}
