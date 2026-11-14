import type { Enhancer } from '../../enhance/types'
import { VITRINE, VITRINE_DWELL_MS } from './tiles'

/**
 * A vitrine de "Tudo o que ela faz" (realce `vitrine`), sem React. A raiz é `[data-enhance="vitrine"]`; dentro dela,
 * a lista (`[data-vitrine-track]`, rolagem lateral com encaixe), os planetas (`[data-vitrine-go]`), as setas
 * (`[data-vitrine-step="-1|1"]`) e o pausar (`[data-vitrine-auto]`). O HTML do servidor já é a lista pronta, com a
 * primeira tarefa no centro; aqui só:
 *
 * - **A órbita.** A cada quadro de rolagem (e só enquanto rola), escreve em cada `<li>` a distância até o centro, em
 *   tarefas: `--d` (com sinal) e `--a` (sem), de 0 a 2,5. O CSS faz o resto: tamanho, altura e luz do objeto, o texto
 *   só na do centro. A do centro ganha `data-current` e o planeta dela `aria-current`.
 * - **Andar.** Setas (a da ponta volta à outra ponta apagando e acendendo a lista, sem rebobinar), planetas, o teclado
 *   na lista focada (setas, Home, End), o arrasto do mouse (a rolagem nativa cuida do toque e do trackpad), um toque
 *   numa vizinha (vem para o centro) e o foco num controle de uma vizinha (o interruptor da nota).
 * - **Trocar sozinha.** Com a vitrine na tela, a cada `VITRINE_DWELL_MS` passa à próxima; depois da sexta, volta à
 *   primeira apagando e acendendo. Para de vez no primeiro gesto do visitante (apertar, tecla, roda para o lado, foco
 *   dentro); fica parada enquanto o mouse está sobre a lista, fora da tela e com a aba escondida. O pausar liga e
 *   desliga. `data-auto` na raiz diz o estado ao CSS (`run`, `hold`, `off`; `none` com menos movimento, que não troca
 *   sozinha e não tem órbita): o planeta da tarefa à mostra se enche no tempo da troca.
 */
const FADE_MS = 220
const SETTLE_MS = 140
const STEER_MS = 1200
const MAX_A = 2.5
const DRAG_PX = 6
const FLICK_PX = 40

type Auto = 'run' | 'hold' | 'off' | 'none'

const enhance: Enhancer = (root, ctx) => {
  const view = root.ownerDocument.defaultView
  const doc = root.ownerDocument
  const track = root.querySelector<HTMLElement>('[data-vitrine-track]')
  const slides = track ? Array.from(track.querySelectorAll<HTMLElement>(':scope > li')) : []
  if (!view || !track || slides.length < 2) return () => undefined

  const dots = Array.from(root.querySelectorAll<HTMLButtonElement>('button[data-vitrine-go]'))
  const steps = Array.from(root.querySelectorAll<HTMLButtonElement>('button[data-vitrine-step]'))
  const autoButton = root.querySelector<HTMLButtonElement>('button[data-vitrine-auto]')
  const reduced = ctx.motion === 'reduced'
  const last = slides.length - 1
  const clampIndex = (i: number) => Math.min(last, Math.max(0, i))

  const offs: (() => void)[] = []
  const listen = (target: EventTarget, type: string, fn: (event: Event) => void, options?: AddEventListenerOptions) => {
    target.addEventListener(type, fn, options)
    offs.push(() => target.removeEventListener(type, fn, options))
  }

  // ---------- geometria ----------

  let centers: number[] = []
  let spacing = 1
  const measure = () => {
    centers = slides.map((li) => li.offsetLeft + li.offsetWidth / 2)
    spacing = centers[1] - centers[0] || 1
  }
  const leftOf = (i: number) => Math.max(0, centers[i] - track.clientWidth / 2)
  /** Onde a lista está, em tarefas (0 = a primeira no centro). */
  const position = () => (track.scrollLeft + track.clientWidth / 2 - centers[0]) / spacing

  // ---------- a tarefa à mostra ----------

  let current = Math.max(0, slides.findIndex((li) => li.hasAttribute('data-current')))
  /** Uma rolagem pedida por nós está andando: a tarefa à mostra já é o destino, não a que passa pelo centro. */
  let steering = false
  let frame = 0
  let settleTimer = 0
  let steerTimer = 0
  let fadeTimer = 0
  const written: string[] = []

  const setCurrent = (i: number) => {
    if (i === current) return
    current = i
    slides.forEach((li, n) => li.toggleAttribute('data-current', n === i))
    dots.forEach((dot, n) => {
      if (n === i) dot.setAttribute('aria-current', 'true')
      else dot.removeAttribute('aria-current')
    })
    restartClock()
  }

  const paint = () => {
    frame = 0
    const pos = position()
    slides.forEach((li, n) => {
      const d = Math.max(-MAX_A, Math.min(MAX_A, n - pos))
      const key = d.toFixed(3)
      if (written[n] === key) return
      written[n] = key
      li.style.setProperty('--d', key)
      li.style.setProperty('--a', Math.abs(d).toFixed(3))
    })
    if (!steering) setCurrent(clampIndex(Math.round(pos)))
  }
  const schedule = () => {
    if (!frame) frame = view.requestAnimationFrame(paint)
  }

  /** A rolagem parou: a tarefa à mostra volta a ser a do centro, e o encaixe volta depois de um arrasto. */
  const settle = () => {
    steering = false
    view.clearTimeout(steerTimer)
    if (!drag) delete root.dataset.drag
    paint()
  }

  const goTo = (target: number, smooth = true) => {
    const i = clampIndex(target)
    steering = true
    view.clearTimeout(steerTimer)
    steerTimer = view.setTimeout(settle, STEER_MS)
    setCurrent(i)
    const left = leftOf(i)
    if (typeof track.scrollTo === 'function') track.scrollTo({ left, behavior: smooth && !reduced ? 'smooth' : 'auto' })
    else track.scrollLeft = left
  }

  /** Da ponta para a outra ponta: apaga a lista, pula, acende (nada de rebobinar passando pelas seis). */
  const wrapTo = (i: number) => {
    if (reduced) return goTo(i, false)
    view.clearTimeout(fadeTimer)
    root.dataset.fade = ''
    fadeTimer = view.setTimeout(() => {
      goTo(i, false)
      fadeTimer = view.setTimeout(() => delete root.dataset.fade, 32)
    }, FADE_MS)
  }

  const step = (delta: number) => {
    const target = current + delta
    if (target < 0) wrapTo(last)
    else if (target > last) wrapTo(0)
    else goTo(target)
  }

  // ---------- trocar sozinha ----------

  let auto = !reduced
  let seen = typeof IntersectionObserver !== 'function'
  let hover = false
  let dragging = false
  let clock = 0
  let startedAt = 0
  let remaining = VITRINE_DWELL_MS

  const running = () => auto && seen && !hover && !dragging && !doc.hidden

  const sync = () => {
    const state: Auto = reduced ? 'none' : !auto ? 'off' : running() ? 'run' : 'hold'
    if (root.dataset.auto !== state) root.dataset.auto = state
    if (state === 'run' && !clock) {
      startedAt = Date.now()
      clock = view.setTimeout(tick, remaining)
    } else if (state !== 'run' && clock) {
      view.clearTimeout(clock)
      clock = 0
      remaining = Math.max(0, remaining - (Date.now() - startedAt))
    }
    const label = auto ? VITRINE.pause : VITRINE.play
    if (autoButton && autoButton.getAttribute('aria-label') !== label) autoButton.setAttribute('aria-label', label)
  }

  function restartClock() {
    if (clock) view?.clearTimeout(clock)
    clock = 0
    remaining = VITRINE_DWELL_MS
    sync()
  }

  function tick() {
    clock = 0
    remaining = VITRINE_DWELL_MS
    step(1)
    sync()
  }

  /** O visitante mexeu: a vitrine não troca mais sozinha (o pausar liga de novo). */
  const stop = () => {
    if (!auto) return
    auto = false
    sync()
  }

  const onAutoButton = (target: EventTarget | null) => Boolean(autoButton && target instanceof Node && autoButton.contains(target))

  // ---------- arrastar com o mouse ----------

  let drag: { id: number; x: number; left: number; from: number; moved: boolean } | null = null
  let swallowClick = false

  listen(track, 'pointerdown', (event) => {
    const e = event as PointerEvent
    if (e.pointerType !== 'mouse' || e.button !== 0) return
    if ((e.target as Element | null)?.closest?.('button, a, input')) return
    drag = { id: e.pointerId, x: e.clientX, left: track.scrollLeft, from: current, moved: false }
  })
  listen(track, 'pointermove', (event) => {
    const e = event as PointerEvent
    if (!drag || e.pointerId !== drag.id) return
    const dx = e.clientX - drag.x
    if (!drag.moved) {
      if (Math.abs(dx) < DRAG_PX) return
      drag.moved = true
      dragging = true
      root.dataset.drag = ''
      try {
        track.setPointerCapture(e.pointerId)
      } catch {
        // Sem captura (ponteiro já solto): o arrasto termina no próximo pointerup.
      }
      sync()
    }
    track.scrollLeft = drag.left - dx
  })
  const release = (event: Event) => {
    const e = event as PointerEvent
    if (!drag || e.pointerId !== drag.id) return
    const done = drag
    drag = null
    if (!done.moved) return
    dragging = false
    try {
      track.releasePointerCapture(e.pointerId)
    } catch {
      // Já solto.
    }
    const dx = e.clientX - done.x
    let to = clampIndex(Math.round(position()))
    if (to === done.from && Math.abs(dx) > FLICK_PX) to = clampIndex(done.from + (dx < 0 ? 1 : -1))
    // O clique que o navegador solta no fim do arrasto não é a escolha de uma vizinha.
    swallowClick = true
    view.setTimeout(() => (swallowClick = false), 0)
    goTo(to)
    sync()
  }
  listen(track, 'pointerup', release)
  listen(track, 'pointercancel', release)

  // ---------- o resto dos gestos ----------

  listen(track, 'scroll', () => {
    schedule()
    view.clearTimeout(settleTimer)
    settleTimer = view.setTimeout(settle, SETTLE_MS)
  }, { passive: true })

  listen(track, 'click', (event) => {
    if (swallowClick) {
      swallowClick = false
      event.preventDefault()
      event.stopPropagation()
      return
    }
    const li = (event.target as Element | null)?.closest?.('li')
    const index = li ? slides.indexOf(li as HTMLElement) : -1
    if (index >= 0 && index !== current) goTo(index)
  })

  listen(track, 'keydown', (event) => {
    const e = event as KeyboardEvent
    if (e.altKey || e.ctrlKey || e.metaKey) return
    const sideways = e.key === 'ArrowRight' || e.key === 'ArrowLeft'
    // Num botão de dentro (o interruptor da nota), a seta não rola a lista por baixo dele: o foco sumiria numa vizinha.
    if (e.target !== track) {
      if (sideways) e.preventDefault()
      return
    }
    const to = e.key === 'ArrowRight' ? current + 1 : e.key === 'ArrowLeft' ? current - 1 : e.key === 'Home' ? 0 : e.key === 'End' ? last : null
    if (to === null) return
    e.preventDefault()
    goTo(to)
  })

  listen(track, 'wheel', (event) => {
    const e = event as WheelEvent
    if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) stop()
  }, { passive: true })

  listen(track, 'pointerenter', (event) => {
    if ((event as PointerEvent).pointerType !== 'mouse') return
    hover = true
    sync()
  })
  listen(track, 'pointerleave', () => {
    if (!hover) return
    hover = false
    sync()
  })

  // Apertar, tecla ou foco dentro: para de vez (o pausar é o único que não conta: ele mesmo liga e desliga).
  listen(root, 'pointerdown', (event) => {
    if (!onAutoButton(event.target)) stop()
  })
  listen(root, 'keydown', (event) => {
    if (!onAutoButton(event.target)) stop()
  })
  listen(root, 'focusin', (event) => {
    if (onAutoButton(event.target)) return
    stop()
    // O foco num controle de uma vizinha (o interruptor da nota, pelo Tab) traz a vizinha para o centro.
    const li = (event.target as Element | null)?.closest?.('li')
    const index = li ? slides.indexOf(li as HTMLElement) : -1
    if (index >= 0 && index !== current) goTo(index)
  })

  for (const dot of dots) listen(dot, 'click', () => goTo(Number(dot.dataset.vitrineGo)))
  for (const button of steps) listen(button, 'click', () => step(Number(button.dataset.vitrineStep) < 0 ? -1 : 1))
  if (autoButton) {
    listen(autoButton, 'click', () => {
      auto = !reduced && !auto
      restartClock()
    })
  }

  listen(doc, 'visibilitychange', sync)

  let observer: IntersectionObserver | null = null
  if (!seen) {
    observer = new IntersectionObserver(
      (entries) => {
        const entry = entries[entries.length - 1]
        seen = entry.isIntersecting && entry.intersectionRatio >= 0.5
        sync()
      },
      { threshold: [0, 0.5] },
    )
    observer.observe(root)
  }

  let resizer: ResizeObserver | null = null
  const onResize = () => {
    measure()
    written.length = 0
    paint()
  }
  if (typeof ResizeObserver === 'function') {
    resizer = new ResizeObserver(onResize)
    resizer.observe(track)
  } else listen(view, 'resize', onResize)

  measure()
  paint()
  sync()

  return () => {
    for (const off of offs.splice(0)) off()
    observer?.disconnect()
    resizer?.disconnect()
    if (frame) view.cancelAnimationFrame(frame)
    for (const timer of [settleTimer, steerTimer, fadeTimer, clock]) view.clearTimeout(timer)
    clock = 0
    for (const key of ['auto', 'drag', 'fade']) delete root.dataset[key]
    autoButton?.setAttribute('aria-label', VITRINE.pause)
  }
}

export default enhance
