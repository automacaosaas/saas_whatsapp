import { describe, expect, it } from 'vitest'
import { pickRoutineSuggestions, routineSuggestions } from './suggestions'
import type { RoutineSuggestion } from './suggestions'
import type { Connector, ConnectorId } from './types'

function connector(id: ConnectorId, overrides: Partial<Connector> = {}): Connector {
  return {
    id,
    name: id,
    description: '',
    feeds: '',
    connected: false,
    permission: 'read',
    proOnly: false,
    comingSoon: false,
    ...overrides,
  }
}

const idea = (id: string, channel: ConnectorId): RoutineSuggestion => ({
  id,
  title: id,
  schedule: 'Todo dia',
  prompt: `Pedido ${id}`,
  channel,
})

describe('rotinas prontas', () => {
  it('cada ideia tem nome curto, agenda em palavras e o pedido completo para o chat', () => {
    expect(routineSuggestions.length).toBeGreaterThanOrEqual(3)
    for (const s of routineSuggestions) {
      expect(s.title.length).toBeLessThanOrEqual(32)
      expect(s.schedule).not.toBe('')
      expect(s.prompt.length).toBeGreaterThan(s.title.length)
    }
    expect(new Set(routineSuggestions.map((s) => s.id)).size).toBe(routineSuggestions.length)
  })

  it('não promete o que ainda não existe: nada de "já envio" nem de avaliações do Google', () => {
    for (const s of routineSuggestions) {
      const text = `${s.title} ${s.schedule} ${s.prompt}`
      expect(text).not.toMatch(/avalia/i)
      expect(text).not.toMatch(/já (envio|cobro|mando|lembro)/i)
    }
  })

  it('mostra no máximo 3, primeiro as do canal que já está conectado', () => {
    const all = [idea('a', 'google_maps'), idea('b', 'whatsapp'), idea('c', 'google_maps'), idea('d', 'whatsapp')]
    const picked = pickRoutineSuggestions([connector('whatsapp', { connected: true })], 3, all)

    expect(picked.map((s) => s.id)).toEqual(['b', 'd', 'a'])
  })

  it('sem conexões carregadas, segue a ordem da lista', () => {
    expect(pickRoutineSuggestions([]).map((s) => s.id)).toEqual(routineSuggestions.slice(0, 3).map((s) => s.id))
  })

  it('deixa de fora o canal que ainda não existe', () => {
    const all = [idea('a', 'instagram'), idea('b', 'whatsapp')]
    const picked = pickRoutineSuggestions([connector('instagram', { comingSoon: true })], 3, all)

    expect(picked.map((s) => s.id)).toEqual(['b'])
  })

  it('respeita um limite menor (a aba Rotinas do Início pode mostrar menos)', () => {
    expect(pickRoutineSuggestions([], 1)).toHaveLength(1)
    expect(pickRoutineSuggestions([], 0)).toHaveLength(0)
  })
})
