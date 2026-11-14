// Fluxos em modo demonstração (sem chave de IA). O cadastro (fluxo 1) é o projeto "setup" (auth.setup.ts). Em todos os
// testes daqui, erro no console, aviso do React (com E2E_REACT_DEV=1) ou resposta 5xx reprova (support/fixtures.ts).
// No fim, a lua do uso do mês na caixa de mensagem, com a API simulada (cada estado que o servidor pode mandar).
import type { Locator, Page } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { loadAccount } from './support/account.ts'
import { assistantPanel, chatLog, launcher, openBrain, openHome, promptBox, replies, someThreadId } from './support/app.ts'
import { audit } from './support/audit.ts'
import { BASE_URL, REPORTS_DIR } from './support/env.ts'
import { expect, test } from './support/fixtures.ts'

const REMINDER = 'Me lembre de pagar o freelancer sexta às 9h'
const FACT = 'Atendemos de segunda a sexta, das 8h às 18h.'

test.describe('fluxos no computador', () => {
  test('escolher o tipo de negócio nos Primeiros passos', async ({ page }) => {
    const { firstName } = loadAccount()
    await openHome(page, firstName)
    const card = page.getByRole('region', { name: `Vamos começar, ${firstName}` })
    await expect(card).toBeVisible()
    // Com palpite pelo nome ("Acertei?"), "Não, é outro" abre a lista; sem palpite, a lista já vem aberta.
    const other = card.getByRole('button', { name: 'Não, é outro' })
    if (await other.isVisible()) await other.click()
    const question = card.getByRole('group', { name: 'Que tipo de negócio é o seu?' })
    await expect(question).toBeVisible()
    await question.getByRole('button', { name: /^Restaurante e delivery/ }).click()
    await expect(question).toBeHidden()
    const steps = card.getByRole('list', { name: 'Primeiros passos' })
    await expect(steps).toBeFocused()
    await expect(steps.getByText('(agora)')).toHaveCount(1)
    const company = await page.request.get('/api/company')
    expect(((await company.json()) as { segment: string | null }).segment).toBe('restaurante_delivery')
  })

  test('lembrete: recibo com Desfazer, desfazer, pedir de novo e ver em Rotinas', async ({ page }) => {
    const { firstName } = loadAccount()
    await openHome(page, firstName)
    await promptBox(page).fill(REMINDER)
    await promptBox(page).press('Enter')
    await expect(page).toHaveURL(/\/chat\/[0-9a-f-]{36}$/)
    const log = chatLog(page)
    await expect(log.getByText(/^Lembrete marcado: pagar o freelancer/)).toBeVisible()
    await log.getByRole('button', { name: 'Desfazer' }).click()
    await expect(log.getByText('Lembrete desfeito: pagar o freelancer')).toBeVisible()
    await expect(log.getByRole('button', { name: 'Desfazer' })).toHaveCount(0)

    await promptBox(page).fill(REMINDER)
    await promptBox(page).press('Enter')
    await expect(replies(page)).toHaveCount(2)
    await expect(log.getByText(/^Lembrete marcado: pagar o freelancer/)).toHaveCount(1)
    await expect(log.getByRole('button', { name: 'Desfazer' })).toHaveCount(1)

    await page.goto('/rotinas')
    const reminders = page.getByRole('list', { name: 'Seus lembretes' })
    await expect(reminders).toBeVisible()
    // O desfeito saiu; o pedido de novo está lá, uma vez só.
    await expect(reminders.getByRole('button', { name: /^pagar o freelancer/ })).toHaveCount(1)
    await expect(reminders.getByRole('button', { name: 'Feito: pagar o freelancer' })).toBeVisible()
  })

  test('Cérebro: ensinar uma informação e ver na lista', async ({ page }) => {
    await openBrain(page)
    await page.getByRole('button', { name: 'Ensinar algo sobre Identidade' }).click()
    const sheet = page.getByRole('dialog', { name: 'Ensinar a Luvela' })
    await sheet.getByRole('textbox').fill(FACT)
    await sheet.getByRole('button', { name: 'Guardar' }).click()
    await expect(sheet.getByText('Aprendi! Pode me contar mais, se quiser.')).toBeVisible()
    await sheet.getByRole('button', { name: 'Fechar' }).click()
    await expect(sheet).toBeHidden()
    await expect(page.getByRole('button', { name: /segunda a sexta, das 8h às 18h/ })).toBeVisible()
    // Recarregando, continua lá (veio do servidor, não só da tela).
    await page.reload()
    await expect(page.getByRole('button', { name: /segunda a sexta, das 8h às 18h/ })).toBeVisible()
  })

  test('Painel da Luvela no Cérebro: mandar mensagem, fechar com Esc e o foco volta para o botão flutuante', async ({ page }) => {
    await panelRoundTrip(page, 'complementary')
  })

  test('PWA: manifesto válido, instalável e service worker registrado', async ({ page }) => {
    const { firstName } = loadAccount()
    await openHome(page, firstName)

    const registration = await page.evaluate(async () => {
      const ready = await Promise.race([
        navigator.serviceWorker.ready,
        new Promise<null>((resolve) => setTimeout(() => resolve(null), 20_000)),
      ])
      if (!ready) return null
      // O worker novo pode estar terminando de ativar.
      for (let i = 0; i < 40 && ready.active?.state !== 'activated'; i++) await new Promise((r) => setTimeout(r, 250))
      return { scope: ready.scope, state: ready.active?.state ?? null, script: ready.active?.scriptURL ?? null }
    })
    expect(registration, 'o service worker registra').not.toBeNull()
    expect(registration?.scope).toBe(`${BASE_URL}/`)
    expect(registration?.state).toBe('activated')

    const href = await page.locator('link[rel="manifest"]').getAttribute('href')
    expect(href, '<link rel="manifest"> no index.html').toBeTruthy()
    const res = await page.request.get(new URL(href ?? '', BASE_URL).toString())
    expect(res.status()).toBe(200)
    expect(res.headers()['content-type']).toContain('application/manifest+json')
    const manifest = (await res.json()) as {
      name?: string
      short_name?: string
      description?: string
      start_url?: string
      scope?: string
      display?: string
      lang?: string
      theme_color?: string
      background_color?: string
      icons?: { src: string; sizes: string; type: string; purpose?: string }[]
    }
    expect(manifest.name).toBe('Luvela')
    expect(manifest.short_name).toBe('Luvela')
    expect(manifest.description).toBe('A Luvela fica de olho na sua empresa por você.')
    expect(manifest.theme_color).toBe('#F5F8FC')
    expect(manifest.background_color).toBe('#F5F8FC')
    expect(JSON.stringify(manifest), 'o manifesto não traz o nome antigo').not.toMatch(/\bMira\b/)
    // O app instalado abre em /inicio (vem do cache na hora); "/" sem sessão é o site.
    expect(manifest.start_url).toBe('/inicio')
    expect(manifest.display).toBe('standalone')
    expect(manifest.lang).toBe('pt-BR')
    const icons = manifest.icons ?? []
    expect(icons.some((i) => i.sizes === '192x192' && i.type === 'image/png')).toBe(true)
    expect(icons.some((i) => i.sizes === '512x512' && i.type === 'image/png')).toBe(true)
    expect(icons.some((i) => i.purpose === 'maskable')).toBe(true)
    for (const icon of icons) {
      const file = await page.request.get(new URL(icon.src, new URL(href ?? '/', BASE_URL)).toString())
      expect(file.status(), `ícone ${icon.src}`).toBe(200)
      expect(file.headers()['content-type'], `tipo do ícone ${icon.src}`).toBe('image/png')
    }

    const sw = await page.request.get(registration?.script ?? `${BASE_URL}/sw.js`)
    expect(sw.status()).toBe(200)
    expect(sw.headers()['content-type']).toContain('javascript')
    expect(sw.headers()['cache-control']).toBe('no-cache')

    // O que o próprio Chrome diz: o manifesto sem erro e o app instalável.
    const cdp = await page.context().newCDPSession(page)
    const parsed = (await cdp.send('Page.getAppManifest')) as { errors: { message: string }[] }
    expect(parsed.errors.map((e) => e.message), 'erros do manifesto segundo o Chrome').toEqual([])
    const installable = (await cdp.send('Page.getInstallabilityErrors')) as { installabilityErrors: { errorId: string }[] }
    // "in-incognito" é do navegador de teste (todo contexto do Playwright é anônimo), não do app.
    const blockers = installable.installabilityErrors.map((e) => e.errorId).filter((id) => id !== 'in-incognito')
    expect(blockers, 'o Chrome considera o app instalável').toEqual([])
  })
})

test.describe('sem sessão', () => {
  test.use({ storageState: { cookies: [], origins: [] } })

  // O que a pessoa vê antes de entrar; o diagnóstico do teste (strictConsole) reprova erro no console ou 5xx.
  test('tela de entrar abre sem erro no console', async ({ page }) => {
    await page.goto('/entrar')
    await expect(page.getByRole('heading', { level: 1, name: 'Oi! Eu sou a Luvela, uma IA.' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Entrar', pressed: true })).toBeVisible()
  })
})

test.describe('fluxos no celular', () => {
  test.use({ viewport: { width: 375, height: 812 } })

  test('Painel da Luvela no Cérebro (tela cheia): mandar mensagem, Esc e o foco volta para o botão flutuante', async ({ page }) => {
    await panelRoundTrip(page, 'dialog')
  })
})

/**
 * Abre o painel da Luvela no Cérebro, manda uma mensagem, espera a resposta, fecha com Esc e confere o foco de volta no
 * botão flutuante.
 */
async function panelRoundTrip(page: Page, role: 'complementary' | 'dialog') {
  await openBrain(page)
  await expect(launcher(page)).toBeVisible()
  await launcher(page).click()
  const panel = page.getByRole(role, { name: 'Luvela', exact: true })
  await expect(panel).toBeVisible()
  await expect(assistantPanel(page)).toHaveCount(1)
  // O painel leva a tela junto (a etiqueta "No Cérebro"; o resumo da Luvela também pode citar o Cérebro).
  await expect(panel.getByTitle('Eu levo em conta a tela em que você está')).toContainText('No Cérebro')
  const box = promptBox(panel)
  await box.click()
  await box.fill('O que você ainda não sabe da empresa?')
  await box.press('Enter')
  await expect(replies(panel)).toHaveCount(1)
  await expect(box).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(panel).toBeHidden()
  await expect(launcher(page)).toBeFocused()
}

test.describe('movimento reduzido', () => {
  test.use({ reducedMotion: 'reduce' })

  test('nenhuma animação ou transição CSS acima de 0,01 s nas telas principais', async ({ page }) => {
    const threadId = await someThreadId(page)
    await page.addInitScript(recordMotion)
    const { firstName } = loadAccount()
    const screens: {
      path: string
      ready: (p: Page) => Promise<void>
      /** Antes do mouse e do Tab: deixa a tela no estado a medir. */
      prepare?: (p: Page) => Promise<void>
      extra?: (p: Page) => Promise<void>
    }[] = [
      { path: '/', ready: (p) => expect(promptBox(p)).toBeVisible() },
      {
        // O Início sem o cartão: as sugestões e os cartões das abas sobem 2 px no hover (hover:-translate-y-0.5).
        path: '/',
        ready: (p) => expect(promptBox(p)).toBeVisible(),
        prepare: async (p) => {
          await p.getByRole('region', { name: `Vamos começar, ${firstName}` }).getByRole('button', { name: 'Agora não' }).click()
          const summary = p.getByRole('region', { name: 'Resumo da empresa' })
          await expect(summary).toBeVisible()
          await summary.getByRole('button', { name: 'Conexões', pressed: false }).click()
          await p.getByRole('button', { name: 'Cobre quem está atrasado todo dia 5' }).hover()
          for (const card of await summary.getByRole('link').all()) await card.hover()
        },
      },
      { path: `/chat/${threadId}`, ready: (p) => expect(replies(p).first()).toBeVisible() },
      {
        path: '/cerebro',
        ready: (p) => expect(p.getByRole('button', { name: 'Ensinar algo sobre Identidade' })).toBeVisible(),
        extra: async (p) => {
          await p.getByRole('button', { name: 'Ensinar algo sobre Identidade' }).click()
          await expect(p.getByRole('dialog', { name: 'Ensinar a Luvela' })).toBeVisible()
          await p.keyboard.press('Escape')
          await expect(p.getByRole('dialog', { name: 'Ensinar a Luvela' })).toBeHidden()
          await launcher(p).click()
          await expect(assistantPanel(p)).toBeVisible()
          await p.keyboard.press('Escape')
        },
      },
      { path: '/rotinas', ready: (p) => expect(p.getByRole('heading', { name: 'Seus lembretes' })).toBeVisible() },
      { path: '/conexoes', ready: (p) => expect(p.getByRole('heading', { level: 1, name: 'Conexões' })).toBeVisible() },
      { path: '/conversas', ready: (p) => expect(p.getByRole('heading', { level: 1, name: 'Conversas' })).toBeVisible() },
      { path: '/planos', ready: (p) => expect(p.getByRole('region', { name: 'Plano Grátis' })).toBeVisible() },
      { path: '/privacidade', ready: (p) => expect(p.getByRole('heading', { level: 1, name: 'Privacidade e segurança' })).toBeVisible() },
      { path: '/criar', ready: (p) => expect(p.getByRole('heading', { level: 1 })).toBeVisible() },
    ]
    const findings: MotionEntry[] = []
    for (const screen of screens) {
      await page.goto(screen.path)
      await screen.ready(page)
      if (screen.prepare) await screen.prepare(page)
      // Passa o mouse e o Tab em alguns controles (as transições de cor, anel e deslocamento só rodam assim).
      const controls = page.locator('main button:visible, main a[href]:visible')
      const count = Math.min(await controls.count(), 12)
      for (let i = 0; i < count; i++) await controls.nth(i).hover({ timeout: 2_000 }).catch(() => undefined)
      for (let i = 0; i < 5; i++) await page.keyboard.press('Tab')
      if (screen.extra) await screen.extra(page)
      await page.waitForTimeout(400)
      const seen = await page.evaluate(() => (window as unknown as { __motion?: MotionEntry[] }).__motion ?? [])
      findings.push(...seen.map((m) => ({ ...m, screen: screen.path })))
    }
    const css = dedupe(findings.filter((f) => f.type === 'CSSAnimation' || f.type === 'CSSTransition'))
    const js = dedupe(findings.filter((f) => f.type !== 'CSSAnimation' && f.type !== 'CSSTransition'))
    fs.mkdirSync(REPORTS_DIR, { recursive: true })
    fs.writeFileSync(path.join(REPORTS_DIR, 'reduced-motion.json'), JSON.stringify({ css, js }, null, 2))
    expect
      .soft(
        css.map((f) => `${f.type} ${f.name} ${f.duration} ms${f.iterations === null ? ' (infinita)' : ''} em ${f.target} [${f.screens.join(', ')}]`),
        'animações e transições CSS com prefers-reduced-motion: reduce',
      )
      .toEqual([])
  })
})

interface MotionEntry {
  type: string
  name: string
  duration: number
  iterations: number | null
  target: string
  screen?: string
}

function dedupe(entries: MotionEntry[]) {
  const map = new Map<string, MotionEntry & { screens: string[] }>()
  for (const e of entries) {
    const key = `${e.type}|${e.name}|${e.target}`
    const found = map.get(key)
    if (found) {
      if (e.screen && !found.screens.includes(e.screen)) found.screens.push(e.screen)
    } else map.set(key, { ...e, screens: e.screen ? [e.screen] : [] })
  }
  return [...map.values()]
}

/**
 * Roda na página antes do app (addInitScript): anota cada animação ou transição que passa de 10 ms (CSS pelos eventos
 * transitionrun/animationstart e pelo document.getAnimations(); Web Animations, como as do motion, pela amostragem).
 */
function recordMotion() {
  const w = window as unknown as { __motion: unknown[] }
  w.__motion = []
  const seen = new WeakSet<Animation>()
  const describe = (node: Element | null | undefined, pseudo?: string | null) => {
    if (!node) return '?'
    const tag = node.tagName.toLowerCase()
    const cls = typeof node.className === 'string' ? node.className.split(/\s+/).filter(Boolean).slice(0, 6).join('.') : ''
    const label = node.getAttribute('aria-label')
    const text = (node.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 30)
    return `${tag}${cls ? `.${cls}` : ''}${pseudo ?? ''}${label ? `[aria-label="${label}"]` : text ? ` "${text}"` : ''}`
  }
  const note = (a: Animation) => {
    if (seen.has(a)) return
    seen.add(a)
    const effect = a.effect as KeyframeEffect | null
    const timing = effect?.getTiming()
    const duration = typeof timing?.duration === 'number' ? timing.duration : 0
    const iterations = timing?.iterations === Infinity ? null : (timing?.iterations ?? 1)
    if (duration <= 10 && iterations !== null) return
    const type = a.constructor.name
    const name =
      type === 'CSSTransition'
        ? (a as CSSTransition).transitionProperty
        : type === 'CSSAnimation'
          ? (a as CSSAnimation).animationName
          : (effect?.getKeyframes().flatMap((k) => Object.keys(k).filter((p) => !['offset', 'easing', 'composite', 'computedOffset'].includes(p))).filter((v, i, all) => all.indexOf(v) === i).join(',') ?? '')
    w.__motion.push({ type, name, duration: Math.round(duration), iterations, target: describe(effect?.target, effect?.pseudoElement) })
  }
  const sample = () => {
    try {
      for (const a of document.getAnimations()) note(a)
    } catch {
      /* documento trocando */
    }
  }
  document.addEventListener('transitionrun', sample, true)
  document.addEventListener('animationstart', sample, true)
  setInterval(sample, 50)
}

// ---------- a lua do uso do mês, com a API simulada ----------
// A especificação "A lua do mês" (seções 4, 5 e 10): 23% quieta; 82% com o rótulo; Enter abre o detalhe e Esc fecha com
// o foco de volta na lua; folha no celular; modo econômico; pausado com o aviso no lugar do campo. O servidor de teste
// roda em modo demonstração e a conta é nova (a lua dele estaria sempre vazia): cada resposta da API que traz a lua
// (`meter`) sai com a lua do teste no lugar, e `GET /api/usage/meter` devolve a mesma.

type MoonState = 'ok' | 'warning' | 'economy' | 'paused'

/** Uma lua do plano Pro em novembro de 2026 (renova em 1º de dezembro), no formato que o servidor manda. */
function moonOf(state: MoonState, percent: number) {
  const full = state === 'economy' || state === 'paused'
  const parts: [string, number][] = full
    ? [['chat', 78], ['voice', 9], ['documents', 9], ['site', 4]]
    : percent >= 80
      ? [['chat', 64], ['voice', 7], ['documents', 8], ['site', 3]]
      : [['chat', 18], ['voice', 2], ['documents', 2], ['site', 1]]
  return {
    plan: 'pro',
    period: '2026-11',
    resetsOn: '2026-12-01',
    percent,
    tiny: false,
    state,
    economyReserve: state === 'economy' ? 40 : null,
    parts: parts.map(([key, value]) => ({ key, percent: value, tiny: false })),
    paused: state === 'economy' ? ['site'] : state === 'paused' ? ['chat', 'voice', 'documents', 'site'] : [],
    carousels: null,
    fillsAround: null,
    siteRead: { firstIsFree: false, inPlan: true, percent: 5 },
    demo: false,
  }
}

type Moon = ReturnType<typeof moonOf>

/**
 * A resposta com a lua do teste no lugar da lua do servidor: em `meter` (as respostas do chat, /usage) ou em
 * `me.meter` (/session, o cadastro, a troca de plano). Sem lua na resposta, devolve o MESMO objeto.
 */
function withMoon(body: unknown, moon: Moon): unknown {
  if (!body || typeof body !== 'object' || Array.isArray(body)) return body
  const record = body as Record<string, unknown>
  if ('meter' in record) return { ...record, meter: moon }
  const me = record.me
  if (me && typeof me === 'object' && !Array.isArray(me) && 'meter' in me) return { ...record, me: { ...(me as Record<string, unknown>), meter: moon } }
  return body
}

/** Troca a lua de toda resposta da API pela lua do teste. `current()` deixa o teste mudar de estado e recarregar. */
async function mockMoon(page: Page, current: () => Moon): Promise<void> {
  await page.route('**/api/**', async (route) => {
    const request = route.request()
    const pathname = new URL(request.url()).pathname
    if (request.method() === 'GET' && pathname === '/api/usage/meter') {
      await route.fulfill({ json: current() })
      return
    }
    try {
      const response = await route.fetch()
      if (!(response.headers()['content-type'] ?? '').includes('application/json')) {
        await route.fulfill({ response })
        return
      }
      const body: unknown = await response.json()
      const patched = withMoon(body, current())
      if (patched === body) await route.fulfill({ response })
      else await route.fulfill({ response, json: patched })
    } catch {
      // A página saiu no meio do pedido (recarregar, trocar de tela).
      await route.abort().catch(() => undefined)
    }
  })
}

/** A lua da caixa de mensagem (o botão que abre o detalhe), pelo estado que o servidor mandou. */
const moonButton = (page: Page, state: MoonState): Locator => page.locator(`main button[data-moon-state="${state}"]`)
/** O detalhe: o popover no computador e a folha no celular, os dois com o mesmo nome. */
const moonDetails = (page: Page): Locator => page.getByRole('dialog', { name: 'Seu uso deste mês' })
/** Uma captura do estado, para quem quiser olhar depois (e2e/reports/lua/, fora do git). */
async function shoot(page: Page, name: string): Promise<void> {
  const dir = path.join(REPORTS_DIR, 'lua')
  fs.mkdirSync(dir, { recursive: true })
  await page.screenshot({ path: path.join(dir, `${name}.png`) })
}
const sideScroll = (page: Page): Promise<number> => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)

for (const size of [
  { name: 'computador', width: 1440, height: 900 },
  { name: 'celular', width: 390, height: 844 },
] as const) {
  const desktop = size.width >= 768

  test.describe(`a lua do mês (API simulada), ${size.name} ${size.width} px`, () => {
    // Sem service worker: toda ida ao servidor passa pela simulação.
    test.use({ viewport: { width: size.width, height: size.height }, serviceWorkers: 'block' })

    test(`23%: a lua quieta, sem rótulo; Enter abre ${desktop ? 'o detalhe' : 'a folha'} e Esc fecha com o foco de volta na lua`, async ({ page }, testInfo) => {
      const { firstName } = loadAccount()
      await mockMoon(page, () => moonOf('ok', 23))
      await openHome(page, firstName)
      const moon = moonButton(page, 'ok')
      await expect(moon).toBeVisible()
      // Quieta: só o desenho, sem número ao lado; o nome do botão diz a porcentagem.
      await expect(moon).toHaveAccessibleName('Uso do mês: 23%')
      await expect(moon).toHaveText('')
      await expect(moon).toHaveAttribute('aria-haspopup', 'dialog')
      await expect(moon).toHaveAttribute('aria-expanded', 'false')
      const box = await moon.boundingBox()
      expect(Math.min(box?.width ?? 0, box?.height ?? 0), 'o alvo da lua tem 44 px').toBeGreaterThanOrEqual(44)
      // A lua vem antes do enviar, na mesma caixa.
      const sendBox = await page.locator('main [data-composer]').getByRole('button', { name: 'Enviar' }).boundingBox()
      expect((box?.x ?? 0) + (box?.width ?? 0)).toBeLessThanOrEqual((sendBox?.x ?? 0) + 1)
      await expect(moonDetails(page)).toHaveCount(0)

      // Enter abre.
      await moon.focus()
      await page.keyboard.press('Enter')
      const details = moonDetails(page)
      await expect(details).toBeVisible()
      await expect(moon).toHaveAttribute('aria-expanded', 'true')
      await expect(details).toContainText('Plano Pro')
      await expect(details).toContainText('23%')
      await expect(details).toContainText('do mês usado')
      await expect(details).toContainText('Renova em 1º de dezembro.')
      await expect(details).toContainText('Onde foi o uso')
      for (const part of ['Pedidos', 'Áudios', 'Notas fiscais', 'Leitura do site']) await expect(details).toContainText(part)
      await expect(details.getByRole('meter').first()).toHaveAttribute('aria-valuenow', '23')
      await expect(details.getByRole('link', { name: 'Ver planos' })).toHaveAttribute('href', '/planos')
      // Nunca dinheiro nem jargão.
      await expect(details).not.toContainText(/R\$|US\$|token|crédito|franquia/i)
      if (desktop) {
        // No computador, um popover não modal: o foco vai para ele e a página atrás continua viva.
        await expect(details).toBeFocused()
        await expect(details).not.toHaveAttribute('aria-modal', 'true')
      } else {
        // No celular, a folha de sempre (modal), com o "Fechar".
        await expect(details).toHaveAttribute('aria-modal', 'true')
        await expect(details.getByRole('button', { name: 'Fechar' })).toBeVisible()
      }
      await shoot(page, `23-detalhe-${size.width}`)
      await audit(page, testInfo, { state: `lua: detalhe aberto em 23% (${size.width})`, viewport: size.name })

      // Esc fecha e devolve o foco para a lua.
      await page.keyboard.press('Escape')
      await expect(details).toBeHidden()
      await expect(moon).toBeFocused()
      await expect(moon).toHaveAttribute('aria-expanded', 'false')

      // Espaço também abre; a lua de novo (computador) ou o "Fechar" (celular) fecha.
      await page.keyboard.press('Space')
      await expect(details).toBeVisible()
      if (desktop) await moon.click()
      else await details.getByRole('button', { name: 'Fechar' }).click()
      await expect(details).toBeHidden()
      if (!desktop) await expect(moon).toBeFocused()
      expect(await sideScroll(page), 'sem rolagem lateral').toBeLessThanOrEqual(0)
    })

    test('82%: a lua com o rótulo e o detalhe "Perto do limite."', async ({ page }, testInfo) => {
      const { firstName } = loadAccount()
      await mockMoon(page, () => moonOf('warning', 82))
      await openHome(page, firstName)
      const moon = moonButton(page, 'warning')
      await expect(moon).toBeVisible()
      // O rótulo à vista é o começo do nome do botão.
      await expect(moon).toHaveText('82%')
      await expect(moon).toHaveAccessibleName('82% do mês usado, perto do limite')
      // A caixa continua normal.
      await expect(promptBox(page)).toBeEditable()
      await moon.click()
      const details = moonDetails(page)
      await expect(details).toBeVisible()
      await expect(details).toContainText('82%')
      await expect(details).toContainText('Perto do limite.')
      await expect(details).toContainText('Renova em 1º de dezembro.')
      await expect(details).toContainText('Se encher antes, eu sigo no modo econômico.')
      await expect(details.getByRole('meter').first()).toHaveAttribute('aria-valuenow', '82')
      await expect(details.getByRole('link', { name: 'Ver planos' })).toBeVisible()
      await shoot(page, `82-detalhe-${size.width}`)
      await audit(page, testInfo, { state: `lua: detalhe aberto em 82% (${size.width})`, viewport: size.name })
      await page.keyboard.press('Escape')
      await expect(details).toBeHidden()
      await expect(moon).toBeFocused()
      expect(await sideScroll(page), 'sem rolagem lateral').toBeLessThanOrEqual(0)
    })

    test('modo econômico: a lua cheia com "Modo econômico" e a caixa continua aceitando pedidos', async ({ page }, testInfo) => {
      const { firstName } = loadAccount()
      await mockMoon(page, () => moonOf('economy', 100))
      await openHome(page, firstName)
      const moon = moonButton(page, 'economy')
      await expect(moon).toBeVisible()
      await expect(moon).toHaveAccessibleName('Modo econômico: o uso do mês encheu')
      await expect(moon.getByText('Modo econômico', { exact: true })).toBeVisible()
      await expect(promptBox(page)).toBeEditable()
      await moon.click()
      const details = moonDetails(page)
      await expect(details).toBeVisible()
      await expect(details).toContainText('100%')
      await expect(details).toContainText('mês cheio')
      await expect(details).toContainText('Modo econômico até 1º de dezembro.')
      await expect(details).toContainText('Sigo respondendo, de um jeito mais simples.')
      await expect(details).toContainText('Reserva do modo econômico')
      await expect(details.getByRole('meter').first()).toHaveAttribute('aria-valuenow', '100')
      await expect(details.getByRole('link', { name: 'Ver planos' })).toBeVisible()
      await shoot(page, `economico-detalhe-${size.width}`)
      await audit(page, testInfo, { state: `lua: detalhe aberto no modo economico (${size.width})`, viewport: size.name })
      await page.keyboard.press('Escape')
      await expect(details).toBeHidden()
      expect(await sideScroll(page), 'sem rolagem lateral').toBeLessThanOrEqual(0)
    })

    test('pausado: o aviso com a data de volta no lugar do campo, "Volta dia 1º" na lua e o enviar desligado', async ({ page }, testInfo) => {
      const { firstName } = loadAccount()
      await mockMoon(page, () => moonOf('paused', 100))
      await openHome(page, firstName)
      const moon = moonButton(page, 'paused')
      await expect(moon).toBeVisible()
      await expect(moon).toHaveAccessibleName('Volta dia 1º: o uso do mês encheu')
      await expect(moon).toHaveText('Volta dia 1º')
      // No lugar do campo, o aviso (texto normal, com o caminho para os planos); não há onde escrever nem o que enviar.
      const composer = page.locator('main [data-composer]')
      const notice = composer.getByTestId('composer-paused')
      await expect(notice).toContainText('Seu mês encheu. Eu volto a responder aqui em 1º de dezembro. Seus lembretes e avisos continuam.')
      await expect(notice.getByRole('link', { name: 'Ver planos' })).toHaveAttribute('href', '/planos')
      await expect(promptBox(page)).toHaveCount(0)
      await expect(composer.getByRole('button', { name: 'Adicionar' })).toHaveCount(0)
      await expect(composer.getByRole('button', { name: 'Gravar áudio' })).toHaveCount(0)
      await expect(composer.getByRole('button', { name: 'Enviar' })).toBeDisabled()
      await shoot(page, `pausado-${size.width}`)
      await audit(page, testInfo, { state: `lua: caixa pausada (${size.width})`, viewport: size.name })
      await moon.click()
      const details = moonDetails(page)
      await expect(details).toBeVisible()
      await expect(details).toContainText('100%')
      await expect(details).toContainText('mês cheio')
      await expect(details).toContainText('1º de dezembro')
      await page.keyboard.press('Escape')
      await expect(details).toBeHidden()
      await expect(moon).toBeFocused()
      expect(await sideScroll(page), 'sem rolagem lateral').toBeLessThanOrEqual(0)
    })
  })
}

test.describe('a lua do mês (API simulada), telas estreitas', () => {
  test.use({ serviceWorkers: 'block' })

  test('nenhuma rolagem lateral de 320 a 414 px, em nenhum estado, e a lua sempre inteira dentro da caixa', async ({ page }) => {
    const { firstName } = loadAccount()
    let moon: Moon = moonOf('ok', 23)
    await mockMoon(page, () => moon)
    const states: [MoonState, number][] = [
      ['ok', 23],
      ['warning', 82],
      ['economy', 100],
      ['paused', 100],
    ]
    for (const width of [320, 360, 390, 414]) {
      await page.setViewportSize({ width, height: 780 })
      for (const [state, percent] of states) {
        moon = moonOf(state, percent)
        await openHome(page, firstName)
        const button = moonButton(page, state)
        await expect(button, `${state} em ${width} px`).toBeVisible()
        expect(await sideScroll(page), `${state} em ${width} px: sem rolagem lateral`).toBeLessThanOrEqual(0)
        // A lua (com o rótulo) cabe inteira dentro da caixa de mensagem.
        const inside = await button.evaluate((el) => {
          const box = el.closest('[data-composer]')?.getBoundingClientRect()
          const r = el.getBoundingClientRect()
          return box ? r.left >= box.left - 0.5 && r.right <= box.right + 0.5 : false
        })
        expect(inside, `${state} em ${width} px: a lua dentro da caixa`).toBe(true)
      }
    }
  })
})
