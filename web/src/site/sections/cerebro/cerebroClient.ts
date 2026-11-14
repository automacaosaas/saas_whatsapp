import type { EnhanceContext, Enhancer } from '../../enhance/types'
import { decode } from '../../ui/bits/DecryptedText/decode'
import { DECODE, ENTRANCE, FACTS, GAP } from './facts'

/**
 * O Cérebro ganhando vida (spec v2, 2.5 e 4.7; realce `cerebro`), sem React. A raiz é a `<section id="cerebro">`.
 *
 * - **A entrada, uma vez.** Se a arte começa abaixo da tela (e o movimento está permitido), o realce rebobina: esconde
 *   as linhas e as ondas da lua (`data-off`) e zera o contador. Quando 30% da arte entra, cada linha chega em
 *   `150 + i × 320 ms`: a frase se resolve de 0s e 1s (600 ms, com a altura da linha travada), a onda de pontos dela
 *   estala na lua e o contador anda. A linha do que falta vem por último. O que já estava à vista nunca é escondido.
 * - **"Me contar".** A linha do que falta vira a sexta informação: "Sábado, das 9h às 13h." se resolve (900 ms), ganha
 *   a origem `conversa`, os pontos ocos da lua enchem (`data-facts="6"`), o contador marca 6, o botão sai, o foco vai
 *   para a linha nova e a região `status` avisa.
 * - **Menos movimento:** nada é escondido e nada se resolve; "Me contar" faz o mesmo, na hora.
 *
 * O texto de verdade fica no DOM o tempo todo (o `decode` só mostra dígitos `aria-hidden` por cima).
 */
export interface CerebroDeps {
  /** O `decode` (os testes trocam por um espião). */
  decode?: typeof decode
}

/**
 * Trava a altura da linha E a do texto dela enquanto ele se resolve (dígitos e letras têm larguras diferentes: no
 * celular a frase em dígitos pode quebrar em outra quantidade de linhas, e a etiqueta de origem, que fica embaixo,
 * andaria alguns pixels).
 */
function lock(...parts: HTMLElement[]): () => void {
  for (const part of parts) {
    const height = part.getBoundingClientRect().height
    if (height > 0) {
      part.style.height = `${height}px`
      part.style.overflow = 'hidden'
    }
  }
  return () => {
    for (const part of parts) {
      part.style.removeProperty('height')
      part.style.removeProperty('overflow')
    }
  }
}

export function enhanceCerebro(root: HTMLElement, ctx: EnhanceContext, deps: CerebroDeps = {}): () => void {
  const resolve = deps.decode ?? decode
  const art = root.querySelector<HTMLElement>('[data-cerebro-art]')
  const moon = root.querySelector<HTMLElement>('[data-moon]')
  const counter = root.querySelector<HTMLElement>('[data-moon-n]')
  const gap = root.querySelector<HTMLElement>('[data-fact-gap]')
  if (!art || !moon || !counter) return () => undefined
  const rows = Array.from(root.querySelectorAll<HTMLElement>('[data-fact]'))
  const waves = Array.from(root.querySelectorAll<SVGElement>('[data-moon-wave]')).slice(0, rows.length)
  const button = root.querySelector<HTMLButtonElement>('[data-me-contar]')
  const status = root.querySelector<HTMLElement>('[data-cerebro-status]')
  const view = root.ownerDocument.defaultView
  const reduced = ctx.motion === 'reduced'

  const timers = new Set<ReturnType<typeof setTimeout>>()
  /** O que está se resolvendo: cancelar devolve o texto e destrava a linha. */
  const running = new Set<() => void>()
  let observer: IntersectionObserver | null = null
  let told = false

  const count = (n: number) => {
    counter.textContent = String(n)
    moon.dataset.facts = String(n)
  }

  const later = (ms: number, run: () => void) => {
    const id = setTimeout(() => {
      timers.delete(id)
      run()
    }, ms)
    timers.add(id)
  }

  /** Resolve o texto de uma linha, com a altura travada até o fim. */
  const resolveRow = (row: HTMLElement, ms: number) => {
    const text = row.querySelector<HTMLElement>('[data-fact-text]')
    if (!text) return
    const unlock = lock(row, text)
    const cancel = resolve(text, { ms })
    const stop = () => {
      cancel()
      unlock()
      running.delete(stop)
    }
    running.add(stop)
    later(ms + 80, stop)
  }

  /** Para tudo o que está no meio e mostra o estado final (cinco informações, ou seis se já contou). */
  const settle = () => {
    observer?.disconnect()
    observer = null
    for (const id of timers) clearTimeout(id)
    timers.clear()
    for (const stop of Array.from(running)) stop()
    for (const el of [...rows, ...waves, ...(gap ? [gap] : [])]) delete el.dataset.off
    count(told ? FACTS.length + 1 : rows.length)
  }

  const play = () => {
    rows.forEach((row, index) => {
      later(ENTRANCE.firstMs + index * ENTRANCE.stepMs, () => {
        delete row.dataset.off
        if (waves[index]) delete waves[index].dataset.off
        count(index + 1)
        resolveRow(row, DECODE.fact)
      })
    })
    if (gap) later(ENTRANCE.firstMs + rows.length * ENTRANCE.stepMs, () => delete gap.dataset.off)
  }

  // A entrada: só quando a arte começa abaixo da tela (como o `reveal`: o que já está à vista não pisca).
  const below = view ? art.getBoundingClientRect().top >= view.innerHeight : false
  if (!reduced && below && typeof IntersectionObserver === 'function') {
    for (const el of [...rows, ...waves, ...(gap ? [gap] : [])]) el.dataset.off = ''
    count(0)
    observer = new IntersectionObserver(
      (entries) => {
        if (!entries.some((entry) => entry.isIntersecting && entry.intersectionRatio >= ENTRANCE.visible)) return
        observer?.disconnect()
        observer = null
        play()
      },
      { threshold: [ENTRANCE.visible] },
    )
    observer.observe(art)
  }

  const tell = () => {
    if (told || !gap) return
    told = true
    settle()
    const text = gap.querySelector<HTMLElement>('[data-fact-text]')
    if (text) text.textContent = GAP.answer
    const source = rows[0]?.querySelector<HTMLElement>('[data-fact-source]')?.cloneNode(false) as HTMLElement | undefined
    if (source) {
      source.textContent = GAP.source
      button?.replaceWith(source)
    } else button?.remove()
    gap.removeAttribute('data-fact-gap')
    gap.dataset.fact = ''
    gap.tabIndex = -1
    gap.focus({ preventScroll: true })
    if (status) status.textContent = GAP.status
    if (!reduced) resolveRow(gap, DECODE.tell)
  }
  button?.addEventListener('click', tell)

  return () => {
    button?.removeEventListener('click', tell)
    settle()
  }
}

const enhance: Enhancer = (root, ctx) => enhanceCerebro(root, ctx)

export default enhance
