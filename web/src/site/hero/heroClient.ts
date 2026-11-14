import { SITE_MODE } from '../brand'
import type { EnhanceContext, Enhancer } from '../enhance/types'
import type { EngineOptions, ParticleEngine } from '../particles/engine'
import { INTRO_SEEN_KEY, PARTICLES, POINTER, SEED, STORY, TIMELINE } from './config'
import type { CueId } from './config'
import { sizeFor } from './system'

/**
 * O realce do herói (spec v2, 1.4 e 1.5), sem React: a história "o céu vira o planeta", uma vez.
 *
 * - O HTML do servidor já é o fim (o sistema pronto). Com movimento, sem economia de dados e com 35% do palco à vista,
 *   este realce importa `particles/engine` sob demanda (o `main.ts` o chama depois do `load`, na folga do navegador),
 *   põe um `<canvas>` no céu do palco e toca: os dígitos viram pontos, os pontos viram o planeta e as órbitas, os
 *   cartões pousam, o canvas dá lugar ao SVG nítido. O motor avisa as deixas (`CUES`); aqui elas só trocam atributos
 *   do palco (`data-sky`, `data-cards`), e o CSS de site.css faz o resto.
 * - No fim (3,4 s): o motor é destruído (ele já devolveu a GPU em 2,6 s, logo depois do último quadro), o canvas sai,
 *   `data-phase="done"`, `data-done-at`, o ícone de ver de novo aparece e, no build do app, um brilho corre a borda
 *   do botão uma vez.
 * - Fora da tela ou em aba escondida, pausa. Se o fim do palco sobe acima de 30% da janela antes do fim, ou a janela
 *   muda de faixa de largura, pula para o fim. O fim não depende de quadros: o motor solta as deixas que faltam quando
 *   o tempo visível chega a 3,4 s (particles/core.ts), dentro do prazo de 3,6 s da spec.
 * - Depois do fim, só a pessoa mexe: a rolagem é do realce `scrub`; aqui, com ponteiro fino (≥ 1024 px), a lanterna
 *   segue o ponteiro sobre a poeira de dados (`--mx`, `--my`) e os cartões se deslocam por profundidade (`--ptx`,
 *   `--pty`).
 * - Menos movimento ou economia de dados: o quadro parado (`data-engine="static"`), sem canvas, sem ícone, sem
 *   lanterna, sem brilho. Segunda visita na mesma aba (só no build do app): o sistema pronto, com o ícone.
 */

export type EngineModule = { createEngine(canvas: HTMLCanvasElement, options: EngineOptions): ParticleEngine | null }

type Store = Pick<Storage, 'getItem' | 'setItem'>

export interface HeroDeps {
  /** Importa o motor (só quando vai tocar). Os testes trocam. */
  loadEngine?: () => Promise<EngineModule>
  /** O armazenamento da aba (a segunda visita). Padrão: `sessionStorage` no build do app, nada na vitrine. */
  storage?: Store | null
  /** O relógio das marcas `data-started-at` e `data-done-at` (ms desde o começo da navegação). */
  now?: () => number
}

/** Quantas partículas, de quantos em quantos índices, o devicePixelRatio e qual motor, conforme a tela e o aparelho. */
export function deviceProfile(viewportWidth: number, tier: EnhanceContext['tier'], ratio: number): Required<Omit<EngineOptions, 'seed'>> {
  const size = sizeFor(viewportWidth)
  const base = size === 'phone' ? PARTICLES.count.phone : size === 'tablet' ? PARTICLES.count.tablet : PARTICLES.count.desktop
  const low = tier === 'low'
  return {
    size,
    count: low ? Math.round(base * PARTICLES.lowFactor) : base,
    stride: low ? 2 : 1,
    dpr: Math.max(1, Math.min(Number.isFinite(ratio) && ratio > 0 ? ratio : 1, PARTICLES.dprMax)),
    // No celular (palco estreito), o Canvas 2D: sem o contexto WebGL, que trava a página ao abrir.
    prefer: viewportWidth < PARTICLES.canvas2dBelow ? 'canvas2d' : 'webgl',
  }
}

/** O fim do palco subiu acima de `fraction` da altura da janela? (A pessoa já rolou para longe do herói.) */
export function stageGone(rect: { bottom: number }, viewportHeight: number, fraction: number = STORY.skipAboveViewport): boolean {
  return viewportHeight > 0 && rect.bottom < fraction * viewportHeight
}

const sessionStore = (): Store | null => {
  try {
    return typeof sessionStorage === 'undefined' ? null : sessionStorage
  } catch {
    return null
  }
}

function introSeen(storage: Store | null): boolean {
  try {
    return storage?.getItem(INTRO_SEEN_KEY) === '1'
  } catch {
    return false
  }
}

function markIntroSeen(storage: Store | null): void {
  try {
    storage?.setItem(INTRO_SEEN_KEY, '1')
  } catch {
    // Sem armazenamento (aba privada, cota): a próxima visita toca de novo, sem problema.
  }
}

const FINE_POINTER = `(min-width: ${POINTER.minWidth}px) and (hover: hover) and (pointer: fine)`

const clampUnit = (value: number) => Math.min(1, Math.max(-1, value))

export function enhanceHero(stage: HTMLElement, ctx: EnhanceContext, deps: HeroDeps = {}): () => void {
  const doc = stage.ownerDocument
  const win = doc.defaultView
  if (!win) return () => undefined
  const hero = stage.closest<HTMLElement>('section') ?? stage
  const sky = stage.querySelector<HTMLElement>('[data-hero-sky]')
  const replay = stage.querySelector<HTMLButtonElement>('[data-hero-replay]')
  const now = deps.now ?? (() => win.performance.now())
  const loadEngine = deps.loadEngine ?? (() => import('../particles/engine'))
  // A vitrine não guarda nada: `SITE_MODE` é trocado por texto no build, e tudo o que depende de `remember` some do
  // pacote dela (nem a chave nem o `sessionStorage` aparecem lá).
  const remember = SITE_MODE === 'app'
  const storage: Store | null = deps.storage !== undefined ? deps.storage : remember ? sessionStore() : null

  let disposed = false
  let engine: ParticleEngine | null = null
  let playing = false
  let again = false
  let run = 0
  let onscreen = true
  let engineMissing = false
  let playedSize = sizeFor(win.innerWidth)
  let scrollFrame = 0
  let pointerFrame = 0
  let io: IntersectionObserver | null = null
  const timers = new Set<ReturnType<typeof setTimeout>>()
  const offs: (() => void)[] = []

  const listen = (target: EventTarget, type: string, fn: (event: Event) => void, options?: AddEventListenerOptions) => {
    target.addEventListener(type, fn, options)
    offs.push(() => target.removeEventListener(type, fn, options))
  }
  const later = (ms: number, fn: () => void) => {
    const id = setTimeout(() => {
      timers.delete(id)
      if (!disposed) fn()
    }, ms)
    timers.add(id)
  }

  // ---------- o estado do palco ----------

  const dropEngine = () => {
    engine?.destroy()
    engine = null
    // O canvas pode ter sido trocado pelo motor (a queda para o Canvas 2D): sai o que estiver no céu.
    for (const canvas of sky?.querySelectorAll('canvas') ?? []) canvas.remove()
  }

  /** O sistema pronto. `cut`: ele aparece sem ter havido história (uma entrada curta, só opacidade). */
  const settle = (cut = false) => {
    playing = false
    dropEngine()
    delete stage.dataset.sky
    delete stage.dataset.cards
    if (cut && stage.dataset.phase !== 'done') {
      stage.dataset.end = 'cut'
      later(600, () => delete stage.dataset.end)
    }
    stage.dataset.phase = 'done'
  }

  const showReplay = () => {
    if (!replay || engineMissing) return
    replay.hidden = false
    replay.removeAttribute('aria-disabled')
  }

  /** Um brilho luar corre a borda do botão, uma vez (só existe `.lv-glint` no herói do build do app). */
  const glint = () => {
    const button = hero.querySelector<HTMLElement>('.lv-glint')
    if (!button) return
    button.classList.add('is-glinting')
    later(TIMELINE.glintMs + 150, () => button.classList.remove('is-glinting'))
  }

  const finishStory = (natural: boolean) => {
    // Se nada da história chegou a aparecer (o motor não veio, a pessoa já tinha rolado), o sistema entra suave.
    const shown = stage.dataset.sky === 'fade' || stage.dataset.sky === 'live' || stage.dataset.sky === 'svg'
    settle(!shown)
    stage.dataset.doneAt = String(Math.round(now()))
    if (remember) markIntroSeen(storage)
    showReplay()
    if (natural) glint()
  }

  // ---------- a história ----------

  const sync = () => {
    if (!engine) return
    if (!onscreen || doc.visibilityState === 'hidden') engine.pause()
    else engine.resume()
  }

  const gone = () => stageGone(stage.getBoundingClientRect(), win.innerHeight)

  /** Pula para o fim: pelo motor (ele solta as deixas que faltam) ou, antes de ele existir, direto. */
  const skip = () => {
    if (!playing) return
    if (engine) engine.finish()
    else finishStory(false)
  }

  const onCue = (cue: CueId) => {
    if (disposed || !engine) return
    switch (cue) {
      case 'sky':
        stage.dataset.engine = engine.kind
        stage.dataset.startedAt = String(Math.round(now()))
        // No "ver de novo" não há cartaz: o canvas aparece sozinho.
        stage.dataset.sky = again ? 'live' : 'fade'
        break
      case 'poster':
        stage.dataset.sky = 'live'
        break
      case 'cards':
        stage.dataset.cards = 'in'
        break
      case 'crossfade':
        stage.dataset.sky = 'svg'
        break
      case 'done':
        finishStory(engine.elapsed >= TIMELINE.stop - 1)
        break
    }
  }

  const play = (isReplay: boolean) => {
    if (playing || disposed || !sky) return
    playing = true
    again = isReplay
    const token = ++run
    playedSize = sizeFor(win.innerWidth)
    delete stage.dataset.end
    delete stage.dataset.cards
    delete stage.dataset.doneAt
    stage.dataset.sky = isReplay ? 'replay' : 'poster'
    stage.dataset.phase = 'playing'
    replay?.setAttribute('aria-disabled', 'true')
    loadEngine()
      .catch(() => null)
      .then((mod) => {
        if (disposed || token !== run || !playing) return
        if (gone()) {
          finishStory(false)
          return
        }
        const canvas = doc.createElement('canvas')
        canvas.className = 'hero__canvas'
        canvas.setAttribute('aria-hidden', 'true')
        sky.append(canvas)
        const created = mod ? mod.createEngine(canvas, { ...deviceProfile(win.innerWidth, ctx.tier, win.devicePixelRatio), seed: SEED }) : null
        if (!created) {
          // Sem WebGL nem Canvas 2D: fica o SVG, e não há o que ver de novo.
          engineMissing = true
          stage.dataset.engine = 'static'
          finishStory(false)
          return
        }
        engine = created
        created.onCue(onCue)
        created.onLost(() => finishStory(false))
        created.start()
        sync()
      })
  }

  // ---------- depois do fim: o ponteiro ----------

  const pointer = { x: 0, y: 0, inside: false }
  const writePointer = () => {
    pointerFrame = 0
    if (disposed) return
    if (!pointer.inside) {
      delete hero.dataset.lantern
      stage.style.setProperty('--ptx', '0')
      stage.style.setProperty('--pty', '0')
      return
    }
    const box = hero.getBoundingClientRect()
    hero.style.setProperty('--mx', `${Math.round(pointer.x - box.left)}px`)
    hero.style.setProperty('--my', `${Math.round(pointer.y - box.top)}px`)
    hero.dataset.lantern = 'on'
    const at = stage.getBoundingClientRect()
    if (at.width > 0 && at.height > 0) {
      stage.style.setProperty('--ptx', clampUnit((pointer.x - at.left - at.width / 2) / (at.width / 2)).toFixed(3))
      stage.style.setProperty('--pty', clampUnit((pointer.y - at.top - at.height / 2) / (at.height / 2)).toFixed(3))
    }
  }
  const schedulePointer = () => {
    if (!pointerFrame) pointerFrame = win.requestAnimationFrame(writePointer)
  }
  const watchPointer = () => {
    let fine = false
    try {
      fine = typeof win.matchMedia === 'function' && win.matchMedia(FINE_POINTER).matches
    } catch {
      fine = false
    }
    if (!fine || typeof win.requestAnimationFrame !== 'function') return
    listen(
      hero,
      'pointermove',
      (event) => {
        const e = event as PointerEvent
        if (e.pointerType === 'touch') return
        pointer.x = e.clientX
        pointer.y = e.clientY
        pointer.inside = true
        schedulePointer()
      },
      { passive: true },
    )
    listen(
      hero,
      'pointerleave',
      () => {
        pointer.inside = false
        schedulePointer()
      },
      { passive: true },
    )
  }

  // ---------- ligar ----------

  const cleanup = () => {
    disposed = true
    io?.disconnect()
    for (const off of offs.splice(0)) off()
    for (const id of timers) clearTimeout(id)
    timers.clear()
    if (scrollFrame) win.cancelAnimationFrame(scrollFrame)
    if (pointerFrame) win.cancelAnimationFrame(pointerFrame)
    // Desligado no meio (troca de "reduzir movimento"): o sistema fica pronto, sem nada pendurado.
    settle()
    delete stage.dataset.end
    if (replay) {
      replay.hidden = true
      replay.removeAttribute('aria-disabled')
    }
    delete hero.dataset.lantern
    hero.style.removeProperty('--mx')
    hero.style.removeProperty('--my')
    stage.style.removeProperty('--ptx')
    stage.style.removeProperty('--pty')
  }

  // O quadro parado: menos movimento, economia de dados, ou um navegador sem quadros de animação.
  if (ctx.motion === 'reduced' || ctx.saveData || typeof win.requestAnimationFrame !== 'function' || !sky) {
    stage.dataset.engine = 'static'
    settle(ctx.motion !== 'reduced')
    return cleanup
  }

  if (replay) {
    listen(replay, 'click', () => {
      if (!playing && !engineMissing) play(true)
    })
  }
  listen(doc, 'visibilitychange', sync)
  listen(
    win,
    'scroll',
    () => {
      if (!playing || scrollFrame) return
      scrollFrame = win.requestAnimationFrame(() => {
        scrollFrame = 0
        if (playing && gone()) skip()
      })
    },
    { passive: true },
  )
  listen(
    win,
    'resize',
    () => {
      // A janela mudou de faixa: o palco é outro (outra órbita, outros cartões). A história termina onde está.
      if (playing && sizeFor(win.innerWidth) !== playedSize) skip()
    },
    { passive: true },
  )
  watchPointer()

  const settled = stage.dataset.phase === 'done'
  // Já pronto (uma volta deste realce), segunda visita na aba, ou o realce chegou depois de o CSS mostrar o sistema
  // sozinho (6 s): nada de história por conta própria; o ícone de ver de novo fica à mão.
  if (settled || (remember && introSeen(storage)) || now() > STORY.failSafeMs) {
    settle(!settled && now() <= STORY.failSafeMs)
    showReplay()
    return cleanup
  }

  if (typeof IntersectionObserver !== 'function') {
    play(false)
    return cleanup
  }
  let started = false
  io = new IntersectionObserver(
    (entries) => {
      const entry = entries[entries.length - 1]
      if (!entry) return
      onscreen = entry.intersectionRatio >= STORY.startVisible
      if (onscreen && !started) {
        started = true
        play(false)
      }
      sync()
    },
    { threshold: [STORY.startVisible] },
  )
  io.observe(stage)
  return cleanup
}

const enhance: Enhancer = (stage, ctx) => enhanceHero(stage, ctx)

export default enhance
