// A varredura de cada tela: axe (WCAG 2.0/2.1/2.2 A e AA + boas práticas), as checagens de layout e a varredura do nome
// antigo do produto, gravadas em e2e/reports/a11y-raw/ para o resumo do fim da execução (support/report.ts).
import AxeBuilder from '@axe-core/playwright'
import type { Page, TestInfo } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { A11Y_RAW_DIR } from './env.ts'
import { expect } from './fixtures.ts'
import { floatingButtonCount, focusStopProbe, layoutIsStill, layoutProbe, oldNameProbe, unfocusedSignatures } from './probes.ts'
import type { FocusStop, LayoutProblem } from './probes.ts'

export const AXE_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice']

export interface AxeFinding {
  rule: string
  impact: string
  help: string
  helpUrl: string
  targets: string[]
  html: string[]
  /** O que o axe diz do primeiro alvo (e, em `summaries`, de cada um, na ordem de `targets`). */
  summary: string
  summaries: string[]
}

export type FindingKind = LayoutProblem['kind'] | 'no-focus-indicator' | 'focus-obscured' | 'focus-offscreen' | 'focus-outline-cut' | 'old-name'

export interface Finding {
  kind: FindingKind
  target: string
  detail: string
}

export interface ScanRecord {
  state: string
  route: string
  viewport: string
  violations: AxeFinding[]
  /** O que o axe não conseguiu decidir sozinho (contraste sobre degradê, por exemplo): para conferir a olho. */
  incomplete: { rule: string; targets: string[] }[]
  layout: Finding[]
  /** A tela não parou de mexer no tempo de espera (a medida pode ter pegado uma animação no meio). */
  unstable: boolean
}

const slug = (text: string) =>
  text
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^a-zA-Z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
    .toLowerCase()

/** Espera as fontes e a tela parar (posições iguais por 400 ms, sem animação finita rodando). */
export async function settle(page: Page): Promise<boolean> {
  await page.evaluate(() => document.fonts.ready.then(() => undefined))
  try {
    await page.waitForFunction(layoutIsStill, undefined, { polling: 100, timeout: 6_000 })
    return true
  } catch {
    return false
  }
}

function writeRecord(record: ScanRecord, testInfo: TestInfo) {
  fs.mkdirSync(A11Y_RAW_DIR, { recursive: true })
  fs.writeFileSync(path.join(A11Y_RAW_DIR, `${slug(record.state)}--${record.viewport}.json`), JSON.stringify(record, null, 2))
  void testInfo.attach('a11y.json', { body: JSON.stringify(record, null, 2), contentType: 'application/json' })
}

export interface ScanMeta {
  state: string
  viewport: string
  /**
   * Onde o ponteiro fica durante a varredura. O padrão (`corner`) leva o ponteiro para o canto (no app, o logo, que
   * não é botão), para a varredura não pegar o estado de hover de quem ficou sob ele. `keep` não mexe no ponteiro: no
   * site, o canto da janela é o herói, e o ponteiro em cima do herói acende a "lanterna" (um bloco claro que só
   * aparece, por uma máscara, num círculo em volta do ponteiro). O axe não enxerga máscaras de CSS e leria o bloco
   * inteiro como o fundo do H1.
   */
  pointer?: 'corner' | 'keep'
}

/** axe + layout da tela como ela está agora. */
export async function scan(page: Page, testInfo: TestInfo, meta: ScanMeta): Promise<ScanRecord> {
  if (meta.pointer !== 'keep') await page.mouse.move(0, 0)
  const still = await settle(page)
  const results = await new AxeBuilder({ page }).withTags(AXE_TAGS).analyze()
  const layout: Finding[] = await page.evaluate(layoutProbe)
  // O nome antigo do produto ("Mira", "Íris") não aparece em lugar nenhum: título da aba, texto e nomes acessíveis.
  for (const old of await page.evaluate(oldNameProbe)) layout.push({ kind: 'old-name', target: old.where, detail: old.text })
  const record: ScanRecord = {
    state: meta.state,
    route: new URL(page.url()).pathname + new URL(page.url()).search,
    viewport: meta.viewport,
    violations: results.violations.map((v) => ({
      rule: v.id,
      impact: v.impact ?? 'unknown',
      help: v.help,
      helpUrl: v.helpUrl,
      targets: v.nodes.map((n) => n.target.map(String).join(' >>> ')),
      html: v.nodes.map((n) => n.html.slice(0, 240)),
      summary: (v.nodes[0]?.failureSummary ?? '').slice(0, 600),
      summaries: v.nodes.map((n) => (n.failureSummary ?? '').slice(0, 400)),
    })),
    incomplete: results.incomplete.map((v) => ({ rule: v.id, targets: v.nodes.map((n) => n.target.map(String).join(' >>> ')) })),
    layout,
    unstable: !still,
  }
  writeRecord(record, testInfo)
  return record
}

/**
 * Varre e reprova (sem parar o teste) quando o axe ou o layout acham algo, ou quando o nome antigo do produto aparece
 * (no título da aba, no texto ou num nome acessível: os achados `old-name`).
 */
export async function audit(page: Page, testInfo: TestInfo, meta: ScanMeta): Promise<ScanRecord> {
  const record = await scan(page, testInfo, meta)
  expect
    .soft(
      record.violations.map((v) => `${v.rule} (${v.impact}): ${v.targets.join(' , ')}`),
      `violações do axe em ${meta.state}`,
    )
    .toEqual([])
  expect
    .soft(
      record.layout.map((p) => `${p.kind}: ${p.target} — ${p.detail}`),
      `problemas de layout em ${meta.state}`,
    )
    .toEqual([])
  return record
}

const NO_MOTION = '*, *::before, *::after { transition: none !important; animation: none !important; }'

/**
 * Passeio de Tab pela tela: em cada parada, o foco aparece? (algum estilo do elemento ou de quem está em volta muda
 * entre com e sem foco), fica coberto pela barra de abas ou pelo botão flutuante da Luvela? some da tela? o contorno é
 * cortado?
 * As transições são desligadas só durante a medida, para ler o estado final de cada estilo.
 */
export async function focusWalk(
  page: Page,
  testInfo: TestInfo,
  meta: { state: string; viewport: string; maxStops?: number },
): Promise<ScanRecord> {
  const still = await settle(page)
  await page.addStyleTag({ content: NO_MOTION })
  await page.mouse.move(0, 0)
  await page.evaluate(() => {
    ;(document.activeElement as HTMLElement | null)?.blur?.()
    ;(window as unknown as { __focusStops?: Element[] }).__focusStops = []
  })
  const stops: FocusStop[] = []
  const maxStops = meta.maxStops ?? 90
  for (let i = 0; i < maxStops; i++) {
    await page.keyboard.press('Tab')
    const stop = await page.evaluate(focusStopProbe, i)
    if (!stop) continue
    if (stop.repeated) break
    stops.push(stop)
  }
  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur?.())
  await page.mouse.move(0, 0)
  const unfocused = await page.evaluate(unfocusedSignatures)

  const layout: Finding[] = []
  stops.forEach((stop, i) => {
    if (unfocused[i] !== 'gone' && unfocused[i] === stop.signature) {
      layout.push({ kind: 'no-focus-indicator', target: stop.target, detail: 'nada muda na tela quando o Tab chega aqui' })
    }
    if (stop.offscreen) layout.push({ kind: 'focus-offscreen', target: stop.target, detail: 'com o foco, o elemento não aparece na tela' })
    if (stop.covered >= 0.5) {
      layout.push({
        kind: 'focus-obscured',
        target: stop.target,
        detail: `com o foco, ${Math.round(stop.covered * 100)}% fica sob ${stop.coveredBy}${stop.covered >= 0.99 ? ' (inteiro)' : ''}`,
      })
    }
    if (stop.outlineCut) layout.push({ kind: 'focus-outline-cut', target: stop.target, detail: `contorno do foco some: ${stop.outlineCut}` })
  })
  const record: ScanRecord = {
    state: meta.state,
    route: new URL(page.url()).pathname,
    viewport: meta.viewport,
    violations: [],
    incomplete: [],
    layout,
    unstable: !still,
  }
  writeRecord(record, testInfo)
  const visited = stops.map((s) => ({ index: s.index, target: s.target, covered: s.covered, offscreen: s.offscreen, outlineCut: s.outlineCut }))
  void testInfo.attach('focus-stops.json', { body: JSON.stringify(visited, null, 2), contentType: 'application/json' })
  expect.soft(stops.length, `o Tab encontrou controles em ${meta.state}`).toBeGreaterThan(0)
  expect
    .soft(
      layout.map((p) => `${p.kind}: ${p.target} — ${p.detail}`),
      `foco visível e à vista em ${meta.state}`,
    )
    .toEqual([])
  return record
}

/**
 * As checagens de layout acham o botão flutuante da Luvela pelo nome dele (support/probes.ts). Chamada nas telas em que
 * o botão flutua: se o nome mudar no app e o seletor das checagens ficar para trás, isto reprova (em vez de as
 * checagens passarem sem medir nada).
 */
export async function expectFloatingButtonProbed(page: Page): Promise<void> {
  expect(await page.evaluate(floatingButtonCount), 'as checagens de layout enxergam o botão flutuante da Luvela').toBe(1)
}
