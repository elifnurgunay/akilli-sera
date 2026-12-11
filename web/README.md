# Dashboard (React)

**Sahipleri:** iskelet + Canlı Panel Kişi 1; diğer sayfalar ilgili modül sahibi (bkz. `.github/CODEOWNERS`).

| Sayfa | Dosya | Sahibi |
|---|---|---|
| Giriş, menü, alarm bildirimleri | `src/App.jsx`, `pages/Login.jsx`, `components/Toasts.jsx` | Kişi 1 |
| Canlı Panel | `pages/LivePage.jsx` (+ `components/ActuatorControl.jsx` → Kişi 3) | Kişi 1 |
| Kurallar, Olaylar | `pages/RulesPage.jsx`, `pages/EventsPage.jsx` | Kişi 2 |
| Geçmiş, Hasat, Raporlar | `pages/HistoryPage.jsx`, `HarvestsPage.jsx`, `ReportsPage.jsx` | Kişi 4 |

## Çalıştırma
```bash
npm install
npm run dev      # http://localhost:5173 — /api istekleri http://localhost:8000'e yönlendirilir
npm run build    # dist/ (Docker'da nginx ile sunulur → http://localhost:8080)
```

## Kurallar
- Sunucuyla sadece `src/api.js` üzerinden konuşun (token, hata mesajı, 401'de çıkış orada).
- Canlı veri `src/useLive.js`'ten gelir; sayfalarda ayrı WebSocket açmayın.
- Token `localStorage`'da tutulur; erişim hatasına karşı try/catch içinde.
