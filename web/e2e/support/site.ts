// O site de apresentação da Luvela em "/" (docs/MIRA_SITE.md; spec v2, seção 7.3): atalhos para a suíte e2e (projetos
// "site" e "a11y"). Os mesmos atalhos servem para o build do app (o site em "/" sem sessão) e para a vitrine (o build
// público, servido como arquivos: support/vitrine.ts).
import type { Locator, Page, TestInfo } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { A11Y_RAW_DIR } from './env.ts'
import { expect } from './fixtures.ts'
import { focusStopProbe, unfocusedSignatures } from './probes.ts'
import type { FocusStop } from './probes.ts'

/** O H1 do herói (o único da página): duas frases, duas linhas. */
export const SITE_H1 = 'Sua empresa em órbita. A Luvela no centro.'
const SITE_H1_NAME = /^Sua empresa em órbita\.\s*A Luvela no centro\.$/
/** O título da aba do site (os dois builds). */
export const SITE_TITLE = 'Luvela · a IA no centro da sua empresa'
/** As seções do `<main>`, na ordem da página (spec v2, D12). */
export const SECTION_IDS = ['inicio', 'acao', 'orbita', 'tudo', 'cerebro', 'confianca', 'planos', 'perguntas', 'comecar'] as const
/** Os links da navegação (e do rodapé) e a seção de cada um. */
export const NAV_ANCHORS = [
  ['Em ação', 'acao'],
  ['O que ela faz', 'tudo'],
  ['Planos', 'planos'],
  ['Perguntas', 'perguntas'],
] as const

export type SceneId = 'horario' | 'pix' | 'nota' | 'lembrete' | 'sumiu'
/** As cinco situações de "A Luvela em ação" (spec v2, 3.1): o botão do seletor, a pergunta do cartão e o botão do ok. */
export const SCENES: readonly { id: SceneId; pick: string; question: string; accept: 'Marcar' | 'Enviar'; other: 'Cliente' | 'Fornecedor' }[] = [
  { id: 'horario', pick: 'Cliente pede horário', question: 'Marcar este horário?', accept: 'Marcar', other: 'Cliente' },
  { id: 'pix', pick: 'Cobrança no Pix', question: 'Enviar esta cobrança?', accept: 'Enviar', other: 'Cliente' },
  { id: 'nota', pick: 'Chegou uma nota fiscal', question: 'Marcar esta conta a pagar?', accept: 'Marcar', other: 'Fornecedor' },
  { id: 'lembrete', pick: 'Lembrete do dia', question: 'Enviar os lembretes?', accept: 'Enviar', other: 'Cliente' },
  { id: 'sumiu', pick: 'Cliente sumiu', question: 'Enviar esta mensagem?', accept: 'Enviar', other: 'Cliente' },
]

export const siteHeading = (page: Page): Locator => page.getByRole('heading', { level: 1, name: SITE_H1_NAME })
/** A navegação em pílulas (o `<nav>` "Principal" dentro do cabeçalho fixo). */
export const siteNav = (page: Page): Locator => page.getByRole('navigation', { name: 'Principal' })
export const hero = (page: Page): Locator => page.locator('#inicio')
/** O palco do herói (os ganchos `data-engine`, `data-phase`, `data-started-at`, `data-done-at`). */
export const heroStage = (page: Page): Locator => page.locator('[data-enhance~="hero"]')
/** Os cartões em órbita que esta largura mostra (os que a largura não usa ficam com `display: none`). */
export const heroCards = (page: Page): Locator => heroStage(page).locator('[data-hero-card]:visible')
/** O palco de "A Luvela em ação" (`data-scene`, `data-state`, `data-acao-front`). */
export const acaoStage = (page: Page): Locator => page.locator('[data-acao-stage]')
/** Um dos dois celulares do palco: o de quem fala com a empresa ou o do dono. */
export const phone = (page: Page, who: 'cliente' | 'dono'): Locator => acaoStage(page).locator(`[data-phone="${who}"]`)
/** O seletor de situações. */
export const scenePicker = (page: Page): Locator => page.getByRole('group', { name: 'Situações' })
/** O nome curto de cada situação no celular (abaixo de 768 px); o nome acessível continua o inteiro. */
export const SHORT_PICKS = ['Horário', 'Pix', 'Nota fiscal', 'Lembrete', 'Cliente sumiu'] as const
/** As onze pílulas de "Na órbita da sua empresa", na ordem da lista (e da entrada). */
export const ORBIT_NAMES = ['WhatsApp', 'Agenda', 'Pix', 'Notas fiscais', 'Contas a pagar', 'Lembretes', 'Avisos', 'Áudios', 'Seu site', 'Google', 'Instagram'] as const
/** As seis tarefas de "Tudo o que ela faz" (o título é o nome acessível do planeta de cada uma; o curto, o rótulo dele). */
export const TASKS = [
  { title: 'Atende seus clientes', short: 'Atende' },
  { title: 'Organiza a agenda', short: 'Agenda' },
  { title: 'Cobra no Pix', short: 'Pix' },
  { title: 'Lê as notas fiscais', short: 'Notas' },
  { title: 'Lembra e avisa', short: 'Lembra' },
  { title: 'Cuida da sua vitrine', short: 'Vitrine' },
] as const
/** O palco de "Na órbita da sua empresa" (os estados `data-orbit`, `data-orbit-off`, `data-orbit-paused`). */
export const orbitStage = (page: Page): Locator => page.locator('#orbita [data-orbit-stage]')
/** A vitrine de "Tudo o que ela faz" (os estados `data-auto`, `data-drag`, `data-fade`). */
export const showcase = (page: Page): Locator => page.locator('#tudo [data-enhance="vitrine"]')
/** A lista da vitrine: seis `<li>`, a do centro com `data-current`. */
export const showcaseTrack = (page: Page): Locator => showcase(page).locator('[data-vitrine-track]')
/** O índice (0 a 5) da tarefa no centro da vitrine (-1 se nenhuma, ou mais de uma, está marcada). */
export const currentTask = (page: Page): Promise<number> =>
  showcaseTrack(page).evaluate((track) => {
    const slides = Array.from(track.querySelectorAll(':scope > li'))
    const marked = slides.flatMap((li, i) => (li.hasAttribute('data-current') ? [i] : []))
    return marked.length === 1 ? marked[0] : -1
  })

/** As três luzes quentes da página (herói, Cérebro, Começar). */
export const lights = (page: Page): Locator => page.locator('[data-light]')
/** Começar: a caixa do primeiro pedido (só no build do app). */
export const chatSection = (page: Page): Locator => page.locator('#comecar')
export const chatBox = (page: Page): Locator => chatSection(page).getByRole('textbox', { name: 'O que você precisa?' })

/**
 * Abre o site e espera o H1 (o LCP, que nunca começa escondido) e as fontes. `origin`: vazio para o build do app (o
 * `baseURL` da suíte, sem sessão); o endereço do servidor de arquivos para a vitrine.
 */
export async function openSite(page: Page, origin = ''): Promise<void> {
  await page.goto(`${origin}/`)
  await expect(siteHeading(page)).toBeVisible()
  await expect(page).toHaveTitle(SITE_TITLE)
  await page.evaluate(() => document.fonts.ready.then(() => undefined))
}

/** Espera a história do herói terminar (ou a versão parada, que já nasce pronta e não tem `data-phase`). */
export async function heroSettled(page: Page): Promise<void> {
  await expect(heroStage(page)).toHaveAttribute('data-phase', 'done', { timeout: 25_000 })
}

/** Escolhe uma situação pelo botão do seletor. */
export async function pickScene(page: Page, id: SceneId): Promise<void> {
  const scene = SCENES.find((s) => s.id === id)
  if (!scene) throw new Error(`situação desconhecida: ${id}`)
  await scenePicker(page).getByRole('button', { name: scene.pick, exact: true }).click()
}

// ---------- contadores que rodam dentro da página ----------

export interface SiteCounters {
  /** Quantas vezes a página chamou `requestAnimationFrame` até agora. */
  raf: number
  /** Cada `localStorage.setItem` / `sessionStorage.setItem`. */
  storage: string[]
  /** Cada escrita em `document.cookie`. */
  cookies: string[]
  /** Cada violação da Content-Security-Policy. */
  csp: string[]
}

/**
 * Antes de qualquer script da página: conta as chamadas de `requestAnimationFrame` e anota cada escrita no
 * armazenamento, cada cookie e cada violação da CSP. (As esperas do Playwright rodam num mundo isolado e não passam por
 * estes contadores; só `page.waitForFunction` com a sondagem padrão passaria, e os testes que leem `raf` não a usam.)
 */
export async function countInPage(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const q = { raf: 0, storage: [] as string[], cookies: [] as string[], csp: [] as string[] }
    ;(window as unknown as { __site: typeof q }).__site = q
    const raf = window.requestAnimationFrame.bind(window)
    window.requestAnimationFrame = (callback) => {
      q.raf += 1
      return raf(callback)
    }
    try {
      const setItem = Storage.prototype.setItem
      Storage.prototype.setItem = function (key: string, value: string) {
        q.storage.push(`${this === window.localStorage ? 'local' : 'session'}:${key}`)
        return setItem.call(this, key, value)
      }
    } catch {
      q.storage.push('não deu para vigiar o armazenamento')
    }
    try {
      const cookie = Object.getOwnPropertyDescriptor(Document.prototype, 'cookie')
      if (cookie?.get && cookie.set) {
        const { get, set } = cookie
        Object.defineProperty(Document.prototype, 'cookie', {
          configurable: true,
          get() {
            return get.call(this) as string
          },
          set(value: string) {
            q.cookies.push(String(value))
            set.call(this, value)
          },
        })
      }
    } catch {
      q.cookies.push('não deu para vigiar os cookies')
    }
    document.addEventListener('securitypolicyviolation', (event) => q.csp.push(`${event.effectiveDirective} ${String(event.blockedURI).slice(0, 80)}`))
  })
}

export const readCounters = (page: Page): Promise<SiteCounters> =>
  page.evaluate(() => {
    const q = (window as unknown as { __site: SiteCounters }).__site
    return { raf: q.raf, storage: [...q.storage], cookies: [...q.cookies], csp: [...q.csp] }
  })

export interface RequestWatch {
  /** Todos os pedidos (endereço inteiro). */
  all: string[]
  /** Pedidos para fora da origem da página (nunca deve haver). */
  foreign: string[]
  /** Respostas 4xx/5xx e pedidos que falharam (um pedido cancelado por navegação não conta). */
  failed: string[]
  /** Pedidos de folha de estilo (o CSS do site vai embutido no HTML: nunca deve haver). */
  css: string[]
  /** Respostas com `Set-Cookie`. */
  setCookie: string[]
}

/** Vigia a rede da página: o que saiu da origem, o que falhou, folhas de estilo pedidas e cookies recebidos. */
export function watchRequests(page: Page, origin: string): RequestWatch {
  const watch: RequestWatch = { all: [], foreign: [], failed: [], css: [], setCookie: [] }
  page.on('request', (request) => {
    const url = request.url()
    watch.all.push(url)
    if (url.startsWith('data:') || url.startsWith('blob:')) return
    if (!url.startsWith(`${origin}/`)) watch.foreign.push(url)
    if (request.resourceType() === 'stylesheet' || new URL(url).pathname.endsWith('.css')) watch.css.push(url)
  })
  page.on('response', (response) => {
    if (response.status() >= 400) watch.failed.push(`${response.status()} ${response.request().method()} ${response.url()}`)
    void response
      .allHeaders()
      .then((headers) => {
        if (headers['set-cookie']) watch.setCookie.push(response.url())
      })
      .catch(() => undefined)
  })
  page.on('requestfailed', (request) => {
    // Navegar para o app no meio de um carregamento cancela pedidos do site: isso não é falha.
    if (!/ERR_ABORTED/.test(request.failure()?.errorText ?? '')) watch.failed.push(`falhou ${request.url()} ${request.failure()?.errorText}`)
  })
  return watch
}

// ---------- rolagem ----------

/**
 * Rola a página inteira, devagar, e volta ao topo. As seções abaixo da dobra só se desenham perto da tela
 * (`content-visibility: auto`), a ilha de "A Luvela em ação" hidrata quando cruza a tela e os realces ligam perto da
 * tela: depois disto, a página está inteira, como a pessoa vê rolando.
 */
export async function scrollThrough(page: Page, options: { step?: number; pauseMs?: number; backToTop?: boolean } = {}): Promise<void> {
  const step = options.step ?? 0.8
  const pause = options.pauseMs ?? 250
  for (let guard = 0; guard < 80; guard++) {
    const done = await page.evaluate(async (fraction) => {
      const before = window.scrollY
      window.scrollBy({ top: Math.round(window.innerHeight * fraction), behavior: 'instant' })
      // Espera a página desenhar um quadro na posição nova (até 1 s). Logo depois de abrir, o navegador pode passar
      // meio segundo sem desenhar: sem esta espera, dois passos seguidos pulavam a ilha sem o IntersectionObserver
      // dela ver a ilha na tela, e ela nunca hidratava (uma pessoa rolando sempre passa por quadros desenhados).
      await new Promise<void>((resolve) => {
        const timer = setTimeout(resolve, 1_000)
        requestAnimationFrame(() =>
          requestAnimationFrame(() => {
            clearTimeout(timer)
            resolve()
          }),
        )
      })
      return window.scrollY === before
    }, step)
    await page.waitForTimeout(pause)
    if (done) break
  }
  // A ilha (React) já hidratou, sem diferença entre o servidor e o navegador.
  await expect(page.locator('[data-island][data-hydrated="true"]')).toHaveCount(await page.locator('[data-island]').count(), { timeout: 15_000 })
  await expect(page.locator('[data-hydration-error]')).toHaveCount(0)
  if (options.backToTop ?? true) {
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }))
    await page.waitForTimeout(pause)
  }
}

/**
 * Rola (sem animação) até o topo de `selector` ficar a `at` da altura da janela (0 = no alto, 1 = no fim). Repete
 * algumas vezes: as seções acima só ganham a altura de verdade quando chegam perto da tela, e o alvo anda.
 */
export async function scrollTopTo(page: Page, selector: string, at: number): Promise<void> {
  for (let i = 0; i < 8; i++) {
    const off = await page.evaluate(
      ([sel, fraction]) => {
        const el = document.querySelector(sel as string)
        if (!el) return null
        const delta = el.getBoundingClientRect().top - window.innerHeight * (fraction as number)
        const before = window.scrollY
        window.scrollBy({ top: delta, behavior: 'instant' })
        // Parou (no lugar, ou a página acabou): o que faltou.
        return Math.abs(window.scrollY - before) < 1 ? 0 : Math.abs(delta)
      },
      [selector, at] as const,
    )
    if (off === null) throw new Error(`nada na página casa com ${selector}`)
    await page.waitForTimeout(120)
    if (off < 3) return
  }
}

/** Espera a rolagem parar: a mesma posição por `stableMs`. Devolve a posição. */
export async function scrollQuiet(page: Page, stableMs = 250, maxMs = 8_000): Promise<number> {
  const started = Date.now()
  let last = Number.NaN
  let since = Date.now()
  while (Date.now() - started < maxMs) {
    const y = await page.evaluate(() => window.scrollY)
    if (y !== last) {
      last = y
      since = Date.now()
    } else if (Date.now() - since >= stableMs) return y
    await page.waitForTimeout(40)
  }
  return last
}

/**
 * Onde o destino de uma âncora está e onde deveria estar: `scroll-padding-top` da página mais o `scroll-margin-top` do
 * alvo (é o CSS que diz; enhance/anchors.ts confere o mesmo). `delta` = quanto falta, em px.
 */
export const anchorLanding = (page: Page, id: string) =>
  page.evaluate((target) => {
    const el = document.getElementById(target)
    if (!el) return null
    const px = (value: string) => Number.parseFloat(value) || 0
    const landing = px(getComputedStyle(document.documentElement).scrollPaddingTop) + px(getComputedStyle(el).scrollMarginTop)
    const top = el.getBoundingClientRect().top
    const heading = document.getElementById(`${target}-titulo`)?.getBoundingClientRect()
    const header = document.querySelector('body > header')?.getBoundingClientRect()
    return {
      top,
      landing,
      delta: Math.round((top - landing) * 10) / 10,
      headingTop: heading ? heading.top : null,
      headingBottom: heading ? heading.bottom : null,
      headerBottom: header ? header.bottom : 0,
      viewport: window.innerHeight,
    }
  }, id)

// ---------- A Luvela em ação ----------

export interface StageChange {
  state: string
  scene: string
  /** `performance.now()` da página quando o palco mudou. */
  at: number
}

/** Começa a anotar cada troca de `data-state` e `data-scene` do palco, com a hora (o palco já está no HTML do servidor). */
export async function recordStage(page: Page): Promise<void> {
  await page.evaluate(() => {
    const stage = document.querySelector<HTMLElement>('[data-acao-stage]')
    if (!stage) throw new Error('sem [data-acao-stage] na página')
    const log: { state: string; scene: string; at: number }[] = []
    ;(window as unknown as { __stage: typeof log }).__stage = log
    const note = () => {
      const state = stage.dataset.state ?? ''
      const scene = stage.dataset.scene ?? ''
      const last = log[log.length - 1]
      if (!last || last.state !== state || last.scene !== scene) log.push({ state, scene, at: performance.now() })
    }
    note()
    new MutationObserver(note).observe(stage, { attributes: true, attributeFilter: ['data-state', 'data-scene'] })
  })
}

export const stageChanges = (page: Page): Promise<StageChange[]> => page.evaluate(() => (window as unknown as { __stage?: StageChange[] }).__stage ?? [])

/** Quanto durou a última entrada de `scene` (de `playing` até `waiting`), em ms; `null` se ainda não chegou lá. */
export async function leadInMs(page: Page, scene: SceneId): Promise<number | null> {
  const log = await stageChanges(page)
  const waiting = log.findLastIndex((entry) => entry.scene === scene && entry.state === 'waiting')
  if (waiting < 0) return null
  const playing = log.slice(0, waiting).findLastIndex((entry) => entry.scene === scene && entry.state === 'playing')
  return playing < 0 ? null : log[waiting].at - log[playing].at
}

/**
 * Rola até o pé da conversa do dono (onde o cartão aparece) ficar bem dentro da janela: é o que faz a primeira cena
 * tocar sozinha (sections/acao/useScenePlayer.ts: o pé à vista com 80 px de folga). A ilha hidrata no caminho.
 */
export async function scrollToStage(page: Page): Promise<void> {
  for (let i = 0; i < 6; i++) {
    const moved = await page.evaluate(() => {
      const foot = document.querySelector('[data-phone="dono"] [data-acao-foot]')
      if (!foot) throw new Error('sem o pé da conversa do dono')
      const before = window.scrollY
      window.scrollBy({ top: foot.getBoundingClientRect().bottom - (window.innerHeight - 170), behavior: 'instant' })
      return Math.abs(window.scrollY - before)
    })
    await page.waitForTimeout(150)
    if (moved < 3) break
  }
  await expect(page.locator('[data-island="acao"]')).toHaveAttribute('data-hydrated', 'true', { timeout: 15_000 })
  await expect(page.locator('[data-hydration-error]')).toHaveCount(0)
}

/** Cada mensagem (`[data-msg]`) que passa da caixa da conversa do seu celular (px a mais, por lado). */
export const messagesOutsideScreens = (page: Page): Promise<string[]> =>
  page.evaluate(() => {
    const out: string[] = []
    for (const thread of Array.from(document.querySelectorAll('[data-acao-stage] [data-acao-thread]'))) {
      const box = thread.getBoundingClientRect()
      for (const item of Array.from(thread.querySelectorAll('[data-msg]'))) {
        const r = item.getBoundingClientRect()
        const over = Math.max(box.top - r.top, r.bottom - box.bottom, box.left - r.left, r.right - box.right)
        if (r.width === 0 || r.height === 0) out.push(`${item.getAttribute('data-msg')}: sem tamanho`)
        else if (over > 1) out.push(`${item.getAttribute('data-msg')}: ${Math.round(over)} px para fora do celular "${thread.getAttribute('data-acao-thread')}"`)
      }
    }
    return out
  })

// ---------- o que ainda se mexe ----------

/**
 * As animações e transições que ainda rodam (nome e alvo). `longOnly`: só as de mais de 10 ms ou sem fim (com "menos
 * movimento" o CSS encurta todas para 0,01 ms; uma dessas pega no meio não é movimento).
 */
export const runningAnimations = (page: Page, longOnly = false): Promise<string[]> =>
  page.evaluate((onlyLong) => {
    const describe = (node: Element | null | undefined) => {
      if (!node) return '?'
      const section = node.closest('section, footer, header')
      const cls = typeof node.className === 'string' ? node.className.split(/\s+/).filter(Boolean).slice(0, 3).join('.') : ''
      return `${node.tagName.toLowerCase()}${cls ? `.${cls}` : ''}${section ? ` <${section.id || section.tagName.toLowerCase()}>` : ''}`
    }
    return document
      .getAnimations()
      .filter((a) => {
        if (a.playState !== 'running') return false
        if (!onlyLong) return true
        const timing = a.effect?.getComputedTiming()
        const duration = typeof timing?.duration === 'number' ? timing.duration : 0
        return duration > 10 || timing?.iterations === Infinity
      })
      .map((a) => `${(a as CSSAnimation).animationName ?? (a as CSSTransition).transitionProperty ?? a.constructor.name} em ${describe((a.effect as KeyframeEffect | null)?.target)}`)
  }, longOnly)

/**
 * Espera a página parar e devolve o que ainda roda. Uma transição que começou dentro de uma seção fora da tela fica
 * parada no meio até a seção se desenhar de novo (`content-visibility`): por isso, o alvo de cada animação que sobrou é
 * trazido para a tela e ganha tempo para terminar. O que continuar rodando depois disso é movimento de verdade (um laço).
 */
export async function animationsLeft(page: Page, longOnly = false): Promise<string[]> {
  let left = await runningAnimations(page, longOnly)
  for (let round = 0; round < 4 && left.length; round++) {
    await page.evaluate(() => {
      const target = (document.getAnimations().find((a) => a.playState === 'running')?.effect as KeyframeEffect | null)?.target
      target?.scrollIntoView({ block: 'center', behavior: 'instant' })
    })
    await page.waitForTimeout(1_500)
    left = await runningAnimations(page, longOnly)
  }
  return left
}

/** As animações de CSS dentro de `selector` (nome, estado e o `<li>` da órbita a que pertencem, quando há). */
export const animationsIn = (page: Page, selector: string): Promise<{ name: string; state: string; item: number; delay: number }[]> =>
  page.evaluate((sel) => {
    const scope = document.querySelector(sel)
    if (!scope) return []
    return document.getAnimations().flatMap((a) => {
      const target = (a.effect as KeyframeEffect | null)?.target
      if (!target || !scope.contains(target)) return []
      const li = target.closest('li')
      const item = li?.parentElement ? Array.from(li.parentElement.children).indexOf(li) : -1
      const delay = Number(a.effect?.getTiming().delay ?? 0)
      return [{ name: (a as CSSAnimation).animationName ?? (a as CSSTransition).transitionProperty ?? a.constructor.name, state: a.playState, item, delay }]
    })
  }, selector)

/** O centro de cada pílula da órbita (na ordem da lista), em px da janela. */
export const orbitPillCenters = (page: Page): Promise<{ x: number; y: number }[]> =>
  orbitStage(page)
    .locator('[data-orbit-pills] .lv-pill')
    .evaluateAll((pills) =>
      pills.map((pill) => {
        const r = pill.getBoundingClientRect()
        return { x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2) }
      }),
    )

/**
 * O que sai da área útil da janela: acima do pé das pílulas fixas do topo (`body > header`), abaixo do fim da janela
 * ou para os lados. Cada seletor pode casar mais de um elemento (todos contam); um seletor que não casa nada também é
 * um problema.
 */
export const outsideWindow = (page: Page, selectors: readonly string[]): Promise<string[]> =>
  page.evaluate((list) => {
    const header = document.querySelector('body > header')?.getBoundingClientRect()
    const top = header ? header.bottom : 0
    const bottom = window.innerHeight
    const right = document.documentElement.clientWidth
    const problems: string[] = []
    for (const sel of list) {
      const els = Array.from(document.querySelectorAll(sel))
      if (!els.length) problems.push(`${sel}: nada na página`)
      els.forEach((el, i) => {
        const r = el.getBoundingClientRect()
        const where = `${sel}${els.length > 1 ? ` #${i + 1}` : ''}`
        if (r.width === 0 || r.height === 0) problems.push(`${where}: sem tamanho`)
        if (r.top < top - 1) problems.push(`${where}: ${Math.round(top - r.top)} px acima da área útil (sob as pílulas do topo ou fora da janela)`)
        if (r.bottom > bottom + 1) problems.push(`${where}: ${Math.round(r.bottom - bottom)} px abaixo da janela`)
        if (r.left < -1 || r.right > right + 1) problems.push(`${where}: para fora dos lados da janela`)
      })
    }
    return problems
  }, selectors)

/** Quantas linhas os botões de um grupo ocupam (pelo topo de cada um, arredondado). */
export const rowsOf = (group: Locator): Promise<number> =>
  group.getByRole('button').evaluateAll((buttons) => {
    const tops = buttons.map((b) => b.getBoundingClientRect().top).sort((a, b) => a - b)
    return tops.filter((top, i) => i === 0 || top - tops[i - 1] > 4).length
  })

// ---------- o texto da página ----------

/** O que a página nunca diz (spec v2, 7.1 item 3). "Abre em breve" é conferido à parte, pela contagem. */
const FORBIDDEN_COPY: readonly [string, RegExp][] = [
  ['"em teste"', /em teste/i],
  ['"exemplo"', /exemplo/i],
  ['"simulação"', /simula[çc][ãa]o/i],
  ['"demonstração"', /demonstra[çc][ãa]o/i],
  ['o nome antigo "Mira"', /(?<![\p{L}\p{N}])Mira(?![\p{L}\p{N}])/u],
  ['o nome antigo "Íris"', /(?<![\p{L}\p{N}])Íris(?![\p{L}\p{N}])/u],
  ['"pedidos à"', /pedidos à/i],
  ['"atendimentos por mês"', /atendimentos por mês/i],
  ['"empresas que usam"', /empresas que usam/i],
  ['uma porcentagem', /\d\s?%/],
]

/**
 * As regras de texto sobre a página inteira: o que se lê (`innerText`) e o que só o leitor de tela recebe (o texto do
 * cabeçalho, do `<main>` e do rodapé). `statusCount`: quantas vezes "Abre em breve" pode aparecer (0 no build do app,
 * 2 na vitrine); qualquer outro "em breve" reprova.
 */
export async function copyProblems(page: Page, statusCount: number): Promise<string[]> {
  const { seen, all } = await page.evaluate(() => ({
    seen: document.body.innerText,
    all: Array.from(document.querySelectorAll('body > header, body > main, body > footer'))
      .map((el) => el.textContent ?? '')
      .join('\n'),
  }))
  const problems: string[] = []
  for (const [where, text] of [
    ['no texto à vista', seen],
    ['no texto da página', all],
  ] as const) {
    for (const [what, pattern] of FORBIDDEN_COPY) {
      const found = pattern.exec(text)
      if (found) problems.push(`${what} ${where}: "…${text.slice(Math.max(0, found.index - 30), found.index + 40).replace(/\s+/g, ' ')}…"`)
    }
  }
  const status = seen.match(/Abre em breve/g)?.length ?? 0
  const soon = seen.match(/em breve/gi)?.length ?? 0
  if (status !== statusCount) problems.push(`"Abre em breve" aparece ${status} vez(es); o esperado é ${statusCount}`)
  if (soon !== status) problems.push(`"em breve" aparece ${soon - status} vez(es) fora de "Abre em breve"`)
  return problems
}

/**
 * Poeira de dados (spec v2, 7.1 item 9) com a página parada: cada rótulo `[data-decode]` tem o texto final (o do HTML
 * do servidor) e nenhum `<span>` de sobra; nenhum texto feito só de 0s e 1s ficou na página fora do herói (e, no
 * herói, só escondido do leitor de tela). `origin`: de onde buscar o HTML do servidor para comparar.
 */
export async function dustProblems(page: Page, origin = ''): Promise<string[]> {
  const html = await (await page.request.get(`${origin}/`)).text()
  return page.evaluate((source) => {
    const problems: string[] = []
    const served = Array.from(new DOMParser().parseFromString(source, 'text/html').querySelectorAll('[data-decode]')).map((el) => el.textContent ?? '')
    const live = Array.from(document.querySelectorAll('[data-decode]'))
    if (live.length !== served.length) problems.push(`[data-decode]: ${live.length} na página, ${served.length} no HTML do servidor`)
    live.forEach((el, index) => {
      if (el.children.length) problems.push(`[data-decode] "${served[index]}": sobrou um elemento dentro do rótulo`)
      if ((el.textContent ?? '') !== served[index]) problems.push(`[data-decode]: "${el.textContent}" em vez de "${served[index]}"`)
    })
    for (const text of Array.from(document.querySelectorAll('[data-fact-text]'))) {
      if (text.children.length) problems.push(`Cérebro: sobrou um elemento dentro de "${text.textContent}"`)
    }
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const text = (node.textContent ?? '').replace(/\s+/g, '')
      // Três ou mais dígitos binários seguidos e mais nada: poeira ("01" sozinho é o número do primeiro azulejo).
      if (!/^[01]{3,}$/.test(text)) continue
      const parent = node.parentElement
      if (!parent || parent.closest('script, style, noscript')) continue
      if (!parent.closest('#inicio')) problems.push(`dígitos soltos fora do herói: "${text.slice(0, 24)}" em <${parent.tagName.toLowerCase()}>`)
      else if (!parent.closest('[aria-hidden="true"]')) problems.push(`dígitos do herói à vista do leitor de tela: "${text.slice(0, 24)}"`)
    }
    return problems
  }, html)
}

/**
 * Todo texto desenhado na página com menos de 12 px (spec v2, 7.1 item 8), incluindo o que está dentro dos celulares e
 * dos objetos. Texto só para o leitor de tela (recortado a 1 px) e o que está com `display: none` não contam.
 */
export const smallText = (page: Page, min = 12): Promise<string[]> =>
  page.evaluate((limit) => {
    const found = new Map<string, number>()
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const text = (node.textContent ?? '').replace(/\s+/g, ' ').trim()
      const parent = node.parentElement
      if (!text || !parent || parent.closest('script, style, noscript, title, [hidden]')) continue
      const style = getComputedStyle(parent)
      const box = parent.getBoundingClientRect()
      // Fora do desenho, ou recortado para sobrar só para o leitor de tela.
      if (box.width <= 1 || box.height <= 1 || style.display === 'none') continue
      if (parent.closest('.sr-only')) continue
      const size = Number.parseFloat(style.fontSize)
      if (size < limit - 0.01) found.set(`${size}px "${text.slice(0, 40)}" em <${parent.closest('section, footer, header')?.id || parent.tagName.toLowerCase()}>`, size)
    }
    return [...found.keys()]
  }, min)

// ---------- o passeio de Tab ----------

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

/** O elemento focado não aparece: fora da janela, ou cortado por um ancestral. Roda na página (autocontida). */
function focusOffscreen(): boolean {
  const el = document.activeElement
  if (!el || el === document.body) return false
  const r = el.getBoundingClientRect()
  let left = Math.max(r.left, 0)
  let top = Math.max(r.top, 0)
  let right = Math.min(r.right, document.documentElement.clientWidth)
  let bottom = Math.min(r.bottom, window.innerHeight)
  for (let p = el.parentElement; p; p = p.parentElement) {
    const s = getComputedStyle(p)
    if (s.overflowX === 'visible' && s.overflowY === 'visible') continue
    const pr = p.getBoundingClientRect()
    left = Math.max(left, pr.left)
    top = Math.max(top, pr.top)
    right = Math.min(right, pr.right)
    bottom = Math.min(bottom, pr.bottom)
  }
  return right - left <= 0.5 || bottom - top <= 0.5
}

/**
 * Desenha a página inteira de verdade, sem rolar: a classe que a própria página põe antes de um pulo de âncora
 * (enhance/anchors.ts) faz as seções abaixo da dobra deixarem de ocupar uma altura estimada. O axe precisa disso para
 * medir contraste: dentro de uma seção ainda não desenhada, as posições são estimadas e ele acaba lendo o fundo de
 * outra seção (o painel noite da Confiança por trás de um rótulo de Perguntas, por exemplo).
 */
export async function drawWholePage(page: Page): Promise<void> {
  await page.evaluate(() => document.documentElement.classList.add('cv-full'))
  await page.waitForTimeout(200)
}

// Sem transições e sem rolagem suave durante a medida: o foco já chegou e parou quando a parada é lida.
const NO_MOTION = 'html { scroll-behavior: auto !important; } *, *::before, *::after { transition: none !important; animation: none !important; }'

/**
 * O passeio de Tab no site (spec v2, 7.2 item 16): o primeiro foco é o "Pular para o conteúdo"; depois, a cada parada,
 * o foco aparece (algum estilo do elemento ou de quem está em volta muda entre com e sem foco, como no passeio do app),
 * não some da tela, o contorno não é cortado e nada fica sob as pílulas fixas do topo. Grava o resultado com as
 * varreduras de acessibilidade (e2e/reports/a11y-raw/).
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
    if (stop.offscreen) {
      // O foco entrou numa seção que ainda não estava desenhada (`content-visibility`): ela se desenha no quadro
      // seguinte e a página se ajusta. O que conta é onde o foco está depois disso.
      await page.waitForTimeout(300)
      stop.offscreen = await page.evaluate(focusOffscreen)
    }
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
  const slug = `${meta.state}--${meta.viewport}`.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-zA-Z0-9]+/g, '-').toLowerCase()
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
