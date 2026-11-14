/**
 * O robô ganhando vida, sem React (docs/MIRA_SITE.md, seção 6.4; anexo A.3.2). Recebe o SVG que o `RobotFace`
 * desenhou e mexe só nos atributos das partes (`data-part`): piscar, olhar, falar, os laços de cada estado e os
 * gestos. O herói e o chat do site usam direto (sem React no navegador); no app, o `MiraOrb` liga um a cada robô que
 * precisa se mexer.
 *
 * A luz: o SVG desenhado com `lit={false}` (`data-lit="false"`) tem a ponta da antena apagada, e ela fica assim em
 * qualquer estado: não respira pensando, não cresce com a voz, e `attention()` e `pulse()` não fazem nada (uma luz por
 * tela: só o robô vivo acende).
 *
 * Regras:
 * - **Com menos movimento** (`motion: 'reduced'`): nada anima. A troca de estado é instantânea, sem seguir, sem piscar,
 *   sem laços e sem nenhum ouvinte ou quadro montado; `speak` entrega o texto inteiro de uma vez.
 * - **Parado não custa nada:** sem gesto, sem laço e com o olhar assentado, não há quadro rodando (só o relógio do
 *   piscar, quando ligado). Um quadro por vez (`requestAnimationFrame`); o ponteiro só marca a posição e pede um quadro.
 * - **Escondido não anima:** aba em segundo plano (`visibilitychange`) ou robô fora da tela (`IntersectionObserver`)
 *   param os quadros e os relógios; na volta, continuam.
 * - **Toque não segue:** os olhos seguem só mouse ou caneta (`(hover: hover) and (pointer: fine)`), nunca o dedo.
 */
import { EYE_CENTERS, MOUTH, ROBOT_SIZE, pupilOffset } from './geometry'
import type { Point } from './geometry'
import {
  ROBOT_TIMING as T,
  TALK_REST_RY,
  THINKING_ORBIT_R,
  THOUGHT_DOTS,
  eyeTransform,
  fmt,
  isRobotState,
  maxTravel,
  mouthPaint,
  mouthPath,
  pupilTransform,
  robotLook,
  scaleAround,
  tipCircle,
  translateTransform,
} from './look'
import type { MouthLook, RobotLook, RobotState, RobotVariant } from './look'

/** O relógio, os quadros e o acaso: os de verdade no navegador; os testes trocam por outros. */
export interface RobotEnv {
  now(): number
  requestFrame(callback: () => void): unknown
  cancelFrame(handle: unknown): void
  setTimer(callback: () => void, ms: number): unknown
  clearTimer(handle: unknown): void
  random(): number
}

export interface RobotControllerOptions {
  motion: 'full' | 'reduced'
  /** Os olhos seguem o ponteiro (só mouse ou caneta). Padrão: sim. */
  follow?: boolean
  /** Pisca sozinho a cada 3,5–7 s. Padrão: sim. */
  idleBlink?: boolean
  /**
   * Sem o ponteiro se mexer por 3 s (ou em tela de toque), uma olhada sozinha a cada 5–9 s e volta: para um dos
   * elementos da lista (o botão principal, as sugestões) ou, sem lista, para um lado qualquer. Padrão: sim.
   */
  wander?: boolean | (() => readonly Element[])
  /** Quanto o "feito" fica antes de voltar sozinho ao repouso; `null` = fica até outro `setState`. Padrão: 600 ms. */
  doneMs?: number | null
  /** Só para testes. */
  env?: Partial<RobotEnv>
}

export interface RobotController {
  /** O estado agora (o mesmo de `data-state` no SVG). */
  readonly state: RobotState
  setState(state: RobotState): void
  /** Olha para um ponto da janela (px, como `clientX`/`clientY`) até mandar outro; `null` = volta ao repouso. */
  lookAt(point: { x: number; y: number } | null): void
  /** Olha para o meio de um elemento até mandar outro; `null` = volta ao repouso. */
  lookAtElement(el: Element | null): void
  /** Uma olhada: vai até o alvo (ponto da janela ou elemento), fica `holdMs` e volta para onde estava. */
  glance(target: { x: number; y: number } | Element, holdMs?: number): void
  blink(): void
  /** A piscadinha: o olho esquerdo vira a pálpebra de lua por 400 ms. */
  wink(): void
  /** Um anel sai da luz da antena, uma vez ("tem algo para você"). Com a luz apagada, nada. */
  attention(): void
  /** Ouvindo: a luz da antena pulsa uma vez (a cada tecla). Com a luz apagada, nada. */
  pulse(): void
  /** Ouvindo: o volume da voz, de 0 a 1 (a boca abre e a luz cresce com ele). */
  setLevel(level: number): void
  /**
   * Fala: `onChar` recebe o texto digitado até ali (24 ms por letra, +120 ms depois de pontuação) e a boca acompanha.
   * No fim volta ao estado de antes. Outra fala, `setState` ou `destroy` interrompem (a promessa resolve). Com menos
   * movimento, o texto sai inteiro de uma vez.
   */
  speak(text: string, onChar?: (typed: string) => void): Promise<void>
  /** Para tudo, solta os ouvintes e deixa o desenho parado no estado atual. */
  destroy(): void
}

type Side = 'left' | 'right'
const SIDES: readonly Side[] = ['left', 'right']

/** Quanto o rosto (olhos e boca) vira junto com o olhar, além da pupila andar no olho. */
const FACE_TURN: Record<RobotVariant, number> = { dots: 0.8, solid: 1.2 }
const MOUTH_TURN = 0.5
/** A partir desta distância (unidades), a pupila anda tudo o que pode. */
const GAZE_REACH = 140
const SETTLED = 0.004
const BLINK_MIN = 0.08

type Target = { kind: 'page'; point: Point } | { kind: 'units'; point: Point } | { kind: 'element'; el: Element }

interface Speech {
  text: string
  typed: number
  nextAt: number
  word: number
  before: RobotState
  onChar?: (typed: string) => void
  resolve: () => void
}

interface FrameValues {
  left: Point
  right: Point
  scale: number
  turn: Point
  blink: number
  winking: boolean
  mouth: MouthLook
  tipScale: number
  tipOpacity: number
  halo: { r: number; opacity: number } | null
  ringOffset: number | null
  thought: readonly number[] | null
}

function defaultEnv(): RobotEnv {
  return {
    now: () => (typeof performance !== 'undefined' ? performance.now() : Date.now()),
    requestFrame: (callback) =>
      typeof requestAnimationFrame === 'function'
        ? { raf: requestAnimationFrame(() => callback()) }
        : { timer: setTimeout(callback, 16) },
    cancelFrame: (handle) => {
      const h = handle as { raf?: number; timer?: ReturnType<typeof setTimeout> }
      if (h.raf !== undefined) cancelAnimationFrame(h.raf)
      if (h.timer !== undefined) clearTimeout(h.timer)
    },
    setTimer: (callback, ms) => setTimeout(callback, ms),
    clearTimer: (handle) => clearTimeout(handle as ReturnType<typeof setTimeout>),
    random: () => Math.random(),
  }
}

const clamp01 = (v: number) => Math.min(1, Math.max(0, v))
const easeIn = (p: number) => p * p
const easeOut = (p: number) => 1 - (1 - p) * (1 - p)
const LETTER = /\p{L}/u
const PAUSE = /[.,!?;:…]/

/**
 * Liga o controlador a um SVG do `RobotFace` (o estado inicial é o `data-state` dele). Chame `destroy()` ao tirar o
 * robô da tela.
 */
export function createRobotController(svg: SVGSVGElement, options: RobotControllerOptions): RobotController {
  const env: RobotEnv = { ...defaultEnv(), ...options.env }
  const full = options.motion === 'full'
  const doneMs = options.doneMs === undefined ? T.doneMs : options.doneMs
  const wander = options.wander ?? true
  const idleBlink = options.idleBlink ?? true
  const variant: RobotVariant = svg.getAttribute('data-variant') === 'solid' ? 'solid' : 'dots'
  // A luz da antena, como o `RobotFace` desenhou: apagada só com `data-lit="false"`.
  const lit = svg.getAttribute('data-lit') !== 'false'
  const tip = tipCircle(variant)
  const initial = svg.getAttribute('data-state')

  // ---------- as partes ----------

  const part = (name: string) => svg.querySelector<SVGElement>(`[data-part="${name}"]`)
  const P = {
    face: part('face'),
    ring: part('ring'),
    halo: part('halo'),
    tip: part('tip'),
    mouth: part('mouth'),
    thought: part('thought'),
    eye: { left: part('eye-left'), right: part('eye-right') },
    open: { left: part('open-left'), right: part('open-right') },
    pupil: { left: part('pupil-left'), right: part('pupil-right') },
    arc: { left: part('arc-left'), right: part('arc-right') },
    line: { left: part('line-left'), right: part('line-right') },
  }
  const thoughtDots = P.thought ? (Array.from(P.thought.children) as SVGElement[]) : []

  // Só escreve o que mudou: parado, um quadro não toca no DOM.
  const written = new Map<Element, Map<string, string | null>>()
  function attr(el: Element | null, name: string, value: string | null) {
    if (!el) return
    let known = written.get(el)
    if (!known) {
      known = new Map()
      written.set(el, known)
    }
    if (known.has(name) && known.get(name) === value) return
    known.set(name, value)
    if (value === null) el.removeAttribute(name)
    else el.setAttribute(name, value)
  }
  const show = (el: Element | null, visible: boolean) => attr(el, 'display', visible ? null : 'none')

  // ---------- estado ----------

  let state: RobotState = isRobotState(initial) ? initial : 'idle'
  let look: RobotLook = robotLook(state, variant, lit)
  let stateSince = env.now()
  let destroyed = false
  let hidden = typeof document !== 'undefined' && document.visibilityState === 'hidden'
  let onscreen = true

  // O olhar: onde as pupilas estão (suavizado) e para onde vão.
  const gaze = { left: { ...look.pupil }, right: { ...look.pupil }, scale: look.pupilScale, turn: { x: 0, y: 0 } }
  let focus: Target | null = null
  let pointer: { x: number; y: number; at: number } | null = null
  let glancing: { target: Target; until: number } | null = null

  // Gestos e laços.
  let blinks: number[] = []
  let winkUntil = 0
  let attentionAt = Number.NEGATIVE_INFINITY
  let pulseAt = Number.NEGATIVE_INFINITY
  let level = 0
  let levelNow = 0
  let talkRy = TALK_REST_RY
  let nextHop = 0
  let speech: Speech | null = null

  let frameHandle: unknown = null
  let lastStep = 0
  let blinkTimer: unknown = null
  let wanderTimer: unknown = null
  let doneTimer: unknown = null

  const lively = () => full && !destroyed && !hidden && onscreen
  const between = (range: readonly [number, number]) => range[0] + env.random() * (range[1] - range[0])

  // ---------- desenho ----------

  function staticValues(): FrameValues {
    return {
      left: look.pupil,
      right: look.pupil,
      scale: look.pupilScale,
      turn: { x: 0, y: 0 },
      blink: 1,
      winking: false,
      mouth: look.mouth,
      tipScale: 1,
      tipOpacity: look.tip.opacity,
      halo: null,
      ringOffset: null,
      thought: null,
    }
  }

  function write(v: FrameValues) {
    attr(P.face, 'opacity', look.dim ? '0.75' : null)
    for (const side of SIDES) {
      const center = EYE_CENTERS[side]
      const winkingHere = v.winking && side === 'left' && look.eyes === 'open'
      attr(P.eye[side], 'transform', eyeTransform(center, look.eyeScaleY * v.blink, v.turn.x, v.turn.y))
      attr(P.pupil[side], 'transform', pupilTransform(center, v[side], v.scale))
      show(P.open[side], look.eyes === 'open' && !winkingHere)
      show(P.arc[side], look.eyes === 'arc' || winkingHere)
      show(P.line[side], look.eyes === 'line')
    }
    const paint = mouthPaint(v.mouth, variant)
    attr(P.mouth, 'd', mouthPath(v.mouth))
    attr(P.mouth, 'fill', paint.fill)
    attr(P.mouth, 'stroke', paint.stroke)
    attr(P.mouth, 'stroke-width', fmt(paint.width))
    attr(P.mouth, 'transform', translateTransform(v.turn.x * MOUTH_TURN, v.turn.y * MOUTH_TURN))
    attr(P.tip, 'fill', look.tip.color)
    attr(P.tip, 'opacity', v.tipOpacity >= 0.999 ? null : fmt(v.tipOpacity))
    attr(P.tip, 'transform', scaleAround(tip, v.tipScale))
    show(P.halo, v.halo !== null)
    if (v.halo) {
      attr(P.halo, 'r', fmt(v.halo.r))
      attr(P.halo, 'opacity', fmt(v.halo.opacity))
    }
    show(P.ring, look.ring)
    attr(P.ring, 'stroke-dashoffset', v.ringOffset === null ? null : fmt(v.ringOffset))
    show(P.thought, look.thought)
    thoughtDots.forEach((dot, i) => attr(dot, 'opacity', fmt(v.thought?.[i] ?? THOUGHT_DOTS[i]?.opacity ?? 1)))
  }

  // ---------- o olhar ----------

  /** Um ponto da janela em unidades do robô (o viewBox é quadrado e centrado na caixa do SVG). */
  function toUnits(point: Point): Point {
    const box = svg.getBoundingClientRect()
    // Sem medida (o SVG ainda não entrou no layout), vale o tamanho declarado: a direção continua certa.
    const w = box.width || Number(svg.getAttribute('width')) || ROBOT_SIZE
    const h = box.height || Number(svg.getAttribute('height')) || ROBOT_SIZE
    const side = Math.min(w, h)
    return {
      x: ((point.x - box.left - (w - side) / 2) / side) * ROBOT_SIZE,
      y: ((point.y - box.top - (h - side) / 2) / side) * ROBOT_SIZE,
    }
  }

  function resolve(target: Target): Point | null {
    if (target.kind === 'units') return target.point
    if (target.kind === 'page') return toUnits(target.point)
    if (!target.el.isConnected) return null
    const box = target.el.getBoundingClientRect()
    return toUnits({ x: box.left + box.width / 2, y: box.top + box.height / 2 })
  }

  function currentTarget(t: number): Point | null {
    if (glancing && t >= glancing.until) glancing = null
    if (glancing) return resolve(glancing.target)
    if (focus) return resolve(focus)
    if (pointer) return toUnits(pointer)
    return null
  }

  function gazeGoal(t: number): { left: Point; right: Point; scale: number; turn: Point } {
    const scale = look.pupilScale
    if (state === 'thinking') {
      // Em cima à direita, dando voltas lentas (nunca passa do `travel`).
      const a = ((t - stateSince) / T.thinkingOrbitMs) * 2 * Math.PI
      const p = { x: look.pupil.x + THINKING_ORBIT_R * Math.cos(a), y: look.pupil.y + THINKING_ORBIT_R * Math.sin(a) }
      return { left: p, right: p, scale, turn: { x: 0, y: 0 } }
    }
    const target = currentTarget(t)
    if (!target) return { left: look.pupil, right: look.pupil, scale, turn: { x: 0, y: 0 } }
    const travel = maxTravel(variant, scale)
    const left = pupilOffset(EYE_CENTERS.left, target, travel, GAZE_REACH)
    const right = pupilOffset(EYE_CENTERS.right, target, travel, GAZE_REACH)
    const k = FACE_TURN[variant]
    return { left, right, scale, turn: { x: ((left.x + right.x) / 2) * k, y: ((left.y + right.y) / 2) * k } }
  }

  // ---------- gestos ----------

  const blinkLength = T.blinkCloseMs + T.blinkHoldMs + T.blinkOpenMs

  function blinkValue(t: number): number {
    while (blinks.length > 0 && t >= blinks[0] + blinkLength) blinks.shift()
    if (blinks.length === 0 || t < blinks[0]) return 1
    const e = t - blinks[0]
    if (e < T.blinkCloseMs) return 1 - (1 - BLINK_MIN) * easeIn(e / T.blinkCloseMs)
    if (e < T.blinkCloseMs + T.blinkHoldMs) return BLINK_MIN
    return BLINK_MIN + (1 - BLINK_MIN) * easeOut((e - T.blinkCloseMs - T.blinkHoldMs) / T.blinkOpenMs)
  }

  function startBlink(twice: boolean) {
    if (!full || destroyed || look.eyes !== 'open') return
    const t = env.now()
    const last = blinks.at(-1)
    const start = last !== undefined && last + blinkLength > t ? last + blinkLength + T.doubleBlinkGapMs : t
    blinks.push(start)
    if (twice) blinks.push(start + blinkLength + T.doubleBlinkGapMs)
    requestStep()
  }

  // ---------- fala ----------

  function stopSpeech() {
    const s = speech
    speech = null
    s?.resolve()
  }

  /** Digita o que já deu tempo; devolve se a fala continua. */
  function advanceSpeech(t: number): boolean {
    const s = speech
    if (!s) return false
    // Voltando de uma aba escondida: continua de onde parou, sem despejar o atraso de uma vez.
    if (t - s.nextAt > 250) s.nextAt = t
    while (s.typed < s.text.length && t >= s.nextAt) {
      const ch = s.text[s.typed]
      s.typed += 1
      s.onChar?.(s.text.slice(0, s.typed))
      if (LETTER.test(ch)) s.word += 1
      else {
        if (s.word >= T.longWord) startBlink(false)
        s.word = 0
      }
      s.nextAt += T.charMs + (PAUSE.test(ch) ? T.punctuationMs : 0)
    }
    if (s.typed < s.text.length || t < s.nextAt) return true
    if (s.word >= T.longWord) startBlink(false)
    speech = null
    applyState(s.before)
    s.resolve()
    return false
  }

  /** A altura da boca falando: aberta nas letras, quase fechada nos espaços e na pontuação. */
  function talkMouth(t: number): MouthLook {
    if (t >= nextHop) {
      const typed = speech ? speech.text[speech.typed - 1] : 'a'
      const open = typed !== undefined && LETTER.test(typed)
      talkRy = open ? 2 + env.random() * (MOUTH.talk.ryMax - 2) : MOUTH.talk.ryMin
      nextHop = t + between(T.talkHopMs)
    }
    return { kind: 'talk', ry: talkRy }
  }

  // ---------- o quadro ----------

  /** Calcula e desenha o instante `t`; devolve se ainda há algo se mexendo. */
  function step(t: number): boolean {
    const dt = lastStep ? Math.min(64, Math.max(0, t - lastStep)) : 16
    lastStep = t
    let more = advanceSpeech(t)

    const goal = gazeGoal(t)
    const k = 1 - Math.pow(2, -dt / T.gazeHalfLifeMs)
    let moving = false
    const ease = (from: number, to: number) => {
      const next = from + (to - from) * k
      if (Math.abs(to - next) > SETTLED) moving = true
      return Math.abs(to - next) > SETTLED ? next : to
    }
    for (const side of SIDES) {
      gaze[side] = { x: ease(gaze[side].x, goal[side].x), y: ease(gaze[side].y, goal[side].y) }
    }
    gaze.scale = ease(gaze.scale, goal.scale)
    gaze.turn = { x: ease(gaze.turn.x, goal.turn.x), y: ease(gaze.turn.y, goal.turn.y) }
    levelNow = state === 'listening' ? ease(levelNow, level) : 0
    if (moving || glancing || state === 'thinking') more = true

    const blink = blinkValue(t)
    if (blinks.length > 0) more = true
    const winking = t < winkUntil
    if (winking) more = true

    let mouth = look.mouth
    if (look.mouth.kind === 'talk') {
      mouth = talkMouth(t)
      more = true
    } else if (look.mouth.kind === 'open') {
      mouth = { kind: 'open', r: MOUTH.open.r * (1 + 0.45 * levelNow) }
    }

    // A luz cresce com a voz e respira pensando; apagada, a ponta fica parada.
    let tipScale = lit && state === 'listening' ? 1 + 0.35 * levelNow : 1
    const pulse = (t - pulseAt) / T.pulseMs
    if (pulse >= 0 && pulse < 1) {
      tipScale = Math.max(tipScale, 1 + 0.35 * Math.sin(Math.PI * pulse))
      more = true
    }
    let tipOpacity = look.tip.opacity
    if (lit && state === 'thinking') {
      // A luz "respira" a partir dos 40%.
      tipOpacity = 0.4 + 0.45 * (0.5 - 0.5 * Math.cos(((t - stateSince) / T.thinkingBreathMs) * 2 * Math.PI))
    }

    let halo: FrameValues['halo'] = null
    const ring = (t - attentionAt) / T.attentionMs
    if (ring >= 0 && ring < 1) {
      halo = { r: tip.r * (1 + 1.4 * easeOut(ring)), opacity: 0.7 * (1 - ring) }
      more = true
    }

    let ringOffset: number | null = null
    if (look.ring) {
      ringOffset = -(((t - stateSince) % T.actingLapMs) / T.actingLapMs) * 100
      more = true
    }

    let thought: number[] | null = null
    if (look.thought) {
      thought = THOUGHT_DOTS.map((_, i) => {
        const phase = ((t - stateSince) / T.thoughtWaveMs - i * 0.18) * 2 * Math.PI
        return 0.25 + 0.75 * (0.5 - 0.5 * Math.cos(phase))
      })
      more = true
    }

    write({
      left: gaze.left,
      right: gaze.right,
      scale: gaze.scale,
      turn: gaze.turn,
      blink,
      winking,
      mouth,
      tipScale,
      tipOpacity,
      halo,
      ringOffset,
      thought,
    })
    return more
  }

  function frame() {
    frameHandle = null
    if (!lively()) return
    if (step(env.now())) requestStep()
    else lastStep = 0
  }

  function requestStep() {
    if (!lively() || frameHandle !== null) return
    frameHandle = env.requestFrame(frame)
  }

  function cancelStep() {
    if (frameHandle !== null) env.cancelFrame(frameHandle)
    frameHandle = null
    lastStep = 0
  }

  // ---------- relógios (piscar e olhadas sozinhas) ----------

  function scheduleBlink() {
    if (!idleBlink || !lively() || blinkTimer !== null) return
    blinkTimer = env.setTimer(() => {
      blinkTimer = null
      if (!speech) startBlink(env.random() < T.doubleBlinkChance)
      scheduleBlink()
    }, between(T.blinkEveryMs))
  }

  function scheduleWander() {
    if (!wander || !lively() || wanderTimer !== null) return
    wanderTimer = env.setTimer(() => {
      wanderTimer = null
      const t = env.now()
      const pointerFresh = pointer !== null && t - pointer.at < T.wanderIdleMs
      if (!glancing && !focus && !speech && !pointerFresh && (state === 'idle' || state === 'attention')) {
        const options = typeof wander === 'function' ? wander().filter((el) => el.isConnected) : []
        if (options.length > 0) {
          startGlance({ kind: 'element', el: options[Math.floor(env.random() * options.length)] }, T.glanceHoldMs)
        } else {
          const a = env.random() * 2 * Math.PI
          startGlance({ kind: 'units', point: { x: 60 + 300 * Math.cos(a), y: 66 + 300 * Math.sin(a) } }, T.glanceHoldMs)
        }
      }
      scheduleWander()
    }, between(T.wanderEveryMs))
  }

  function stopTimers() {
    if (blinkTimer !== null) env.clearTimer(blinkTimer)
    if (wanderTimer !== null) env.clearTimer(wanderTimer)
    blinkTimer = null
    wanderTimer = null
  }

  /** A aba ou a rolagem mudaram: liga ou desliga quadros e relógios. */
  function refresh() {
    if (lively()) {
      scheduleBlink()
      scheduleWander()
      requestStep()
    } else {
      stopTimers()
      cancelStep()
    }
  }

  function startGlance(target: Target, holdMs: number) {
    if (!full || destroyed) return
    glancing = { target, until: env.now() + holdMs }
    requestStep()
  }

  // ---------- estado ----------

  function applyState(next: RobotState) {
    state = next
    look = robotLook(next, variant, lit)
    stateSince = env.now()
    svg.setAttribute('data-state', next)
    if (doneTimer !== null) env.clearTimer(doneTimer)
    doneTimer = null
    if (next === 'done' && doneMs !== null) {
      doneTimer = env.setTimer(() => {
        doneTimer = null
        if (state === 'done') applyState('idle')
      }, doneMs)
    }
    if (next !== 'listening') level = 0
    if (!full) {
      write(staticValues())
      return
    }
    // Com movimento, a forma nova entra já (boca, olhos, luz) e o resto chega suave nos próximos quadros.
    if (lively()) {
      if (step(env.now())) requestStep()
    } else {
      write({ ...staticValues(), left: gaze.left, right: gaze.right, scale: gaze.scale, turn: gaze.turn })
    }
  }

  // ---------- ouvintes ----------

  const finePointer =
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(hover: hover) and (pointer: fine)').matches
  const following = full && (options.follow ?? true) && finePointer

  const onMove = (e: PointerEvent) => {
    if (e.pointerType === 'touch') return
    pointer = { x: e.clientX, y: e.clientY, at: env.now() }
    requestStep()
  }
  // O ponteiro saiu da janela (ou a janela perdeu o foco): o olhar volta ao repouso.
  const onOut = (e: MouseEvent) => {
    if (e.relatedTarget) return
    pointer = null
    requestStep()
  }
  const onBlur = () => {
    pointer = null
    requestStep()
  }
  const onVisibility = () => {
    hidden = document.visibilityState === 'hidden'
    refresh()
  }

  let observer: IntersectionObserver | null = null
  if (full) {
    document.addEventListener('visibilitychange', onVisibility)
    if (following) {
      window.addEventListener('pointermove', onMove, { passive: true })
      document.addEventListener('mouseout', onOut)
      window.addEventListener('blur', onBlur)
    }
    if (typeof IntersectionObserver === 'function') {
      observer = new IntersectionObserver((entries) => {
        const last = entries.at(-1)
        if (!last) return
        onscreen = last.isIntersecting
        refresh()
      })
      observer.observe(svg)
    }
  }

  // O desenho de partida é o do `data-state`; o controlador só confirma (sem mexer em nada que já está certo).
  write(staticValues())
  refresh()

  return {
    get state() {
      return state
    },
    setState(next) {
      // O mesmo estado de novo não recomeça os laços (nem o relógio do "feito").
      if (destroyed || (next === state && !speech)) return
      stopSpeech()
      applyState(next)
    },
    lookAt(point) {
      if (destroyed || !full) return
      focus = point ? { kind: 'page', point: { x: point.x, y: point.y } } : null
      requestStep()
    },
    lookAtElement(el) {
      if (destroyed || !full) return
      focus = el ? { kind: 'element', el } : null
      requestStep()
    },
    glance(target, holdMs = T.glanceHoldMs) {
      if (destroyed || !full) return
      const t: Target =
        typeof Element !== 'undefined' && target instanceof Element
          ? { kind: 'element', el: target }
          : { kind: 'page', point: { x: (target as Point).x, y: (target as Point).y } }
      startGlance(t, holdMs)
    },
    blink() {
      startBlink(false)
    },
    wink() {
      if (destroyed || !full || look.eyes !== 'open') return
      winkUntil = env.now() + T.winkMs
      requestStep()
    },
    attention() {
      if (destroyed || !full || !lit) return
      attentionAt = env.now()
      requestStep()
    },
    pulse() {
      if (destroyed || !full || !lit) return
      pulseAt = env.now()
      requestStep()
    },
    setLevel(value) {
      if (destroyed || !full) return
      level = clamp01(Number.isFinite(value) ? value : 0)
      if (state === 'listening') requestStep()
    },
    speak(text, onChar) {
      if (destroyed) return Promise.resolve()
      stopSpeech()
      if (!full || text.length === 0) {
        onChar?.(text)
        return Promise.resolve()
      }
      return new Promise<void>((done) => {
        speech = {
          text,
          typed: 0,
          nextAt: env.now(),
          word: 0,
          before: state === 'speaking' ? 'idle' : state,
          onChar,
          resolve: done,
        }
        nextHop = 0
        applyState('speaking')
      })
    },
    destroy() {
      if (destroyed) return
      destroyed = true
      stopSpeech()
      stopTimers()
      cancelStep()
      if (doneTimer !== null) env.clearTimer(doneTimer)
      doneTimer = null
      observer?.disconnect()
      if (full) {
        document.removeEventListener('visibilitychange', onVisibility)
        window.removeEventListener('pointermove', onMove)
        document.removeEventListener('mouseout', onOut)
        window.removeEventListener('blur', onBlur)
      }
      blinks = []
      write(staticValues())
    },
  }
}
