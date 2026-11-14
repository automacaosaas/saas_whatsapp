import { act, fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import axe from 'axe-core'
import { hydrateRoot } from 'react-dom/client'
import { renderToString } from 'react-dom/server'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Acao } from './Acao'
import { AcaoStage } from './AcaoStage'
import { FADE_MS } from './player'
import { SCENES, SCENE_LIST } from './scenes'
import { openedHere, savesData } from './useScenePlayer'

// A ilha no jsdom, com o relógio falso do vitest (timers e Date.now andam juntos). O jsdom não tem
// IntersectionObserver nem matchMedia: sem eles a cena não toca sozinha e o movimento é permitido; os testes que
// precisam de um ou de outro põem um substituto.

const stage = () => document.querySelector('[data-acao-stage]') as HTMLElement
const phone = (id: 'cliente' | 'dono') => document.querySelector(`[data-phone="${id}"]`) as HTMLElement
const messages = (id: 'cliente' | 'dono') => Array.from(phone(id).querySelectorAll('[data-msg]:not([aria-hidden])'), (el) => el.getAttribute('data-msg'))
const caption = () => within(stage()).getByRole('status').textContent
const logLines = () => Array.from(within(stage()).getByRole('log').children, (el) => el.textContent)
const pickButton = (name: string) => screen.getByRole('button', { name })
/**
 * Anda o relógio. Cada timer da cena só marca o seguinte depois que o React redesenha, então o tempo anda em passos de
 * 50 ms (menos que o menor intervalo de um roteiro), cada um no seu `act`; sem timer pendente, anda o resto de uma vez.
 */
function advance(ms: number) {
  let left = ms
  while (left > 0) {
    const chunk = vi.getTimerCount() > 0 ? Math.min(left, 50) : left
    act(() => void vi.advanceTimersByTime(chunk))
    left -= chunk
  }
}
const click = (el: Element) => act(() => void fireEvent.click(el))

/** Toca a situação escolhida até o cartão ficar à espera. */
function playTo(name: string) {
  click(pickButton(name))
  advance(FADE_MS + 5000)
}

interface FakeObserver {
  /** Quanto do palco está à vista (o observador da pausa). Com metade ou mais, o pé da conversa também aparece. */
  emit: (ratio: number) => void
  /** O pé da conversa do dono entrou (ou saiu) da janela: é ele que faz a cena tocar sozinha. */
  foot: (visible: boolean) => void
  /** As margens pedidas por cada observador (o do pé pede 80 px de folga embaixo). */
  margins: () => (string | undefined)[]
}

/** Um IntersectionObserver de mentira: o teste diz quanto do palco está à vista e se o pé da conversa apareceu. */
function stubIntersectionObserver(): FakeObserver {
  const observers: { callback: IntersectionObserverCallback; margin: string | undefined }[] = []
  class Observer {
    constructor(callback: IntersectionObserverCallback, options?: IntersectionObserverInit) {
      observers.push({ callback, margin: options?.rootMargin })
    }
    observe() {}
    unobserve() {}
    disconnect() {}
    takeRecords() {
      return []
    }
  }
  vi.stubGlobal('IntersectionObserver', Observer)
  const fire = (foot: boolean, isIntersecting: boolean, intersectionRatio: number) =>
    act(() => {
      for (const observer of observers) {
        if (Boolean(observer.margin) === foot) observer.callback([{ isIntersecting, intersectionRatio } as IntersectionObserverEntry], {} as IntersectionObserver)
      }
    })
  return {
    emit: (ratio) => {
      fire(false, ratio > 0, ratio)
      fire(true, ratio >= 0.5, ratio >= 0.5 ? 1 : 0)
    },
    foot: (visible) => fire(true, visible, visible ? 1 : 0),
    margins: () => observers.map((observer) => observer.margin),
  }
}

function stubReducedMotion(matches: boolean) {
  const listeners = new Set<() => void>()
  const list = {
    matches,
    media: '(prefers-reduced-motion: reduce)',
    addEventListener: (_: string, listener: () => void) => listeners.add(listener),
    removeEventListener: (_: string, listener: () => void) => listeners.delete(listener),
  }
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => (query.includes('prefers-reduced-motion') ? list : { matches: false, media: query, addEventListener: () => undefined, removeEventListener: () => undefined })),
  )
  return {
    set: (next: boolean) =>
      act(() => {
        list.matches = next
        for (const listener of listeners) listener()
      }),
  }
}

async function violations(container: Element): Promise<string[]> {
  // O axe usa timers de verdade.
  vi.useRealTimers()
  const results = await axe.run(container, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
    // O jsdom não calcula cor nem layout; a página inteira (com `<main>`) é conferida no navegador.
    rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
  })
  return results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`)
}

beforeEach(() => {
  vi.useFakeTimers()
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('o HTML do servidor', () => {
  const html = renderToString(<AcaoStage />)
  const doc = new DOMParser().parseFromString(`<body>${html}</body>`, 'text/html')

  it('é a cena do horário terminada, com o seletor, a legenda e o registro vazio', () => {
    const root = doc.querySelector('[data-acao-stage]') as HTMLElement
    expect(root.getAttribute('data-scene')).toBe('horario')
    expect(root.getAttribute('data-state')).toBe('final')
    expect(root.getAttribute('data-acao-front')).toBe('cliente')
    const ids = (id: string) => Array.from(doc.querySelectorAll(`[data-phone="${id}"] [data-msg]`), (el) => el.getAttribute('data-msg'))
    expect(ids('cliente')).toEqual(['horario-1', 'horario-2', 'horario-3', 'horario-4', 'horario-6'])
    expect(ids('dono')).toEqual(['horario-5', 'horario-recibo', 'horario-7'])
    expect(doc.querySelector('[data-phone="cliente"]')?.textContent).toContain('Sou a Luvela, assistente virtual (IA) do Studio Bela')
    expect(doc.querySelector('[data-phone="dono"]')?.textContent).toContain('Horário marcado: Marina, sex., 14h')
    expect(doc.querySelector('[role="status"]')?.textContent).toBe('Você só confirma. O resto ela faz.')
    expect(doc.querySelector('[role="log"]')?.children).toHaveLength(0)
    // Nenhum cartão à espera, nenhum pontinho, nenhuma linha escondida.
    expect(doc.querySelectorAll('[data-acao-confirm], [data-acao-decline], [data-object="aprovacao"]')).toHaveLength(0)
    expect(doc.querySelectorAll('ol > li[aria-hidden]')).toHaveLength(0)
  })

  it('o que só funciona com JavaScript some sem ele (data-js-only): o seletor, o botão do baralho e o repetir', () => {
    const jsOnly = Array.from(doc.querySelectorAll('[data-js-only]'))
    expect(jsOnly.map((el) => el.getAttribute('aria-label'))).toEqual(['Situações', 'Qual celular ver', 'Ver a cena de novo'])
    for (const button of doc.querySelectorAll('button')) expect(button.closest('[data-js-only]'), button.textContent ?? '').not.toBeNull()
  })

  it('os celulares são grupos com nome; cada conversa é uma lista em que cada item começa com quem fala', () => {
    expect(Array.from(doc.querySelectorAll('[role="group"][data-phone-size]'), (el) => el.getAttribute('aria-label'))).toEqual([
      'Celular da Marina: conversa com o Studio Bela',
      'Seu celular: app da Luvela',
    ])
    const speakers = (id: string) => Array.from(doc.querySelectorAll(`[data-phone="${id}"] ol > li`), (li) => li.querySelector('.sr-only')?.textContent)
    expect(speakers('cliente')).toEqual(['Marina: ', 'Luvela: ', 'Marina: ', 'Luvela: ', 'Luvela: '])
    expect(speakers('dono')).toEqual(['Luvela: ', 'Recibo: ', 'Luvela: '])
    expect(Array.from(doc.querySelectorAll('[data-phone="cliente"] [data-msg]'), (li) => li.getAttribute('data-from'))).toEqual(['outro', 'luvela', 'outro', 'luvela', 'luvela'])
    // A conversa não é uma região viva: quem avisa é o registro.
    expect(doc.querySelectorAll('ol[aria-live], [data-phone] [aria-live]')).toHaveLength(0)
    expect(doc.querySelector('[role="log"]')?.getAttribute('aria-live')).toBe('polite')
    // Cabeçalho e barra de escrever são desenho.
    expect(doc.querySelector('[data-phone="dono"] .lv-screen-bar')?.getAttribute('aria-hidden')).toBe('true')
    expect(doc.querySelector('[data-phone="dono"] .lv-screen-bar')?.textContent).toBe('Escreva para a Luvela…')
    expect(doc.querySelector('[data-phone="cliente"] .lv-screen-head')?.textContent).toBe('Studio BelaLuvela · assistente virtual (IA)')
  })

  it('sem luz quente, sem dígitos soltos, sem imagem, sem link', () => {
    expect(doc.querySelectorAll('[data-light], img, a, canvas')).toHaveLength(0)
    expect(html).not.toMatch(/#F5A23A|#D9481C|chama|urucum/i)
    expect(doc.body.textContent).not.toMatch(/[01]{4,}/)
    expect(doc.body.textContent).not.toMatch(/em breve|exemplo|simulaç|demonstraç|\bMira\b/i)
  })

  it('é igual a cada chamada, e a hidratação não muda nada (o primeiro desenho no navegador é o do servidor)', async () => {
    expect(renderToString(<AcaoStage />)).toBe(html)
    vi.useRealTimers()
    const container = document.createElement('div')
    container.innerHTML = html
    document.body.append(container)
    const recoverable = vi.fn()
    const errors = vi.spyOn(console, 'error').mockImplementation(() => undefined)
    let root: ReturnType<typeof hydrateRoot> | undefined
    await act(async () => {
      root = hydrateRoot(container, <AcaoStage />, { onRecoverableError: recoverable })
    })
    expect(recoverable).not.toHaveBeenCalled()
    expect(errors).not.toHaveBeenCalled()
    expect(container.innerHTML).toBe(html)
    act(() => root?.unmount())
    container.remove()
    errors.mockRestore()
  })

  it('a seção põe a ilha dentro do invólucro que sobe com a rolagem, já em descanso', () => {
    const section = new DOMParser().parseFromString(renderToString(<Acao />), 'text/html').querySelector('section') as HTMLElement
    expect(section.id).toBe('acao')
    expect(section.getAttribute('aria-labelledby')).toBe('acao-titulo')
    const rise = section.querySelector('[data-scrub="rise"]') as HTMLElement
    expect(rise.getAttribute('data-enhance')).toBe('scrub')
    expect(rise.getAttribute('style')).toContain('--p:1')
    expect(rise.querySelector('[data-island="acao"]')).not.toBeNull()
  })

  it('os dois celulares: a coluna, o aparelho no ângulo dele e o rótulo (o site.css e o <noscript> contam com esta forma)', () => {
    const box = doc.querySelector('[data-acao-stage] > div:first-child') as HTMLElement
    expect(box.className).toBe('lv-acao__box')
    // A segunda coluna (`.lv-acao__col + .lv-acao__col`) é a do dono: o site.css a põe por cima e mais embaixo.
    const columns = Array.from(box.querySelectorAll(':scope > .lv-acao__col'))
    expect(columns.map((el) => el.getAttribute('data-phone'))).toEqual(['cliente', 'dono'])
    expect(columns[1].previousElementSibling).toBe(columns[0])
    for (const column of columns) {
      expect(column.getAttribute('data-deck')).toMatch(/^(front|back)$/)
      const [tilt, caption] = Array.from(column.children) as HTMLElement[]
      expect(column.children).toHaveLength(2)
      expect(tilt.className).toBe('lv-acao__tilt')
      expect(tilt.querySelector('.lv-phone')).not.toBeNull()
      expect(caption.tagName).toBe('P')
      expect(caption.className).toBe('lv-acao__cap t-mono text-apagado')
      expect(caption.getAttribute('aria-hidden')).toBe('true')
    }
  })

  it('o título da seção vem na ilha, antes do seletor, e entra com o realce (o id que a <section> cita)', () => {
    const title = doc.querySelector('#acao-titulo') as HTMLElement
    expect(title.tagName).toBe('H2')
    expect(title.textContent).toBe('A Luvela em ação. Escolha uma situação.')
    expect(Array.from(title.children, (c) => c.className)).toEqual(['tt-1', 'tt-2'])
    const header = title.closest('header') as HTMLElement
    expect(header.hasAttribute('data-reveal')).toBe(true)
    // A ordem: título, situações, palco (o Tab vai das situações aos botões do cartão).
    const root = header.parentElement as HTMLElement
    expect(Array.from(root.children, (el) => el.tagName === 'HEADER' ? 'titulo' : el.getAttribute('aria-label') ?? (el.hasAttribute('data-acao-stage') ? 'palco' : '?'))).toEqual([
      'titulo',
      'Situações',
      'palco',
    ])
  })

  it('o realce do título mexe nas classes dele antes da hidratação, e o React não reclama nem desfaz', async () => {
    vi.useRealTimers()
    const container = document.createElement('div')
    container.innerHTML = html
    document.body.append(container)
    const header = container.querySelector('header') as HTMLElement
    header.classList.add('reveal-pending', 'is-visible')
    const recoverable = vi.fn()
    const errors = vi.spyOn(console, 'error').mockImplementation(() => undefined)
    let root: ReturnType<typeof hydrateRoot> | undefined
    await act(async () => {
      root = hydrateRoot(container, <AcaoStage />, { onRecoverableError: recoverable })
    })
    expect(recoverable).not.toHaveBeenCalled()
    expect(errors).not.toHaveBeenCalled()
    click(within(container).getByRole('button', { name: 'Cobrança no Pix' }))
    expect(header.classList.contains('is-visible')).toBe(true)
    act(() => root?.unmount())
    container.remove()
    errors.mockRestore()
  })
})

describe('o seletor', () => {
  it('são cinco botões de ligar num grupo "Situações"; o do horário começa apertado', () => {
    render(<AcaoStage />)
    const group = screen.getByRole('group', { name: 'Situações' })
    const buttons = within(group).getAllByRole('button')
    // O nome acessível é o nome inteiro, na ordem das cenas.
    expect(SCENE_LIST.map((scene) => within(group).getByRole('button', { name: scene.pick }))).toEqual(buttons)
    expect(SCENE_LIST.map((scene) => scene.pick)).toEqual(['Cliente pede horário', 'Cobrança no Pix', 'Chegou uma nota fiscal', 'Lembrete do dia', 'Cliente sumiu'])
    expect(buttons.map((b) => b.getAttribute('aria-pressed'))).toEqual(['true', 'false', 'false', 'false', 'false'])
    expect(buttons.map((b) => b.getAttribute('data-scene-pick'))).toEqual(SCENE_LIST.map((scene) => scene.id))
  })

  it('no celular cada botão mostra um nome curto (escondido do leitor de tela), contido no nome inteiro', () => {
    render(<AcaoStage />)
    const buttons = within(screen.getByRole('group', { name: 'Situações' })).getAllByRole('button')
    const shown = buttons.map((b) => b.querySelector('[aria-hidden="true"]')?.textContent ?? b.textContent ?? '')
    expect(shown).toEqual(['Horário', 'Pix', 'Nota fiscal', 'Lembrete', 'Cliente sumiu'])
    // O nome curto aparece só abaixo de 768 px; o inteiro some ali só da tela (continua para o leitor de tela).
    for (const button of buttons) {
      const short = button.querySelector('[aria-hidden="true"]')
      if (!short) continue
      expect(short.className).toBe('md:hidden')
      expect(short.nextElementSibling?.className).toBe('max-md:sr-only')
    }
    // Quem fala o que vê ("Pix") acha o botão: o nome visível está dentro do nome acessível (WCAG 2.5.3).
    shown.forEach((text, index) => expect(SCENE_LIST[index].pick.toLowerCase()).toContain(text.toLowerCase()))
  })

  it('escolher troca a situação: a conversa some, os celulares mudam e a entrada toca até o cartão', () => {
    render(<AcaoStage />)
    click(pickButton('Cobrança no Pix'))
    expect(stage().getAttribute('data-scene')).toBe('pix')
    expect(stage().getAttribute('data-state')).toBe('playing')
    expect(pickButton('Cobrança no Pix').getAttribute('aria-pressed')).toBe('true')
    expect(pickButton('Cliente pede horário').getAttribute('aria-pressed')).toBe('false')
    // Nos primeiros 200 ms ainda é a conversa do Studio Bela, sumindo.
    expect(phone('cliente').querySelector('.lv-screen-head__name')?.textContent).toBe('Studio Bela')
    expect(phone('cliente').querySelector('[data-acao-thread]')?.className).toContain('opacity-0')
    expect(caption()).toBe('')

    advance(FADE_MS)
    expect(phone('cliente').querySelector('.lv-screen-head__name')?.textContent).toBe('Doce Maria')
    expect(phone('cliente').querySelector('[data-acao-thread]')?.className).toContain('opacity-100')
    expect(within(phone('cliente')).getByRole('group').getAttribute('aria-label')).toBe('Celular da Juliana: conversa com a Doce Maria')
    expect(phone('cliente').querySelector('.lv-phone__status')?.textContent).toBe('16:20')
    expect(phone('dono').querySelector('.lv-phone__status')?.textContent).toBe('16:21')
    expect(messages('cliente')).toEqual([])

    advance(400)
    expect(messages('cliente')).toEqual(['pix-1'])
    // A Luvela digitando: os pontinhos são desenho, fora da leitura.
    advance(600)
    expect(phone('cliente').querySelectorAll('ol > li[aria-hidden="true"]')).toHaveLength(1)
    advance(700)
    expect(messages('cliente')).toEqual(['pix-1', 'pix-2'])
    expect(phone('cliente').textContent).toContain('Sou a Luvela, assistente virtual (IA) da Doce Maria')

    advance(1100)
    expect(stage().getAttribute('data-state')).toBe('waiting')
    expect(messages('dono')).toEqual(['pix-3', 'pix-cartao'])
    expect(caption()).toBe('Sua vez: toque em Enviar para confirmar.')
    // E não anda mais sozinha.
    advance(60_000)
    expect(stage().getAttribute('data-state')).toBe('waiting')
    expect(messages('dono')).toEqual(['pix-3', 'pix-cartao'])
  })

  it('escolher a que já está apertada toca de novo', () => {
    render(<AcaoStage />)
    click(pickButton('Cliente pede horário'))
    expect(stage().getAttribute('data-state')).toBe('playing')
    advance(FADE_MS + 4200)
    expect(stage().getAttribute('data-state')).toBe('waiting')
  })

  it.each(SCENE_LIST.map((scene) => [scene.pick, scene.id] as const))('"%s": chega ao cartão em menos de 5 s, e a Luvela se apresenta a quem fala com a empresa', (pick, id) => {
    render(<AcaoStage />)
    click(pickButton(pick))
    advance(4999)
    expect(stage().getAttribute('data-scene')).toBe(id)
    expect(stage().getAttribute('data-state')).toBe('waiting')
    const accept = phone('dono').querySelector('[data-acao-confirm]') as HTMLElement
    click(accept)
    advance(5000)
    expect(stage().getAttribute('data-state')).toBe('done')
    const first = phone('cliente').querySelector('[data-msg][data-from="luvela"]') as HTMLElement
    expect(first.textContent).toContain('assistente virtual (IA)')
    expect(first.textContent).toContain(SCENES[id].empresa.nome)
    // Terminada, é a mesma conversa que o servidor desenha para ela.
    expect(phone('cliente').querySelectorAll('[data-msg]')).toHaveLength(SCENES[id].historico.length + [...SCENES[id].entrada, ...SCENES[id].aceito].filter((s) => s.phone === 'cliente').length)
  })
})

describe('o toque do visitante', () => {
  it('o cartão tem dois botões de verdade, com nomes que dizem o que fazem ali; o foco não se mexe quando ele aparece', () => {
    render(<AcaoStage />)
    const picked = pickButton('Cliente pede horário')
    picked.focus()
    playTo('Cliente pede horário')
    expect(document.activeElement).toBe(picked)
    const accept = screen.getByRole('button', { name: 'Marcar (confirmar na cena)' })
    const decline = screen.getByRole('button', { name: 'Agora não (recusar na cena)' })
    expect(accept.textContent).toBe('Marcar')
    expect(decline.textContent).toBe('Agora não')
    expect(accept.hasAttribute('data-acao-confirm')).toBe(true)
    expect(decline.hasAttribute('data-acao-decline')).toBe(true)
    expect(phone('dono').contains(accept)).toBe(true)
    expect(phone('dono').textContent).toContain('Marcar este horário?')
    expect(phone('dono').textContent).toContain('Marina · corte · sex., 14h')
  })

  it('Marcar: o recibo toma o lugar do cartão, recebe o foco, e a cena termina', () => {
    render(<AcaoStage />)
    playTo('Cliente pede horário')
    const accept = screen.getByRole('button', { name: 'Marcar (confirmar na cena)' })
    accept.focus()
    click(accept)
    expect(stage().getAttribute('data-state')).toBe('resolving')
    expect(caption()).toBe('')
    // Até o recibo chegar, o botão continua lá, com o foco.
    expect(document.activeElement).toBe(accept)

    advance(250)
    expect(messages('dono')).toEqual(['horario-5', 'horario-recibo'])
    expect(screen.queryByRole('button', { name: 'Marcar (confirmar na cena)' })).toBeNull()
    const receipt = phone('dono').querySelector('[data-msg="horario-recibo"] [data-object="recibo"]') as HTMLElement
    expect(receipt.textContent).toBe('Horário marcado: Marina, sex., 14hDesfazer')
    expect(receipt.getAttribute('tabindex')).toBe('-1')
    expect(document.activeElement).toBe(receipt)

    advance(5000)
    expect(stage().getAttribute('data-state')).toBe('done')
    expect(caption()).toBe('Pronto. Foi só um toque.')
    expect(messages('cliente')).toEqual(['horario-1', 'horario-2', 'horario-3', 'horario-4', 'horario-6'])
    expect(messages('dono')).toEqual(['horario-5', 'horario-recibo', 'horario-7'])
    expect(phone('cliente').textContent).toContain('Prontinho, Marina! Sexta, às 14h. Até lá!')
    expect(document.activeElement).toBe(receipt)
    // Nada sobrando: nem cartão fechado, nem pontinhos.
    expect(stage().querySelectorAll('ol > li[aria-hidden]')).toHaveLength(0)
    advance(60_000)
    expect(stage().getAttribute('data-state')).toBe('done')
  })

  it('Agora não: sem o ok ela não faz; nenhum recibo, e o foco vai para a resposta dela', () => {
    render(<AcaoStage />)
    playTo('Cliente pede horário')
    click(screen.getByRole('button', { name: 'Agora não (recusar na cena)' }))
    advance(250)
    const answer = phone('dono').querySelector('[data-msg="horario-nao-1"] [data-object="balao"]') as HTMLElement
    expect(answer.textContent).toBe('Combinado, não marquei. Digo à Marina que você já responde.')
    expect(document.activeElement).toBe(answer)
    advance(5000)
    expect(stage().getAttribute('data-state')).toBe('declined')
    expect(caption()).toBe('Sem o seu ok, ela não faz.')
    expect(stage().querySelectorAll('[data-object="recibo"], [data-object="aprovacao"]')).toHaveLength(0)
    expect(messages('cliente')).toEqual(['horario-1', 'horario-2', 'horario-3', 'horario-4', 'horario-nao-2'])
    expect(phone('cliente').textContent).toContain('Marina, a equipe do Studio Bela já te responde por aqui.')
  })

  it('quem já levou o foco para outro lugar fica lá', () => {
    render(<AcaoStage />)
    playTo('Cliente pede horário')
    click(screen.getByRole('button', { name: 'Marcar (confirmar na cena)' }))
    const other = pickButton('Cliente sumiu')
    other.focus()
    advance(250)
    expect(document.activeElement).toBe(other)
  })

  it('só com o teclado: Enter no seletor, Tab até Enviar, Espaço; o registro guarda os passos na ordem', async () => {
    // A Testing Library só percebe o relógio falso pela global `jest`: sem ela, cada tecla esperaria um timer de verdade.
    vi.stubGlobal('jest', { advanceTimersByTime: (ms: number) => vi.advanceTimersByTime(ms) })
    const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) })
    render(<AcaoStage />)
    await user.tab()
    await user.tab()
    expect(document.activeElement).toBe(pickButton('Cobrança no Pix'))
    await user.keyboard('{Enter}')
    advance(FADE_MS + 2800)
    expect(stage().getAttribute('data-state')).toBe('waiting')
    // Depois dos cinco botões do seletor, o próximo Tab é o cartão: Enviar e depois Agora não.
    await user.tab()
    await user.tab()
    await user.tab()
    await user.tab()
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Enviar (confirmar na cena)' }))
    await user.keyboard(' ')
    expect(stage().getAttribute('data-state')).toBe('resolving')
    advance(5000)
    expect(stage().getAttribute('data-state')).toBe('done')
    expect(logLines()).toEqual([
      'Juliana: Oi! Me passa o Pix do bolo de sábado?',
      'Luvela para Juliana: Oi, Juliana! Sou a Luvela, assistente virtual (IA) da Doce Maria. Já te envio.',
      'Luvela para você: A Juliana pediu o Pix do bolo de sábado. No pedido: R$ 180,00.',
      'Cartão para você: Enviar esta cobrança? Pix, R$ 180,00, Juliana. Botões Enviar e Agora não.',
      'Recibo: cobrança enviada: R$ 180,00, Juliana.',
      'Luvela para Juliana: cobrança no Pix, R$ 180,00, para Doce Maria, com o código para copiar.',
      'Juliana: Paguei!',
      'Recibo: Pix recebido: R$ 180,00, Juliana.',
      'Luvela para Juliana: Recebido. Obrigada, Juliana!',
    ])
  })

  it('o registro recebe cada passo quando ele acontece, e recomeça a cada vez', () => {
    render(<AcaoStage />)
    expect(logLines()).toEqual([])
    click(pickButton('Lembrete do dia'))
    advance(FADE_MS + 500)
    expect(logLines()).toEqual(['Luvela para você: Bom dia! Amanhã tem 5 consultas. Lembro cada paciente e peço a confirmação?'])
    advance(500)
    expect(logLines()).toHaveLength(2)
    expect(logLines()[1]).toBe('Cartão para você: Enviar os lembretes? 5 pacientes, consultas de quinta. Botões Enviar e Agora não.')
    click(pickButton('Cliente sumiu'))
    expect(logLines()).toEqual([])
  })
})

describe('repetir', () => {
  it('o ícone aparece com a cena parada (terminada ou recusada) e toca a situação atual do começo', () => {
    render(<AcaoStage />)
    const replay = screen.getByRole('button', { name: 'Ver a cena de novo', hidden: true })
    expect(replay.hasAttribute('data-acao-replay')).toBe(true)
    expect(replay.className).not.toContain('invisible')
    playTo('Chegou uma nota fiscal')
    expect(replay.className).toContain('invisible')
    click(screen.getByRole('button', { name: 'Marcar (confirmar na cena)' }))
    advance(5000)
    expect(stage().getAttribute('data-state')).toBe('done')
    expect(replay.className).not.toContain('invisible')

    click(replay)
    expect(stage().getAttribute('data-scene')).toBe('nota')
    expect(stage().getAttribute('data-state')).toBe('playing')
    expect(replay.className).toContain('invisible')
    advance(FADE_MS + 3400)
    expect(stage().getAttribute('data-state')).toBe('waiting')
    click(screen.getByRole('button', { name: 'Agora não (recusar na cena)' }))
    advance(5000)
    expect(stage().getAttribute('data-state')).toBe('declined')
    expect(replay.className).not.toContain('invisible')
  })
})

describe('tocar sozinha e pausar', () => {
  it('toca sozinha quando o PÉ da conversa do dono entra na janela (com 80 px de folga), não com metade do palco', () => {
    const observer = stubIntersectionObserver()
    render(<AcaoStage />)
    expect(phone('dono').querySelector('[data-acao-foot]')).not.toBeNull()
    expect(observer.margins()).toContain('0px 0px -80px 0px')
    // O palco inteiro à vista, mas o pé da conversa ainda abaixo da dobra: nada toca.
    observer.foot(false)
    act(() => undefined)
    expect(stage().getAttribute('data-state')).toBe('final')
    observer.foot(true)
    expect(stage().getAttribute('data-state')).toBe('playing')
    advance(FADE_MS + 4200)
    expect(stage().getAttribute('data-state')).toBe('waiting')
  })

  it('a cena que o VISITANTE começou não para com o palco fora da tela (ele está vindo para ela)', () => {
    const observer = stubIntersectionObserver()
    render(<AcaoStage />)
    // O palco quase todo fora da tela (o seletor está no meio da janela): a escolha toca do mesmo jeito.
    observer.emit(0.1)
    click(pickButton('Cobrança no Pix'))
    advance(FADE_MS + 2800)
    expect(stage().getAttribute('data-scene')).toBe('pix')
    expect(stage().getAttribute('data-state')).toBe('waiting')
    // Sair da tela de novo também não para o que vem depois do toque.
    click(screen.getByRole('button', { name: 'Enviar (confirmar na cena)' }))
    observer.emit(0)
    advance(6000)
    expect(stage().getAttribute('data-state')).toBe('done')
  })

  it('com economia de dados nada toca sozinho; o seletor continua tocando', () => {
    vi.stubGlobal('navigator', { ...navigator, connection: { saveData: true } })
    expect(savesData(window)).toBe(true)
    const observer = stubIntersectionObserver()
    render(<AcaoStage />)
    observer.emit(0)
    observer.emit(1)
    advance(10_000)
    expect(stage().getAttribute('data-state')).toBe('final')
    click(pickButton('Lembrete do dia'))
    expect(stage().getAttribute('data-state')).toBe('playing')
  })

  it('um toque no seletor antes de a ilha carregar não se perde: a situação anotada toca ao montar', () => {
    const island = document.createElement('div')
    island.dataset.island = 'acao'
    island.dataset.pendingPick = 'pix'
    document.body.append(island)
    const { unmount } = render(<AcaoStage />, { container: island })
    expect(island.dataset.pendingPick).toBeUndefined()
    expect(stage().getAttribute('data-scene')).toBe('pix')
    expect(stage().getAttribute('data-state')).toBe('playing')
    unmount()
    island.remove()
  })

  it('toca uma vez, na primeira vez que o pé da conversa aparece, e para no cartão', () => {
    const observer = stubIntersectionObserver()
    render(<AcaoStage />)
    observer.emit(0)
    expect(stage().getAttribute('data-state')).toBe('final')
    observer.emit(0.4)
    expect(stage().getAttribute('data-state')).toBe('final')
    observer.emit(0.55)
    expect(stage().getAttribute('data-state')).toBe('playing')
    advance(FADE_MS + 4200)
    expect(stage().getAttribute('data-state')).toBe('waiting')
    advance(30_000)
    expect(stage().getAttribute('data-state')).toBe('waiting')
    // Sair e voltar não toca de novo.
    click(screen.getByRole('button', { name: 'Marcar (confirmar na cena)' }))
    advance(5000)
    observer.emit(0)
    observer.emit(1)
    expect(stage().getAttribute('data-state')).toBe('done')
  })

  it('se a página abriu com o palco à vista (recarregar, voltar, link direto com #), fica terminada', () => {
    for (const entry of [
      { type: 'reload', name: 'https://luvela.com.br/' },
      { type: 'back_forward', name: 'https://luvela.com.br/' },
      { type: 'navigate', name: 'https://luvela.com.br/#acao' },
    ]) {
      vi.spyOn(performance, 'getEntriesByType').mockReturnValue([entry as unknown as PerformanceEntry])
      const observer = stubIntersectionObserver()
      const { unmount } = render(<AcaoStage />)
      observer.emit(0.8)
      advance(10_000)
      expect(stage().getAttribute('data-state'), entry.type).toBe('final')
      observer.emit(0)
      observer.emit(1)
      advance(10_000)
      expect(stage().getAttribute('data-state'), entry.type).toBe('final')
      expect(caption()).toBe('Você só confirma. O resto ela faz.')
      // O seletor e o repetir começam as coisas.
      click(screen.getByRole('button', { name: 'Ver a cena de novo' }))
      expect(stage().getAttribute('data-state')).toBe('playing')
      unmount()
      vi.restoreAllMocks()
    }
  })

  it('quem chegou rolando vê a cena tocar, mesmo que a ilha só hidrate com o palco já à vista', () => {
    vi.spyOn(performance, 'getEntriesByType').mockReturnValue([{ type: 'navigate', name: 'https://luvela.com.br/' } as unknown as PerformanceEntry])
    const observer = stubIntersectionObserver()
    render(<AcaoStage />)
    observer.emit(0.7)
    expect(stage().getAttribute('data-state')).toBe('playing')
    advance(FADE_MS + 4200)
    expect(stage().getAttribute('data-state')).toBe('waiting')
    vi.restoreAllMocks()
  })

  it('"abriu aqui": recarregar, voltar ou um # no endereço que abriu a página', () => {
    const view = (entry: object | undefined, hash = '') => ({ performance: { getEntriesByType: () => (entry ? [entry] : []) }, location: { hash } }) as unknown as Window
    expect(openedHere(view({ type: 'navigate', name: 'https://luvela.com.br/' }))).toBe(false)
    // O # entrou depois, por um clique na própria página: o endereço que abriu a página não o tinha.
    expect(openedHere(view({ type: 'navigate', name: 'https://luvela.com.br/' }, '#acao'))).toBe(false)
    expect(openedHere(view({ type: 'navigate', name: 'https://luvela.com.br/#acao' }, '#acao'))).toBe(true)
    expect(openedHere(view({ type: 'reload', name: 'https://luvela.com.br/' }))).toBe(true)
    expect(openedHere(view({ type: 'back_forward', name: 'https://luvela.com.br/' }))).toBe(true)
    // Sem a medição da navegação, vale o # do endereço.
    expect(openedHere(view(undefined))).toBe(false)
    expect(openedHere(view(undefined, '#acao'))).toBe(true)
    expect(openedHere(null)).toBe(false)
  })

  it('quem escolheu uma situação antes não é atropelado pela primeira vez', () => {
    const observer = stubIntersectionObserver()
    render(<AcaoStage />)
    observer.emit(0.4)
    click(pickButton('Cliente sumiu'))
    advance(FADE_MS + 600)
    observer.emit(0.9)
    expect(stage().getAttribute('data-scene')).toBe('sumiu')
    advance(400)
    expect(stage().getAttribute('data-state')).toBe('waiting')
  })

  it('para com menos de 35% do palco à vista e volta do mesmo passo', () => {
    const observer = stubIntersectionObserver()
    render(<AcaoStage />)
    observer.emit(0)
    observer.emit(0.6)
    advance(FADE_MS + 500)
    expect(messages('cliente')).toEqual(['horario-1'])
    observer.emit(0.2)
    advance(60_000)
    expect(stage().getAttribute('data-state')).toBe('playing')
    expect(messages('cliente')).toEqual(['horario-1'])
    observer.emit(0.4)
    advance(1199)
    expect(messages('cliente')).toEqual(['horario-1'])
    advance(1)
    expect(messages('cliente')).toEqual(['horario-1', 'horario-2'])
  })

  it('para com a aba escondida', () => {
    const observer = stubIntersectionObserver()
    render(<AcaoStage />)
    observer.emit(0)
    observer.emit(1)
    advance(FADE_MS + 500)
    const visibility = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden')
    act(() => void document.dispatchEvent(new Event('visibilitychange')))
    advance(60_000)
    expect(messages('cliente')).toEqual(['horario-1'])
    visibility.mockReturnValue('visible')
    act(() => void document.dispatchEvent(new Event('visibilitychange')))
    advance(1200)
    expect(messages('cliente')).toEqual(['horario-1', 'horario-2'])
    visibility.mockRestore()
  })
})

describe('o baralho (celular)', () => {
  it('o botão diz qual aparelho está na frente; à espera do toque é sempre o do dono, e o visitante pode trocar', () => {
    render(<AcaoStage />)
    const group = screen.getByRole('group', { name: 'Qual celular ver' })
    const [customer, owner] = within(group).getAllByRole('button')
    expect([customer.textContent, owner.textContent]).toEqual(['Cliente', 'Você'])
    expect(stage().getAttribute('data-acao-front')).toBe('cliente')
    expect([customer.getAttribute('aria-pressed'), owner.getAttribute('aria-pressed')]).toEqual(['true', 'false'])
    expect([phone('cliente').getAttribute('data-deck'), phone('dono').getAttribute('data-deck')]).toEqual(['front', 'back'])

    click(owner)
    expect(stage().getAttribute('data-acao-front')).toBe('dono')
    expect([phone('cliente').getAttribute('data-deck'), phone('dono').getAttribute('data-deck')]).toEqual(['back', 'front'])

    // Tocando, o baralho segue a cena.
    click(pickButton('Cliente pede horário'))
    advance(FADE_MS + 400)
    expect(stage().getAttribute('data-acao-front')).toBe('cliente')
    advance(3800)
    expect(stage().getAttribute('data-state')).toBe('waiting')
    expect(stage().getAttribute('data-acao-front')).toBe('dono')
    expect(owner.getAttribute('aria-pressed')).toBe('true')

    click(customer)
    expect(stage().getAttribute('data-acao-front')).toBe('cliente')
    // O foco num botão do cartão traz o celular do dono de volta para a frente.
    act(() => screen.getByRole('button', { name: 'Marcar (confirmar na cena)' }).focus())
    expect(stage().getAttribute('data-acao-front')).toBe('dono')
  })

  it('na cena da nota o outro celular é o do fornecedor', () => {
    render(<AcaoStage />)
    playTo('Chegou uma nota fiscal')
    const group = screen.getByRole('group', { name: 'Qual celular ver' })
    expect(within(group).getAllByRole('button')[0].textContent).toBe('Fornecedor')
    expect(within(phone('cliente')).getByRole('group').getAttribute('aria-label')).toBe('Celular do fornecedor: conversa com a Cantina da Praça')
    expect(phone('cliente').textContent).toContain('NF-e 4821.pdf')
    // A miniatura da nota ao lado do texto, no app do dono.
    expect(phone('dono').querySelector('[data-msg="nota-4"] [data-object="nota"]')).not.toBeNull()
  })
})

describe('menos movimento', () => {
  it('nada toca: o seletor troca conversas terminadas na hora, sem botões no cartão e sem repetir', () => {
    stubReducedMotion(true)
    const observer = stubIntersectionObserver()
    render(<AcaoStage />)
    observer.emit(0)
    observer.emit(1)
    advance(10_000)
    expect(stage().getAttribute('data-state')).toBe('final')
    expect(screen.getByRole('button', { name: 'Ver a cena de novo', hidden: true }).className).toContain('invisible')

    click(pickButton('Cobrança no Pix'))
    expect(stage().getAttribute('data-scene')).toBe('pix')
    expect(stage().getAttribute('data-state')).toBe('final')
    expect(pickButton('Cobrança no Pix').getAttribute('aria-pressed')).toBe('true')
    expect(messages('cliente')).toEqual(['pix-1', 'pix-2', 'pix-4', 'pix-5', 'pix-6'])
    expect(messages('dono')).toEqual(['pix-3', 'pix-recibo', 'pix-recebido'])
    expect(phone('cliente').querySelector('[data-acao-thread]')?.className).toContain('opacity-100')
    expect(stage().querySelectorAll('[data-acao-confirm], [data-acao-decline], [data-object="aprovacao"]')).toHaveLength(0)
    expect(stage().querySelectorAll('ol > li[aria-hidden]')).toHaveLength(0)
    expect(caption()).toBe('Você só confirma. O resto ela faz.')
    advance(10_000)
    expect(stage().getAttribute('data-state')).toBe('final')
  })

  it('ligar "reduzir movimento" no meio de uma cena mostra a conversa terminada', () => {
    const motion = stubReducedMotion(false)
    render(<AcaoStage />)
    playTo('Cliente pede horário')
    expect(stage().getAttribute('data-state')).toBe('waiting')
    motion.set(true)
    expect(stage().getAttribute('data-state')).toBe('final')
    expect(stage().querySelectorAll('[data-acao-confirm]')).toHaveLength(0)
    expect(messages('dono')).toEqual(['horario-5', 'horario-recibo', 'horario-7'])
  })
})

describe('acessibilidade (axe)', () => {
  it('sem violações com a cena terminada, à espera do toque, depois do toque e recusada', async () => {
    const { container } = render(<AcaoStage />)
    expect(await violations(container)).toEqual([])

    vi.useFakeTimers()
    playTo('Cobrança no Pix')
    expect(stage().getAttribute('data-state')).toBe('waiting')
    expect(await violations(container)).toEqual([])

    vi.useFakeTimers()
    click(screen.getByRole('button', { name: 'Enviar (confirmar na cena)' }))
    advance(5000)
    expect(stage().getAttribute('data-state')).toBe('done')
    expect(await violations(container)).toEqual([])

    vi.useFakeTimers()
    playTo('Cliente sumiu')
    click(screen.getByRole('button', { name: 'Agora não (recusar na cena)' }))
    advance(5000)
    expect(stage().getAttribute('data-state')).toBe('declined')
    expect(await violations(container)).toEqual([])
  }, 60_000)

  it('a seção inteira, como o servidor a entrega', async () => {
    vi.useRealTimers()
    const container = document.createElement('main')
    container.innerHTML = renderToString(<Acao />)
    container.querySelector('[data-island="acao"]')!.innerHTML = renderToString(<AcaoStage />)
    document.body.append(container)
    expect(await violations(container)).toEqual([])
    container.remove()
  }, 60_000)
})
