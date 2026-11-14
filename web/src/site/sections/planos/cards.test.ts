import { describe, expect, it } from 'vitest'
import { tokensOf } from '../../brand'
import { PLANS_CATALOG, START_LINE, USAGE_NOTE, formatPrice, paidPrices, planCards, plansSub, usageVsLine } from './cards'
import type { PlansCatalog } from './cards'

// O texto dos cartões de Planos (spec v2, 2.7): os números vêm do catálogo, o uso do mês vem em palavras.

const plan = (id: string, name: string, monthlyCents: number, extra: Partial<PlansCatalog['plans'][number]> = {}): PlansCatalog['plans'][number] => ({
  id,
  name,
  monthlyCents,
  annualCents: monthlyCents * 10,
  limits: {},
  usageVsPrevious: null,
  ...extra,
})

const catalog = (overrides: Partial<PlansCatalog> = {}): PlansCatalog => ({
  annualMonthsFree: 2,
  founderMonths: 12,
  plans: [plan('free', 'Grátis', 0), plan('pro', 'Pro', 9700), plan('studio', 'Studio', 19700, { limits: { carousels: 20, carousels_premium: 5 }, usageVsPrevious: 1.75 })],
  ...overrides,
})

describe('planCards (com o catálogo de verdade)', () => {
  const cards = planCards()

  it('três cartões, na ordem, com os preços do catálogo', () => {
    expect(cards.map((c) => [c.id, c.name, c.price, c.perMonth])).toEqual([
      ['free', 'Grátis', 'R$ 0', false],
      ['pro', 'Pro', 'R$ 97', true],
      ['studio', 'Studio', 'R$ 197', true],
    ])
    expect(cards.map((c) => c.annual)).toEqual([null, 'ou R$ 970 por ano (2 meses grátis)', 'ou R$ 1.970 por ano (2 meses grátis)'])
    expect(cards.map((c) => c.phrase)).toEqual(['Para conhecer a Luvela', 'A Luvela cuidando da sua empresa', 'Para aparecer mais nas redes'])
  })

  it('os itens de cada plano são os da spec, no presente', () => {
    expect(cards[0].features).toEqual([
      'Conversa por texto e áudio, com um limite de uso por mês para conhecer a Luvela',
      'Cérebro montado a partir do seu site',
      'Lembretes e avisos: ela fica de olho e te conta o que importa',
    ])
    expect(cards[1].features).toEqual([
      'Tudo do Grátis',
      'Bem mais uso por mês que no Grátis, com uma IA mais capaz nas conversas',
      'Atendimento aos seus clientes no WhatsApp',
      'Agenda e cobranças no Pix, sempre com o seu ok',
      'Leitura de notas fiscais e pacote para o contador',
    ])
    expect(cards[2].features).toEqual([
      'Tudo do Pro',
      'Quase o dobro do uso do Pro',
      'Criar: 20 carrosséis por mês, com legenda e hashtags prontas para postar',
      'Capricho máximo: a IA mais capaz em até 5 deles',
      'Seu perfil no Google e no Instagram em dia',
    ])
  })

  it('nenhuma contagem de pedidos ou de atendimentos, nenhuma porcentagem, nenhum estado de lançamento, nenhum marcador sobrando', () => {
    const all = [...cards.flatMap((c) => [c.name, c.price, c.annual ?? '', c.phrase, ...c.features]), plansSub(), USAGE_NOTE, START_LINE].join('\n')
    expect(all).not.toMatch(/pedidos|atendimentos por mês|\b400\b|\b800\b|3\.000|5\.000/i)
    expect(all).not.toMatch(/\d\s?%/)
    expect(all).not.toMatch(/em breve|em teste|assinatura/i)
    expect(tokensOf(all)).toEqual([])
    // Os cartões não têm botão: o texto do cartão não carrega ação nenhuma.
    for (const card of cards) expect(Object.keys(card)).not.toContain('cta')
  })

  it('o catálogo traz o que os cartões leem (plans.json regenerado)', () => {
    expect(PLANS_CATALOG.plans.map((p) => p.id)).toEqual(['free', 'pro', 'studio'])
    expect(PLANS_CATALOG.plans.map((p) => p.usageVsPrevious)).toEqual([null, null, 1.75])
  })
})

describe('planCards (catálogos diferentes)', () => {
  it('sem meses grátis no anual, a linha do anual some', () => {
    expect(planCards(catalog({ annualMonthsFree: 0 })).map((c) => c.annual)).toEqual([null, null, null])
  })

  it('a linha de uso do Studio acompanha a relação do catálogo e some quando ela não existe', () => {
    const line = (ratio: number | null) =>
      planCards(catalog({ plans: [plan('free', 'Grátis', 0), plan('pro', 'Pro', 9700), plan('studio', 'Studio', 19700, { usageVsPrevious: ratio })] }))[2].features
    expect(line(2)).toEqual(['Tudo do Pro', 'O dobro do uso do Pro', 'Seu perfil no Google e no Instagram em dia'])
    expect(line(1.5)[1]).toBe('1,5× o uso do Pro')
    expect(line(null)).toEqual(['Tudo do Pro', 'Seu perfil no Google e no Instagram em dia'])
  })

  it('os carrosséis saem dos limites; sem o capricho máximo, a linha dele não entra', () => {
    const features = planCards(
      catalog({ plans: [plan('free', 'Grátis', 0), plan('pro', 'Pro', 9700), plan('studio', 'Studio', 19700, { limits: { carousels: 30, carousels_premium: 0 } })] }),
    )[2].features
    expect(features).toContain('Criar: 30 carrosséis por mês, com legenda e hashtags prontas para postar')
    expect(features.join(' ')).not.toContain('Capricho máximo')
  })

  it('um plano desconhecido no catálogo não vira cartão', () => {
    expect(planCards(catalog({ plans: [plan('free', 'Grátis', 0), plan('enterprise', 'Empresas', 99900)] })).map((c) => c.id)).toEqual(['free'])
  })
})

describe('usageVsLine (a mesma regra do app)', () => {
  it('1,95 ou mais é "O dobro"; 1,7 ou mais é "Quase o dobro"; abaixo, "N× o uso"', () => {
    expect(usageVsLine(1.75, 'Pro')).toBe('Quase o dobro do uso do Pro')
    expect(usageVsLine(1.7, 'Pro')).toBe('Quase o dobro do uso do Pro')
    expect(usageVsLine(1.95, 'Pro')).toBe('O dobro do uso do Pro')
    expect(usageVsLine(1.69, 'Pro')).toBe('1,7× o uso do Pro')
    expect(usageVsLine(1.25, 'Pro')).toBe('1,3× o uso do Pro')
  })
})

describe('textos da seção', () => {
  it('o subtítulo usa os números do catálogo', () => {
    expect(plansSub()).toBe('Preços por mês, em reais. No anual, 2 meses grátis. Quem assina primeiro fica com o preço de fundador por 12 meses.')
    expect(plansSub(catalog({ annualMonthsFree: 0, founderMonths: 0 }))).toBe('Preços por mês, em reais.')
  })

  it('a nota do uso do mês é a da spec', () => {
    expect(USAGE_NOTE).toBe(
      'Cada plano tem um limite de uso por mês, que você acompanha numa lua ao lado da caixa de mensagem. Quando enche, o Pro e o Studio seguem no modo econômico até o dia 1º; o Grátis para até lá.',
    )
  })

  it('formatPrice e paidPrices', () => {
    expect(formatPrice(0)).toBe('R$ 0')
    expect(formatPrice(9700)).toBe('R$ 97')
    expect(formatPrice(197000)).toBe('R$ 1.970')
    expect(formatPrice(4990)).toBe('R$ 49,90')
    expect(paidPrices()).toEqual({ pro: 'R$ 97', studio: 'R$ 197' })
  })
})
