import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  launcherLabel,
  safeContext,
  showsLauncher,
  suggestionsFor,
  useAppInert,
  useIsDesktop,
  useKeyboardOpen,
  useSeenFlag,
} from './assistant'
import { SCREENS } from './screens'
import type { MiraContext } from './screens'

/** Troca o `matchMedia` do jsdom (que não tem um) por respostas fixas por media query. */
function stubMedia(matches: (query: string) => boolean) {
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => ({
      matches: matches(query),
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
    })),
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  document.getElementById('root')?.remove()
})

describe('onde a Íris flutua', () => {
  it('em todas as telas, menos no Início e no Chat (eles já têm a caixa)', () => {
    const shown = SCREENS.filter((s) => showsLauncher(s))

    expect(shown).toEqual(['conversas', 'criar', 'rotinas', 'cerebro', 'conexoes', 'planos', 'privacidade'])
    expect(showsLauncher(null)).toBe(false)
  })
})

describe('as sugestões do painel', () => {
  it('são as do plano para cada tela, no máximo 3', () => {
    expect(suggestionsFor('conexoes', 'free')).toContain('O que falta eu conectar?')
    expect(suggestionsFor('cerebro', 'free')).toEqual(['O que você ainda não sabe da empresa?'])
    expect(suggestionsFor('rotinas', 'pro')).toEqual(['Me lembre de pagar o freelancer'])
    expect(suggestionsFor('criar', 'studio')).toEqual(['Ideias de post para esta semana'])
    for (const screen of SCREENS) expect(suggestionsFor(screen, 'pro').length).toBeLessThanOrEqual(3)
  })

  it('em Planos, perguntam pelo próximo plano de quem está vendo', () => {
    expect(suggestionsFor('planos', 'free')).toEqual(['O que muda se eu passar para o Pro?'])
    expect(suggestionsFor('planos', 'pro')).toEqual(['O que muda se eu passar para o Studio?'])
    expect(suggestionsFor('planos', 'studio')).toEqual(['O que o meu plano inclui?'])
  })

  it('só pedem o que eu respondo de verdade: nada de quem espera resposta, que eu não vejo', () => {
    const all = SCREENS.flatMap((s) => suggestionsFor(s, 'pro'))

    expect(all.join(' ')).not.toMatch(/esperando resposta/i)
    // Nenhuma anota um fato com um toque (um fato errado entraria no Cérebro).
    expect(all.join(' ')).not.toMatch(/\banota\b/i)
    expect(suggestionsFor(null, 'pro')).toEqual([])
  })
})

describe('o contexto que vai ao servidor', () => {
  it('a coisa aberta vai quando o id tem o formato que o servidor aceita', () => {
    const ok: MiraContext[] = [
      { screen: 'conexoes', entityType: 'connector', entityId: 'whatsapp' },
      { screen: 'cerebro', entityType: 'fact', entityId: '12' },
      { screen: 'cerebro', entityType: 'layer', entityId: 'finance' },
      { screen: 'chat', entityType: 'thread', entityId: '3f2a1c9e-8d7b-4c6a-9e5f-1a2b3c4d5e6f' },
      { screen: 'planos', entityType: 'plan', entityId: 'studio' },
    ]
    for (const context of ok) expect(safeContext(context)).toEqual(context)
  })

  it('um id estranho não vai: vai só a tela (o servidor recusaria a mensagem inteira)', () => {
    expect(safeContext({ screen: 'conexoes', entityType: 'connector', entityId: 'telegram' })).toEqual({ screen: 'conexoes' })
    expect(safeContext({ screen: 'cerebro', entityType: 'fact', entityId: '0' })).toEqual({ screen: 'cerebro' })
    expect(safeContext({ screen: 'chat', entityType: 'thread', entityId: 'novo' })).toEqual({ screen: 'chat' })
    expect(safeContext({ screen: 'rotinas', entityType: 'automation', entityId: 'x'.repeat(80) })).toEqual({ screen: 'rotinas' })
    expect(safeContext({ screen: 'inicio' })).toEqual({ screen: 'inicio' })
  })
})

describe('os nomes dos botões', () => {
  const base = { count: 0, unread: false, waiting: false, failed: false, mode: 'Pensando a fundo' }

  it('a Íris diz o que faz e, depois, o estado', () => {
    expect(launcherLabel(base)).toBe('Falar com a Luvela')
    expect(launcherLabel({ ...base, count: 2 })).toBe('Falar com a Luvela · 2 avisos')
    expect(launcherLabel({ ...base, waiting: true })).toBe('Falar com a Luvela · Pensando a fundo…')
    expect(launcherLabel({ ...base, unread: true, count: 1 })).toBe('Falar com a Luvela · tenho uma resposta para você · 1 aviso')
    expect(launcherLabel({ ...base, failed: true, waiting: true })).toBe('Falar com a Luvela · Não consegui agora. Tento de novo?')
  })
})

describe('o aparelho', () => {
  it('sem matchMedia, vale o computador', () => {
    const { result } = renderHook(() => useIsDesktop())

    expect(result.current).toBe(true)
  })

  it('abaixo de 768 px, é o celular', () => {
    stubMedia((q) => q !== '(min-width: 768px)')
    const { result } = renderHook(() => useIsDesktop())

    expect(result.current).toBe(false)
  })

  it('o teclado conta como aberto num aparelho de toque com um campo de texto em foco', () => {
    stubMedia((q) => q === '(pointer: coarse)')
    const input = document.body.appendChild(document.createElement('textarea'))
    const button = document.body.appendChild(document.createElement('button'))
    const { result } = renderHook(() => useKeyboardOpen())
    expect(result.current).toBe(false)

    act(() => input.focus())
    expect(result.current).toBe(true)

    act(() => button.focus())
    expect(result.current).toBe(false)
    input.remove()
    button.remove()
  })

  it('no computador, focar um campo não é teclado aberto', () => {
    stubMedia(() => false)
    const input = document.body.appendChild(document.createElement('input'))
    const { result } = renderHook(() => useKeyboardOpen())

    act(() => input.focus())

    expect(result.current).toBe(false)
    input.remove()
  })

  it('uma folha aberta (o app inerte) é percebida na hora', async () => {
    const root = document.body.appendChild(Object.assign(document.createElement('div'), { id: 'root' }))
    const { result } = renderHook(() => useAppInert())
    expect(result.current).toBe(false)

    await act(async () => root.setAttribute('inert', ''))
    expect(result.current).toBe(true)

    await act(async () => root.removeAttribute('inert'))
    expect(result.current).toBe(false)
  })

  it('o "já vi" fica guardado no aparelho', () => {
    const first = renderHook(() => useSeenFlag('teste-visto'))
    expect(first.result.current[0]).toBe(false)

    act(() => first.result.current[1]())
    expect(first.result.current[0]).toBe(true)

    const again = renderHook(() => useSeenFlag('teste-visto'))
    expect(again.result.current[0]).toBe(true)
  })

  it('sem armazenamento local, o "já vi" vale só nesta visita', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('bloqueado')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('bloqueado')
    })
    const { result } = renderHook(() => useSeenFlag('teste-bloqueado'))

    act(() => result.current[1]())

    expect(result.current[0]).toBe(true)
    vi.restoreAllMocks()
  })
})
