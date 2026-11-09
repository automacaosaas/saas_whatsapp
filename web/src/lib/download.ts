/** Entrega um arquivo gerado no navegador para o aparelho salvar (um download comum). */
export function saveFile(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.append(link)
  link.click()
  link.remove()
  // O download já começou; o endereço temporário pode ser liberado logo depois.
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

// Uma imagem vazia basta para o navegador dizer se aceitaria compartilhar PNGs.
const probe = () => [new File([], 'mira.png', { type: 'image/png' })]

/**
 * No celular, as imagens vão para o menu de compartilhar do aparelho: de lá, a pessoa salva nas fotos (onde o Instagram
 * procura) ou manda para outro app. No computador, e nos navegadores que não compartilham arquivos, fica o download
 * comum. "Celular" aqui é quem usa o dedo como ponteiro principal.
 */
export function canShareImages(files: File[] = probe()): boolean {
  const touch = window.matchMedia?.('(pointer: coarse)').matches ?? false
  if (!touch || typeof navigator.share !== 'function' || typeof navigator.canShare !== 'function') return false
  try {
    return navigator.canShare({ files })
  } catch {
    return false
  }
}

/**
 * Abre o menu de compartilhar com os arquivos. Precisa vir direto de um toque (o navegador recusa depois de uma
 * espera). Devolve `false` quando a pessoa fecha o menu sem escolher nada; outras falhas seguem como erro.
 */
export async function shareFiles(files: File[]): Promise<boolean> {
  try {
    await navigator.share({ files })
    return true
  } catch (err) {
    // O cancelamento chega como DOMException "AbortError" (nem todo navegador a trata como Error).
    if ((err as { name?: unknown } | null)?.name === 'AbortError') return false
    throw err
  }
}
