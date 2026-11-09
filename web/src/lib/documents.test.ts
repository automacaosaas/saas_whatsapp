import { afterEach, describe, expect, it, vi } from 'vitest'
// As categorias do servidor, como texto: as duas listas precisam ser a mesma.
import serverCategories from '../../../app/services/fiscal/categories.py?raw'
import { mockApi } from '../test/api'
import { ApiError, OFFLINE_MESSAGE, setUnauthorizedHandler } from './api'
import {
  CATEGORIES,
  documentsApi,
  documentsChanged,
  formatDay,
  formatInstant,
  formatMoney,
  formatTaxId,
  groupKey,
  isXmlFile,
  numberLine,
  onDocumentsChanged,
  onOpenDocument,
  openDocument,
  parseMoneyInput,
  preparePhoto,
  PHOTO_MAX_SIDE,
  shiftMonth,
} from './documents'
import type { FiscalDocument } from './documents'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  setUnauthorizedHandler(null)
})

const NBSP = String.fromCharCode(160)

describe('formatos em pt-BR', () => {
  it('dinheiro, do jeito que o Brasil escreve', () => {
    expect(formatMoney(125_000).replace(NBSP, ' ')).toBe('R$ 1.250,00')
    expect(formatMoney(99).replace(NBSP, ' ')).toBe('R$ 0,99')
  })

  it.each([
    ['1.250,00', 125_000],
    ['1250', 125_000],
    ['1250,5', 125_050],
    ['R$ 1.250,00', 125_000],
    [`R$${NBSP}1.250,00`, 125_000],
    ['1,250.00', 125_000],
    ['1250.50', 125_050],
    ['0,99', 99],
  ])('lê o valor digitado "%s"', (text, cents) => {
    expect(parseMoneyInput(text)).toBe(cents)
  })

  it.each(['', 'abc', '-10,00', '1,2,3', '12,345'])('não inventa um valor para "%s"', (text) => {
    expect(parseMoneyInput(text)).toBeNull()
  })

  it('data como dia, sem fuso: "2026-11-05" nunca vira o dia 4', () => {
    const today = new Date(2026, 10, 9)
    expect(formatDay('2026-11-05', today)).toBe('5 nov')
    expect(formatDay('2025-03-01', today)).toBe('1 mar 2025')
    expect(formatDay(null, today)).toBe('')
    expect(formatDay('ontem', today)).toBe('')
  })

  it('o dia de um instante é o do relógio do aparelho', () => {
    const moment = new Date(2026, 10, 8, 23, 30)
    expect(formatInstant(moment.toISOString(), new Date(2026, 10, 9))).toBe('8 nov')
    expect(formatInstant(null)).toBe('')
  })

  it('CNPJ (também o alfanumérico), CPF e a chave em grupos de 4', () => {
    expect(formatTaxId('11222333000181')).toBe('11.222.333/0001-81')
    expect(formatTaxId('12abc34501de35')).toBe('12.ABC.345/01DE-35')
    expect(formatTaxId('52998224725')).toBe('529.982.247-25')
    expect(formatTaxId(null)).toBe('')
    expect(groupKey('35261111222333000181550010000001231123456787')).toBe(
      '3526 1111 2223 3300 0181 5500 1000 0001 2311 2345 6787',
    )
    expect(numberLine({ number: '123', series: '1' })).toBe('123 · série 1')
    expect(numberLine({ number: null, series: '1' })).toBe('')
  })

  it('anda pelos meses, virando o ano', () => {
    expect(shiftMonth('2026-01', -1)).toBe('2025-12')
    expect(shiftMonth('2026-12', 1)).toBe('2027-01')
    expect(shiftMonth('2026-11', 0)).toBe('2026-11')
  })

  it('reconhece o XML pelo tipo ou pelo nome', () => {
    expect(isXmlFile(new File(['<a/>'], 'nota.xml'))).toBe(true)
    expect(isXmlFile(new File(['<a/>'], 'nota', { type: 'text/xml' }))).toBe(true)
    expect(isXmlFile(new File(['x'], 'nota.pdf', { type: 'application/pdf' }))).toBe(false)
  })

  it('as categorias são as mesmas do servidor', () => {
    const block = /CATEGORIES: dict\[str, str\] = \{([\s\S]*?)\n\}/.exec(serverCategories)?.[1] ?? ''
    const server = Object.fromEntries([...block.matchAll(/"(\w+)": "([^"]+)"/g)].map(([, id, label]) => [id, label]))
    expect(server).toEqual(CATEGORIES)
  })
})

describe('chamadas ao servidor', () => {
  it('manda o arquivo como veio, com o nome num cabeçalho (nunca no endereço)', async () => {
    const { calls } = mockApi({ 'POST /api/documents': { status: 201, body: { id: 'doc-1', duplicate: false } } })
    const file = new File(['<nfeProc/>'], 'Nota de março · João.xml', { type: 'text/xml' })

    const doc = await documentsApi.upload(file, file.name)

    expect(doc.id).toBe('doc-1')
    expect(calls.map((c) => c.path)).toEqual(['/api/documents'])
    const [, init] = vi.mocked(fetch).mock.calls[0]
    expect(init?.body).toBe(file)
    expect(init?.headers).toEqual({
      'Content-Type': 'text/xml',
      'X-File-Name': encodeURIComponent('Nota de março · João.xml'),
    })
  })

  it('PATCH, DELETE e as parcelas vão em JSON', async () => {
    const { calls } = mockApi({
      'PATCH /api/documents/doc-1': { body: { id: 'doc-1' } },
      'DELETE /api/documents/doc-1': { status: 204 },
      'POST /api/documents/doc-1/payables': { body: { id: 'doc-1' } },
      'GET /api/documents': { body: { month: '2026-10' } },
    })
    await documentsApi.update('doc-1', { checked: ['totalCents'] })
    await documentsApi.remove('doc-1')
    await documentsApi.decidePayables('doc-1', 'dismiss', 'not_now')
    await documentsApi.month('2026-10')
    expect(calls.map((c) => [c.method, c.path, c.body])).toEqual([
      ['PATCH', '/api/documents/doc-1', { checked: ['totalCents'] }],
      ['DELETE', '/api/documents/doc-1', undefined],
      ['POST', '/api/documents/doc-1/payables', { decision: 'dismiss', reason: 'not_now' }],
      ['GET', '/api/documents?month=2026-10', undefined],
    ])
  })

  it('a mensagem do servidor chega inteira; a lista de campos do 422 vira uma frase', async () => {
    mockApi({
      'POST /api/documents': { status: 413, body: { detail: 'Esse arquivo passa de 10 MB.' } },
      'PATCH /api/documents/x': { status: 422, body: { detail: [{ loc: ['body'], msg: 'x' }] } },
    })
    await expect(documentsApi.upload(new Blob(['x']), 'x')).rejects.toEqual(new ApiError(413, 'Esse arquivo passa de 10 MB.'))
    await expect(documentsApi.update('x', {})).rejects.toEqual(new ApiError(422, 'Confira os campos e tente de novo.'))
  })

  it('sem internet: a frase de sempre', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('Failed to fetch'))))
    await expect(documentsApi.month()).rejects.toEqual(new ApiError(0, OFFLINE_MESSAGE))
  })

  it('a sessão que acabou avisa a loja, como nas outras rotas', async () => {
    const ended = vi.fn()
    setUnauthorizedHandler(ended)
    mockApi({ 'POST /api/documents': { status: 401, body: { detail: 'Sua sessão expirou. Entre de novo.' } } })
    await expect(documentsApi.upload(new Blob(['x']), 'x')).rejects.toBeInstanceOf(ApiError)
    expect(ended).toHaveBeenCalledOnce()
  })

  it('o pacote do contador chega como arquivo', async () => {
    const zip = new Uint8Array([0x50, 0x4b, 0x03, 0x04])
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(zip, { status: 200, headers: { 'Content-Type': 'application/zip' } })),
    )
    const blob = await documentsApi.accountantPackage('2026-11')
    expect(new Uint8Array(await blob.arrayBuffer())).toEqual(zip)
    expect(vi.mocked(fetch).mock.calls[0][0]).toBe('/api/documents/export?month=2026-11')
  })
})

describe('foto reduzida antes de enviar', () => {
  function fakeBitmap(width: number, height: number) {
    return { width, height, close: vi.fn() }
  }

  function fakeCanvas(result: Blob | null) {
    const context = { drawImage: vi.fn() }
    const canvas = {
      width: 0,
      height: 0,
      getContext: vi.fn(() => context),
      toBlob: vi.fn((done: (blob: Blob | null) => void) => done(result)),
    }
    const create = document.createElement.bind(document)
    vi.spyOn(document, 'createElement').mockImplementation(((tag: string) =>
      tag === 'canvas' ? canvas : create(tag)) as typeof document.createElement)
    return { canvas, context }
  }

  it('foto grande vira JPEG com o lado maior em 1600 px, com a orientação da câmera', async () => {
    const bitmap = fakeBitmap(4000, 3000)
    const createImageBitmap = vi.fn(async () => bitmap)
    vi.stubGlobal('createImageBitmap', createImageBitmap)
    const jpeg = new Blob(['jpeg'], { type: 'image/jpeg' })
    const { canvas, context } = fakeCanvas(jpeg)
    const photo = new File([new Uint8Array(3_000_000)], 'IMG_0001.HEIC', { type: 'image/heic' })

    const { blob, name } = await preparePhoto(photo)

    expect(createImageBitmap).toHaveBeenCalledWith(photo, { imageOrientation: 'from-image' })
    expect([canvas.width, canvas.height]).toEqual([PHOTO_MAX_SIDE, 1200])
    expect(context.drawImage).toHaveBeenCalledWith(bitmap, 0, 0, PHOTO_MAX_SIDE, 1200)
    expect(canvas.toBlob).toHaveBeenCalledWith(expect.any(Function), 'image/jpeg', 0.85)
    expect(blob).toBe(jpeg)
    expect(name).toBe('IMG_0001.jpg')
    expect(bitmap.close).toHaveBeenCalled()
  })

  it('foto pequena, PDF e XML seguem como estão', async () => {
    vi.stubGlobal('createImageBitmap', vi.fn(async () => fakeBitmap(1200, 900)))
    const small = new File([new Uint8Array(200_000)], 'nota.jpg', { type: 'image/jpeg' })
    expect((await preparePhoto(small)).blob).toBe(small)
    const pdf = new File(['%PDF-'], 'nota.pdf', { type: 'application/pdf' })
    expect((await preparePhoto(pdf)).blob).toBe(pdf)
  })

  it('o navegador que não abre a imagem manda o original (o servidor diz se não der)', async () => {
    const photo = new File(['x'], 'nota.heic', { type: 'image/heic' })
    vi.stubGlobal('createImageBitmap', vi.fn(async () => Promise.reject(new Error('formato'))))
    expect((await preparePhoto(photo)).blob).toBe(photo)
    vi.stubGlobal('createImageBitmap', undefined)
    expect((await preparePhoto(photo)).blob).toBe(photo)
  })

  it('canvas sem resultado: vai o original', async () => {
    vi.stubGlobal('createImageBitmap', vi.fn(async () => fakeBitmap(4000, 3000)))
    fakeCanvas(null)
    const photo = new File([new Uint8Array(10)], 'nota.png', { type: 'image/png' })
    expect((await preparePhoto(photo)).blob).toBe(photo)
  })
})

describe('avisos entre as partes', () => {
  it('a lista fica sabendo quando uma nota muda, e a folha abre a nota escolhida', () => {
    const changed = vi.fn()
    const stop = onDocumentsChanged(changed)
    documentsChanged()
    stop()
    documentsChanged()
    expect(changed).toHaveBeenCalledOnce()

    const doc = { id: 'doc-1' } as FiscalDocument
    expect(openDocument(doc)).toBe(false) // ninguém escutando: a folha não está montada
    const opened = vi.fn()
    const off = onOpenDocument(opened)
    expect(openDocument(doc)).toBe(true)
    expect(opened).toHaveBeenCalledWith(doc)
    off()
  })
})
