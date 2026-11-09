// O alvo "de produção" da suíte: o build do Vite numa pasta temporária, um banco SQLite novo (alembic upgrade head) e o
// FastAPI do repositório servindo os dois, como no deploy. Usado pelo globalSetup do Playwright e pelo script do
// Lighthouse.
//
// Segurança: o backend e o Alembic rodam com a pasta temporária como diretório atual. O app lê o .env do diretório
// atual (pydantic-settings), então o .env do desenvolvedor (chaves e o app.db) nunca entra; o que importa vai explícito
// abaixo, com as chaves de IA e de voz vazias (modo demonstração, sem chamada a Anthropic, Deepgram ou Meta).
import { spawn, spawnSync } from 'node:child_process'
import type { ChildProcess } from 'node:child_process'
import fs from 'node:fs'
import net from 'node:net'
import path from 'node:path'
import {
  BACKEND_LOG,
  BASE_URL,
  DB_PATH,
  DIST_DIR,
  FILES_DIR,
  PORT,
  PYTHON,
  REACT_DEV,
  REPO_DIR,
  SKIP_BUILD,
  TMP_DIR,
  WEB_DIR,
  assertSafeEnvironment,
} from './env.ts'

const HEALTH_TIMEOUT_MS = 90_000

/** O banco de teste em forma de URL do SQLAlchemy (barras normais também no Windows). */
export const DATABASE_URL = `sqlite:///${DB_PATH.replace(/\\/g, '/')}`

/** O ambiente dos processos Python: só o necessário, sem herdar chave nenhuma por engano. */
function backendEnv(): NodeJS.ProcessEnv {
  return {
    ...process.env,
    PYTHONIOENCODING: 'utf-8',
    PYTHONPATH: REPO_DIR,
    DATABASE_URL,
    WEB_DIST_DIR: DIST_DIR,
    FILES_DIR,
    APP_ENV: 'development',
    APP_BASE_URL: '',
    ANTHROPIC_API_KEY: '',
    DEEPGRAM_API_KEY: '',
    WHATSAPP_MOCK_MODE: 'true',
    WHATSAPP_REAL_SEND_ENABLED: 'false',
    WHATSAPP_ACCESS_TOKEN: '',
    WHATSAPP_PHONE_NUMBER_ID: '',
    WHATSAPP_APP_SECRET: '',
    ALLOW_PLAN_SWITCH_WITHOUT_PAYMENT: 'true',
  }
}

function run(command: string, args: string[], options: { cwd: string; env: NodeJS.ProcessEnv; label: string }) {
  const result = spawnSync(command, args, { cwd: options.cwd, env: options.env, stdio: 'inherit', windowsHide: true })
  if (result.error) throw result.error
  if (result.status !== 0) throw new Error(`${options.label} falhou (código ${result.status}).`)
}

/** "vite build --outDir <tmp>/dist": o mesmo build do deploy (com o service worker), fora da pasta web/dist. */
export function buildWeb(): void {
  if (SKIP_BUILD) {
    if (!fs.existsSync(path.join(DIST_DIR, 'index.html'))) {
      throw new Error(`E2E_SKIP_BUILD=1, mas não há build em ${DIST_DIR}. Rode uma vez sem E2E_SKIP_BUILD.`)
    }
    console.log(`[e2e] reaproveitando o build em ${DIST_DIR}`)
    return
  }
  console.log(`[e2e] vite build → ${DIST_DIR}${REACT_DEV ? ' (React em modo de desenvolvimento)' : ''}`)
  const vite = path.join(WEB_DIR, 'node_modules', 'vite', 'bin', 'vite.js')
  run(process.execPath, [vite, 'build', '--outDir', DIST_DIR, '--emptyOutDir', '--logLevel', 'warn'], {
    cwd: WEB_DIR,
    env: { ...process.env, NODE_ENV: REACT_DEV ? 'development' : 'production' },
    label: 'vite build',
  })
}

/** Apaga o banco de teste (nunca o app.db) e cria de novo com "alembic upgrade head". */
export function migrateFreshDatabase(): void {
  for (const suffix of ['', '-wal', '-shm', '-journal']) fs.rmSync(`${DB_PATH}${suffix}`, { force: true })
  fs.rmSync(FILES_DIR, { recursive: true, force: true })
  fs.mkdirSync(FILES_DIR, { recursive: true })
  console.log(`[e2e] alembic upgrade head → ${DB_PATH}`)
  const ini = path.join(REPO_DIR, 'alembic.ini')
  const scripts = path.join(REPO_DIR, 'alembic')
  // O script_location do alembic.ini é relativo; aqui ele vai absoluto, porque o diretório atual é a pasta temporária.
  const code = [
    'import sys',
    'from alembic import command',
    'from alembic.config import Config',
    'from app.core.config import settings',
    'expected = sys.argv[3]',
    'assert settings.database_url == expected, "DATABASE_URL inesperada: " + settings.database_url',
    'cfg = Config(sys.argv[1])',
    'cfg.set_main_option("script_location", sys.argv[2])',
    'command.upgrade(cfg, "head")',
  ].join('\n')
  run(PYTHON, ['-c', code, ini, scripts, DATABASE_URL], { cwd: TMP_DIR, env: backendEnv(), label: 'alembic upgrade head' })
}

function portInUse(port: number): Promise<boolean> {
  return new Promise((resolve) => {
    const socket = net.connect({ host: '127.0.0.1', port })
    socket.once('connect', () => {
      socket.destroy()
      resolve(true)
    })
    socket.once('error', () => resolve(false))
  })
}

/** No Windows, o python.exe do .venv abre o interpretador de verdade como filho: derruba a árvore inteira. */
function killTree(child: ChildProcess): void {
  if (child.exitCode !== null || child.pid === undefined) return
  if (process.platform === 'win32') {
    spawnSync('taskkill', ['/pid', String(child.pid), '/T', '/F'], { stdio: 'ignore', windowsHide: true })
  } else {
    child.kill('SIGTERM')
  }
}

export interface Backend {
  url: string
  stop: () => Promise<void>
}

/** Sobe o uvicorn na porta da suíte e espera o /health responder. */
export async function startBackend(logFile: string = BACKEND_LOG): Promise<Backend> {
  if (await portInUse(PORT)) {
    throw new Error(`A porta ${PORT} já está em uso. Pare o que está nela ou use outra E2E_PORT.`)
  }
  fs.mkdirSync(TMP_DIR, { recursive: true })
  const log = fs.openSync(logFile, 'w')
  console.log(`[e2e] backend em ${BASE_URL} (log: ${logFile})`)
  const child = spawn(
    PYTHON,
    ['-m', 'uvicorn', 'app.main:app', '--app-dir', REPO_DIR, '--host', '127.0.0.1', '--port', String(PORT)],
    { cwd: TMP_DIR, env: backendEnv(), stdio: ['ignore', log, log], windowsHide: true },
  )
  let exited: number | null = null
  child.once('exit', (code) => {
    exited = code ?? -1
  })

  const stop = async () => {
    killTree(child)
    await new Promise((resolve) => setTimeout(resolve, 300))
    try {
      fs.closeSync(log)
    } catch {
      /* já fechado */
    }
  }

  const deadline = Date.now() + HEALTH_TIMEOUT_MS
  while (Date.now() < deadline) {
    if (exited !== null) {
      const tail = fs.readFileSync(logFile, 'utf8').split('\n').slice(-30).join('\n')
      throw new Error(`O backend saiu com código ${exited} antes de responder:\n${tail}`)
    }
    try {
      const res = await fetch(`${BASE_URL}/health`)
      if (res.ok) return { url: BASE_URL, stop }
    } catch {
      /* ainda subindo */
    }
    await new Promise((resolve) => setTimeout(resolve, 250))
  }
  await stop()
  throw new Error(`O backend não respondeu em ${HEALTH_TIMEOUT_MS / 1000} s (veja ${logFile}).`)
}

/** Build + banco novo + backend no ar: o que a suíte e o Lighthouse precisam antes de começar. */
export async function prepareTarget(logFile: string = BACKEND_LOG): Promise<Backend> {
  assertSafeEnvironment()
  fs.mkdirSync(TMP_DIR, { recursive: true })
  if (await portInUse(PORT)) {
    throw new Error(`A porta ${PORT} já está em uso. Pare o que está nela ou use outra E2E_PORT.`)
  }
  buildWeb()
  migrateFreshDatabase()
  return startBackend(logFile)
}

/** As linhas do log do backend com erro 5xx ou exceção (para o relatório do backend). */
export function backendProblems(logFile: string = BACKEND_LOG): string[] {
  if (!fs.existsSync(logFile)) return []
  return fs
    .readFileSync(logFile, 'utf8')
    .split(/\r?\n/)
    .filter((line) => /" 5\d\d\b|Traceback|Exception|ERROR/.test(line))
    .slice(0, 200)
}
