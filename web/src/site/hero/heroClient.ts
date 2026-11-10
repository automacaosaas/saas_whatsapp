import type { RobotController, RobotControllerOptions } from '../../components/robot/robotController'
import { fill } from '../brand'
import type { EnhanceContext, Enhancer } from '../enhance/types'
import type { EngineOptions, ParticleEngine } from '../particles/engine'
import { INTRO_SEEN_KEY, PARTICLES, SEED, STAGE_BREAKPOINTS, TIMELINE } from './config'
import type { StepId } from './config'
import { GREETING, PHRASES, STEP_CAPTIONS, STEP_IDS, phraseText } from './phrases'
import type { Phrase } from './phrases'

/**
 * O realce do herói (docs/MIRA_SITE.md, seções 5 e 6), sem React. Frente HERO.
 *
 * - Com movimento, sem saveData e com o palco à vista: importa `particles/engine` sob demanda (o `main.ts` já chama
 *   este realce depois do `load`, na folga do navegador) e cria o motor no `<canvas>` (WebGL → Canvas 2D → fica o SVG
 *   parado), com a quantidade de pontos do aparelho.
 * - A legenda acompanha `onStep`; os nomes do nexo aparecem no P3 e somem quando o rosto começa; Pausar congela o
 *   quadro; ao rolar 40% do herói antes do fim, pula para o rosto; fora da tela ou em aba escondida, pausa.
 * - No fim (`onDone`): troca de 350 ms para o `RobotFace`, `destroy()` do motor (devolve a GPU), piscadela e o balão
 *   digitado com a boca falando (`robotController`). Depois, os olhos seguem o ponteiro (mouse) ou olham para o toque,
 *   o robô pisca, e cada toque no rosto traz a próxima frase (o balão vira `aria-live` só depois do primeiro toque).
 * - Segunda visita na mesma aba: o rosto direto, com "Ver de novo". Menos movimento: o rosto parado, as frases trocam
 *   sem digitar, sem canvas e sem laços.
 */

type EngineModule = { createEngine(canvas: HTMLCanvasElement, options: EngineOptions): ParticleEngine | null }

export interface HeroDeps {
  /** Importa o motor (só quando vai tocar). Os testes trocam. */
  loadEngine?: () => Promise<EngineModule>
  /** O armazenamento da aba (a segunda visita). */
  storage?: Pick<Storage, 'getItem' | 'setItem'> | null
  /** O controlador do robô (os testes trocam). */
  createRobot?: (svg: SVGSVGElement, options: RobotControllerOptions) => RobotController
}

type Phase = 'poster' | 'live' | 'face'

/** Quantos pontos, de quantos em quantos índices e o devicePixelRatio, conforme a tela e o aparelho (seção 5.2). */
export function deviceProfile(viewportWidth: number, tier: EnhanceContext['tier'], ratio: number): Required<Pick<EngineOptions, 'count' | 'stride' | 'dpr'>> {
  const base =
    viewportWidth >= STAGE_BREAKPOINTS.laptop
      ? PARTICLES.count.desktop
      : viewportWidth >= STAGE_BREAKPOINTS.tablet
        ? PARTICLES.count.tablet
        : PARTICLES.count.phone
  const low = tier === 'low'
  return {
    count: low ? Math.round(base * PARTICLES.lowFactor) : base,
    stride: low ? 2 : 1,
    dpr: Math.max(1, Math.min(Number.isFinite(ratio) && ratio > 0 ? ratio : 1, low ? PARTICLES.dprLow : PARTICLES.dprMax)),
  }
}

/** A legenda curta do celular: "2/4 · sua empresa". */
export function compactCaption(step: StepId): string {
  const i = Math.max(0, STEP_IDS.indexOf(step))
  return `${i + 1}/${STEP_IDS.length} · ${fill(STEP_CAPTIONS[i])}`
}

/** Passou de `fraction` do herói rolando para baixo? */
export function scrolledPast(rect: { top: number; height: number }, fraction: number = TIMELINE.jumpScrollFraction): boolean {
  return rect.height > 0 && -rect.top / rect.height > fraction
}

const sessionStore = (): Pick<Storage, 'getItem' | 'setItem'> | null => {
  try {
    return typeof sessionStorage === 'undefined' ? null : sessionStorage
  } catch {
    return null
  }
}

export function introSeen(storage: Pick<Storage, 'getItem'> | null): boolean {
  try {
    return storage?.getItem(INTRO_SEEN_KEY) === '1'
  } catch {
    return false
  }
}

function markIntroSeen(storage: Pick<Storage, 'setItem'> | null): void {
  try {
    storage?.setItem(INTRO_SEEN_KEY, '1')
  } catch {
    // Sem armazenamento (aba privada, cota): a próxima visita toca de novo, sem problema.
  }
}

/** Espera a próxima folga do navegador (sem `requestIdleCallback`, segue na hora). */
function breathe(win: Window): Promise<void> {
  return new Promise((resolve) => {
    if (typeof win.requestIdleCallback === 'function') win.requestIdleCallback(() => resolve(), { timeout: 300 })
    else resolve()
  })
}

const LINK_CLASS =
  'ml-1 rounded-sm font-semibold text-[#1D4ED8] underline decoration-1 underline-offset-[3px] hover:text-[#0B1530] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1D4ED8]'

export function enhanceHero(root: HTMLElement, ctx: EnhanceContext, deps: HeroDeps = {}): () => void {
  const q = <T extends Element>(selector: string) => root.querySelector<T>(selector)
  const draw = q<HTMLElement>('[data-hero="draw"]')
  const svg = q<SVGSVGElement>('[data-hero="face"] svg[data-robot]')
  const faceButton = q<HTMLButtonElement>('[data-hero="facebtn"]')
  const bubble = q<HTMLElement>('[data-hero="bubble"]')
  const live = bubble?.querySelector<HTMLElement>('[data-bubble="live"]') ?? null
  const typed = bubble?.querySelector<HTMLElement>('[data-bubble="typed"]') ?? null
  const controls = q<HTMLElement>('[data-hero="controls"]')
  const pauseButton = q<HTMLButtonElement>('[data-control="pause"]')
  const replayButton = q<HTMLButtonElement>('[data-control="replay"]')
  const compact = q<HTMLElement>('[data-hero="caption-compact"]')
  const steps = Array.from(root.querySelectorAll<HTMLElement>('[data-hero="caption"] [data-step]'))
  if (!draw || !svg || !faceButton || !bubble || !live || !typed) return () => undefined

  const win = root.ownerDocument.defaultView ?? window
  const doc = root.ownerDocument
  const storage = deps.storage === undefined ? sessionStore() : deps.storage
  const loadEngine = deps.loadEngine ?? (() => import('../particles/engine'))
  // O controlador do robô (e a geometria dele) só carrega quando vai ser preciso: durante a animação, antes do rosto
  // (ou na hora, com menos movimento). Assim o realce do herói começa leve.
  type MakeRobot = (svg: SVGSVGElement, options: RobotControllerOptions) => RobotController
  let makeRobot: MakeRobot | null = deps.createRobot ?? null
  let robotLoading: Promise<void> | null = null
  const loadRobot = (): Promise<void> => {
    if (makeRobot) return Promise.resolve()
    robotLoading ??= import('../../components/robot/robotController')
      .then((m) => {
        makeRobot = m.createRobotController
      })
      .catch(() => undefined)
    return robotLoading
  }
  const still = ctx.motion === 'reduced'
  const canAnimate = !still && !ctx.saveData

  let disposed = false
  let engine: ParticleEngine | null = null
  let robot: RobotController | null = null
  let robotPaused = false
  let userPaused = false
  let onscreen = true
  let playing = false
  let engineMissing = false
  let liveOn = false
  let phraseIndex = -1
  let speech = 0
  let link: HTMLAnchorElement | null = null
  let scrollFrame = 0
  let io: IntersectionObserver | null = null
  const timers = new Set<ReturnType<typeof setTimeout>>()
  const offs: (() => void)[] = []

  const listen = (el: EventTarget, type: string, fn: (e: Event) => void, opts?: AddEventListenerOptions) => {
    el.addEventListener(type, fn, opts)
    offs.push(() => el.removeEventListener(type, fn, opts))
  }
  const later = (ms: number, fn: () => void) => {
    const id = setTimeout(() => {
      timers.delete(id)
      if (!disposed) fn()
    }, ms)
    timers.add(id)
  }

  // ---------- estado visível ----------

  const setPhase = (phase: Phase) => {
    root.dataset.phase = phase
  }
  const setStep = (step: StepId) => {
    root.dataset.step = step
    for (const el of steps) {
      if (el.dataset.step === step) el.dataset.active = 'true'
      else delete el.dataset.active
    }
    if (compact) compact.textContent = compactCaption(step)
  }
  const setLabels = (on: boolean) => {
    if (on) root.dataset.labels = 'on'
    else delete root.dataset.labels
  }
  const setPressed = (pressed: boolean) => pauseButton?.setAttribute('aria-pressed', pressed ? 'true' : 'false')

  // ---------- o robô ----------

  const wander = () => {
    const primary = root.closest('section')?.querySelector('a[data-handoff="criar-conta"]')
    return primary ? [primary] : []
  }
  const robotOptions = (): RobotControllerOptions =>
    still || robotPaused ? { motion: 'reduced' } : { motion: 'full', wander }
  const ensureRobot = () => {
    if (robot) return robot
    if (makeRobot) {
      robot = makeRobot(svg, robotOptions())
      return robot
    }
    // Ainda carregando: o rosto já aparece (o desenho é do servidor) e ganha vida quando o controlador chegar.
    void loadRobot().then(() => {
      if (!disposed && !robot && makeRobot && root.dataset.phase === 'face') robot = makeRobot(svg, robotOptions())
    })
    return null
  }
  const restartRobot = () => {
    if (!robot || !makeRobot) return
    robot.destroy()
    robot = makeRobot(svg, robotOptions())
  }

  // ---------- o balão ----------

  const say = (phrase: Phrase, options: { announce: boolean; type: boolean }) => {
    const text = fill(phrase.text)
    const token = ++speech
    link?.remove()
    link = null
    bubble.classList.remove('invisible')
    const finish = () => {
      if (token !== speech || disposed) return
      typed.textContent = text
      if (phrase.link) {
        const a = doc.createElement('a')
        a.href = phrase.link.href
        a.className = LINK_CLASS
        a.textContent = phrase.link.label
        bubble.append(a)
        link = a
      }
    }
    const full = fill(phraseText(phrase))
    if (options.announce && !liveOn) {
      // A região vira viva antes do texto mudar (senão o leitor de tela não anuncia a primeira frase).
      live.setAttribute('aria-live', 'polite')
      liveOn = true
      later(80, () => {
        if (token === speech) live.textContent = full
      })
    } else {
      live.textContent = full
    }
    if (!options.type || still || !robot) {
      finish()
      return
    }
    typed.textContent = ''
    void robot
      .speak(text, (part) => {
        if (token === speech && !disposed) typed.textContent = part
      })
      .then(finish)
  }

  const nextPhrase = () => {
    phraseIndex = (phraseIndex + 1) % PHRASES.length
    say(PHRASES[phraseIndex], { announce: true, type: !still })
  }

  const hideBubble = () => {
    speech += 1
    link?.remove()
    link = null
    bubble.classList.add('invisible')
    typed.textContent = ''
    live.textContent = ''
  }

  // ---------- o rosto ----------

  const showFace = (greet: 'type' | 'show' | 'none') => {
    setPhase('face')
    setStep('rosto')
    setLabels(false)
    faceButton.hidden = false
    ensureRobot()
    if (greet !== 'none') say({ text: GREETING }, { announce: false, type: greet === 'type' })
  }

  const showControls = (replay: boolean) => {
    if (!controls) return
    controls.hidden = !canAnimate
    if (replayButton) replayButton.hidden = !replay || engineMissing
  }

  // ---------- o motor ----------

  const dropEngine = () => {
    engine?.destroy()
    engine = null
  }

  const sync = () => {
    if (!engine) return
    if (userPaused || !onscreen || doc.visibilityState === 'hidden') engine.pause()
    else engine.resume()
  }

  const freshCanvas = (): HTMLCanvasElement | null => {
    const current = q<HTMLCanvasElement>('canvas[data-hero="canvas"]')
    if (!current) return null
    if (current.dataset.used !== 'true') {
      current.dataset.used = 'true'
      return current
    }
    // Um canvas que já devolveu a GPU não abre outro contexto: o "Ver de novo" desenha num novo, no mesmo lugar.
    const clone = current.cloneNode(false) as HTMLCanvasElement
    clone.dataset.used = 'true'
    current.replaceWith(clone)
    return clone
  }

  const onScroll = () => {
    if (scrollFrame) return
    scrollFrame = win.requestAnimationFrame(() => {
      scrollFrame = 0
      if (!engine || !playing) return
      const section = root.closest('section') ?? root
      if (!scrolledPast(section.getBoundingClientRect())) return
      const instant = userPaused || !onscreen || doc.visibilityState === 'hidden'
      engine.jumpToFace(instant ? 0 : TIMELINE.jumpMs)
    })
  }

  const finishIntro = () => {
    markIntroSeen(storage)
    later(TIMELINE.p4.crossfadeAfter, () => {
      showFace('none')
      later(TIMELINE.p4.crossfadeMs + 50, () => {
        dropEngine()
        playing = false
        showControls(true)
        // Pausado durante a troca: o robô também fica parado.
        if (userPaused && !robotPaused) {
          robotPaused = true
          restartRobot()
        }
      })
    })
    later(TIMELINE.p4.winkAfter, () => {
      if (!userPaused) robot?.wink()
    })
    later(TIMELINE.p4.bubbleAfter, () => {
      // Quem já tocou no rosto já está ouvindo as frases: o cumprimento não passa por cima.
      if (phraseIndex < 0) say({ text: GREETING }, { announce: false, type: !userPaused })
    })
  }

  const fallBackToFace = () => {
    dropEngine()
    playing = false
    engineMissing = true
    showFace('show')
    showControls(false)
  }

  const startIntro = async () => {
    playing = true
    setPhase('poster')
    setStep('pontos')
    setLabels(false)
    faceButton.hidden = true
    showControls(false)
    let mod: EngineModule | null = null
    try {
      mod = await loadEngine()
    } catch {
      mod = null
    }
    // Uma folga entre carregar o motor e criá-lo (o contexto do canvas e os pontos): duas tarefas curtas no lugar de
    // uma longa (seção 13.3).
    await breathe(win)
    if (disposed) return
    const canvas = freshCanvas()
    const profile = deviceProfile(win.innerWidth, ctx.tier, win.devicePixelRatio)
    // No celular (palco estreito), o Canvas 2D: sem o contexto WebGL, que trava a página ao abrir (particles/engine.ts).
    const prefer = win.innerWidth < STAGE_BREAKPOINTS.tablet ? 'canvas2d' : 'webgl'
    const created = canvas && mod ? mod.createEngine(canvas, { ...profile, seed: SEED, prefer }) : null
    if (!created) {
      fallBackToFace()
      return
    }
    engine = created
    root.dataset.engine = created.kind
    created.onStep((step) => {
      setStep(step)
      if (step === 'pontos') setPhase('live')
      if (step === 'nexo') setLabels(true)
      // O controlador do robô chega bem antes do rosto (na loja), numa tarefa à parte.
      if (step === 'empresa') void loadRobot()
    })
    created.onMorph((to) => {
      if (to === 'rosto') setLabels(false)
    })
    created.onDone(finishIntro)
    created.onLost(fallBackToFace)
    created.start()
    sync()
  }

  // ---------- ouvintes ----------

  listen(faceButton, 'click', nextPhrase)
  if (pauseButton) {
    listen(pauseButton, 'click', () => {
      const pressed = pauseButton.getAttribute('aria-pressed') !== 'true'
      setPressed(pressed)
      userPaused = pressed
      if (engine) sync()
      if (!playing && robotPaused !== pressed) {
        // Depois da animação, Pausar para o robô: sem piscar, sem olhar, sem laços (WCAG 2.2.2).
        robotPaused = pressed
        restartRobot()
      }
    })
  }
  if (replayButton) {
    listen(replayButton, 'click', () => {
      if (playing || !canAnimate) return
      hideBubble()
      phraseIndex = -1
      robot?.setState('idle')
      userPaused = false
      setPressed(false)
      if (robotPaused) {
        robotPaused = false
        restartRobot()
      }
      // O foco estava no "Ver de novo", que some: vai para o "Pausar", o controle que vale agora.
      const hadFocus = doc.activeElement === replayButton
      void startIntro()
      if (hadFocus) pauseButton?.focus()
    })
  }
  // No celular, o toque no palco faz o robô olhar para ele (os olhos só seguem o mouse sozinhos).
  listen(draw, 'pointerdown', (e) => {
    const event = e as PointerEvent
    if (event.pointerType === 'mouse' || root.dataset.phase !== 'face' || !robot || still || robotPaused) return
    robot.glance({ x: event.clientX, y: event.clientY }, 900)
  })

  // ---------- começo ----------

  setPressed(false)
  if (!canAnimate) {
    // Menos movimento (ou economia de dados): o rosto parado, as frases sem digitação.
    showFace('show')
    showControls(false)
  } else {
    if (typeof win.IntersectionObserver === 'function') {
      io = new win.IntersectionObserver(
        (entries) => {
          const last = entries.at(-1)
          if (!last) return
          onscreen = last.isIntersecting && last.intersectionRatio >= 0.01
          sync()
        },
        { threshold: [0, 0.01, 0.1] },
      )
      io.observe(draw)
    }
    listen(doc, 'visibilitychange', sync)
    listen(win, 'scroll', onScroll, { passive: true })
    const rect = draw.getBoundingClientRect()
    const inView = rect.bottom > 0 && rect.top < win.innerHeight
    if (introSeen(storage) || !inView) {
      // Segunda visita (ou o palco já fora da tela): o rosto direto, com "Ver de novo".
      showFace('show')
      showControls(true)
    } else {
      void startIntro()
    }
  }

  return () => {
    disposed = true
    for (const id of timers) clearTimeout(id)
    timers.clear()
    for (const off of offs.splice(0)) off()
    if (scrollFrame) win.cancelAnimationFrame(scrollFrame)
    io?.disconnect()
    dropEngine()
    robot?.destroy()
    robot = null
    hideBubble()
    live.removeAttribute('aria-live')
    // De volta ao HTML do servidor: quem religar (o main.ts, quando "reduzir movimento" muda) começa do zero.
    setPhase('poster')
    setStep('pontos')
    setLabels(false)
    root.dataset.engine = 'static'
    faceButton.hidden = true
    if (controls) controls.hidden = true
    if (replayButton) replayButton.hidden = true
    setPressed(false)
  }
}

const enhance: Enhancer = (root, ctx) => enhanceHero(root, ctx)

export default enhance
