import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NEEDS_AI, openDocument } from '../lib/documents'
import type { FiscalDocument, UploadedDocument } from '../lib/documents'
import { openDocumentUpload } from '../lib/events'
import type { Me } from '../lib/types'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { deferred } from '../test/deferred'
import { makeMe } from '../test/fixtures'
import { renderAt } from '../test/utils'
import { DocumentSheet } from './DocumentSheet'

const store = vi.hoisted(() => ({ me: null as Me | null, refreshMeter: () => Promise.resolve(true) }))
vi.mock('../lib/store', () => ({ useStore: () => store }))

function makeDocument(overrides: Partial<UploadedDocument> = {}): UploadedDocument {
  return {
    id: 'doc-1',
    kind: 'nfe',
    kindLabel: 'NF-e',
    status: 'review',
    accessKey: '35261111222333000181550010000001231123456787',
    number: '123',
    series: '1',
    issuerName: 'Distribuidora Boa Ltda',
    issuerTaxId: '11222333000181',
    totalCents: 125_000,
    issuedOn: '2026-11-06',
    category: 'compras',
    description: 'Farinha de trigo e mais 1 item',
    installments: [
      { number: '001', dueOn: '2026-12-09', amountCents: 62_500 },
      { number: '002', dueOn: '2027-01-08', amountCents: 62_500 },
    ],
    notes: [],
    uncertain: [],
    readFrom: 'xml',
    fileName: 'nota.xml',
    sizeBytes: 4000,
    payables: {
      status: 'proposed',
      items: [
        { position: 1, of: 2, dueOn: '2026-12-09', amountCents: 62_500 },
        { position: 2, of: 2, dueOn: '2027-01-08', amountCents: 62_500 },
      ],
      reminderIds: [],
    },
    createdAt: '2026-11-09T12:00:00+00:00',
    updatedAt: '2026-11-09T12:00:00+00:00',
    confirmedAt: null,
    duplicate: false,
    replaced: false,
    ...overrides,
  }
}

const saved = (doc: FiscalDocument): FiscalDocument => ({ ...doc, status: 'saved', confirmedAt: '2026-11-09T12:05:00+00:00' })

function fileInput(): HTMLInputElement {
  return document.querySelector<HTMLInputElement>('[data-testid="document-file"]')!
}

function choose(file: File) {
  fireEvent.change(fileInput(), { target: { files: [file] } })
}

const xmlFile = () => new File(['<nfeProc/>'], 'nota.xml', { type: 'text/xml' })

beforeEach(() => {
  store.me = makeMe({ plan: 'pro', agentMode: 'ai' })
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('enviar nota pelo "+"', () => {
  it('no Pro, o "+" abre o seletor de arquivos dentro do mesmo toque', () => {
    const click = vi.spyOn(HTMLInputElement.prototype, 'click').mockImplementation(() => {})
    renderAt(<DocumentSheet />)

    act(() => {
      expect(openDocumentUpload()).toBe(true)
    })

    expect(click).toHaveBeenCalledOnce()
    expect(fileInput().accept).toContain('application/pdf')
    expect(fileInput().accept).toContain('.xml')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('no Grátis, explica o plano em vez de abrir o seletor', () => {
    store.me = makeMe({ plan: 'free' })
    const click = vi.spyOn(HTMLInputElement.prototype, 'click').mockImplementation(() => {})
    renderAt(<DocumentSheet />)

    act(() => {
      openDocumentUpload()
    })

    const sheet = screen.getByRole('dialog', { name: 'Notas fiscais' })
    expect(within(sheet).getByText(/Ler notas fiscais faz parte do plano Pro\./)).toBeInTheDocument()
    expect(within(sheet).getByRole('link', { name: 'Conhecer o Pro' })).toHaveAttribute('href', '/planos?plano=pro')
    expect(click).not.toHaveBeenCalled()
  })

  it('XML: "Lendo sua nota…", depois o cartão de conferência; guardar e lembrar das parcelas', async () => {
    const reading = deferred<Reply>()
    const doc = makeDocument()
    const { calls } = mockApi({
      'POST /api/documents': () => reading.promise,
      'PATCH /api/documents/doc-1': (body) => ({ body: (body as { confirm?: boolean }).confirm ? saved(doc) : doc }),
      'POST /api/documents/doc-1/payables': {
        body: { ...saved(doc), payables: { status: 'created', items: [], reminderIds: ['r1', 'r2'] } },
      },
    })
    renderAt(<DocumentSheet />)

    choose(xmlFile())

    const sheet = await screen.findByRole('dialog', { name: 'Lendo sua nota…' })
    expect(within(sheet).getByRole('status')).toHaveTextContent('Lendo sua nota…')
    expect(within(sheet).getByText(/Pode fechar: eu continuo lendo/)).toBeInTheDocument()
    const [, init] = vi.mocked(fetch).mock.calls[0]
    expect(init?.headers).toMatchObject({ 'Content-Type': 'text/xml', 'X-File-Name': 'nota.xml' })

    reading.resolve({ status: 201, body: doc })

    const review = await screen.findByRole('dialog', { name: 'Confira a nota' })
    await waitFor(() => expect(within(review).getByRole('heading', { name: 'Confira a nota' })).toHaveFocus())
    // A conferência chega sob demanda (a parte dela não vem no primeiro carregamento do app).
    expect(await within(review).findByText('NF-e · Li o XML')).toBeInTheDocument()
    expect(within(review).getByText('Distribuidora Boa Ltda')).toBeInTheDocument()
    expect(within(review).getByText('11.222.333/0001-81')).toBeInTheDocument()
    expect(within(review).getByText('123 · série 1')).toBeInTheDocument()
    expect(within(review).getByText('R$ 1.250,00')).toBeInTheDocument() // a busca troca o espaço duro por um comum
    expect(within(review).getByRole('combobox', { name: 'Categoria (para o contador)' })).toHaveValue('compras')
    expect(within(review).queryByText('Confira')).not.toBeInTheDocument()

    await userEvent.click(within(review).getByRole('button', { name: 'Guardar para o contador' }))

    const done = await screen.findByRole('dialog', { name: 'Nota guardada' })
    expect(calls.find((c) => c.method === 'PATCH')?.body).toEqual({ confirm: true })
    expect(within(done).getByText('Guardada para o contador')).toBeInTheDocument()
    expect(within(done).getByRole('link', { name: 'Ver no Cérebro' })).toHaveAttribute('href', '/cerebro')
    const question = within(done).getByRole('region', { name: 'Quer que eu te lembre das 2 parcelas?' })
    expect(within(question).getByText(/Pagar continua com você\./)).toBeInTheDocument()

    await userEvent.click(within(question).getByRole('button', { name: 'Lembrar das parcelas' }))

    expect(await within(done).findByText('2 contas a pagar marcadas')).toBeInTheDocument()
    expect(within(done).getByRole('link', { name: 'Ver em Rotinas' })).toHaveAttribute('href', '/rotinas')
    expect(calls.find((c) => c.path.endsWith('/payables'))?.body).toEqual({ decision: 'accept' })
  })

  it('campo marcado: "Confira" com o motivo, e só guarda depois do ok do dono', async () => {
    const flagged = makeDocument({ uncertain: [{ field: 'totalCents', reason: 'O total não bate com a soma dos valores da nota.' }] })
    const { calls } = mockApi({
      'POST /api/documents': { status: 201, body: flagged },
      'PATCH /api/documents/doc-1': { body: { ...flagged, uncertain: [] } },
    })
    renderAt(<DocumentSheet />)
    choose(xmlFile())

    const review = await screen.findByRole('dialog', { name: 'Confira a nota' })
    expect(await within(review).findByText('Confira')).toBeInTheDocument()
    expect(within(review).getByText('O total não bate com a soma dos valores da nota.')).toBeInTheDocument()
    expect(within(review).getByText('Confira o campo marcado antes de eu guardar.')).toBeInTheDocument()
    expect(within(review).getByRole('button', { name: 'Guardar para o contador' })).toBeDisabled()

    await userEvent.click(within(review).getByRole('button', { name: 'Está certo' }))

    await waitFor(() => expect(within(review).getByRole('button', { name: 'Guardar para o contador' })).toBeEnabled())
    expect(calls.find((c) => c.method === 'PATCH')?.body).toEqual({ checked: ['totalCents'] })
    expect(within(review).queryByText('Confira')).not.toBeInTheDocument()
  })

  it('corrigir um campo: o servidor confere, e a mensagem dele aparece no lugar', async () => {
    const flagged = makeDocument({
      issuerTaxId: '11222333000182',
      uncertain: [{ field: 'issuerTaxId', reason: 'O CNPJ não confere.' }],
    })
    let attempts = 0
    const { calls } = mockApi({
      'POST /api/documents': { status: 201, body: flagged },
      'PATCH /api/documents/doc-1': (body) => {
        attempts += 1
        return attempts === 1
          ? { status: 422, body: { detail: 'Esse CNPJ não confere. Pode conferir os números?' } }
          : { body: { ...flagged, issuerTaxId: (body as { issuerTaxId: string }).issuerTaxId, uncertain: [] } }
      },
    })
    renderAt(<DocumentSheet />)
    choose(xmlFile())
    const review = await screen.findByRole('dialog', { name: 'Confira a nota' })

    await userEvent.click(within(review).getByRole('button', { name: 'Corrigir' }))
    const box = within(review).getByLabelText('CNPJ ou CPF de quem emitiu')
    expect(box).toHaveValue('11.222.333/0001-82')
    await userEvent.clear(box)
    await userEvent.type(box, '11.222.333/0001-83')
    await userEvent.click(within(review).getByRole('button', { name: 'Salvar' }))

    expect(await within(review).findByRole('alert')).toHaveTextContent('Esse CNPJ não confere. Pode conferir os números?')

    await userEvent.clear(box)
    await userEvent.type(box, '12.ABC.345/01DE-35')
    await userEvent.click(within(review).getByRole('button', { name: 'Salvar' }))

    await waitFor(() => expect(within(review).queryByLabelText('CNPJ ou CPF de quem emitiu')).not.toBeInTheDocument())
    expect(calls.filter((c) => c.method === 'PATCH').map((c) => c.body)).toEqual([
      { issuerTaxId: '11.222.333/0001-83' },
      { issuerTaxId: '12.ABC.345/01DE-35' },
    ])
    expect(within(review).getByRole('button', { name: 'Guardar para o contador' })).toBeEnabled()
  })

  it('valor digitado errado nem vai para o servidor', async () => {
    const flagged = makeDocument({ uncertain: [{ field: 'totalCents', reason: 'Não achei o valor total.' }], totalCents: null })
    const { calls } = mockApi({ 'POST /api/documents': { status: 201, body: flagged } })
    renderAt(<DocumentSheet />)
    choose(xmlFile())
    const review = await screen.findByRole('dialog', { name: 'Confira a nota' })
    expect(within(review).getByText('Não consegui ler')).toBeInTheDocument()

    await userEvent.click(within(review).getByRole('button', { name: 'Corrigir' }))
    await userEvent.type(within(review).getByLabelText('Valor total (R$)'), 'mil reais')
    await userEvent.click(within(review).getByRole('button', { name: 'Salvar' }))

    expect(within(review).getByRole('alert')).toHaveTextContent('Não entendi o valor. Escreva assim: 1.250,00')
    expect(calls.filter((c) => c.method === 'PATCH')).toHaveLength(0)
  })

  it('situação da nota (de teste): um "Entendi" e pronto', async () => {
    const test = makeDocument({
      uncertain: [{ field: 'status', reason: 'Essa nota é de teste (homologação): não vale como documento fiscal.' }],
    })
    const { calls } = mockApi({
      'POST /api/documents': { status: 201, body: test },
      'PATCH /api/documents/doc-1': { body: { ...test, uncertain: [] } },
    })
    renderAt(<DocumentSheet />)
    choose(xmlFile())
    const review = await screen.findByRole('dialog', { name: 'Confira a nota' })
    expect(within(review).getByText(/Essa nota é de teste/)).toBeInTheDocument()

    await userEvent.click(within(review).getByRole('button', { name: 'Entendi' }))

    await waitFor(() => expect(within(review).getByRole('button', { name: 'Guardar para o contador' })).toBeEnabled())
    expect(calls.find((c) => c.method === 'PATCH')?.body).toEqual({ checked: ['status'] })
  })

  it('no modo demonstração, a foto não sai do aparelho e eu explico que o XML funciona', async () => {
    store.me = makeMe({ plan: 'pro', agentMode: 'demo' })
    const { calls } = mockApi({})
    const click = vi.spyOn(HTMLInputElement.prototype, 'click').mockImplementation(() => {})
    renderAt(<DocumentSheet />)

    choose(new File(['jpeg'], 'nota.jpg', { type: 'image/jpeg' }))

    const sheet = await screen.findByRole('dialog', { name: 'Não consegui ler essa nota' })
    expect(within(sheet).getByRole('alert')).toHaveTextContent(NEEDS_AI)
    expect(calls).toHaveLength(0)
    await userEvent.click(within(sheet).getByRole('button', { name: 'Enviar o XML' }))
    expect(click).toHaveBeenCalledOnce()
  })

  it('nota que já estava aqui: diz isso e não oferece "Não guardar"', async () => {
    mockApi({ 'POST /api/documents': { status: 200, body: makeDocument({ duplicate: true }) } })
    renderAt(<DocumentSheet />)
    choose(xmlFile())
    const review = await screen.findByRole('dialog', { name: 'Confira a nota' })
    expect(within(review).getByText('Essa nota já estava aqui. Mostro como ela está.')).toBeInTheDocument()
    expect(within(review).queryByRole('button', { name: 'Não guardar' })).not.toBeInTheDocument()
    expect(within(review).getByRole('button', { name: 'Conferir depois' })).toBeInTheDocument()
  })

  it('"Não guardar" tira a nota que acabou de chegar', async () => {
    const { calls } = mockApi({
      'POST /api/documents': { status: 201, body: makeDocument() },
      'DELETE /api/documents/doc-1': { status: 204 },
    })
    renderAt(<DocumentSheet />)
    choose(xmlFile())
    const review = await screen.findByRole('dialog', { name: 'Confira a nota' })

    await userEvent.click(within(review).getByRole('button', { name: 'Não guardar' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(calls.map((c) => c.method)).toEqual(['POST', 'DELETE'])
  })

  it('o servidor recusou o arquivo: a mensagem dele e "Enviar outro arquivo"', async () => {
    mockApi({ 'POST /api/documents': { status: 413, body: { detail: 'Esse arquivo passa de 10 MB.' } } })
    renderAt(<DocumentSheet />)
    choose(xmlFile())
    const sheet = await screen.findByRole('dialog', { name: 'Não consegui ler essa nota' })
    expect(within(sheet).getByRole('alert')).toHaveTextContent('Esse arquivo passa de 10 MB.')
    expect(within(sheet).getByRole('button', { name: 'Enviar outro arquivo' })).toBeInTheDocument()
  })

  it('fechar no meio da leitura não para nada: o próximo "+" mostra o resultado primeiro', async () => {
    const reading = deferred<Reply>()
    mockApi({ 'POST /api/documents': () => reading.promise })
    const click = vi.spyOn(HTMLInputElement.prototype, 'click').mockImplementation(() => {})
    renderAt(<DocumentSheet />)
    choose(xmlFile())
    const sheet = await screen.findByRole('dialog', { name: 'Lendo sua nota…' })

    await userEvent.click(within(sheet).getByRole('button', { name: 'Fechar' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    act(() => {
      openDocumentUpload()
    })
    expect(await screen.findByRole('dialog', { name: 'Lendo sua nota…' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Fechar' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())

    reading.resolve({ status: 201, body: makeDocument() })
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    act(() => {
      openDocumentUpload()
    })
    expect(await screen.findByRole('dialog', { name: 'Confira a nota' })).toBeInTheDocument()
    expect(click).not.toHaveBeenCalled()
  })

  it('nota guardada aberta da lista: "Apagar nota" pergunta antes', async () => {
    const { calls } = mockApi({ 'DELETE /api/documents/doc-1': { status: 204 } })
    renderAt(<DocumentSheet />)

    act(() => {
      expect(openDocument(saved(makeDocument({ payables: { status: 'none', items: [], reminderIds: [] } })))).toBe(true)
    })

    const sheet = screen.getByRole('dialog', { name: 'Nota guardada' })
    expect(within(sheet).queryByRole('region')).not.toBeInTheDocument() // sem parcelas a vencer, sem pergunta
    await userEvent.click(within(sheet).getByRole('button', { name: 'Apagar nota' }))
    const confirm = screen.getByRole('alertdialog', { name: 'Apagar esta nota?' })
    expect(within(confirm).getByText(/As contas a pagar que você já marcou continuam em Rotinas\./)).toBeInTheDocument()
    await userEvent.click(within(confirm).getByRole('button', { name: 'Apagar' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(calls.map((c) => [c.method, c.path])).toEqual([['DELETE', '/api/documents/doc-1']])
  })

  it('parcelas: "Agora não" tira a pergunta', async () => {
    const doc = saved(makeDocument())
    const { calls } = mockApi({
      'POST /api/documents/doc-1/payables': { body: { ...doc, payables: { status: 'dismissed', items: [], reminderIds: [] } } },
    })
    renderAt(<DocumentSheet />)
    act(() => {
      openDocument(doc)
    })
    const sheet = screen.getByRole('dialog', { name: 'Nota guardada' })

    await userEvent.click(within(sheet).getByRole('button', { name: 'Agora não' }))

    expect(await within(sheet).findByText('Tudo bem: não vou lembrar das parcelas desta nota.')).toBeInTheDocument()
    expect(calls[0].body).toEqual({ decision: 'dismiss', reason: 'not_now' })
  })

  it('saiu da conta: nada da leitura antiga fica na tela', async () => {
    mockApi({ 'POST /api/documents': { status: 201, body: makeDocument() } })
    const { rerender } = renderAt(<DocumentSheet />)
    choose(xmlFile())
    await screen.findByRole('dialog', { name: 'Confira a nota' })

    store.me = null
    rerender(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <DocumentSheet />
      </MemoryRouter>,
    )

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })
})
