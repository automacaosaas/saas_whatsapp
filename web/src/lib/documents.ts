// Notas fiscais e comprovantes (F1.7): tipos, chamadas ao servidor, formatos em pt-BR, a foto reduzida antes de
// enviar e os avisos entre o envio (DocumentSheet) e a lista do mês (DocumentsMonth).
import { ApiError, OFFLINE_MESSAGE, notifyUnauthorized, notifyUsageState, readUsageState } from './api'

export type DocumentKind = 'nfe' | 'nfce' | 'nfse' | 'receipt' | 'other'
export type DocumentStatus = 'pending' | 'review' | 'saved' | 'failed'
export type UncertainField =
  | 'accessKey'
  | 'number'
  | 'issuedOn'
  | 'issuerName'
  | 'issuerTaxId'
  | 'totalCents'
  | 'installments'
  | 'status'
export type CategoryId = 'compras' | 'servicos' | 'contas' | 'aluguel' | 'transporte' | 'equipamentos' | 'impostos' | 'outros'

export interface DocumentInstallment {
  number: string | null
  dueOn: string | null
  amountCents: number | null
}

/** "Quer que eu te lembre das parcelas?": a proposta (só as que ainda vão vencer) e o que o dono decidiu. */
export interface PayablesProposal {
  status: 'none' | 'proposed' | 'created' | 'dismissed'
  items: { position: number; of: number; dueOn: string; amountCents: number }[]
  reminderIds: string[]
}

export interface FiscalDocument {
  id: string
  kind: DocumentKind
  kindLabel: string
  /** "review": esperando você conferir; "saved": guardada para o contador. */
  status: DocumentStatus
  accessKey: string | null
  number: string | null
  series: string | null
  issuerName: string | null
  issuerTaxId: string | null
  totalCents: number | null
  issuedOn: string | null
  category: CategoryId | null
  description: string | null
  installments: DocumentInstallment[]
  /** Avisos sobre a nota ("Essa nota é de teste…"). */
  notes: string[]
  /** Os campos que não conferiram, com o motivo: cada um precisa do seu ok ("Está certo") ou de uma correção. */
  uncertain: { field: UncertainField; reason: string }[]
  readFrom: 'xml' | 'pdf' | 'photo' | 'file'
  fileName: string | null
  sizeBytes: number | null
  payables: PayablesProposal
  createdAt: string
  updatedAt: string
  confirmedAt: string | null
}

export interface UploadedDocument extends FiscalDocument {
  /** A mesma nota já estava aqui (o mesmo arquivo ou a mesma chave de acesso). */
  duplicate: boolean
  /** O XML entrou no lugar da foto ou do PDF da mesma nota. */
  replaced: boolean
}

export interface DocumentsMonthData {
  month: string
  /** "novembro" no ano corrente; "novembro de 2025" nos outros. */
  label: string
  currentMonth: string
  documents: FiscalDocument[]
  savedCount: number
  reviewCount: number
  savedTotalCents: number
}

export interface DocumentPatch {
  issuerName?: string | null
  issuerTaxId?: string | null
  number?: string | null
  series?: string | null
  issuedOn?: string | null
  totalCents?: number | null
  accessKey?: string | null
  category?: CategoryId
  installments?: { number: string | null; dueOn: string; amountCents: number }[]
  checked?: UncertainField[]
  confirm?: boolean
}

export type DismissReason = 'not_now' | 'wrong' | 'already_doing' | 'not_needed'

/** As mesmas categorias de app/services/fiscal/categories.py (um teste confere). */
export const CATEGORIES: Record<CategoryId, string> = {
  compras: 'Compras (mercadorias e insumos)',
  servicos: 'Serviços contratados',
  contas: 'Contas de consumo (energia, água, internet)',
  aluguel: 'Aluguel',
  transporte: 'Combustível e transporte',
  equipamentos: 'Equipamentos e manutenção',
  impostos: 'Impostos e taxas',
  outros: 'Outros',
}

export const FIELD_LABELS: Record<UncertainField, string> = {
  accessKey: 'Chave de acesso',
  number: 'Número',
  issuedOn: 'Data',
  issuerName: 'Emitente',
  issuerTaxId: 'CNPJ ou CPF',
  totalCents: 'Valor',
  installments: 'Parcelas',
  status: 'Situação da nota',
}

/** Foto, PDF ou XML: o seletor de arquivos já filtra (o servidor confere de novo pelos bytes). */
export const ACCEPTED_FILES =
  'image/jpeg,image/png,image/webp,image/heic,image/heif,application/pdf,.pdf,text/xml,application/xml,.xml'

/** Mesma frase do servidor, para o modo demonstração responder na hora, sem enviar a foto. */
export const NEEDS_AI = 'Para ler foto ou PDF eu preciso da IA ligada; o XML eu leio na hora.'

export const isXmlFile = (file: File) =>
  /xml/i.test(file.type) || file.name.toLowerCase().endsWith('.xml')

// ---------- chamadas ao servidor ----------

function errorMessage(detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return 'Confira os campos e tente de novo.'
  return 'Algo deu errado. Tente de novo.'
}

async function call(method: string, path: string, init: { body?: BodyInit; json?: unknown; headers?: Record<string, string> } = {}) {
  const headers = { ...init.headers }
  if (init.json !== undefined) headers['Content-Type'] = 'application/json'
  let res: Response
  try {
    res = await fetch(`/api${path}`, {
      method,
      credentials: 'same-origin',
      headers,
      body: init.json !== undefined ? JSON.stringify(init.json) : init.body,
    })
  } catch {
    throw new ApiError(0, OFFLINE_MESSAGE)
  }
  if (res.status === 401) notifyUnauthorized()
  if (!res.ok) {
    const data = await res.json().catch(() => null)
    // Foto ou PDF com o mês cheio (429 com X-Usage-State): a lua fica sabendo, como nos pedidos pela API.
    const usage = readUsageState(res)
    notifyUsageState(usage)
    throw new ApiError(res.status, errorMessage(data?.detail), usage)
  }
  return res
}

async function json<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await call(method, path, body === undefined ? {} : { json: body })
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

const documentPath = (id: string) => `/documents/${encodeURIComponent(id)}`

export const documentsApi = {
  /** Manda o arquivo como veio (o nome vai num cabeçalho, nunca no endereço). */
  upload: async (file: Blob, name: string): Promise<UploadedDocument> => {
    const res = await call('POST', '/documents', {
      body: file,
      headers: { 'Content-Type': file.type || 'application/octet-stream', 'X-File-Name': encodeURIComponent(name) },
    })
    return (await res.json()) as UploadedDocument
  },
  month: (month?: string) => json<DocumentsMonthData>('GET', `/documents${month ? `?month=${month}` : ''}`),
  get: (id: string) => json<FiscalDocument>('GET', documentPath(id)),
  update: (id: string, patch: DocumentPatch) => json<FiscalDocument>('PATCH', documentPath(id), patch),
  remove: (id: string) => json<void>('DELETE', documentPath(id)),
  decidePayables: (id: string, decision: 'accept' | 'dismiss', reason?: DismissReason) =>
    json<FiscalDocument>('POST', `${documentPath(id)}/payables`, reason ? { decision, reason } : { decision }),
  /** O pacote do contador do mês (ZIP com as notas guardadas, a planilha e um LEIA-ME). */
  accountantPackage: async (month: string): Promise<Blob> => (await call('GET', `/documents/export?month=${month}`)).blob(),
}

// ---------- foto reduzida antes de enviar ----------

/** O lado maior da foto que vai para leitura: legível para a IA e com cerca de metade do custo da foto inteira. */
export const PHOTO_MAX_SIDE = 1600
const PHOTO_KEEP_BYTES = 1_500_000
const KEEP_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp'])

/**
 * Reduz a foto para PHOTO_MAX_SIDE no lado maior, em JPEG (também converte HEIC, onde o navegador sabe abrir). Foto
 * já pequena segue como está; PDF e XML também. Se o navegador não conseguir abrir a imagem, vai o arquivo original
 * (o servidor diz se não der para ler).
 */
export async function preparePhoto(file: File): Promise<{ blob: Blob; name: string }> {
  const original = { blob: file as Blob, name: file.name }
  if (!file.type.startsWith('image/') || typeof createImageBitmap !== 'function') return original
  let bitmap: ImageBitmap
  try {
    bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
  } catch {
    return original
  }
  try {
    const scale = Math.min(1, PHOTO_MAX_SIDE / Math.max(bitmap.width, bitmap.height))
    if (scale === 1 && file.size <= PHOTO_KEEP_BYTES && KEEP_TYPES.has(file.type)) return original
    const canvas = document.createElement('canvas')
    canvas.width = Math.max(1, Math.round(bitmap.width * scale))
    canvas.height = Math.max(1, Math.round(bitmap.height * scale))
    const context = canvas.getContext('2d')
    if (!context) return original
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.85))
    if (!blob || blob.size === 0) return original
    return { blob, name: `${file.name.replace(/\.[^.]+$/, '') || 'nota'}.jpg` }
  } finally {
    bitmap.close?.()
  }
}

// ---------- formatos em pt-BR ----------

const money = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })
const MONTHS = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']

/** "R$ 1.250,00". */
export const formatMoney = (cents: number) => money.format(cents / 100)

/** "1.250,00", "1250", "1250,5" ou "R$ 1.250,00" (o que a pessoa digita) em centavos; sem jeito de ler: null. */
export function parseMoneyInput(text: string): number | null {
  let value = text.replace(/R\$|\s/g, '') // \s também pega o espaço que não quebra
  if (!value || value.startsWith('-')) return null
  const comma = value.lastIndexOf(',')
  const dot = value.lastIndexOf('.')
  let decimal = ''
  if (comma >= 0 && dot >= 0) decimal = comma > dot ? ',' : '.'
  else if (comma >= 0) decimal = ','
  else if (dot >= 0) decimal = value.split('.').length === 2 && value.length - dot - 1 !== 3 ? '.' : ''
  for (const sep of [',', '.']) if (sep !== decimal) value = value.split(sep).join('')
  if (decimal) value = value.replace(decimal, '.')
  if (!/^\d{1,13}(\.\d{1,2})?$/.test(value)) return null
  const [whole, fraction = ''] = value.split('.')
  return Number(whole) * 100 + Number(fraction.padEnd(2, '0'))
}

/** "5 nov" (no ano corrente) ou "5 nov 2025", lendo "2026-11-05" como dia, sem fuso (nunca vira o dia anterior). */
export function formatDay(iso: string | null, today: Date = new Date()): string {
  const match = iso ? /^(\d{4})-(\d{2})-(\d{2})/.exec(iso) : null
  if (!match) return ''
  const [, year, month, day] = match
  const text = `${Number(day)} ${MONTHS[Number(month) - 1]}`
  return Number(year) === today.getFullYear() ? text : `${text} ${year}`
}

/** O dia de um instante ("2026-11-09T02:30:00+00:00") no relógio do aparelho: "8 nov". */
export function formatInstant(iso: string | null, today: Date = new Date()): string {
  const moment = iso ? new Date(iso) : null
  if (!moment || Number.isNaN(moment.getTime())) return ''
  const local = `${moment.getFullYear()}-${String(moment.getMonth() + 1).padStart(2, '0')}-${String(moment.getDate()).padStart(2, '0')}`
  return formatDay(local, today)
}

/** CNPJ como "12.345.678/0001-95" (também o alfanumérico) e CPF como "123.456.789-09". */
export function formatTaxId(raw: string | null): string {
  const value = (raw ?? '').toUpperCase().replace(/[^0-9A-Z]/g, '')
  if (value.length === 14) return `${value.slice(0, 2)}.${value.slice(2, 5)}.${value.slice(5, 8)}/${value.slice(8, 12)}-${value.slice(12)}`
  if (value.length === 11 && /^\d+$/.test(value)) return `${value.slice(0, 3)}.${value.slice(3, 6)}.${value.slice(6, 9)}-${value.slice(9)}`
  return raw ?? ''
}

/** A chave em grupos de 4, como na DANFE. */
export const groupKey = (key: string | null) => (key ? (key.match(/.{1,4}/g) ?? []).join(' ') : '')

/** "2026-11" mais `delta` meses. */
export function shiftMonth(month: string, delta: number): string {
  const [year, number] = month.split('-').map(Number)
  const index = year * 12 + (number - 1) + delta
  return `${Math.floor(index / 12)}-${String((index % 12) + 1).padStart(2, '0')}`
}

/** "123 · série 1". */
export function numberLine(doc: Pick<FiscalDocument, 'number' | 'series'>): string {
  if (!doc.number) return ''
  return doc.series ? `${doc.number} · série ${doc.series}` : doc.number
}

// ---------- avisos entre as partes da tela ----------

function channel<Args extends unknown[]>() {
  const listeners = new Set<{ listener: (...args: Args) => void }>()
  return {
    emit(...args: Args): boolean {
      const now = [...listeners]
      for (const entry of now) if (listeners.has(entry)) entry.listener(...args)
      return now.length > 0
    },
    on(listener: (...args: Args) => void): () => void {
      const entry = { listener }
      listeners.add(entry)
      return () => {
        listeners.delete(entry)
      }
    },
  }
}

const changed = channel<[]>()
const opened = channel<[doc: FiscalDocument]>()

/** Uma nota chegou, mudou ou saiu: a lista do mês busca de novo. */
export const documentsChanged = () => changed.emit()
export const onDocumentsChanged = (listener: () => void) => changed.on(listener)

/** Abre uma nota que já existe na folha de conferência. Devolve `false` quando a folha não está montada. */
export const openDocument = (doc: FiscalDocument) => opened.emit(doc)
export const onOpenDocument = (listener: (doc: FiscalDocument) => void) => opened.on(listener)
