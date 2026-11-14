import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import tilt from './tilt'
import type { EnhanceContext } from './types'

// O realce `tilt` (spec v2, 4.7 e 5.1): as variáveis que o CSS lê, só com ponteiro fino e movimento permitido.

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const REDUCED: EnhanceContext = { motion: 'reduced', tier: 'high', saveData: false }

let frames: FrameRequestCallback[] = []
let clock = 0
/** Roda os quadros pedidos, `ms` adiante, até a mola parar (ou `max` quadros). */
const run = (max = 240, ms = 16) => {
  for (let i = 0; i < max && frames.length; i += 1) {
    clock += ms
    const batch = frames
    frames = []
    for (const cb of batch) cb(clock)
  }
}

function tile(mode?: string): HTMLElement {
  const el = document.createElement('div')
  el.dataset.enhance = 'tilt'
  if (mode) el.dataset.tilt = mode
  el.getBoundingClientRect = () => ({ left: 100, top: 200, width: 300, height: 268, right: 400, bottom: 468, x: 100, y: 200, toJSON: () => ({}) }) as DOMRect
  document.body.append(el)
  return el
}

const move = (el: HTMLElement, x: number, y: number, pointerType = 'mouse') => {
  const event = new Event('pointermove', { bubbles: true })
  Object.assign(event, { clientX: x, clientY: y, pointerType })
  el.dispatchEvent(event)
}

const fine = (matches: boolean) => vi.stubGlobal('matchMedia', (query: string) => ({ matches: matches && query.includes('pointer: fine'), media: query }))

beforeEach(() => {
  frames = []
  clock = 0
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => frames.push(cb))
  vi.stubGlobal('cancelAnimationFrame', () => {
    frames = []
  })
})

afterEach(() => {
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

describe('realce tilt', () => {
  it('com o ponteiro em cima, --tx, --ty e o reflexo (--gx, --gy) seguem o ponteiro por uma mola, de −1 a 1', () => {
    fine(true)
    const el = tile()
    const stop = tilt(el, FULL)
    // O canto de baixo à direita do azulejo.
    move(el, 400, 468)
    run()
    expect(Number(el.style.getPropertyValue('--tx'))).toBeCloseTo(1, 1)
    expect(Number(el.style.getPropertyValue('--ty'))).toBeCloseTo(1, 1)
    expect(el.style.getPropertyValue('--gx')).toBe(el.style.getPropertyValue('--tx'))
    expect(el.style.getPropertyValue('--gy')).toBe(el.style.getPropertyValue('--ty'))
    // O meio do azulejo: de volta a zero.
    move(el, 250, 334)
    run()
    expect(Math.abs(Number(el.style.getPropertyValue('--tx')))).toBeLessThan(0.02)
    // Parado: nenhum quadro pendente.
    expect(frames).toHaveLength(0)
    stop()
  })

  it('quando o ponteiro sai, volta ao repouso e tira as variáveis (o CSS usa 0)', () => {
    fine(true)
    const el = tile()
    const stop = tilt(el, FULL)
    move(el, 100, 200)
    run()
    expect(Number(el.style.getPropertyValue('--tx'))).toBeCloseTo(-1, 1)
    el.dispatchEvent(new Event('pointerleave'))
    run()
    expect(el.style.getPropertyValue('--tx')).toBe('')
    expect(el.style.getPropertyValue('--gx')).toBe('')
    expect(frames).toHaveLength(0)
    stop()
  })

  it('data-tilt="glare" escreve só o reflexo (os celulares não inclinam)', () => {
    fine(true)
    const el = tile('glare')
    const stop = tilt(el, FULL)
    move(el, 400, 334)
    run()
    expect(Number(el.style.getPropertyValue('--gx'))).toBeCloseTo(1, 1)
    expect(el.style.getPropertyValue('--tx')).toBe('')
    expect(el.style.getPropertyValue('--ty')).toBe('')
    stop()
  })

  it('um toque não inclina', () => {
    fine(true)
    const el = tile()
    const stop = tilt(el, FULL)
    move(el, 400, 468, 'touch')
    run()
    expect(el.style.getPropertyValue('--tx')).toBe('')
    stop()
  })

  it('sem ponteiro fino, ou com menos movimento, não liga nada', () => {
    fine(false)
    const coarse = tile()
    tilt(coarse, FULL)
    move(coarse, 400, 468)
    run()
    expect(coarse.style.getPropertyValue('--tx')).toBe('')

    fine(true)
    const still = tile()
    tilt(still, REDUCED)
    move(still, 400, 468)
    run()
    expect(still.style.getPropertyValue('--tx')).toBe('')
    expect(frames).toHaveLength(0)
  })

  it('desligado no meio: solta os ouvintes, para os quadros e limpa as variáveis', () => {
    fine(true)
    const el = tile()
    const stop = tilt(el, FULL)
    move(el, 400, 468)
    run(3)
    expect(el.style.getPropertyValue('--tx')).not.toBe('')
    stop()
    expect(el.style.getPropertyValue('--tx')).toBe('')
    expect(frames).toHaveLength(0)
    move(el, 100, 200)
    run()
    expect(el.style.getPropertyValue('--tx')).toBe('')
  })
})
