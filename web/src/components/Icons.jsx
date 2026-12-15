// Çizgi simgeler (Sahibi: Modül 1). Dekoratif oldukları için aria-hidden.
const P = { width: 18, height: 18, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 2,
  strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true }

export const Logo = ({ size = 34 }) => (
  <svg width={size} height={size} viewBox="0 0 34 34" aria-hidden="true">
    <rect width="34" height="34" rx="10" fill="#85C79A" />
    <path d="M10 23c0-7 5-12 14-12 0 9-5 13-11 13M13 21l6-6" fill="none" stroke="#123458" strokeWidth="2.2"
      strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)

export const IconLive = () => <svg {...P}><path d="M3 12h4l3-8 4 16 3-8h4" /></svg>
export const IconRules = () => <svg {...P}><path d="M4 6h10M4 12h16M4 18h7" /><circle cx="18" cy="6" r="2" /><circle cx="15" cy="18" r="2" /></svg>
export const IconEvents = () => <svg {...P}><path d="M6 8a6 6 0 0 1 12 0c0 7 3 8 3 8H3s3-1 3-8M10 20a2 2 0 0 0 4 0" /></svg>
export const IconHistory = () => <svg {...P}><path d="M3 3v18h18M7 15l4-4 3 3 5-6" /></svg>
export const IconHarvest = () => <svg {...P}><path d="M12 21c-5 0-8-3-8-8 4 0 8 3 8 8zm0 0c5 0 8-3 8-8-4 0-8 3-8 8zm0 0V9m0 0c-2-2-2-4 0-6 2 2 2 4 0 6z" /></svg>
export const IconReports = () => <svg {...P}><path d="M14 3H6v18h12V7zM14 3v4h4M9 13h6M9 17h6" /></svg>
export const IconPlus = () => <svg {...P} width={16} height={16} strokeWidth={2.4}><path d="M12 5v14M5 12h14" /></svg>
export const IconClose = () => <svg {...P} width={16} height={16}><path d="M6 6l12 12M18 6L6 18" /></svg>
export const IconDownload = () => <svg {...P} width={16} height={16}><path d="M12 4v12M6 10l6 6 6-6M4 20h16" /></svg>
export const IconTable = () => <svg {...P} width={24} height={24}><path d="M4 5h16v14H4zM4 10h16M4 15h16M10 5v14" /></svg>
export const IconDoc = () => <svg {...P} width={24} height={24}><path d="M14 3H6v18h12V7zM14 3v4h4M9 13h6M9 17h4" /></svg>
