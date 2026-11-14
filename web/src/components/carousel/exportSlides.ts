// Exportação das lâminas. As bibliotecas só carregam quando alguém salva, para não pesar na abertura do app.
import { SLIDE_H, SLIDE_W } from './SlideCanvas'

// pixelRatio 1: o PNG sai com 1080×1350 exatos, em qualquer tela.
const size = { width: SLIDE_W, height: SLIDE_H, canvasWidth: SLIDE_W, canvasHeight: SLIDE_H, pixelRatio: 1 }

/**
 * A parte do app que gera as imagens não chegou: sem internet, ou uma versão nova da Luvela entrou no ar com esta página
 * ainda aberta (a parte antiga saiu do cache). Atualizar a página resolve.
 */
export class ExportUnavailable extends Error {}

async function load<T>(importer: () => Promise<T>): Promise<T> {
  try {
    return await importer()
  } catch (err) {
    throw new ExportUnavailable(err instanceof Error ? err.message : 'A exportação não carregou.')
  }
}

interface RenderOptions {
  /** Quem fechou a folha no meio: para antes da próxima lâmina. */
  signal?: AbortSignal
  /** Quantas lâminas já viraram imagem. */
  onProgress?: (done: number) => void
}

/** PNGs das lâminas renderizadas em tamanho real (fora da tela), na mesma ordem. */
export async function renderSlides(nodes: HTMLElement[], { signal, onProgress }: RenderOptions = {}): Promise<Blob[]> {
  const { getFontEmbedCSS, toBlob } = await load(() => import('html-to-image'))
  await document.fonts.ready
  signal?.throwIfAborted()
  // A fonte é a mesma em todas as lâminas: embute uma vez só.
  const fontEmbedCSS = await getFontEmbedCSS(nodes[0], size)
  const blobs: Blob[] = []
  for (const node of nodes) {
    signal?.throwIfAborted()
    const blob = await toBlob(node, { ...size, fontEmbedCSS })
    if (!blob) throw new Error('A lâmina não virou imagem.')
    blobs.push(blob)
    onProgress?.(blobs.length)
  }
  signal?.throwIfAborted()
  return blobs
}

export async function zipFiles(files: { name: string; blob: Blob }[]): Promise<Blob> {
  const { default: JSZip } = await load(() => import('jszip'))
  const zip = new JSZip()
  for (const { name, blob } of files) zip.file(name, blob)
  return zip.generateAsync({ type: 'blob' })
}
