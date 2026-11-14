import { createElement } from 'react'
import { renderToString } from 'react-dom/server'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { EnhanceContext } from '../../enhance/types'
import { HANDOFF_KEY } from '../../handoff'
import { Comecar } from './Comecar'
import { enhanceChat } from './chatClient'
import type { ChatDeps } from './chatClient'
import { CHAT_COPY, PLACEHOLDER, SUGGESTIONS } from './copy'

// A caixa do primeiro pedido (spec v2, 2.9), só no build do app: nenhuma requisição, o texto só no sessionStorage desta
// aba (nunca na URL) e sugestões que nunca enviam. Nada troca sozinho.

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const REDUCED: EnhanceContext = { motion: 'reduced', tier: 'high', saveData: false }

let root: HTMLElement
let navLink: HTMLAnchorElement
let cleanup: (() => void) | null = null

function mount(ctx: EnhanceContext = FULL, deps: ChatDeps = {}) {
  const spies = {
    navigate: vi.fn(),
    save: vi.fn(() => true),
    clear: vi.fn(),
  }
  cleanup = enhanceChat(root, ctx, { ...spies, ...deps })
  return spies
}

const box = () => root.querySelector('textarea') as HTMLTextAreaElement
const send = () => root.querySelector('[data-chat-send]') as HTMLButtonElement
const status = () => root.querySelector('[role="status"]') as HTMLElement
const carries = () => root.querySelector('[data-chat-carries]') as HTMLElement
const typeText = (value: string) => {
  box().value = value
  box().dispatchEvent(new Event('input', { bubbles: true }))
}
const press = (key: string, shiftKey = false) =>
  box().dispatchEvent(new KeyboardEvent('keydown', { key, shiftKey, bubbles: true, cancelable: true }))

function blockSubmit(event: Event) {
  event.preventDefault()
}

beforeEach(() => {
  document.body.innerHTML = `<header><a href="/entrar" data-handoff="entrar">Entrar</a></header>${renderToString(createElement(Comecar, { mode: 'app' }))}`
  root = document.querySelector('#comecar') as HTMLElement
  navLink = document.querySelector('header a') as HTMLAnchorElement
  // O jsdom não navega: o teste só olha o que o realce fez antes da navegação.
  for (const link of document.querySelectorAll('a')) link.addEventListener('click', (e) => e.preventDefault())
  document.addEventListener('submit', blockSubmit)
  sessionStorage.clear()
})

afterEach(() => {
  cleanup?.()
  cleanup = null
  vi.useRealTimers()
  vi.restoreAllMocks()
  document.removeEventListener('submit', blockSubmit)
  document.body.innerHTML = ''
})

describe('enviar', () => {
  it('vazio: avisa na região de status, volta o foco para a caixa e não vai a lugar nenhum', () => {
    const spies = mount()
    send().click()
    expect(status()).toHaveTextContent(CHAT_COPY.empty)
    expect(document.activeElement).toBe(box())
    expect(spies.navigate).not.toHaveBeenCalled()
    expect(spies.save).not.toHaveBeenCalled()
    // Escrever apaga o aviso.
    typeText('a')
    expect(status()).toHaveTextContent('')
  })

  it('Enter grava o texto e vai para o cadastro; Shift+Enter quebra a linha; um envio só', () => {
    const spies = mount()
    typeText('Me lembre de pagar o aluguel dia 10')
    press('Enter', true)
    expect(spies.save).not.toHaveBeenCalled()
    press('Enter')
    expect(spies.save).toHaveBeenCalledWith('Me lembre de pagar o aluguel dia 10')
    expect(spies.navigate).toHaveBeenCalledWith('/criar-conta')
    press('Enter')
    send().click()
    expect(spies.navigate).toHaveBeenCalledTimes(1)
  })

  it('o botão de enviar faz o mesmo, com ou sem menos movimento', () => {
    const spies = mount(REDUCED)
    typeText('oi')
    send().click()
    expect(spies.save).toHaveBeenCalledWith('oi')
    expect(spies.navigate).toHaveBeenCalledWith('/criar-conta')
  })

  it('de verdade: o texto vai para o sessionStorage (limpo, versão 1) e nunca para a URL, sem nenhuma requisição', () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch')
    const navigate = vi.fn()
    cleanup = enhanceChat(root, FULL, { navigate })
    typeText('  Anote que fechamos no feriado​  ')
    press('Enter')
    const stored = JSON.parse(sessionStorage.getItem(HANDOFF_KEY) as string)
    expect(stored).toMatchObject({ v: 1, text: 'Anote que fechamos no feriado' })
    expect(navigate).toHaveBeenCalledWith('/criar-conta')
    expect(navigate.mock.calls[0][0]).not.toContain('feriado')
    expect(fetchSpy).not.toHaveBeenCalled()
  })

  it('os links da conta em qualquer lugar da página levam o texto; sem texto, nada antigo fica para trás', () => {
    const spies = mount()
    typeText('Leia o site da minha empresa')
    navLink.click()
    expect(spies.save).toHaveBeenCalledWith('Leia o site da minha empresa')
    // Os links da própria seção ("Criar conta grátis" e "Entrar") também.
    const own = Array.from(root.querySelectorAll<HTMLAnchorElement>('a[data-handoff]'))
    expect(own.map((a) => a.getAttribute('href'))).toEqual(['/criar-conta', '/entrar'])
    own[0].click()
    expect(spies.save).toHaveBeenCalledTimes(2)
    typeText('')
    navLink.click()
    expect(spies.clear).toHaveBeenCalledTimes(1)
    // Um link comum não grava nem apaga nada.
    const plain = document.createElement('a')
    plain.href = '#acao'
    document.body.append(plain)
    plain.click()
    expect(spies.save).toHaveBeenCalledTimes(2)
    expect(spies.clear).toHaveBeenCalledTimes(1)
  })

  it('a página voltou do histórico: pode enviar de novo', () => {
    const spies = mount()
    typeText('oi')
    press('Enter')
    window.dispatchEvent(new Event('pageshow'))
    press('Enter')
    expect(spies.navigate).toHaveBeenCalledTimes(2)
  })
})

describe('sugestões, contador e o aviso do texto', () => {
  it('a sugestão põe o texto inteiro na caixa e foca, sem enviar; "Seu texto vai junto." aparece', () => {
    const spies = mount()
    expect(carries().style.visibility).toBe('')
    const button = root.querySelector(`[data-chat-suggestion="${SUGGESTIONS[2].text}"]`) as HTMLButtonElement
    button.click()
    expect(box().value).toBe(SUGGESTIONS[2].text)
    expect(document.activeElement).toBe(box())
    expect(spies.navigate).not.toHaveBeenCalled()
    expect(spies.save).not.toHaveBeenCalled()
    expect(carries().style.visibility).toBe('visible')
    // Apagar o texto esconde o aviso de novo, sem tirar o lugar dele.
    typeText('   ')
    expect(carries().style.visibility).toBe('')
    expect(carries().hidden).toBe(false)
  })

  it('o contador aparece a partir de 800 letras', () => {
    mount()
    const counter = root.querySelector('[data-chat-count]') as HTMLElement
    typeText('x'.repeat(10))
    expect(counter.hidden).toBe(true)
    typeText('x'.repeat(812))
    expect(counter.hidden).toBe(false)
    expect(counter).toHaveTextContent('812/1000')
  })

  it('nada troca sozinho: a dica da caixa é sempre a mesma', () => {
    vi.useFakeTimers()
    mount()
    expect(box().placeholder).toBe(PLACEHOLDER)
    vi.advanceTimersByTime(60_000)
    expect(box().placeholder).toBe(PLACEHOLDER)
    expect(vi.getTimerCount()).toBe(0)
  })
})

describe('ligar e desligar', () => {
  it('desligar tira os ouvintes', () => {
    const spies = mount()
    cleanup?.()
    cleanup = null
    typeText('oi')
    send().click()
    navLink.click()
    expect(spies.navigate).not.toHaveBeenCalled()
    expect(spies.save).not.toHaveBeenCalled()
  })

  it('na vitrine não há caixa: o realce não faz nada', () => {
    document.body.innerHTML = renderToString(createElement(Comecar, { mode: 'vitrine' }))
    const vitrine = document.querySelector('#comecar') as HTMLElement
    expect(() => enhanceChat(vitrine, FULL)()).not.toThrow()
    expect(sessionStorage.length).toBe(0)
  })
})
