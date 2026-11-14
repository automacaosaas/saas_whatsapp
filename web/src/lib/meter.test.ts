import { afterEach, describe, expect, it } from 'vitest'
import { makeMeter } from '../test/fixtures'
import {
  FORBIDDEN_WORDS,
  PART_LABELS,
  bigNumber,
  blockedAction,
  carouselRows,
  composerNotice,
  composerPaused,
  demoLine,
  detailAction,
  footNote,
  forgetSpokenAlerts,
  meterValueText,
  moonHint,
  moonLabel,
  moonName,
  partValue,
  planChip,
  planUsageLine,
  readMeter,
  reserveLine,
  resetLabel,
  siteReadLine,
  spokenAlert,
  stateLines,
  takeSpokenAlert,
  usageNotes,
  usageVsLine,
  voicePaused,
} from './meter'
import type { MeterState, Plan, UsageMeter } from './types'

// Os textos da lua do mês (seção 5 da especificação), por estado e por plano: calmos, curtos, sem dinheiro, sem
// "franquia" e sem culpa.

const PLANS: Plan[] = ['free', 'pro', 'studio']
const STATES: MeterState[] = ['ok', 'warning', 'economy', 'paused']

/** Uma lua coerente para cada estado (Grátis não tem econômico: pausa em 100%). */
function meterFor(plan: Plan, state: MeterState, overrides: Partial<UsageMeter> = {}): UsageMeter {
  const percent = state === 'ok' ? 23 : state === 'warning' ? 82 : 100
  return makeMeter({
    plan,
    state,
    percent,
    economyReserve: state === 'economy' ? 40 : null,
    paused: state === 'economy' ? ['site'] : state === 'paused' ? ['chat', 'voice', 'documents', 'site'] : [],
    carousels: plan === 'studio' ? { used: 7, limit: 20, premiumUsed: 2, premiumLimit: 5 } : null,
    parts:
      plan === 'free'
        ? [
            { key: 'chat', percent: Math.round(percent * 0.88), tiny: false },
            { key: 'voice', percent: percent - Math.round(percent * 0.88), tiny: false },
            { key: 'documents', percent: null, tiny: false },
            { key: 'site', percent: null, tiny: false },
          ]
        : makeMeter().parts,
    siteRead: plan === 'free' ? { firstIsFree: false, inPlan: false, percent: null } : { firstIsFree: false, inPlan: true, percent: plan === 'pro' ? 5 : 3 },
    ...overrides,
  })
}

/** Todos os textos que a lua pode mostrar ou dizer para uma lua. */
function allTexts(meter: UsageMeter): string[] {
  const label = moonLabel(meter)
  const lines = stateLines(meter)
  const reserve = reserveLine(meter)
  const site = siteReadLine(meter)
  const spoken = spokenAlert(meter)
  return [
    label?.long,
    label?.short,
    moonName(meter),
    moonHint(meter),
    composerNotice(meter).text,
    composerNotice(meter).link?.label,
    lines.status,
    lines.renew,
    lines.rest,
    lines.forecast,
    reserve ? `${reserve.label} ${reserve.value}` : null,
    bigNumber(meter).value,
    bigNumber(meter).caption,
    meterValueText(meter),
    footNote(meter),
    detailAction(meter).label,
    demoLine(meter, true),
    demoLine(meter, false),
    site?.text,
    site?.link?.label,
    spoken?.text,
    planChip(meter.plan),
    ...meter.parts.map((p) => `${PART_LABELS[p.key]} ${partValue(p)}`),
    ...carouselRows(meter).map((c) => `${c.label} ${c.value} ${c.spoken}`),
  ].filter((t): t is string => Boolean(t))
}

afterEach(() => forgetSpokenAlerts())

describe('a lua na caixa', () => {
  it('o rótulo ao lado: nada até 79%; "82%"; "Modo econômico" (estreito: "Econômico"); "Volta dia 1º"', () => {
    expect(moonLabel(meterFor('pro', 'ok'))).toBeNull()
    expect(moonLabel(meterFor('pro', 'warning'))).toEqual({ long: '82%', short: '82%' })
    expect(moonLabel(meterFor('pro', 'economy'))).toEqual({ long: 'Modo econômico', short: 'Econômico' })
    expect(moonLabel(meterFor('pro', 'paused'))).toEqual({ long: 'Volta dia 1º', short: 'Volta dia 1º' })
    expect(moonLabel(meterFor('free', 'paused'))?.long).toBe('Volta dia 1º')
  })

  it('"Volta dia 1º" sai da data de renovação ("dia 1º" no dia 1, o número nos outros)', () => {
    expect(resetLabel('2026-12-01')).toBe('dia 1º')
    expect(resetLabel('2027-01-01')).toBe('dia 1º')
    expect(resetLabel('2026-12-15')).toBe('dia 15')
  })

  it('o nome do botão começa pelo texto visível, em cada estado', () => {
    expect(moonName(meterFor('pro', 'ok'))).toBe('Uso do mês: 23%')
    expect(moonName(makeMeter({ percent: 0, tiny: true }))).toBe('Uso do mês: menos de 1%')
    expect(moonName(makeMeter({ percent: 0, tiny: false }))).toBe('Uso do mês: 0%')
    expect(moonName(meterFor('pro', 'warning'))).toBe('82% do mês usado, perto do limite')
    expect(moonName(meterFor('studio', 'economy'))).toBe('Modo econômico: o uso do mês encheu')
    expect(moonName(meterFor('pro', 'paused'))).toBe('Volta dia 1º: o uso do mês encheu')
    expect(moonName(meterFor('studio', 'paused'))).toBe('Volta dia 1º: o uso do mês encheu')
    expect(moonName(meterFor('free', 'paused'))).toBe('Volta dia 1º: o uso grátis do mês acabou')
    for (const plan of PLANS) {
      for (const state of STATES) {
        const meter = meterFor(plan, state)
        const label = moonLabel(meter)
        if (label) expect(moonName(meter).startsWith(label.long)).toBe(true)
      }
    }
  })

  it('a dica', () => {
    expect(moonHint(meterFor('pro', 'ok'))).toBe('23% do mês usado · renova dia 1º')
    expect(moonHint(meterFor('pro', 'warning'))).toBe('82% do mês usado · renova dia 1º')
    expect(moonHint(meterFor('pro', 'economy'))).toBe('Mês cheio · modo econômico até dia 1º')
    expect(moonHint(meterFor('pro', 'paused'))).toBe('Mês cheio · volto dia 1º')
  })

  it('o aviso no lugar do campo, por plano', () => {
    expect(composerNotice(meterFor('pro', 'paused'))).toEqual({
      text: 'Seu mês encheu. Eu volto a responder aqui em 1º de dezembro. Seus lembretes e avisos continuam.',
      link: { label: 'Ver planos', to: '/planos' },
    })
    expect(composerNotice(meterFor('studio', 'paused'))).toEqual({
      text: 'Seu mês encheu. Eu volto a responder aqui em 1º de dezembro. Seus lembretes, avisos e carrosséis continuam.',
      link: null,
    })
    expect(composerNotice(meterFor('free', 'paused'))).toEqual({
      text: 'O uso grátis deste mês acabou. Eu volto em 1º de dezembro.',
      link: { label: 'Conhecer o Pro', to: '/planos?plano=pro' },
    })
  })

  it('pausado troca o campo só fora da demonstração; na demonstração, só o microfone sai', () => {
    expect(composerPaused(meterFor('pro', 'paused'))).toBe(true)
    expect(composerPaused(meterFor('pro', 'paused', { demo: true }))).toBe(false)
    expect(composerPaused(meterFor('pro', 'economy'))).toBe(false)
    expect(composerPaused(null)).toBe(false)
    expect(voicePaused(meterFor('pro', 'paused', { demo: true }))).toBe(true)
    expect(voicePaused(meterFor('pro', 'economy'))).toBe(false)
  })

  it('no lugar de "Tentar de novo" depois de um envio com o mês cheio: Ver planos, Conhecer o Pro ou nada', () => {
    expect(blockedAction('pro')).toEqual({ label: 'Ver planos', to: '/planos' })
    expect(blockedAction('free')).toEqual({ label: 'Conhecer o Pro', to: '/planos?plano=pro' })
    expect(blockedAction('studio')).toBeNull()
  })
})

describe('o aviso falado', () => {
  it('80%, mês cheio e pausado, com a data', () => {
    expect(spokenAlert(meterFor('pro', 'ok'))).toBeNull()
    expect(spokenAlert(meterFor('pro', 'warning'))).toEqual({ step: 'warning', text: 'Já usamos 82% do mês. Renova em 1º de dezembro.' })
    expect(spokenAlert(meterFor('pro', 'economy'))).toEqual({ step: 'full', text: 'O mês encheu. Sigo no modo econômico até 1º de dezembro.' })
    expect(spokenAlert(meterFor('studio', 'paused'))?.text).toBe('O mês encheu. Volto a responder aqui em 1º de dezembro.')
    expect(spokenAlert(meterFor('free', 'paused'))?.text).toBe('O uso grátis deste mês acabou. Volto em 1º de dezembro.')
  })

  it('uma vez por limiar por mês, guardado no aparelho', () => {
    expect(takeSpokenAlert(meterFor('pro', 'warning'))).toBe('Já usamos 82% do mês. Renova em 1º de dezembro.')
    expect(takeSpokenAlert(meterFor('pro', 'warning', { percent: 85 }))).toBeNull()
    expect(takeSpokenAlert(meterFor('pro', 'economy'))).toBe('O mês encheu. Sigo no modo econômico até 1º de dezembro.')
    expect(takeSpokenAlert(meterFor('pro', 'economy'))).toBeNull()
    expect(takeSpokenAlert(meterFor('pro', 'paused'))).toBe('O mês encheu. Volto a responder aqui em 1º de dezembro.')
    expect(JSON.parse(localStorage.getItem('luvela-moon-said-v1') ?? '{}')).toEqual({
      period: '2026-11',
      said: ['warning', 'full', 'paused'],
    })
    // Mês novo: começa de novo.
    expect(takeSpokenAlert(meterFor('pro', 'warning', { period: '2026-12', resetsOn: '2027-01-01' }))).toBe(
      'Já usamos 82% do mês. Renova em 1º de janeiro.',
    )
  })

  it('chegar direto num limiar mais alto marca os de baixo (depois de uma troca de plano, nada se repete)', () => {
    expect(takeSpokenAlert(meterFor('free', 'paused'))).toBe('O uso grátis deste mês acabou. Volto em 1º de dezembro.')
    expect(takeSpokenAlert(meterFor('pro', 'warning'))).toBeNull()
    expect(takeSpokenAlert(meterFor('pro', 'economy'))).toBeNull()
  })

  it('sem armazenamento, a memória segura (duas caixas na tela não falam duas vezes)', () => {
    const setItem = Storage.prototype.setItem
    const getItem = Storage.prototype.getItem
    Storage.prototype.setItem = () => {
      throw new Error('bloqueado')
    }
    Storage.prototype.getItem = () => {
      throw new Error('bloqueado')
    }
    try {
      expect(takeSpokenAlert(meterFor('pro', 'warning'))).not.toBeNull()
      expect(takeSpokenAlert(meterFor('pro', 'warning'))).toBeNull()
    } finally {
      Storage.prototype.setItem = setItem
      Storage.prototype.getItem = getItem
    }
  })
})

describe('o detalhe', () => {
  it('o título, o chip e o número', () => {
    expect(planChip('free')).toBe('Plano Grátis')
    expect(planChip('pro')).toBe('Plano Pro')
    expect(planChip('studio')).toBe('Plano Studio')
    expect(bigNumber(meterFor('pro', 'ok'))).toEqual({ value: '23%', caption: 'do mês usado' })
    expect(bigNumber(meterFor('pro', 'economy'))).toEqual({ value: '100%', caption: 'mês cheio' })
    expect(bigNumber(makeMeter({ percent: 0, tiny: true }))).toEqual({ value: 'menos de 1%', caption: 'do mês usado' })
    expect(bigNumber(makeMeter({ percent: 99, state: 'warning' }))).toEqual({ value: '99%', caption: 'do mês usado' })
    expect(meterValueText(meterFor('pro', 'ok'))).toBe('23% do mês usado')
    expect(meterValueText(meterFor('pro', 'paused'))).toBe('Mês cheio')
  })

  it('as linhas de estado, por estado e plano', () => {
    expect(stateLines(meterFor('pro', 'ok'))).toEqual({ status: null, renew: 'Renova em 1º de dezembro.', rest: null, forecast: null })
    expect(stateLines(meterFor('pro', 'ok', { fillsAround: '2026-11-24' })).forecast).toBe(
      'Se continuar assim, enche por volta de 24 de novembro.',
    )
    // A previsão é só de `ok`.
    expect(stateLines(meterFor('pro', 'warning', { fillsAround: '2026-11-24' })).forecast).toBeNull()
    expect(stateLines(meterFor('pro', 'warning'))).toEqual({
      status: 'Perto do limite.',
      renew: 'Renova em 1º de dezembro.',
      rest: 'Se encher antes, eu sigo no modo econômico.',
      forecast: null,
    })
    expect(stateLines(meterFor('studio', 'warning')).rest).toBe('Se encher antes, eu sigo no modo econômico.')
    expect(stateLines(meterFor('free', 'warning')).rest).toBe('Se encher antes, eu paro até lá.')
    expect(stateLines(meterFor('pro', 'economy'))).toEqual({
      status: 'Modo econômico até 1º de dezembro.',
      renew: null,
      rest: 'Sigo respondendo, de um jeito mais simples. Ler o site de novo fica para lá.',
      forecast: null,
    })
    expect(stateLines(meterFor('studio', 'economy')).rest).toBe(
      'Sigo respondendo, de um jeito mais simples. Ler o site de novo fica para lá; criar carrosséis continua normal.',
    )
    expect(stateLines(meterFor('pro', 'paused'))).toEqual({
      status: 'Pausei as respostas até 1º de dezembro.',
      renew: null,
      rest: 'Seus lembretes e avisos continuam.',
      forecast: null,
    })
    expect(stateLines(meterFor('studio', 'paused')).status).toBe('Pausei as respostas até 1º de dezembro.')
    expect(stateLines(meterFor('free', 'paused'))).toEqual({
      status: 'O uso grátis deste mês acabou.',
      renew: null,
      rest: 'Eu volto em 1º de dezembro. No Pro, o mês tem bem mais espaço.',
      forecast: null,
    })
  })

  it('a reserva do modo econômico, só no econômico', () => {
    expect(reserveLine(meterFor('pro', 'economy'))).toEqual({ label: 'Reserva do modo econômico', value: '40% usada', percent: 40 })
    expect(reserveLine(meterFor('pro', 'ok'))).toBeNull()
    expect(reserveLine(meterFor('pro', 'paused'))).toBeNull()
  })

  it('as partes: Pedidos, Áudios, Notas fiscais e Leitura do site; "No Pro"; "menos de 1%"', () => {
    expect(Object.values(PART_LABELS)).toEqual(['Pedidos', 'Áudios', 'Notas fiscais', 'Leitura do site'])
    expect(partValue({ key: 'chat', percent: 29, tiny: false })).toBe('29%')
    expect(partValue({ key: 'site', percent: 0, tiny: true })).toBe('menos de 1%')
    expect(partValue({ key: 'site', percent: 0, tiny: false })).toBe('0%')
    expect(partValue({ key: 'documents', percent: null, tiny: false })).toBe('No Pro')
  })

  it('o Studio conta os carrosséis à parte', () => {
    expect(carouselRows(meterFor('studio', 'ok')).map((c) => `${c.label} · ${c.value}`)).toEqual([
      'Carrosséis · 7 de 20',
      'Capricho máximo · 2 de 5',
    ])
    expect(carouselRows(meterFor('pro', 'ok'))).toEqual([])
  })

  it('o rodapé só em ok e warning, mais curto no Grátis', () => {
    expect(footNote(meterFor('pro', 'ok'))).toBe('Pedidos simples usam pouco. Áudios, notas e leituras do site usam mais.')
    expect(footNote(meterFor('studio', 'warning'))).toBe('Pedidos simples usam pouco. Áudios, notas e leituras do site usam mais.')
    expect(footNote(meterFor('free', 'ok'))).toBe('Pedidos simples usam pouco. Áudios usam mais.')
    expect(footNote(meterFor('pro', 'economy'))).toBeNull()
    expect(footNote(meterFor('pro', 'paused'))).toBeNull()
  })

  it('a ação: link em ok, botão forte de 80% em diante, "Conhecer o Pro" no Grátis pausado, link discreto no Studio', () => {
    expect(detailAction(meterFor('pro', 'ok'))).toEqual({ label: 'Ver planos', to: '/planos', strong: false })
    expect(detailAction(meterFor('free', 'ok'))).toEqual({ label: 'Ver planos', to: '/planos', strong: false })
    for (const state of ['warning', 'economy', 'paused'] as const) {
      expect(detailAction(meterFor('pro', state))).toEqual({ label: 'Ver planos', to: '/planos', strong: true })
    }
    expect(detailAction(meterFor('free', 'warning'))).toEqual({ label: 'Ver planos', to: '/planos', strong: true })
    expect(detailAction(meterFor('free', 'paused'))).toEqual({ label: 'Conhecer o Pro', to: '/planos?plano=pro', strong: true })
    for (const state of STATES) {
      expect(detailAction(meterFor('studio', state))).toEqual({ label: 'Ver planos', to: '/planos', strong: false })
    }
  })

  it('na demonstração, uma linha a mais (com a voz ligada, os áudios contam)', () => {
    expect(demoLine(meterFor('pro', 'ok', { demo: true }), true)).toBe('No modo demonstração, só os áudios contam no seu mês.')
    expect(demoLine(meterFor('pro', 'ok', { demo: true }), false)).toBe('No modo demonstração, nada conta no seu mês.')
    expect(demoLine(meterFor('pro', 'ok'), true)).toBeNull()
  })
})

describe('Cérebro: ler o site', () => {
  it('a primeira leitura não conta; reler usa ~5% no Pro; no econômico, volta dia 1º; no Grátis, é do Pro', () => {
    expect(siteReadLine(meterFor('free', 'ok', { siteRead: { firstIsFree: true, inPlan: true, percent: null } }))).toEqual({
      text: 'A primeira leitura do site não conta no seu uso do mês.',
      link: null,
    })
    expect(siteReadLine(meterFor('pro', 'ok'))).toEqual({ text: 'Ler o site de novo usa cerca de 5% do seu mês.', link: null })
    expect(siteReadLine(meterFor('studio', 'ok'))?.text).toBe('Ler o site de novo usa cerca de 3% do seu mês.')
    expect(siteReadLine(meterFor('pro', 'economy'))?.text).toBe('Ler o site de novo volta em 1º de dezembro.')
    expect(siteReadLine(meterFor('free', 'ok'))).toEqual({
      text: 'Ler o site de novo faz parte do Pro.',
      link: { label: 'Conhecer o Pro', to: '/planos?plano=pro' },
    })
    // A primeira leitura nunca conta, nem com o mês cheio.
    expect(
      siteReadLine(meterFor('pro', 'paused', { siteRead: { firstIsFree: true, inPlan: true, percent: 5 } }))?.text,
    ).toBe('A primeira leitura do site não conta no seu uso do mês.')
    expect(siteReadLine(meterFor('pro', 'ok', { siteRead: { firstIsFree: false, inPlan: true, percent: 0 } }))?.text).toBe(
      'Ler o site de novo usa menos de 1% do seu mês.',
    )
  })
})

describe('Planos', () => {
  it('quanto uso o plano tem perto do Pro', () => {
    expect(usageVsLine(1.75)).toBe('Quase o dobro do uso do Pro')
    expect(usageVsLine(1.7)).toBe('Quase o dobro do uso do Pro')
    expect(usageVsLine(1.95)).toBe('O dobro do uso do Pro')
    expect(usageVsLine(2.4)).toBe('O dobro do uso do Pro')
    expect(usageVsLine(1.5)).toBe('1,5× o uso do Pro')
    expect(usageVsLine(1.25)).toBe('1,25× o uso do Pro')
    expect(usageVsLine(null)).toBeNull()
    expect(usageVsLine(undefined)).toBeNull()
  })

  it('a linha de uso de cada plano, no lugar de "N pedidos por mês"', () => {
    expect(planUsageLine({ id: 'free', usageVsPrevious: null })).toBe(
      'Conversa comigo por texto e áudio, com um uso por mês para me conhecer',
    )
    expect(planUsageLine({ id: 'pro', usageVsPrevious: null })).toBe(
      'Bem mais uso por mês que no Grátis, com uma IA mais capaz nas conversas',
    )
    expect(planUsageLine({ id: 'studio', usageVsPrevious: 1.75 })).toBe('Quase o dobro do uso do Pro')
  })

  it('as notas sob os cartões', () => {
    expect(usageNotes({ limit: 20, premium: 5 })).toEqual([
      'O uso do mês é o que você me pede: mensagens por texto ou áudio, sugestões de resposta, notas fiscais e leituras do site. Pedidos simples usam pouco; áudios, notas e leituras do site usam mais.',
      'Você acompanha na lua, ao lado da caixa de mensagem: ela enche conforme o uso e renova no dia 1º.',
      'Quando o mês enche, no Pro e no Studio eu sigo no modo econômico, com respostas mais simples, até o dia 1º; no Grátis, eu paro até lá.',
      'Os carrosséis do Studio contam à parte: 20 por mês, até 5 no capricho máximo.',
    ])
    expect(usageNotes(null)).toHaveLength(3)
  })
})

describe('a lua que chega do servidor é conferida antes de ir para a tela', () => {
  it('a lua da especificação (seção 6.2) passa igual', () => {
    const meter = makeMeter()
    expect(readMeter(meter)).toEqual(meter)
    const studio = makeMeter({
      plan: 'studio',
      state: 'economy',
      percent: 100,
      economyReserve: 40,
      paused: ['site'],
      carousels: { used: 7, limit: 20, premiumUsed: 2, premiumLimit: 5 },
      siteRead: { firstIsFree: false, inPlan: true, percent: 3 },
    })
    expect(readMeter(studio)).toEqual(studio)
    const free = makeMeter({
      plan: 'free',
      percent: 0,
      tiny: true,
      parts: [
        { key: 'chat', percent: 0, tiny: true },
        { key: 'voice', percent: 0, tiny: false },
        { key: 'documents', percent: null, tiny: false },
        { key: 'site', percent: null, tiny: false },
      ],
      siteRead: { firstIsFree: true, inPlan: true, percent: null },
      fillsAround: '2026-11-24',
      demo: true,
    })
    expect(readMeter(free)).toEqual(free)
  })

  it.each([
    ['nada', undefined],
    ['null', null],
    ['um texto', 'cheia'],
    ['uma lista', []],
    ['um objeto vazio', {}],
    ['sem o estado', { ...makeMeter(), state: undefined }],
    ['um estado que a tela não conhece', { ...makeMeter(), state: 'blocked' }],
    ['um plano que a tela não conhece', { ...makeMeter(), plan: 'enterprise' }],
    ['a porcentagem em texto', { ...makeMeter(), percent: '37' }],
    ['a porcentagem que não é número', { ...makeMeter(), percent: Number.NaN }],
    ['sem a data em que renova', { ...makeMeter(), resetsOn: undefined }],
    ['a data torta', { ...makeMeter(), resetsOn: 'amanhã' }],
  ])('sem o essencial (%s), não há lua: ela some em vez de derrubar a caixa', (_, value) => {
    expect(readMeter(value)).toBeNull()
  })

  it('o resto é arrumado: porcentagem inteira de 0 a 100, parte desconhecida fora, o que falta vira o valor neutro', () => {
    const read = readMeter({
      plan: 'pro',
      state: 'ok',
      percent: 37.9,
      resetsOn: '2026-12-01',
      parts: [{ key: 'chat', percent: 140, tiny: 1 }, { key: 'creation', percent: 3 }, 'x', { key: 'site', percent: '4' }],
      paused: ['site', 'everything'],
      carousels: { used: 7 },
      fillsAround: 'logo',
      economyReserve: '40',
    })
    expect(read).toEqual({
      plan: 'pro',
      period: '2026-12',
      resetsOn: '2026-12-01',
      percent: 37,
      tiny: false,
      state: 'ok',
      economyReserve: null,
      parts: [
        { key: 'chat', percent: 100, tiny: false },
        { key: 'site', percent: null, tiny: false },
      ],
      paused: ['site'],
      carousels: null,
      fillsAround: null,
      siteRead: { firstIsFree: false, inPlan: true, percent: null },
      demo: false,
    })
    expect(readMeter({ ...makeMeter(), percent: -3 })?.percent).toBe(0)
    expect(readMeter({ ...makeMeter(), percent: 250 })?.percent).toBe(100)
    // No Grátis, sem a informação da leitura do site, reler não é prometido.
    expect(readMeter({ ...makeMeter({ plan: 'free' }), siteRead: undefined })?.siteRead).toEqual({ firstIsFree: false, inPlan: false, percent: null })
  })

  it('todo texto sai inteiro de uma lua arrumada (nenhum "NaN", "undefined" ou "null" na tela)', () => {
    const read = readMeter({ plan: 'studio', state: 'paused', percent: 100, resetsOn: '2026-12-01' })
    expect(read).not.toBeNull()
    for (const text of allTexts(read as UsageMeter)) expect(text).not.toMatch(/NaN|undefined|null/)
  })
})

describe('nenhuma palavra proibida', () => {
  it('em nenhum texto, de nenhum estado, de nenhum plano (nem na demonstração)', () => {
    const texts = PLANS.flatMap((plan) =>
      STATES.flatMap((state) => [
        ...allTexts(meterFor(plan, state)),
        ...allTexts(meterFor(plan, state, { demo: true, fillsAround: '2026-11-24' })),
      ]),
    )
    texts.push(...usageNotes({ limit: 20, premium: 5 }), usageVsLine(1.75) ?? '', usageVsLine(1.5) ?? '')
    texts.push(...PLANS.map((id) => planUsageLine({ id, usageVsPrevious: id === 'studio' ? 1.75 : null }) ?? ''))
    expect(texts.length).toBeGreaterThan(100)
    for (const text of texts) {
      for (const word of FORBIDDEN_WORDS) expect(text, `"${text}" tem ${word}`).not.toMatch(word)
      // Nem "Pedidos à Mira" nem "à Luvela": a unidade é o uso do mês.
      expect(text).not.toMatch(/pedidos à/i)
    }
  })
})
