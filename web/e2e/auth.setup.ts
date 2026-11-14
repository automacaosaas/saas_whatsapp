// Fluxo 1: criar a conta pela tela (passo 1, passo 2) e cair no Início com os "Primeiros passos". A sessão fica
// guardada para os outros projetos; o cadastro é lento de propósito (scrypt), então acontece uma vez por execução.
// Sem sessão, "/" é o site de apresentação: o cadastro abre em /criar-conta (o botão "Criar conta grátis" do site).
import fs from 'node:fs'
import { newAccount, saveAccount } from './support/account.ts'
import { AUTH_DIR, STORAGE_STATE } from './support/env.ts'
import { expect, test as setup } from './support/fixtures.ts'

/**
 * O balão de primeira vez do botão da Luvela já visto: as telas ficam no estado de todo dia (o balão tem a varredura
 * própria). A chave é a do app e não muda com o nome do produto (quem já fechou o balão não o vê de novo).
 */
const HINT_KEY = 'mira-floating-hint-v1'

setup('criar conta pela tela e ver os Primeiros passos no Início', async ({ page }) => {
  const account = newAccount()
  await page.goto('/criar-conta')
  await expect(page.getByRole('heading', { level: 1, name: 'Oi! Eu sou a Luvela, uma IA.' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Criar conta', pressed: true })).toBeVisible()

  await page.getByLabel('Seu nome').fill(account.name)
  await page.getByLabel('E-mail').fill(account.email)
  await page.getByLabel('Senha', { exact: true }).fill(account.password)
  await expect(page.getByText('Pelo menos 8 caracteres')).toBeVisible()
  await page.getByRole('button', { name: 'Continuar' }).click()

  await expect(page.getByRole('heading', { name: 'Sua empresa' })).toBeVisible()
  await page.getByLabel('Nome da empresa').fill(account.company)
  await page.getByRole('button', { name: 'Criar conta grátis' }).click()

  await expect(page.getByRole('heading', { level: 1, name: `Oi, ${account.firstName}! Como posso ajudar?` })).toBeVisible({
    timeout: 45_000,
  })
  const firstSteps = page.getByRole('region', { name: `Vamos começar, ${account.firstName}` })
  await expect(firstSteps).toBeVisible()
  await expect(firstSteps.getByRole('list', { name: 'Primeiros passos' })).toBeVisible()
  await expect(firstSteps.getByText('0 de 3 feitos')).toBeVisible()

  await page.evaluate((key) => localStorage.setItem(key, '1'), HINT_KEY)
  fs.mkdirSync(AUTH_DIR, { recursive: true })
  await page.context().storageState({ path: STORAGE_STATE })
  saveAccount(account)
})
