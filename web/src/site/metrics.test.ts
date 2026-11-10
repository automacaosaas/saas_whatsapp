import { describe, expect, it } from 'vitest'
import { SITE_METRICS, readMetrics } from './data/metrics'
import type { SiteMetric } from './data/metrics'
import {
  NO_NUMBERS_TEXT,
  audioTest,
  howWeMeasured,
  longDate,
  numberCards,
  proofChip,
  responseTest,
  s1Caption,
  s2Caption,
  spokenValue,
} from './metrics'

// Os números do site como as seções usam (docs/MIRA_SITE.md, seção 10): tudo sai de metrics.json; o que falta some
// junto (cartão, ficha, barra de tempo e a frase de "teste").

const resposta = SITE_METRICS.find((m) => m.id === 'resposta') as SiteMetric
const audio = SITE_METRICS.find((m) => m.id === 'audio') as SiteMetric

describe('os cartões do 04', () => {
  it('um cartão por número que pode aparecer, na ordem do arquivo, com âncora e nota', () => {
    const cards = numberCards()
    expect(cards.map((c) => c.metric.id)).toEqual(['resposta', 'audio', 'nota-xml'])
    expect(cards.map((c) => c.anchor)).toEqual(['numero-resposta', 'numero-audio', 'numero-nota-xml'])
    expect(cards.map((c) => c.chart)).toEqual(['timeline', 'wave', 'xml'])
    expect(cards[0].footnote).toBe('Teste interno · 9 nov 2026 · plano Studio · 1 medição')
    expect(cards[1].footnote).toBe('Teste interno · 9 nov 2026 · 1 áudio')
    expect(cards[2].footnote).toBe('Como funciona: leitura direta do arquivo, sem IA')
  })

  it('um número sem gráfico conhecido aparece sem gráfico', () => {
    const extra: SiteMetric = { ...resposta, id: 'outro' }
    expect(numberCards([extra])[0].chart).toBeNull()
  })

  it('o leitor de tela ouve o número por extenso, sem o "~"', () => {
    expect(spokenValue(resposta)).toBe('cerca de 7 segundos')
    expect(spokenValue(audio)).toBe('7 segundos')
    expect(spokenValue({ ...audio, value: 1 })).toBe('1 segundo')
    expect(spokenValue(SITE_METRICS[2])).toBe('na hora')
  })
})

describe('as fichas de prova e as legendas das cenas', () => {
  it('saem do número medido (nada escrito à mão)', () => {
    expect(proofChip('resposta')).toEqual({ label: 'Teste interno: ~7 s do pedido aos recibos', href: '#numeros' })
    expect(proofChip('audio')).toEqual({ label: 'Teste interno: áudio de 7 s entendido certo', href: '#numeros' })
    expect(responseTest()).toEqual({ seconds: 7, display: '~7 s', date: '9 nov 2026' })
    expect(audioTest()).toEqual({ seconds: 7, display: '0:07', date: '9 nov 2026' })
    expect(s1Caption()).toBe(
      'Simulação de um teste interno de 9 nov 2026. O recibo do lembrete e o tempo são do teste; o horário da clínica é um exemplo.',
    )
    expect(s2Caption()).toBe('O áudio de 7 s entendido certo é do teste interno de 9 nov 2026; a frase é um exemplo.')
  })

  it('sem o número, a ficha some e a cena vira um exemplo comum', () => {
    expect(proofChip('resposta', [])).toBeNull()
    expect(proofChip('audio', [audio])).not.toBeNull()
    expect(proofChip('audio', [resposta])).toBeNull()
    expect(responseTest([])).toBeNull()
    expect(s1Caption([])).toBe('Exemplo do app. Os recibos seguem o formato do app.')
    expect(s2Caption([])).not.toMatch(/teste/i)
  })

  it('um "fato" (sem medição) nunca vira ficha de teste', () => {
    const fact: SiteMetric = { ...SITE_METRICS[2], id: 'resposta' }
    expect(responseTest([fact])).toBeNull()
  })
})

describe('o "Como medimos"', () => {
  it('é montado da data, do plano e de quantas medições', () => {
    expect(howWeMeasured()).toBe(
      'Medimos no nosso ambiente de teste, com a IA do plano Studio, em 9 de novembro de 2026: do envio da mensagem até os recibos aparecerem na tela do app. Foi uma medição de cada; o tempo muda com a internet e com o tamanho do pedido. Quando medirmos mais, atualizamos aqui.',
    )
  })

  it('com mais medições, não diz "uma de cada"', () => {
    expect(howWeMeasured([{ ...resposta, samples: 12 }])).toContain('Cada nota diz quantas medições entraram')
  })

  it('com datas diferentes, não afirma uma data só', () => {
    expect(howWeMeasured([resposta, { ...audio, measuredOn: '2026-11-20' }])).not.toMatch(/ em \d/)
  })

  it('sem nenhuma medição, não há texto (o 04 mostra o aviso)', () => {
    expect(howWeMeasured([])).toBeNull()
    expect(howWeMeasured([SITE_METRICS[2]])).toBeNull()
    expect(NO_NUMBERS_TEXT).not.toMatch(/\d/)
  })

  it('a data por extenso', () => {
    expect(longDate('2026-11-09')).toBe('9 de novembro de 2026')
    expect(longDate('2026-02-30')).toBeNull()
  })
})

describe('plano B seguro', () => {
  it('arquivo estragado ou de outra versão: nenhum número (nada de valor fixo no código)', () => {
    expect(readMetrics({ version: 2, metrics: [] })).toEqual([])
    expect(readMetrics(null)).toEqual([])
    expect(numberCards(readMetrics({ version: 1, metrics: [{ id: 'x' }] }))).toEqual([])
  })
})
