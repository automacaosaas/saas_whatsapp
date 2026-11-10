/**
 * O miolo comum dos dois motores (docs/MIRA_SITE.md, seções 5.4 e 5.5): o relógio que só anda com a animação rodando,
 * a linha do tempo, os planos de cada transformação, o ponteiro e o toque, a pulada para o rosto, o teste de quadro
 * lento e os eventos. Quem desenha (WebGL ou Canvas 2D) é o `Renderer`. Frente HERO.
 */
import { fitToStage } from '../../components/robot/geometry'
import { PARTICLES, POINTER, TIMELINE } from '../hero/config'
import type { StepId } from '../hero/config'
import type { EngineOptions, ParticleEngine } from './engine'
import { F1 } from './formations'
import type { FormationId } from './formations'
import { buildPlan, holdF1, makeParticles, mirror, thinOut } from './plan'
import type { ParticleSet, Plan } from './plan'
import { particleIndices, sampleFormation } from './sampler'
import type { TargetsByClass } from './sampler'
import {
  SEGMENTS,
  delayFraction,
  effectsAt,
  eventsBetween,
  jumpEffects,
  segmentIndexAt,
  segmentProgress,
} from './timeline'
import type { Effects } from './timeline'

export interface Fit {
  readonly left: number
  readonly top: number
  readonly scale: number
}

/** Tudo o que um quadro precisa (o WebGL vira uniforms; o Canvas 2D faz a conta na CPU). */
export interface FrameState {
  readonly plan: Plan
  readonly progress: number
  readonly timeS: number
  readonly fit: Fit
  readonly width: number
  readonly height: number
  readonly dpr: number
  readonly pointer: { readonly x: number; readonly y: number; readonly push: number; readonly radius: number }
  readonly ring: { readonly x: number; readonly y: number; readonly radius: number; readonly push: number }
  readonly effects: Effects
}

export interface Renderer {
  readonly kind: 'webgl' | 'canvas2d'
  /** Pronto para desenhar (shaders compilados sem travar a página). */
  prepare(): Promise<void>
  resize(width: number, height: number, dpr: number): void
  upload(plan: Plan): void
  draw(frame: FrameState): void
  destroy(): void
  /** O contexto caiu: o herói fica com o SVG. */
  onLost(callback: () => void): void
}

/** O relógio e o agendador (trocáveis nos testes). */
export interface Env {
  now(): number
  raf(callback: (time: number) => void): number
  caf(id: number): void
  /**
   * Roda `callback` na folga do navegador e devolve como cancelar. Sem ele (os testes), os planos das
   * transformações são feitos na hora em que cada uma começa.
   */
  idle?(callback: () => void): () => void
}

const defaultEnv: Env = {
  now: () => performance.now(),
  raf: (cb) => requestAnimationFrame(cb),
  caf: (id) => cancelAnimationFrame(id),
  idle: (cb) => {
    if (typeof requestIdleCallback === 'function') {
      const id = requestIdleCallback(cb, { timeout: 500 })
      return () => cancelIdleCallback(id)
    }
    const id = setTimeout(cb, 16)
    return () => clearTimeout(id)
  },
}

/** Grade das formas em px: 5 no palco estreito (celular), 6 nos outros. */
export const gridPxFor = (width: number) => (width < 640 ? PARTICLES.gridPx.phone : PARTICLES.gridPx.desktop)

type Mode = 'idle' | 'timeline' | 'jump' | 'done'

const median = (values: readonly number[]) => {
  const sorted = [...values].sort((a, b) => a - b)
  const mid = sorted.length >> 1
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2
}

/** Junta um `Renderer` à linha do tempo e devolve o motor do contrato (anexo A.3.3). */
export function createCore(
  canvas: HTMLCanvasElement,
  renderer: Renderer,
  options: EngineOptions & { maxCount?: number },
  env: Env = defaultEnv,
): ParticleEngine {
  // Os pontos e o plano da F1 parada nascem no `boot` (numa folga do navegador, separados da criação do contexto do
  // canvas): cada pedaço do começo é uma tarefa curta (seção 13.3).
  let set!: ParticleSet
  let plan!: Plan
  let initialized = false
  const init = () => {
    if (initialized) return
    initialized = true
    const indices = particleIndices(Math.min(options.count, options.maxCount ?? Number.POSITIVE_INFINITY), options.stride ?? 1)
    set = makeParticles(indices, options.seed)
    plan = holdF1(set)
    renderer.upload(plan)
  }

  const listeners = {
    step: new Set<(step: StepId) => void>(),
    morph: new Set<(to: StepId, from: StepId) => void>(),
    done: new Set<() => void>(),
    lost: new Set<() => void>(),
  }
  const subscribe = <T,>(bucket: Set<T>, cb: T) => {
    bucket.add(cb)
    return () => {
      bucket.delete(cb)
    }
  }

  let mode: Mode = 'idle'
  let step: StepId = 'pontos'
  let segIndex = -1
  let elapsed = 0
  let lastNow = 0
  let raf = 0
  let paused = false
  let destroyed = false
  let ready = false
  let doneAt = -1
  let frames = 0
  const probe: number[] = []
  let thinPending = false

  let width = 0
  let height = 0
  const dpr = options.dpr
  let fit: Fit = { left: 0, top: 0, scale: 1 }
  let gridUnits = 1.6
  const targets = new Map<FormationId, TargetsByClass>()

  let jump: { start: number; dur: number; base: Effects } | null = null
  let lastEffects: Effects = effectsAt(0)

  // Ponteiro e toque, em px do canvas.
  const pointerGoal = { x: 0, y: 0, clientX: 0, clientY: 0, inside: false }
  const pointer = { x: 0, y: 0, push: 0 }
  let ring = { x: 0, y: 0, start: Number.NEGATIVE_INFINITY }

  /**
   * O tamanho do palco. Lido do layout só no começo; depois, quem avisa é o ResizeObserver (ler `clientWidth` a cada
   * quadro forçaria o navegador a recalcular a página inteira no meio do quadro).
   */
  const measure = (w: number = canvas.clientWidth, h: number = canvas.clientHeight) => {
    if (w === width && h === height) return
    width = w
    height = h
    fit = fitToStage(w, h)
    gridUnits = fit.scale > 0 ? gridPxFor(w) / fit.scale : 1.6
    targets.clear()
    renderer.resize(w, h, dpr)
    // Os alvos dependem do tamanho: o preparo das transformações recomeça.
    if (ready) prefetch()
  }

  const targetsFor = (id: FormationId) => {
    let t = targets.get(id)
    if (!t) {
      t = sampleFormation(id, { gridUnits, seed: options.seed })
      targets.set(id, t)
    }
    return t
  }

  /**
   * O plano da transformação `idx` saindo do fim de `base` (o plano em vigor logo antes dela). É a mesma conta que
   * `enter` faria quando a transformação começa.
   */
  const startOf = (idx: number, base: Plan) => {
    const seg = SEGMENTS[idx]
    const before = effectsAt(seg.start - 0.5)
    const prev = SEGMENTS[Math.max(0, idx - 1)]
    const spin = prev.kind === 'hold' && prev.to === 'f1' ? (F1.spinRadPerS * seg.start) / 1000 : 0
    return mirror(base, 1, { spin, hubScale: before.hubScale, lamp: before.lamp })
  }
  const planFrom = (idx: number, from: Float32Array) => {
    const seg = SEGMENTS[idx]
    return buildPlan(set, from, targetsFor(seg.to), { maxDelay: delayFraction(seg), seed: options.seed + idx * 101 })
  }

  /**
   * Preparo na folga do navegador (seção 13.3: nenhuma tarefa longa): os alvos e o plano de cada transformação são
   * feitos antes de ela começar, um passo por vez (amostrar uma forma, montar um plano), entre os quadros. Se a
   * transformação chega antes do preparo (ou o palco mudou de tamanho, ou o aparelho lento apagou metade dos pontos),
   * `enter` faz na hora, como antes.
   */
  const prefetched = new Map<number, { base: Plan; plan: Plan }>()
  let cancelPrefetch: (() => void) | null = null
  const prefetch = () => {
    cancelPrefetch?.()
    cancelPrefetch = null
    prefetched.clear()
    const idle = env.idle
    if (!idle) return
    const jobs: (() => void)[] = []
    // Só as transformações que ainda vêm; a primeira sai do plano em vigor. Três passos curtos por transformação:
    // amostrar a forma, achar de onde os pontos saem, montar o plano.
    let base = plan
    let from: Float32Array | null = null
    for (let idx = Math.max(0, segIndex + 1); idx < SEGMENTS.length; idx += 1) {
      const seg = SEGMENTS[idx]
      if (seg.kind !== 'morph') continue
      jobs.push(() => void targetsFor(seg.to))
      jobs.push(() => {
        from = startOf(idx, base)
      })
      jobs.push(() => {
        if (!from) return
        const made = planFrom(idx, from)
        prefetched.set(idx, { base, plan: made })
        base = made
        from = null
      })
    }
    const next = () => {
      cancelPrefetch = null
      const job = jobs.shift()
      if (!job || destroyed) return
      job()
      if (jobs.length) cancelPrefetch = idle(next)
    }
    cancelPrefetch = idle(next)
  }

  const emit = (type: 'step' | 'morph', to: StepId, from?: StepId) => {
    if (type === 'step') {
      step = to
      for (const cb of [...listeners.step]) cb(to)
    } else {
      for (const cb of [...listeners.morph]) cb(to, from ?? step)
    }
  }

  const finish = () => {
    if (mode === 'done') return
    mode = 'done'
    doneAt = elapsed
    jump = null
    if (step !== 'rosto') emit('step', 'rosto')
    for (const cb of [...listeners.done]) cb()
  }

  const currentProgress = () => {
    if (mode === 'jump' && jump) return jump.dur > 0 ? Math.min(1, (elapsed - jump.start) / jump.dur) : 1
    if (segIndex < 0) return 1
    return segmentProgress(SEGMENTS[segIndex], elapsed)
  }

  /** Entra no trecho `idx`: uma transformação ganha plano novo, a partir de onde os pontos estão. */
  const enter = (idx: number) => {
    const seg = SEGMENTS[idx]
    if (seg.kind === 'morph') {
      const before = effectsAt(seg.start - 0.5)
      const prev = segIndex >= 0 ? SEGMENTS[segIndex] : SEGMENTS[0]
      // O trecho anterior é sempre uma parada (progresso 1); a F1 parada gira, e o giro entra no ponto de partida.
      const spin = prev.kind === 'hold' && prev.to === 'f1' ? (F1.spinRadPerS * seg.start) / 1000 : 0
      if (thinPending) {
        thinOut(set)
        thinPending = false
        // Os planos preparados contavam com todos os pontos: daqui em diante, cada um é feito na hora.
        cancelPrefetch?.()
        cancelPrefetch = null
        prefetched.clear()
      }
      // O plano preparado na folga vale se saiu exatamente do plano em vigor (o caminho normal da linha do tempo).
      const prepared = prefetched.get(idx)
      if (prepared && prepared.base === plan && segIndex === idx - 1) {
        plan = prepared.plan
      } else {
        const from = mirror(plan, 1, { spin, hubScale: before.hubScale, lamp: before.lamp })
        plan = buildPlan(set, from, targetsFor(seg.to), { maxDelay: delayFraction(seg), seed: options.seed + idx * 101 })
      }
      prefetched.delete(idx)
      renderer.upload(plan)
    }
    segIndex = idx
  }

  const advance = (dt: number) => {
    const prev = mode === 'timeline' && segIndex < 0 ? -1 : elapsed
    elapsed += dt
    if (mode === 'timeline') {
      const idx = segmentIndexAt(elapsed)
      if (idx !== segIndex) enter(idx)
      for (const ev of eventsBetween(prev, elapsed)) {
        emit(ev.type, ev.step, ev.from)
        if (ev.type === 'step' && ev.step === 'rosto') finish()
      }
      lastEffects = effectsAt(elapsed)
    } else if (mode === 'jump' && jump) {
      const p = currentProgress()
      lastEffects = jumpEffects(jump.base, p)
      if (p >= 1) finish()
    } else if (mode === 'done') {
      lastEffects = { ...effectsAt(TIMELINE.p4.at), lineAlpha: 0, signals: [], labels: false }
    }
  }

  const updatePointer = (dt: number) => {
    // Só com o ponteiro em cima do palco a posição dele importa (e só então vale ler o layout neste quadro).
    if (pointerGoal.inside) {
      const rect = canvas.getBoundingClientRect()
      pointerGoal.x = pointerGoal.clientX - rect.left
      pointerGoal.y = pointerGoal.clientY - rect.top
    }
    const k = 1 - Math.exp(-dt / 55)
    pointer.x += (pointerGoal.x - pointer.x) * k
    pointer.y += (pointerGoal.y - pointer.y) * k
    const goal = pointerGoal.inside ? lastEffects.pointerMax : 0
    const tau = goal > pointer.push ? 90 : POINTER.springMs / 3
    pointer.push += (goal - pointer.push) * (1 - Math.exp(-dt / tau))
    if (Math.abs(pointer.push) < 0.01 && !pointerGoal.inside) pointer.push = 0
  }

  const render = () => {
    const ringT = (elapsed - ring.start) / POINTER.touchRing.durationMs
    const ringOn = ringT >= 0 && ringT <= 1 && mode !== 'done'
    const eased = 1 - (1 - Math.min(1, Math.max(0, ringT))) ** 3
    renderer.draw({
      plan,
      progress: currentProgress(),
      timeS: elapsed / 1000,
      fit,
      width,
      height,
      dpr,
      pointer: { x: pointer.x, y: pointer.y, push: pointer.push, radius: POINTER.radiusPx },
      ring: {
        x: ring.x,
        y: ring.y,
        radius: POINTER.touchRing.radiusPx * eased,
        push: ringOn ? POINTER.touchRing.pushPx * (1 - ringT) : 0,
      },
      effects: lastEffects,
    })
  }

  const keepRunning = () => {
    if (destroyed || paused || !ready) return false
    if (mode !== 'done') return true
    // Parado no rosto: só até o empurrão do ponteiro voltar (os pontos ficam exatamente sobre o SVG).
    return pointer.push > 0.02 || elapsed - doneAt < 400
  }

  // O Canvas 2D (o celular e a queda sem WebGL) desenha na CPU: um quadro sim, um não (30 por segundo), o que basta
  // para os movimentos calmos do herói e deixa metade do tempo livre para a página. O WebGL desenha todos.
  const every = renderer.kind === 'canvas2d' ? 2 : 1
  let tick = 0

  const loop = (now: number) => {
    raf = 0
    if (!keepRunning()) return
    if (every > 1 && lastNow) {
      tick = (tick + 1) % every
      if (tick !== 0) {
        raf = env.raf(loop)
        return
      }
    }
    const dt = lastNow ? Math.min(64, Math.max(0, now - lastNow)) : 16
    lastNow = now
    frames += 1
    if (frames > 3 && probe.length < PARTICLES.probeFrames) {
      probe.push(dt)
      // O teste do quadro lento conta com o ritmo escolhido (no 2D, um quadro desenhado a cada dois).
      if (probe.length === PARTICLES.probeFrames && median(probe) > PARTICLES.slowFrameMs * every) thinPending = true
    }
    advance(dt)
    updatePointer(dt)
    render()
    if (keepRunning()) raf = env.raf(loop)
  }

  const schedule = () => {
    if (raf || !keepRunning()) return
    lastNow = 0
    raf = env.raf(loop)
  }

  // ---------- ponteiro e toque ----------

  const surface = canvas.parentElement ?? canvas
  const onMove = (e: PointerEvent) => {
    pointerGoal.clientX = e.clientX
    pointerGoal.clientY = e.clientY
    if (!pointerGoal.inside) {
      // Entrando: o ponteiro suavizado começa onde ele está (sem atravessar o palco).
      const rect = canvas.getBoundingClientRect()
      pointer.x = e.clientX - rect.left
      pointer.y = e.clientY - rect.top
    }
    pointerGoal.inside = true
  }
  const onLeave = () => {
    pointerGoal.inside = false
  }
  const onDown = (e: PointerEvent) => {
    const rect = canvas.getBoundingClientRect()
    ring = { x: e.clientX - rect.left, y: e.clientY - rect.top, start: elapsed }
    onMove(e)
    schedule()
  }
  surface.addEventListener('pointermove', onMove, { passive: true })
  surface.addEventListener('pointerdown', onDown, { passive: true })
  surface.addEventListener('pointerleave', onLeave, { passive: true })
  surface.addEventListener('pointercancel', onLeave, { passive: true })

  const resizeObserver =
    typeof ResizeObserver === 'function'
      ? new ResizeObserver((entries) => {
          const box = entries[entries.length - 1]?.contentRect
          if (box) measure(Math.round(box.width), Math.round(box.height))
          else measure()
          if (paused && ready && !destroyed) render()
        })
      : null
  resizeObserver?.observe(canvas)

  const lose = () => {
    if (destroyed) return
    paused = true
    if (raf) env.caf(raf)
    raf = 0
    for (const cb of [...listeners.lost]) cb()
  }
  renderer.onLost(lose)

  /** Prepara o desenho (pontos e shaders) uma vez e começa os quadros. */
  let booted = false
  let cancelBoot: (() => void) | null = null
  const boot = () => {
    if (booted) return
    booted = true
    if (env.idle && !initialized) {
      cancelBoot = env.idle(() => {
        cancelBoot = null
        if (!destroyed) begin()
      })
      return
    }
    begin()
  }
  const begin = () => {
    init()
    measure()
    renderer
      .prepare()
      .then(() => {
        if (destroyed) return
        ready = true
        prefetch()
        if (paused) {
          // Pausado antes do primeiro quadro: desenha o começo (ou o rosto, depois de uma pulada na hora) e espera.
          advance(0)
          render()
          return
        }
        schedule()
      })
      .catch(lose)
  }

  const engine: ParticleEngine = {
    kind: renderer.kind,
    get step() {
      return step
    },
    start() {
      if (mode !== 'idle' || destroyed) return
      mode = 'timeline'
      boot()
    },
    pause() {
      paused = true
      if (raf) env.caf(raf)
      raf = 0
    },
    resume() {
      if (destroyed || !paused) return
      paused = false
      schedule()
    },
    jumpToFace(ms = TIMELINE.jumpMs) {
      if (destroyed || mode === 'done' || mode === 'jump') return
      if (mode === 'idle') {
        mode = 'timeline'
        boot()
      }
      // A pulada pode chegar antes da folga do boot: os pontos e o tamanho do palco são feitos na hora.
      init()
      measure()
      const seg = segIndex >= 0 ? SEGMENTS[segIndex] : SEGMENTS[0]
      const effects = segIndex >= 0 ? effectsAt(elapsed) : effectsAt(0)
      const from = mirror(plan, currentProgress(), { spin: effects.spin, hubScale: effects.hubScale, lamp: effects.lamp })
      const p = seg.kind === 'morph' ? segmentProgress(seg, elapsed) : 1
      const amp = effects.drift[0] + (effects.drift[1] - effects.drift[0]) * p
      plan = buildPlan(set, from, targetsFor('f4'), { maxDelay: ms > 0 ? 0.25 : 0, seed: options.seed + 977 })
      renderer.upload(plan)
      jump = { start: elapsed, dur: Math.max(0, ms), base: { ...effects, drift: [amp, amp] } }
      mode = 'jump'
      emit('morph', 'rosto', step)
      if (jump.dur === 0) {
        lastEffects = jumpEffects(jump.base, 1)
        finish()
        if (ready) render()
        return
      }
      schedule()
    },
    onStep: (cb) => subscribe(listeners.step, cb),
    onMorph: (cb) => subscribe(listeners.morph, cb),
    onDone: (cb) => subscribe(listeners.done, cb),
    onLost: (cb) => subscribe(listeners.lost, cb),
    destroy() {
      if (destroyed) return
      destroyed = true
      if (raf) env.caf(raf)
      raf = 0
      cancelPrefetch?.()
      cancelPrefetch = null
      cancelBoot?.()
      cancelBoot = null
      surface.removeEventListener('pointermove', onMove)
      surface.removeEventListener('pointerdown', onDown)
      surface.removeEventListener('pointerleave', onLeave)
      surface.removeEventListener('pointercancel', onLeave)
      resizeObserver?.disconnect()
      listeners.step.clear()
      listeners.morph.clear()
      listeners.done.clear()
      listeners.lost.clear()
      renderer.destroy()
    },
  }
  return engine
}
