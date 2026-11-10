// O site de apresentação em "/" (docs/MIRA_SITE.md): atalhos para a suíte e2e (projetos "site" e "a11y"). O nome do
// produto vai mudar (BRAND.name): nada aqui depende dele.
import type { Locator, Page, TestInfo } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { A11Y_RAW_DIR } from './env.ts'
import { expect } from './fixtures.ts'
import { focusStopProbe, unfocusedSignatures } from './probes.ts'
import type { FocusStop } from './probes.ts'

/** O H1 do herói (o único da página). */
export const SITE_H1 = 'A IA que aprende a sua empresa.'

export const siteHeading = (page: Page): Locator => page.getByRole('heading', { level: 1, name: SITE_H1 })
/** A navegação em pílulas (o `<nav>` "Principal" dentro do cabeçalho fixo). */
export const siteNav = (page: Page): Locator => page.getByRole('navigation', { name: 'Principal' })
export const hero = (page: Page): Locator => page.locator('#inicio')
/** O palco do herói (os ganchos `data-engine`, `data-phase`, `data-step`). */
export const heroStage = (page: Page): Locator => page.locator('[data-enhance="hero"]')
/** 09 · Começar, o chat. */
export const chatSection = (page: Page): Locator => page.locator('#comecar')
export const chatBox = (page: Page): Locator => chatSection(page).getByRole('textbox', { name: 'O que você precisa?' })

/** Abre o site sem sessão e espera o H1 (o LCP, que nunca começa escondido). */
export async function openSite(page: Page): Promise<void> {
  await page.goto('/')
  await expect(siteHeading(page)).toBeVisible()
  await page.evaluate(() => document.fonts.ready.then(() => undefined))
}

/**
 * Rola a página inteira, devagar, e volta ao topo. As seções abaixo da dobra só se desenham perto da tela
 * (`content-visibility: auto`), as ilhas das cenas hidratam a uma tela de distância e os realces ligam perto da tela:
 * depois disto, a página está inteira, como a pessoa vê rolando.
 */
export async function scrollThrough(page: Page, options: { step?: number; pauseMs?: number; backToTop?: boolean } = {}): Promise<void> {
  const step = options.step ?? 0.8
  const pause = options.pauseMs ?? 250
  for (let guard = 0; guard < 80; guard++) {
    const done = await page.evaluate((fraction) => {
      const before = window.scrollY
      window.scrollBy({ top: Math.round(window.innerHeight * fraction), behavior: 'instant' })
      return window.scrollY === before
    }, step)
    await page.waitForTimeout(pause)
    if (done) break
  }
  // As ilhas das cenas (React) já hidrataram.
  await expect(page.locator('[data-island][data-hydrated="true"]')).toHaveCount(await page.locator('[data-island]').count(), { timeout: 15_000 })
  if (options.backToTop ?? true) {
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }))
    await page.waitForTimeout(pause)
  }
}

/** Fração do elemento focado escondida sob o cabeçalho fixo (as pílulas). Roda na página (autocontida). */
function headerCoverage(): number {
  const el = document.activeElement
  const header = document.querySelector('body > header')
  if (!el || !header || header.contains(el)) return 0
  const r = el.getBoundingClientRect()
  const vw = document.documentElement.clientWidth
  const vh = window.innerHeight
  const left = Math.max(r.left, 0)
  const top = Math.max(r.top, 0)
  const right = Math.min(r.right, vw)
  const bottom = Math.min(r.bottom, vh)
  if (right - left <= 0.5 || bottom - top <= 0.5) return 0
  let total = 0
  let hit = 0
  for (let i = 0; i < 4; i++) {
    for (let j = 0; j < 3; j++) {
      total += 1
      const at = document.elementFromPoint(left + ((i + 0.5) * (right - left)) / 4, top + ((j + 0.5) * (bottom - top)) / 3)
      if (at && at !== header && header.contains(at)) hit += 1
    }
  }
  return total ? hit / total : 0
}

// Sem transições e sem rolagem suave durante a medida: o foco já chegou e parou quando a parada é lida.
const NO_MOTION = 'html { scroll-behavior: auto !important; } *, *::before, *::after { transition: none !important; animation: none !important; }'

/**
 * O passeio de Tab no site (seção 12): o primeiro foco é o "Pular para o conteúdo"; depois, a cada parada, o foco
 * aparece (algum estilo do elemento ou de quem está em volta muda entre com e sem foco, como no passeio do app), não
 * some da tela, o contorno não é cortado e nada fica sob as pílulas fixas do topo. Grava o resultado com as varreduras
 * de acessibilidade (e2e/reports/a11y-raw/).
 */
export async function siteFocusWalk(page: Page, testInfo: TestInfo, meta: { state: string; viewport: string; maxStops?: number }) {
  await page.addStyleTag({ content: NO_MOTION })
  await page.mouse.move(0, 0)
  await page.evaluate(() => {
    ;(document.activeElement as HTMLElement | null)?.blur?.()
    ;(window as unknown as { __focusStops?: Element[] }).__focusStops = []
  })
  const stops: (FocusStop & { underHeader: number })[] = []
  for (let i = 0; i < (meta.maxStops ?? 140); i++) {
    await page.keyboard.press('Tab')
    const stop = await page.evaluate(focusStopProbe, i)
    if (!stop) continue
    if (stop.repeated) break
    stops.push({ ...stop, underHeader: await page.evaluate(headerCoverage) })
  }
  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur?.())
  await page.mouse.move(0, 0)
  const unfocused = await page.evaluate(unfocusedSignatures)
  const problems: string[] = []
  stops.forEach((stop, i) => {
    if (unfocused[i] !== 'gone' && unfocused[i] === stop.signature) problems.push(`no-focus-indicator: ${stop.target}`)
    if (stop.offscreen) problems.push(`focus-offscreen: ${stop.target}`)
    if (stop.outlineCut) problems.push(`focus-outline-cut: ${stop.target} — ${stop.outlineCut}`)
    if (stop.underHeader >= 0.5) problems.push(`focus-obscured: ${stop.target} — ${Math.round(stop.underHeader * 100)}% sob as pílulas do topo`)
  })
  fs.mkdirSync(A11Y_RAW_DIR, { recursive: true })
  const slug = `${meta.state}--${meta.viewport}`.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-zA-Z0-9]+/g, '-').toLowerCase()
  const record = {
    state: meta.state,
    route: new URL(page.url()).pathname,
    viewport: meta.viewport,
    violations: [],
    incomplete: [],
    layout: problems.map((p) => ({ kind: p.slice(0, p.indexOf(':')), target: p.slice(p.indexOf(':') + 2), detail: '' })),
    unstable: false,
  }
  fs.writeFileSync(path.join(A11Y_RAW_DIR, `${slug}.json`), JSON.stringify(record, null, 2))
  void testInfo.attach('site-focus-stops.json', {
    body: JSON.stringify(stops.map((s) => ({ target: s.target, offscreen: s.offscreen, outlineCut: s.outlineCut, underHeader: s.underHeader })), null, 2),
    contentType: 'application/json',
  })
  return { stops, problems }
}
