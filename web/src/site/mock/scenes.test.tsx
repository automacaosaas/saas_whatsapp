import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { LazyMotion, domAnimation } from 'motion/react'
import type { ReactNode } from 'react'
import { renderToString } from 'react-dom/server'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fill } from '../brand'
import { Chapters } from './Chapters'
import { S1Conversa } from './S1Conversa'
import { S2Voz } from './S2Voz'
import { S3Cerebro } from './S3Cerebro'
import { S4Notas } from './S4Notas'
import { S5DeOlho } from './S5DeOlho'
import { S6Confianca, S6Scene } from './S6Confianca'
import { IDLE_GHOST_MS, S1_TEXT, S2_TEXT, S3_TEXT, S4_TEXT, S5_TEXT, S6_TEXT } from './scripts'
import { fakeClock } from './testClock'

// As cenas simuladas (docs/MIRA_SITE.md, seção 9): o servidor desenha o fim; a interação do fim é de verdade, com
// "(exemplo)" no nome; a região `status` fala só o que a pessoa fez; e a cena toca quando entra na tela.

/** Um IntersectionObserver de mentira: o teste diz o quanto de cada elemento está à vista. */
class FakeObserver {
  static all: FakeObserver[] = []
  readonly targets = new Set<Element>()
  readonly callback: IntersectionObserverCallback
  constructor(callback: IntersectionObserverCallback) {
    this.callback = callback
    FakeObserver.all.push(this)
  }
  observe(el: Element) {
    this.targets.add(el)
  }
  unobserve(el: Element) {
    this.targets.delete(el)
  }
  disconnect() {
    this.targets.clear()
  }
  takeRecords() {
    return []
  }
  static show(el: Element, ratio: number) {
    for (const io of FakeObserver.all) {
      if (!io.targets.has(el)) continue
      const entry = {
        target: el,
        isIntersecting: ratio > 0,
        intersectionRatio: ratio,
        boundingClientRect: el.getBoundingClientRect(),
      } as unknown as IntersectionObserverEntry
      io.callback([entry], io as unknown as IntersectionObserver)
    }
  }
}

/** O texto como o Testing Library compara (o espaço que não quebra vira espaço comum). */
const spaced = (text: string) => text.replace(/\u00a0/g, ' ')

const motion = (node: ReactNode) => <LazyMotion features={domAnimation}>{node}</LazyMotion>

beforeEach(() => {
  FakeObserver.all = []
  vi.stubGlobal('IntersectionObserver', FakeObserver)
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('no servidor: o estado final, sem botões de verdade', () => {
  it.each([
    ['S1', <S1Conversa />, fill(S1_TEXT.reply)],
    ['S2', <S2Voz />, S2_TEXT.payable.receipt],
    ['S3', <S3Cerebro />, S3_TEXT.gap],
    ['S4', <S4Notas />, S4_TEXT.summaries[2]],
    ['S5', <S5DeOlho />, S5_TEXT.proposal.title],
    ['S6', <S6Scene />, S6_TEXT.card.question],
  ])('%s', (_name, scene, text) => {
    const html = renderToString(motion(scene))
    const container = document.createElement('div')
    container.innerHTML = html
    expect(container.textContent).toContain(text)
    // Antes de hidratar, tudo é desenho: sem script, nenhum botão que não faz nada.
    expect(container.querySelectorAll('button')).toHaveLength(0)
    expect(container.querySelectorAll('[role="status"]')).toHaveLength(1)
    expect(container.querySelector('[role="status"]')?.textContent).toBe('')
    // A legenda honesta e o selo de exemplo.
    expect(container.querySelector('figcaption')?.textContent).toMatch(/exemplo|simulação/i)
    expect(container.textContent).toContain('Exemplo')
  })

  it('as ilhas renderizam inteiras (os cinco capítulos e a S6 com os passos)', () => {
    const chapters = document.createElement('div')
    chapters.innerHTML = renderToString(<Chapters />)
    expect(chapters.querySelectorAll('h3')).toHaveLength(5)
    expect(chapters.querySelectorAll('figure')).toHaveLength(5)
    expect(chapters.querySelector('a[href="#numeros"]')?.textContent).toBe('Teste interno: ~7 s do pedido aos recibos')
    const trust = document.createElement('div')
    trust.innerHTML = renderToString(<S6Confianca />)
    expect(trust.querySelectorAll('ol')[1]?.querySelectorAll('li')).toHaveLength(4)
    expect(trust.textContent).toContain('Esperando o seu ok')
  })
})

describe('a interação do fim (com menos movimento: a cena fica parada no fim)', () => {
  it('S1: "Desfazer (exemplo)" desfaz o lembrete, fala uma vez e o foco não se perde', () => {
    render(motion(<S1Conversa reduced />))
    const status = screen.getByRole('status')
    expect(status).toHaveTextContent('')
    expect(screen.queryByRole('button', { name: /Ver de novo/ })).not.toBeInTheDocument()
    // Só um botão de verdade na cena: os outros "Corrigir" e "Desfazer" são desenho.
    expect(screen.getAllByRole('button')).toHaveLength(1)
    fireEvent.click(screen.getByRole('button', { name: 'Desfazer (exemplo)' }))
    expect(screen.getByText(S1_TEXT.reminder.undone, { selector: 'span' })).toBeVisible()
    expect(status).toHaveTextContent(S1_TEXT.reminder.undone)
    expect(document.activeElement).toHaveTextContent(S1_TEXT.reminder.undone)
  })

  it('S2: "Corrigir (exemplo)" devolve o texto à caixa com a frase do app', () => {
    const { container } = render(motion(<S2Voz reduced />))
    fireEvent.click(screen.getByRole('button', { name: 'Corrigir (exemplo)' }))
    expect(screen.getByRole('status')).toHaveTextContent(S2_TEXT.check)
    const composer = container.querySelector('[aria-hidden="true"].relative.w-full') as HTMLElement
    expect(composer).toHaveTextContent(S2_TEXT.heard)
  })

  it('S3: "Me contar (exemplo)" diz o que o app faria', () => {
    render(motion(<S3Cerebro reduced />))
    fireEvent.click(screen.getByRole('button', { name: 'Me contar (exemplo)' }))
    expect(screen.getByRole('status')).toHaveTextContent(S3_TEXT.teachResult)
    // As seis informações, cada uma com a origem.
    expect(screen.getAllByText(/Do seu site · 9 nov/)).toHaveLength(5)
    expect(screen.getByText(/Você me contou no chat · 9 nov/)).toBeInTheDocument()
  })

  it('S4: "Baixar para o contador (exemplo)" monta o pacote sem baixar nada', () => {
    vi.useFakeTimers()
    render(motion(<S4Notas reduced />))
    const button = screen.getByRole('button', { name: 'Baixar para o contador (exemplo)' })
    fireEvent.click(button)
    expect(screen.getByRole('status')).toHaveTextContent(S4_TEXT.packing)
    act(() => {
      vi.advanceTimersByTime(600)
    })
    expect(screen.getByRole('status')).toHaveTextContent(S4_TEXT.packageDone)
    expect(screen.getByText(S4_TEXT.packageDone, { selector: 'span' })).toBeVisible()
    // O botão continua lá (o foco não cai no começo da página).
    expect(screen.getByRole('button', { name: /Baixar para o contador \(exemplo\)/ })).toBeInTheDocument()
    expect(screen.getByText(spaced(S4_TEXT.summaries[2]))).toBeInTheDocument()
  })

  it('S5: "Feito" e "Adiar" funcionam no exemplo, com os horários exatos', () => {
    const { unmount } = render(motion(<S5DeOlho reduced />))
    fireEvent.click(screen.getByRole('button', { name: 'Feito: Pagar o freelancer (exemplo)' }))
    expect(screen.getByRole('status')).toHaveTextContent(S5_TEXT.bill.done)
    unmount()

    render(motion(<S5DeOlho reduced />))
    const snooze = screen.getByRole('button', { name: 'Adiar: Pagar o freelancer (exemplo)' })
    expect(snooze).toHaveAttribute('aria-expanded', 'false')
    fireEvent.click(snooze)
    expect(snooze).toHaveAttribute('aria-expanded', 'true')
    const options = screen.getByRole('list', { name: /Quando eu te lembro de novo/ })
    expect(within(options).getAllByRole('button').map((b) => b.textContent)).toEqual(S5_TEXT.snooze.map((o) => o.label))
    fireEvent.click(within(options).getByRole('button', { name: 'Amanhã às 9h (exemplo)' }))
    expect(screen.getByRole('status')).toHaveTextContent('Pronto! Te lembro de “Pagar o freelancer” amanhã às 9h.')
  })

  it('S5: "Ver proposta (exemplo)" diz o que o app abriria', () => {
    render(motion(<S5DeOlho reduced />))
    fireEvent.click(screen.getByRole('button', { name: 'Ver proposta (exemplo)' }))
    expect(screen.getByRole('status')).toHaveTextContent(S5_TEXT.proposal.result)
  })

  it('S6: "Anotar (exemplo)" salva e os passos 3 e 4 ficam feitos; "Agora não" descarta', () => {
    vi.useFakeTimers()
    const { unmount } = render(motion(<S6Scene reduced />))
    const steps = screen.getByRole('list', { name: fill('O que {a nome} faz com um dado de pagamento') })
    expect(within(steps).getAllByText('Feito')).toHaveLength(2)
    fireEvent.click(screen.getByRole('button', { name: 'Anotar (exemplo)' }))
    expect(screen.getByRole('status')).toHaveTextContent(S6_TEXT.saving)
    act(() => {
      vi.advanceTimersByTime(400)
    })
    expect(screen.getByRole('status')).toHaveTextContent(S6_TEXT.receipt)
    expect(within(steps).getAllByText('Feito')).toHaveLength(4)
    unmount()

    render(motion(<S6Scene reduced />))
    fireEvent.click(screen.getByRole('button', { name: 'Agora não (exemplo)' }))
    expect(screen.getByRole('status')).toHaveTextContent(S6_TEXT.nothing)
    expect(screen.getByText('Descartado', { selector: 'span.shrink-0.text-xs' })).toBeInTheDocument()
    expect(within(screen.getByRole('list', { name: fill('O que {a nome} faz com um dado de pagamento') })).getByText(S6_TEXT.nothing)).toBeInTheDocument()
  })

  it('com menos movimento, o ponteiro fantasma nunca faz nada sozinho', () => {
    vi.useFakeTimers()
    const { container } = render(motion(<S6Scene reduced />))
    FakeObserver.show(container.querySelector('figure') as Element, 1)
    act(() => {
      vi.advanceTimersByTime(IDLE_GHOST_MS * 3)
    })
    expect(screen.getByRole('button', { name: 'Anotar (exemplo)' })).toBeInTheDocument()
  })
})

describe('a cena toca quando entra na tela', () => {
  it('S1: hidratada fora da tela volta ao começo; à vista, toca; no fim, "Ver de novo"', () => {
    const clock = fakeClock()
    const { container } = render(motion(<S1Conversa reduced={false} clock={clock} />))
    const figure = container.querySelector('figure') as Element
    // O que ainda não apareceu nem está no DOM (fica `hidden` e vazio).
    const bubble = () => screen.queryByText(S1_TEXT.typed, { selector: 'div' })
    const reply = () => screen.queryByText(fill(S1_TEXT.reply))
    // Primeira medida: fora da tela. A cena volta ao começo (a conversa some) e espera.
    act(() => FakeObserver.show(figure, 0))
    expect(bubble()).toBeNull()
    act(() => clock.advance(10_000))
    expect(bubble()).toBeNull()
    // À vista: toca.
    act(() => FakeObserver.show(figure, 0.6))
    act(() => clock.advance(4000))
    expect(bubble()).toBeVisible()
    expect(reply()).toBeNull()
    // Saiu da tela: pausa (o tempo não anda).
    act(() => FakeObserver.show(figure, 0))
    act(() => clock.advance(10_000))
    expect(reply()).toBeNull()
    act(() => FakeObserver.show(figure, 0.6))
    act(() => clock.advance(5000))
    expect(reply()).toBeVisible()
    // Tocar não fala nada (a região só fala o que a pessoa faz).
    expect(screen.getByRole('status')).toHaveTextContent('')
    const replay = screen.getByRole('button', { name: 'Ver de novo: a conversa' })
    fireEvent.click(replay)
    expect(bubble()).toBeNull()
    act(() => clock.advance(4000))
    expect(bubble()).toBeVisible()
  })

  it('hidratada já à vista, fica no fim', () => {
    const clock = fakeClock()
    const { container } = render(motion(<S3Cerebro reduced={false} clock={clock} />))
    act(() => FakeObserver.show(container.querySelector('figure') as Element, 0.8))
    expect(screen.getByText(S3_TEXT.gap)).toBeVisible()
    expect(screen.getByRole('button', { name: 'Ver de novo: o Cérebro' })).toBeInTheDocument()
  })

  it('uma cena toca por vez: a que começa pausa a outra', () => {
    const clock = fakeClock()
    const first = render(motion(<S1Conversa reduced={false} clock={clock} />))
    const second = render(motion(<S2Voz reduced={false} clock={clock} />))
    const f1 = first.container.querySelector('figure') as Element
    const f2 = second.container.querySelector('figure') as Element
    act(() => {
      FakeObserver.show(f1, 0)
      FakeObserver.show(f2, 0)
    })
    act(() => FakeObserver.show(f1, 0.6))
    act(() => clock.advance(1000))
    act(() => FakeObserver.show(f2, 0.6))
    act(() => clock.advance(10_000))
    // A S2 tocou até o fim; a S1 parou onde estava (a mensagem ainda não subiu).
    expect(within(second.container).getByText(spaced(S2_TEXT.payable.receipt))).toBeVisible()
    expect(within(first.container).queryByText(S1_TEXT.typed, { selector: 'div' })).toBeNull()
  })

  it('S6 espera a pessoa; sem toque por 6 s à vista, o ponteiro fantasma anota (sem falar nada)', () => {
    vi.useFakeTimers()
    const clock = fakeClock()
    const { container } = render(motion(<S6Scene reduced={false} clock={clock} />))
    act(() => FakeObserver.show(container.querySelector('figure') as Element, 0.9))
    act(() => {
      vi.advanceTimersByTime(IDLE_GHOST_MS - 100)
    })
    expect(screen.getByRole('button', { name: 'Anotar (exemplo)' })).toBeInTheDocument()
    act(() => {
      vi.advanceTimersByTime(100)
    })
    act(() => {
      vi.advanceTimersByTime(700)
    })
    act(() => {
      vi.advanceTimersByTime(160)
    })
    act(() => {
      vi.advanceTimersByTime(400)
    })
    expect(screen.getByText(S6_TEXT.receipt)).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('')
  })
})

describe('nada some diante da pessoa', () => {
  it('hidratada com só um pedaço à vista, a cena fica no fim (não volta ao começo na frente dela)', () => {
    const clock = fakeClock()
    const { container } = render(motion(<S1Conversa reduced={false} clock={clock} />))
    act(() => FakeObserver.show(container.querySelector('figure') as Element, 0.3))
    expect(screen.getByText(S1_TEXT.typed, { selector: 'div' })).toBeVisible()
    act(() => clock.advance(10_000))
    expect(screen.getByText(S1_TEXT.typed, { selector: 'div' })).toBeVisible()
  })
})
