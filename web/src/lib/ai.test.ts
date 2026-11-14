import { describe, expect, it } from 'vitest'
import { makeMe, makeMeter } from '../test/fixtures'
import { chatLabel, chatTier } from './ai'

describe('o modo da conversa com o dono', () => {
  it('no Grátis e no modo econômico, a resposta rápida; nos pagos, pensar a fundo', () => {
    expect(chatTier(makeMe({ plan: 'free' }))).toBe('reply')
    expect(chatTier(makeMe({ plan: 'pro' }))).toBe('deep')
    expect(chatTier(makeMe({ plan: 'pro' }), makeMeter({ state: 'warning', percent: 90 }))).toBe('deep')
    expect(chatTier(makeMe({ plan: 'pro' }), makeMeter({ state: 'economy', percent: 100 }))).toBe('reply')
    expect(chatTier(makeMe({ plan: 'studio' }), makeMeter({ plan: 'studio', state: 'economy', percent: 100 }))).toBe('reply')
    expect(chatTier(makeMe({ plan: 'studio' }), null)).toBe('deep')
  })

  it('o rótulo da espera: "Resposta rápida" no econômico', () => {
    expect(chatLabel(makeMe({ plan: 'pro' }), makeMeter({ state: 'economy', percent: 100 }))).toBe('Resposta rápida')
    expect(chatLabel(makeMe({ plan: 'pro' }))).toBe('Pensando a fundo')
  })
})
