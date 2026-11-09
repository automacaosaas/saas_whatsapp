// Atalhos para chegar em cada estado do app (os mesmos nomes que a pessoa vê na tela).
import type { Locator, Page } from '@playwright/test'
import { expect } from './fixtures.ts'

/** A Íris que flutua no canto (o nome do botão começa por "Falar com a Mira" e segue com o estado). */
export const launcher = (page: Page): Locator => page.getByRole('button', { name: /^Falar com a Mira/ })

/** O painel da Mira: "complementary" do lado da página (≥ 768 px), "dialog" em tela cheia no celular. */
export const irisPanel = (page: Page): Locator =>
  page.getByRole('complementary', { name: 'Mira' }).or(page.getByRole('dialog', { name: 'Mira' }))

/** A caixa de mensagem (Início, Chat ou painel). */
export const promptBox = (scope: Page | Locator): Locator => scope.getByRole('textbox', { name: 'Mensagem para a Mira' })

/** O histórico da conversa com a Mira. */
export const chatLog = (scope: Page | Locator): Locator => scope.getByRole('log', { name: 'Conversa com a Mira' })

/** Respostas da Mira já na tela (cada uma tem "Esta resposta ajudou?"). */
export const miraReplies = (scope: Page | Locator): Locator => chatLog(scope).getByRole('group', { name: 'Esta resposta ajudou?' })

/** Abre o Início e espera a saudação. */
export async function openHome(page: Page, firstName: string): Promise<void> {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1, name: `Oi, ${firstName}! Como posso ajudar?` })).toBeVisible()
}

/** Manda um pedido pela caixa do Início e espera a resposta da Mira no Chat. */
export async function askFromHome(page: Page, firstName: string, text: string): Promise<void> {
  await openHome(page, firstName)
  const box = promptBox(page)
  await box.fill(text)
  await box.press('Enter')
  await expect(page).toHaveURL(/\/chat\/[0-9a-f-]{36}$/)
  await expect(miraReplies(page).first()).toBeVisible()
}

/** Troca o plano pela API (fora de produção dá para trocar sem pagamento). */
export async function setPlan(page: Page, plan: 'free' | 'pro' | 'studio'): Promise<void> {
  const res = await page.request.post('/api/account/plan', { data: { plan } })
  expect(res.status(), `trocar para o plano ${plan}`).toBe(200)
}

/** O id de uma conversa com a Mira (a mais recente; sem nenhuma, cria uma pela API). */
export async function someThreadId(page: Page): Promise<string> {
  const list = await page.request.get('/api/threads')
  expect(list.status()).toBe(200)
  const { threads } = (await list.json()) as { threads: { id: string }[] }
  if (threads[0]) return threads[0].id
  const created = await page.request.post('/api/threads', { data: { text: 'Oi, Mira! O que você já consegue fazer?' } })
  expect(created.status()).toBe(201)
  return ((await created.json()) as { id: string }).id
}

/** Espera o Cérebro abrir com as camadas. */
export async function openBrain(page: Page): Promise<void> {
  await page.goto('/cerebro')
  await expect(page.getByRole('heading', { level: 1, name: /^Cérebro da / })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Ensinar algo sobre Identidade' })).toBeVisible()
}
