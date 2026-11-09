import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'
import { navigateFallbackDenylist } from './src/lib/backendPaths'

// Em desenvolvimento, /api vai para o FastAPI. Mesma origem: o cookie de sessão funciona sem CORS.
// O service worker só nasce no build (o dev server não registra nenhum), então o proxy segue igual.
export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      // O registro vai dentro do app (src/lib/pwa.ts): assim a página fica sabendo da versão nova e avisa a pessoa.
      injectRegister: false,
      includeAssets: ['favicon.ico', 'favicon.svg', 'apple-touch-icon-180x180.png'],
      manifest: {
        id: '/',
        name: 'Mira',
        short_name: 'Mira',
        description: 'A Mira fica de olho na sua empresa por você.',
        lang: 'pt-BR',
        display: 'standalone',
        start_url: '/',
        scope: '/',
        theme_color: '#2563EB',
        background_color: '#F5F8FC',
        icons: [
          { src: 'pwa-64x64.png', sizes: '64x64', type: 'image/png' },
          { src: 'pwa-192x192.png', sizes: '192x192', type: 'image/png' },
          { src: 'pwa-512x512.png', sizes: '512x512', type: 'image/png' },
          { src: 'maskable-icon-512x512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        // Só o app (JS, CSS, HTML, fontes e os ícones acima) vai para o cache; nenhuma rota do backend, e /api nunca.
        globPatterns: ['**/*.{js,css,html,woff2}'],
        navigateFallback: '/index.html',
        // Mesma lista do backend (app/core/web_build.py): /api, /webhook, /health, /docs, /redoc e /openapi.json.
        navigateFallbackDenylist,
        // A versão nova assume assim que instala (com o registro manual, o plugin não liga isso sozinho).
        skipWaiting: true,
        clientsClaim: true,
      },
    }),
  ],
  build: {
    rollupOptions: {
      output: {
        // O React e a biblioteca de movimento quase nunca mudam: ficam em arquivos próprios. A versão nova do app baixa
        // só o que mudou, e nenhum arquivo passa do aviso de 500 kB do Vite.
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined
          if (/[\\/]node_modules[\\/](react|react-dom|scheduler)[\\/]/.test(id)) return 'react'
          if (/[\\/]node_modules[\\/](motion|motion-dom|motion-utils|framer-motion)[\\/]/.test(id)) return 'motion'
          return undefined
        },
      },
    },
  },
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
})
