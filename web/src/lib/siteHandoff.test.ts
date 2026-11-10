import { describe, expect, it, vi } from 'vitest'
import { NEW_CHAT_PATH } from './newChat'
import { SIGN_IN_PATH, SIGN_UP_PATH, START_PATH, authModeForPath, goToSite, pathForAuthMode, signedInTarget } from './siteHandoff'

describe('passagem entre o site e o app', () => {
  it('o modo da tela de entrar sai do endereço', () => {
    expect(authModeForPath(SIGN_UP_PATH)).toBe('signup')
    expect(authModeForPath('/criar-conta/')).toBe('signup')
    expect(authModeForPath(SIGN_IN_PATH)).toBe('login')
    expect(authModeForPath('/Entrar')).toBe('login')
    // O app instalado abre em /inicio: quem abre o app instalado já tem conta.
    expect(authModeForPath(START_PATH)).toBe('login')
    expect(authModeForPath('/')).toBeUndefined()
    expect(authModeForPath('/cerebro')).toBeUndefined()
    expect(pathForAuthMode('signup')).toBe('/criar-conta')
    expect(pathForAuthMode('login')).toBe('/entrar')
  })

  it('com o pedido do site, a conversa nova com ele; sem, o Início', () => {
    const take = vi.fn(() => 'Me lembre de pagar o freelancer sexta às 9h')
    expect(signedInTarget(take)).toEqual({ to: NEW_CHAT_PATH, state: { text: 'Me lembre de pagar o freelancer sexta às 9h' } })
    expect(take).toHaveBeenCalledOnce()
    expect(signedInTarget(() => null)).toEqual({ to: '/' })
  })

  it('o pedido de verdade sai do sessionStorage uma vez só', () => {
    sessionStorage.setItem('site:prompt', JSON.stringify({ v: 1, text: 'Anote nosso horário', at: new Date().toISOString() }))
    expect(signedInTarget()).toEqual({ to: NEW_CHAT_PATH, state: { text: 'Anote nosso horário' } })
    expect(sessionStorage.getItem('site:prompt')).toBeNull()
    expect(signedInTarget()).toEqual({ to: '/' })
  })

  it('sair é uma navegação inteira para "/" (o servidor entrega o site)', () => {
    const assign = vi.fn()
    goToSite({ assign })
    expect(assign).toHaveBeenCalledExactlyOnceWith('/')
  })
})
