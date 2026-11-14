// Acessibilidade e layout em cada tela e folha principal, em 375 × 812, 768 × 1024 e 1280 × 800:
// - axe com as regras WCAG 2.0, 2.1 e 2.2 (A e AA) e as boas práticas;
// - rolagem lateral, alvos de toque abaixo de 44 px, coisas escondidas sob a barra de abas ou o botão flutuante da
//   Luvela e texto cortado em botões e títulos (support/probes.ts);
// - o nome antigo do produto ("Mira", "Íris") em qualquer título de aba, texto ou nome acessível (support/audit.ts);
// - no fim, o passeio de Tab em Início, Chat e Cérebro: o foco aparece e não some sob a barra ou o botão flutuante.
// Cada varredura vai para e2e/reports/a11y-raw/ e o resumo para e2e/reports/a11y-summary.json.
import type { Page } from '@playwright/test'
import { loadAccount, newAccount } from './support/account.ts'
import { askFromHome, assistantPanel, chatLog, launcher, openBrain, openHome, replies, setPlan, someThreadId } from './support/app.ts'
import { audit, expectFloatingButtonProbed, focusWalk } from './support/audit.ts'
import { VIEWPORTS } from './support/env.ts'
import { expect, test } from './support/fixtures.ts'
import { syntheticNfe } from './support/nfe.ts'
import {
  acaoStage,
  currentTask,
  drawWholePage,
  heroSettled,
  heroStage,
  openSite,
  orbitStage,
  scrollThrough,
  scrollToStage,
  scrollTopTo,
  showcase,
  siteFocusWalk,
} from './support/site.ts'

const HINT_KEY = 'mira-floating-hint-v1'
/** Um lembrete diferente do dos fluxos ("pagar o freelancer"), para a contagem de lá continuar exata. */
const A11Y_REMINDER = 'Me lembre de ligar para o contador amanhã às 10h'

/**
 * Telas com o botão da Luvela flutuando: espera ele aparecer antes de medir (ele entra animado) e confere que as
 * checagens de layout o enxergam (o seletor delas acha o botão pelo nome).
 */
async function withLauncher(page: Page) {
  await expect(launcher(page)).toBeVisible()
  await expectFloatingButtonProbed(page)
}

for (const [index, vp] of VIEWPORTS.entries()) {
  const phone = vp.width < 768
  const viewport = vp.name

  test.describe(`${vp.name} ${vp.width}×${vp.height}`, () => {
    test.use({ viewport: { width: vp.width, height: vp.height } })

    test.describe('sem login', () => {
      test.use({ storageState: { cookies: [], origins: [] } })

      // O site de apresentação em "/" (docs/MIRA_SITE.md; spec v2, 7.2 item 16): o topo como chega, a página inteira
      // depois de rolar (as seções abaixo da dobra só se desenham perto da tela), a cena à espera do ok e terminada, a
      // nota lida, o Cérebro depois do "Me contar", a versão parada e o passeio de Tab. Nestas varreduras o ponteiro
      // fica onde está (`pointer: 'keep'`, veja support/audit.ts) e, onde a página não foi rolada, as seções de baixo
      // são desenhadas antes (`drawWholePage`): o axe só mede o contraste do que está desenhado de verdade.
      test('Site: o topo (herói)', async ({ page }, testInfo) => {
        await openSite(page)
        await heroSettled(page)
        await drawWholePage(page)
        await audit(page, testInfo, { state: 'site: topo', viewport, pointer: 'keep' })
      })

      test('Site: a página inteira', async ({ page }, testInfo) => {
        await openSite(page)
        await heroSettled(page)
        await scrollThrough(page)
        await audit(page, testInfo, { state: 'site: pagina inteira', viewport, pointer: 'keep' })
      })

      test('Site: a cena à espera do ok e a cena terminada', async ({ page }, testInfo) => {
        await openSite(page)
        await drawWholePage(page)
        await scrollToStage(page)
        const stage = acaoStage(page)
        await expect(stage).toHaveAttribute('data-state', 'waiting', { timeout: 10_000 })
        await audit(page, testInfo, { state: 'site: cena a espera do ok', viewport, pointer: 'keep' })
        await stage.locator('[data-acao-confirm]').click()
        await expect(stage).toHaveAttribute('data-state', 'done', { timeout: 10_000 })
        await audit(page, testInfo, { state: 'site: cena terminada', viewport, pointer: 'keep' })
      })

      test('Site: a nota lida e o Cérebro depois do "Me contar"', async ({ page }, testInfo) => {
        await openSite(page)
        await scrollThrough(page, { backToTop: false })
        const read = page.locator('#tudo').getByRole('button', { name: 'Lida' })
        await read.scrollIntoViewIfNeeded()
        // A nota é a tarefa 04 da vitrine: o toque a traz para o centro (a lista ainda pode estar assentando no encaixe
        // quando o primeiro toque chega), então ele repete até o interruptor responder.
        await expect(async () => {
          await read.click()
          await expect(read).toHaveAttribute('aria-pressed', 'true', { timeout: 1_000 })
        }).toPass({ timeout: 10_000 })
        await expect(page.locator('#tudo [data-nota-face="lida"]')).toBeVisible()
        await audit(page, testInfo, { state: 'site: nota lida', viewport, pointer: 'keep' })
        const tell = page.locator('#cerebro').getByRole('button', { name: 'Me contar' })
        await tell.scrollIntoViewIfNeeded()
        await tell.click()
        await expect(page.locator('#cerebro [data-moon]')).toHaveAttribute('data-facts', '6')
        await expect(page.locator('#cerebro [data-fact-text] span')).toHaveCount(0, { timeout: 10_000 })
        await audit(page, testInfo, { state: 'site: cerebro depois do me contar', viewport, pointer: 'keep' })
      })

      test('Site: a órbita pausada e a vitrine em outra tarefa', async ({ page }, testInfo) => {
        await openSite(page)
        await drawWholePage(page)
        // A órbita: recolhida logo abaixo da tela, entra, gira e o botão a pausa.
        const stage = orbitStage(page)
        await scrollTopTo(page, '#orbita [data-orbit-stage]', 1.15)
        await expect(stage).toHaveAttribute('data-orbit', 'ready', { timeout: 10_000 })
        await scrollTopTo(page, '#orbita [data-orbit-stage]', 0.25)
        await expect(stage).toHaveAttribute('data-orbit', 'run')
        const pause = stage.getByRole('button', { name: 'Pausar a órbita' })
        await page.waitForTimeout(2_500)
        await pause.click()
        await page.mouse.move(1, 1)
        await expect(pause).toHaveAttribute('aria-pressed', 'true')
        await expect(stage).toHaveAttribute('data-orbit-paused', '')
        await audit(page, testInfo, { state: 'site: orbita pausada', viewport, pointer: 'keep' })
        // A vitrine: o planeta da terceira tarefa a traz para o centro (e para a troca sozinha).
        await page.evaluate(() => document.querySelector('#tudo [data-enhance="vitrine"]')?.scrollIntoView({ block: 'center', behavior: 'instant' }))
        await expect(showcase(page)).toHaveAttribute('data-auto', /^(run|hold)$/, { timeout: 10_000 })
        await showcase(page).getByRole('button', { name: 'Cobra no Pix' }).click()
        await page.mouse.move(1, 1)
        await expect.poll(() => currentTask(page), { timeout: 8_000 }).toBe(2)
        await expect(showcase(page)).toHaveAttribute('data-auto', 'off')
        await expect(showcase(page).getByRole('button', { name: 'Cobra no Pix' })).toHaveAttribute('aria-current', 'true')
        await audit(page, testInfo, { state: 'site: vitrine na terceira tarefa', viewport, pointer: 'keep' })
      })

      test('Site: foco pelo teclado', async ({ page }, testInfo) => {
        await openSite(page)
        await heroSettled(page)
        const { stops, problems } = await siteFocusWalk(page, testInfo, { state: 'site: foco', viewport })
        // O primeiro Tab é o "Pular para o conteúdo"; depois, a navegação.
        expect(stops[0]?.target).toContain('Pular para o conteúdo')
        expect.soft(stops.length, 'o Tab passa pela página inteira').toBeGreaterThan(30)
        expect.soft(problems, 'foco visível, à vista e fora das pílulas do topo').toEqual([])
      })

      test.describe('com menos movimento', () => {
        test.use({ reducedMotion: 'reduce' })

        test('Site: a versão parada', async ({ page }, testInfo) => {
          await openSite(page)
          await expect(heroStage(page)).toHaveAttribute('data-engine', 'static')
          await scrollThrough(page)
          await audit(page, testInfo, { state: 'site: menos movimento', viewport, pointer: 'keep' })
        })
      })

      test('Criar conta, passo 1', async ({ page }, testInfo) => {
        await page.goto('/criar-conta')
        await expect(page.getByRole('heading', { name: 'Sua conta' })).toBeVisible()
        await audit(page, testInfo, { state: 'auth: criar conta, passo 1', viewport })
      })

      test('Criar conta, passo 2', async ({ page }, testInfo) => {
        // Dados gerados só para passar do passo 1; nada é enviado (a conta não é criada).
        const draft = newAccount('rascunho')
        await page.goto('/criar-conta')
        await page.getByLabel('Seu nome').fill(draft.name)
        await page.getByLabel('E-mail').fill(draft.email)
        await page.getByLabel('Senha', { exact: true }).fill(draft.password)
        await page.getByRole('button', { name: 'Continuar' }).click()
        await expect(page.getByRole('heading', { name: 'Sua empresa' })).toBeVisible()
        await expect(page.getByLabel('Nome da empresa')).toBeFocused()
        await audit(page, testInfo, { state: 'auth: criar conta, passo 2', viewport })
      })

      test('Entrar', async ({ page }, testInfo) => {
        await page.goto('/entrar')
        await expect(page.getByRole('button', { name: 'Entrar', pressed: true })).toBeVisible()
        await expect(page.getByLabel('Senha', { exact: true })).toBeVisible()
        await audit(page, testInfo, { state: 'auth: entrar', viewport })
      })

      test('Como eu cuido dos seus dados', async ({ page }, testInfo) => {
        await page.goto('/criar-conta')
        await page.getByRole('button', { name: 'Como eu cuido dos seus dados' }).click()
        await expect(page.getByRole('dialog', { name: 'Como eu cuido dos seus dados' })).toBeVisible()
        await audit(page, testInfo, { state: 'auth: como eu cuido dos seus dados', viewport })
      })
    })

    test.describe('com login', () => {
      test('Início com os Primeiros passos', async ({ page }, testInfo) => {
        const { firstName } = loadAccount()
        await openHome(page, firstName)
        await expect(page.getByRole('region', { name: `Vamos começar, ${firstName}` })).toBeVisible()
        await audit(page, testInfo, { state: 'inicio: primeiros passos', viewport })
      })

      test('Início depois do "Agora não"', async ({ page }, testInfo) => {
        const { firstName } = loadAccount()
        await openHome(page, firstName)
        const card = page.getByRole('region', { name: `Vamos começar, ${firstName}` })
        await card.getByRole('button', { name: 'Agora não' }).click()
        await expect(card).toBeHidden()
        await expect(page.getByRole('region', { name: 'Resumo da empresa' })).toBeVisible()
        await audit(page, testInfo, { state: 'inicio: depois do agora nao', viewport })
      })

      test('Chat com a resposta da Luvela e o recibo', async ({ page }, testInfo) => {
        const { firstName } = loadAccount()
        await askFromHome(page, firstName, A11Y_REMINDER)
        await expect(chatLog(page).getByText(/^Lembrete marcado: ligar para o contador/)).toBeVisible()
        await expect(chatLog(page).getByRole('button', { name: 'Desfazer' })).toBeVisible()
        await audit(page, testInfo, { state: 'chat: resposta e recibo', viewport })
      })

      test('Conversas', async ({ page }, testInfo) => {
        await page.goto('/conversas')
        await expect(page.getByRole('heading', { level: 1, name: 'Conversas' })).toBeVisible()
        await withLauncher(page)
        await audit(page, testInfo, { state: 'conversas', viewport })
      })

      test('Criar', async ({ page }, testInfo) => {
        await page.goto('/criar')
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
        await withLauncher(page)
        await audit(page, testInfo, { state: 'criar', viewport })
      })

      test('Rotinas', async ({ page }, testInfo) => {
        await page.goto('/rotinas')
        await expect(page.getByRole('heading', { name: 'Seus lembretes' })).toBeVisible()
        await expect(page.getByLabel('Carregando seus lembretes')).toHaveCount(0)
        await withLauncher(page)
        await audit(page, testInfo, { state: 'rotinas', viewport })
      })

      test('Cérebro', async ({ page }, testInfo) => {
        await openBrain(page)
        await withLauncher(page)
        await audit(page, testInfo, { state: 'cerebro', viewport })
      })

      test('Cérebro: ficha de uma informação', async ({ page }, testInfo) => {
        const { company } = loadAccount()
        await openBrain(page)
        await page.getByRole('button', { name: `Nome: ${company}` }).click()
        await expect(page.getByRole('dialog', { name: 'Informação de Identidade' })).toBeVisible()
        await audit(page, testInfo, { state: 'cerebro: ficha da informacao', viewport })
      })

      test('Cérebro: Ensinar', async ({ page }, testInfo) => {
        await openBrain(page)
        await page.getByRole('button', { name: 'Ensinar algo sobre Identidade' }).click()
        const sheet = page.getByRole('dialog', { name: 'Ensinar a Luvela' })
        await expect(sheet).toBeVisible()
        await expect(sheet.getByRole('textbox')).toBeFocused()
        await audit(page, testInfo, { state: 'cerebro: ensinar', viewport })
      })

      test('Conexões', async ({ page }, testInfo) => {
        await page.goto('/conexoes')
        await expect(page.getByRole('heading', { level: 1, name: 'Conexões' })).toBeVisible()
        await withLauncher(page)
        await audit(page, testInfo, { state: 'conexoes', viewport })
      })

      test('Conexões: folha de conectar', async ({ page }, testInfo) => {
        await page.goto('/conexoes')
        await page.getByRole('button', { name: /^Conectar / }).first().click()
        await expect(page.getByRole('dialog', { name: /^Conectar / })).toBeVisible()
        await audit(page, testInfo, { state: 'conexoes: folha de conectar', viewport })
      })

      test('Planos', async ({ page }, testInfo) => {
        await page.goto('/planos')
        await expect(page.getByRole('region', { name: 'Plano Grátis' })).toBeVisible()
        await withLauncher(page)
        await audit(page, testInfo, { state: 'planos', viewport })
      })

      test('Privacidade e segurança', async ({ page }, testInfo) => {
        await page.goto('/privacidade')
        await expect(page.getByRole('heading', { level: 1, name: 'Privacidade e segurança' })).toBeVisible()
        await withLauncher(page)
        await audit(page, testInfo, { state: 'privacidade', viewport })
      })

      test('Painel da Luvela aberto no Cérebro', async ({ page }, testInfo) => {
        const { firstName } = loadAccount()
        await openBrain(page)
        await launcher(page).click()
        const panel = assistantPanel(page)
        await expect(panel).toBeVisible()
        await expect(panel.getByText(`Oi, ${firstName}! Como posso ajudar?`)).toBeVisible()
        await audit(page, testInfo, { state: 'luvela: painel aberto no cerebro', viewport })
      })

      test('Botão da Luvela: balão da primeira vez', async ({ page }, testInfo) => {
        // Em Conexões, uma tela sem caixa de mensagem: em Rotinas, no celular, o balão espera de propósito a caixa da
        // tela sair de baixo dele (ele não tapa onde se escreve), e não haveria balão para varrer.
        await page.goto('/conexoes')
        await withLauncher(page)
        await page.evaluate((key) => localStorage.removeItem(key), HINT_KEY)
        await page.reload()
        await expect(page.getByText(/^Me chame de qualquer tela/)).toBeVisible()
        await audit(page, testInfo, { state: 'luvela: balao da primeira vez', viewport })
      })

      test('Avisos ("De olho")', async ({ page }, testInfo) => {
        await page.goto('/rotinas')
        await withLauncher(page)
        if (phone) {
          // No celular, a pílula "De olho" do topo abre a folha de avisos.
          await page.getByRole('button', { name: /^De olho/ }).click()
        } else {
          // No tablet e no computador, a pílula leva ao Início; a folha abre pelo "Ver avisos" do painel da Luvela.
          await launcher(page).click()
          await assistantPanel(page).getByRole('button', { name: 'Ver avisos' }).click()
        }
        await expect(page.getByRole('dialog', { name: 'Avisos' })).toBeVisible()
        await audit(page, testInfo, { state: 'avisos: folha de olho', viewport })
      })

      if (phone) {
        test('Folha "Mais"', async ({ page }, testInfo) => {
          await page.goto('/rotinas')
          await page.getByRole('button', { name: 'Mais' }).click()
          await expect(page.getByRole('dialog', { name: 'Mais opções' })).toBeVisible()
          await audit(page, testInfo, { state: 'mais: folha', viewport })
        })
      } else {
        test('Menu da conta', async ({ page }, testInfo) => {
          await page.goto('/rotinas')
          await page.getByRole('button', { name: /^Sua conta:/ }).click()
          await expect(page.getByRole('list', { name: 'Sua conta' })).toBeVisible()
          await audit(page, testInfo, { state: 'conta: menu', viewport })
        })
      }

      test('Notas: folha depois de mandar o XML de uma NF-e', async ({ page }, testInfo) => {
        const { firstName } = loadAccount()
        // Ler notas é do Pro: troca o plano só neste teste (fora de produção não há pagamento) e volta no fim.
        await setPlan(page, 'pro')
        try {
          await openHome(page, firstName)
          await page.getByRole('button', { name: 'Adicionar' }).click()
          const chooser = page.waitForEvent('filechooser')
          await page.getByRole('button', { name: 'Enviar nota ou recibo' }).click()
          // Um número de nota por largura e por execução: nunca cai em "essa nota já estava aqui".
          await (await chooser).setFiles(syntheticNfe(Number(`${index + 1}${String(Date.now()).slice(-5)}`)))
          const sheet = page.getByRole('dialog', { name: /^(Confira a nota|Nota guardada)$/ })
          await expect(sheet).toBeVisible({ timeout: 30_000 })
          await expect(sheet.getByText('Distribuidora Boa Ltda').first()).toBeVisible()
          await audit(page, testInfo, { state: 'notas: folha depois do xml', viewport })
        } finally {
          await setPlan(page, 'free')
        }
      })
    })

    test.describe('foco pelo teclado', () => {
      test('Início', async ({ page }, testInfo) => {
        const { firstName } = loadAccount()
        await openHome(page, firstName)
        await focusWalk(page, testInfo, { state: 'foco: inicio', viewport })
      })

      test('Chat', async ({ page }, testInfo) => {
        const id = await someThreadId(page)
        await page.goto(`/chat/${id}`)
        await expect(replies(page).first()).toBeVisible()
        await focusWalk(page, testInfo, { state: 'foco: chat', viewport })
      })

      test('Cérebro', async ({ page }, testInfo) => {
        await openBrain(page)
        await withLauncher(page)
        await focusWalk(page, testInfo, { state: 'foco: cerebro', viewport, maxStops: 140 })
      })
    })
  })
}
