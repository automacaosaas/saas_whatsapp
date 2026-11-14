// Lighthouse (modo navegação, predefinições de celular e de computador) no site de apresentação nos dois builds ("/"
// sem sessão no build do app, e a vitrine servida como arquivos), na tela de entrar e, com login, no Início, no Chat e
// no Cérebro. Categorias: performance, acessibilidade, boas práticas e SEO (o Lighthouse 12+ não tem mais a de PWA: a
// instalação é conferida no fluxo "PWA" da suíte Playwright).
//
// Rodar: npm --prefix web run lighthouse   (E2E_PORT, E2E_TMP, E2E_SKIP_BUILD e CHROME_PATH como na suíte e2e)
// Sobe o mesmo alvo da suíte (build, banco novo, backend) e a vitrine (support/vitrine.ts, numa porta entre 8160 e
// 8199), cria uma conta pela API, abre uma conversa e passa o cookie da sessão ao Lighthouse com --extra-headers (num
// arquivo temporário, fora da linha de comando). Relatórios JSON e HTML em e2e/reports/lighthouse/ (fora do git) e uma
// tabela das notas no fim.
//
// O Chrome roda com --disable-gpu: no modo sem janela, com a GPU ligada, ele às vezes trava de 0,4 a 1,4 s sem custo de
// script nenhum, e o LCP do site variava de 0,7 a 3 s entre rodadas iguais. Sem a GPU a medida é estável (e o herói do
// site cai no Canvas 2D ou no WebGL por software, o pior caso de um celular fraco).
import { spawn } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { newAccount } from './support/account.ts'
import { backendProblems, prepareTarget } from './support/backend.ts'
import { BASE_URL, CHROME_PATH, LIGHTHOUSE_DIR, TMP_DIR, WEB_DIR } from './support/env.ts'
import { openVitrine } from './support/vitrine.ts'

const CLI = path.join(WEB_DIR, 'node_modules', 'lighthouse', 'cli', 'index.js')
const CATEGORIES = ['performance', 'accessibility', 'best-practices', 'seo'] as const
const RUN_TIMEOUT_MS = 240_000
const PASSING = 0.9

type Preset = 'mobile' | 'desktop'

interface Target {
  name: string
  path: string
  auth: boolean
  /** Outro servidor (a vitrine); sem isso, o backend da suíte. */
  origin?: string
}

interface AuditResult {
  id: string
  title: string
  score: number | null
  scoreDisplayMode: string
  displayValue?: string
  details?: { items?: Record<string, unknown>[] }
}

interface LighthouseJson {
  finalDisplayedUrl?: string
  runtimeError?: { code: string; message: string }
  runWarnings?: string[]
  categories: Record<string, { score: number | null; auditRefs: { id: string; weight: number }[] }>
  audits: Record<string, AuditResult>
}

/** Uma conta nova pela API e o cookie da sessão dela. */
async function signUp(): Promise<string> {
  const account = newAccount('lighthouse')
  const res = await fetch(`${BASE_URL}/api/auth/signup`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name: account.name, email: account.email, password: account.password, company: account.company }),
  })
  if (res.status !== 201) throw new Error(`cadastro pela API respondeu ${res.status}`)
  const cookie = res.headers.getSetCookie().find((c) => c.startsWith('mira_session='))
  if (!cookie) throw new Error('o cadastro não devolveu o cookie mira_session')
  return cookie.split(';')[0]
}

async function createThread(cookie: string): Promise<string> {
  const res = await fetch(`${BASE_URL}/api/threads`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Cookie: cookie },
    body: JSON.stringify({ text: 'Me lembre de pagar o freelancer sexta às 9h' }),
  })
  if (res.status !== 201) throw new Error(`criar a conversa respondeu ${res.status}`)
  return ((await res.json()) as { id: string }).id
}

/**
 * Um perfil do Chrome só para esta rodada. O Lighthouse às vezes perde o começo do carregamento (NO_NAVSTART); conforme
 * a máquina, ajuda rodar com o perfil temporário padrão ou com um perfil próprio: as tentativas alternam os dois.
 * Caminho com espaço não cabe em --chrome-flags.
 */
function freshProfile(outputBase: string): string | null {
  const dir = path.join(TMP_DIR, 'lighthouse-profile', `${path.basename(outputBase)}-${Date.now()}`)
  if (/\s/.test(dir)) return null
  fs.mkdirSync(dir, { recursive: true })
  return dir
}

function runLighthouse(url: string, preset: Preset, outputBase: string, headersFile: string | null, attempt = 0): Promise<number> {
  const profile = attempt % 2 === 1 ? freshProfile(outputBase) : null
  const args = [
    CLI,
    url,
    '--output=json',
    '--output=html',
    `--output-path=${outputBase}`,
    `--only-categories=${CATEGORIES.join(',')}`,
    `--chrome-flags=--headless=new --disable-gpu --no-first-run --no-default-browser-check --disable-extensions${profile ? ` --user-data-dir=${profile}` : ''}`,
    '--no-enable-error-reporting',
    '--quiet',
  ]
  if (preset === 'desktop') args.push('--preset=desktop')
  if (headersFile) args.push(`--extra-headers=${headersFile}`)
  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, args, {
      cwd: WEB_DIR,
      env: { ...process.env, ...(CHROME_PATH ? { CHROME_PATH } : {}) },
      stdio: ['ignore', 'inherit', 'inherit'],
      windowsHide: true,
    })
    const timer = setTimeout(() => {
      child.kill()
      reject(new Error(`Lighthouse passou de ${RUN_TIMEOUT_MS / 1000} s em ${url}`))
    }, RUN_TIMEOUT_MS)
    child.once('exit', (code) => {
      clearTimeout(timer)
      resolve(code ?? -1)
    })
    child.once('error', (err) => {
      clearTimeout(timer)
      reject(err)
    })
  })
}

/** As auditorias que pesam na nota e não passaram (nota abaixo de 0,9), por categoria. */
function failingAudits(report: LighthouseJson) {
  const out: Record<string, { id: string; title: string; score: number | null; displayValue?: string; items?: unknown[] }[]> = {}
  for (const category of CATEGORIES) {
    const refs = report.categories[category]?.auditRefs ?? []
    out[category] = refs
      .map((ref) => report.audits[ref.id])
      .filter(
        (a): a is AuditResult =>
          Boolean(a) &&
          !['notApplicable', 'manual', 'informative'].includes(a.scoreDisplayMode) &&
          a.score !== null &&
          a.score < PASSING,
      )
      .map((a) => ({
        id: a.id,
        title: a.title,
        score: a.score,
        displayValue: a.displayValue,
        // Para os erros do console e as falhas de acessibilidade, os itens dizem onde está o problema.
        items: ['errors-in-console', 'inspector-issues'].includes(a.id) || category === 'accessibility'
          ? (a.details?.items ?? []).slice(0, 8)
          : undefined,
      }))
  }
  return out
}

const pct = (score: number | null | undefined) => (score === null || score === undefined ? '  –' : String(Math.round(score * 100)).padStart(3))

async function main() {
  fs.mkdirSync(LIGHTHOUSE_DIR, { recursive: true })
  // Log próprio: não sobrescreve o backend.log da última execução da suíte Playwright.
  const backendLog = path.join(TMP_DIR, 'backend-lighthouse.log')
  const backend = await prepareTarget(backendLog)
  // Se a vitrine não buildar ou não achar porta, o backend não fica no ar.
  const vitrine = await openVitrine().catch(async (error: unknown) => {
    await backend.stop()
    throw error
  })
  const headersFile = path.join(TMP_DIR, 'lighthouse-headers.json')
  const rows: { page: string; preset: Preset; url: string; scores: Record<string, number | null>; failing: ReturnType<typeof failingAudits>; error?: string }[] = []
  try {
    const cookie = await signUp()
    const threadId = await createThread(cookie)
    fs.writeFileSync(headersFile, JSON.stringify({ Cookie: cookie }))
    const targets: Target[] = [
      { name: 'site', path: '/', auth: false },
      { name: 'vitrine', path: '/', auth: false, origin: vitrine.origin },
      { name: 'entrar', path: '/entrar', auth: false },
      { name: 'inicio', path: '/', auth: true },
      { name: 'chat', path: `/chat/${threadId}`, auth: true },
      { name: 'cerebro', path: '/cerebro', auth: true },
    ]
    for (const target of targets) {
      for (const preset of ['mobile', 'desktop'] as const) {
        const url = `${target.origin ?? BASE_URL}${target.path}`
        const base = path.join(LIGHTHOUSE_DIR, `${target.name}-${preset}`)
        console.log(`[lighthouse] ${target.name} (${preset}) ${url}`)
        for (const ext of ['report.json', 'report.html']) fs.rmSync(`${base}.${ext}`, { force: true })
        let code = await runLighthouse(url, preset, base, target.auth ? headersFile : null)
        const jsonPath = `${base}.report.json`
        // NO_NAVSTART é do Chrome de teste (o rastro do carregamento se perdeu), não da página: roda de novo.
        for (let retry = 0; retry < 2 && fs.existsSync(jsonPath) && fs.readFileSync(jsonPath, 'utf8').includes('"NO_NAVSTART"'); retry++) {
          console.log(`[lighthouse] ${target.name} (${preset}): NO_NAVSTART, de novo`)
          code = await runLighthouse(url, preset, base, target.auth ? headersFile : null, retry + 1)
        }
        if (!fs.existsSync(jsonPath)) {
          rows.push({ page: target.name, preset, url, scores: {}, failing: {}, error: `sem relatório (saída ${code})` })
          continue
        }
        const report = JSON.parse(fs.readFileSync(jsonPath, 'utf8')) as LighthouseJson
        const scores = Object.fromEntries(CATEGORIES.map((c) => [c, report.categories[c]?.score ?? null]))
        rows.push({
          page: target.name,
          preset,
          url: report.finalDisplayedUrl ?? url,
          scores,
          failing: failingAudits(report),
          error: report.runtimeError ? `${report.runtimeError.code}: ${report.runtimeError.message}` : undefined,
        })
      }
    }
  } finally {
    fs.rmSync(headersFile, { force: true })
    await vitrine.stop()
    await backend.stop()
  }

  fs.writeFileSync(path.join(LIGHTHOUSE_DIR, 'summary.json'), JSON.stringify({ generatedAt: new Date().toISOString(), rows }, null, 2))
  const lines = ['', 'Lighthouse (0 a 100)', 'tela      predefinição  perf  a11y  b.p.  seo   observação']
  for (const r of rows) {
    lines.push(
      `${r.page.padEnd(9)} ${r.preset.padEnd(12)}  ${pct(r.scores.performance)}   ${pct(r.scores.accessibility)}   ${pct(r.scores['best-practices'])}   ${pct(r.scores.seo)}   ${r.error ?? ''}`,
    )
  }
  lines.push(`Relatórios: ${LIGHTHOUSE_DIR}`, '')
  console.log(lines.join('\n'))
  const problems = backendProblems(backendLog)
  if (problems.length) console.log(`Backend: ${problems.length} linhas de erro no log (${backendLog}). Primeiras:\n${problems.slice(0, 10).join('\n')}`)
  if (rows.some((r) => r.error)) process.exitCode = 1
}

main().catch((err: unknown) => {
  console.error(err)
  process.exitCode = 1
})
