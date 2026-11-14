import { describe, expect, it } from 'vitest'
import { CAPTIONS, FADE_MS, SETTLE_MS, afterMs, finalThreads, initialState, leadMs, nextWake, schedule, step, view } from './player'
import type { PlayerState, Row } from './player'
import { SCENES, SCENE_LIST, cardOf, logLine } from './scenes'
import type { SceneId } from './scenes'

// O tocador é puro: o "relógio" destes testes é só um número que o teste anda (nenhum timer, nenhum DOM).

const T0 = 1_000_000

const keys = (rows: Row[]) => rows.map((row) => row.key)
const texts = (rows: Row[]) => rows.flatMap((row) => (row.kind === 'passo' ? [row.step.id] : []))

/** Anda o relógio de agenda em agenda (como o gancho faz com os timers) até nada mais mudar sozinho. */
function run(state: PlayerState, clock: { now: number }, visit?: (state: PlayerState) => void): PlayerState {
  for (let guard = 0; guard < 200; guard += 1) {
    const next = nextWake(state)
    if (next === null) return state
    clock.now = state.startedAt + next
    state = step(state, { type: 'tick' }, clock.now)
    visit?.(state)
  }
  throw new Error('a cena não parou')
}

/** Toca uma situação até o cartão ficar à espera. */
function toWaiting(scene: SceneId, clock = { now: T0 }) {
  const state = run(step(initialState(), { type: 'play', scene }, clock.now), clock)
  return { state, clock }
}

describe('o estado inicial (o HTML do servidor)', () => {
  const state = initialState()

  it('é a cena do horário terminada, sem nada tocando', () => {
    expect(state).toMatchObject({ scene: 'horario', phase: 'final', outcome: null, pausedAt: null, leaving: null })
    expect(nextWake(state)).toBeNull()
    const stage = view(state)
    expect(stage.scene).toBe(SCENES.horario)
    expect(stage.fading).toBe(false)
    expect(stage.caption).toBe('Você só confirma. O resto ela faz.')
    expect(stage.log).toEqual([])
    expect(stage.focus).toBeNull()
    expect(stage.front).toBe('cliente')
    expect(texts(stage.threads.cliente)).toEqual(['horario-1', 'horario-2', 'horario-3', 'horario-4', 'horario-6'])
    // O cartão deu lugar ao recibo: nenhum botão no estado final.
    expect(texts(stage.threads.dono)).toEqual(['horario-5', 'horario-recibo', 'horario-7'])
    for (const row of [...stage.threads.cliente, ...stage.threads.dono]) expect(row).toMatchObject({ kind: 'passo', enter: false, leaving: false, live: false })
  })

  it('um tique, um toque ou uma pausa não tiram a página do lugar', () => {
    expect(step(state, { type: 'tick' }, T0)).toBe(state)
    expect(step(state, { type: 'accept' }, T0)).toBe(state)
    expect(step(state, { type: 'decline' }, T0)).toBe(state)
    expect(step(state, { type: 'show' }, T0)).toBe(state)
    expect(step(state, { type: 'resume' }, T0)).toBe(state)
    expect(view(step(state, { type: 'pause' }, T0)).threads).toEqual(view(state).threads)
  })
})

describe('tocar: final → some (200 ms) → playing → waiting', () => {
  it('a conversa terminada some antes de a entrada começar', () => {
    const playing = step(initialState(), { type: 'play' }, T0)
    expect(playing).toMatchObject({ scene: 'horario', phase: 'playing', elapsed: -FADE_MS, startedAt: T0 + FADE_MS })
    expect(playing.leaving).toMatchObject({ scene: 'horario', phase: 'final' })
    const fading = view(playing)
    expect(fading.fading).toBe(true)
    // Enquanto some, ainda é a conversa de antes; sem legenda e sem nada novo para o leitor de tela.
    expect(texts(fading.threads.dono)).toEqual(['horario-5', 'horario-recibo', 'horario-7'])
    expect(fading.caption).toBe('')
    expect(fading.log).toEqual([])

    expect(nextWake(playing)).toBe(0)
    const started = step(playing, { type: 'tick' }, T0 + FADE_MS)
    expect(started).toMatchObject({ phase: 'playing', elapsed: 0, leaving: null })
    const empty = view(started)
    expect(empty.fading).toBe(false)
    expect(empty.threads).toEqual({ cliente: [], dono: [] })
    expect(empty.caption).toBe('')
  })

  it('a entrada do horário aparece mensagem por mensagem, com os pontinhos antes de cada fala da Luvela', () => {
    expect(schedule(SCENES.horario, 'playing')).toEqual([0, 400, 1000, 1700, 2600, 2900, 3300, 3800, 4200])
    const clock = { now: T0 }
    const seen: [number, string[], string[]][] = []
    const end = run(step(initialState(), { type: 'play' }, clock.now), clock, (state) => {
      const stage = view(state)
      seen.push([state.elapsed, keys(stage.threads.cliente), keys(stage.threads.dono)])
    })
    expect(seen).toEqual([
      [0, [], []],
      [400, ['horario-1'], []],
      [1000, ['horario-1', 'horario-2-digitando'], []],
      [1700, ['horario-1', 'horario-2-digitando', 'horario-2'], []],
      [2600, ['horario-1', 'horario-2-digitando', 'horario-2', 'horario-3'], []],
      [2900, ['horario-1', 'horario-2-digitando', 'horario-2', 'horario-3', 'horario-4-digitando'], []],
      [3300, ['horario-1', 'horario-2-digitando', 'horario-2', 'horario-3', 'horario-4-digitando', 'horario-4'], []],
      [3800, ['horario-1', 'horario-2-digitando', 'horario-2', 'horario-3', 'horario-4-digitando', 'horario-4'], ['horario-5']],
      // À espera: os pontinhos (já fechados) saem, o cartão entra.
      [4200, ['horario-1', 'horario-2', 'horario-3', 'horario-4'], ['horario-5', 'horario-cartao']],
    ])
    expect(end.phase).toBe('waiting')
    expect(clock.now - T0).toBe(FADE_MS + 4200)
  })

  it('os pontinhos abrem quando a Luvela começa a digitar e fecham quando a mensagem chega', () => {
    let state = step(initialState(), { type: 'play' }, T0)
    state = step(state, { type: 'tick' }, T0 + FADE_MS + 1000)
    expect(view(state).threads.cliente[1]).toEqual({ kind: 'digitando', key: 'horario-2-digitando', ms: 700, leaving: false })
    state = step(state, { type: 'tick' }, T0 + FADE_MS + 1700)
    expect(view(state).threads.cliente[1]).toMatchObject({ kind: 'digitando', leaving: true })
    expect(view(state).threads.cliente[2]).toMatchObject({ kind: 'passo', key: 'horario-2', enter: true, leaving: false })
  })

  it('para no cartão e nunca passa dele sozinha', () => {
    const { state, clock } = toWaiting('horario')
    expect(state).toMatchObject({ phase: 'waiting', elapsed: 4200, outcome: null, leaving: null })
    expect(nextWake(state)).toBeNull()
    expect(step(state, { type: 'tick' }, clock.now + 3_600_000)).toBe(state)
    const stage = view(state)
    expect(stage.caption).toBe('Sua vez: toque em Marcar para confirmar.')
    expect(stage.front).toBe('dono')
    expect(stage.focus).toBeNull()
    const card = stage.threads.dono[stage.threads.dono.length - 1]
    expect(card).toMatchObject({ kind: 'passo', key: 'horario-cartao', live: true, leaving: false })
    expect(stage.log).toEqual(SCENES.horario.entrada.map((item) => logLine(SCENES.horario, item)))
  })

  it.each(SCENE_LIST.map((scene) => [scene.id] as const))('"%s" chega ao cartão em menos de 5 s, contando o sumiço', (id) => {
    const { state, clock } = toWaiting(id)
    expect(state.phase).toBe('waiting')
    expect(clock.now - T0).toBe(FADE_MS + leadMs(SCENES[id]))
    expect(clock.now - T0).toBeLessThan(5000)
    expect(view(state).caption).toBe(CAPTIONS.waiting(cardOf(SCENES[id]).accept))
  })

  it('o relógio é o de parede: um tique atrasado mostra tudo o que já devia estar na tela', () => {
    let state = step(initialState(), { type: 'play' }, T0)
    state = step(state, { type: 'tick' }, T0 + FADE_MS + 3000)
    expect(texts(view(state).threads.cliente)).toEqual(['horario-1', 'horario-2', 'horario-3'])
    state = step(state, { type: 'tick' }, T0 + 60_000)
    expect(state).toMatchObject({ phase: 'waiting', elapsed: 4200 })
  })
})

describe('o toque: waiting → resolving → done', () => {
  it('o cartão fica até o recibo chegar, o foco vai para o recibo e a cena termina', () => {
    const { state: waiting, clock } = toWaiting('horario')
    const tapped = step(waiting, { type: 'accept' }, clock.now + 5000)
    expect(tapped).toMatchObject({ phase: 'resolving', outcome: 'aceito', elapsed: 0, startedAt: clock.now + 5000 })
    // Nos primeiros 250 ms o cartão ainda está lá (com o foco no botão); nada novo.
    let stage = view(tapped)
    expect(stage.threads.dono[1]).toMatchObject({ key: 'horario-cartao', live: true, leaving: false })
    expect(stage.focus).toBeNull()
    expect(stage.caption).toBe('')
    expect(schedule(SCENES.horario, 'resolving', 'aceito')).toEqual([250, 600, 1100, 1900, 1900 + SETTLE_MS])

    clock.now += 5000
    const seen: [number, string[], string[], string | null][] = []
    const done = run(tapped, clock, (state) => {
      stage = view(state)
      seen.push([state.elapsed, keys(stage.threads.cliente).slice(4), keys(stage.threads.dono), stage.focus])
    })
    expect(seen).toEqual([
      [250, [], ['horario-5', 'horario-cartao', 'horario-recibo'], 'horario-recibo'],
      [600, ['horario-6-digitando'], ['horario-5', 'horario-cartao', 'horario-recibo'], 'horario-recibo'],
      [1100, ['horario-6-digitando', 'horario-6'], ['horario-5', 'horario-cartao', 'horario-recibo'], 'horario-recibo'],
      [1900, ['horario-6-digitando', 'horario-6'], ['horario-5', 'horario-cartao', 'horario-recibo', 'horario-7'], 'horario-recibo'],
      [2500, ['horario-6'], ['horario-5', 'horario-recibo', 'horario-7'], 'horario-recibo'],
    ])
    expect(done).toMatchObject({ phase: 'done', outcome: 'aceito', elapsed: afterMs(SCENES.horario, 'aceito') })
    expect(nextWake(done)).toBeNull()
    expect(step(done, { type: 'tick' }, clock.now + 60_000)).toBe(done)

    stage = view(done)
    expect(stage.caption).toBe('Pronto. Foi só um toque.')
    expect(stage.front).toBe('dono')
    expect(stage.log).toHaveLength(9)
    expect(stage.log.slice(6)).toEqual([
      'Recibo: horário marcado: Marina, sexta, 14h.',
      'Luvela para Marina: Prontinho, Marina! Sexta, às 14h. Até lá!',
      'Luvela para você: Avisei a Marina. Já está na sua agenda.',
    ])
  })

  it('depois que o recibo chega, o cartão sai (fechado, sem botões)', () => {
    const { state: waiting, clock } = toWaiting('pix')
    const swapped = step(step(waiting, { type: 'accept' }, clock.now), { type: 'tick' }, clock.now + 250)
    const [, card, receipt] = view(swapped).threads.dono
    expect(card).toMatchObject({ key: 'pix-cartao', live: false, leaving: true })
    expect(receipt).toMatchObject({ key: 'pix-recibo', enter: true, leaving: false })
  })

  it.each(SCENE_LIST.map((scene) => [scene.id] as const))('"%s" termina igual à conversa terminada do servidor, com o registro na ordem', (id) => {
    const scene = SCENES[id]
    const { state: waiting, clock } = toWaiting(id)
    const done = run(step(waiting, { type: 'accept' }, clock.now), clock)
    expect(done.phase).toBe('done')
    const stage = view(done)
    const final = finalThreads(scene)
    expect(texts(stage.threads.cliente)).toEqual(final.cliente.map((item) => item.id))
    expect(texts(stage.threads.dono)).toEqual(final.dono.map((item) => item.id))
    // Nada de pontinhos nem de cartão fechado sobrando.
    for (const row of [...stage.threads.cliente, ...stage.threads.dono]) expect(row).toMatchObject({ kind: 'passo', leaving: false, live: false })
    expect(stage.log).toEqual([...scene.entrada, ...scene.aceito].map((item) => logLine(scene, item)).filter(Boolean))
    expect(stage.focus).toBe(scene.aceito[0].id)
    expect(stage.front).toBe(scene.aceito[scene.aceito.length - 1].phone)
    // O que o servidor desenha é o mesmo conjunto de linhas, só que sem animação de entrada.
    const server = view(initialState(id))
    expect(keys(server.threads.cliente)).toEqual(keys(stage.threads.cliente))
    expect(keys(server.threads.dono)).toEqual(keys(stage.threads.dono))
  })

  it('um segundo toque não faz nada', () => {
    const { state: waiting, clock } = toWaiting('horario')
    const tapped = step(waiting, { type: 'accept' }, clock.now)
    expect(step(tapped, { type: 'accept' }, clock.now + 10)).toBe(tapped)
    expect(step(tapped, { type: 'decline' }, clock.now + 10)).toBe(tapped)
    const done = run(tapped, clock)
    expect(step(done, { type: 'decline' }, clock.now)).toBe(done)
  })
})

describe('"Agora não": waiting → resolving → declined', () => {
  it('sem o ok ela não faz: nenhum recibo, e ela diz que não fez', () => {
    const { state: waiting, clock } = toWaiting('horario')
    const tapped = step(waiting, { type: 'decline' }, clock.now)
    expect(tapped).toMatchObject({ phase: 'resolving', outcome: 'recusado', elapsed: 0 })
    expect(schedule(SCENES.horario, 'resolving', 'recusado')).toEqual([250, 600, 1100, 1100 + SETTLE_MS])
    const declined = run(tapped, clock)
    expect(declined).toMatchObject({ phase: 'declined', outcome: 'recusado' })
    const stage = view(declined)
    expect(stage.caption).toBe('Sem o seu ok, ela não faz.')
    expect(texts(stage.threads.dono)).toEqual(['horario-5', 'horario-nao-1'])
    expect(texts(stage.threads.cliente)).toEqual(['horario-1', 'horario-2', 'horario-3', 'horario-4', 'horario-nao-2'])
    expect([...stage.threads.cliente, ...stage.threads.dono].some((row) => row.kind === 'passo' && (row.step.kind === 'recibo' || row.step.kind === 'cartao'))).toBe(false)
    expect(stage.focus).toBe('horario-nao-1')
    expect(stage.log[stage.log.length - 2]).toBe('Luvela para você: Combinado, não marquei. Digo à Marina que você já responde.')
    expect(nextWake(declined)).toBeNull()
  })

  it.each(SCENE_LIST.map((scene) => [scene.id] as const))('"%s" recusada termina em declined, sem recibo', (id) => {
    const { state: waiting, clock } = toWaiting(id)
    const declined = run(step(waiting, { type: 'decline' }, clock.now), clock)
    expect(declined.phase).toBe('declined')
    const stage = view(declined)
    expect(texts(stage.threads.dono)).not.toContain(SCENES[id].aceito[0].id)
    expect(stage.focus).toBe(SCENES[id].recusado[0].id)
    expect(stage.caption).toBe(CAPTIONS.declined)
  })
})

describe('repetir e trocar de situação', () => {
  it('repetir toca a mesma situação do começo, de qualquer estado', () => {
    const { state: waiting, clock } = toWaiting('nota')
    const done = run(step(waiting, { type: 'accept' }, clock.now), clock)
    const again = step(done, { type: 'play' }, clock.now + 1000)
    expect(again).toMatchObject({ scene: 'nota', phase: 'playing', outcome: null, elapsed: -FADE_MS })
    expect(again.leaving).toMatchObject({ scene: 'nota', phase: 'done' })
    clock.now += 1000
    expect(run(again, clock).phase).toBe('waiting')
  })

  it('escolher outra situação cancela o que estava pendente e troca os celulares depois do sumiço', () => {
    let state = step(initialState(), { type: 'play' }, T0)
    state = step(state, { type: 'tick' }, T0 + FADE_MS + 2000)
    const picked = step(state, { type: 'play', scene: 'lembrete' }, T0 + 2500)
    expect(picked).toMatchObject({ scene: 'lembrete', phase: 'playing', elapsed: -FADE_MS, startedAt: T0 + 2500 + FADE_MS })
    // Sumindo: ainda os celulares do Studio Bela, com o que já tinha aparecido.
    expect(view(picked).scene).toBe(SCENES.horario)
    expect(view(picked).fading).toBe(true)
    expect(texts(view(picked).threads.cliente)).toEqual(['horario-1', 'horario-2'])
    // Nenhum passo do horário volta: a agenda agora é a do lembrete.
    const next = step(picked, { type: 'tick' }, T0 + 2500 + FADE_MS)
    expect(view(next).scene).toBe(SCENES.lembrete)
    // O histórico já está no celular do Carlos desde o primeiro quadro.
    expect(texts(view(next).threads.cliente)).toEqual(['lembrete-dia-1', 'lembrete-0'])
    expect(view(next).threads.cliente.every((row) => row.kind === 'passo' && !row.enter)).toBe(true)
    expect(view(next).threads.dono).toEqual([])
  })

  it('trocar de novo no meio do sumiço continua sumindo o que estava na tela', () => {
    const first = step(initialState(), { type: 'play', scene: 'pix' }, T0)
    const second = step(first, { type: 'play', scene: 'sumiu' }, T0 + 100)
    expect(second.scene).toBe('sumiu')
    expect(second.leaving).toEqual(first.leaving)
    expect(view(second).scene).toBe(SCENES.horario)
  })

  it('escolher com o cartão à espera tira os botões de verdade enquanto a conversa some', () => {
    const { state: waiting, clock } = toWaiting('horario')
    const picked = step(waiting, { type: 'play', scene: 'pix' }, clock.now)
    const stage = view(picked)
    expect(stage.fading).toBe(true)
    expect(stage.threads.dono.some((row) => row.kind === 'passo' && row.live)).toBe(false)
    expect(step(picked, { type: 'accept' }, clock.now)).toBe(picked)
  })

  it('"show" mostra uma situação terminada na hora (menos movimento)', () => {
    const { state: waiting, clock } = toWaiting('horario')
    const shown = step(waiting, { type: 'show', scene: 'sumiu' }, clock.now)
    expect(shown).toMatchObject({ scene: 'sumiu', phase: 'final', outcome: null, leaving: null })
    expect(nextWake(shown)).toBeNull()
    expect(view(shown).caption).toBe(CAPTIONS.final)
    expect(view(shown).fading).toBe(false)
    expect(texts(view(shown).threads.dono)).toEqual(['sumiu-1', 'sumiu-recibo', 'sumiu-4'])
    // Sem argumento: a situação atual, terminada.
    expect(step(waiting, { type: 'show' }, clock.now)).toMatchObject({ scene: 'horario', phase: 'final' })
  })
})

describe('pausar e voltar', () => {
  it('parada, o tempo não passa; ao voltar, segue do mesmo passo', () => {
    let state = step(initialState(), { type: 'play' }, T0)
    state = step(state, { type: 'tick' }, T0 + FADE_MS + 1000)
    const before = keys(view(state).threads.cliente)
    const paused = step(state, { type: 'pause' }, T0 + FADE_MS + 1200)
    expect(paused.pausedAt).toBe(T0 + FADE_MS + 1200)
    expect(step(paused, { type: 'pause' }, T0 + FADE_MS + 1300)).toBe(paused)
    // Dez minutos escondida: nenhum tique muda nada.
    expect(step(paused, { type: 'tick' }, T0 + 600_000)).toBe(paused)
    expect(keys(view(paused).threads.cliente)).toEqual(before)

    const resumed = step(paused, { type: 'resume' }, T0 + 600_000)
    expect(resumed.pausedAt).toBeNull()
    // Faltavam 500 ms para a mensagem da Luvela (1700): continuam faltando 500 ms.
    expect(resumed.startedAt + 1700 - 600_000 - T0).toBe(500)
    expect(step(resumed, { type: 'tick' }, T0 + 600_000 + 499).phase).toBe('playing')
    expect(texts(view(step(resumed, { type: 'tick' }, T0 + 600_000 + 499)).threads.cliente)).toEqual(['horario-1'])
    expect(texts(view(step(resumed, { type: 'tick' }, T0 + 600_000 + 500)).threads.cliente)).toEqual(['horario-1', 'horario-2'])
  })

  it('também no que vem depois do toque', () => {
    const { state: waiting, clock } = toWaiting('pix')
    let state = step(waiting, { type: 'accept' }, clock.now)
    state = step(state, { type: 'pause' }, clock.now + 100)
    expect(step(state, { type: 'tick' }, clock.now + 30_000)).toBe(state)
    state = step(state, { type: 'resume' }, clock.now + 30_000)
    expect(step(state, { type: 'tick' }, clock.now + 30_000 + 149).elapsed).toBe(249)
    expect(view(step(state, { type: 'tick' }, clock.now + 30_000 + 150)).focus).toBe('pix-recibo')
  })

  it('começar uma cena com o palco parado: ela espera parada e toca inteira ao voltar', () => {
    const paused = step(initialState(), { type: 'pause' }, T0)
    const playing = step(paused, { type: 'play', scene: 'sumiu' }, T0 + 50)
    expect(playing.pausedAt).toBe(T0 + 50)
    expect(step(playing, { type: 'tick' }, T0 + 9000)).toBe(playing)
    const clock = { now: T0 + 9000 }
    const end = run(step(playing, { type: 'resume' }, clock.now), clock)
    expect(end.phase).toBe('waiting')
    expect(clock.now - (T0 + 9000)).toBe(FADE_MS + leadMs(SCENES.sumiu))
  })
})

describe('o baralho (qual celular a cena põe na frente)', () => {
  it('quem acabou de receber algo vem para a frente; à espera do toque, sempre o do dono', () => {
    const clock = { now: T0 }
    const fronts: [number, string][] = []
    run(step(initialState(), { type: 'play', scene: 'horario' }, clock.now), clock, (state) => fronts.push([state.elapsed, view(state).front]))
    expect(fronts).toEqual([
      [0, 'cliente'],
      [400, 'cliente'],
      [1000, 'cliente'],
      [1700, 'cliente'],
      [2600, 'cliente'],
      [2900, 'cliente'],
      [3300, 'cliente'],
      [3800, 'dono'],
      [4200, 'dono'],
    ])
  })

  it('depois do toque no Pix: o recibo no dono, a cobrança no cliente, o "recebido" no dono, o obrigada no cliente', () => {
    const { state: waiting, clock } = toWaiting('pix')
    const fronts: [number, string][] = []
    const done = run(step(waiting, { type: 'accept' }, clock.now), clock, (state) => fronts.push([state.elapsed, view(state).front]))
    expect(fronts).toEqual([
      [250, 'dono'],
      [900, 'cliente'],
      [2300, 'cliente'],
      [3100, 'dono'],
      [3300, 'cliente'],
      [3700, 'cliente'],
      [4300, 'cliente'],
    ])
    expect(done.phase).toBe('done')
  })

  it('nas cenas que começam pelo dono, o celular dele já vem na frente', () => {
    const playing = step(step(initialState(), { type: 'play', scene: 'lembrete' }, T0), { type: 'tick' }, T0 + FADE_MS)
    expect(view(playing).front).toBe('dono')
  })
})

describe('a agenda', () => {
  it('não tem instante repetido nem fora de ordem, e termina no fim do trecho', () => {
    for (const scene of SCENE_LIST) {
      for (const [phase, outcome] of [
        ['playing', null],
        ['resolving', 'aceito'],
        ['resolving', 'recusado'],
      ] as const) {
        const times = schedule(scene, phase, outcome)
        expect(new Set(times).size).toBe(times.length)
        expect([...times].sort((a, b) => a - b)).toEqual(times)
        expect(times[times.length - 1]).toBe(phase === 'playing' ? leadMs(scene) : afterMs(scene, outcome ?? 'aceito'))
      }
      expect(schedule(scene, 'final')).toEqual([])
      expect(schedule(scene, 'waiting')).toEqual([])
      expect(schedule(scene, 'done', 'aceito')).toEqual([])
      expect(schedule(scene, 'declined', 'recusado')).toEqual([])
    }
  })

  it('nenhuma cena passa de 5 s sem o visitante: nem a entrada, nem o que vem depois do toque', () => {
    for (const scene of SCENE_LIST) {
      expect(FADE_MS + leadMs(scene)).toBeLessThan(5000)
      expect(afterMs(scene, 'aceito')).toBeLessThan(5000)
      expect(afterMs(scene, 'recusado')).toBeLessThan(5000)
    }
  })
})
