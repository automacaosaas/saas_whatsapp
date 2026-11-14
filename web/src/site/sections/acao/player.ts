import { FIRST_SCENE, SCENES, cardOf, logLine } from './scenes'
import type { PhoneId, Scene, SceneId, Step } from './scenes'

/**
 * O tocador das cenas (spec v2, 3.3), puro: `(estado, evento, agora) → estado`. Sem DOM, sem relógio próprio, sem
 * sorteio: quem chama passa o `agora` (o relógio de parede, em ms). O gancho `useScenePlayer` cuida dos timers e da
 * visibilidade; `view()` diz o que está na tela em cada estado.
 *
 * Os estados (`data-state`):
 * - `final`: a conversa terminada (caminho do "sim"). É o HTML do servidor, a página sem JavaScript e com menos
 *   movimento, e o que se vê antes da primeira vez que a cena toca.
 * - `playing`: a entrada, mensagem por mensagem. Começa com 200 ms em que a conversa anterior some.
 * - `waiting`: o cartão na tela, com os dois botões de verdade. Nada anda até o visitante tocar.
 * - `resolving`: o que vem depois do toque.
 * - `done` / `declined`: terminou (com o ok ou sem ele).
 */
export type Phase = 'final' | 'playing' | 'waiting' | 'resolving' | 'done' | 'declined'
export type Outcome = 'aceito' | 'recusado'

/** A conversa anterior some em tanto tempo antes de a nova começar. */
export const FADE_MS = 200
/** Depois do último passo, a cena assenta por tanto tempo antes de virar `done` ou `declined`. */
export const SETTLE_MS = 600

/** O que se vê num instante: a cena, o estado e o tempo dentro dele. */
export interface Frozen {
  scene: SceneId
  phase: Phase
  outcome: Outcome | null
  /** ms dentro do estado atual, medidos no último evento. Negativo em `playing`: a conversa anterior ainda some. */
  elapsed: number
}

export interface PlayerState extends Frozen {
  /** O instante do relógio de parede em que `elapsed` vale 0 (anda para a frente a cada pausa). */
  startedAt: number
  /** Parado desde quando (menos de 35% do palco à vista, ou aba escondida); `null` = andando. */
  pausedAt: number | null
  /** O que está sumindo enquanto `elapsed` é negativo. */
  leaving: Frozen | null
}

export type PlayerEvent =
  /** Toca uma situação do começo (a mesma de novo ou outra). */
  | { type: 'play'; scene?: SceneId }
  /** Mostra uma situação já terminada, na hora (menos movimento). */
  | { type: 'show'; scene?: SceneId }
  /** O relógio andou. */
  | { type: 'tick' }
  /** O visitante tocou em Marcar ou Enviar. */
  | { type: 'accept' }
  /** O visitante tocou em "Agora não". */
  | { type: 'decline' }
  | { type: 'pause' }
  | { type: 'resume' }

export const initialState = (scene: SceneId = FIRST_SCENE): PlayerState => ({
  scene,
  phase: 'final',
  outcome: null,
  elapsed: 0,
  startedAt: 0,
  pausedAt: null,
  leaving: null,
})

const freeze = ({ scene, phase, outcome, elapsed }: Frozen): Frozen => ({ scene, phase, outcome, elapsed })

/** Os passos do trecho que toca num estado (`playing`: a entrada; `resolving`: o que vem depois do toque). */
function activeSteps(scene: Scene, phase: Phase, outcome: Outcome | null): readonly Step[] {
  if (phase === 'playing') return scene.entrada
  if (phase === 'resolving') return outcome === 'recusado' ? scene.recusado : scene.aceito
  return []
}

/** Quanto dura a entrada: o instante do cartão (a cena passa a esperar nele). */
export const leadMs = (scene: Scene): number => cardOf(scene).at

/** Quanto dura o que vem depois do toque: o último passo mais o tempo de assentar. */
export function afterMs(scene: Scene, outcome: Outcome): number {
  const steps = outcome === 'recusado' ? scene.recusado : scene.aceito
  return steps[steps.length - 1].at + SETTLE_MS
}

/**
 * A agenda de um trecho: os instantes (ms dentro do estado, em ordem, sem repetir) em que algo muda na tela: o fim do
 * sumiço, o começo dos pontinhos de cada mensagem, cada mensagem, e o fim do trecho.
 */
export function schedule(scene: Scene, phase: Phase, outcome: Outcome | null = null): number[] {
  const steps = activeSteps(scene, phase, outcome)
  if (!steps.length) return []
  const times = new Set<number>()
  if (phase === 'playing') times.add(0)
  for (const step of steps) {
    if (step.typing) times.add(step.at - step.typing)
    times.add(step.at)
  }
  times.add(phase === 'playing' ? leadMs(scene) : afterMs(scene, outcome ?? 'aceito'))
  return Array.from(times).sort((a, b) => a - b)
}

/** O próximo instante (ms dentro do estado) em que algo muda; `null` quando nada mais muda sozinho. */
export function nextWake(state: PlayerState): number | null {
  const times = schedule(SCENES[state.scene], state.phase, state.outcome)
  return times.find((time) => time > state.elapsed) ?? null
}

/** Começa uma situação do zero: o que está na tela some (200 ms) e a entrada toca. */
function begin(state: PlayerState, scene: SceneId, now: number): PlayerState {
  // Trocar de situação no meio do sumiço: continua sumindo o que já estava sumindo.
  const leaving = state.phase === 'playing' && state.elapsed < 0 ? state.leaving : freeze(state)
  return {
    scene,
    phase: 'playing',
    outcome: null,
    elapsed: -FADE_MS,
    startedAt: now + FADE_MS,
    pausedAt: state.pausedAt === null ? null : now,
    leaving,
  }
}

/** O tocador: o estado seguinte. Devolve o MESMO objeto quando nada muda (o React não redesenha à toa). */
export function step(state: PlayerState, event: PlayerEvent, now: number): PlayerState {
  switch (event.type) {
    case 'play':
      return begin(state, event.scene ?? state.scene, now)

    case 'show': {
      const scene = event.scene ?? state.scene
      if (state.phase === 'final' && state.scene === scene && !state.leaving) return state
      return { scene, phase: 'final', outcome: null, elapsed: 0, startedAt: now, pausedAt: state.pausedAt === null ? null : now, leaving: null }
    }

    case 'pause':
      return state.pausedAt === null ? { ...state, pausedAt: now } : state

    case 'resume':
      // O tempo parado não conta: o começo anda para a frente e a cena segue do mesmo passo.
      return state.pausedAt === null ? state : { ...state, startedAt: state.startedAt + (now - state.pausedAt), pausedAt: null }

    case 'accept':
    case 'decline':
      // Só o cartão à espera aceita o toque; um segundo toque não faz nada.
      if (state.phase !== 'waiting') return state
      return {
        ...state,
        phase: 'resolving',
        outcome: event.type === 'accept' ? 'aceito' : 'recusado',
        elapsed: 0,
        startedAt: now,
        pausedAt: state.pausedAt === null ? null : now,
        leaving: null,
      }

    case 'tick': {
      if (state.pausedAt !== null) return state
      const scene = SCENES[state.scene]
      const elapsed = now - state.startedAt
      if (state.phase === 'playing') {
        const end = leadMs(scene)
        // Ela nunca passa daqui sozinha: o cartão fica à espera do toque.
        if (elapsed >= end) return { ...state, phase: 'waiting', elapsed: end, leaving: null }
        if (elapsed === state.elapsed) return state
        return { ...state, elapsed, leaving: elapsed < 0 ? state.leaving : null }
      }
      if (state.phase === 'resolving') {
        const outcome = state.outcome ?? 'aceito'
        const end = afterMs(scene, outcome)
        if (elapsed >= end) return { ...state, phase: outcome === 'aceito' ? 'done' : 'declined', elapsed: end }
        if (elapsed === state.elapsed) return state
        return { ...state, elapsed }
      }
      return state
    }
  }
}

/** Uma linha de uma conversa. */
export type Row =
  | {
      kind: 'passo'
      key: string
      step: Step
      /** Entra animada (abre a própria linha) quando aparece; o histórico e a conversa terminada já estão lá. */
      enter: boolean
      /** Saindo: fechada e fora da leitura (o cartão depois do toque, até o trecho terminar). */
      leaving: boolean
      /** O cartão com os botões de verdade (à espera do toque). */
      live: boolean
    }
  | {
      kind: 'digitando'
      key: string
      /** Quanto tempo os pontinhos ficam (ms): dá o ritmo do pulo. */
      ms: number
      leaving: boolean
    }

export type Threads = Record<PhoneId, Row[]>

export interface StageView {
  /** A situação cujos celulares estão na tela (durante o sumiço, ainda a anterior). */
  scene: Scene
  /** A conversa anterior está sumindo (200 ms). */
  fading: boolean
  threads: Threads
  /** No baralho do celular: qual aparelho a cena põe na frente. */
  front: PhoneId
  /** A legenda embaixo do palco (`role="status"`); vazia enquanto a cena toca. */
  caption: string
  /** O registro para o leitor de tela: uma linha por passo que já aconteceu nesta vez. */
  log: string[]
  /** A linha que recebe o foco depois do toque: o recibo, ou a resposta ao "Agora não". */
  focus: string | null
}

const passo = (step: Step, extra: { enter?: boolean; leaving?: boolean; live?: boolean } = {}): Row & { kind: 'passo' } => ({
  kind: 'passo',
  key: step.id,
  step,
  enter: extra.enter ?? false,
  leaving: extra.leaving ?? false,
  live: extra.live ?? false,
})

const split = (rows: readonly { phone: PhoneId; row: Row }[]): Threads => ({
  cliente: rows.filter((item) => item.phone === 'cliente').map((item) => item.row),
  dono: rows.filter((item) => item.phone === 'dono').map((item) => item.row),
})

/** As linhas de um trecho que já aparecem em `elapsed`, com os pontinhos de quem está digitando. */
function shown(steps: readonly Step[], elapsed: number, rowOf: (step: Step) => Row): { phone: PhoneId; row: Row; since: number }[] {
  const out: { phone: PhoneId; row: Row; since: number }[] = []
  for (const item of steps) {
    if (item.typing && elapsed >= item.at - item.typing) {
      out.push({
        phone: item.phone,
        since: item.at - item.typing,
        row: { kind: 'digitando', key: `${item.id}-digitando`, ms: item.typing, leaving: elapsed >= item.at },
      })
    }
    if (elapsed >= item.at) out.push({ phone: item.phone, since: item.at, row: rowOf(item) })
  }
  return out
}

/** O celular do que apareceu por último (os pontinhos contam desde que começam). */
function latestPhone(items: readonly { phone: PhoneId; since: number }[], fallback: PhoneId): PhoneId {
  let phone = fallback
  let since = -Infinity
  for (const item of items) {
    if (item.since >= since) {
      since = item.since
      phone = item.phone
    }
  }
  return phone
}

const lines = (scene: Scene, steps: readonly Step[]): string[] => steps.map((item) => logLine(scene, item)).filter((line): line is string => line !== null)

export const CAPTIONS = {
  final: 'Você só confirma. O resto ela faz.',
  waiting: (accept: string) => `Sua vez: toque em ${accept} para confirmar.`,
  done: 'Pronto. Foi só um toque.',
  declined: 'Sem o seu ok, ela não faz.',
} as const

/** O que está na tela num instante congelado (sem o sumiço). */
function frame(frozen: Frozen): Omit<StageView, 'fading'> {
  const scene = SCENES[frozen.scene]
  const card = cardOf(scene)
  const history = scene.historico.map((item) => ({ phone: item.phone, row: passo(item) as Row }))
  const lead = scene.entrada.filter((item) => item !== card)
  const last = (steps: readonly Step[]) => steps[steps.length - 1]

  switch (frozen.phase) {
    case 'final':
    case 'done': {
      const enter = frozen.phase === 'done'
      const rows = [...lead, ...scene.aceito].map((item) => ({ phone: item.phone, row: passo(item, { enter }) as Row }))
      return {
        scene,
        threads: split([...history, ...rows]),
        // Antes de tocar, o celular do cliente fica na frente; no fim, o do último passo.
        front: frozen.phase === 'final' ? 'cliente' : last(scene.aceito).phone,
        caption: frozen.phase === 'final' ? CAPTIONS.final : CAPTIONS.done,
        log: frozen.phase === 'final' ? [] : lines(scene, [...scene.entrada, ...scene.aceito]),
        focus: frozen.phase === 'final' ? null : scene.aceito[0].id,
      }
    }

    case 'declined': {
      const rows = [...lead, ...scene.recusado].map((item) => ({ phone: item.phone, row: passo(item, { enter: true }) as Row }))
      return {
        scene,
        threads: split([...history, ...rows]),
        front: last(scene.recusado).phone,
        caption: CAPTIONS.declined,
        log: lines(scene, [...scene.entrada, ...scene.recusado]),
        focus: scene.recusado[0].id,
      }
    }

    case 'playing': {
      const elapsed = Math.max(frozen.elapsed, 0)
      const rows = shown(scene.entrada, elapsed, (item) => passo(item, { enter: true }))
      return {
        scene,
        threads: split([...history, ...rows]),
        front: latestPhone(rows, scene.entrada[0].phone),
        caption: '',
        log: lines(
          scene,
          scene.entrada.filter((item) => elapsed >= item.at),
        ),
        focus: null,
      }
    }

    case 'waiting': {
      const rows = scene.entrada.map((item) => ({ phone: item.phone, row: passo(item, { enter: true, live: item === card }) as Row }))
      return {
        scene,
        threads: split([...history, ...rows]),
        // À espera do toque, o celular do dono vem sempre para a frente.
        front: 'dono',
        caption: CAPTIONS.waiting(card.accept),
        log: lines(scene, scene.entrada),
        focus: null,
      }
    }

    case 'resolving': {
      const after = frozen.outcome === 'recusado' ? scene.recusado : scene.aceito
      // O cartão dá lugar ao primeiro passo (o recibo, ou a resposta ao "Agora não"); até lá, fica como estava.
      const swapped = frozen.elapsed >= after[0].at
      const before = scene.entrada.map((item) => ({
        phone: item.phone,
        row: passo(item, { enter: true, live: item === card && !swapped, leaving: item === card && swapped }) as Row,
      }))
      const rows = shown(after, frozen.elapsed, (item) => passo(item, { enter: true }))
      return {
        scene,
        threads: split([...history, ...before, ...rows]),
        front: latestPhone(rows, 'dono'),
        caption: '',
        log: lines(scene, [...scene.entrada, ...after.filter((item) => frozen.elapsed >= item.at)]),
        focus: swapped ? after[0].id : null,
      }
    }
  }
}

/** O que está na tela: as duas conversas, quem vai na frente, a legenda e o registro. */
export function view(state: PlayerState): StageView {
  if (state.phase === 'playing' && state.elapsed < 0 && state.leaving) {
    // A conversa anterior some: mesmas linhas, sem legenda, sem botões de verdade e sem nada novo no registro.
    const old = frame(state.leaving)
    const inert = (rows: Row[]) => rows.map((row) => (row.kind === 'passo' && row.live ? { ...row, live: false } : row))
    return { ...old, threads: { cliente: inert(old.threads.cliente), dono: inert(old.threads.dono) }, fading: true, caption: '', log: [], focus: null }
  }
  return { ...frame(state), fading: false }
}

/** A conversa terminada de uma situação (o estado `final`): os passos de cada celular, na ordem. */
export function finalThreads(scene: Scene): Record<PhoneId, Step[]> {
  const threads = frame({ scene: scene.id, phase: 'final', outcome: null, elapsed: 0 }).threads
  const steps = (rows: Row[]) => rows.flatMap((row) => (row.kind === 'passo' ? [row.step] : []))
  return { cliente: steps(threads.cliente), dono: steps(threads.dono) }
}
