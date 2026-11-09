import { act, renderHook } from '@testing-library/react'
import { createElement } from 'react'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { makeMe, makeNotice } from '../test/fixtures'
import { companyProfileFailed, forgetCompanyProfile, rememberCompanyProfile } from './company'
import {
  FIRST_USE_NOTICES,
  cardShows,
  dismissFirstSteps,
  firstStepsDismissed,
  useFirstStepsCard,
  useNoticeCount,
  visibleNotices,
} from './firstSteps'
import { NEW_CHAT_PATH, newChatState } from './newChat'
import type { CompanyProfile, Me } from './types'

const state = vi.hoisted(() => ({ me: null as Me | null }))
vi.mock('./store', () => ({ useStore: () => state }))

const notices = [
  makeNotice({ id: '1', kind: 'welcome' }),
  makeNotice({ id: '2', kind: 'reminder' }),
  makeNotice({ id: '3', kind: 'brain_thin' }),
  makeNotice({ id: '4', kind: 'whatsapp_missing' }),
  makeNotice({ id: '5', kind: 'usage_warning' }),
]

function profile(done: number, segment: CompanyProfile['segment'] = 'servicos'): CompanyProfile {
  return {
    segment,
    segmentLabel: segment ? 'Serviços e autônomos' : null,
    guess: null,
    segments: [],
    firstSteps: { segment: segment ?? 'generico', segmentLabel: '', done, total: 3, steps: [] },
  }
}

const at = (path: string) =>
  function Wrapper({ children }: { children: ReactNode }) {
    return createElement(
      MemoryRouter,
      { initialEntries: [path], future: { v7_startTransition: true, v7_relativeSplatPath: true } },
      children,
    )
  }

const EMAIL = 'luiz@exemplo.com'

beforeEach(() => {
  localStorage.clear()
  state.me = makeMe()
})

afterEach(() => forgetCompanyProfile())

describe('os avisos com o cartão "Primeiros passos"', () => {
  it('os de primeiro uso saem só enquanto o cartão aparece', () => {
    expect([...FIRST_USE_NOTICES].sort()).toEqual(['brain_thin', 'welcome', 'whatsapp_missing'])
    expect(visibleNotices(notices, true).map((n) => n.id)).toEqual(['2', '5'])
    expect(visibleNotices(notices, false)).toBe(notices)
  })

  it('o cartão aparece com o ramo por escolher ou com algum passo faltando', () => {
    expect(cardShows(profile(0, null))).toBe(true)
    expect(cardShows(profile(3, null))).toBe(true)
    expect(cardShows(profile(2))).toBe(true)
    expect(cardShows(profile(3))).toBe(false)
  })

  it('o Início decide na hora, com o perfil guardado: nada aparece para sumir logo depois', () => {
    rememberCompanyProfile(EMAIL, profile(1))
    const card = renderHook(() => useFirstStepsCard(), { wrapper: at('/') })
    // Já no primeiro render (sem esperar efeito nem resposta): o cartão aparece.
    expect(card.result.current).toBe(true)

    act(() => rememberCompanyProfile(EMAIL, profile(3)))
    expect(card.result.current).toBe(false)
  })

  it('o perfil de outra conta não vale, e enquanto o perfil não chega os avisos de primeiro uso esperam', () => {
    rememberCompanyProfile('outra@exemplo.com', profile(3))
    const card = renderHook(() => useFirstStepsCard(), { wrapper: at('/') })
    expect(card.result.current).toBe(true)

    // A busca falhou: o Início não espera mais pelo cartão.
    act(() => companyProfileFailed(EMAIL))
    expect(card.result.current).toBe(false)
  })

  it('"Agora não" vale na hora para todo o app, e fica guardado nesta conta', () => {
    rememberCompanyProfile(EMAIL, profile(1))
    const card = renderHook(() => useFirstStepsCard(), { wrapper: at('/') })
    expect(card.result.current).toBe(true)

    act(() => dismissFirstSteps(EMAIL))
    expect(card.result.current).toBe(false)
    expect(firstStepsDismissed(EMAIL)).toBe(true)
    expect(localStorage.getItem(`mira-first-steps-dismissed:${EMAIL}`)).toBe('1')
  })

  it('a pílula conta a mesma lista no Início e volta a contar tudo nas outras telas', () => {
    rememberCompanyProfile(EMAIL, profile(1))
    expect(renderHook(() => useNoticeCount(notices), { wrapper: at('/') }).result.current).toBe(2)
    expect(renderHook(() => useNoticeCount(notices), { wrapper: at('/rotinas') }).result.current).toBe(5)

    act(() => rememberCompanyProfile(EMAIL, profile(3)))
    expect(renderHook(() => useNoticeCount(notices), { wrapper: at('/') }).result.current).toBe(5)
  })

  it('sem avisos carregados, a pílula não inventa número', () => {
    expect(renderHook(() => useNoticeCount(undefined), { wrapper: at('/') }).result.current).toBeUndefined()
  })
})

describe('abrir uma conversa nova com um pedido', () => {
  it('o "por voz" só vai quando o texto veio de um áudio', () => {
    expect(NEW_CHAT_PATH).toBe('/chat/novo')
    expect(newChatState('Oi')).toEqual({ text: 'Oi' })
    expect(newChatState('Oi', { via: 'text' })).toEqual({ text: 'Oi' })
    expect(newChatState('Oi', { via: 'voice' })).toEqual({ text: 'Oi', via: 'voice' })
  })
})
