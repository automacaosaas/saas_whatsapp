// A NF-e 4.00 sintética da suíte (e2e/fixtures/nfe-sintetica.xml), no mesmo formato das notas de teste do backend
// (app/tests/fiscal_support.py): nada nela é nota de verdade. As datas andam com o relógio (emitida há 3 dias, parcelas
// em 30 e 60 dias) e a chave de acesso tem o dígito calculado aqui, então a leitura por código confere tudo. Cada
// número de nota dá uma chave diferente: enviar de novo com outro número não cai em "essa nota já estava aqui".
import fs from 'node:fs'
import path from 'node:path'
import { WEB_DIR } from './env.ts'

const TEMPLATE = path.join(WEB_DIR, 'e2e', 'fixtures', 'nfe-sintetica.xml')
/** O CNPJ de exemplo clássico, com os dígitos certos (o mesmo dos testes do backend). */
const SUPPLIER_CNPJ = '11222333000181'

function mod11(values: number[], weights: number[]): number {
  const rest = values.reduce((sum, value, i) => sum + value * weights[i], 0) % 11
  return rest < 2 ? 0 : 11 - rest
}

/** 12 posições + os 2 dígitos do CNPJ. */
function cnpjWithDigits(root12: string): string {
  const values = [...root12].map((c) => c.charCodeAt(0) - 48)
  const first = mod11(values, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
  const second = mod11([...values, first], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
  return `${root12}${first}${second}`
}

/** O dígito da chave de acesso (módulo 11, pesos 2 a 9 da direita para a esquerda). */
function keyDigit(body43: string): string {
  const weights = [2, 3, 4, 5, 6, 7, 8, 9]
  const values = [...body43].reverse().map((c) => c.charCodeAt(0) - 48)
  const rest = values.reduce((sum, value, i) => sum + value * weights[i % 8], 0) % 11
  return String(rest < 2 ? 0 : 11 - rest)
}

/** A data de hoje em São Paulo, deslocada `days` dias, como "AAAA-MM-DD". */
function saoPauloDate(days: number, now = new Date()): string {
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Sao_Paulo' }).format(now)
  const [y, m, d] = today.split('-').map(Number)
  return new Date(Date.UTC(y, m - 1, d + days)).toISOString().slice(0, 10)
}

export interface SyntheticFile {
  name: string
  mimeType: string
  buffer: Buffer
}

/** A NF-e de número `number`, pronta para o seletor de arquivos do Playwright. */
export function syntheticNfe(number: number): SyntheticFile {
  const issued = saoPauloDate(-3)
  const yymm = issued.slice(2, 4) + issued.slice(5, 7)
  const body = `35${yymm}${SUPPLIER_CNPJ}55001${String(number).padStart(9, '0')}112345678`
  const key = body + keyDigit(body)
  const xml = fs
    .readFileSync(TEMPLATE, 'utf8')
    .replaceAll('{{CHAVE}}', key)
    .replaceAll('{{NUMERO}}', String(number))
    .replaceAll('{{EMISSAO}}', issued)
    .replaceAll('{{VENC1}}', saoPauloDate(30))
    .replaceAll('{{VENC2}}', saoPauloDate(60))
    .replaceAll('{{CNPJ_EMIT}}', SUPPLIER_CNPJ)
    .replaceAll('{{CNPJ_DEST}}', cnpjWithDigits('987654320001'))
  return { name: `nfe-${number}.xml`, mimeType: 'application/xml', buffer: Buffer.from(xml, 'utf8') }
}
