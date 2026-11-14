import { SCRUB_END } from './types'
import type { Enhancer } from './types'

/**
 * A língua única da rolagem (spec v2, D8 e 5.1): cada `[data-scrub]` recebe a variável CSS `--p` (0 a 1, duas casas),
 * e o CSS faz o resto. O flutuar do herói, os celulares subindo e o envelope abrindo leem todos `--p`.
 *
 * - `data-scrub="hero"`: a rolagem da página de 0 a 80% da altura do herói (a `<section>` em volta). Só a partir de
 *   768 px; abaixo disso fica em 0.
 * - `data-scrub="rise"`: o topo do elemento indo de 100% a 35% da altura da janela.
 * - `data-scrub="open"`: de 85% a 40%.
 *
 * Um ouvinte passivo de rolagem e um `requestAnimationFrame` para a página inteira; cada elemento só é calculado
 * enquanto cruza a tela. O servidor escreve o valor de descanso no próprio elemento (`--p:0` no herói, `--p:1` nos
 * outros): sem JavaScript e com menos movimento, é ele que vale (aqui, com menos movimento, o realce só reescreve o
 * descanso e não ouve nada). Na primeira vez que `--p` chega a 1, o elemento solta o evento `scrub:end`.
 */
export type ScrubKind = 'hero' | 'rise' | 'open'

export const SCRUB_RANGES = {
  /** Fração da altura do herói. */
  hero: 0.8,
  /** O topo do elemento, em frações da altura da janela: do começo ao fim. */
  rise: [1, 0.35],
  open: [0.85, 0.4],
} as const

/** Abaixo desta largura o herói não acompanha a rolagem. */
export const HERO_SCRUB_MIN_WIDTH = 768

const REST: Record<ScrubKind, number> = { hero: 0, rise: 1, open: 1 }

const clamp01 = (value: number) => Math.min(1, Math.max(0, value))

const isKind = (value: string | undefined): value is ScrubKind => value === 'hero' || value === 'rise' || value === 'open'

/** O progresso de um elemento, puro (os testes usam): `top` e `height` são do elemento ou, no herói, da seção. */
export function scrubProgress(kind: ScrubKind, box: { top: number; height: number }, viewport: { width: number; height: number }): number {
  if (kind === 'hero') {
    if (viewport.width < HERO_SCRUB_MIN_WIDTH || box.height <= 0) return 0
    // `box.top` é o topo da seção do herói na janela: 0 no começo da página, negativo conforme a página rola.
    return clamp01(-box.top / (SCRUB_RANGES.hero * box.height))
  }
  const [from, to] = SCRUB_RANGES[kind]
  if (viewport.height <= 0) return REST[kind]
  return clamp01((from * viewport.height - box.top) / ((from - to) * viewport.height))
}

interface Entry {
  el: HTMLElement
  kind: ScrubKind
  /** No herói, a seção em volta; nos outros, o próprio elemento. */
  measure: HTMLElement
  active: boolean
  written: string
  ended: boolean
}

interface Hub {
  entries: Set<Entry>
  frame: number
  schedule: () => void
  stop: () => void
}

const hubs = new WeakMap<Window, Hub>()

function write(entry: Entry, value: number): void {
  const text = value.toFixed(2).replace(/\.?0+$/, '') || '0'
  if (text !== entry.written) {
    entry.written = text
    entry.el.style.setProperty('--p', text)
  }
  if (value >= 1 && !entry.ended) {
    entry.ended = true
    entry.el.dispatchEvent(new CustomEvent(SCRUB_END, { bubbles: true }))
  }
}

function update(entry: Entry, view: Window): void {
  const box = entry.measure.getBoundingClientRect()
  write(entry, scrubProgress(entry.kind, box, { width: view.innerWidth, height: view.innerHeight }))
}

function hubFor(view: Window): Hub {
  const existing = hubs.get(view)
  if (existing) return existing
  const entries = new Set<Entry>()
  const hub: Hub = {
    entries,
    frame: 0,
    schedule: () => {
      if (hub.frame) return
      hub.frame = view.requestAnimationFrame(() => {
        hub.frame = 0
        for (const entry of entries) if (entry.active) update(entry, view)
      })
    },
    stop: () => {
      view.removeEventListener('scroll', hub.schedule)
      view.removeEventListener('resize', hub.schedule)
      if (hub.frame) view.cancelAnimationFrame(hub.frame)
      hub.frame = 0
      hubs.delete(view)
    },
  }
  view.addEventListener('scroll', hub.schedule, { passive: true })
  view.addEventListener('resize', hub.schedule, { passive: true })
  hubs.set(view, hub)
  return hub
}

const enhance: Enhancer = (root, ctx) => {
  const kind = root.dataset.scrub
  const view = root.ownerDocument.defaultView
  if (!isKind(kind) || !view) return () => undefined

  // Menos movimento (ou navegador sem rAF): o valor de descanso, e nada de ouvir a rolagem.
  if (ctx.motion === 'reduced' || typeof view.requestAnimationFrame !== 'function') {
    root.style.setProperty('--p', String(REST[kind]))
    return () => undefined
  }

  const measure = kind === 'hero' ? (root.closest('section') ?? root) : root
  const entry: Entry = { el: root, kind, measure, active: true, written: '', ended: false }
  const hub = hubFor(view)
  hub.entries.add(entry)

  // Só calcula enquanto cruza a tela (o herói: enquanto a seção dele cruza).
  let observer: IntersectionObserver | null = null
  if (typeof IntersectionObserver === 'function') {
    observer = new IntersectionObserver(
      (records) => {
        for (const record of records) {
          entry.active = record.isIntersecting
          // Ao sair, um último cálculo: o valor fica no extremo certo (0 ou 1), não num meio-termo.
          update(entry, view)
        }
      },
      { rootMargin: '25% 0px' },
    )
    observer.observe(measure)
  }

  // O primeiro valor na hora: abaixo da dobra, o elemento já espera fechado (antes de aparecer).
  update(entry, view)

  return () => {
    observer?.disconnect()
    hub.entries.delete(entry)
    if (!hub.entries.size) hub.stop()
    // Desligado (troca para "menos movimento"): volta ao descanso.
    root.style.setProperty('--p', String(REST[kind]))
  }
}

export default enhance
