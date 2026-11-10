import { renderToString } from 'react-dom/server'
import { createElement } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { RobotController } from '../../../components/robot/robotController'
import type { EnhanceContext } from '../../enhance/types'
import { HANDOFF_KEY } from '../../handoff'
import { Comecar } from '../Comecar'
import { FIO_EVENT, enhanceChat } from './chatClient'
import type { ChatDeps } from './chatClient'
import { CHAT_COPY, DONE_BEFORE_NAVIGATE_MS, PLACEHOLDERS, PLACEHOLDER_INTERVAL_MS, SUGGESTIONS } from './copy'

// O chat do site (docs/MIRA_SITE.md, seções 4.11 e 11): nenhuma requisição, o texto só no sessionStorage desta aba
// (nunca na URL), sugestões que nunca enviam e o robô reagindo.

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const REDUCED: EnhanceContext = { motion: 'reduced', tier: 'high', saveData: false }

function fakeRobot() {
  const robot = {
    state: 'idle',
    setState: vi.fn((s: string) => {
      robot.state = s
    }),
    lookAt: vi.fn(),
    lookAtElement: vi.fn(),
    glance: vi.fn(),
    blink: vi.fn(),
    wink: vi.fn(),
    attention: vi.fn(),
    pulse: vi.fn(),
    setLevel: vi.fn(),
    speak: vi.fn(async () => undefined),
    destroy: vi.fn(),
  }
  return robot as typeof robot & RobotController
}

let root: HTMLElement
let navLink: HTMLAnchorElement
let cleanup: (() => void) | null = null

function mount(ctx: EnhanceContext = FULL, deps: ChatDeps = {}) {
  const robot = fakeRobot()
  const spies = {
    navigate: vi.fn(),
    save: vi.fn(() => true),
    clear: vi.fn(),
    robot,
  }
  cleanup = enhanceChat(root, ctx, {
    navigate: spies.navigate,
    save: spies.save,
    clear: spies.clear,
    robot: () => robot,
    wide: () => true,
    ...deps,
  })
  return spies
}

const box = () => root.querySelector('textarea') as HTMLTextAreaElement
const send = () => root.querySelector('[data-chat-send]') as HTMLButtonElement
const status = () => root.querySelector('[role="status"]') as HTMLElement
const typeText = (value: string) => {
  box().value = value
  box().dispatchEvent(new Event('input', { bubbles: true }))
}
const press = (key: string, shiftKey = false) =>
  box().dispatchEvent(new KeyboardEvent('keydown', { key, shiftKey, bubbles: true, cancelable: true }))

beforeEach(() => {
  document.body.innerHTML = `<header><a href="/entrar" data-handoff="entrar">Entrar</a></header>${renderToString(
    createElement(Comecar),
  )}`
  root = document.querySelector('#comecar') as HTMLElement
  navLink = document.querySelector('header a') as HTMLAnchorElement
  // O jsdom não navega: o teste só olha o que o realce fez antes da navegação.
  navLink.addEventListener('click', (e) => e.preventDefault())
  document.addEventListener('submit', blockSubmit)
  sessionStorage.clear()
})

function blockSubmit(event: Event) {
  event.preventDefault()
}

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

  it('Enter grava o texto e vai para o cadastro (o robô fica "feito" um instante); Shift+Enter quebra a linha', () => {
    vi.useFakeTimers()
    const spies = mount()
    typeText('Me lembre de pagar o aluguel dia 10')
    press('Enter', true)
    expect(spies.save).not.toHaveBeenCalled()
    press('Enter')
    expect(spies.save).toHaveBeenCalledWith('Me lembre de pagar o aluguel dia 10')
    expect(spies.robot.setState).toHaveBeenLastCalledWith('done')
    expect(spies.navigate).not.toHaveBeenCalled()
    vi.advanceTimersByTime(DONE_BEFORE_NAVIGATE_MS)
    expect(spies.navigate).toHaveBeenCalledWith('/criar-conta')
    // Um envio só (a página já está indo).
    press('Enter')
    vi.advanceTimersByTime(DONE_BEFORE_NAVIGATE_MS)
    expect(spies.navigate).toHaveBeenCalledTimes(1)
  })

  it('com menos movimento, vai na hora', () => {
    const spies = mount(REDUCED)
    typeText('oi')
    send().click()
    expect(spies.navigate).toHaveBeenCalledWith('/criar-conta')
  })

  it('de verdade: o texto vai para o sessionStorage (limpo, versão 1) e nunca para a URL, sem nenhuma requisição', () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch')
    const navigate = vi.fn()
    cleanup = enhanceChat(root, REDUCED, { navigate, robot: () => null, wide: () => false })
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
    typeText('')
    navLink.click()
    expect(spies.clear).toHaveBeenCalledTimes(1)
  })
})

describe('sugestões, "Outra ideia", contador e dicas', () => {
  it('a sugestão põe o texto inteiro na caixa e foca, sem enviar', () => {
    const spies = mount()
    const button = root.querySelector(`[data-chat-suggestion="${SUGGESTIONS[2].text}"]`) as HTMLButtonElement
    button.click()
    expect(box().value).toBe(SUGGESTIONS[2].text)
    expect(document.activeElement).toBe(box())
    expect(spies.navigate).not.toHaveBeenCalled()
    expect((root.querySelector('[data-chat-carries]') as HTMLElement).hidden).toBe(false)
  })

  it('"Outra ideia" passa pelas sugestões em ordem', () => {
    mount()
    const idea = root.querySelector('[data-chat-idea]') as HTMLButtonElement
    idea.click()
    expect(box().value).toBe(SUGGESTIONS[0].text)
    idea.click()
    expect(box().value).toBe(SUGGESTIONS[1].text)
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

  it('as dicas trocam a cada 3,5 s até o primeiro foco; com menos movimento, ficam paradas', () => {
    vi.useFakeTimers()
    mount()
    expect(box().placeholder).toBe(PLACEHOLDERS[0])
    vi.advanceTimersByTime(PLACEHOLDER_INTERVAL_MS)
    expect(box().placeholder).toBe(PLACEHOLDERS[1])
    box().focus()
    vi.advanceTimersByTime(PLACEHOLDER_INTERVAL_MS * 3)
    expect(box().placeholder).toBe(PLACEHOLDERS[1])
    cleanup?.()
    cleanup = null
    box().placeholder = PLACEHOLDERS[0]
    box().blur()
    mount(REDUCED)
    vi.advanceTimersByTime(PLACEHOLDER_INTERVAL_MS * 3)
    expect(box().placeholder).toBe(PLACEHOLDERS[0])
  })
})

describe('o robô do chat', () => {
  it('ouve no foco, pulsa a cada tecla e olha para a sugestão', () => {
    const { robot } = mount()
    box().focus()
    expect(robot.setState).toHaveBeenCalledWith('listening')
    typeText('o')
    expect(robot.pulse).toHaveBeenCalledTimes(1)
    const button = root.querySelector('[data-chat-suggestion]') as HTMLButtonElement
    button.focus()
    expect(robot.lookAtElement).toHaveBeenCalledWith(button)
    button.blur()
    expect(robot.lookAtElement).toHaveBeenLastCalledWith(null)
  })

  it('acorda uma vez quando o fio chega', () => {
    const { robot } = mount()
    root.dispatchEvent(new Event(FIO_EVENT))
    root.dispatchEvent(new Event(FIO_EVENT))
    expect(robot.attention).toHaveBeenCalledTimes(1)
    expect(robot.wink).toHaveBeenCalledTimes(1)
  })

  it('com menos movimento, não acorda com gestos', () => {
    const { robot } = mount(REDUCED)
    root.dispatchEvent(new Event(FIO_EVENT))
    expect(robot.attention).not.toHaveBeenCalled()
  })

  it('desligar tira os ouvintes e solta o robô', () => {
    const spies = mount()
    cleanup?.()
    cleanup = null
    expect(spies.robot.destroy).toHaveBeenCalled()
    typeText('oi')
    send().click()
    expect(spies.navigate).not.toHaveBeenCalled()
  })
})
