// O site de apresentação no build (spec v2, seção 6). Um `vite build` só faz tudo:
//   1. o Vite builda as duas entradas (index.html = o app, site.html = o site) e este plugin anota quais arquivos são
//      só do site (o service worker do app não baixa nenhum deles);
//   2. no fim (closeBundle), carrega web/src/site/entry-server.tsx num servidor do Vite em modo middleware, chama
//      render() e grava <outDir>/site.html pronto: HTML da página, CSS do site embutido e preload das duas fontes;
//   3. com o domínio (BRAND.siteUrl), grava o sitemap.xml e põe a linha dele no robots.txt;
//   4. grava as versões comprimidas (.br e .gz) do que é texto, que o servidor (app/core/web_build.py) entrega a quem
//      aceita.
// Na vitrine (`vite build --mode vitrine --outDir dist-vitrine`, o `npm run build:vitrine`) só existe a entrada do
// site, e o resultado é uma pasta estática para https://luvela.com.br: a página pronta vira index.html (o site.html
// some), entram og-image.png (cópia de brand/social), robots.txt e sitemap.xml do endereço público, e saem os ícones
// do app instalado (não há manifesto nem service worker).
// Em desenvolvimento (`npm run dev`), /site.html mostra a página renderizada na hora, com o CSS e os realces do Vite.
// Respeita --outDir (a suíte e2e builda numa pasta temporária).
import fs from 'node:fs/promises'
import path from 'node:path'
import { promisify } from 'node:util'
import zlib from 'node:zlib'
import react from '@vitejs/plugin-react'
import { createServer } from 'vite'
import type { Connect, Plugin, ResolvedConfig, Rollup, ViteDevServer } from 'vite'
import { brandFor } from './src/site/brand.ts'
import type { SiteMode } from './src/site/brand.ts'
import { VITRINE_ROBOTS, robotsWithSitemap, siteUrl, sitemapXml } from './src/site/head.ts'
import { composeSiteHtml, cssAssetUrls, duplicateIds, findStylesheets, fontPreloadHrefs } from './src/site/prerender.ts'

const SITE_HTML = 'site.html'
/** Na vitrine a página pronta é o índice da pasta. */
const VITRINE_HTML = 'index.html'
const ENTRY_SERVER = '/src/site/entry-server.tsx'
/** A imagem das redes (1200 × 630), copiada para a vitrine. Caminho a partir de web/. */
const OG_IMAGE_SOURCE = '../brand/social/og-image.png'
/** Arquivos de web/public que só servem ao app instalado: a vitrine não tem manifesto. */
const APP_ONLY_PUBLIC = ['pwa-192x192.png', 'pwa-512x512.png', 'maskable-icon-512x512.png']

/** O modo do site a partir do modo do Vite: só `--mode vitrine` é a vitrine. */
export const siteModeOf = (viteMode: string): SiteMode => (viteMode === 'vitrine' ? 'vitrine' : 'app')

/** A troca de texto que `src/site/brand.ts` lê (`SITE_MODE`). O vite.config.ts faz a mesma. */
export const siteDefine = (viteMode: string) => ({ __SITE_MODE__: JSON.stringify(siteModeOf(viteMode)) })

interface SiteRender {
  head: string
  body: string
  mode?: SiteMode
}

export interface SitePluginOptions {
  /**
   * Preenchido no build: os arquivos (caminho dentro do outDir, como o service worker os lista) que só o site usa.
   * O vite.config.ts tira esses arquivos do precache do app.
   */
  siteOnly: Set<string>
}

/** Tudo o que se alcança a partir de um arquivo do bundle: imports, imports dinâmicos, CSS e arquivos que ele usa. */
function reachable(bundle: Rollup.OutputBundle, start: string): Set<string> {
  const seen = new Set<string>()
  const stack = [start]
  while (stack.length) {
    const name = stack.pop() as string
    if (seen.has(name)) continue
    seen.add(name)
    const item = bundle[name]
    if (!item) continue
    if (item.type === 'chunk') {
      stack.push(...item.imports, ...item.dynamicImports)
      stack.push(...(item.viteMetadata?.importedCss ?? []), ...(item.viteMetadata?.importedAssets ?? []))
    } else if (name.endsWith('.css')) {
      const css = typeof item.source === 'string' ? item.source : Buffer.from(item.source).toString('utf8')
      stack.push(...cssAssetUrls(css).map((url) => url.replace(/^\//, '')))
    }
  }
  return seen
}

/** A entrada de um HTML no bundle (o chunk cuja fachada é index.html ou site.html). */
function entryOf(bundle: Rollup.OutputBundle, html: string): string | undefined {
  return Object.values(bundle).find(
    (item) => item.type === 'chunk' && item.isEntry && item.facadeModuleId?.replace(/\\/g, '/').endsWith(`/${html}`),
  )?.fileName
}

async function renderSite(server: ViteDevServer): Promise<SiteRender> {
  const mod = (await server.ssrLoadModule(ENTRY_SERVER)) as { render?: () => SiteRender }
  if (typeof mod.render !== 'function') throw new Error(`${ENTRY_SERVER} não exporta render()`)
  return mod.render()
}

/** O servidor auxiliar da pré-renderização: sem o vite.config.ts (nada de PWA nem deste plugin), sem varrer deps. */
function prerenderServer(config: ResolvedConfig): Promise<ViteDevServer> {
  return createServer({
    configFile: false,
    root: config.root,
    mode: config.mode,
    logLevel: 'error',
    appType: 'custom',
    clearScreen: false,
    server: { middlewareMode: true, hmr: false, ws: false },
    // Sem isso, o scanner de dependências tropeça no virtual:pwa-register do app.
    optimizeDeps: { noDiscovery: true, include: [] },
    // O mesmo modo do build: a página renderizada e o JavaScript dela concordam ("app" ou "vitrine").
    define: siteDefine(config.mode),
    plugins: [react()],
  })
}

const COMPRESSIBLE = /\.(html|js|mjs|css|svg|json|webmanifest|xml|txt|ico|map)$/i
const MIN_COMPRESS_BYTES = 1024
const brotli = promisify(zlib.brotliCompress)
const gzip = promisify(zlib.gzip)

async function listFiles(dir: string): Promise<string[]> {
  const out: string[] = []
  for (const entry of await fs.readdir(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) out.push(...(await listFiles(full)))
    else out.push(full)
  }
  return out
}

/**
 * As versões comprimidas do que é texto: `arquivo.br` (Brotli, nível máximo) e `arquivo.gz` (gzip 9), só quando
 * ficam menores. O servidor escolhe pela `Accept-Encoding` de quem pede.
 */
async function precompress(outDir: string): Promise<void> {
  for (const file of await listFiles(outDir)) {
    if (!COMPRESSIBLE.test(file)) continue
    const data = await fs.readFile(file)
    if (data.length < MIN_COMPRESS_BYTES) continue
    const [br, gz] = await Promise.all([
      brotli(data, {
        params: {
          [zlib.constants.BROTLI_PARAM_QUALITY]: zlib.constants.BROTLI_MAX_QUALITY,
          [zlib.constants.BROTLI_PARAM_SIZE_HINT]: data.length,
        },
      }),
      gzip(data, { level: 9 }),
    ])
    if (br.length < data.length) await fs.writeFile(`${file}.br`, br)
    if (gz.length < data.length) await fs.writeFile(`${file}.gz`, gz)
  }
}

async function buildSite(config: ResolvedConfig): Promise<void> {
  const mode = siteModeOf(config.mode)
  const outDir = path.resolve(config.root, config.build.outDir)
  const sitePath = path.join(outDir, SITE_HTML)
  const template = await fs.readFile(sitePath, 'utf8')

  const server = await prerenderServer(config)
  let page: SiteRender
  try {
    page = await renderSite(server)
  } catch (error) {
    if (error instanceof Error) server.ssrFixStacktrace(error)
    throw new Error(`O site não renderizou no build (${ENTRY_SERVER}): ${error instanceof Error ? error.stack : error}`)
  } finally {
    await server.close()
  }
  if (!/<main\b/.test(page.body)) throw new Error('O site renderizou sem o <main>: confira web/src/site/Site.tsx')
  if (page.mode !== undefined && page.mode !== mode) throw new Error(`O site renderizou no modo "${page.mode}", mas o build é "${mode}"`)

  const links = findStylesheets(template)
  const styles = await Promise.all(
    links.map(async ({ tag, href }) => ({ tag, css: await fs.readFile(path.join(outDir, href.replace(/^\//, '')), 'utf8') })),
  )
  const html = composeSiteHtml({
    template,
    head: page.head,
    body: page.body,
    styles,
    fontHrefs: fontPreloadHrefs(styles.map((s) => s.css).join('\n')),
  })
  const repeated = duplicateIds(html)
  if (repeated.length) throw new Error(`O site tem ids repetidos: ${repeated.join(', ')}`)
  const url = siteUrl(brandFor(mode))
  const today = new Date().toISOString().slice(0, 10)
  const robotsPath = path.join(outDir, 'robots.txt')

  if (mode === 'vitrine') {
    // A pasta da vitrine: a página é o índice; nada de site.html, nem dos ícones do app instalado.
    if (!url) throw new Error('A vitrine precisa do endereço público (VITRINE_URL em src/site/brand.ts)')
    await fs.writeFile(path.join(outDir, VITRINE_HTML), html, 'utf8')
    await fs.rm(sitePath, { force: true })
    for (const name of APP_ONLY_PUBLIC) await fs.rm(path.join(outDir, name), { force: true })
    await fs.copyFile(path.resolve(config.root, OG_IMAGE_SOURCE), path.join(outDir, 'og-image.png'))
    await fs.writeFile(path.join(outDir, 'sitemap.xml'), sitemapXml(url, today), 'utf8')
    await fs.writeFile(robotsPath, robotsWithSitemap(VITRINE_ROBOTS, url), 'utf8')
    return
  }

  await fs.writeFile(sitePath, html, 'utf8')
  if (url) {
    await fs.writeFile(path.join(outDir, 'sitemap.xml'), sitemapXml(url, today), 'utf8')
    const robots = await fs.readFile(robotsPath, 'utf8').catch(() => 'User-agent: *\nAllow: /\nDisallow: /api/\n')
    await fs.writeFile(robotsPath, robotsWithSitemap(robots, url), 'utf8')
  }
}

/** Em desenvolvimento: /site.html renderizado na hora (o CSS vem do Vite, sem embutir; sem preloads). */
function devSite(server: ViteDevServer): Connect.NextHandleFunction {
  return (req, res, next) => {
    const pathname = (req.url ?? '').split(/[?#]/)[0]
    if (req.method !== 'GET' || (pathname !== `/${SITE_HTML}` && pathname !== '/site')) {
      next()
      return
    }
    void (async () => {
      try {
        const raw = await fs.readFile(path.join(server.config.root, SITE_HTML), 'utf8')
        const template = await server.transformIndexHtml(`/${SITE_HTML}`, raw, req.originalUrl)
        const page = await renderSite(server)
        res.statusCode = 200
        res.setHeader('Content-Type', 'text/html; charset=utf-8')
        res.setHeader('Cache-Control', 'no-cache')
        res.end(composeSiteHtml({ template, head: page.head, body: page.body }))
      } catch (error) {
        if (error instanceof Error) server.ssrFixStacktrace(error)
        next(error)
      }
    })()
  }
}

/** As listas de dependências que o Vite escreve nos pedaços com imports sob demanda (`__vite__mapDeps`). */
const MAP_DEPS = /m\.f\|\|\(m\.f=\[([^\]]*)\]/g

/** Os arquivos .css citados nas listas de dependências de um pedaço já escrito. */
export function cssInMapDeps(code: string): string[] {
  const found: string[] = []
  for (const list of code.matchAll(MAP_DEPS)) {
    for (const file of list[1].matchAll(/"([^"]+\.css)"/g)) found.push(file[1])
  }
  return found
}

/**
 * Confere, nos arquivos já escritos, que nenhum pedaço do site pede uma folha de estilo: o CSS do site vai embutido
 * na página, e um `.css` numa lista de dependências faria o navegador baixá-lo e aplicá-lo de novo.
 */
async function assertNoLazyCss(outDir: string, scripts: Iterable<string>): Promise<void> {
  for (const file of scripts) {
    const code = await fs.readFile(path.join(outDir, file), 'utf8').catch(() => '')
    const css = cssInMapDeps(code)
    if (css.length) {
      throw new Error(`O pedaço ${file} do site pede CSS sob demanda (${css.join(', ')}): a página baixaria de novo o estilo que já está embutido`)
    }
  }
}

export function sitePlugin({ siteOnly }: SitePluginOptions): Plugin {
  let config: ResolvedConfig
  /** Os pedaços de JavaScript que a entrada do site alcança (preenchido no generateBundle). */
  const siteScripts = new Set<string>()
  return {
    name: 'site-prerender',
    configResolved(resolved) {
      config = resolved
    },
    configureServer(server) {
      server.middlewares.use(devSite(server))
    },
    generateBundle(_options, bundle) {
      if (config.build.ssr) return
      siteOnly.clear()
      siteScripts.clear()
      const app = entryOf(bundle, 'index.html')
      const site = entryOf(bundle, SITE_HTML)
      if (site) {
        // Nenhum pedaço do site pode importar a ENTRADA dele: quem importa a entrada herda o CSS dela na lista de
        // dependências, e o navegador baixa de novo a folha de estilo que já está embutida na página.
        for (const file of reachable(bundle, site)) {
          const item = bundle[file]
          if (item?.type !== 'chunk') continue
          siteScripts.add(file)
          if (file !== site && item.imports.includes(site)) {
            this.error(
              `O pedaço ${file} importa a entrada do site (${site}): o CSS embutido seria baixado de novo. ` +
                'Leve o módulo em comum para o pedaço "site-shared" (manualChunks em vite.config.ts).',
            )
          }
        }
      }
      if (!app || !site) return
      const appFiles = reachable(bundle, app)
      for (const file of reachable(bundle, site)) if (!appFiles.has(file)) siteOnly.add(file)
      siteOnly.add(SITE_HTML)
    },
    closeBundle: {
      // Depois do service worker (vite-plugin-pwa), para ele também sair comprimido.
      order: 'post',
      sequential: true,
      async handler(error?: Error) {
        if (error || config.command !== 'build' || config.build.ssr) return
        const outDir = path.resolve(config.root, config.build.outDir)
        await assertNoLazyCss(outDir, siteScripts)
        await buildSite(config)
        await precompress(outDir)
      },
    },
  }
}
