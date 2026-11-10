// O site de apresentação em "/" (docs/MIRA_SITE.md, anexo A.4). Projeto "site": erro no console, aviso do React ou
// resposta 5xx reprova (support/fixtures.ts, strictConsole). A acessibilidade e o layout do site nas três larguras
// ficam na matriz do projeto "a11y" (a11y.e2e.ts).
import type { Page, Response } from '@playwright/test'
import { newAccount } from './support/account.ts'
import { chatLog, miraReplies } from './support/app.ts'
import { STORAGE_STATE } from './support/env.ts'
import { expect, test } from './support/fixtures.ts'
import { chatBox, chatSection, hero, heroStage, openSite, scrollThrough, siteHeading, siteNav } from './support/site.ts'

const HANDOFF_KEY = 'site:prompt'
const PROMPT = 'Me lembre de pagar a conta de luz dia 20 às 10h'

/** Respostas com erro (4xx ou 5xx) de arquivos do próprio site: fonte, script, ícone que faltou. */
function watchFailures(page: Page): string[] {
  const failures: string[] = []
  page.on('response', (response: Response) => {
    if (response.status() >= 400) failures.push(`${response.status()} ${response.request().method()} ${response.url()}`)
  })
  page.on('requestfailed', (request) => {
    // Navegar para o app no meio de um carregamento cancela pedidos do site: isso não é falha.
    if (!/ERR_ABORTED/.test(request.failure()?.errorText ?? '')) failures.push(`falhou ${request.url()} ${request.failure()?.errorText}`)
  })
  return failures
}

test.describe('site em / sem sessão', () => {
  test.use({ storageState: { cookies: [], origins: [] } })

  test('o servidor entrega o site em /, com CSP, sem cache e com Vary: Cookie', async ({ page }) => {
    const response = await page.goto('/')
    expect(response?.status()).toBe(200)
    const headers = response?.headers() ?? {}
    expect(headers['cache-control']).toBe('no-cache')
    expect(headers.vary).toMatch(/cookie/i)
    expect(headers['content-security-policy']).toContain("default-src 'self'")
    await expect(siteHeading(page)).toBeVisible()
    // Uma página só: um H1, o "Pular para o conteúdo" primeiro e o <main> com as seções na ordem do mapa (seção 3).
    await expect(page.getByRole('heading', { level: 1 })).toHaveCount(1)
    const ids = await page.locator('main > section').evaluateAll((sections) => sections.map((s) => s.id))
    expect(ids).toEqual(['inicio', 'por-que', 'para-quem', 'como-funciona', 'numeros', 'conexoes', 'confianca', 'planos', 'perguntas', 'comecar'])
  })

  test('herói: navegação, botões da conta e a animação até o rosto, com Pausar e Ver de novo', async ({ page }) => {
    await openSite(page)
    const nav = siteNav(page)
    await expect(nav.getByRole('link', { name: 'Entrar' })).toHaveAttribute('href', '/entrar')
    await expect(nav.getByRole('link', { name: /^Criar conta/ })).toHaveAttribute('href', '/criar-conta')
    await expect(hero(page).getByRole('link', { name: 'Criar conta grátis' })).toHaveAttribute('href', '/criar-conta')
    await expect(hero(page).getByRole('link', { name: 'Ver como funciona' })).toHaveAttribute('href', '#como-funciona')

    const stage = heroStage(page)
    // O motor liga depois da primeira pintura: WebGL ou Canvas 2D (o celular usa o 2D).
    await expect(stage).toHaveAttribute('data-engine', /^(webgl|canvas2d)$/, { timeout: 15_000 })
    await expect(stage).toHaveAttribute('data-step', 'empresa', { timeout: 15_000 })
    await expect(stage).toHaveAttribute('data-step', 'nexo', { timeout: 15_000 })
    await expect(stage).toHaveAttribute('data-step', 'rosto', { timeout: 15_000 })
    await expect(stage).toHaveAttribute('data-phase', 'face', { timeout: 5_000 })
    // O cumprimento digitado: a IA diz que é IA.
    await expect(stage.locator('[data-hero="bubble"]')).toContainText(/uma IA\.$/, { timeout: 8_000 })

    // Pausar congela (WCAG 2.2.2) e Ver de novo recomeça do começo.
    const pause = hero(page).getByRole('button', { name: 'Pausar animação' })
    await expect(pause).toHaveAttribute('aria-pressed', 'false')
    await pause.click()
    await expect(pause).toHaveAttribute('aria-pressed', 'true')
    await pause.click()
    await expect(pause).toHaveAttribute('aria-pressed', 'false')
    const replay = hero(page).getByRole('button', { name: 'Ver de novo', exact: true })
    await expect(replay).toBeVisible()
    await replay.click()
    await expect(stage).toHaveAttribute('data-step', 'pontos')
    await expect(stage).toHaveAttribute('data-step', 'empresa', { timeout: 15_000 })

    // Rolar para baixo durante a animação pula para o rosto.
    await page.evaluate(() => window.scrollTo({ top: document.querySelector('#inicio')!.getBoundingClientRect().height * 0.6, behavior: 'instant' }))
    await expect(stage).toHaveAttribute('data-phase', 'face', { timeout: 5_000 })
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }))

    // O rosto é um botão: cada toque, uma frase (a 1ª fala do Cérebro).
    await hero(page).getByRole('button', { name: /^Ouvir outra frase/ }).click()
    await expect(stage.locator('[data-hero="bubble"]')).toContainText('Você me conta uma vez')
  })

  test('as âncoras da navegação levam à seção certa, logo abaixo das pílulas', async ({ page }, testInfo) => {
    test.skip(testInfo.project.use.viewport?.width !== undefined && testInfo.project.use.viewport.width < 1200, 'a pílula dos links só aparece a partir de 1200 px')
    await openSite(page)
    for (const [name, id] of [
      ['Planos', 'planos'],
      ['Perguntas', 'perguntas'],
      ['Como funciona', 'como-funciona'],
    ] as const) {
      await siteNav(page).getByRole('link', { name }).click()
      await expect(page).toHaveURL(new RegExp(`#${id}$`))
      const heading = page.locator(`#${id}-titulo`)
      // O rótulo e o título ficam à vista (não escondidos sob as pílulas do topo).
      await expect.poll(async () => (await page.locator(`#${id}`).boundingBox())?.y ?? 9999, { timeout: 5_000 }).toBeLessThan(140)
      if (await heading.isVisible()) await expect(heading).toBeInViewport()
    }
  })

  test('a página inteira: rolar até o fim liga tudo sem erro, sem rolagem lateral e sem arquivo faltando', async ({ page }) => {
    const failures = watchFailures(page)
    await openSite(page)
    await scrollThrough(page)
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0)
    // As fontes do próprio site carregaram (CSP 'self', nada de CDN).
    const fonts = await page.evaluate(() => [...document.fonts].filter((f) => f.status === 'loaded').map((f) => f.family))
    expect(fonts.join(' ')).toMatch(/Newsreader/)
    expect(fonts.join(' ')).toMatch(/Plus Jakarta Sans/)
    // Só "em breve" para o que ainda não funciona (regra 1).
    const conexoes = page.locator('#conexoes')
    for (const name of ['WhatsApp Business', 'Pix e boleto', 'Google Maps']) {
      await expect(conexoes.locator('[data-nexo-soon]').filter({ hasText: name })).toContainText(/Em breve/i)
    }
    expect(failures).toEqual([])
  })

  test('passagem: o pedido escrito no chat do site vai para o cadastro e abre a conversa (sem a IA antes, sem a URL)', async ({ page }) => {
    const requests: string[] = []
    page.on('request', (r) => {
      if (new URL(r.url()).pathname.startsWith('/api/')) requests.push(`${r.method()} ${new URL(r.url()).pathname}`)
    })
    await openSite(page)
    const box = chatBox(page)
    await box.scrollIntoViewIfNeeded()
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
    await expect(miraReplies(page).first()).toBeVisible({ timeout: 30_000 })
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

  test('chat do site: enviar vazio avisa e devolve o foco; uma sugestão só põe o texto na caixa', async ({ page }) => {
    await openSite(page)
    const section = chatSection(page)
    const box = chatBox(page)
    await box.scrollIntoViewIfNeeded()
    await section.getByRole('button', { name: 'Continuar para criar a conta' }).click()
    await expect(section.getByRole('status').filter({ hasText: 'Escreva um pedido ou escolha uma sugestão.' })).toBeVisible()
    await expect(box).toBeFocused()
    await expect(page).toHaveURL(/\/$/)
    await section.getByRole('group', { name: 'Sugestões' }).getByRole('button', { name: 'Anotar nosso horário' }).click()
    await expect(box).toHaveValue('Anote nosso horário: de segunda a sexta, das 8h às 18h')
    await expect(box).toBeFocused()
    await expect(page).toHaveURL(/\/$/)
  })
})

test.describe('site com menos movimento', () => {
  test.use({ storageState: { cookies: [], origins: [] }, reducedMotion: 'reduce' })

  test('a versão parada: sem canvas, o rosto e o ministoryboard, nada animando', async ({ page }) => {
    await openSite(page)
    const stage = heroStage(page)
    await page.waitForTimeout(2_500)
    // Sem motor de partículas: o rosto parado em SVG e as quatro miniaturas com as legendas.
    await expect(stage).toHaveAttribute('data-engine', 'static')
    await expect(stage.locator('canvas')).toBeHidden()
    await expect(stage.locator('[data-hero="face"] svg[data-robot]')).toBeVisible()
    for (const caption of ['pontos soltos', 'sua empresa', 'tudo conectado']) {
      await expect(stage.getByText(caption, { exact: true }).last()).toBeVisible()
    }
    // O rosto continua trocando as frases, sem digitação.
    await hero(page).getByRole('button', { name: /^Ouvir outra frase/ }).click()
    await expect(stage.locator('[data-hero="bubble"]')).toContainText('Você me conta uma vez')

    await scrollThrough(page)
    // Nenhuma animação ou transição passando de 10 ms (as versões paradas valem para a página inteira).
    const moving = await page.evaluate(() =>
      document
        .getAnimations()
        .filter((a) => {
          const timing = a.effect?.getComputedTiming()
          const duration = typeof timing?.duration === 'number' ? timing.duration : 0
          return a.playState === 'running' && (duration > 10 || timing?.iterations === Infinity)
        })
        .map((a) => `${a.constructor.name} ${(a as CSSAnimation).animationName ?? ''} ${(a.effect as KeyframeEffect | null)?.target?.tagName ?? ''}`),
    )
    expect(moving).toEqual([])
  })
})

test.describe('com sessão', () => {
  test.use({ storageState: STORAGE_STATE })

  test('"/" mostra o app, não o site; /entrar e /criar-conta levam ao Início', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByRole('heading', { level: 1, name: /^Oi, .+! Como posso ajudar\?$/ })).toBeVisible()
    await expect(siteHeading(page)).toHaveCount(0)
    for (const path of ['/entrar', '/criar-conta']) {
      await page.goto(path)
      await expect(page.getByRole('heading', { level: 1, name: /^Oi, .+! Como posso ajudar\?$/ })).toBeVisible()
      await expect(page).toHaveURL(/\/$/)
    }
  })
})
