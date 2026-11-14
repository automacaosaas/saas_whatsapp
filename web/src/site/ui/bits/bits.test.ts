import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import decodeSource from './DecryptedText/decode.ts?raw'
import license from './LICENSE-react-bits.md?raw'
import { DECODE_REST_ATTR, decode, decodeFrame, decodeParts } from './DecryptedText/decode'
import tiltSource from './TiltedCard/tilt.ts?raw'
import { SPRING, atRest, createTilt, stepSpring } from './TiltedCard/tilt'
import type { Spring } from './TiltedCard/tilt'

/** Um `requestAnimationFrame` na mão do teste: `tick(ms)` roda os quadros pedidos com o relógio em `ms`. */
function fakeFrames() {
  let queue = new Map<number, FrameRequestCallback>()
  let id = 0
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => {
    queue.set(++id, cb)
    return id
  })
  vi.stubGlobal('cancelAnimationFrame', (handle: number) => queue.delete(handle))
  window.requestAnimationFrame = globalThis.requestAnimationFrame
  window.cancelAnimationFrame = globalThis.cancelAnimationFrame
  return {
    pending: () => queue.size,
    tick(now: number) {
      const run = queue
      queue = new Map()
      for (const cb of run.values()) cb(now)
    },
  }
}

afterEach(() => {
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

describe('decode: o texto que se resolve de 0s e 1s', () => {
  let frames: ReturnType<typeof fakeFrames>
  beforeEach(() => {
    frames = fakeFrames()
  })

  it('o quadro: o começo já é o texto, o resto é só 0 e 1, e os espaços ficam espaços', () => {
    const text = 'A Luvela em ação'
    expect(decodeFrame(text, 0, 0)).toMatch(/^[01] [01]{6} [01]{2} [01]{4}$/)
    const half = decodeFrame(text, 0.5, 3)
    expect(half.startsWith('A Luvela')).toBe(true)
    expect(half.slice(8)).toMatch(/^ [01]{2} [01]{4}$/)
    expect(decodeFrame(text, 1, 9)).toBe(text)
    expect(decodeFrame(text, 0.3, 2)).toHaveLength(text.length)
    // O mesmo instante dá o mesmo quadro (sem sorteio).
    expect(decodeFrame(text, 0.3, 2)).toBe(decodeFrame(text, 0.3, 2))
  })

  it('durante: o texto de verdade fica para o leitor de tela e os dígitos são aria-hidden', () => {
    document.body.innerHTML = '<p><span data-decode="">Cérebro</span></p>'
    const el = document.querySelector('[data-decode]') as HTMLElement
    decode(el, { ms: 350 })
    expect(el.children).toHaveLength(2)
    expect(el.children[0].className).toBe('sr-only')
    expect(el.children[0].textContent).toBe('Cérebro')
    expect(el.children[1].getAttribute('aria-hidden')).toBe('true')
    expect(el.children[1].textContent).toMatch(/^[01]{7}$/)
    frames.tick(1000)
    frames.tick(1175)
    expect(el.children[1].textContent).toMatch(/^Cér[01]{4}$/)
    expect(el.children[0].textContent).toBe('Cérebro')
  })

  it('durante: os dígitos ficam num pedaço próprio ([data-decode-rest]), para o CSS desenhá-los na mono', () => {
    document.body.innerHTML = '<p><span data-decode="">Cérebro</span></p>'
    const el = document.querySelector('[data-decode]') as HTMLElement
    decode(el, { ms: 350 })
    const rest = el.querySelector(`[${DECODE_REST_ATTR}]`) as HTMLElement
    expect(DECODE_REST_ATTR).toBe('data-decode-rest')
    expect(rest.parentElement).toBe(el.children[1])
    expect(rest.textContent).toMatch(/^[01]{7}$/)
    frames.tick(1000)
    frames.tick(1175)
    // O que já se resolveu é texto solto, fora do pedaço dos dígitos.
    expect(rest.textContent).toMatch(/^[01]{4}$/)
    expect(el.children[1].firstChild?.nodeType).toBe(Node.TEXT_NODE)
    expect(el.children[1].firstChild?.textContent).toBe('Cér')
    expect(decodeParts('Cérebro', 0.5, 3)).toEqual(['Cér', expect.stringMatching(/^[01]{4}$/)])
    expect(decodeParts('a b', 0, 0)[1]).toMatch(/^[01] [01]$/)
    // No fim, nenhum pedaço sobra.
    frames.tick(1400)
    expect(el.querySelector(`[${DECODE_REST_ATTR}]`)).toBeNull()
    expect(el.innerHTML).toBe('Cérebro')
  })

  it('depois: exatamente a marcação de antes (os mesmos nós) e nenhum quadro pendente', () => {
    document.body.innerHTML = '<p><span data-decode="">Cérebro · <b>5</b> informações</span></p>'
    const el = document.querySelector('[data-decode]') as HTMLElement
    const before = el.innerHTML
    const bold = el.querySelector('b')
    decode(el, { ms: 300 })
    frames.tick(0)
    frames.tick(150)
    expect(el.innerHTML).not.toBe(before)
    frames.tick(300)
    expect(el.innerHTML).toBe(before)
    expect(el.querySelector('b')).toBe(bold)
    expect(frames.pending()).toBe(0)
  })

  it('cancelar devolve o texto na hora; chamar de novo no mesmo elemento não empilha', () => {
    document.body.innerHTML = '<span id="a">Planos</span>'
    const el = document.getElementById('a') as HTMLElement
    const cancel = decode(el)
    expect(el.children).toHaveLength(2)
    cancel()
    expect(el.innerHTML).toBe('Planos')
    expect(frames.pending()).toBe(0)
    decode(el)
    decode(el)
    expect(el.querySelectorAll('.sr-only')).toHaveLength(1)
    expect(el.textContent?.startsWith('Planos')).toBe(true)
    frames.tick(0)
    frames.tick(10_000)
    expect(el.innerHTML).toBe('Planos')
  })

  it('elemento vazio ou sem requestAnimationFrame: não mexe em nada', () => {
    document.body.innerHTML = '<span id="v">  </span><span id="t">Texto</span>'
    decode(document.getElementById('v') as HTMLElement)
    expect(document.getElementById('v')?.innerHTML).toBe('  ')
    // @ts-expect-error o teste tira o rAF da janela
    delete window.requestAnimationFrame
    decode(document.getElementById('t') as HTMLElement)
    expect(document.getElementById('t')?.innerHTML).toBe('Texto')
  })
})

describe('tilt: a mola e o reflexo', () => {
  it('a mola chega ao alvo sem passar do ponto e descansa em cerca de 400 ms', () => {
    const spring: Spring = { x: 0, v: 0, target: 1 }
    let max = 0
    let restedAt = -1
    for (let ms = 0; ms <= 1000; ms += 1000 / 60) {
      stepSpring(spring, 1 / 60)
      max = Math.max(max, spring.x)
      if (restedAt < 0 && atRest(spring, 0.02)) restedAt = ms
    }
    expect(max).toBeLessThanOrEqual(1.0005)
    expect(spring.x).toBeCloseTo(1, 3)
    expect(restedAt).toBeGreaterThan(150)
    expect(restedAt).toBeLessThan(520)
    expect(SPRING.damping).toBeCloseTo(2 * Math.sqrt(SPRING.stiffness), 6)
  })

  it('um passo longo (aba lenta) não explode', () => {
    const spring: Spring = { x: 0, v: 0, target: 1 }
    stepSpring(spring, 2)
    expect(spring.x).toBeGreaterThan(0.9)
    expect(spring.x).toBeLessThan(1.01)
  })

  function box(el: HTMLElement) {
    el.getBoundingClientRect = () => ({ left: 100, top: 100, width: 200, height: 100, right: 300, bottom: 200, x: 100, y: 100, toJSON: () => ({}) })
  }
  const move = (el: HTMLElement, x: number, y: number, pointerType = 'mouse') => {
    const event = new MouseEvent('pointermove', { clientX: x, clientY: y, bubbles: true })
    Object.defineProperty(event, 'pointerType', { value: pointerType })
    el.dispatchEvent(event)
  }

  it('segue o ponteiro, escreve as quatro variáveis e volta a zero (sem variável) quando ele sai', () => {
    const frames = fakeFrames()
    document.body.innerHTML = '<div id="t"></div>'
    const el = document.getElementById('t') as HTMLElement
    box(el)
    const tilt = createTilt(el)
    expect(frames.pending()).toBe(0)
    move(el, 300, 100)
    for (let ms = 0; ms <= 1200; ms += 16) frames.tick(ms)
    expect(Number(el.style.getPropertyValue('--tx'))).toBeCloseTo(1, 1)
    expect(Number(el.style.getPropertyValue('--ty'))).toBeCloseTo(-1, 1)
    expect(el.style.getPropertyValue('--gx')).toBe(el.style.getPropertyValue('--tx'))
    // Parado no alvo: nenhum quadro rodando.
    expect(frames.pending()).toBe(0)
    el.dispatchEvent(new MouseEvent('pointerleave'))
    for (let ms = 2000; ms <= 3400; ms += 16) frames.tick(ms)
    expect(el.style.getPropertyValue('--tx')).toBe('')
    expect(el.style.getPropertyValue('--gx')).toBe('')
    expect(frames.pending()).toBe(0)
    tilt.destroy()
  })

  it('modo "glare": só o reflexo; toque não inclina; destroy limpa', () => {
    const frames = fakeFrames()
    document.body.innerHTML = '<div id="g"></div>'
    const el = document.getElementById('g') as HTMLElement
    box(el)
    const tilt = createTilt(el, { mode: 'glare' })
    move(el, 250, 150, 'touch')
    expect(frames.pending()).toBe(0)
    move(el, 250, 150)
    for (let ms = 0; ms <= 600; ms += 16) frames.tick(ms)
    expect(el.style.getPropertyValue('--tx')).toBe('')
    expect(Number(el.style.getPropertyValue('--gx'))).toBeGreaterThan(0.3)
    tilt.destroy()
    expect(el.style.getPropertyValue('--gx')).toBe('')
    move(el, 300, 200)
    expect(frames.pending()).toBe(0)
  })
})

describe('crédito e licença do React Bits', () => {
  it('cada peça tem o cabeçalho com o nome, o endereço, a data e a licença', () => {
    for (const [source, piece] of [
      [decodeSource, 'Decrypted Text'],
      [tiltSource, 'Tilted Card'],
    ] as const) {
      const header = source.slice(0, source.indexOf('*/'))
      expect(header).toContain(piece)
      expect(header).toContain('https://reactbits.dev/')
      expect(header).toContain('12/11/2026')
      expect(header).toContain('MIT + Commons Clause')
      expect(header).toContain('David Haz')
      // Nada de React, da biblioteca motion ou de giroscópio no código.
      expect(source).not.toMatch(/from 'react'|from 'motion|DeviceOrientation|requestPermission/)
    }
  })

  it('a pasta leva o texto da licença', () => {
    expect(license).toContain('MIT License')
    expect(license).toContain('"Commons Clause" License Condition v1.0')
    expect(license).toContain('David Haz')
  })
})
