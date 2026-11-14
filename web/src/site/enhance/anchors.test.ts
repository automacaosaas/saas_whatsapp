import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ALIGN_TOLERANCE_PX, FULL_LAYOUT_CLASS, AIM_BUDGET_MS, SCROLL_QUIET_MS, SETTLE_MS, hashTarget, landingTop, settleAnchors } from './anchors'

// Âncoras da própria página: o destino para sempre no mesmo lugar, mesmo que algo acima mude de altura no caminho, e
// a conferência nunca atropela uma rolagem em curso.

let stop: () => void = () => undefined
let scrollY = 0

/** Um alvo que "está" a `top` px do alto da janela, e anota cada vez que a página mira nele de novo. */
function target(id: string, top: () => number, marginTop = '0px') {
  const el = document.createElement('section')
  el.id = id
  el.style.scrollMarginTop = marginTop
  el.getBoundingClientRect = () => ({ top: top(), bottom: top() + 400, left: 0, right: 0, width: 0, height: 400, x: 0, y: top(), toJSON: () => ({}) }) as DOMRect
  const calls: ScrollIntoViewOptions[] = []
  el.scrollIntoView = (options?: boolean | ScrollIntoViewOptions) => void calls.push(options as ScrollIntoViewOptions)
  document.body.append(el)
  return { el, calls }
}

const link = (href: string) => {
  const a = document.createElement('a')
  a.setAttribute('href', href)
  a.innerHTML = '<span>ir</span>'
  a.addEventListener('click', (event) => event.preventDefault())
  document.body.append(a)
  return a
}

const click = (a: HTMLElement) => (a.firstElementChild ?? a).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }))

/** Duas leituras iguais da posição: a página parou e o destino é conferido. */
const quiet = () => vi.advanceTimersByTime(SCROLL_QUIET_MS * 2 + 10)

beforeEach(() => {
  vi.useFakeTimers()
  scrollY = 0
  Object.defineProperty(window, 'scrollY', { get: () => scrollY, configurable: true })
  document.body.innerHTML = ''
  document.documentElement.classList.remove(FULL_LAYOUT_CLASS)
  document.documentElement.style.scrollPaddingTop = '88px'
  history.replaceState(null, '', '/')
})

afterEach(() => {
  stop()
  stop = () => undefined
  vi.useRealTimers()
  vi.unstubAllGlobals()
  document.documentElement.style.scrollPaddingTop = ''
  document.documentElement.classList.remove(FULL_LAYOUT_CLASS)
  history.replaceState(null, '', '/')
})

describe('onde o alvo deve parar', () => {
  it('a folga da página (scroll-padding-top) mais a margem do alvo (scroll-margin-top, que pode ser negativa)', () => {
    expect(landingTop(target('a', () => 0).el)).toBe(88)
    expect(landingTop(target('b', () => 0, '-144px').el)).toBe(-56)
    expect(landingTop(target('c', () => 0, '12px').el)).toBe(100)
  })

  it('o alvo de um endereço: só um # com id que existe', () => {
    const { el } = target('planos', () => 0)
    expect(hashTarget(document, '#planos')).toBe(el)
    expect(hashTarget(document, '#nada')).toBeNull()
    expect(hashTarget(document, '#')).toBeNull()
    expect(hashTarget(document, '')).toBeNull()
    expect(hashTarget(document, null)).toBeNull()
    expect(hashTarget(document, '#%E0%A4%A')).toBeNull()
    target('ação', () => 0)
    expect(hashTarget(document, '#a%C3%A7%C3%A3o')?.id).toBe('ação')
  })
})

describe('o clique numa âncora', () => {
  it('faz as seções abaixo da dobra se desenharem inteiras antes do pulo', () => {
    target('planos', () => 88)
    const a = link('#planos')
    const out = link('/entrar')
    const top = link('#')
    stop = settleAnchors(document)
    click(out)
    click(top)
    expect(document.documentElement.classList.contains(FULL_LAYOUT_CLASS)).toBe(false)
    click(a)
    expect(document.documentElement.classList.contains(FULL_LAYOUT_CLASS)).toBe(true)
  })

  it('quando a rolagem para no lugar certo, não mexe em nada (e confere mais uma vez um instante depois)', () => {
    const { calls } = target('planos', () => 88.4)
    stop = settleAnchors(document)
    click(link('#planos'))
    quiet()
    vi.advanceTimersByTime(SETTLE_MS + SCROLL_QUIET_MS)
    expect(calls).toHaveLength(0)
    expect(vi.getTimerCount()).toBe(0)
  })

  it('quando algo acima mudou de altura e a rolagem parou fora do lugar, mira no alvo de novo, com rolagem suave', () => {
    let top = 900
    const { calls } = target('planos', () => top)
    stop = settleAnchors(document)
    click(link('#planos'))
    // A rolagem suave anda (a posição muda a cada leitura) e termina 37 px abaixo do ponto.
    for (const [y, at] of [[200, 700], [500, 400], [700, 200], [775, 125]]) {
      scrollY = y
      top = at
      window.dispatchEvent(new Event('scroll'))
      vi.advanceTimersByTime(60)
      expect(calls).toHaveLength(0)
    }
    quiet()
    expect(calls).toEqual([{ block: 'start', behavior: 'smooth' }])
    // A correção chega: a página para no lugar e nada mais é pedido.
    scrollY = 812
    top = 88
    window.dispatchEvent(new Event('scroll'))
    quiet()
    vi.advanceTimersByTime(SETTLE_MS + SCROLL_QUIET_MS)
    expect(calls).toHaveLength(1)
    expect(vi.getTimerCount()).toBe(0)
  })

  it('nunca confere com a página andando, mesmo sem eventos de rolagem (aparelho engasgado): a posição é que manda', () => {
    const { calls } = target('planos', () => 900 - scrollY)
    stop = settleAnchors(document)
    click(link('#planos'))
    // 2 s de rolagem em que nenhum evento chega, só a posição muda entre uma leitura e outra.
    for (let t = 0; t < 2000; t += SCROLL_QUIET_MS) {
      scrollY += 30
      vi.advanceTimersByTime(SCROLL_QUIET_MS)
      expect(calls).toHaveLength(0)
    }
    // Parou fora do lugar: só agora mira de novo.
    quiet()
    expect(calls).toHaveLength(1)
  })

  it('a rolagem que demora a começar não leva um pulo por cima: a correção é sempre outra rolagem suave', () => {
    const { calls } = target('planos', () => 900)
    stop = settleAnchors(document)
    click(link('#planos'))
    quiet()
    expect(calls).toHaveLength(1)
    expect(calls[0].behavior).toBe('smooth')
    expect(calls[0].behavior).not.toBe('instant')
  })

  it('com "reduzir movimento" não há animação: a correção é direta', () => {
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('reduce'), media: query }))
    const { calls } = target('planos', () => 500)
    stop = settleAnchors(document)
    click(link('#planos'))
    quiet()
    expect(calls).toEqual([{ block: 'start', behavior: 'instant' }])
  })

  it('com `scrollend`, confere assim que a rolagem termina', () => {
    Object.defineProperty(window, 'onscrollend', { value: null, configurable: true, writable: true })
    try {
      let top = 600
      const { calls } = target('tudo', () => top)
      stop = settleAnchors(document)
      click(link('#tudo'))
      top = 88 + ALIGN_TOLERANCE_PX + 1
      window.dispatchEvent(new Event('scrollend'))
      expect(calls).toHaveLength(1)
      // Sem alvo pendente (a pessoa assumiu), um `scrollend` qualquer não faz nada.
      window.dispatchEvent(new Event('wheel'))
      window.dispatchEvent(new Event('scrollend'))
      expect(calls).toHaveLength(1)
    } finally {
      Reflect.deleteProperty(window, 'onscrollend')
    }
  })

  it('depois de chegar, se algo ainda mexe na altura (uma ilha que hidrata), mira de novo', () => {
    let top = 88
    const { calls } = target('acao', () => top)
    stop = settleAnchors(document)
    click(link('#acao'))
    quiet()
    expect(calls).toHaveLength(0)
    // 600 ms depois de chegar, o que está acima cresce 200 px e empurra o alvo.
    vi.advanceTimersByTime(600)
    top = 288
    vi.advanceTimersByTime(SETTLE_MS - 600)
    expect(calls).toEqual([{ block: 'start', behavior: 'smooth' }])
    // A correção chega; a página confere duas vezes e sossega.
    top = 88
    vi.advanceTimersByTime(SETTLE_MS * 3)
    expect(calls).toHaveLength(1)
    expect(vi.getTimerCount()).toBe(0)
  })

  it('mira de novo só por um tempo depois do clique (um alvo que nunca chega não vira laço)', () => {
    const { calls } = target('planos', () => 700)
    stop = settleAnchors(document)
    click(link('#planos'))
    vi.advanceTimersByTime(AIM_BUDGET_MS - 10)
    const during = calls.length
    expect(during).toBeGreaterThan(4)
    vi.advanceTimersByTime(60_000)
    // Passado o tempo, no máximo a conferência que já estava marcada; depois, nada.
    expect(calls.length - during).toBeLessThanOrEqual(1)
    expect(vi.getTimerCount()).toBe(0)
  })

  it('o limite é de tempo, não de vezes: miradas perdidas num quadro travado não esgotam as tentativas', () => {
    let top = 700
    const { calls } = target('planos', () => top)
    stop = settleAnchors(document)
    click(link('#planos'))
    // 2 s em que a página não sai do lugar (um quadro travado): cada conferência mira de novo, sem efeito.
    vi.advanceTimersByTime(2000)
    expect(calls.length).toBeGreaterThan(4)
    // A página destrava longe do alvo e ainda há tempo: ela mira mais uma vez, e desta vez chega.
    const before = calls.length
    vi.advanceTimersByTime(SCROLL_QUIET_MS * 2 + 10)
    expect(calls.length).toBeGreaterThan(before)
    top = 88
    vi.advanceTimersByTime(SETTLE_MS * 3)
    expect(vi.getTimerCount()).toBe(0)
  })

  it('o `scrollend` e o timer chegando juntos contam como UMA conferência: a segunda vem 1,2 s depois', () => {
    vi.stubGlobal('onscrollend', null)
    let top = 88
    const { calls } = target('acao', () => top)
    stop = settleAnchors(document)
    click(link('#acao'))
    // A rolagem termina no lugar: o `scrollend` confere, e o timer de 160 ms confere logo em seguida.
    window.dispatchEvent(new Event('scrollend'))
    vi.advanceTimersByTime(SCROLL_QUIET_MS + 10)
    window.dispatchEvent(new Event('scrollend'))
    expect(vi.getTimerCount()).toBe(1)
    // 600 ms depois de chegar, o que está acima cresce e empurra o alvo: a segunda conferência ainda existe e corrige.
    vi.advanceTimersByTime(600)
    top = 288
    vi.advanceTimersByTime(SETTLE_MS - 600 - SCROLL_QUIET_MS)
    expect(calls).toEqual([{ block: 'start', behavior: 'smooth' }])
    top = 88
    vi.advanceTimersByTime(SETTLE_MS * 3)
    expect(calls).toHaveLength(1)
    expect(vi.getTimerCount()).toBe(0)
  })

  it('o ponto certo respeita a margem do alvo: a seção desconta o respiro dela', () => {
    const { calls } = target('acao', () => -56, '-144px')
    stop = settleAnchors(document)
    click(link('#acao'))
    quiet()
    vi.advanceTimersByTime(SETTLE_MS * 2)
    expect(calls).toHaveLength(0)
  })

  it('se a pessoa assume a rolagem no meio (roda, toque, teclado ou um clique), nada é corrigido por cima dela', () => {
    for (const type of ['wheel', 'touchstart', 'keydown', 'pointerdown']) {
      document.body.innerHTML = ''
      const { calls } = target('planos', () => 500)
      stop()
      stop = settleAnchors(document)
      click(link('#planos'))
      window.dispatchEvent(new Event(type))
      window.dispatchEvent(new Event('scroll'))
      vi.advanceTimersByTime(SETTLE_MS * 3)
      expect(calls, type).toHaveLength(0)
      expect(vi.getTimerCount()).toBe(0)
    }
  })

  it('o Enter num link (teclado e depois clique) continua valendo', () => {
    const { calls } = target('planos', () => 500)
    stop = settleAnchors(document)
    const a = link('#planos')
    window.dispatchEvent(new Event('keydown'))
    click(a)
    quiet()
    expect(calls).toHaveLength(1)
  })

  it('um link para um id que não existe só liga o desenho inteiro', () => {
    stop = settleAnchors(document)
    click(link('#fantasma'))
    expect(document.documentElement.classList.contains(FULL_LAYOUT_CLASS)).toBe(true)
    expect(vi.getTimerCount()).toBe(0)
  })

  it('desligado, para de ouvir e esquece o alvo pendente', () => {
    const { calls } = target('planos', () => 500)
    const off = settleAnchors(document)
    const a = link('#planos')
    click(a)
    off()
    vi.advanceTimersByTime(SETTLE_MS * 2)
    expect(calls).toHaveLength(0)
    document.documentElement.classList.remove(FULL_LAYOUT_CLASS)
    click(a)
    expect(document.documentElement.classList.contains(FULL_LAYOUT_CLASS)).toBe(false)
  })
})

describe('a página que abre com um # no endereço', () => {
  it('se desenha inteira na hora e confere o lugar do alvo depois de carregar', () => {
    const { calls } = target('perguntas', () => 300)
    history.replaceState(null, '', '/#perguntas')
    stop = settleAnchors(document)
    expect(document.documentElement.classList.contains(FULL_LAYOUT_CLASS)).toBe(true)
    // O jsdom já está em `complete`: a conferência vem com a página parada.
    quiet()
    expect(calls).toHaveLength(1)
  })

  it('se a pessoa já rolou por conta própria, não puxa de volta', () => {
    const { calls } = target('perguntas', () => 300)
    history.replaceState(null, '', '/#perguntas')
    stop = settleAnchors(document)
    window.dispatchEvent(new Event('wheel'))
    vi.advanceTimersByTime(SETTLE_MS * 2)
    expect(calls).toHaveLength(0)
  })

  it('voltar e avançar (hashchange) também confere o lugar', () => {
    const { calls } = target('tudo', () => 420)
    stop = settleAnchors(document)
    history.replaceState(null, '', '/#tudo')
    window.dispatchEvent(new Event('hashchange'))
    expect(document.documentElement.classList.contains(FULL_LAYOUT_CLASS)).toBe(true)
    quiet()
    expect(calls).toHaveLength(1)
  })
})
