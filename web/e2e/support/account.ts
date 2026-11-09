// A conta de teste: gerada a cada execução (e-mail único em example.com, senha aleatória que não está na lista de
// senhas comuns). Fica só na pasta temporária da suíte e nunca vai para a saída.
import crypto from 'node:crypto'
import fs from 'node:fs'
import path from 'node:path'
import { ACCOUNT_FILE } from './env.ts'

export interface TestAccount {
  name: string
  firstName: string
  email: string
  password: string
  company: string
}

export function newAccount(tag = 'e2e'): TestAccount {
  const id = `${Date.now().toString(36)}${crypto.randomBytes(3).toString('hex')}`
  return {
    name: 'Paula Teste',
    firstName: 'Paula',
    email: `mira-${tag}-${id}@example.com`,
    password: `${crypto.randomBytes(18).toString('base64url')}-Mi9`,
    // Uma padaria: o servidor arrisca o ramo pelo nome ("Acertei?"), o caminho mais comum do primeiro uso.
    company: 'Padaria Pão Quente',
  }
}

export function saveAccount(account: TestAccount): void {
  fs.mkdirSync(path.dirname(ACCOUNT_FILE), { recursive: true })
  fs.writeFileSync(ACCOUNT_FILE, JSON.stringify(account, null, 2))
}

export function loadAccount(): TestAccount {
  if (!fs.existsSync(ACCOUNT_FILE)) {
    throw new Error(`Conta de teste não encontrada em ${ACCOUNT_FILE}: o projeto "setup" precisa rodar antes.`)
  }
  return JSON.parse(fs.readFileSync(ACCOUNT_FILE, 'utf8')) as TestAccount
}
