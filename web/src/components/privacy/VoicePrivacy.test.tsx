// A seção "Voz" de Privacidade e segurança: diz só o que o código faz, com a voz ligada ou desligada.
import { screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Privacy } from '../../pages/Privacy'
import type { Me } from '../../lib/types'
import { mockApi } from '../../test/api'
import { makeMe } from '../../test/fixtures'
import { renderAt } from '../../test/utils'

const state = vi.hoisted(() => ({ me: null as Me | null }))

vi.mock('../../lib/store', () => ({
  useStore: () => ({
    me: state.me,
    brain: [],
    connectors: [],
    logOutEverywhere: () => Promise.resolve(),
    deleteAccount: () => Promise.resolve(),
  }),
}))

function open(me: Me) {
  state.me = me
  mockApi({ 'GET /api/activity': { body: { items: [] } } })
  renderAt(<Privacy />, '/privacidade')
  return screen.getByRole('region', { name: 'Voz' })
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Privacidade › Voz', () => {
  it('fica entre as conexões e o histórico', () => {
    open(makeMe())

    const titles = screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)
    expect(titles.indexOf('Voz')).toBe(titles.indexOf('Conexões e permissões') + 1)
    expect(titles.indexOf('Histórico')).toBe(titles.indexOf('Voz') + 1)
  })

  it('com a voz desligada, diz que não usa o microfone', () => {
    const section = open(makeMe({ voice: { enabled: false, maxSeconds: 60, provider: null } }))

    expect(within(section).getByText(/A voz ainda não está ligada, então eu não uso o microfone/)).toBeInTheDocument()
    expect(within(section).queryByText(/Deepgram/)).not.toBeInTheDocument()
  })

  it('sem a informação da voz (servidor antigo), conta como desligada', () => {
    const section = open(makeMe())

    expect(within(section).getByText(/A voz ainda não está ligada/)).toBeInTheDocument()
  })

  it('com a voz ligada, conta para onde vai o áudio e que ele não fica guardado', () => {
    const section = open(makeMe({ voice: { enabled: true, maxSeconds: 60, provider: 'Deepgram' } }))
    const text = section.textContent ?? ''

    expect(text).toContain('O microfone só fica ligado enquanto você grava, até 1 minuto por áudio.')
    expect(text).toContain('A gravação vai para a Deepgram, o serviço que transforma a fala em texto.')
    expect(text).toContain('Eu peço para o seu áudio não ser usado para melhorar os modelos de lá.')
    expect(text).toContain('Eu não guardo o áudio: ele só existe enquanto vira texto.')
    expect(text).toContain('quantos segundos de voz você usou no mês')
    expect(text).toContain('Eu não reconheço ninguém pela voz e não uso seus áudios para treinar nada.')
    expect(text).toContain('Para tirar a permissão do microfone, use as configurações do navegador.')
  })

  it('o limite por áudio e o transcritor vêm do servidor', () => {
    const section = open(makeMe({ voice: { enabled: true, maxSeconds: 30, provider: null } }))
    const text = section.textContent ?? ''

    expect(text).toContain('até 30 segundos por áudio')
    expect(text).toContain('A gravação vai para o serviço que transforma a fala em texto.')
  })
})
