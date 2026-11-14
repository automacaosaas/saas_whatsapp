/**
 * O miolo comum dos dois motores (spec v2, 1.4 e 1.7): o relógio de parede que só anda com a história à vista, a
 * transformação única (céu de dados → planeta), as deixas e o prazo. Quem desenha (WebGL ou Canvas 2D) é o `Renderer`.
 *
 * - O relógio começa no PRIMEIRO quadro desenhado (compilar os shaders não encurta o céu) e é o do sistema: se um
 *   quadro demora, a história pula para onde deveria estar, não estica.
 * - O fim não depende de quadros: um temporizador solta as deixas que faltam quando o tempo visível chega a 3.400 ms
 *   (o fim da história), com qualquer taxa de quadros. Assim ela nunca passa do prazo de 3.600 ms da spec, nem com a
 *   aba engasgada. Sem primeiro quadro em 1.500 ms, também pula para o fim.
 * - Depois da troca para o SVG (2.600 ms) nada mais é desenhado, e o desenhista é desligado ALI, com a GPU ainda
 *   acordada (o último quadro acabou de sair). Medido no Chrome: mexer num contexto WebGL que ficou parado por alguns
 *   décimos de segundo pode travar a página por até meio segundo (a GPU acorda de novo); desligar logo depois do
 *   último quadro custa 3 ms. Em 3.400 ms sai a deixa `done` e o laço para: aí já não há GPU nenhuma envolvida.
 */
import { CUES, TIMELINE } from '../hero/config'
import type { CueId } from '../hero/config'
import { SYSTEM_SIZES, referenceSystem } from '../hero/system'
import type { EngineOptions, ParticleEngine } from './engine'
import { planetTargets } from './formations'
import { buildPlan, classCounts, makeParticles } from './plan'
import type { Plan } from './plan'
import { particleIndices } from './sampler'
import { DRAW_UNTIL, MORPH_DELAY, morphProgress } from './timeline'

/** Tudo o que um quadro precisa (o WebGL vira uniforms; o Canvas 2D faz a conta na CPU). */
export interface FrameState {
  readonly plan: Plan
  /** A transformação, de 0 a 1. */
  readonly progress: number
  /** O relógio da história (s). */
  readonly timeS: number
  /** Largura do palco ÷ largura de referência: as posições do plano viram px de CSS. */
  readonly scale: number
  readonly width: number
  readonly height: number
  readonly dpr: number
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

/** O relógio, os quadros e os temporizadores (trocáveis nos testes). */
export interface Env {
  now(): number
  raf(callback: (time: number) => void): number
  caf(id: number): void
  setTimer(callback: () => void, ms: number): unknown
  clearTimer(id: unknown): void
}

const defaultEnv: Env = {
  now: () => performance.now(),
  raf: (cb) => requestAnimationFrame(cb),
  caf: (id) => cancelAnimationFrame(id),
  setTimer: (cb, ms) => setTimeout(cb, ms),
  clearTimer: (id) => clearTimeout(id as ReturnType<typeof setTimeout>),
}

/** Sem primeiro quadro neste tempo (o desenho não ficou pronto), a história pula para o fim. */
export const BOOT_DEADLINE_MS = 1500

/** Junta um `Renderer` à linha do tempo e devolve o motor. */
export function createCore(canvas: HTMLCanvasElement, renderer: Renderer, options: EngineOptions, env: Env = defaultEnv): ParticleEngine {
  const system = referenceSystem(options.size)
  const refWidth = SYSTEM_SIZES[options.size].width
  const dpr = options.dpr

  const cueListeners = new Set<(cue: CueId) => void>()
  const lostListeners = new Set<() => void>()

  let plan: Plan | null = null
  let width = 0
  let height = 0
  let scale = 1

  let mode: 'idle' | 'running' | 'done' = 'idle'
  let ready = false
  let paused = false
  let destroyed = false
  let raf = 0
  let timer: unknown = null

  // O relógio: `banked` é o tempo visível já contado; `since`, quando o trecho atual começou.
  let ticking = false
  let banked = 0
  let since = 0
  const elapsed = () => (ticking ? banked + (paused ? 0 : env.now() - since) : 0)

  const disarm = () => {
    if (timer !== null) env.clearTimer(timer)
    timer = null
  }
  const halt = () => {
    disarm()
    if (raf) env.caf(raf)
    raf = 0
  }

  /** Solta, na ordem, as deixas que já venceram em `ms`. Na última (`done`) o motor para. */
  let fired = -1
  const fire = (ms: number) => {
    while (fired + 1 < CUES.length && CUES[fired + 1].at <= ms) {
      fired += 1
      const cue = CUES[fired].id
      if (cue === 'done') {
        mode = 'done'
        halt()
      }
      for (const cb of [...cueListeners]) cb(cue)
      if (destroyed) return
    }
  }

  const finish = () => {
    if (destroyed || mode === 'done') return
    fire(Number.POSITIVE_INFINITY)
  }
  /**
   * O temporizador do fim. Conta só o tempo visível: é armado ao andar e desarmado ao pausar. Dispara no fim da
   * história (3.400 ms), bem antes do prazo (3.600 ms); antes do primeiro quadro, espera o desenho ficar pronto.
   */
  const arm = () => {
    disarm()
    if (destroyed || paused || mode !== 'running') return
    timer = env.setTimer(finish, ticking ? Math.max(0, TIMELINE.stop - elapsed()) : BOOT_DEADLINE_MS)
  }

  const measure = (w: number = canvas.clientWidth, h: number = canvas.clientHeight) => {
    if (released || (w === width && h === height)) return
    width = w
    height = h
    scale = w > 0 ? w / refWidth : 1
    renderer.resize(w, h, dpr)
  }

  /** As partículas e o plano nascem uma vez, com o tamanho que o palco tem no começo. */
  const init = () => {
    if (plan) return
    measure()
    const set = makeParticles(particleIndices(options.count, options.stride ?? 1), options.seed, system)
    plan = buildPlan(set, planetTargets(system, classCounts(set), scale), { maxDelay: MORPH_DELAY, seed: options.seed, center: { x: system.cx, y: system.cy } })
    renderer.upload(plan)
  }

  /** Desliga o desenhista (apaga o que ele tem na GPU) uma vez só. O canvas fica no lugar, vazio, até quem usa tirar. */
  let released = false
  const release = () => {
    if (released) return
    released = true
    renderer.destroy()
  }

  const draw = (ms: number) => {
    if (released || !plan || width === 0) return
    if (ms >= DRAW_UNTIL) {
      // O canvas já está invisível (a troca para o SVG acabou): a GPU volta agora, logo depois do último quadro.
      release()
      return
    }
    renderer.draw({ plan, progress: morphProgress(ms), timeS: ms / 1000, scale, width, height, dpr })
  }

  const loop = () => {
    raf = 0
    if (destroyed || paused || !ready || mode !== 'running') return
    if (!ticking) {
      // O primeiro quadro: o relógio começa aqui.
      ticking = true
      since = env.now()
      arm()
    }
    const ms = elapsed()
    draw(ms)
    fire(ms)
    if (destroyed || mode !== 'running') return
    raf = env.raf(loop)
  }

  const schedule = () => {
    if (raf || destroyed || paused || !ready || mode !== 'running') return
    raf = env.raf(loop)
  }

  const resizeObserver =
    typeof ResizeObserver === 'function'
      ? new ResizeObserver((entries) => {
          const box = entries[entries.length - 1]?.contentRect
          if (box) measure(Math.round(box.width), Math.round(box.height))
          else measure()
          // Pausado: o quadro parado acompanha o tamanho novo.
          if (paused && ready && ticking && !destroyed && mode === 'running') draw(elapsed())
        })
      : null
  resizeObserver?.observe(canvas)

  const lose = () => {
    if (destroyed) return
    paused = true
    halt()
    for (const cb of [...lostListeners]) cb()
  }
  renderer.onLost(lose)

  const subscribe = <T,>(bucket: Set<T>, cb: T) => {
    bucket.add(cb)
    return () => {
      bucket.delete(cb)
    }
  }

  return {
    kind: renderer.kind,
    get elapsed() {
      return elapsed()
    },
    start() {
      if (mode !== 'idle' || destroyed) return
      mode = 'running'
      init()
      arm()
      renderer
        .prepare()
        .then(() => {
          if (destroyed) return
          ready = true
          schedule()
        })
        .catch(lose)
    },
    pause() {
      if (paused || destroyed) return
      if (ticking) banked += env.now() - since
      paused = true
      halt()
    },
    resume() {
      if (!paused || destroyed) return
      paused = false
      since = env.now()
      arm()
      schedule()
    },
    finish,
    onCue: (cb) => subscribe(cueListeners, cb),
    onLost: (cb) => subscribe(lostListeners, cb),
    destroy() {
      if (destroyed) return
      destroyed = true
      halt()
      resizeObserver?.disconnect()
      cueListeners.clear()
      lostListeners.clear()
      release()
    },
  }
}
