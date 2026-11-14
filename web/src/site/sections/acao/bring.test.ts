import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { EDGE_PX, NAV_FALLBACK_PX, NEAR_BOTTOM_PX, QUIET_MS, bringIntoView, landingScroll, stageSpan } from './bring'
import type { Span } from './bring'

describe('onde o palco para depois de uma escolha', () => {
  const NAV = 88

  it('cabe na janela: o alto do palco para logo abaixo das pílulas do topo', () => {
    // 776 px de palco numa janela de 900: começa em 500, vai para 88.
    expect(landingScroll({ top: 500, bottom: 1276 }, 900, NAV)).toBe(412)
    // Acima da janela (o visitante passou do palco): volta.
    expect(landingScroll({ top: -300, bottom: 476 }, 900, NAV)).toBe(-388)
  })

  it('cabe e já está inteiro à vista: a página não se mexe', () => {
    expect(landingScroll({ top: 100, bottom: 876 }, 900, NAV)).toBeNull()
    expect(landingScroll({ top: NAV, bottom: NAV + 776 }, 900, NAV)).toBeNull()
  })

  it('não cabe (celular baixo): o fim encosta no fim da janela', () => {
    // 908 px de palco numa janela de 844: o fim vai para 844 − 8.
    expect(landingScroll({ top: 400, bottom: 1308 }, 844, NAV)).toBe(1308 - (844 - EDGE_PX))
    // O fim já está perto do fim da janela: fica.
    expect(landingScroll({ top: -100, bottom: 808 }, 844, NAV)).toBeNull()
    // O fim subiu demais (sobrou janela vazia embaixo): desce de volta.
    const far = 844 - EDGE_PX - NEAR_BOTTOM_PX - 40
    expect(landingScroll({ top: far - 908, bottom: far }, 844, NAV)).toBe(-(NEAR_BOTTOM_PX + 40))
  })
})

/** Um elemento com caixa (`top`, `height` em px da janela) ou sem desenho (`null`: `display: none`). */
function part(rect: { top: number; height: number } | null, style: Partial<CSSStyleDeclaration> = {}): HTMLElement {
  const el = document.createElement('div')
  document.body.append(el)
  el.getClientRects = () => (rect ? [{}] : []) as unknown as DOMRectList
  el.getBoundingClientRect = () => {
    const top = rect?.top ?? 0
    const height = rect?.height ?? 0
    return { top, bottom: top + height, left: 0, right: 0, width: 0, height, x: 0, y: top, toJSON: () => ({}) }
  }
  Object.assign(el.style, style)
  return el
}

describe('o palco que precisa caber', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('no computador (duas colunas): a fileira dos celulares, com a coluna das situações dentro dela', () => {
    const span = stageSpan({
      head: part({ top: 180, height: 110 }),
      pick: part({ top: 320, height: 252 }),
      box: part({ top: 96, height: 620 }),
      deck: part(null),
      hint: part({ top: 590, height: 44 }),
    })
    expect(span).toEqual({ top: 96, bottom: 716 })
  })

  it('no tablet: das situações ao fim da legenda', () => {
    const span = stageSpan({
      head: part({ top: 96, height: 86 }),
      pick: part({ top: 210, height: 96 }),
      box: part({ top: 338, height: 620 }),
      deck: part(null),
      hint: part({ top: 962, height: 44 }),
    })
    expect(span).toEqual({ top: 210, bottom: 1006 })
  })

  it('no celular: das situações ao seletor do baralho (a legenda fica de fora)', () => {
    const span = stageSpan({
      head: part({ top: 96, height: 65 }),
      pick: part({ top: 185, height: 96 }),
      box: part({ top: 297, height: 572 }),
      deck: part({ top: 877, height: 44 }),
      hint: part({ top: 925, height: 44 }),
    })
    expect(span).toEqual({ top: 185, bottom: 921 })
  })

  it('no celular baixo, com as situações presas no alto, o lugar delas vem do título (que nunca prende)', () => {
    const span = stageSpan({
      head: part({ top: -200, height: 62 }),
      pick: part({ top: 88, height: 112 }, { position: 'sticky', marginTop: '16px' }),
      box: part({ top: 0, height: 572 }),
      deck: part({ top: 580, height: 44 }),
      hint: part({ top: 628, height: 44 }),
    })
    expect(span).toEqual({ top: -200 + 62 + 16, bottom: 624 })
  })

  it('sem as situações (a ilha falhou) vale a caixa; sem a caixa, nada', () => {
    expect(stageSpan({ head: null, pick: part(null), box: part({ top: 300, height: 572 }), deck: null, hint: null })).toEqual({ top: 300, bottom: 872 })
    expect(stageSpan({ head: null, pick: null, box: part(null), deck: null, hint: null })).toBeNull()
  })
})

describe('trazer o palco para a tela', () => {
  let scrollY = 0
  let span: Span | null = null
  const scrollTo = vi.fn()
  /** O palco a `top` px do alto da página, com `height` px: a medida acompanha a rolagem. */
  const place = (top: number, height: number) => {
    span = null
    return () => (span = { top: top - scrollY, bottom: top - scrollY + height })
  }

  beforeEach(() => {
    vi.useFakeTimers()
    scrollY = 0
    scrollTo.mockReset()
    Object.defineProperty(window, 'scrollY', { get: () => scrollY, configurable: true })
    Object.defineProperty(window, 'innerHeight', { value: 900, configurable: true })
    vi.stubGlobal('scrollTo', scrollTo)
    document.documentElement.style.scrollPaddingTop = '88px'
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
    document.documentElement.style.scrollPaddingTop = ''
  })

  it('rola com suavidade até o palco ficar abaixo das pílulas; com menos movimento, direto', () => {
    const measure = place(1500, 776)
    bringIntoView(measure, window, false)
    expect(scrollTo).not.toHaveBeenCalled()
    vi.advanceTimersByTime(QUIET_MS)
    expect(scrollTo).toHaveBeenCalledExactlyOnceWith({ top: 1500 - 88, behavior: 'smooth' })
    expect(span).not.toBeNull()
    scrollTo.mockReset()
    bringIntoView(measure, window, true)
    vi.advanceTimersByTime(QUIET_MS)
    expect(scrollTo).toHaveBeenCalledExactlyOnceWith({ top: 1500 - 88, behavior: 'auto' })
  })

  it('mede o palco na hora de rolar, não na hora do toque (a cena nova já mudou o que está na tela)', () => {
    const measure = vi.fn(place(1500, 776))
    bringIntoView(measure, window, false)
    expect(measure).not.toHaveBeenCalled()
    vi.advanceTimersByTime(QUIET_MS)
    expect(measure).toHaveBeenCalledOnce()
  })

  it('espera a página parar antes de rolar (nunca no meio de outra rolagem suave)', () => {
    bringIntoView(place(1500, 776), window, false)
    // Outra rolagem está andando: a posição muda a cada leitura.
    for (const y of [100, 220, 300]) {
      scrollY = y
      vi.advanceTimersByTime(QUIET_MS)
      expect(scrollTo).not.toHaveBeenCalled()
    }
    vi.advanceTimersByTime(QUIET_MS)
    expect(scrollTo).toHaveBeenCalledExactlyOnceWith({ top: 1500 - 88, behavior: 'smooth' })
  })

  it('já à vista, sem palco, ou desistindo antes: não rola', () => {
    bringIntoView(place(100, 776), window, false)
    vi.advanceTimersByTime(QUIET_MS * 3)
    expect(scrollTo).not.toHaveBeenCalled()
    bringIntoView(() => null, window, false)
    vi.advanceTimersByTime(QUIET_MS * 3)
    expect(scrollTo).not.toHaveBeenCalled()
    const cancel = bringIntoView(place(1500, 776), window, false)
    cancel()
    vi.advanceTimersByTime(QUIET_MS * 3)
    expect(scrollTo).not.toHaveBeenCalled()
    expect(vi.getTimerCount()).toBe(0)
  })

  it('sem o scroll-padding da página vale a folga padrão das pílulas', () => {
    document.documentElement.style.scrollPaddingTop = ''
    bringIntoView(place(1500, 776), window, false)
    vi.advanceTimersByTime(QUIET_MS)
    expect(scrollTo).toHaveBeenCalledExactlyOnceWith({ top: 1500 - NAV_FALLBACK_PX, behavior: 'smooth' })
  })
})
