import { afterEach, describe, expect, it, vi } from 'vitest'
import { canShareImages, saveFile, shareFiles } from './download'

/** Ponteiro principal do aparelho: o dedo (celular) ou o mouse (computador). */
function pointer(kind: 'coarse' | 'fine') {
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: query === `(pointer: ${kind})`, media: query }))
}

function stubShare(canShare: (data: ShareData) => boolean) {
  const share = vi.fn(async (data: ShareData) => {
    void data
  })
  Object.defineProperty(navigator, 'share', { configurable: true, value: share })
  Object.defineProperty(navigator, 'canShare', { configurable: true, value: vi.fn(canShare) })
  return share
}

const png = () => [new File(['png'], 'a.png', { type: 'image/png' })]

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  Reflect.deleteProperty(navigator, 'share')
  Reflect.deleteProperty(navigator, 'canShare')
})

describe('para onde vão as imagens', () => {
  it('no celular que compartilha arquivos, vão para o menu de compartilhar', () => {
    pointer('coarse')
    stubShare(() => true)
    expect(canShareImages()).toBe(true)
  })

  it('confere com as imagens de verdade, quando elas já existem', () => {
    pointer('coarse')
    stubShare((data) => data.files?.[0]?.name === 'a.png')
    expect(canShareImages(png())).toBe(true)
  })

  it('no computador fica o download comum, mesmo que o navegador saiba compartilhar', () => {
    pointer('fine')
    stubShare(() => true)
    expect(canShareImages()).toBe(false)
  })

  it('sem compartilhar arquivos, fica o download comum', () => {
    pointer('coarse')
    expect(canShareImages()).toBe(false) // navegador sem o menu de compartilhar
    stubShare(() => false)
    expect(canShareImages()).toBe(false) // tem o menu, mas não aceita arquivos
    stubShare(() => {
      throw new TypeError('Arquivos demais')
    })
    expect(canShareImages()).toBe(false)
  })

  it('sem como saber o ponteiro (navegador antigo), fica o download comum', () => {
    stubShare(() => true)
    expect(canShareImages()).toBe(false)
  })
})

describe('shareFiles', () => {
  it('entrega os arquivos ao menu e diz se a pessoa escolheu um destino', async () => {
    const share = stubShare(() => true)
    const files = png()

    await expect(shareFiles(files)).resolves.toBe(true)
    expect(share).toHaveBeenCalledWith({ files })

    share.mockRejectedValueOnce(new DOMException('Cancelado', 'AbortError'))
    await expect(shareFiles(files)).resolves.toBe(false)
  })

  it('outras falhas seguem como erro, para a tela oferecer o download', async () => {
    const share = stubShare(() => true)
    share.mockRejectedValueOnce(new DOMException('Sem o toque', 'NotAllowedError'))
    await expect(shareFiles(png())).rejects.toMatchObject({ name: 'NotAllowedError' })
  })
})

describe('saveFile', () => {
  it('baixa com o nome pedido e libera o endereço temporário depois', () => {
    vi.useFakeTimers()
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:mira')
    const revoke = vi.spyOn(URL, 'revokeObjectURL').mockReturnValue(undefined)
    const clicked: string[] = []
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
      clicked.push(`${this.download} ${this.href}`)
    })

    saveFile(new Blob(['zip']), 'carrossel.zip')
    expect(clicked).toEqual(['carrossel.zip blob:mira'])
    expect(document.querySelector('a[download]')).toBeNull() // o link some da página
    vi.advanceTimersByTime(1000)
    expect(revoke).toHaveBeenCalledWith('blob:mira')
    vi.useRealTimers()
  })
})
