import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { documentsChanged, onOpenDocument } from '../lib/documents'
import type { DocumentsMonthData, FiscalDocument } from '../lib/documents'
import { onOpenDocumentUpload } from '../lib/events'
import type { Me } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe } from '../test/fixtures'
import { renderAt } from '../test/utils'
import { DocumentsMonth } from './DocumentsMonth'

const store = vi.hoisted(() => ({ me: null as Me | null }))
vi.mock('../lib/store', () => ({ useStore: () => store }))
const saveFile = vi.hoisted(() => vi.fn())
vi.mock('../lib/download', () => ({ saveFile }))

function doc(overrides: Partial<FiscalDocument>): FiscalDocument {
  return {
    id: 'doc-1',
    kind: 'nfe',
    kindLabel: 'NF-e',
    status: 'saved',
    accessKey: null,
    number: '123',
    series: '1',
    issuerName: 'Distribuidora Boa Ltda',
    issuerTaxId: '11222333000181',
    totalCents: 125_000,
    // No ano de agora, para a data sair "6 nov" (sem o ano) em qualquer ano em que o teste rodar.
    issuedOn: `${new Date().getFullYear()}-11-06`,
    category: 'compras',
    description: null,
    installments: [],
    notes: [],
    uncertain: [],
    readFrom: 'xml',
    fileName: 'nota.xml',
    sizeBytes: 100,
    payables: { status: 'none', items: [], reminderIds: [] },
    createdAt: '2026-11-06T12:00:00+00:00',
    updatedAt: '2026-11-06T12:00:00+00:00',
    confirmedAt: '2026-11-06T12:10:00+00:00',
    ...overrides,
  }
}

function month(overrides: Partial<DocumentsMonthData> = {}): DocumentsMonthData {
  return {
    month: '2026-11',
    label: 'novembro',
    currentMonth: '2026-11',
    documents: [
      doc({ id: 'doc-2', issuerName: 'Contabilidade Exata', kind: 'nfse', kindLabel: 'NFS-e', number: '42', totalCents: 80_000, status: 'review' }),
      doc({}),
    ],
    savedCount: 1,
    reviewCount: 1,
    savedTotalCents: 125_000,
    ...overrides,
  }
}

beforeEach(() => {
  store.me = makeMe({ plan: 'pro', agentMode: 'ai' })
  saveFile.mockReset()
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Notas do mês', () => {
  it('mostra o mês, o que foi guardado, o que espera conferência e o pacote do contador', async () => {
    mockApi({ 'GET /api/documents': { body: month() } })
    renderAt(<DocumentsMonth />)

    const section = await screen.findByRole('region', { name: 'Notas de novembro' })
    expect(within(section).getByText('1 guardada · R$ 1.250,00 · 1 para conferir')).toBeInTheDocument()
    const rows = within(section).getAllByRole('button', { name: /Distribuidora|Contabilidade/ })
    // O "R$" vem com espaço duro; aqui ele vira um espaço comum só para comparar.
    expect(rows.map((row) => row.getAttribute('aria-label')?.replace(/\u00a0/g, ' '))).toEqual([
      'Contabilidade Exata, 6 nov · NFS-e 42, R$ 800,00, para conferir',
      'Distribuidora Boa Ltda, 6 nov · NF-e 123, R$ 1.250,00',
    ])
    expect(within(rows[0]).getByText('Para conferir')).toBeInTheDocument()
    expect(within(section).getByRole('button', { name: 'Baixar para o contador' })).toBeEnabled()
    expect(within(section).getByRole('button', { name: 'Próximo mês' })).toBeDisabled()
  })

  it('anda para o mês anterior e volta', async () => {
    const { called } = mockApi({
      'GET /api/documents': (_body, url) =>
        url.searchParams.get('month') === '2026-10'
          ? { body: month({ month: '2026-10', label: 'outubro', documents: [], savedCount: 0, reviewCount: 0, savedTotalCents: 0 }) }
          : { body: month() },
    })
    renderAt(<DocumentsMonth />)
    await screen.findByRole('region', { name: 'Notas de novembro' })

    await userEvent.click(screen.getByRole('button', { name: 'Mês anterior' }))

    const october = await screen.findByRole('region', { name: 'Notas de outubro' })
    expect(called('GET', '/api/documents?month=2026-10')).toHaveLength(1)
    expect(within(october).getByText('Nenhuma nota guardada neste mês.')).toBeInTheDocument()
    expect(within(october).getByRole('button', { name: 'Baixar para o contador' })).toBeDisabled()
    await userEvent.click(within(october).getByRole('button', { name: 'Próximo mês' }))
    expect(await screen.findByRole('region', { name: 'Notas de novembro' })).toBeInTheDocument()
  })

  it('baixa o pacote do mês como arquivo', async () => {
    mockApi({ 'GET /api/documents': { body: month() } })
    renderAt(<DocumentsMonth />)
    const section = await screen.findByRole('region', { name: 'Notas de novembro' })
    const zip = new Blob(['PK'], { type: 'application/zip' })
    vi.mocked(fetch).mockImplementationOnce(async () => new Response(zip, { status: 200 }))

    await userEvent.click(within(section).getByRole('button', { name: 'Baixar para o contador' }))

    await waitFor(() => expect(saveFile).toHaveBeenCalledOnce())
    expect(saveFile.mock.calls[0][1]).toBe('luvela-notas-2026-11.zip')
    expect(vi.mocked(fetch).mock.calls.at(-1)?.[0]).toBe('/api/documents/export?month=2026-11')
  })

  it('o pacote que não deu certo diz o porquê', async () => {
    mockApi({
      'GET /api/documents': { body: month() },
      'GET /api/documents/export': { status: 404, body: { detail: 'Ainda não tenho nenhuma nota guardada de novembro.' } },
    })
    renderAt(<DocumentsMonth />)
    const section = await screen.findByRole('region', { name: 'Notas de novembro' })
    await userEvent.click(within(section).getByRole('button', { name: 'Baixar para o contador' }))
    expect(await within(section).findByRole('alert')).toHaveTextContent('Ainda não tenho nenhuma nota guardada de novembro.')
    expect(saveFile).not.toHaveBeenCalled()
  })

  it('tocar numa nota abre a folha de conferência com ela', async () => {
    mockApi({ 'GET /api/documents': { body: month() } })
    const opened = vi.fn()
    const stop = onOpenDocument(opened)
    renderAt(<DocumentsMonth />)
    const section = await screen.findByRole('region', { name: 'Notas de novembro' })

    await userEvent.click(within(section).getByRole('button', { name: /^Contabilidade Exata/ }))

    expect(opened).toHaveBeenCalledWith(expect.objectContaining({ id: 'doc-2' }))
    stop()
  })

  it('"Enviar nota ou recibo" usa o mesmo envio do "+"', async () => {
    mockApi({ 'GET /api/documents': { body: month({ documents: [], savedCount: 0, reviewCount: 0, savedTotalCents: 0 }) } })
    const upload = vi.fn()
    const stop = onOpenDocumentUpload(upload)
    renderAt(<DocumentsMonth />)
    const section = await screen.findByRole('region', { name: 'Notas de novembro' })

    await userEvent.click(within(section).getByRole('button', { name: 'Enviar nota ou recibo' }))

    expect(upload).toHaveBeenCalledOnce()
    stop()
  })

  it('no Grátis, diz que é do Pro, mas o que já foi guardado continua para baixar', async () => {
    store.me = makeMe({ plan: 'free' })
    mockApi({ 'GET /api/documents': { body: month() } })
    renderAt(<DocumentsMonth />)
    const section = await screen.findByRole('region', { name: 'Notas de novembro' })
    expect(within(section).getByText('Ler notas fiscais faz parte do plano Pro.')).toBeInTheDocument()
    expect(within(section).getByRole('link', { name: 'Conhecer o Pro' })).toHaveAttribute('href', '/planos?plano=pro')
    expect(within(section).queryByRole('button', { name: 'Enviar nota ou recibo' })).not.toBeInTheDocument()
    expect(within(section).getByRole('button', { name: 'Baixar para o contador' })).toBeEnabled()
  })

  it('uma nota nova (da folha de conferência) aparece sem recarregar', async () => {
    const { called } = mockApi({ 'GET /api/documents': { body: month() } })
    renderAt(<DocumentsMonth />)
    await screen.findByRole('region', { name: 'Notas de novembro' })
    expect(called('GET', '/api/documents')).toHaveLength(1)

    act(() => {
      documentsChanged()
    })

    await waitFor(() => expect(called('GET', '/api/documents')).toHaveLength(2))
  })

  it('sem conseguir abrir: diz e deixa tentar de novo', async () => {
    let first = true
    mockApi({
      'GET /api/documents': () => {
        const reply = first ? { status: 500, body: { detail: 'erro' } } : { body: month() }
        first = false
        return reply
      },
    })
    renderAt(<DocumentsMonth />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Não consegui abrir as notas agora.')
    await userEvent.click(screen.getByRole('button', { name: 'Tentar de novo' }))
    expect(await screen.findByRole('region', { name: 'Notas de novembro' })).toBeInTheDocument()
  })
})
