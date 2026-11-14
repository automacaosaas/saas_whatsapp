import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import type { UserConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'
import { BRAND, fill } from './src/site/brand.ts'
import { navigateFallbackDenylist } from './src/lib/backendPaths'
import { sitePlugin } from './vite-plugin-site.ts'

const root = fileURLToPath(new URL('.', import.meta.url))

// Os arquivos que só o site de apresentação usa (preenchido pelo plugin do site no build): o service worker do app não
// baixa nenhum deles.
const siteOnly = new Set<string>()

/**
 * "/" vem sempre da rede: o servidor decide pelo cookie de sessão se entrega o site (quem ainda não entrou) ou o app.
 * Sem rede, ou sem resposta em 3 s, o app abre do cache, como antes. Nada de guardar "/" em cache: um HTML velho
 * apontaria para arquivos que já saíram. (O Workbox só aceita tempo-limite no NetworkFirst, que guarda cópia; por
 * isso é uma função. Ela vai como texto para o sw.js: não pode usar nada de fora dela.)
 */
const isRootNavigation = ({ request, url }: { request: Request; url: URL }) =>
  request.mode === 'navigate' && url.pathname === '/'

async function rootFromNetwork({ request }: { request: Request }): Promise<Response> {
  const network = fetch(request).catch(() => undefined)
  const late = new Promise<undefined>((resolve) => setTimeout(() => resolve(undefined), 3000))
  const response = await Promise.race([network, late])
  if (response) return response
  const cache = (globalThis as unknown as {
    caches: { match: (url: string, options: { ignoreSearch: boolean }) => Promise<Response | undefined> }
  }).caches
  const shell = await cache.match('/index.html', { ignoreSearch: true })
  return shell ?? (await network) ?? Response.error()
}

// O React e a biblioteca de movimento quase nunca mudam: ficam em arquivos próprios. A versão nova do app baixa só o
// que mudou, e nenhum arquivo passa do aviso de 500 kB do Vite.
//
// `site-shared`: o que a entrada do site (src/site/main.ts) e os pedaços que ela importa sob demanda usam em comum (o
// ajudante de preload do Vite, a chave da segunda visita e, na vitrine, a marca). Sem isso esses módulos ficam DENTRO
// da entrada, os pedaços sob demanda importam a entrada, e o Vite põe o CSS dela na lista de dependências deles: o
// navegador baixava e aplicava de novo a folha de estilo que já está embutida na página (14 kB e um recálculo de
// estilo no meio da história do herói). O plugin do site confere no build que isso não volta.
const SITE_SHARED = /[\\/]src[\\/]site[\\/](hero[\\/]seen|enhance[\\/]types)\.ts$/
const SITE_BRAND = /[\\/]src[\\/]site[\\/]brand\.ts$/

const chunksFor = (vitrine: boolean) => (id: string): string | undefined => {
  if (id.includes('vite/preload-helper') || SITE_SHARED.test(id)) return 'site-shared'
  // Na vitrine só existe a entrada do site: a marca iria para dentro dela. (No build do app ela já é um pedaço à
  // parte, porque o app também a usa.)
  if (vitrine && SITE_BRAND.test(id)) return 'site-shared'
  if (!id.includes('node_modules')) return undefined
  if (/[\\/]node_modules[\\/](react|react-dom|scheduler)[\\/]/.test(id)) return 'react'
  if (/[\\/]node_modules[\\/](motion|motion-dom|motion-utils|framer-motion)[\\/]/.test(id)) return 'motion'
  return undefined
}

// Em desenvolvimento, /api vai para o FastAPI. Mesma origem: o cookie de sessão funciona sem CORS.
// O service worker só nasce no build (o dev server não registra nenhum), então o proxy segue igual.
export default defineConfig(({ mode }): UserConfig => {
  // O site lê o modo por esta troca de texto (src/site/brand.ts, `SITE_MODE`): "app" ou "vitrine".
  const define = { __SITE_MODE__: JSON.stringify(mode === 'vitrine' ? 'vitrine' : 'app') }

  // A vitrine (`npm run build:vitrine` = `vite build --mode vitrine --outDir dist-vitrine --emptyOutDir`): só o site
  // de apresentação, como uma pasta estática para https://luvela.com.br. Uma entrada só (site.html, que o plugin do
  // site grava como index.html), sem PWA, sem service worker, sem manifesto e sem proxy.
  if (mode === 'vitrine') {
    return {
      define,
      plugins: [react(), sitePlugin({ siteOnly })],
      build: {
        // Sem o remendo de modulepreload do Vite (ele usa `fetch`): na vitrine nenhum script faz pedido de rede; os
        // navegadores de hoje já entendem `<link rel="modulepreload">`.
        modulePreload: { polyfill: false },
        rollupOptions: { input: { site: `${root}site.html` }, output: { manualChunks: chunksFor(true) } },
      },
    }
  }

  return {
  define,
  plugins: [
    react(),
    sitePlugin({ siteOnly }),
    VitePWA({
      registerType: 'autoUpdate',
      // O registro vai dentro do app (src/lib/pwa.ts): assim a página fica sabendo da versão nova e avisa a pessoa.
      injectRegister: false,
      includeAssets: ['favicon.ico', 'favicon.svg', 'apple-touch-icon-180x180.png'],
      manifest: {
        // A identidade do app instalado não muda (id "/"); ele abre em /inicio, que vem do cache na hora (o "/" agora
        // depende do servidor: site ou app).
        id: '/',
        name: BRAND.name,
        short_name: BRAND.name,
        description: fill('{A nome} fica de olho na sua empresa por você.'),
        lang: 'pt-BR',
        display: 'standalone',
        start_url: '/inicio',
        scope: '/',
        // O mesmo fundo claro do cabeçalho do app (o index.html usa a mesma cor na barra do navegador).
        theme_color: '#F5F8FC',
        background_color: '#F5F8FC',
        icons: [
          { src: 'pwa-192x192.png', sizes: '192x192', type: 'image/png' },
          { src: 'pwa-512x512.png', sizes: '512x512', type: 'image/png' },
          { src: 'maskable-icon-512x512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        // Só o app (JS, CSS, HTML, fontes e os ícones acima) vai para o cache; nenhuma rota do backend, e /api nunca.
        // A Newsreader entra: o app usa a fonte nos quatro momentos da marca (entrar, Início, Cérebro e Planos).
        globPatterns: ['**/*.{js,css,html,woff2}'],
        // O site não entra no cache do app (o plugin do site também tira os arquivos que só ele usa).
        globIgnores: ['**/node_modules/**/*', 'site.html', 'assets/ibm-plex-mono-*'],
        manifestTransforms: [
          async (entries) => ({ manifest: entries.filter((entry) => !siteOnly.has(entry.url)), warnings: [] }),
        ],
        navigateFallback: '/index.html',
        // Mesma lista do backend (app/core/web_build.py): /api, /webhook, /webhooks, /health, /docs, /redoc e
        // /openapi.json.
        // E o "/" e o site.html, que vêm do servidor (rootFromNetwork).
        navigateFallbackDenylist: [...navigateFallbackDenylist, /^\/$/, /^\/site\.html$/],
        // Sem isso, o precache responde "/" com o index.html (o índice da pasta) antes de qualquer outra rota.
        directoryIndex: null,
        runtimeCaching: [{ urlPattern: isRootNavigation, handler: rootFromNetwork }],
        // A versão nova assume assim que instala (com o registro manual, o plugin não liga isso sozinho).
        skipWaiting: true,
        clientsClaim: true,
      },
    }),
  ],
  build: {
    rollupOptions: {
      // O app (index.html) e o site de apresentação (site.html, pré-renderizado pelo plugin do site). Os dois
      // compartilham o pedaço do React: quem se cadastra já tem em cache. (O site não usa a biblioteca `motion`.)
      input: { index: `${root}index.html`, site: `${root}site.html` },
      output: { manualChunks: chunksFor(false) },
    },
  },
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
    // O site importa os SVG do logo de brand/ (fora de web/): em desenvolvimento o navegador precisa poder pedi-los.
    fs: { allow: ['..'] },
  },
  }
})
