import { api } from '../../lib/api'
import type { Carousel, CarouselPatch } from '../../lib/types'

// Espera a pessoa parar de digitar antes de salvar.
export const SAVE_DELAY_MS = 800

export type SaveState = 'idle' | 'saving' | 'saved' | 'error' | 'invalid'

export interface SaverSnapshot {
  draft: Carousel
  state: SaveState
}

type Field = keyof CarouselPatch

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)

/**
 * O rascunho de um carrossel aberto e o caminho dele até o servidor. Vive fora do editor (a tela Criar guarda um por
 * carrossel): fechar e reabrir o mesmo carrossel continua do mesmo rascunho, com o que falta salvar e o aviso de erro.
 *
 * Um pedido por vez, e o que volta para a fila depois de uma falha vai com o valor de agora de cada campo: um texto
 * velho nunca passa por cima de um mais novo.
 */
export class CarouselSaver {
  private snapshot: SaverSnapshot
  private pending: CarouselPatch = {}
  private queue: Promise<void> = Promise.resolve()
  private timer: ReturnType<typeof setTimeout> | undefined
  private readonly listeners = new Set<() => void>()
  private readonly onSaved: (carousel: Carousel) => void

  constructor(carousel: Carousel, onSaved: (carousel: Carousel) => void) {
    this.snapshot = { draft: carousel, state: 'idle' }
    this.onSaved = onSaved
  }

  readonly subscribe = (listener: () => void) => {
    this.listeners.add(listener)
    return () => {
      this.listeners.delete(listener)
    }
  }

  readonly getSnapshot = () => this.snapshot

  private set(next: Partial<SaverSnapshot>) {
    this.snapshot = { ...this.snapshot, ...next }
    this.listeners.forEach((listener) => listener())
  }

  private get dirty() {
    return Object.keys(this.pending).length > 0
  }

  /** Uma edição: entra no rascunho na hora e vai para o servidor quando a pessoa para de mexer. */
  change(patch: CarouselPatch) {
    this.set({ draft: { ...this.snapshot.draft, ...patch }, state: 'idle' })
    this.pending = { ...this.pending, ...patch }
    clearTimeout(this.timer)
    this.timer = setTimeout(this.flush, SAVE_DELAY_MS)
  }

  /** Manda agora o que ainda não foi salvo (ao fechar o editor ou em "Tentar de novo"). */
  readonly flush = () => {
    clearTimeout(this.timer)
    const patch = this.pending
    if (!this.dirty) return
    if (patch.slides?.some((s) => !s.headline.trim())) {
      this.set({ state: 'invalid' })
      return
    }
    this.pending = {}
    this.set({ state: 'saving' })
    const id = this.snapshot.draft.id
    this.queue = this.queue.then(() =>
      api.updateCarousel(id, patch).then(
        (saved) => {
          this.onSaved(saved)
          // O que ainda espera na fila e o servidor já tem (outro pedido salvou o mesmo valor) não precisa ir de novo.
          for (const field of Object.keys(this.pending) as Field[]) {
            if (same(this.pending[field], saved[field])) delete this.pending[field]
          }
          if (!this.dirty) this.set({ state: 'saved' })
        },
        () => {
          // Volta para a fila o que falhou, mas com o valor de agora: se a pessoa já mudou de novo, vale o mais novo.
          const draft = this.snapshot.draft
          const retry = Object.fromEntries((Object.keys(patch) as Field[]).map((field) => [field, draft[field]]))
          this.pending = { ...(retry as CarouselPatch), ...this.pending }
          this.set({ state: 'error' })
        },
      ),
    )
  }
}
