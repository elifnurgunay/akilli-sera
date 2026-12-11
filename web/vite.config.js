import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Geliştirme: npm run dev → http://localhost:5173 ; /api istekleri yerel API'ye (8000) gider
export default defineConfig({
  plugins: [react()],
  build: { chunkSizeWarningLimit: 800 },   // recharts büyük; tek sayfalık panel için sorun değil
  server: {
    proxy: { '/api': { target: 'http://localhost:8000', ws: true } },
  },
})
