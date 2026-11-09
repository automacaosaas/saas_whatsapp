import { afterEach, describe, expect, it, vi } from 'vitest'
import { ExportUnavailable, renderSlides, zipFiles } from './exportSlides'

const image = vi.hoisted(() => ({
  toBlob: vi.fn(async () => new Blob(['png'], { type: 'image/png' })),
}))
vi.mock('html-to-image', () => ({ toBlob: image.toBlob, getFontEmbedCSS: async () => '@font-face{}' }))

// Versão nova no ar com a página antiga aberta: a parte do .zip não está mais no cache e o import falha.
vi.mock('jszip', () => {
  throw new TypeError('Failed to fetch dynamically imported module')
})

const nodes = () => [1, 2, 3].map(() => document.createElement('div'))

afterEach(() => {
  Reflect.deleteProperty(document, 'fonts')
  image.toBlob.mockClear()
})

describe('exportação das lâminas', () => {
  it('quando a parte que gera o .zip não carrega, avisa de um jeito que a tela sabe explicar (atualizar a página)', async () => {
    await expect(zipFiles([{ name: 'a.png', blob: new Blob(['x']) }])).rejects.toBeInstanceOf(ExportUnavailable)
  })

  it('conta cada lâmina pronta, para a folha mostrar o andamento', async () => {
    Object.defineProperty(document, 'fonts', { configurable: true, value: { ready: Promise.resolve() } })
    const done: number[] = []

    await expect(renderSlides(nodes(), { onProgress: (n) => done.push(n) })).resolves.toHaveLength(3)
    expect(done).toEqual([1, 2, 3])
  })

  it('para antes da próxima lâmina quando a folha fecha no meio', async () => {
    Object.defineProperty(document, 'fonts', { configurable: true, value: { ready: Promise.resolve() } })
    const controller = new AbortController()
    image.toBlob.mockImplementationOnce(async () => {
      controller.abort()
      return new Blob(['png'], { type: 'image/png' })
    })

    await expect(renderSlides(nodes(), { signal: controller.signal })).rejects.toMatchObject({ name: 'AbortError' })
    expect(image.toBlob).toHaveBeenCalledTimes(1)
  })
})
