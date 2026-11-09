// Onde a suíte e2e roda: porta, pasta temporária e caminhos. Tudo sai de variáveis de ambiente, para cada agente (ou a
// CI) rodar na sua porta e na sua pasta sem pisar no servidor de quem está desenvolvendo.
//
//   E2E_PORT        porta do backend de teste (padrão 8150). 8000 e 5173 são recusadas: são do servidor de desenvolvimento.
//   E2E_TMP         pasta temporária (build, banco SQLite novo, arquivos, sessão). Padrão: <temp do sistema>/mira-e2e-<porta>.
//   E2E_SKIP_BUILD  "1" reaproveita o build que já está em E2E_TMP (não roda o vite build de novo).
//   E2E_REACT_DEV   "1" builda o React em modo de desenvolvimento (NODE_ENV=development): aparecem os avisos do React.
//   E2E_PYTHON      o Python do backend (padrão: .venv do repositório).
//   E2E_REPORTS     pasta dos relatórios (padrão: web/e2e/reports, fora do git). Quem roda em paralelo usa uma própria.
//   CHROME_PATH     o Chrome do Lighthouse (padrão: o Chrome instalado no Windows).
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

export const WEB_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..')
export const REPO_DIR = path.resolve(WEB_DIR, '..')

/** Portas do desenvolvedor: a suíte nunca sobe nada nelas nem aponta para elas. */
const FORBIDDEN_PORTS = new Set([8000, 5173])

export const PORT = Number(process.env.E2E_PORT ?? 8150)
export const TMP_DIR = path.resolve(process.env.E2E_TMP || path.join(os.tmpdir(), `mira-e2e-${PORT}`))
export const BASE_URL = `http://127.0.0.1:${PORT}`
export const SKIP_BUILD = process.env.E2E_SKIP_BUILD === '1'
export const REACT_DEV = process.env.E2E_REACT_DEV === '1'

export const DIST_DIR = path.join(TMP_DIR, REACT_DEV ? 'dist-react-dev' : 'dist')
export const DB_PATH = path.join(TMP_DIR, 'e2e.db')
export const FILES_DIR = path.join(TMP_DIR, 'files')
export const AUTH_DIR = path.join(TMP_DIR, 'auth')
/** A sessão da conta de teste (cookies e localStorage), criada uma vez por execução pelo projeto "setup". */
export const STORAGE_STATE = path.join(AUTH_DIR, 'owner.json')
/** Nome, e-mail e senha gerados da conta de teste (só nesta pasta temporária; nunca impressos). */
export const ACCOUNT_FILE = path.join(AUTH_DIR, 'account.json')
export const BACKEND_LOG = path.join(TMP_DIR, 'backend.log')

/** Relatórios (fora do git, veja web/.gitignore). */
export const REPORTS_DIR = path.resolve(process.env.E2E_REPORTS || path.join(WEB_DIR, 'e2e', 'reports'))
export const A11Y_RAW_DIR = path.join(REPORTS_DIR, 'a11y-raw')
export const A11Y_SUMMARY = path.join(REPORTS_DIR, 'a11y-summary.json')
export const FLOWS_REPORT = path.join(REPORTS_DIR, 'flows-console.json')
export const LIGHTHOUSE_DIR = path.join(REPORTS_DIR, 'lighthouse')

export const PYTHON =
  process.env.E2E_PYTHON ||
  path.join(REPO_DIR, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')

const WINDOWS_CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe'
export const CHROME_PATH = process.env.CHROME_PATH || (fs.existsSync(WINDOWS_CHROME) ? WINDOWS_CHROME : undefined)

/** As três larguras da matriz: celular, tablet e computador. */
export const VIEWPORTS = [
  { name: 'celular', width: 375, height: 812 },
  { name: 'tablet', width: 768, height: 1024 },
  { name: 'computador', width: 1280, height: 800 },
] as const

export type ViewportName = (typeof VIEWPORTS)[number]['name']

/** Confere, antes de subir qualquer coisa, que a suíte não vai tocar no ambiente do desenvolvedor. */
export function assertSafeEnvironment(): void {
  if (!Number.isInteger(PORT) || PORT < 1024 || PORT > 65535) throw new Error(`E2E_PORT inválida: ${process.env.E2E_PORT}`)
  if (FORBIDDEN_PORTS.has(PORT)) throw new Error(`E2E_PORT=${PORT} é do servidor de desenvolvimento; use outra (padrão 8150).`)
  const inRepo = path.relative(REPO_DIR, DB_PATH)
  if (!inRepo.startsWith('..') && !path.isAbsolute(inRepo)) {
    throw new Error(`E2E_TMP (${TMP_DIR}) fica dentro do repositório; use uma pasta temporária fora dele.`)
  }
  if (!fs.existsSync(PYTHON)) throw new Error(`Python do backend não encontrado em ${PYTHON} (defina E2E_PYTHON).`)
}
