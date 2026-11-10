/**
 * O executor de linha do tempo das cenas (docs/MIRA_SITE.md, seção 9.2; anexo A.3.4): passos com hora marcada, num
 * laço de quadros com marcas de tempo (nunca `setTimeout` em cadeia), pausável e testável. O relógio é injetável: os
 * testes avançam o tempo à mão.
 */

export interface SceneStep<Action extends string = string> {
  /** ms desde o começo da cena. */
  readonly at: number
  /** O que acontece (a cena sabe o que cada ação muda). */
  readonly do: Action
}

export interface Clock {
  now(): number
  /** Pede o próximo quadro; devolve o que `cancel` usa. */
  frame(callback: () => void): number
  cancel(handle: number): void
}

/** O relógio do navegador: `performance.now()` e `requestAnimationFrame`. */
export const browserClock: Clock = {
  now: () => performance.now(),
  frame: (callback) => requestAnimationFrame(() => callback()),
  cancel: (handle) => cancelAnimationFrame(handle),
}

export interface Timeline {
  play(): void
  pause(): void
  /** Volta ao começo, sem tocar. */
  reset(): void
  /** Aplica tudo que falta, na ordem, e termina. */
  finish(): void
  readonly playing: boolean
  readonly done: boolean
  /** ms desde o começo (parado, guarda onde parou). */
  readonly elapsed: number
  /** Quantos passos já aconteceram. */
  readonly fired: number
}

export interface TimelineOptions {
  clock?: Clock
  /** A cada quadro tocando (para o que anda continuamente: digitação, barra de tempo). */
  onTick?: (elapsed: number) => void
  onDone?: () => void
}

export function createTimeline<Action extends string>(
  steps: readonly SceneStep<Action>[],
  onStep: (step: SceneStep<Action>, index: number) => void,
  { clock = browserClock, onTick, onDone }: TimelineOptions = {},
): Timeline {
  // Ordem pela hora (estável: dois passos na mesma hora saem na ordem do roteiro).
  const ordered = steps.map((step, i) => ({ step, i })).sort((a, b) => a.step.at - b.step.at || a.i - b.i)
  const total = ordered.length ? ordered[ordered.length - 1].step.at : 0
  let fired = 0
  let elapsed = 0
  let startedAt = 0
  let handle: number | null = null
  let finished = ordered.length === 0

  const fireUntil = (until: number) => {
    while (fired < ordered.length && ordered[fired].step.at <= until) {
      const { step } = ordered[fired]
      fired += 1
      onStep(step, fired - 1)
    }
  }

  const stop = () => {
    if (handle !== null) clock.cancel(handle)
    handle = null
  }

  const complete = () => {
    stop()
    if (!finished) {
      finished = true
      onDone?.()
    }
  }

  const tick = () => {
    handle = null
    elapsed = clock.now() - startedAt
    fireUntil(elapsed)
    onTick?.(Math.min(elapsed, total))
    if (fired >= ordered.length) complete()
    else handle = clock.frame(tick)
  }

  return {
    play() {
      if (finished || handle !== null) return
      startedAt = clock.now() - elapsed
      handle = clock.frame(tick)
    },
    pause() {
      if (handle === null) return
      elapsed = clock.now() - startedAt
      stop()
    },
    reset() {
      stop()
      fired = 0
      elapsed = 0
      finished = ordered.length === 0
    },
    finish() {
      fireUntil(Number.POSITIVE_INFINITY)
      elapsed = total
      onTick?.(total)
      complete()
    },
    get playing() {
      return handle !== null
    },
    get done() {
      return finished
    },
    get elapsed() {
      return elapsed
    },
    get fired() {
      return fired
    },
  }
}
