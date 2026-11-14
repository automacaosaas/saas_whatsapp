// O site de apresentação da Luvela (docs/MIRA_SITE.md; spec v2, seção 7.3). Projeto "site": erro no console, aviso do
// React ou resposta 5xx reprova (support/fixtures.ts, strictConsole). Dois alvos:
// - o build do app: o site em "/" sem sessão, servido pelo backend da suíte (com "Entrar" e "Criar conta grátis");
// - a vitrine: o build público (`vite build --mode vitrine`), servido como arquivos numa porta entre 8160 e 8199
//   (support/vitrine.ts), sem conta, sem caixa de texto e sem nada saindo da página.
// A acessibilidade e o layout do site nas três larguras ficam na matriz do projeto "a11y" (a11y.e2e.ts).
import type { Page } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { newAccount } from './support/account.ts'
import { chatLog, replies } from './support/app.ts'
import { BASE_URL, STORAGE_STATE } from './support/env.ts'
import { expect, test } from './support/fixtures.ts'
import {
  NAV_ANCHORS,
  ORBIT_NAMES,
  SCENES,
  SECTION_IDS,
  SHORT_PICKS,
  TASKS,
  acaoStage,
  anchorLanding,
  animationsIn,
  animationsLeft,
  chatBox,
  chatSection,
  copyProblems,
  countInPage,
  currentTask,
  dustProblems,
  hero,
  heroCards,
  heroSettled,
  heroStage,
  leadInMs,
  lights,
  messagesOutsideScreens,
  openSite,
  orbitPillCenters,
  orbitStage,
  outsideWindow,
  phone,
  pickScene,
  readCounters,
  recordStage,
  rowsOf,
  runningAnimations,
  scenePicker,
  scrollQuiet,
  scrollThrough,
  scrollToStage,
  scrollTopTo,
  showcase,
  showcaseTrack,
  siteHeading,
  smallText,
  siteNav,
  stageChanges,
  watchRequests,
} from './support/site.ts'
import type { RequestWatch } from './support/site.ts'
import { VITRINE_URL, openVitrine } from './support/vitrine.ts'
import type { Vitrine } from './support/vitrine.ts'

const HANDOFF_KEY = 'site:prompt'
const PROMPT = 'Me lembre de pagar a conta de luz dia 20 às 10h'
const NO_SESSION = { cookies: [], origins: [] }
/** A história do herói termina em até 3,7 s do começo (o prazo é 3,6 s de relógio de parede; spec v2, 7.2 item 11). */
const HERO_DEADLINE_MS = 3_700
/** A entrada de qualquer cena chega ao cartão em menos de 5 s (spec v2, 3.1). */
const LEAD_IN_LIMIT_MS = 5_000
/** O destino de uma âncora para a até 2 px do lugar que o CSS manda. */
const ANCHOR_TOLERANCE_PX = 2
/** As cinco informações do Cérebro da cena, como chegam do servidor (spec v2, 2.5). */
const FACTS = [
  'Atendemos de segunda a sexta, das 8h às 18h.',
  'Clareamento, implante e limpeza.',
  'Limpeza a partir de R$ 150.',
  'Aceitamos Pix e cartão em até 3x.',
  'Jeito de falar: leve e próximo.',
]

// ---------- o que os dois builds têm igual ----------

/** Cenário 4: rolando até o palco, a primeira cena toca sozinha até o cartão (menos de 5 s) e espera o visitante. */
async function firstSceneWaits(page: Page): Promise<void> {
  const stage = acaoStage(page)
  // O HTML do servidor é a conversa terminada.
  await expect(stage).toHaveAttribute('data-state', 'final')
  await expect(stage).toHaveAttribute('data-scene', 'horario')
  await recordStage(page)
  await scrollToStage(page)
  await expect(stage).toHaveAttribute('data-state', 'waiting', { timeout: 10_000 })
  await expect(stage).toHaveAttribute('data-scene', 'horario')
  const lead = await leadInMs(page, 'horario')
  expect(lead, 'a entrada tocou (de playing a waiting)').not.toBeNull()
  expect(lead ?? Infinity, 'a entrada chega ao cartão em menos de 5 s').toBeLessThan(LEAD_IN_LIMIT_MS)
  const owner = phone(page, 'dono')
  await expect(owner.getByText('Marcar este horário?')).toBeVisible()
  // Os dois botões do cartão são botões de verdade, e o nome diz o que fazem ali.
  await expect(owner.getByRole('button', { name: 'Marcar (confirmar na cena)' })).toBeVisible()
  await expect(owner.getByRole('button', { name: 'Agora não (recusar na cena)' })).toBeVisible()
  await expect(stage.getByRole('status')).toHaveText('Sua vez: toque em Marcar para confirmar.')
  // O foco não foi levado para o cartão quando ele apareceu.
  expect(await page.evaluate(() => document.activeElement?.hasAttribute('data-acao-confirm') ?? false)).toBe(false)
  // Sem o visitante, nada mais anda: 3 s depois, o mesmo estado e o mesmo texto.
  const before = await stage.evaluate((el) => [el.getAttribute('data-state'), el.getAttribute('data-scene'), (el as HTMLElement).innerText].join('|'))
  await page.waitForTimeout(3_000)
  const after = await stage.evaluate((el) => [el.getAttribute('data-state'), el.getAttribute('data-scene'), (el as HTMLElement).innerText].join('|'))
  expect(after).toBe(before)
}

/** Cenário 5: um toque em "Marcar" termina a cena (recibo no celular do dono, a resposta no do cliente, foco no recibo). */
async function oneTapFinishes(page: Page): Promise<void> {
  const stage = acaoStage(page)
  await expect(stage).toHaveAttribute('data-state', 'waiting')
  await stage.locator('[data-acao-confirm]').click()
  await expect(stage).toHaveAttribute('data-state', 'done', { timeout: 10_000 })
  const states = (await stageChanges(page)).map((entry) => entry.state)
  expect(states.slice(-2), 'depois do toque: resolving e então done').toEqual(['resolving', 'done'])
  const receipt = phone(page, 'dono').locator('[data-object="recibo"]')
  await expect(receipt).toHaveCount(1)
  await expect(receipt).toContainText('Horário marcado: Marina, sex., 14h')
  await expect(phone(page, 'dono').getByText('Marcar este horário?')).toHaveCount(0)
  await expect(phone(page, 'cliente')).toContainText('Prontinho, Marina!')
  await expect(stage.getByRole('status')).toHaveText('Pronto. Foi só um toque.')
  await expect(receipt).toBeFocused()
  expect(await messagesOutsideScreens(page)).toEqual([])
}

/** Cenário 6: ver de novo e "Agora não": sem o ok, ela não faz (nenhum recibo). */
async function withoutTheOkNothingHappens(page: Page): Promise<void> {
  const stage = acaoStage(page)
  const replay = stage.getByRole('button', { name: 'Ver a cena de novo' })
  await expect(replay).toBeVisible()
  await replay.click()
  await expect(stage).toHaveAttribute('data-state', 'playing')
  await expect(stage).toHaveAttribute('data-state', 'waiting', { timeout: 10_000 })
  expect((await leadInMs(page, 'horario')) ?? Infinity).toBeLessThan(LEAD_IN_LIMIT_MS)
  await stage.locator('[data-acao-decline]').click()
  await expect(stage).toHaveAttribute('data-state', 'declined', { timeout: 10_000 })
  await expect(stage.locator('[data-object="recibo"]')).toHaveCount(0)
  await expect(phone(page, 'dono')).toContainText('Combinado, não marquei.')
  await expect(phone(page, 'cliente')).toContainText('a equipe do Studio Bela já te responde por aqui.')
  await expect(stage.getByRole('status')).toHaveText('Sem o seu ok, ela não faz.')
  // O foco foi para a resposta dela (o cartão sumiu com os botões).
  await expect(phone(page, 'dono').locator('[data-acao-focus]')).toBeFocused()
  await expect(replay).toBeVisible()
}

/** Espera a história do herói e confere o prazo: de `data-started-at` a `data-done-at`. Devolve a duração (ms). */
async function heroStoryMs(page: Page): Promise<number> {
  const stage = heroStage(page)
  // O motor liga depois da primeira pintura: WebGL ou Canvas 2D (o celular usa o 2D).
  await expect(stage).toHaveAttribute('data-engine', /^(webgl|canvas2d)$/, { timeout: 20_000 })
  await heroSettled(page)
  const { started, done } = await stage.evaluate((el) => ({ started: Number((el as HTMLElement).dataset.startedAt), done: Number((el as HTMLElement).dataset.doneAt) }))
  expect(Number.isFinite(started) && Number.isFinite(done), 'o palco marca o começo e o fim da história').toBe(true)
  return done - started
}

/** Cada cartão do herói inteiro dentro da caixa do palco (o que a largura não mostra não conta). */
async function heroCardsOutside(page: Page): Promise<string[]> {
  return heroStage(page).evaluate((stage) => {
    const box = stage.getBoundingClientRect()
    return Array.from(stage.querySelectorAll<HTMLElement>('[data-hero-card]'))
      .filter((card) => getComputedStyle(card).display !== 'none')
      .flatMap((card) => {
        const r = card.getBoundingClientRect()
        const over = Math.max(box.left - r.left, r.right - box.right, box.top - r.top, r.bottom - box.bottom)
        return over > 1 ? [`${card.dataset.heroCard}: ${Math.round(over)} px para fora do palco`] : []
      })
  })
}

/** Nada animando e nenhum laço de quadros: a contagem de `requestAnimationFrame` não anda em 3 s. */
async function expectIdle(page: Page): Promise<void> {
  // O brilho do botão (900 ms) e o ícone de ver de novo (que aparece no fim) terminam antes.
  await page.waitForTimeout(1_500)
  expect(await runningAnimations(page), 'nenhuma animação ou transição rodando com a página parada').toEqual([])
  const before = (await readCounters(page)).raf
  await page.waitForTimeout(3_000)
  const after = (await readCounters(page)).raf
  expect(after - before, 'chamadas de requestAnimationFrame em 3 s de página parada').toBe(0)
}

/** Escolhe uma situação e espera a rolagem que traz o palco (bring.ts) parar e a cena chegar ao cartão. */
async function pickAndSettle(page: Page, id: (typeof SCENES)[number]['id']): Promise<void> {
  await pickScene(page, id)
  await expect(acaoStage(page)).toHaveAttribute('data-scene', id)
  await expect(acaoStage(page)).toHaveAttribute('data-state', 'waiting', { timeout: 10_000 })
  await scrollQuiet(page, 400)
}

/** O que precisa caber junto na janela depois de uma escolha, por largura (a navegação flutuante do topo conta). */
const ACAO_TOGETHER = {
  /** Lado a lado (a partir de 768 px): as cinco situações, os dois celulares até o rótulo e a legenda. */
  wide: ['#acao [data-scene-pick]', '[data-acao-stage] [data-phone] .lv-phone', '[data-acao-stage] [data-phone] .lv-acao__cap', '[data-acao-stage] [role="status"]'],
  /** O baralho (abaixo de 768 px): as cinco situações, o celular da frente inteiro e o seletor Cliente / Você. */
  deck: ['#acao [data-scene-pick]', '[data-acao-stage] [data-deck="front"] .lv-phone', '[data-acao-stage] .lv-acao__deck'],
} as const

/** Põe a vitrine no meio da janela (com o ponteiro longe dela) e espera o realce dela ligar. */
async function toShowcase(page: Page): Promise<void> {
  await page.mouse.move(1, 1)
  // A seção só ganha a altura de verdade perto da tela (`content-visibility`): centra de novo depois.
  for (let i = 0; i < 3; i++) {
    await page.evaluate(() => document.querySelector('#tudo [data-enhance="vitrine"]')?.scrollIntoView({ block: 'center', behavior: 'instant' }))
    await page.waitForTimeout(200)
  }
  await expect(showcase(page)).toHaveAttribute('data-auto', /^(run|hold|off|none)$/, { timeout: 10_000 })
}

/** Espera a vitrine assentar com a tarefa `index` no centro (a distância dela até o centro, `--d`, chega a 0). */
async function settledOn(page: Page, index: number): Promise<void> {
  await expect.poll(() => currentTask(page), { timeout: 8_000, message: `a tarefa ${index + 1} no centro` }).toBe(index)
  const slide = showcaseTrack(page).locator(':scope > li').nth(index)
  await expect
    .poll(() => slide.evaluate((li) => Math.abs(Number.parseFloat((li as HTMLElement).style.getPropertyValue('--d')) || 0)), { timeout: 8_000 })
    .toBeLessThan(0.02)
  await expect(showcase(page).locator(`button[data-vitrine-go="${index}"]`)).toHaveAttribute('aria-current', 'true')
}

/** Quantas das animações do giro (`orb-x` e `orb-y`, duas por pílula) estão rodando agora. */
async function orbitTurning(page: Page): Promise<number> {
  return (await animationsIn(page, '#orbita')).filter((a) => /^orb-[xy]$/.test(a.name) && a.state === 'running').length
}

/** O maior deslocamento de uma pílula da órbita em `ms` (px). */
async function orbitDrift(page: Page, ms: number): Promise<number> {
  const before = await orbitPillCenters(page)
  await page.waitForTimeout(ms)
  const after = await orbitPillCenters(page)
  return Math.max(...before.map((p, i) => Math.hypot(p.x - after[i].x, p.y - after[i].y)))
}

/** A altura da seção da órbita, desenhada de verdade. */
const orbitSectionHeight = (page: Page): Promise<number> => page.locator('#orbita').evaluate((el) => Math.round(el.getBoundingClientRect().height))

// ---------- o build do app: "/" sem sessão ----------

test.describe('site em / sem sessão', () => {
  test.use({ storageState: NO_SESSION })

  test('o servidor entrega o site em /, com CSP, sem cache e com Vary: Cookie', async ({ page }) => {
    const response = await page.goto('/')
    expect(response?.status()).toBe(200)
    const headers = response?.headers() ?? {}
    expect(headers['cache-control']).toBe('no-cache')
    expect(headers.vary).toMatch(/cookie/i)
    expect(headers['content-security-policy']).toContain("default-src 'self'")
    await expect(siteHeading(page)).toBeVisible()
    // Uma página só: um H1 de duas linhas e o <main> com as nove seções na ordem da página, cada uma com o seu título.
    await expect(page.getByRole('heading', { level: 1 })).toHaveCount(1)
    await expect(siteHeading(page).locator('span')).toHaveText(['Sua empresa em órbita.', 'A Luvela no centro.'])
    await expect(page.locator('main')).toHaveAttribute('data-site-mode', 'app')
    const ids = await page.locator('main > section').evaluateAll((sections) => sections.map((s) => s.id))
    expect(ids).toEqual([...SECTION_IDS])
    for (const id of SECTION_IDS) {
      await expect(page.locator(`#${id}`)).toHaveAttribute('aria-labelledby', `${id}-titulo`)
      await expect(page.locator(`#${id} #${id}-titulo`)).toHaveCount(1)
    }
    // A navegação tem a conta.
    const nav = siteNav(page)
    await expect(nav.getByRole('link', { name: 'Entrar' })).toHaveAttribute('href', '/entrar')
    await expect(nav.getByRole('link', { name: /^Criar conta/ })).toHaveAttribute('href', '/criar-conta')
    await expect(nav.getByRole('link', { name: 'Luvela, início' })).toHaveAttribute('href', '#inicio')
  })

  test('herói: a história termina sozinha no prazo, sem botão de pausar, e o ícone de ver de novo recomeça', async ({ page }) => {
    await countInPage(page)
    await openSite(page)
    // O herói são quatro coisas: o H1, a frase, um botão e o palco. Nada de caixa de texto.
    await expect(hero(page).locator('a[href="/criar-conta"]')).toHaveCount(1)
    await expect(hero(page).getByRole('link', { name: 'Criar conta grátis' })).toBeVisible()
    await expect(hero(page).getByRole('textbox')).toHaveCount(0)
    await expect(hero(page).getByRole('img', { name: /^A Luvela, um planeta em forma de lua que segura uma luz acesa\./ })).toHaveCount(1)

    expect(await heroStoryMs(page), 'a história termina em até 3,7 s do começo').toBeLessThanOrEqual(HERO_DEADLINE_MS)
    // Os cinco cartões em órbita (1280 px), à vista e dentro do palco; o planeta desenhado.
    await expect(heroCards(page)).toHaveCount(5)
    for (const card of await heroCards(page).all()) await expect(card).toBeVisible()
    expect(await heroCardsOutside(page)).toEqual([])
    await expect(heroStage(page).locator('[data-hero-system]')).toBeVisible()
    // O herói não tem botão de pausar (a órbita e a vitrine, mais abaixo, têm o delas).
    await expect(hero(page).getByRole('button', { name: /Pausar/ })).toHaveCount(0)

    // Depois do fim, com a página parada, nada se mexe.
    await expectIdle(page)

    // O ícone de ver de novo aparece no fim e toca a história inteira outra vez.
    const replay = hero(page).getByRole('button', { name: 'Ver a animação de novo' })
    await expect(replay).toBeVisible()
    await replay.click()
    await expect(heroStage(page)).toHaveAttribute('data-phase', 'playing')
    expect(await heroStoryMs(page)).toBeLessThanOrEqual(HERO_DEADLINE_MS)

    // Rolar para além do palco no meio da história pula para o fim.
    await replay.click()
    await expect(heroStage(page)).toHaveAttribute('data-phase', 'playing')
    await page.evaluate(() => window.scrollTo({ top: document.querySelector('#inicio')!.getBoundingClientRect().height * 0.9, behavior: 'instant' }))
    await expect(heroStage(page)).toHaveAttribute('data-phase', 'done', { timeout: 2_000 })
  })

  test('as âncoras da navegação param sempre no mesmo lugar, logo abaixo das pílulas (5 vezes cada)', async ({ page }) => {
    test.setTimeout(240_000)
    await openSite(page)
    await heroSettled(page)
    const nav = siteNav(page)
    for (const [name, id] of NAV_ANCHORS) {
      for (let rep = 0; rep < 5; rep++) {
        // De onde sai: do topo, do fim da página, do meio, de outro destino e de onde parou.
        if (rep === 0) await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }))
        if (rep === 1) await page.evaluate(() => window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' }))
        if (rep === 2) await page.evaluate(() => window.scrollTo({ top: document.documentElement.scrollHeight / 2, behavior: 'instant' }))
        if (rep === 3) {
          const other = NAV_ANCHORS[(NAV_ANCHORS.findIndex(([, target]) => target === id) + 2) % NAV_ANCHORS.length]
          await nav.getByRole('link', { name: other[0], exact: true }).click()
          await scrollQuiet(page)
        }
        await page.waitForTimeout(150)
        await nav.getByRole('link', { name, exact: true }).click()
        await expect(page).toHaveURL(new RegExp(`#${id}$`))
        const where = `${name} (#${id}), vez ${rep + 1}`
        // A rolagem para e o destino fica a até 2 px de scroll-padding-top + scroll-margin-top.
        await expect.poll(async () => Math.abs((await anchorLanding(page, id))?.delta ?? 999), { timeout: 8_000, message: where }).toBeLessThanOrEqual(ANCHOR_TOLERANCE_PX)
        await scrollQuiet(page)
        // E continua lá depois que tudo o que ainda carregava assentou (a página confere de novo 1,2 s depois).
        await page.waitForTimeout(1_400)
        const landed = await anchorLanding(page, id)
        expect(Math.abs(landed?.delta ?? 999), `${where}: depois de assentar`).toBeLessThanOrEqual(ANCHOR_TOLERANCE_PX)
        // O título da seção fica à vista, abaixo das pílulas do topo.
        expect(landed?.headingTop ?? -1, `${where}: o título abaixo das pílulas`).toBeGreaterThanOrEqual(landed?.headerBottom ?? 0)
        expect(landed?.headingBottom ?? Infinity, `${where}: o título dentro da janela`).toBeLessThanOrEqual(landed?.viewport ?? 0)
      }
    }
  })

  test('Em ação: a primeira cena espera o visitante, um toque termina, e sem o ok ela não faz', async ({ page }) => {
    await openSite(page)
    await firstSceneWaits(page)
    await oneTapFinishes(page)
    await withoutTheOkNothingHappens(page)
  })

  test('Em ação: as cinco situações tocam até o cartão e terminam com o toque (1280 px)', async ({ page }) => {
    test.setTimeout(150_000)
    await fiveScenes(page)
  })

  test('Em ação: só pelo teclado, do seletor ao toque em Enviar, e o registro diz cada passo na ordem', async ({ page }) => {
    await openSite(page)
    await heroSettled(page)
    await recordStage(page)
    // Tab até o seletor (o "Pular para o conteúdo", a navegação e o botão do herói vêm antes).
    const focusedPick = () => page.evaluate(() => document.activeElement?.getAttribute('data-scene-pick') ?? null)
    for (let i = 0; i < 30 && (await focusedPick()) === null; i++) await page.keyboard.press('Tab')
    expect(await focusedPick(), 'o Tab chega ao seletor de situações').toBe('horario')
    await page.keyboard.press('Tab')
    expect(await focusedPick()).toBe('pix')
    await expect(page.locator(':focus')).toHaveAccessibleName('Cobrança no Pix')
    await page.keyboard.press('Enter')

    const stage = acaoStage(page)
    await expect(stage).toHaveAttribute('data-scene', 'pix', { timeout: 15_000 })
    await expect(scenePicker(page).getByRole('button', { name: 'Cobrança no Pix', pressed: true })).toBeVisible()
    await expect(stage).toHaveAttribute('data-state', 'waiting', { timeout: 10_000 })
    expect((await leadInMs(page, 'pix')) ?? Infinity).toBeLessThan(LEAD_IN_LIMIT_MS)
    // A escolha trouxe o palco para a tela: o cartão está à vista.
    await expect(stage.locator('[data-acao-confirm]')).toBeInViewport()

    // Tab: as outras três situações e então o botão do cartão.
    const onConfirm = () => page.evaluate(() => document.activeElement?.hasAttribute('data-acao-confirm') ?? false)
    for (let i = 0; i < 8 && !(await onConfirm()); i++) await page.keyboard.press('Tab')
    expect(await onConfirm(), 'o Tab chega ao botão Enviar do cartão').toBe(true)
    await expect(page.locator(':focus')).toHaveAccessibleName('Enviar (confirmar na cena)')
    await page.keyboard.press('Tab')
    await expect(page.locator(':focus')).toHaveAccessibleName('Agora não (recusar na cena)')
    await page.keyboard.press('Shift+Tab')
    await page.keyboard.press('Space')
    await expect(stage).toHaveAttribute('data-state', 'done', { timeout: 12_000 })
    await expect(stage.getByRole('status')).toHaveText('Pronto. Foi só um toque.')
    await expect(phone(page, 'dono').locator('[data-object="recibo"]').first()).toBeFocused()

    // O registro (role="log", só para o leitor de tela) recebeu cada passo, na ordem.
    const lines = await stage.getByRole('log').locator('p').allTextContents()
    const expected = [
      'Juliana: Oi! Me passa o Pix do bolo de sábado?',
      'Luvela para Juliana: Oi, Juliana! Sou a Luvela, assistente virtual (IA) da Doce Maria.',
      'Luvela para você: A Juliana pediu o Pix do bolo de sábado.',
      'Cartão para você: Enviar esta cobrança?',
      'Recibo: ',
      'Luvela para Juliana: cobrança no Pix, R$ 180,00, para Doce Maria',
      'Juliana: Paguei!',
      'Recibo: ',
      'Luvela para Juliana: Recebido. Obrigada, Juliana!',
    ]
    let from = 0
    for (const start of expected) {
      const at = lines.findIndex((line, index) => index >= from && line.startsWith(start))
      expect(at, `o registro tem "${start}…" depois da linha ${from} (${JSON.stringify(lines)})`).toBeGreaterThanOrEqual(from)
      from = at + 1
    }
    expect(lines.find((line) => line.startsWith('Cartão para você:'))).toMatch(/Botões Enviar e Agora não\.$/)
  })

  test('Tudo o que ela faz: o interruptor da nota mostra a nota lida e devolve o papel', async ({ page }) => {
    await openSite(page)
    // A nota é a tarefa 04 da vitrine (o `<li>` 4), e o interruptor fica dentro dela.
    const tile = showcaseTrack(page).locator(':scope > li').nth(3).locator('[data-nota]')
    await expect(page.locator('#tudo [data-nota]')).toHaveCount(1)
    const group = page.locator('#tudo').getByRole('group', { name: 'Nota fiscal' })
    const paper = group.getByRole('button', { name: 'Papel' })
    const read = group.getByRole('button', { name: 'Lida' })
    await read.scrollIntoViewIfNeeded()
    await expect(paper).toHaveAttribute('aria-pressed', 'true')
    await expect(tile.locator('[data-nota-face="papel"]')).toBeVisible()
    await expect(tile.locator('[data-nota-face="lida"]')).toBeHidden()
    // Os realces da nota e da vitrine ligam quando a seção chega perto da tela: o toque repete até ela responder. O
    // toque traz a tarefa 04 para o centro da vitrine (o interruptor só aparece nela).
    await expect(async () => {
      await read.click()
      await expect(read).toHaveAttribute('aria-pressed', 'true', { timeout: 1_000 })
    }).toPass({ timeout: 10_000 })
    await expect.poll(() => currentTask(page), { timeout: 5_000 }).toBe(3)
    await expect(page.locator('#tudo [data-tile-alt="04"]')).toHaveAttribute('aria-live', 'polite')
    await expect(page.locator('#tudo [data-tile-alt="04"]')).toHaveText(/^A nota lida: fornecedor /)
    await expect(paper).toHaveAttribute('aria-pressed', 'false')
    await expect(tile).toHaveAttribute('data-nota', 'lida')
    const face = tile.locator('[data-nota-face="lida"]')
    await expect(face).toBeVisible()
    for (const text of ['Hortifruti Bom Dia', 'R$ 486,90', '20 nov', 'Lida']) await expect(face).toContainText(text)
    await expect(tile.locator('[data-nota-face="papel"]')).toBeHidden()
    await paper.click()
    await expect(paper).toHaveAttribute('aria-pressed', 'true')
    await expect(read).toHaveAttribute('aria-pressed', 'false')
    await expect(tile).toHaveAttribute('data-nota', 'papel')
    await expect(tile.locator('[data-nota-face="papel"]')).toBeVisible()
    await expect(tile.locator('[data-nota-face="lida"]')).toBeHidden()
  })

  test('Tudo o que ela faz: a vitrine mostra uma tarefa por vez; planetas, setas, teclado, arrasto e um toque numa vizinha andam', async ({ page }) => {
    await openSite(page)
    await toShowcase(page)
    const root = showcase(page)
    const track = showcaseTrack(page)
    const slides = track.locator(':scope > li')
    // Uma lista de verdade, com as seis tarefas na ordem e todo o texto no HTML.
    await expect(track).toHaveAccessibleName('As seis tarefas')
    await expect(track).toHaveAttribute('tabindex', '0')
    await expect(slides).toHaveCount(6)
    await expect(slides.locator('h3')).toHaveText(TASKS.map((task) => task.title))
    expect(await currentTask(page), 'uma tarefa só no centro').toBeGreaterThanOrEqual(0)
    // Os planetas: seis botões com o título inteiro como nome e o nome curto à vista (1280 px).
    const pager = root.getByRole('group', { name: 'Escolher a tarefa' })
    await expect(pager.getByRole('button')).toHaveCount(6)
    for (const [i, task] of TASKS.entries()) {
      const dot = pager.getByRole('button', { name: task.title, exact: true })
      await expect(dot).toHaveAttribute('data-vitrine-go', String(i))
      await expect(dot.locator('.vt__nm')).toHaveText(task.short)
      await expect(dot.locator('.vt__nm')).toBeVisible()
    }

    // Um planeta: a quarta tarefa vem para o centro (o toque também para a troca sozinha de vez).
    await pager.getByRole('button', { name: 'Lê as notas fiscais' }).click()
    await settledOn(page, 3)
    await expect(root).toHaveAttribute('data-auto', 'off')
    // Só a do centro mostra o texto; as vizinhas mostram só o objeto, menor.
    const looks = await slides.evaluateAll((lis) =>
      lis.map((li) => ({
        text: Number(getComputedStyle(li.querySelector('.vt__text')!).opacity),
        // A escala do objeto (cada objeto tem uma largura própria): a largura desenhada sobre a largura de layout.
        scale: li.querySelector('.vt__float')!.getBoundingClientRect().width / (li.querySelector('.vt__float') as HTMLElement).offsetWidth,
      })),
    )
    expect(looks[3].text, 'o texto da tarefa do centro à vista').toBeGreaterThan(0.95)
    for (const i of [0, 1, 2, 4, 5]) expect(looks[i].text, `o texto da tarefa ${i + 1} (vizinha) escondido`).toBeLessThan(0.05)
    for (const i of [2, 4]) expect(looks[i].scale, `o objeto da vizinha ${i + 1} menor que o do centro`).toBeLessThan(looks[3].scale * 0.85)

    // As setas.
    const next = root.getByRole('button', { name: 'Próxima tarefa' })
    const prev = root.getByRole('button', { name: 'Tarefa anterior' })
    await next.click()
    await settledOn(page, 4)
    await prev.click()
    await settledOn(page, 3)
    // O teclado na lista focada: End, Home e as setas.
    await track.focus()
    await page.keyboard.press('End')
    await settledOn(page, 5)
    // Da ponta, a seta vai à outra ponta apagando e acendendo a lista (sem rebobinar pelas seis).
    await next.click()
    await expect(root).toHaveAttribute('data-fade', '')
    await settledOn(page, 0)
    await expect(root).not.toHaveAttribute('data-fade')
    await prev.click()
    await settledOn(page, 5)
    await track.focus()
    await page.keyboard.press('Home')
    await settledOn(page, 0)
    await page.keyboard.press('ArrowRight')
    await settledOn(page, 1)

    // O arrasto com o mouse: puxar o objeto do centro para a esquerda traz a próxima tarefa.
    const box = await slides.nth(1).locator('.vt__float').boundingBox()
    expect(box).not.toBeNull()
    const x = (box?.x ?? 0) + (box?.width ?? 0) / 2
    const y = (box?.y ?? 0) + (box?.height ?? 0) / 2
    await page.mouse.move(x, y)
    await page.mouse.down()
    await page.mouse.move(x - 80, y, { steps: 4 })
    await expect(root).toHaveAttribute('data-drag', '')
    await page.mouse.move(x - 260, y, { steps: 8 })
    await page.mouse.up()
    await settledOn(page, 2)
    await expect(root).not.toHaveAttribute('data-drag')

    // Um toque numa vizinha a traz para o centro.
    const neighbour = await slides.nth(3).locator('.vt__float').boundingBox()
    await page.mouse.click((neighbour?.x ?? 0) + (neighbour?.width ?? 0) / 2, (neighbour?.y ?? 0) + (neighbour?.height ?? 0) / 2)
    await settledOn(page, 3)
    // A página não rolou para o lado com nada disso.
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0)
  })

  test('Tudo o que ela faz: a vitrine troca sozinha, segura com o mouse em cima, o pausar para e retoma, e o primeiro gesto para de vez', async ({ page }) => {
    test.setTimeout(120_000)
    await openSite(page)
    await toShowcase(page)
    const root = showcase(page)
    await expect(root).toHaveAttribute('data-auto', 'run')
    // Troca sozinha (a cada 5 s), sem ninguém mexer.
    const first = await currentTask(page)
    await expect.poll(() => currentTask(page), { timeout: 9_000, message: 'a vitrine passou à próxima tarefa sozinha' }).toBe((first + 1) % 6)
    // O mouse em cima da lista segura a troca; saindo, ela volta.
    await showcaseTrack(page).hover()
    await expect(root).toHaveAttribute('data-auto', 'hold')
    await page.mouse.move(1, 1)
    await expect(root).toHaveAttribute('data-auto', 'run')

    // O pausar: para (e não conta como gesto), e retoma.
    const pause = root.getByRole('button', { name: 'Pausar a troca automática' })
    await expect(pause).toBeVisible()
    await pause.click()
    await page.mouse.move(1, 1)
    await expect(root).toHaveAttribute('data-auto', 'off')
    const resume = root.getByRole('button', { name: 'Retomar a troca automática' })
    await expect(resume).toBeVisible()
    const held = await currentTask(page)
    await page.waitForTimeout(6_000)
    expect(await currentTask(page), 'pausada, a vitrine não troca').toBe(held)
    await resume.click()
    await page.mouse.move(1, 1)
    await expect(root).toHaveAttribute('data-auto', 'run')
    await expect(root.getByRole('button', { name: 'Pausar a troca automática' })).toBeVisible()
    await expect.poll(() => currentTask(page), { timeout: 9_000, message: 'retomada, a vitrine volta a trocar' }).toBe((held + 1) % 6)

    // O primeiro gesto do visitante (apertar sobre a tarefa do centro) para a troca de vez.
    const at = await currentTask(page)
    const center = await showcaseTrack(page).locator(':scope > li').nth(at).locator('.vt__float').boundingBox()
    await page.mouse.click((center?.x ?? 0) + (center?.width ?? 0) / 2, (center?.y ?? 0) + (center?.height ?? 0) / 2)
    await page.mouse.move(1, 1)
    await expect(root).toHaveAttribute('data-auto', 'off')
    await page.waitForTimeout(6_000)
    expect(await currentTask(page), 'depois do primeiro gesto, a vitrine não troca mais sozinha').toBe(at)
    await expect(root).toHaveAttribute('data-auto', 'off')
  })

  test('Tudo o que ela faz: uma tecla dentro da vitrine também para a troca sozinha de vez', async ({ page }) => {
    await openSite(page)
    await toShowcase(page)
    const root = showcase(page)
    await expect(root).toHaveAttribute('data-auto', 'run')
    await showcaseTrack(page).focus()
    await expect(root).toHaveAttribute('data-auto', 'off')
    const at = await currentTask(page)
    await page.waitForTimeout(6_000)
    expect(await currentTask(page)).toBe(at)
  })

  test('Na órbita: as onze na lista uma vez só; entram uma por vez, giram só com o palco na tela, o mouse e o botão pausam', async ({ page }) => {
    test.setTimeout(120_000)
    await openSite(page)
    const section = page.locator('#orbita')
    const stage = orbitStage(page)
    // A lista: onze nomes, na ordem, lidos uma vez (não são links nem botões). Planeta e órbitas são decoração.
    await expect(section.locator('[data-orbit-pills] > li')).toHaveText([...ORBIT_NAMES])
    for (const name of ORBIT_NAMES) await expect(section.getByText(name, { exact: true }), name).toHaveCount(1)
    await expect(section.getByRole('list')).toHaveCount(1)
    await expect(section.getByRole('list').getByRole('listitem')).toHaveCount(11)
    await expect(section.getByRole('link')).toHaveCount(0)
    await expect(section.locator('[data-orbit-pills] :is(a, button)')).toHaveCount(0)
    expect(await section.locator('[data-orbit-pills] > li').evaluateAll((lis) => lis.map((li) => li.getAttribute('data-ring')).join(' '))).toBe('out in in out out out in in out in out')
    for (const deco of ['[data-orbit-rings="back"]', '[data-orbit-rings="front"]', '[data-orbit-planet]', '.orb__planet--top']) {
      await expect(stage.locator(deco), deco).toHaveAttribute('aria-hidden', 'true')
    }

    // Logo abaixo da tela, o realce liga e recolhe as pílulas no planeta, paradas.
    await scrollTopTo(page, '#orbita [data-orbit-stage]', 1.15)
    await expect(stage).toHaveAttribute('data-orbit', 'ready', { timeout: 10_000 })
    await expect(stage).toHaveAttribute('data-orbit-off', '')
    const toggle = stage.locator('button[data-orbit-toggle]')
    await expect(toggle).toBeHidden()
    // A entrada: cada pílula sai do planeta, uma por vez, na ordem (o WhatsApp primeiro).
    await page.evaluate(() => {
      const seen: { start: number[]; end: number[]; at: number[] } = { start: [], end: [], at: [] }
      ;(window as unknown as { __orbIn: typeof seen }).__orbIn = seen
      const index = (event: Event) => {
        const li = (event.target as Element).closest('li')
        return li?.parentElement ? Array.from(li.parentElement.children).indexOf(li) : -1
      }
      const list = document.querySelector('#orbita [data-orbit-pills]')
      list?.addEventListener('animationstart', (event) => {
        if ((event as AnimationEvent).animationName !== 'orb-in') return
        seen.start.push(index(event))
        seen.at.push(performance.now())
      })
      list?.addEventListener('animationend', (event) => {
        if ((event as AnimationEvent).animationName === 'orb-in') seen.end.push(index(event))
      })
    })
    await page.mouse.move(1, 1)
    await scrollTopTo(page, '#orbita [data-orbit-stage]', 0.3)
    await expect(stage).toHaveAttribute('data-orbit', 'run')
    await expect(stage).not.toHaveAttribute('data-orbit-off')
    const entrance = () => page.evaluate(() => (window as unknown as { __orbIn: { start: number[]; end: number[]; at: number[] } }).__orbIn)
    await expect.poll(async () => (await entrance()).end.length, { timeout: 6_000, message: 'as onze terminaram a entrada' }).toBe(11)
    const seen = await entrance()
    expect(seen.start, 'a entrada é uma por vez, na ordem da lista').toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
    expect(seen.at[10] - seen.at[0], 'as entradas vêm espaçadas (cerca de 120 ms entre uma e outra)').toBeGreaterThan(800)

    // O giro: duas animações por pílula, rodando, e as pílulas andam.
    await expect.poll(() => orbitTurning(page), { timeout: 5_000 }).toBe(22)
    expect(await orbitDrift(page, 1_500), 'as pílulas andam na órbita').toBeGreaterThan(5)
    // O botão aparece com o giro.
    const pause = stage.getByRole('button', { name: 'Pausar a órbita' })
    await expect(pause).toBeVisible()
    await expect(pause).toHaveAttribute('aria-pressed', 'false')
    await expect(section.getByRole('button')).toHaveCount(1)

    // O mouse em cima do palco pausa (ponteiro fino); saindo, volta.
    await stage.hover({ position: { x: 12, y: 12 } })
    await expect.poll(() => orbitTurning(page), { timeout: 3_000 }).toBe(0)
    await page.mouse.move(1, 1)
    await expect.poll(() => orbitTurning(page), { timeout: 3_000 }).toBe(22)

    // O botão pausa e retoma (o ponteiro sai do palco depois de cada toque).
    await pause.click()
    await page.mouse.move(1, 1)
    await expect(pause).toHaveAttribute('aria-pressed', 'true')
    await expect(stage).toHaveAttribute('data-orbit-paused', '')
    await expect.poll(() => orbitTurning(page), { timeout: 3_000 }).toBe(0)
    expect(await orbitDrift(page, 1_200), 'pausada, nenhuma pílula anda').toBeLessThanOrEqual(1)
    await pause.click()
    await page.mouse.move(1, 1)
    await expect(pause).toHaveAttribute('aria-pressed', 'false')
    await expect(stage).not.toHaveAttribute('data-orbit-paused')
    await expect.poll(() => orbitTurning(page), { timeout: 3_000 }).toBe(22)

    // Fora da tela, tudo para; de volta, gira de novo (sem repetir a entrada).
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }))
    await expect(stage).toHaveAttribute('data-orbit-off', '')
    await expect.poll(() => orbitTurning(page), { timeout: 3_000 }).toBe(0)
    expect((await animationsIn(page, '#orbita')).filter((a) => a.state === 'running'), 'nada roda na órbita fora da tela').toEqual([])
    await scrollTopTo(page, '#orbita [data-orbit-stage]', 0.3)
    await expect(stage).not.toHaveAttribute('data-orbit-off')
    await expect(stage).toHaveAttribute('data-orbit', 'run')
    await expect.poll(() => orbitTurning(page), { timeout: 3_000 }).toBe(22)
    expect((await entrance()).start, 'a entrada tocou uma vez só').toHaveLength(11)

    // Da versão parada para a órbita, a seção não muda de altura.
    const turning = await orbitSectionHeight(page)
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.reload()
    await expect(siteHeading(page)).toBeVisible()
    await scrollTopTo(page, '#orbita [data-orbit-stage]', 0.3)
    await page.waitForTimeout(800)
    await expect(stage).not.toHaveAttribute('data-orbit')
    expect(await orbitSectionHeight(page), 'a mesma altura parada e girando').toBe(turning)
  })

  test('Em ação: depois de uma escolha, as situações, os dois celulares até o rótulo e a legenda cabem juntos (1366 × 768 e 1440 × 900)', async ({ page }) => {
    test.setTimeout(120_000)
    for (const [width, height] of [
      [1366, 768],
      [1440, 900],
    ] as const) {
      await page.setViewportSize({ width, height })
      await openSite(page)
      await scrollToStage(page)
      await expect(acaoStage(page)).toHaveAttribute('data-state', 'waiting', { timeout: 10_000 })
      // A partir de 1024 px, as situações são uma lista (uma por linha) ao lado dos celulares.
      expect(await rowsOf(scenePicker(page)), `${width} × ${height}: as situações em lista`).toBe(5)
      for (const id of ['pix', 'lembrete'] as const) {
        await pickAndSettle(page, id)
        expect(await outsideWindow(page, ACAO_TOGETHER.wide), `${width} × ${height}, ${id}: tudo à vista junto`).toEqual([])
      }
    }
  })

  test('Cérebro: as informações se resolvem de 0s e 1s sem mudar o que o leitor de tela lê; "Me contar" anota a sexta', async ({ page }) => {
    await openSite(page)
    const section = page.locator('#cerebro')
    const rows = section.locator('[data-fact] [data-fact-text]')
    const counter = section.locator('[data-moon] figcaption')
    // O HTML do servidor já é o estado final: cinco informações.
    await expect(rows).toHaveText(FACTS)
    // Chega perto, com a arte ainda abaixo da tela: o realce liga e rebobina a entrada (o contador volta a zero).
    await scrollTopTo(page, '#cerebro [data-cerebro-art]', 1.25)
    await expect(section.locator('[data-moon-n]')).toHaveText('0', { timeout: 10_000 })
    // A partir daqui, cada mudança nas linhas é anotada: o texto que o leitor de tela lê (sem o que é aria-hidden) e
    // os dígitos que aparecem por cima.
    await page.evaluate((facts) => {
      const list = document.querySelector('#cerebro [data-facts-list]')
      if (!list) throw new Error('sem a lista do Cérebro')
      const seen = { wrong: [] as string[], digits: 0, other: [] as string[] }
      ;(window as unknown as { __facts: typeof seen }).__facts = seen
      const spoken = (el: Element): string =>
        Array.from(el.childNodes)
          .map((node) => (node.nodeType === Node.TEXT_NODE ? (node.textContent ?? '') : node instanceof Element && node.getAttribute('aria-hidden') !== 'true' ? spoken(node) : ''))
          .join('')
      const sample = () => {
        Array.from(list.querySelectorAll('[data-fact] [data-fact-text]')).forEach((el, index) => {
          // (Depois do "Me contar" existe uma sexta linha: fora desta conferência.)
          const fact = facts[index]
          if (fact === undefined) return
          const text = spoken(el)
          if (text !== fact && !seen.wrong.includes(text)) seen.wrong.push(text)
          for (const cover of Array.from(el.querySelectorAll('[aria-hidden="true"]'))) {
            const shown = cover.textContent ?? ''
            if (/[01]/.test(shown)) seen.digits += 1
            // Por cima só há 0s e 1s e as letras da própria frase, já resolvidas.
            if (/[^01]/.test(shown.replace(/\s/g, '')) && ![...shown].every((ch, i) => ch === '0' || ch === '1' || ch === fact[i])) seen.other.push(shown)
          }
        })
      }
      new MutationObserver(sample).observe(list, { subtree: true, childList: true, characterData: true })
    }, FACTS)
    // A arte entra na tela: cada linha chega e se resolve, uma vez.
    await scrollTopTo(page, '#cerebro [data-cerebro-art]', 0.25)
    await expect(counter).toHaveText('Cérebro · 5 informações', { timeout: 10_000 })
    await expect(section.locator('[data-fact-text] span')).toHaveCount(0, { timeout: 10_000 })
    await expect(section.locator('[data-off]')).toHaveCount(0)
    // Cada linha diz exatamente a sua frase: nenhum 0 ou 1 perdido, nenhum <span> de sobra.
    await expect(rows).toHaveText(FACTS)
    expect(await rows.evaluateAll((els) => els.map((el) => el.innerHTML))).toEqual(FACTS)
    const seen = await page.evaluate(() => (window as unknown as { __facts: { wrong: string[]; digits: number; other: string[] } }).__facts)
    expect(seen.digits, 'as frases passaram por 0s e 1s (escondidos do leitor de tela)').toBeGreaterThan(0)
    expect(seen.wrong, 'o texto que o leitor de tela lê nunca mudou').toEqual([])
    expect(seen.other, 'por cima das frases só houve 0s, 1s e as letras da própria frase').toEqual([])
    await expect(section.locator('[data-moon]')).toHaveAttribute('data-facts', '5')

    // "Me contar": a linha do que falta vira a sexta informação.
    const gap = section.locator('[data-fact-gap]')
    await expect(gap).toContainText('Ainda não sei o horário de sábado.')
    await section.getByRole('button', { name: 'Me contar' }).click()
    await expect(counter).toHaveText('Cérebro · 6 informações')
    await expect(section.locator('[data-moon]')).toHaveAttribute('data-facts', '6')
    await expect(section.getByRole('button', { name: 'Me contar' })).toHaveCount(0)
    await expect(section.getByRole('status')).toHaveText('Anotado: sábado, das 9h às 13h. O Cérebro tem 6 informações.')
    await expect(rows).toHaveText([...FACTS, 'Sábado, das 9h às 13h.'], { timeout: 10_000 })
    await expect(section.locator('[data-fact-text] span')).toHaveCount(0, { timeout: 10_000 })
    const sixth = section.locator('[data-fact]').nth(5)
    await expect(sixth).toBeFocused()
    await expect(sixth.locator('[data-fact-source]')).toHaveText('conversa')
    await expect(gap).toHaveCount(0)
  })

  test('Perguntas: uma aberta por vez, e "Instalar no celular" abre a pergunta do aplicativo', async ({ page }) => {
    await openSite(page)
    const faq = page.locator('#perguntas details')
    await expect(faq).toHaveCount(8)
    const open = page.locator('#perguntas details[open]')
    await expect(open).toHaveCount(1)
    await expect(open.locator('summary')).toHaveText('A Luvela é uma pessoa?')
    const money = faq.filter({ hasText: 'Ela mexe no meu dinheiro?' })
    await money.locator('summary').scrollIntoViewIfNeeded()
    await money.locator('summary').click()
    await expect(open).toHaveCount(1)
    await expect(open.locator('summary')).toHaveText('Ela mexe no meu dinheiro?')
    await expect(money).toContainText('O pagamento cai direto na sua conta.')
    // Pelo teclado: Enter no resumo abre outra e fecha esta.
    const safe = faq.filter({ hasText: 'Meus dados ficam seguros?' })
    await safe.locator('summary').focus()
    await page.keyboard.press('Enter')
    await expect(open).toHaveCount(1)
    await expect(open.locator('summary')).toHaveText('Meus dados ficam seguros?')
    // O link do rodapé leva à pergunta do aplicativo e a abre.
    await page.locator('footer').getByRole('link', { name: 'Instalar no celular' }).click()
    await expect(page).toHaveURL(/#instalar$/)
    const install = page.locator('#instalar')
    await expect(install).toHaveAttribute('open', '')
    await expect(install.locator('summary')).toHaveText('Tem aplicativo para o celular?')
    await expect(install).toContainText('Adicionar à tela de início')
    await expect(install.locator('summary')).toBeInViewport()
  })

  test('Começar: o envelope abre com a rolagem e solta o cartão com o rosto da Luvela', async ({ page }) => {
    await openSite(page)
    const envelope = page.locator('#comecar [data-envelope]')
    const progress = () => envelope.evaluate((el) => Number.parseFloat(getComputedStyle(el).getPropertyValue('--p')))
    // Entrando na tela, fechado.
    await scrollTopTo(page, '#comecar [data-envelope]', 0.93)
    await expect.poll(progress, { timeout: 10_000 }).toBeLessThan(0.1)
    const face = page.locator('#comecar [data-envelope-card] svg[data-robot]')
    const cardTop = async () => (await page.locator('#comecar [data-envelope-card]').boundingBox())?.y ?? 0
    const envelopeTop = async () => (await envelope.boundingBox())?.y ?? 0
    const closedGap = (await envelopeTop()) - (await cardTop())
    // Subindo, abre: `--p` chega a 1 e o cartão sai do envelope com o rosto à vista.
    await scrollTopTo(page, '#comecar [data-envelope]', 0.3)
    await expect.poll(progress, { timeout: 10_000 }).toBe(1)
    await expect(face).toBeVisible()
    await expect(face).toBeInViewport()
    await expect.poll(async () => (await envelopeTop()) - (await cardTop()), { timeout: 5_000 }).toBeGreaterThan(closedGap + 40)
    // Ela se apresenta como uma IA (o texto de verdade vem logo acima do título).
    await expect(chatSection(page)).toContainText('Oi! Eu sou a Luvela, uma IA.')
    await expect(page.getByRole('heading', { level: 2, name: 'Por onde começamos?' })).toBeVisible()
  })

  test('passagem: o pedido escrito no site vai para o cadastro e abre a conversa (sem a IA antes, sem a URL)', async ({ page }) => {
    const requests: string[] = []
    page.on('request', (r) => {
      if (new URL(r.url()).pathname.startsWith('/api/')) requests.push(`${r.method()} ${new URL(r.url()).pathname}`)
    })
    await openSite(page)
    const box = chatBox(page)
    await box.scrollIntoViewIfNeeded()
    // O realce da caixa liga perto da tela; "Seu texto vai junto." só aparece com ele ligado.
    await expect(async () => {
      await box.fill('')
      await box.pressSequentially('Me ')
      await expect(chatSection(page).getByText('Seu texto vai junto.')).toBeVisible({ timeout: 1_000 })
    }).toPass({ timeout: 10_000 })
    await box.fill(PROMPT)
    await expect(chatSection(page).getByText('Seu texto vai junto.')).toBeVisible()
    await chatSection(page).getByRole('link', { name: 'Criar conta grátis' }).click()
    await page.waitForURL('**/criar-conta')
    // Nada foi para o servidor antes do cadastro, e o texto não está no endereço.
    expect(requests).toEqual([])
    expect(new URL(page.url()).search).toBe('')
    expect(decodeURIComponent(page.url())).not.toContain('conta de luz')
    // A tela de cadastro mostra o pedido que veio do site ("Seu pedido: “…” — começamos por ele.").
    await expect(page.locator('p').filter({ hasText: 'Seu pedido:' })).toContainText(PROMPT)

    const account = newAccount('site')
    await page.getByLabel('Seu nome').fill(account.name)
    await page.getByLabel('E-mail').fill(account.email)
    await page.getByLabel('Senha', { exact: true }).fill(account.password)
    await page.getByRole('button', { name: 'Continuar' }).click()
    await page.getByLabel('Nome da empresa').fill(account.company)
    await page.getByRole('button', { name: 'Criar conta grátis' }).click()

    // A conversa nova começa com o pedido do site, uma vez só.
    await expect(page).toHaveURL(/\/chat\/[0-9a-f-]{36}$/, { timeout: 45_000 })
    const log = chatLog(page)
    await expect(log.getByText(PROMPT, { exact: true })).toHaveCount(1)
    await expect(replies(page).first()).toBeVisible({ timeout: 30_000 })
    expect(await page.evaluate((key) => sessionStorage.getItem(key), HANDOFF_KEY)).toBeNull()
    // Recarregar não manda de novo.
    await page.reload()
    await expect(log.getByText(PROMPT, { exact: true })).toHaveCount(1)

    // Sair leva de volta ao site (navegação inteira para "/", sem o cookie da sessão).
    await page.getByRole('button', { name: /^Sua conta:/ }).click()
    await page.getByRole('list', { name: 'Sua conta' }).getByRole('button', { name: 'Sair' }).click()
    await expect(siteHeading(page)).toBeVisible({ timeout: 15_000 })
    expect(new URL(page.url()).pathname).toBe('/')
  })

  test('caixa do Começar: enviar vazio avisa e devolve o foco; uma sugestão só põe o texto na caixa', async ({ page }) => {
    await openSite(page)
    const section = chatSection(page)
    const box = chatBox(page)
    await box.scrollIntoViewIfNeeded()
    await expect(box).toHaveAttribute('placeholder', 'Me lembre de pagar o freelancer na sexta…')
    const send = section.getByRole('button', { name: 'Continuar para criar a conta' })
    const status = section.getByRole('status').filter({ hasText: 'Escreva um pedido ou escolha uma sugestão.' })
    // O realce da caixa liga perto da tela: sem ele, o botão levaria ao cadastro (o formulário funciona sem script).
    await page.waitForFunction(() => document.documentElement.classList.contains('js-on'))
    await page.waitForTimeout(500)
    await send.click()
    await expect(status).toBeVisible()
    await expect(box).toBeFocused()
    await expect(page).toHaveURL(/\/$/)
    const suggestions = section.getByRole('group', { name: 'Sugestões' })
    await expect(suggestions.getByRole('button')).toHaveText(['Lembrar de pagar o freelancer', 'Anotar nosso horário', 'Ler meu site'])
    await suggestions.getByRole('button', { name: 'Anotar nosso horário' }).click()
    await expect(box).toHaveValue('Anote nosso horário: de segunda a sexta, das 8h às 18h')
    await expect(box).toBeFocused()
    await expect(page).toHaveURL(/\/$/)
    await expect(section.getByText('Nada do que você escrever aqui vai para a IA antes do cadastro.')).toBeVisible()
  })

  test('uma luz por seção: três luzes na página (herói, Cérebro, Começar)', async ({ page }) => {
    await openSite(page)
    await expect(lights(page)).toHaveCount(3)
    expect(await lights(page).evaluateAll((els) => els.map((el) => `${el.getAttribute('data-light')}@${el.closest('section')?.id}`))).toEqual([
      'heroi@inicio',
      'cerebro@cerebro',
      'comecar@comecar',
    ])
    const perSection = await page.locator('main > section').evaluateAll((sections) => sections.map((s) => s.querySelectorAll('[data-light]').length))
    expect(Math.max(...perSection), 'no máximo uma luz por seção').toBe(1)
    expect(await page.locator('body > header [data-light], body > footer [data-light]').count()).toBe(0)
  })
})

/** Cenário 7: as cinco situações, uma por uma. Na largura do teste. */
async function fiveScenes(page: Page): Promise<void> {
  await openSite(page)
  await recordStage(page)
  await scrollToStage(page)
  const stage = acaoStage(page)
  // A primeira tocou sozinha; daqui em diante é o seletor que manda.
  await expect(stage).toHaveAttribute('data-state', 'waiting', { timeout: 10_000 })
  const picker = scenePicker(page)
  for (const scene of SCENES) {
    await pickScene(page, scene.id)
    await expect(stage).toHaveAttribute('data-scene', scene.id)
    // O estado de apertado anda: só a situação escolhida (pelo nome acessível: no celular o texto à vista é o curto).
    await expect(picker.getByRole('button', { pressed: true })).toHaveCount(1)
    await expect(picker.getByRole('button', { pressed: true })).toHaveAccessibleName(scene.pick)
    await expect(stage).toHaveAttribute('data-state', 'waiting', { timeout: 10_000 })
    expect((await leadInMs(page, scene.id)) ?? Infinity, `${scene.id}: a entrada chega ao cartão em menos de 5 s`).toBeLessThan(LEAD_IN_LIMIT_MS)
    const owner = phone(page, 'dono')
    await expect(owner.getByText(scene.question)).toBeVisible()
    await expect(stage.getByRole('status')).toHaveText(`Sua vez: toque em ${scene.accept} para confirmar.`)
    // Exatamente um cartão, com o botão do ok à vista.
    const accept = owner.getByRole('button', { name: `${scene.accept} (confirmar na cena)` })
    await expect(stage.locator('[data-acao-confirm]')).toHaveCount(1)
    await expect(accept).toBeInViewport()
    await accept.click()
    await expect(stage).toHaveAttribute('data-state', 'done', { timeout: 12_000 })
    await expect(stage.getByRole('status')).toHaveText('Pronto. Foi só um toque.')
    await expect(owner.locator('[data-object="recibo"]').first()).toBeVisible()
    // Com quem é de fora, a primeira mensagem dela diz que é uma assistente virtual (IA).
    await expect(phone(page, 'cliente').locator('[data-msg][data-from="luvela"]').first(), `${scene.id}: a Luvela se apresenta como IA`).toContainText('assistente virtual (IA)')
    // Os nomes dos dois celulares (grupos).
    await expect(stage.getByRole('group', { name: /^Seu celular: app da Luvela$/ })).toHaveCount(1)
    await expect(stage.getByRole('group', { name: /^Celular d[aoe] .+: conversa com/ })).toHaveCount(1)
    // Terminada, a conversa inteira cabe na tela de cada celular.
    expect(await messagesOutsideScreens(page), `${scene.id}: toda mensagem dentro do celular`).toEqual([])
  }
  // Escolher a situação já apertada toca a cena de novo.
  await pickScene(page, 'sumiu')
  await expect(stage).toHaveAttribute('data-state', 'waiting', { timeout: 10_000 })
  await expect(stage).toHaveAttribute('data-scene', 'sumiu')
}

// ---------- a página inteira, nas três larguras ----------

for (const [width, height] of [
  [390, 844],
  [768, 1024],
  [1280, 800],
] as const) {
  test.describe(`site em ${width} px, sem sessão`, () => {
    test.use({ storageState: NO_SESSION, viewport: { width, height } })

    test('a página inteira: rolar até o fim liga tudo sem erro, sem rolagem lateral, sem arquivo faltando e com o texto certo', async ({ page }) => {
      test.setTimeout(120_000)
      const watch = watchRequests(page, BASE_URL)
      await openSite(page)
      // O H1 tem sempre duas linhas: uma frase em cada, a segunda embaixo da primeira.
      const lines = await siteHeading(page)
        .locator('span')
        .evaluateAll((spans) =>
          spans.map((span) => {
            const boxes = Array.from(span.getClientRects()).filter((r) => r.width > 1)
            return { lines: new Set(boxes.map((r) => Math.round(r.top))).size, top: Math.min(...boxes.map((r) => r.top)), bottom: Math.max(...boxes.map((r) => r.bottom)) }
          }),
        )
      expect(lines.map((line) => line.lines), 'cada frase do H1 numa linha só').toEqual([1, 1])
      expect(lines[1].top, 'a segunda frase do H1 fica embaixo da primeira').toBeGreaterThan(lines[0].top + (lines[0].bottom - lines[0].top) / 2)
      await heroSettled(page)
      await scrollThrough(page, { step: 0.6 })
      expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), 'sem rolagem lateral').toBeLessThanOrEqual(0)
      // As fontes do próprio site carregaram (CSP 'self', nada de CDN); o CSS vai embutido no HTML.
      const fonts = await page.evaluate(() => [...document.fonts].filter((f) => f.status === 'loaded').map((f) => f.family))
      expect(fonts.join(' ')).toMatch(/Newsreader/)
      expect(fonts.join(' ')).toMatch(/Plus Jakarta Sans/)
      expect(fonts.join(' ')).toMatch(/IBM Plex Mono/)
      expect(watch.failed, 'nenhum pedido falhou').toEqual([])
      expect(watch.foreign, 'nenhum pedido saiu da origem').toEqual([])
      expect(watch.css, 'nenhuma folha de estilo pedida à parte').toEqual([])
      // O texto: nada de "em breve", "em teste", "exemplo", o nome antigo, números de atendimento, porcentagens.
      expect(await copyProblems(page, 0)).toEqual([])
      // Poeira de dados: cada rótulo com o texto final, nenhum dígito perdido fora do herói.
      await page.waitForTimeout(600)
      expect(await dustProblems(page)).toEqual([])
      // Nenhum texto com menos de 12 px, nem dentro dos celulares e dos objetos.
      await page.evaluate(() => document.documentElement.classList.add('cv-full'))
      expect(await smallText(page), 'texto com menos de 12 px').toEqual([])
      // Três luzes; a ilha hidratou sem diferença (scrollThrough já conferiu); a cena não andou sozinha além do cartão.
      await expect(lights(page)).toHaveCount(3)
      expect(['final', 'playing', 'waiting']).toContain(await acaoStage(page).getAttribute('data-state'))
      // Na largura em que a navegação mostra os links, são os quatro; abaixo disso, eles estão no rodapé.
      const footer = page.getByRole('navigation', { name: 'Rodapé' })
      for (const [name, id] of NAV_ANCHORS) await expect(footer.getByRole('link', { name, exact: true })).toHaveAttribute('href', `#${id}`)
      if (width >= 1200) for (const [name, id] of NAV_ANCHORS) await expect(siteNav(page).getByRole('link', { name, exact: true })).toHaveAttribute('href', `#${id}`)
    })
  })
}

test.describe('site no celular (390 px), sem sessão', () => {
  test.use({ storageState: NO_SESSION, viewport: { width: 390, height: 844 }, hasTouch: true })

  test('herói: quatro cartões em órbita, dentro do palco, e a história termina no prazo', async ({ page }) => {
    await openSite(page)
    expect(await heroStoryMs(page)).toBeLessThanOrEqual(HERO_DEADLINE_MS)
    await expect(heroCards(page)).toHaveCount(4)
    for (const card of await heroCards(page).all()) await expect(card).toBeVisible()
    expect(await heroCardsOutside(page)).toEqual([])
    await expect(hero(page).getByRole('button', { name: /Pausar/ })).toHaveCount(0)
    await expect(hero(page).getByRole('button', { name: 'Ver a animação de novo' })).toBeVisible()
  })

  test('Em ação: o baralho traz o celular do dono para a frente no cartão, e o botão troca', async ({ page }) => {
    await openSite(page)
    await recordStage(page)
    await scrollToStage(page)
    const stage = acaoStage(page)
    await expect(stage).toHaveAttribute('data-state', 'waiting', { timeout: 10_000 })
    // À espera do ok, o celular do dono está na frente.
    await expect(stage).toHaveAttribute('data-acao-front', 'dono')
    await expect(phone(page, 'dono')).toHaveAttribute('data-deck', 'front')
    await expect(phone(page, 'cliente')).toHaveAttribute('data-deck', 'back')
    const deck = stage.getByRole('group', { name: 'Qual celular ver' })
    const customer = deck.getByRole('button', { name: 'Cliente' })
    const you = deck.getByRole('button', { name: 'Você' })
    await expect(you).toHaveAttribute('aria-pressed', 'true')
    await expect(customer).toHaveAttribute('aria-pressed', 'false')
    /** O celular que está por cima no meio da tela dele. */
    const onTop = (who: 'cliente' | 'dono') =>
      page.evaluate((id) => {
        const screen = document.querySelector(`[data-acao-stage] [data-phone="${id}"] [data-acao-thread]`)
        if (!screen) return null
        const r = screen.getBoundingClientRect()
        return document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)?.closest('[data-phone]')?.getAttribute('data-phone') ?? null
      }, who)
    await expect.poll(() => onTop('dono'), { timeout: 3_000 }).toBe('dono')

    // "Cliente" traz o outro celular; a cena continua esperando.
    await customer.click()
    await expect(stage).toHaveAttribute('data-acao-front', 'cliente')
    await expect(customer).toHaveAttribute('aria-pressed', 'true')
    await expect(you).toHaveAttribute('aria-pressed', 'false')
    await expect(phone(page, 'cliente')).toHaveAttribute('data-deck', 'front')
    await expect.poll(() => onTop('cliente'), { timeout: 3_000 }).toBe('cliente')
    await expect(phone(page, 'cliente')).toContainText('assistente virtual (IA) do Studio Bela')
    await expect(stage).toHaveAttribute('data-state', 'waiting')

    // "Você" devolve o do dono, e o toque em Marcar termina a cena.
    await you.click()
    await expect(stage).toHaveAttribute('data-acao-front', 'dono')
    await expect.poll(() => onTop('dono'), { timeout: 3_000 }).toBe('dono')
    await stage.locator('[data-acao-confirm]').tap()
    await expect(stage).toHaveAttribute('data-state', 'done', { timeout: 10_000 })
    expect(await messagesOutsideScreens(page)).toEqual([])
  })

  test('Em ação (390 × 844): depois de uma escolha, as situações, o celular da frente inteiro e o seletor Cliente / Você cabem juntos', async ({ page }) => {
    await openSite(page)
    await scrollToStage(page)
    await expect(acaoStage(page)).toHaveAttribute('data-state', 'waiting', { timeout: 10_000 })
    for (const id of ['nota', 'pix', 'sumiu'] as const) {
      await pickAndSettle(page, id)
      expect(await outsideWindow(page, ACAO_TOGETHER.deck), `${id}: tudo à vista junto`).toEqual([])
    }
    // O celular da frente tem 262 × 540 (não encolhe).
    const front = await acaoStage(page).locator('[data-deck="front"] .lv-phone').evaluate((el) => [(el as HTMLElement).offsetWidth, (el as HTMLElement).offsetHeight])
    expect(front).toEqual([262, 540])
  })

  test('Em ação (360 × 640): as situações ficam presas no alto e o pé da conversa com o cartão fica à vista junto', async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 640 })
    await openSite(page)
    await scrollToStage(page)
    await expect(acaoStage(page)).toHaveAttribute('data-state', 'waiting', { timeout: 10_000 })
    for (const id of ['horario', 'lembrete'] as const) {
      await pickAndSettle(page, id)
      expect(await outsideWindow(page, ['#acao [data-scene-pick]', '[data-acao-stage] [data-acao-confirm]']), `${id}: situações e cartão à vista`).toEqual([])
      // O botão do cartão não fica debaixo da faixa das situações: o toque cai nele.
      const onTop = await acaoStage(page)
        .locator('[data-acao-confirm]')
        .evaluate((el) => {
          const r = el.getBoundingClientRect()
          return el.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2))
        })
      expect(onTop, `${id}: o botão do cartão por cima`).toBe(true)
    }
    await acaoStage(page).locator('[data-acao-confirm]').tap()
    await expect(acaoStage(page)).toHaveAttribute('data-state', 'done', { timeout: 10_000 })
  })

  test('Em ação: no celular as situações mostram o nome curto e nunca passam de duas linhas (nem no tablet)', async ({ page }) => {
    await openSite(page)
    await scrollToStage(page)
    const picker = scenePicker(page)
    for (const [width, height] of [
      [360, 640],
      [390, 844],
      [430, 932],
      [768, 1024],
      [900, 1024],
    ] as const) {
      await page.setViewportSize({ width, height })
      await page.waitForTimeout(250)
      await picker.scrollIntoViewIfNeeded()
      expect(await rowsOf(picker), `${width} px: as situações em até duas linhas`).toBeLessThanOrEqual(2)
      // Nenhuma rolagem lateral escondida no seletor.
      // (A faixa de papel do celular baixo é um ::before que passa das bordas de propósito: conta só onde ficam os botões.)
      const fit = await picker.evaluate((el) => {
        const box = el.getBoundingClientRect()
        const out = Array.from(el.querySelectorAll('button')).filter((b) => {
          const r = b.getBoundingClientRect()
          return r.left < box.left - 1 || r.right > box.right + 1
        }).length
        return { overflow: getComputedStyle(el).overflowX, out }
      })
      expect(fit, `${width} px: o seletor sem rolagem lateral, com os botões dentro dele`).toEqual({ overflow: 'visible', out: 0 })
      for (const [i, scene] of SCENES.entries()) {
        const button = picker.getByRole('button', { name: scene.pick, exact: true })
        await expect(button, `${width} px: o nome acessível é o inteiro`).toHaveAccessibleName(scene.pick)
        await expect(button).toBeInViewport()
        // Abaixo de 768 px, o nome curto à vista (o inteiro só para o leitor de tela); a partir dele, o inteiro.
        const short = button.locator('[aria-hidden="true"]')
        if (scene.pick === SHORT_PICKS[i]) await expect(short).toHaveCount(0)
        else if (width < 768) {
          await expect(short).toHaveText(SHORT_PICKS[i])
          await expect(short).toBeVisible()
        } else await expect(short).toBeHidden()
      }
    }
  })

  test('Na órbita (390 px): a versão parada mostra as onze em fileiras dentro do palco; com movimento, elas entram e giram na mesma altura', async ({ page }) => {
    test.setTimeout(90_000)
    const stage = orbitStage(page)
    // Parada (menos movimento): sem planeta nem órbitas, as onze à vista, dentro do palco e da janela.
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await openSite(page)
    await scrollTopTo(page, '#orbita [data-orbit-stage]', 0.2)
    await page.waitForTimeout(600)
    await expect(stage).not.toHaveAttribute('data-orbit')
    await expect(stage.locator('button[data-orbit-toggle]')).toBeHidden()
    const pills = stage.locator('[data-orbit-pills] .lv-pill')
    await expect(pills).toHaveCount(11)
    for (const pill of await pills.all()) await expect(pill).toBeInViewport({ ratio: 1 })
    const still = await stage.evaluate((el) => {
      const box = el.getBoundingClientRect()
      const out = Array.from(el.querySelectorAll('.lv-pill')).flatMap((pill) => {
        const r = pill.getBoundingClientRect()
        return r.left < box.left - 1 || r.right > box.right + 1 || r.top < box.top - 1 || r.bottom > box.bottom + 1 ? [pill.textContent ?? ''] : []
      })
      return { height: Math.round(box.height), out }
    })
    expect(still.out, 'cada pílula dentro do palco').toEqual([])
    expect(still.height, 'o palco tem a altura da órbita').toBe(272)
    expect((await animationsIn(page, '#orbita')).filter((a) => a.name.startsWith('orb-'))).toEqual([])
    const stillHeight = await orbitSectionHeight(page)

    // Com movimento: recolhidas fora da tela, entram ao chegar e giram; a seção tem a mesma altura.
    await page.emulateMedia({ reducedMotion: 'no-preference' })
    await openSite(page)
    await scrollTopTo(page, '#orbita [data-orbit-stage]', 1.15)
    await expect(stage).toHaveAttribute('data-orbit', 'ready', { timeout: 10_000 })
    await scrollTopTo(page, '#orbita [data-orbit-stage]', 0.2)
    await expect(stage).toHaveAttribute('data-orbit', 'run')
    await expect.poll(() => orbitTurning(page), { timeout: 6_000 }).toBe(22)
    await expect(stage.getByRole('button', { name: 'Pausar a órbita' })).toBeVisible()
    expect(await orbitSectionHeight(page), 'a mesma altura parada e girando').toBe(stillHeight)
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), 'a órbita larga não faz a página rolar para o lado').toBeLessThanOrEqual(0)
  })

  test('Em ação: as cinco situações tocam até o cartão e terminam com o toque (390 px)', async ({ page }) => {
    test.setTimeout(150_000)
    await fiveScenes(page)
  })

  test('as âncoras do rodapé param no mesmo lugar, logo abaixo das pílulas (5 vezes cada)', async ({ page }) => {
    test.setTimeout(240_000)
    await openSite(page)
    await heroSettled(page)
    const footer = page.getByRole('navigation', { name: 'Rodapé' })
    for (const [name, id] of NAV_ANCHORS) {
      for (let rep = 0; rep < 5; rep++) {
        // Os links ficam no fim da página: cada vez sai de lá (e, nas ímpares, depois de um passeio pelo meio).
        if (rep % 2 === 1) await page.evaluate(() => window.scrollTo({ top: document.documentElement.scrollHeight / 2, behavior: 'instant' }))
        await page.evaluate(() => window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' }))
        await scrollQuiet(page)
        await footer.getByRole('link', { name, exact: true }).click()
        await expect(page).toHaveURL(new RegExp(`#${id}$`))
        const where = `${name} (#${id}), vez ${rep + 1}`
        await expect.poll(async () => Math.abs((await anchorLanding(page, id))?.delta ?? 999), { timeout: 8_000, message: where }).toBeLessThanOrEqual(ANCHOR_TOLERANCE_PX)
        await scrollQuiet(page)
        await page.waitForTimeout(1_400)
        const landed = await anchorLanding(page, id)
        expect(Math.abs(landed?.delta ?? 999), `${where}: depois de assentar`).toBeLessThanOrEqual(ANCHOR_TOLERANCE_PX)
        expect(landed?.headingTop ?? -1, `${where}: o título abaixo das pílulas`).toBeGreaterThanOrEqual(landed?.headerBottom ?? 0)
      }
    }
  })
})

// ---------- todas as larguras, e sem JavaScript ----------

test.describe('site em qualquer largura, sem sessão', () => {
  test.use({ storageState: NO_SESSION })

  test('nenhuma rolagem lateral de 360 a 1920 px, com a página inteira desenhada', async ({ page }) => {
    test.setTimeout(120_000)
    await openSite(page)
    await heroSettled(page)
    await scrollThrough(page, { step: 0.6 })
    // Todas as seções desenhadas de verdade (a classe que a própria página usa antes de um pulo de âncora): o que
    // vazasse dentro de uma seção ainda não desenhada não apareceria na medida.
    await page.evaluate(() => document.documentElement.classList.add('cv-full'))
    for (const [width, height] of [
      [360, 640],
      [390, 844],
      [430, 932],
      [768, 1024],
      [1024, 768],
      [1280, 800],
      [1366, 768],
      [1440, 900],
      [1920, 1080],
    ] as const) {
      await page.setViewportSize({ width, height })
      await page.waitForTimeout(250)
      const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
      expect(over, `rolagem lateral em ${width} px`).toBeLessThanOrEqual(0)
      // O H1 continua com duas linhas, uma frase em cada.
      const lines = await siteHeading(page)
        .locator('span')
        .evaluateAll((spans) => spans.map((span) => new Set(Array.from(span.getClientRects()).filter((r) => r.width > 1).map((r) => Math.round(r.top))).size))
      expect(lines, `o H1 em ${width} px: uma frase por linha`).toEqual([1, 1])
    }
  })

  test('fora da tela, nada anima em "A Luvela em ação", na órbita e na vitrine, nem chama requestAnimationFrame', async ({ page }) => {
    test.setTimeout(120_000)
    await countInPage(page)
    await openSite(page)
    await heroSettled(page)
    // A página inteira passa pela tela uma vez: a ilha hidrata, a órbita entra e gira, a vitrine liga e troca.
    await scrollThrough(page, { step: 0.4, pauseMs: 400 })
    await expect(orbitStage(page)).toHaveAttribute('data-orbit', /^(run|spin)$/)
    await expect(showcase(page)).toHaveAttribute('data-auto', /^(run|hold)$/)
    for (const where of ['no topo', 'no fim'] as const) {
      if (where === 'no fim') await page.evaluate(() => window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' }))
      await page.waitForTimeout(1_500)
      await expect(orbitStage(page)).toHaveAttribute('data-orbit-off', '')
      await expect(showcase(page)).toHaveAttribute('data-auto', 'hold')
      for (const id of ['#acao', '#orbita', '#tudo']) {
        expect((await animationsIn(page, id)).filter((a) => a.state === 'running'), `${id}: nada rodando ${where}`).toEqual([])
      }
      const before = (await readCounters(page)).raf
      await page.waitForTimeout(3_000)
      expect((await readCounters(page)).raf - before, `chamadas de requestAnimationFrame em 3 s, ${where}`).toBe(0)
    }
  })
})

test.describe('site sem JavaScript', () => {
  test.use({ storageState: NO_SESSION, javaScriptEnabled: false })

  test('a mesma página pronta: o herói assentado, a conversa terminada, a lua cheia, o envelope aberto e nenhum controle morto à vista', async ({ page }) => {
    await page.goto('/')
    await expect(siteHeading(page)).toBeVisible()
    // O herói: a composição parada, sem esperar script nenhum.
    const stage = heroStage(page)
    await expect(stage).toHaveAttribute('data-engine', 'static')
    await expect(stage.locator('[data-hero-system]')).toBeVisible()
    await expect(heroCards(page)).toHaveCount(5)
    for (const card of await heroCards(page).all()) await expect(card).toHaveCSS('opacity', /^(1|0\.8)$/)
    await expect(stage.locator('canvas')).toHaveCount(0)
    // Nenhum controle que só funciona com o script aparece (o seletor, os de ver de novo, o interruptor, "Me contar").
    const jsOnly = page.locator('[data-js-only]')
    expect(await jsOnly.count()).toBeGreaterThanOrEqual(5)
    for (const control of await jsOnly.all()) await expect(control).toBeHidden()
    await expect(page.getByRole('button', { name: /Ver a (cena|animação) de novo|Me contar|Lida|Papel/ })).toHaveCount(0)
    await expect(scenePicker(page)).toHaveCount(0)
    // A conversa terminada, sem botões no cartão.
    const acao = acaoStage(page)
    await expect(acao).toHaveAttribute('data-state', 'final')
    await expect(acao.locator('[data-acao-confirm], [data-acao-decline]')).toHaveCount(0)
    await expect(phone(page, 'dono')).toContainText('Horário marcado: Marina, sex., 14h')
    await expect(phone(page, 'cliente')).toContainText('Prontinho, Marina!')
    await expect(acao.getByRole('status')).toHaveText('Você só confirma. O resto ela faz.')
    // A lua com as cinco informações; o envelope aberto (`--p` em descanso); cada peça no lugar.
    await expect(page.locator('#cerebro [data-moon]')).toHaveAttribute('data-facts', '5')
    await expect(page.locator('#cerebro [data-fact] [data-fact-text]')).toHaveText(FACTS)
    await expect(page.locator('#cerebro [data-off]')).toHaveCount(0)
    const scrubs = await page.locator('[data-scrub]').evaluateAll((els) => els.map((el) => `${el.getAttribute('data-scrub')}=${Number.parseFloat(getComputedStyle(el).getPropertyValue('--p'))}`))
    expect(scrubs.sort()).toEqual(['hero=0', 'open=1', 'rise=1'])
    await page.locator('#comecar [data-envelope]').scrollIntoViewIfNeeded()
    await expect(page.locator('#comecar [data-envelope-card] svg[data-robot]')).toBeVisible()
    // As perguntas abrem sozinhas (são <details>), e a caixa do Começar leva ao cadastro sem mandar o texto na URL.
    const question = page.locator('#perguntas details').nth(1)
    await question.locator('summary').click()
    await expect(question).toHaveAttribute('open', '')
    await chatBox(page).fill(PROMPT)
    await chatSection(page).getByRole('button', { name: 'Continuar para criar a conta' }).click()
    await page.waitForURL('**/criar-conta**')
    expect(new URL(page.url()).search, 'o texto da caixa não vai na URL').toBe('')
  })

  test('a vitrine é uma lista que rola para o lado, com as seis tarefas alcançáveis, e a órbita fica parada com as onze', async ({ page }) => {
    await page.goto('/')
    await expect(siteHeading(page)).toBeVisible()
    await page.evaluate(() => document.documentElement.classList.add('cv-full'))
    // Vitrine: a primeira tarefa no centro, a barra de rolagem nativa, nenhum controle morto (setas, planetas, pausar).
    const tudo = page.locator('#tudo')
    const track = showcaseTrack(page)
    const slides = track.locator(':scope > li')
    await expect(slides).toHaveCount(6)
    await expect(slides.locator('h3')).toHaveText(TASKS.map((task) => task.title))
    await expect(tudo.getByRole('button')).toHaveCount(0)
    await expect(tudo.locator('.vt__bar')).toBeHidden()
    await expect(showcase(page)).not.toHaveAttribute('data-auto')
    await track.scrollIntoViewIfNeeded()
    const geometry = await track.evaluate((el) => {
      const box = el.getBoundingClientRect()
      const first = el.querySelector(':scope > li')!.getBoundingClientRect()
      return {
        overflow: getComputedStyle(el).overflowX,
        scrollbar: getComputedStyle(el).scrollbarWidth,
        room: el.scrollWidth - el.clientWidth,
        offCentre: Math.abs(first.left + first.width / 2 - (box.left + box.width / 2)),
      }
    })
    expect(geometry.overflow).toBe('auto')
    expect(geometry.scrollbar, 'a barra de rolagem nativa à vista').not.toBe('none')
    expect(geometry.room, 'a lista rola para o lado').toBeGreaterThan(0)
    expect(geometry.offCentre, 'a primeira tarefa no centro').toBeLessThanOrEqual(2)
    for (const [i, task] of TASKS.entries()) {
      // Rolando a lista (como a barra faz), cada tarefa chega ao centro, com o título e as duas linhas à vista.
      const off = await track.evaluate((el, n) => {
        const li = el.querySelectorAll<HTMLElement>(':scope > li')[n]
        el.scrollLeft = li.offsetLeft - (el.clientWidth - li.offsetWidth) / 2
        const box = el.getBoundingClientRect()
        const r = li.getBoundingClientRect()
        return Math.max(box.left - r.left, r.right - box.right)
      }, i)
      expect(off, `${task.title}: inteira dentro da lista`).toBeLessThanOrEqual(1)
      await expect(slides.nth(i).locator('h3')).toBeVisible()
      await expect(slides.nth(i).locator('h3')).toBeInViewport()
    }
    // Órbita: a versão parada, com as onze à vista e sem o botão.
    const pills = orbitStage(page).locator('[data-orbit-pills] .lv-pill')
    await expect(pills).toHaveText([...ORBIT_NAMES])
    for (const pill of await pills.all()) await expect(pill).toBeVisible()
    await expect(orbitStage(page)).not.toHaveAttribute('data-orbit')
    await expect(page.locator('#orbita').getByRole('button')).toHaveCount(0)
  })
})

test.describe('site sem JavaScript, no celular (390 px)', () => {
  test.use({ storageState: NO_SESSION, javaScriptEnabled: false, viewport: { width: 390, height: 844 } })

  test('a órbita parada mostra as onze em fileiras dentro do palco, e a vitrine rola para o lado', async ({ page }) => {
    await page.goto('/')
    await expect(siteHeading(page)).toBeVisible()
    await page.evaluate(() => document.documentElement.classList.add('cv-full'))
    const stage = orbitStage(page)
    await stage.scrollIntoViewIfNeeded()
    const pills = stage.locator('[data-orbit-pills] .lv-pill')
    await expect(pills).toHaveText([...ORBIT_NAMES])
    for (const pill of await pills.all()) await expect(pill).toBeInViewport({ ratio: 1 })
    const out = await stage.evaluate((el) => {
      const box = el.getBoundingClientRect()
      return Array.from(el.querySelectorAll('.lv-pill')).flatMap((pill) => {
        const r = pill.getBoundingClientRect()
        return r.left < box.left - 1 || r.right > box.right + 1 || r.top < box.top - 1 || r.bottom > box.bottom + 1 ? [pill.textContent ?? ''] : []
      })
    })
    expect(out, 'cada pílula dentro do palco').toEqual([])
    await expect(stage.locator('[data-orbit-planet]')).toBeHidden()
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0)
    // A vitrine: a lista rola e nenhum controle morto aparece.
    await expect(page.locator('#tudo').getByRole('button')).toHaveCount(0)
    expect(await showcaseTrack(page).evaluate((el) => el.scrollWidth - el.clientWidth)).toBeGreaterThan(0)
  })
})

// ---------- menos movimento ----------

test.describe('site com menos movimento', () => {
  test.use({ storageState: NO_SESSION, reducedMotion: 'reduce' })

  test('a versão parada: o herói pronto, a cena terminada sem botões, a lua cheia, o envelope aberto e nada animando', async ({ page }) => {
    test.setTimeout(120_000)
    await countInPage(page)
    await openSite(page)
    const stage = heroStage(page)
    await page.waitForTimeout(2_500)
    // Sem motor de partículas: a composição parada (planeta, órbitas e os cinco cartões), sem céu, sem ver de novo.
    await expect(stage).toHaveAttribute('data-engine', 'static')
    await expect(stage.locator('canvas')).toHaveCount(0)
    await expect(stage.locator('[data-hero-sky]')).toBeHidden()
    await expect(stage.locator('[data-hero-system]')).toBeVisible()
    await expect(heroCards(page)).toHaveCount(5)
    for (const card of await heroCards(page).all()) await expect(card).toHaveCSS('opacity', /^(1|0\.8)$/)
    expect(await heroCardsOutside(page)).toEqual([])
    await expect(hero(page).getByRole('button', { name: 'Ver a animação de novo' })).toBeHidden()
    expect(await stage.evaluate((el) => (el as HTMLElement).dataset.phase ?? 'sem história')).not.toBe('playing')

    await scrollThrough(page, { step: 0.6, backToTop: false })
    // `--p` em descanso em cada peça que acompanharia a rolagem: 0 no herói, 1 nas outras (celulares no lugar, envelope aberto).
    const scrubs = await page.locator('[data-scrub]').evaluateAll((els) => els.map((el) => `${el.getAttribute('data-scrub')}=${Number.parseFloat(getComputedStyle(el).getPropertyValue('--p'))}`))
    expect(scrubs.sort()).toEqual(['hero=0', 'open=1', 'rise=1'])
    // A cena 1 terminada: sem botões no cartão, sem ver de novo; o seletor troca conversas prontas, na hora.
    const acao = acaoStage(page)
    await expect(acao).toHaveAttribute('data-state', 'final')
    await expect(acao).toHaveAttribute('data-scene', 'horario')
    await expect(acao.locator('[data-acao-confirm], [data-acao-decline]')).toHaveCount(0)
    await expect(acao.getByRole('button', { name: 'Ver a cena de novo' })).toBeHidden()
    await expect(acao.getByRole('status')).toHaveText('Você só confirma. O resto ela faz.')
    await expect(phone(page, 'dono')).toContainText('Horário marcado: Marina, sex., 14h')
    await pickScene(page, 'pix')
    await expect(acao).toHaveAttribute('data-scene', 'pix')
    await expect(acao).toHaveAttribute('data-state', 'final')
    await expect(phone(page, 'dono')).toContainText('Pix recebido: R$ 180,00')
    await expect(acao.locator('[data-acao-confirm], [data-acao-decline]')).toHaveCount(0)
    await expect(acao.getByRole('status')).toHaveText('Você só confirma. O resto ela faz.')
    // A lua cheia com as cinco informações, nada escondido à espera de entrada.
    const cerebro = page.locator('#cerebro')
    await expect(cerebro.locator('[data-moon]')).toHaveAttribute('data-facts', '5')
    await expect(cerebro.locator('[data-moon] figcaption')).toHaveText('Cérebro · 5 informações')
    await expect(cerebro.locator('[data-fact] [data-fact-text]')).toHaveText(FACTS)
    await expect(cerebro.locator('[data-off]')).toHaveCount(0)
    // "Me contar" faz o mesmo, na hora.
    await cerebro.getByRole('button', { name: 'Me contar' }).scrollIntoViewIfNeeded()
    await expect(async () => {
      await cerebro.getByRole('button', { name: 'Me contar' }).click({ timeout: 1_000 })
      await expect(cerebro.locator('[data-moon]')).toHaveAttribute('data-facts', '6', { timeout: 1_000 })
    }).toPass({ timeout: 10_000 })
    await expect(cerebro.locator('[data-fact] [data-fact-text]')).toHaveText([...FACTS, 'Sábado, das 9h às 13h.'])
    // O envelope aberto, com o rosto à vista.
    await page.locator('#comecar [data-envelope]').scrollIntoViewIfNeeded()
    await expect(page.locator('#comecar [data-envelope-card] svg[data-robot]')).toBeVisible()

    // Nenhuma animação ou transição passando de 10 ms (a versão parada vale para a página inteira), e nenhum laço.
    await page.waitForTimeout(800)
    expect(await animationsLeft(page, true)).toEqual([])
    expect(await dustProblems(page)).toEqual([])
    const before = (await readCounters(page)).raf
    await page.waitForTimeout(3_000)
    expect((await readCounters(page)).raf - before, 'chamadas de requestAnimationFrame em 3 s de página parada').toBe(0)
  })

  test('a vitrine não troca sozinha (as setas ainda andam) e a órbita fica parada, com as onze à vista e sem botão', async ({ page }) => {
    await openSite(page)
    await toShowcase(page)
    const root = showcase(page)
    await expect(root).toHaveAttribute('data-auto', 'none')
    await expect(root.locator('button[data-vitrine-auto]')).toBeHidden()
    const at = await currentTask(page)
    await page.waitForTimeout(6_500)
    expect(await currentTask(page), 'com menos movimento, nada troca sozinho').toBe(at)
    // Andar continua possível, sem órbita: os vizinhos não encolhem.
    await root.getByRole('button', { name: 'Próxima tarefa' }).click()
    await settledOn(page, at + 1)
    const scales = await showcaseTrack(page)
      .locator(':scope > li .vt__float')
      .evaluateAll((els) => els.map((el) => el.getBoundingClientRect().width / (el as HTMLElement).offsetWidth))
    expect(Math.max(...scales) - Math.min(...scales), 'sem a órbita, cada objeto na mesma escala').toBeLessThan(0.02)

    const stage = orbitStage(page)
    await scrollTopTo(page, '#orbita [data-orbit-stage]', 0.25)
    await page.waitForTimeout(800)
    await expect(stage).not.toHaveAttribute('data-orbit')
    await expect(stage.locator('button[data-orbit-toggle]')).toBeHidden()
    const pills = stage.locator('[data-orbit-pills] .lv-pill')
    await expect(pills).toHaveText([...ORBIT_NAMES])
    for (const pill of await pills.all()) await expect(pill).toBeVisible()
    expect((await animationsIn(page, '#orbita')).filter((a) => a.name.startsWith('orb-')), 'nenhuma animação da órbita').toEqual([])
    expect(await orbitDrift(page, 1_500), 'nenhuma pílula anda').toBeLessThanOrEqual(1)
  })
})

// ---------- a vitrine: o build público, servido como arquivos ----------

test.describe('vitrine (o build público, servido como arquivos)', () => {
  test.use({ storageState: NO_SESSION })

  let vitrine: Vitrine

  test.beforeAll(async () => {
    test.setTimeout(300_000)
    vitrine = await openVitrine()
  })

  test.afterAll(async () => {
    await vitrine?.stop()
  })

  /** Abre a vitrine com tudo vigiado: a rede (o que sai da origem é cortado e anotado) e os contadores da página. */
  async function openWatched(page: Page): Promise<RequestWatch> {
    await page.route('**/*', (route) => {
      const url = route.request().url()
      return url.startsWith(`${vitrine.origin}/`) || url.startsWith('data:') || url.startsWith('blob:') ? route.continue() : route.abort()
    })
    const watch = watchRequests(page, vitrine.origin)
    await countInPage(page)
    await openSite(page, vitrine.origin)
    return watch
  }

  /** Depois de qualquer passeio: nada saiu da origem, nada falhou, nada foi guardado, nenhum cookie. */
  async function expectSelfContained(page: Page, watch: RequestWatch): Promise<void> {
    expect(watch.foreign, 'nenhum pedido saiu da origem').toEqual([])
    expect(watch.failed, 'nenhum pedido falhou').toEqual([])
    expect(watch.css, 'nenhuma folha de estilo pedida à parte').toEqual([])
    expect(watch.setCookie, 'nenhuma resposta com Set-Cookie').toEqual([])
    expect(vitrine.hits.filter((hit) => hit.status !== 200), 'o servidor de arquivos respondeu 200 a tudo').toEqual([])
    const counters = await readCounters(page)
    expect(counters.storage, 'nenhuma escrita no armazenamento do navegador').toEqual([])
    expect(counters.cookies, 'nenhuma escrita em document.cookie').toEqual([])
    expect(counters.csp, 'nenhuma violação da Content-Security-Policy do app').toEqual([])
    const kept = await page.evaluate(() => ({ cookie: document.cookie, session: sessionStorage.length, local: localStorage.length }))
    expect(kept).toEqual({ cookie: '', session: 0, local: 0 })
    expect(await page.context().cookies(), 'nenhum cookie no navegador').toEqual([])
    await expect(page.locator('[data-hydration-error]')).toHaveCount(0)
  }

  test('a pasta é completa e não fala de conta: sem /entrar nem /criar-conta, com robots.txt e sitemap.xml', async ({ page }) => {
    const html = fs.readFileSync(path.join(vitrine.dir, 'index.html'), 'utf8')
    expect(html, 'index.html sem link de conta').not.toMatch(/\/entrar|\/criar-conta/)
    expect(html).toContain('data-site-mode="vitrine"')
    const scripts = fs.readdirSync(path.join(vitrine.dir, 'assets')).filter((file) => file.endsWith('.js'))
    expect(scripts.length).toBeGreaterThan(5)
    for (const file of scripts) {
      const source = fs.readFileSync(path.join(vitrine.dir, 'assets', file), 'utf8')
      expect(source, `assets/${file} sem link de conta`).not.toMatch(/\/entrar|\/criar-conta/)
      // O primeiro pedido e a segunda visita não existem na vitrine: nada no pacote guarda coisa alguma.
      expect(source, `assets/${file} sem as chaves do armazenamento`).not.toMatch(/site:prompt|site:intro/)
    }
    for (const file of ['favicon.ico', 'favicon.svg', 'apple-touch-icon-180x180.png', 'og-image.png', 'robots.txt', 'sitemap.xml']) {
      expect(fs.existsSync(path.join(vitrine.dir, file)), `${file} na pasta`).toBe(true)
    }
    for (const file of ['sw.js', 'manifest.webmanifest', 'site.html']) expect(fs.existsSync(path.join(vitrine.dir, file)), `${file} não existe na vitrine`).toBe(false)

    const robots = await page.request.get(`${vitrine.origin}/robots.txt`)
    expect(robots.status()).toBe(200)
    expect(await robots.text()).toContain(`Sitemap: ${VITRINE_URL}sitemap.xml`)
    expect(await robots.text()).toMatch(/User-agent: \*\s+Allow: \//)
    const sitemap = await page.request.get(`${vitrine.origin}/sitemap.xml`)
    expect(sitemap.status()).toBe(200)
    expect((await sitemap.text()).match(/<loc>[^<]+<\/loc>/g)).toEqual([`<loc>${VITRINE_URL}</loc>`])
    const image = await page.request.get(`${vitrine.origin}/og-image.png`)
    expect(image.status()).toBe(200)
    expect(image.headers()['content-type']).toBe('image/png')
    for (const response of [robots, sitemap, image]) expect(response.headers()['set-cookie']).toBeUndefined()
  })

  test('sem conta em lugar nenhum: "Abre em breve" duas vezes (nunca link nem botão) e "Ver a Luvela em ação" leva à cena', async ({ page }) => {
    const watch = await openWatched(page)
    await expect(page.locator('main')).toHaveAttribute('data-site-mode', 'vitrine')
    // O endereço público no <head>.
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', VITRINE_URL)
    await expect(page.locator('meta[property="og:url"]')).toHaveAttribute('content', VITRINE_URL)
    await expect(page.locator('meta[property="og:image"]')).toHaveAttribute('content', `${VITRINE_URL}og-image.png`)
    await expect(page.locator('meta[name="description"]')).toHaveAttribute('content', /Uma IA que pede o seu ok\.$/)
    await expect(page.locator('link[rel="manifest"]')).toHaveCount(0)

    // As mesmas nove seções, sem a pílula da conta.
    expect(await page.locator('main > section').evaluateAll((sections) => sections.map((s) => s.id))).toEqual([...SECTION_IDS])
    await expect(page.locator('a[href*="entrar"], a[href*="criar-conta"]')).toHaveCount(0)
    await expect(page.getByRole('link', { name: /Entrar|Criar conta/ })).toHaveCount(0)
    await expect(page.getByRole('button', { name: /Entrar|Criar conta/ })).toHaveCount(0)
    await expect(page.getByRole('textbox')).toHaveCount(0)
    await expect(page.locator('form, input, textarea, select')).toHaveCount(0)
    await expect(page.locator('#instalar')).toHaveCount(0)
    await expect(page.locator('#perguntas details')).toHaveCount(7)
    // Todo link da página é uma âncora dela mesma.
    const hrefs = await page.locator('a[href]').evaluateAll((links) => links.map((a) => a.getAttribute('href') ?? ''))
    expect(hrefs.filter((href) => !href.startsWith('#'))).toEqual([])

    // "Abre em breve": no herói e no Começar, e só. Nunca um link, nunca um botão, nunca focável.
    const status = page.getByText('Abre em breve', { exact: true })
    await expect(status).toHaveCount(2)
    expect(
      await status.evaluateAll((els) =>
        els.map((el) => `${el.closest('section')?.id}:${el.closest('a, button, summary, [role="button"], [role="link"], [onclick], [tabindex]:not([tabindex="-1"])') ? 'clicável' : 'texto'}:${el.tagName.toLowerCase()}`),
      ),
    ).toEqual(['inicio:texto:span', 'comecar:texto:span'])
    await expect(page.locator('[data-status]')).toHaveCount(2)
    for (const pill of await page.locator('[data-status]').all()) await expect(pill).not.toHaveCSS('cursor', 'pointer')
    await expect(page.getByRole('link', { name: /Abre em breve/ })).toHaveCount(0)
    await expect(page.getByRole('button', { name: /Abre em breve/ })).toHaveCount(0)
    await expect(page.getByRole('heading', { level: 2, name: 'Pode deixar, eu fico de olho.' })).toHaveCount(1)

    await heroSettled(page)
    await expectIdle(page)

    // "Ver a Luvela em ação" (herói) rola até a seção, que para no lugar de sempre.
    const watchLink = hero(page).getByRole('link', { name: 'Ver a Luvela em ação' })
    await expect(watchLink).toHaveAttribute('href', '#acao')
    await watchLink.click()
    await expect(page).toHaveURL(/#acao$/)
    await expect.poll(async () => Math.abs((await anchorLanding(page, 'acao'))?.delta ?? 999), { timeout: 8_000 }).toBeLessThanOrEqual(ANCHOR_TOLERANCE_PX)
    await expect(page.locator('#acao-titulo')).toBeInViewport()

    await scrollThrough(page, { step: 0.6, backToTop: false })
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0)
    expect(await copyProblems(page, 2)).toEqual([])
    await page.waitForTimeout(600)
    expect(await dustProblems(page, vitrine.origin)).toEqual([])
    await expect(lights(page)).toHaveCount(3)
    await expect(chatSection(page).getByRole('link', { name: 'Ver a Luvela em ação' })).toHaveAttribute('href', '#acao')
    await expectSelfContained(page, watch)
  })

  test('o passeio inteiro pela vitrine: a cena espera, um toque termina, sem o ok ela não faz, e nada sai da página', async ({ page }) => {
    test.setTimeout(150_000)
    const watch = await openWatched(page)
    await firstSceneWaits(page)
    await oneTapFinishes(page)
    await withoutTheOkNothingHappens(page)
    // Outra situação, a nota e o Cérebro, o envelope no fim.
    await pickScene(page, 'pix')
    const stage = acaoStage(page)
    await expect(stage).toHaveAttribute('data-state', 'waiting', { timeout: 10_000 })
    await stage.locator('[data-acao-confirm]').click()
    await expect(stage).toHaveAttribute('data-state', 'done', { timeout: 12_000 })
    await scrollThrough(page, { step: 0.6, backToTop: false })
    const read = page.locator('#tudo').getByRole('button', { name: 'Lida' })
    await read.scrollIntoViewIfNeeded()
    // O toque traz a tarefa 04 para o centro da vitrine; repete se a lista ainda assentava no encaixe.
    await expect(async () => {
      await read.click()
      await expect(read).toHaveAttribute('aria-pressed', 'true', { timeout: 1_000 })
    }).toPass({ timeout: 10_000 })
    await expect.poll(() => currentTask(page)).toBe(3)
    // A órbita também gira no build público (o ponteiro longe do palco: em cima dele, ela pausa).
    await page.mouse.move(1, 1)
    await scrollTopTo(page, '#orbita [data-orbit-stage]', 0.3)
    await expect(orbitStage(page)).toHaveAttribute('data-orbit', /^(run|spin)$/)
    await expect.poll(() => orbitTurning(page), { timeout: 6_000 }).toBe(22)
    const tell = page.locator('#cerebro').getByRole('button', { name: 'Me contar' })
    await tell.scrollIntoViewIfNeeded()
    await tell.click()
    await expect(page.locator('#cerebro [data-moon]')).toHaveAttribute('data-facts', '6')
    await page.locator('#perguntas details summary').nth(2).click()
    await scrollTopTo(page, '#comecar [data-envelope]', 0.3)
    await expect.poll(() => page.locator('#comecar [data-envelope]').evaluate((el) => Number.parseFloat(getComputedStyle(el).getPropertyValue('--p')))).toBe(1)
    await page.getByRole('navigation', { name: 'Rodapé' }).getByRole('link', { name: 'Planos', exact: true }).click()
    await expect.poll(async () => Math.abs((await anchorLanding(page, 'planos'))?.delta ?? 999), { timeout: 8_000 }).toBeLessThanOrEqual(ANCHOR_TOLERANCE_PX)
    await page.waitForTimeout(1_500)
    expect(await animationsLeft(page)).toEqual([])
    await expectSelfContained(page, watch)
  })
})

// ---------- com sessão ----------

test.describe('com sessão', () => {
  test.use({ storageState: STORAGE_STATE })

  test('"/" mostra o app, não o site; /entrar e /criar-conta levam ao Início', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByRole('heading', { level: 1, name: /^Oi, .+! Como posso ajudar\?$/ })).toBeVisible()
    await expect(siteHeading(page)).toHaveCount(0)
    await expect(page).toHaveTitle('Início · Luvela')
    for (const route of ['/entrar', '/criar-conta']) {
      await page.goto(route)
      await expect(page.getByRole('heading', { level: 1, name: /^Oi, .+! Como posso ajudar\?$/ })).toBeVisible()
      await expect(page).toHaveURL(/\/$/)
    }
  })
})
