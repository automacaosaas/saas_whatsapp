import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Link, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { sampleCarousel } from '../lib/carousel'
import type { Carousel, Me } from '../lib/types'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { deferred, sleep } from '../test/deferred'
import { makeCarousel, makeMe, makeMeter } from '../test/fixtures'
import { LocationProbe } from '../test/LocationProbe'
import { renderAt } from '../test/utils'
import { Create } from './Create'

const store = vi.hoisted(() => ({ me: null as Me | null, refreshNotices: vi.fn(() => Promise.resolve()) }))
vi.mock('../lib/store', () => ({ useStore: () => store }))

// A exportação de verdade precisa de um navegador; aqui só conferimos o pedido feito às bibliotecas.
const exporter = vi.hoisted(() => ({
  toBlob: vi.fn(async () => new Blob(['png'], { type: 'image/png' })),
  getFontEmbedCSS: vi.fn(async () => '@font-face{}'),
  zipFile: vi.fn(),
  zipBlob: vi.fn(async () => new Blob(['zip'], { type: 'application/zip' })),
}))
vi.mock('html-to-image', () => ({ toBlob: exporter.toBlob, getFontEmbedCSS: exporter.getFontEmbedCSS }))
vi.mock('jszip', () => ({
  default: class {
    file = exporter.zipFile
    generateAsync = exporter.zipBlob
  },
}))

const carousel = makeCarousel()
const summary = { id: carousel.id, title: carousel.title, style: carousel.style, slideCount: 5, createdAt: carousel.createdAt }
const pngs = [1, 2, 3, 4, 5].map((n) => `cuidados-com-o-sorriso-0${n}.png`)

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  Reflect.deleteProperty(document, 'fonts')
  for (const name of ['share', 'canShare', 'clipboard']) Reflect.deleteProperty(navigator, name)
})

describe('Criar sem o Studio', () => {
  it.each(['free', 'pro'] as const)('no plano %s mostra o exemplo passando e o convite', async (plan) => {
    store.me = makeMe({ plan })
    mockApi({ 'GET /api/carousels': { body: { carousels: [] } } })
    renderAt(<Create />, '/criar')

    expect(screen.getByRole('heading', { level: 1, name: 'Crie carrosséis com a Luvela no plano Studio' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Conhecer o Studio/ })).toHaveAttribute('href', '/planos')
    const showcase = screen.getByRole('region', { name: sampleCarousel.title })
    expect(within(showcase).getAllByRole('group', { name: /de 5$/ })).toHaveLength(5)
    expect(screen.queryByLabelText('Sobre o que é o carrossel?')).not.toBeInTheDocument()
  })

  it('mostra o pedido de uma linha que gerou o exemplo', () => {
    store.me = makeMe({ plan: 'free' })
    mockApi({ 'GET /api/carousels': { body: { carousels: [] } } })
    renderAt(<Create />, '/criar')

    expect(screen.getByText('Um exemplo: você me pede assim e eu entrego isto.')).toBeInTheDocument()
    expect(screen.getByText(/“5 dicas para cuidar do sorriso”/)).toBeInTheDocument()
    expect(screen.getByText('Objetivo: Ensinar')).toBeInTheDocument()
    // Um botão só, sem lista de benefícios.
    expect(screen.getAllByRole('link')).toHaveLength(1)
  })

  it('quem saiu do Studio continua vendo e apagando os carrosséis que já tem', async () => {
    store.me = makeMe({ plan: 'pro' })
    const api = mockApi({
      'GET /api/carousels': { body: { carousels: [summary] } },
      'DELETE /api/carousels/car-1': { status: 204 },
    })
    renderAt(<Create />, '/criar')

    await userEvent.click(await screen.findByRole('button', { name: 'Apagar Cuidados com o sorriso' }))
    const dialog = screen.getByRole('alertdialog', { name: 'Apagar este carrossel?' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Apagar' }))

    await waitFor(() => expect(screen.queryByRole('link', { name: /Cuidados com o sorriso/ })).not.toBeInTheDocument())
    expect(api.called('DELETE', '/api/carousels/car-1')).toHaveLength(1)
    expect(store.refreshNotices).toHaveBeenCalled()
  })
})

describe('Criar no Studio', () => {
  it('só libera o pedido com um tema e manda as escolhas para a Luvela; o estilo fica para o editor', async () => {
    store.me = makeMe({ plan: 'studio' })
    const api = mockApi({
      'GET /api/carousels': { body: { carousels: [] } },
      'POST /api/carousels': { status: 201, body: carousel },
    })
    renderAt(<Create />, '/criar')
    const submit = screen.getByRole('button', { name: /Criar carrossel/ })
    const topic = screen.getByLabelText('Sobre o que é o carrossel?')
    expect(submit).toBeDisabled()
    // À vista, só o tema e o objetivo: o estilo não é mais uma pergunta do pedido.
    expect(screen.queryByRole('radio', { name: 'Noite' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Mais lâminas' })).not.toBeInTheDocument()

    await userEvent.type(topic, 'ab')
    await userEvent.tab()
    expect(screen.getByText('Escreva um tema com pelo menos 3 letras.')).toBeInTheDocument()
    expect(submit).toBeDisabled()

    await userEvent.type(topic, 'c')
    expect(submit).toBeEnabled()

    // "7 lâminas · mudar" abre o seletor e leva o foco até ele.
    await userEvent.click(screen.getByRole('button', { name: /^7 lâminas/ }))
    expect(screen.getByRole('button', { name: 'Menos lâminas' })).toHaveFocus()
    const more = screen.getByRole('button', { name: 'Mais lâminas' })
    for (let i = 0; i < 3; i++) await userEvent.click(more)
    expect(more).toBeDisabled() // 10 é o máximo
    await userEvent.click(screen.getByRole('radio', { name: 'Vender' }))
    await userEvent.click(submit)

    expect(api.called('POST', '/api/carousels')[0].body).toEqual({ topic: 'abc', goal: 'sell', slides: 10, style: 'mira' })
    expect(await screen.findByRole('heading', { level: 1, name: 'Cuidados com o sorriso' })).toBeInTheDocument()
    expect(store.refreshNotices).toHaveBeenCalled()
    // No editor o estilo continua à escolha, agora com as lâminas na frente.
    expect(screen.getByRole('radio', { name: 'Noite' })).toBeInTheDocument()
  })

  it('o contador de letras do tema só aparece perto do limite', async () => {
    store.me = makeMe({ plan: 'studio' })
    mockApi({ 'GET /api/carousels': { body: { carousels: [] } } })
    renderAt(<Create />, '/criar')
    const topic = screen.getByLabelText('Sobre o que é o carrossel?')

    await userEvent.type(topic, 'Promoção')
    expect(screen.queryByText(/\/300$/)).not.toBeInTheDocument()
    await userEvent.paste('a'.repeat(250))
    expect(screen.getByText('258/300')).toBeInTheDocument()
  })

  it('sem o plano no servidor (402), explica e leva para os planos', async () => {
    store.me = makeMe({ plan: 'studio' })
    mockApi({
      'GET /api/carousels': { body: { carousels: [] } },
      'POST /api/carousels': { status: 402, body: { detail: 'Carrosséis fazem parte do plano Studio.' } },
    })
    renderAt(<Create />, '/criar')

    await userEvent.type(screen.getByLabelText('Sobre o que é o carrossel?'), 'Promoção de verão')
    await userEvent.click(screen.getByRole('button', { name: /Criar carrossel/ }))

    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toContain('Carrosséis fazem parte do plano Studio.')
    expect(within(alert).getByRole('link', { name: 'Ver planos' })).toHaveAttribute('href', '/planos')
  })

  it('abre um carrossel com uma lâmina de cada tipo', async () => {
    store.me = makeMe({ plan: 'studio' })
    mockApi({ 'GET /api/carousels': { body: { carousels: [summary] } }, 'GET /api/carousels/car-1': { body: carousel } })
    renderAt(<Create />, '/criar?c=car-1')

    const viewer = await screen.findByRole('region', { name: 'Cuidados com o sorriso' })
    const slides = within(viewer).getAllByRole('group', { name: /de 5$/ })
    expect(slides).toHaveLength(5)
    expect(within(slides[0]).getByText('Sorria sem medo')).toBeInTheDocument()
    expect(within(slides[1]).getByText('02')).toBeInTheDocument()
    expect(within(slides[2]).getByText('Fio dental')).toBeInTheDocument()
    expect(within(slides[3]).getByText('Equipe da clínica')).toBeInTheDocument()
    expect(within(slides[4]).getByText('Agende sua visita')).toBeInTheDocument()
    expect(within(slides[4]).getByText('5/5')).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Legenda' })).toHaveValue('Seu sorriso agradece! #saudebucal')
  })

  it('editar um texto salva sozinho (PATCH) e avisa "Salvo"', async () => {
    store.me = makeMe({ plan: 'studio' })
    const api = mockApi({
      'GET /api/carousels': { body: { carousels: [summary] } },
      'GET /api/carousels/car-1': { body: carousel },
      'PATCH /api/carousels/car-1': (body) => ({ body: { ...carousel, ...(body as object) } }),
    })
    renderAt(<Create />, '/criar?c=car-1')

    await userEvent.click(await screen.findByRole('button', { name: 'Sorria sem medo' }))
    const field = screen.getByRole('textbox', { name: 'Título da lâmina 1' })
    await userEvent.clear(field)
    await userEvent.type(field, 'Sorriso bonito')

    await waitFor(() => expect(api.called('PATCH', '/api/carousels/car-1')).toHaveLength(1))
    const sent = api.called('PATCH', '/api/carousels/car-1')[0].body as { slides: { headline: string }[] }
    expect(sent.slides).toHaveLength(5)
    expect(sent.slides[0].headline).toBe('Sorriso bonito')
    expect(await screen.findByText('Salvo')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('radio', { name: 'Noite' }))
    await waitFor(() => expect(api.called('PATCH', '/api/carousels/car-1')).toHaveLength(2))
    expect(api.called('PATCH', '/api/carousels/car-1')[1].body).toEqual({ style: 'night' })
  })

  it('as miniaturas levam a qualquer lâmina do carrossel aberto', async () => {
    store.me = makeMe({ plan: 'studio' })
    mockApi({ 'GET /api/carousels': { body: { carousels: [summary] } }, 'GET /api/carousels/car-1': { body: carousel } })
    renderAt(<Create />, '/criar?c=car-1')

    const strip = await screen.findByRole('group', { name: 'Escolher lâmina' })
    expect(within(strip).getAllByRole('button')).toHaveLength(5)
    await userEvent.click(within(strip).getByRole('button', { name: 'Lâmina 5: Agende sua visita' }))

    expect(screen.getByText('Lâmina 5 de 5')).toBeInTheDocument()
    expect(within(strip).getByRole('button', { name: 'Lâmina 5: Agende sua visita' })).toHaveAttribute('aria-current', 'true')
    expect(screen.getByRole('button', { name: 'Só a lâmina 5' })).toBeInTheDocument()
  })
})

/** A exportação sem navegador: as fontes prontas, os endereços temporários e cada download que sairia. */
function stubExport() {
  Object.defineProperty(document, 'fonts', { configurable: true, value: { ready: Promise.resolve() } })
  vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:mira')
  vi.spyOn(URL, 'revokeObjectURL').mockReturnValue(undefined)
  const downloads: string[] = []
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    downloads.push(this.download)
  })
  exporter.toBlob.mockClear()
  exporter.zipFile.mockClear()
  return downloads
}

/** Um celular: o dedo é o ponteiro principal e o navegador compartilha arquivos. */
function stubPhone(share: (data: ShareData) => Promise<void>) {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: query === '(pointer: coarse)',
    media: query,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
    addListener: () => undefined,
    removeListener: () => undefined,
  }))
  const spy = vi.fn(share)
  Object.defineProperty(navigator, 'share', { configurable: true, value: spy })
  Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => true })
  return spy
}

function openCarousel() {
  store.me = makeMe({ plan: 'studio' })
  mockApi({ 'GET /api/carousels': { body: { carousels: [summary] } }, 'GET /api/carousels/car-1': { body: carousel } })
  renderAt(<Create />, '/criar?c=car-1')
}

async function openSaveSheet(button = 'Salvar as 5 lâminas', title = button) {
  await userEvent.click(await screen.findByRole('button', { name: button }))
  return screen.getByRole('dialog', { name: title })
}

describe('Criar: salvar as lâminas', () => {
  it('no computador, um toque baixa todas num .zip, em PNG de 1080×1350', async () => {
    const downloads = stubExport()
    openCarousel()

    const sheet = await openSaveSheet()
    await waitFor(() => expect(downloads).toEqual(['cuidados-com-o-sorriso.zip']))
    expect(within(sheet).getByText('Pronto! Baixei as 5 lâminas num .zip.')).toBeInTheDocument()
    expect(within(sheet).queryByRole('button', { name: 'Salvar no celular' })).not.toBeInTheDocument()

    expect(exporter.toBlob).toHaveBeenCalledTimes(5)
    const [node, options] = exporter.toBlob.mock.calls[0] as unknown as [HTMLElement, object]
    expect(options).toMatchObject({ width: 1080, height: 1350, canvasWidth: 1080, canvasHeight: 1350, pixelRatio: 1 })
    expect(options).toMatchObject({ fontEmbedCSS: '@font-face{}' })
    expect(node.style.width).toBe('1080px')
    expect(node.style.height).toBe('1350px')
    expect(exporter.zipFile.mock.calls.map(([name]) => name)).toEqual(pngs)

    // "Baixar de novo" é um toque só, sem preparar tudo outra vez.
    await userEvent.click(within(sheet).getByRole('button', { name: 'Baixar de novo' }))
    await waitFor(() => expect(downloads).toHaveLength(2))
    expect(exporter.toBlob).toHaveBeenCalledTimes(5)
  })

  it('"Só a lâmina N" salva só a que está na tela, em PNG', async () => {
    const downloads = stubExport()
    openCarousel()

    await userEvent.click(await screen.findByRole('button', { name: 'Lâmina 3: Todo dia' }))
    const sheet = await openSaveSheet('Só a lâmina 3', 'Salvar a lâmina 3')

    await waitFor(() => expect(downloads).toEqual(['cuidados-com-o-sorriso-03.png']))
    expect(within(sheet).getByText('Pronto! Baixei a lâmina 3.')).toBeInTheDocument()
    expect(exporter.toBlob).toHaveBeenCalledTimes(1)
    expect(exporter.zipFile).not.toHaveBeenCalled()
  })

  it('no celular, entrega as PNGs ao menu de compartilhar num segundo toque, sem .zip', async () => {
    const downloads = stubExport()
    const share = stubPhone(async () => undefined)
    const writeText = vi.fn(async () => undefined)
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } })
    openCarousel()

    const sheet = await openSaveSheet()
    const save = within(sheet).getByRole('button', { name: 'Salvar no celular' })
    await waitFor(() => expect(save).toBeEnabled())
    expect(within(sheet).getByText('Prontas! No menu do celular, escolha onde salvar.')).toBeInTheDocument()
    expect(share).not.toHaveBeenCalled() // o menu só abre com o toque em "Salvar no celular"

    await userEvent.click(save)
    expect(share).toHaveBeenCalledOnce()
    const { files } = share.mock.calls[0][0] as { files: File[] }
    expect(files.map((f) => f.name)).toEqual(pngs)
    expect(files.every((f) => f.type === 'image/png')).toBe(true)
    expect(await within(sheet).findByText('Pronto! Agora é só escolher as fotos no Instagram.')).toBeInTheDocument()
    expect(downloads).toEqual([])

    // A legenda vai junto para colar no Instagram.
    await userEvent.click(within(sheet).getByRole('button', { name: 'Copiar legenda' }))
    expect(writeText).toHaveBeenCalledWith('Seu sorriso agradece! #saudebucal')
    expect(within(sheet).getByRole('button', { name: 'Legenda copiada!' })).toBeInTheDocument()
  })

  it('quem fecha o menu do celular sem escolher não vê aviso nenhum e pode tocar de novo', async () => {
    stubExport()
    const share = stubPhone(() => Promise.reject(new DOMException('Cancelado', 'AbortError')))
    openCarousel()

    const sheet = await openSaveSheet()
    const save = within(sheet).getByRole('button', { name: 'Salvar no celular' })
    await waitFor(() => expect(save).toBeEnabled())
    await userEvent.click(save)

    await waitFor(() => expect(save).toBeEnabled())
    expect(share).toHaveBeenCalledOnce()
    expect(within(sheet).queryByText(/Pronto!/)).not.toBeInTheDocument()
    expect(within(sheet).queryByRole('alert')).not.toBeInTheDocument()
  })

  it('se o menu do celular não abrir, oferece baixar num .zip', async () => {
    const downloads = stubExport()
    stubPhone(() => Promise.reject(new TypeError('Não deu')))
    openCarousel()

    const sheet = await openSaveSheet()
    const save = within(sheet).getByRole('button', { name: 'Salvar no celular' })
    await waitFor(() => expect(save).toBeEnabled())
    await userEvent.click(save)

    expect(await within(sheet).findByRole('alert')).toHaveTextContent('Não consegui abrir o menu do celular.')
    await userEvent.click(within(sheet).getByRole('button', { name: 'Baixar num .zip' }))
    await waitFor(() => expect(downloads).toEqual(['cuidados-com-o-sorriso.zip']))
    expect(within(sheet).getByText('Pronto! Baixei as 5 lâminas num .zip.')).toBeInTheDocument()
  })

  it('se as imagens não saírem, explica e deixa tentar de novo', async () => {
    const downloads = stubExport()
    exporter.toBlob.mockRejectedValueOnce(new Error('canvas'))
    openCarousel()

    const sheet = await openSaveSheet()
    expect(await within(sheet).findByRole('alert')).toHaveTextContent('Não consegui gerar as imagens. Tente de novo.')
    expect(downloads).toEqual([])

    await userEvent.click(within(sheet).getByRole('button', { name: 'Tentar de novo' }))
    await waitFor(() => expect(downloads).toEqual(['cuidados-com-o-sorriso.zip']))
    expect(within(sheet).queryByRole('alert')).not.toBeInTheDocument()
  })

  it('fechar a folha no meio do preparo cancela: nada é baixado depois', async () => {
    const downloads = stubExport()
    const held = deferred<Blob>()
    exporter.toBlob.mockImplementationOnce(() => held.promise)
    openCarousel()

    const sheet = await openSaveSheet()
    expect(await within(sheet).findByText(/Preparando as imagens no tamanho certo do Instagram/)).toBeInTheDocument()
    expect(within(sheet).getByText('1 de 5')).toBeInTheDocument()
    await userEvent.click(within(sheet).getByRole('button', { name: 'Fechar' }))
    held.resolve(new Blob(['png'], { type: 'image/png' }))
    await sleep(100)

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(downloads).toEqual([])
    expect(exporter.toBlob).toHaveBeenCalledTimes(1)
  })
})

/** Criar dentro das rotas de verdade, com um atalho para Conversas e o endereço à vista. */
function renderRoutes(path: string) {
  renderAt(
    <>
      <Routes>
        <Route path="/criar" element={<Create />} />
        <Route path="/conversas" element={<h1>Conversas</h1>} />
      </Routes>
      <Link to="/conversas">Ir para Conversas</Link>
      <Link to="/criar">Voltar ao Criar</Link>
      <LocationProbe />
    </>,
    path,
  )
}

const where = () => screen.getByTestId('location').textContent
const captionBox = () => screen.getByRole('textbox', { name: 'Legenda' })
const captions = (api: ReturnType<typeof mockApi>) =>
  api.called('PATCH', '/api/carousels/car-1').map((c) => (c.body as { caption?: string }).caption)

describe('Criar: salvar sem perder texto', () => {
  it('depois de uma falha, a nova tentativa manda o texto de agora, nunca o antigo', async () => {
    store.me = makeMe({ plan: 'studio' })
    const first = deferred<Reply>()
    let n = 0
    const api = mockApi({
      'GET /api/carousels': { body: { carousels: [summary] } },
      'GET /api/carousels/car-1': { body: carousel },
      'PATCH /api/carousels/car-1': (body) => {
        n += 1
        if (n === 1) return first.promise
        if (n === 2) return { status: 502, body: { detail: 'Fora do ar.' } }
        return { body: { ...carousel, ...(body as object) } }
      },
    })
    renderRoutes('/criar?c=car-1')
    const box = await screen.findByRole('textbox', { name: 'Legenda' })

    await userEvent.type(box, 'A')
    await waitFor(() => expect(captions(api)).toHaveLength(1)) // o 1º pedido sai e fica sem resposta
    await userEvent.type(box, 'B')
    await sleep(1000) // passa o tempo de "parar de digitar": o 2º pedido entra na fila atrás do 1º
    first.resolve({ status: 502, body: { detail: 'Fora do ar.' } })

    const retry = await screen.findByRole('button', { name: 'Tentar de novo' })
    await userEvent.click(retry)

    await waitFor(() => expect(captions(api)).toHaveLength(3))
    expect(captions(api)).toEqual([`${carousel.caption}A`, `${carousel.caption}AB`, `${carousel.caption}AB`])
    expect(captionBox()).toHaveValue(`${carousel.caption}AB`)
    expect(await screen.findByText('Salvo')).toBeInTheDocument()
  })

  it('se o pedido mais novo salvou, o que tinha falhado antes não volta a ser enviado', async () => {
    store.me = makeMe({ plan: 'studio' })
    const first = deferred<Reply>()
    let n = 0
    const api = mockApi({
      'GET /api/carousels': { body: { carousels: [summary] } },
      'GET /api/carousels/car-1': { body: carousel },
      'PATCH /api/carousels/car-1': (body) => {
        n += 1
        return n === 1 ? first.promise : { body: { ...carousel, ...(body as object) } }
      },
    })
    renderRoutes('/criar?c=car-1')
    const box = await screen.findByRole('textbox', { name: 'Legenda' })

    await userEvent.type(box, 'A')
    await waitFor(() => expect(captions(api)).toHaveLength(1))
    await userEvent.type(box, 'B')
    await sleep(1000)
    first.resolve({ status: 502, body: { detail: 'Fora do ar.' } })

    expect(await screen.findByText('Salvo')).toBeInTheDocument()
    // Fechar o editor não manda o texto velho por cima do novo.
    await userEvent.click(screen.getByRole('link', { name: /Novo carrossel/ }))
    await sleep(100)
    expect(captions(api)).toEqual([`${carousel.caption}A`, `${carousel.caption}AB`])
  })

  it('reabrir enquanto o último salvamento ainda vai a caminho mostra o texto novo e continua dele', async () => {
    store.me = makeMe({ plan: 'studio' })
    const first = deferred<Reply>()
    let n = 0
    const api = mockApi({
      'GET /api/carousels': { body: { carousels: [summary] } },
      'GET /api/carousels/car-1': { body: carousel },
      'PATCH /api/carousels/car-1': (body) => {
        n += 1
        return n === 1 ? first.promise : { body: { ...carousel, ...(body as object) } }
      },
    })
    renderRoutes('/criar?c=car-1')

    await userEvent.type(await screen.findByRole('textbox', { name: 'Legenda' }), ' NOVO')
    await userEvent.click(screen.getByRole('link', { name: /Novo carrossel/ })) // fechar salva na hora
    await waitFor(() => expect(captions(api)).toHaveLength(1))
    await userEvent.click(screen.getByRole('link', { name: /Cuidados com o sorriso/ }))

    expect(captionBox()).toHaveValue(`${carousel.caption} NOVO`)
    first.resolve({ body: { ...carousel, caption: `${carousel.caption} NOVO` } })
    await userEvent.type(captionBox(), '!')

    await waitFor(() => expect(captions(api)).toHaveLength(2))
    expect(captions(api)[1]).toBe(`${carousel.caption} NOVO!`)
  })

  it('se o salvamento ao fechar falhar, reabrir mostra o texto e o "Tentar de novo"', async () => {
    store.me = makeMe({ plan: 'studio' })
    const api = mockApi({
      'GET /api/carousels': { body: { carousels: [summary] } },
      'GET /api/carousels/car-1': { body: carousel },
      'PATCH /api/carousels/car-1': () => Promise.reject(new TypeError('Failed to fetch')),
    })
    renderRoutes('/criar?c=car-1')

    await userEvent.type(await screen.findByRole('textbox', { name: 'Legenda' }), ' NOVO')
    await userEvent.click(screen.getByRole('link', { name: /Novo carrossel/ }))
    await waitFor(() => expect(captions(api)).toHaveLength(1))
    await sleep(50)
    await userEvent.click(screen.getByRole('link', { name: /Cuidados com o sorriso/ }))

    expect(captionBox()).toHaveValue(`${carousel.caption} NOVO`)
    expect(await screen.findByRole('button', { name: 'Tentar de novo' })).toBeInTheDocument()
  })
})

describe('Criar: o carrossel fica pronto depois', () => {
  const fresh: Carousel = makeCarousel({ id: 'new-1', title: 'Promoção de verão' })

  function generation() {
    const post = deferred<Reply>()
    const list = [summary]
    const api = mockApi({
      'GET /api/carousels': () => ({ body: { carousels: list } }),
      'GET /api/carousels/car-1': { body: carousel },
      'POST /api/carousels': () => post.promise,
    })
    return {
      api,
      finish: () => {
        list.unshift({ id: fresh.id, title: fresh.title, style: fresh.style, slideCount: 5, createdAt: fresh.createdAt })
        post.resolve({ status: 201, body: fresh })
      },
    }
  }

  async function startGenerating() {
    await userEvent.type(screen.getByLabelText('Sobre o que é o carrossel?'), 'Promoção de verão')
    await userEvent.click(screen.getByRole('button', { name: /Criar carrossel/ }))
    expect(await screen.findByText(/Pode levar um minutinho/)).toBeInTheDocument()
  }

  it('quem foi para Conversas não é puxado de volta para o Criar', async () => {
    store.me = makeMe({ plan: 'studio' })
    const { finish } = generation()
    renderRoutes('/criar')
    await startGenerating()

    await userEvent.click(screen.getByRole('link', { name: 'Ir para Conversas' }))
    expect(where()).toBe('/conversas')
    finish()
    await sleep(100)

    expect(where()).toBe('/conversas')
    expect(screen.getByRole('heading', { name: 'Conversas' })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('link', { name: 'Voltar ao Criar' }))
    expect(await screen.findByRole('link', { name: /Promoção de verão/ })).toBeInTheDocument()
  })

  it('quem volta para o Criar antes de terminar continua esperando o mesmo pedido (e não pede outro)', async () => {
    store.me = makeMe({ plan: 'studio' })
    const { api, finish } = generation()
    renderRoutes('/criar')
    await startGenerating()

    await userEvent.click(screen.getByRole('link', { name: 'Ir para Conversas' }))
    await userEvent.click(screen.getByRole('link', { name: 'Voltar ao Criar' }))

    expect(await screen.findByText(/Pode levar um minutinho/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Criando…/ })).toBeDisabled()
    finish()

    expect(await screen.findByRole('heading', { level: 1, name: 'Promoção de verão' })).toBeInTheDocument()
    expect(where()).toBe('/criar?c=new-1')
    expect(api.called('POST', '/api/carousels')).toHaveLength(1)
  })

  it('quem abriu outro carrossel enquanto esperava continua nele, e fica sabendo que o novo ficou pronto', async () => {
    store.me = makeMe({ plan: 'studio' })
    const { finish } = generation()
    renderRoutes('/criar')
    await startGenerating()

    await userEvent.click(await screen.findByRole('link', { name: /Cuidados com o sorriso/ }))
    expect(await screen.findByRole('heading', { level: 1, name: 'Cuidados com o sorriso' })).toBeInTheDocument()
    finish()

    expect(await screen.findByText(/Seu carrossel “Promoção de verão” ficou pronto/)).toBeInTheDocument()
    expect(where()).toBe('/criar?c=car-1')
    expect(screen.getByRole('heading', { level: 1, name: 'Cuidados com o sorriso' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Abrir' })).toHaveAttribute('href', '/criar?c=new-1')
  })
})

describe('Criar: a lista de carrosséis', () => {
  it('se a lista não carregar, diz isso e deixa tentar de novo', async () => {
    store.me = makeMe({ plan: 'pro' })
    let fail = true
    mockApi({
      'GET /api/carousels': () => (fail ? { status: 500, body: {} } : { body: { carousels: [summary] } }),
    })
    renderAt(<Create />, '/criar')

    expect(await screen.findByText(/Não consegui carregar seus carrosséis/)).toBeInTheDocument()
    fail = false
    await userEvent.click(screen.getByRole('button', { name: 'Tentar de novo' }))

    expect(await screen.findByRole('link', { name: /Cuidados com o sorriso/ })).toBeInTheDocument()
    expect(screen.queryByText(/Não consegui carregar seus carrosséis/)).not.toBeInTheDocument()
  })
})

describe('Criar: capricho máximo (Studio)', () => {
  const premiumUsage = (used: number, state: 'ok' | 'limit') => ({
    body: {
      plan: 'studio',
      period: '2026-11',
      resetsOn: '2026-12-01',
      meters: ['carousels'],
      items: [
        { metric: 'carousels', used, limit: 20, remaining: 20 - used, percent: used * 5, period: '2026-11', state: 'ok', includedIn: 'studio' },
        { metric: 'carousels_premium', used, limit: 5, remaining: 5 - used, percent: used * 20, period: '2026-11', state, includedIn: 'studio' },
      ],
      demo: false,
      // A lua do mês vem junto (o Criar lê só o capricho máximo das medidas; os carrosséis não enchem a lua).
      meter: makeMeter({ plan: 'studio', carousels: { used, limit: 20, premiumUsed: used, premiumLimit: 5 } }),
    },
  })

  it('é uma escolha desligada por padrão, e só quando escolhida vai no pedido', async () => {
    store.me = makeMe({ plan: 'studio' })
    const api = mockApi({
      'GET /api/carousels': { body: { carousels: [] } },
      'GET /api/usage': premiumUsage(1, 'ok'),
      'POST /api/carousels': { status: 201, body: carousel },
    })
    renderAt(<Create />, '/criar')

    const best = screen.getByRole('checkbox', { name: 'Capricho máximo' })
    expect(best).not.toBeChecked()
    await waitFor(() =>
      expect(best).toHaveAccessibleDescription('Eu uso a IA mais capaz para caprichar ainda mais. Até 5 por mês.'),
    )
    await userEvent.type(screen.getByLabelText('Sobre o que é o carrossel?'), 'Promoção de verão')
    await userEvent.click(best)
    await userEvent.click(screen.getByRole('button', { name: /Criar carrossel/ }))

    expect(api.called('POST', '/api/carousels')[0].body).toEqual({
      topic: 'Promoção de verão',
      goal: 'teach',
      slides: 7,
      style: 'mira',
      premium: true,
    })
    // Pronto (ou recusado), o uso do mês é buscado de novo: o seletor acompanha a franquia.
    await waitFor(() => expect(api.called('GET', '/api/usage')).toHaveLength(2))
  })

  it('quando os do mês acabam, fica desligado e diz quando volta', async () => {
    store.me = makeMe({ plan: 'studio' })
    mockApi({ 'GET /api/carousels': { body: { carousels: [] } }, 'GET /api/usage': premiumUsage(5, 'limit') })
    renderAt(<Create />, '/criar')

    const best = await screen.findByRole('checkbox', { name: 'Capricho máximo' })
    await waitFor(() => expect(best).toBeDisabled())
    expect(best).toHaveAccessibleDescription('Você já usou os 5 deste mês. Volta em 1º de dezembro.')
  })

  it('sem o uso do mês, continua à escolha (o servidor confere a franquia de qualquer jeito)', async () => {
    store.me = makeMe({ plan: 'studio' })
    mockApi({ 'GET /api/carousels': { body: { carousels: [] } }, 'GET /api/usage': { status: 500, body: {} } })
    renderAt(<Create />, '/criar')

    const best = screen.getByRole('checkbox', { name: 'Capricho máximo' })
    await sleep(50)
    expect(best).toBeEnabled()
    expect(best).toHaveAccessibleDescription('Eu uso a IA mais capaz para caprichar ainda mais.')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('fora do Studio, nem o seletor nem a busca do uso aparecem', async () => {
    store.me = makeMe({ plan: 'pro' })
    const api = mockApi({ 'GET /api/carousels': { body: { carousels: [] } } })
    renderAt(<Create />, '/criar')
    await sleep(20)
    expect(screen.queryByRole('checkbox', { name: 'Capricho máximo' })).not.toBeInTheDocument()
    expect(api.called('GET', '/api/usage')).toHaveLength(0)
  })
})
