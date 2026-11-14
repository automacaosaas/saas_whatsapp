// A vitrine (o build público do site, spec v2 seção 6): `vite build --mode vitrine` numa pasta temporária e um servidor
// de arquivos em 127.0.0.1, numa porta entre 8160 e 8199. Usado pela suíte Playwright (site.e2e.ts, a11y.e2e.ts) e pelo
// script do Lighthouse. Nada daqui escreve em web/dist nem em web/dist-vitrine, e nada sai da máquina.
//
// O servidor responde como o servidor de verdade deve responder (docs: a nota de publicação da vitrine): a mesma
// Content-Security-Policy do app (app/core/web_build.py), `no-cache` nas páginas, um ano nos arquivos de /assets e as
// versões comprimidas (.br e .gz) quando o navegador aceita. Nunca manda Set-Cookie.
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import http from 'node:http'
import net from 'node:net'
import path from 'node:path'
import { DIST_DIR, SKIP_BUILD, TMP_DIR, WEB_DIR } from './env.ts'

/** A pasta do build da vitrine desta execução (fora do repositório). */
export const VITRINE_DIR = path.join(TMP_DIR, 'dist-vitrine')
/** O endereço em que a vitrine será publicada: canonical, og:url, robots.txt e sitemap.xml apontam para ele. */
export const VITRINE_URL = 'https://luvela.com.br/'
/** As portas em que a suíte pode subir um servidor de arquivos. */
export const STATIC_PORTS = { from: 8160, to: 8199 } as const
/** Portas da faixa que ficam de fora mesmo livres: a 8170 é de um servidor de quem desenvolve. */
const RESERVED_PORTS = new Set([8170])

/** A mesma política do app (app/core/web_build.py, CONTENT_SECURITY_POLICY). */
export const APP_CSP = [
  "default-src 'self'",
  "img-src 'self' data: blob:",
  "media-src 'self' blob:",
  "style-src 'self' 'unsafe-inline'",
  "font-src 'self' data:",
  "connect-src 'self'",
  "worker-src 'self'",
  "manifest-src 'self'",
  "object-src 'none'",
  "frame-ancestors 'none'",
  "base-uri 'none'",
  "form-action 'self'",
].join('; ')

const TYPES: Record<string, string> = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.ico': 'image/x-icon',
  '.woff2': 'font/woff2',
  '.xml': 'application/xml; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
  '.json': 'application/json',
}

const modifiedAt = (file: string): number => (fs.existsSync(file) ? fs.statSync(file).mtimeMs : 0)

/**
 * "vite build --mode vitrine --outDir <tmp>/dist-vitrine": o mesmo build do `npm run build:vitrine`, sem o `tsc` (os
 * tipos são conferidos à parte) e fora da pasta web/dist-vitrine. Uma vez por execução: se a vitrine da pasta é mais
 * nova que o build do app desta execução (o globalSetup o faz antes de tudo), ela já é desta execução e serve de novo
 * (um teste que falha reinicia o processo dos testes, e o `beforeAll` roda outra vez). Com E2E_SKIP_BUILD=1,
 * reaproveita o que já existe, como o build do app.
 */
export function buildVitrine(): string {
  const built = modifiedAt(path.join(VITRINE_DIR, 'index.html'))
  if (built > 0 && (SKIP_BUILD || built > modifiedAt(path.join(DIST_DIR, 'index.html')))) {
    console.log(`[e2e] reaproveitando a vitrine em ${VITRINE_DIR}`)
    return VITRINE_DIR
  }
  console.log(`[e2e] vite build --mode vitrine → ${VITRINE_DIR}`)
  const vite = path.join(WEB_DIR, 'node_modules', 'vite', 'bin', 'vite.js')
  const result = spawnSync(process.execPath, [vite, 'build', '--mode', 'vitrine', '--outDir', VITRINE_DIR, '--emptyOutDir', '--logLevel', 'warn'], {
    cwd: WEB_DIR,
    env: { ...process.env, NODE_ENV: 'production' },
    stdio: 'inherit',
    windowsHide: true,
  })
  if (result.error) throw result.error
  if (result.status !== 0) throw new Error(`vite build --mode vitrine falhou (código ${result.status}).`)
  if (!fs.existsSync(path.join(VITRINE_DIR, 'index.html'))) throw new Error(`o build da vitrine não escreveu index.html em ${VITRINE_DIR}`)
  return VITRINE_DIR
}

function portFree(port: number): Promise<boolean> {
  return new Promise((resolve) => {
    const probe = net.createServer()
    probe.once('error', () => resolve(false))
    probe.once('listening', () => probe.close(() => resolve(true)))
    probe.listen(port, '127.0.0.1')
  })
}

export interface StaticServer {
  origin: string
  port: number
  /** Cada pedido que chegou ao servidor e o que ele respondeu (200 ou 404). O servidor nunca manda Set-Cookie. */
  hits: { url: string; status: number }[]
  stop: () => Promise<void>
}

/** Sobe um servidor de arquivos para `dir` na primeira porta livre entre 8160 e 8199. */
export async function serveStatic(dir: string): Promise<StaticServer> {
  const root = path.resolve(dir)
  const hits: StaticServer['hits'] = []
  const server = http.createServer((req, res) => {
    let pathname = '/'
    try {
      pathname = decodeURIComponent(new URL(req.url ?? '/', 'http://x').pathname)
    } catch {
      pathname = '/'
    }
    if (pathname.endsWith('/')) pathname += 'index.html'
    const file = path.resolve(root, `.${pathname}`)
    const inside = file === root || file.startsWith(root + path.sep)
    const found = inside && fs.existsSync(file) && fs.statSync(file).isFile()
    hits.push({ url: req.url ?? '', status: found ? 200 : 404 })
    if (!found) {
      res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-cache' })
      res.end('não encontrado')
      return
    }
    const ext = path.extname(file)
    const headers: Record<string, string | number> = {
      'Content-Type': TYPES[ext] ?? 'application/octet-stream',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': pathname.startsWith('/assets/') ? 'public, max-age=31536000, immutable' : 'no-cache',
    }
    if (ext === '.html') headers['Content-Security-Policy'] = APP_CSP
    const accept = String(req.headers['accept-encoding'] ?? '')
    let send = file
    if (/\bbr\b/.test(accept) && fs.existsSync(`${file}.br`)) {
      send = `${file}.br`
      headers['Content-Encoding'] = 'br'
    } else if (/\bgzip\b/.test(accept) && fs.existsSync(`${file}.gz`)) {
      send = `${file}.gz`
      headers['Content-Encoding'] = 'gzip'
    }
    headers['Content-Length'] = fs.statSync(send).size
    res.writeHead(200, headers)
    if (req.method === 'HEAD') res.end()
    else fs.createReadStream(send).pipe(res)
  })

  for (let port = STATIC_PORTS.from; port <= STATIC_PORTS.to; port++) {
    if (RESERVED_PORTS.has(port) || !(await portFree(port))) continue
    const listening = await new Promise<boolean>((resolve) => {
      server.once('error', () => resolve(false))
      server.listen(port, '127.0.0.1', () => resolve(true))
    })
    if (!listening) continue
    return {
      origin: `http://127.0.0.1:${port}`,
      port,
      hits,
      stop: () =>
        new Promise<void>((resolve) => {
          server.closeAllConnections()
          server.close(() => resolve())
        }),
    }
  }
  throw new Error(`Nenhuma porta livre entre ${STATIC_PORTS.from} e ${STATIC_PORTS.to} para servir a vitrine.`)
}

export interface Vitrine extends StaticServer {
  /** A pasta do build (para ler index.html e assets/*.js do disco). */
  dir: string
}

/**
 * Builda a vitrine na pasta temporária e a serve numa porta entre 8160 e 8199. Quem chama para o servidor no fim
 * (`await vitrine.stop()`, num `afterAll`).
 */
export async function openVitrine(): Promise<Vitrine> {
  const dir = buildVitrine()
  const server = await serveStatic(dir)
  console.log(`[e2e] vitrine em ${server.origin}`)
  return { ...server, dir }
}
