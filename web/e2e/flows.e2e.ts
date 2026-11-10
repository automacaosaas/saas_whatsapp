// Fluxos em modo demonstração (sem chave de IA). O cadastro (fluxo 1) é o projeto "setup" (auth.setup.ts). Em todos os
// testes daqui, erro no console, aviso do React (com E2E_REACT_DEV=1) ou resposta 5xx reprova (support/fixtures.ts).
import type { Page } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { loadAccount } from './support/account.ts'
import { chatLog, irisPanel, launcher, miraReplies, openBrain, openHome, promptBox, someThreadId } from './support/app.ts'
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
    await expect(miraReplies(page)).toHaveCount(2)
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
    const sheet = page.getByRole('dialog', { name: 'Ensinar a Mira' })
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

  test('Íris no Cérebro: mandar mensagem, fechar com Esc e o foco volta para a Íris', async ({ page }) => {
    await irisRoundTrip(page, 'complementary')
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
      start_url?: string
      scope?: string
      display?: string
      lang?: string
      theme_color?: string
      background_color?: string
      icons?: { src: string; sizes: string; type: string; purpose?: string }[]
    }
    expect(manifest.name).toBe('Mira')
    expect(manifest.short_name).toBe('Mira')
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
    await expect(page.getByRole('heading', { level: 1, name: 'Oi! Eu sou a Mira.' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Entrar', pressed: true })).toBeVisible()
  })
})

test.describe('fluxos no celular', () => {
  test.use({ viewport: { width: 375, height: 812 } })

  test('Íris no Cérebro (tela cheia): mandar mensagem, Esc e o foco volta para a Íris', async ({ page }) => {
    await irisRoundTrip(page, 'dialog')
  })
})

/** Abre a Íris no Cérebro, manda uma mensagem, espera a resposta, fecha com Esc e confere o foco de volta na Íris. */
async function irisRoundTrip(page: Page, role: 'complementary' | 'dialog') {
  await openBrain(page)
  await expect(launcher(page)).toBeVisible()
  await launcher(page).click()
  const panel = page.getByRole(role, { name: 'Mira' })
  await expect(panel).toBeVisible()
  await expect(irisPanel(page)).toHaveCount(1)
  // O painel leva a tela junto (a etiqueta "No Cérebro"; o resumo da Mira também pode citar o Cérebro).
  await expect(panel.getByTitle('Eu levo em conta a tela em que você está')).toContainText('No Cérebro')
  const box = promptBox(panel)
  await box.click()
  await box.fill('O que você ainda não sabe da empresa?')
  await box.press('Enter')
  await expect(miraReplies(panel)).toHaveCount(1)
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
      { path: `/chat/${threadId}`, ready: (p) => expect(miraReplies(p).first()).toBeVisible() },
      {
        path: '/cerebro',
        ready: (p) => expect(p.getByRole('button', { name: 'Ensinar algo sobre Identidade' })).toBeVisible(),
        extra: async (p) => {
          await p.getByRole('button', { name: 'Ensinar algo sobre Identidade' }).click()
          await expect(p.getByRole('dialog', { name: 'Ensinar a Mira' })).toBeVisible()
          await p.keyboard.press('Escape')
          await expect(p.getByRole('dialog', { name: 'Ensinar a Mira' })).toBeHidden()
          await launcher(p).click()
          await expect(irisPanel(p)).toBeVisible()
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
