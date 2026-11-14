import { describe, expect, it } from 'vitest'
import {
  MOON_DISC,
  TINY_FRACTION,
  isStrong,
  litFraction,
  litPath,
  moonFraction,
  rimOpacity,
  rimWidth,
  threadFraction,
  visibleFraction,
} from './moon'
import { makeMeter } from '../test/fixtures'

// A lua do mês: a área cheia é o uso (conferida de fora, pela geometria do próprio caminho SVG), a lua nova é vazia,
// a cheia é o disco, e o contorno some até 35%.

type Point = [number, number]

/** Os comandos de um caminho SVG com M, A/a e Z (o que a lua usa). */
function commands(d: string): { cmd: string; args: number[] }[] {
  const out: { cmd: string; args: number[] }[] = []
  const re = /([MAaZz])([^MAaZz]*)/g
  for (let m = re.exec(d); m; m = re.exec(d)) {
    const args = (m[2].match(/-?\d*\.?\d+(?:e-?\d+)?/gi) ?? []).map(Number)
    out.push({ cmd: m[1], args })
  }
  return out
}

/** Um arco SVG (do ponto atual até `to`) em pontos, pela conversão de ponta para centro da especificação do SVG. */
function arcPoints(from: Point, to: Point, r: number, large: number, sweep: number, steps = 4000): Point[] {
  const [x1, y1] = from
  const [x2, y2] = to
  const dx = (x1 - x2) / 2
  const dy = (y1 - y2) / 2
  let rx = r
  const lambda = (dx * dx + dy * dy) / (rx * rx)
  if (lambda > 1) rx *= Math.sqrt(lambda)
  const sign = large !== sweep ? 1 : -1
  const num = rx * rx * rx * rx - rx * rx * dy * dy - rx * rx * dx * dx
  const den = rx * rx * dy * dy + rx * rx * dx * dx
  const coef = sign * Math.sqrt(Math.max(0, num / den))
  const cxp = coef * dy
  const cyp = -coef * dx
  const cx = cxp + (x1 + x2) / 2
  const cy = cyp + (y1 + y2) / 2
  const angle = (ux: number, uy: number, vx: number, vy: number) => {
    const a = Math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
    return a
  }
  const t1 = angle(1, 0, (dx - cxp) / rx, (dy - cyp) / rx)
  let dt = angle((dx - cxp) / rx, (dy - cyp) / rx, (-dx - cxp) / rx, (-dy - cyp) / rx)
  if (!sweep && dt > 0) dt -= 2 * Math.PI
  if (sweep && dt < 0) dt += 2 * Math.PI
  const points: Point[] = []
  for (let i = 1; i <= steps; i++) {
    const t = t1 + (dt * i) / steps
    points.push([cx + rx * Math.cos(t), cy + rx * Math.sin(t)])
  }
  return points
}

/** A área de um caminho fechado (fórmula do laço), em fração do disco de raio 50. */
function pathArea(d: string): number {
  let current: Point = [0, 0]
  const points: Point[] = []
  for (const { cmd, args } of commands(d)) {
    if (cmd === 'M') {
      current = [args[0], args[1]]
      points.push(current)
    } else if (cmd === 'A' || cmd === 'a') {
      const [r, , , large, sweep, x, y] = args
      const to: Point = cmd === 'a' ? [current[0] + x, current[1] + y] : [x, y]
      points.push(...arcPoints(current, to, r, large, sweep))
      current = to
    }
  }
  let twice = 0
  for (let i = 0; i < points.length; i++) {
    const [ax, ay] = points[i]
    const [bx, by] = points[(i + 1) % points.length]
    twice += ax * by - bx * ay
  }
  return Math.abs(twice) / 2 / (Math.PI * 50 * 50)
}

describe('a lua: o desenho', () => {
  it.each([0.1, 0.2, 0.23, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.82, 0.9])('a área cheia é o uso: %s', (p) => {
    // Erro abaixo de 0,5% (o caminho é arredondado em duas casas, então o erro de verdade é bem menor).
    expect(Math.abs(pathArea(litPath(p)) - p)).toBeLessThan(0.005)
  })

  it('a bisseção acerta a fração analítica', () => {
    for (const p of [0.05, 0.25, 0.5, 0.75, 0.95]) {
      const d = litPath(p)
      expect(d.startsWith('M')).toBe(true)
      expect(d).toMatch(/A50 50 0 1 1 .*A50 50 0 0 0 .*Z$/)
    }
    expect(litFraction(0)).toBeCloseTo(0, 10)
    expect(litFraction(100)).toBeCloseTo(1, 10)
  })

  it('lua nova (0) é vazia; lua cheia (1) é o disco inteiro', () => {
    expect(litPath(0)).toBe('')
    expect(litPath(-1)).toBe('')
    expect(litPath(Number.NaN)).toBe('')
    expect(litPath(1)).toBe(MOON_DISC)
    expect(litPath(1.4)).toBe(MOON_DISC)
    expect(pathArea(MOON_DISC)).toBeCloseTo(1, 4)
  })

  it('valores ínfimos: menos de 0,05% não desenha nada; o fio de 0,4% desenha um fio com a área certa', () => {
    expect(litPath(0.0004)).toBe('')
    const thread = litPath(TINY_FRACTION)
    expect(thread).not.toBe('')
    expect(Math.abs(pathArea(thread) - TINY_FRACTION)).toBeLessThan(0.0005)
    // Quase cheia ainda não é o disco (99% mostra 99%).
    expect(litPath(0.99)).not.toBe(MOON_DISC)
  })

  it.each([0.001, 0.002, 0.004, 0.01, 0.02, 0.03, 0.04, 0.05])(
    'perto da lua nova (%s), a corda nunca passa do diâmetro: o crescente fino não vira dois meios círculos sem área',
    (p) => {
      const [, ax, ay, bx, by] = litPath(p).match(/^M(\S+) (\S+)A50 50 0 1 1 (\S+) (\S+)A/)?.map(Number) ?? []
      expect(Math.hypot(ax - bx, ay - by)).toBeLessThan(100)
      expect(Math.abs(pathArea(litPath(p)) - p)).toBeLessThan(Math.max(0.0005, p * 0.05))
    },
  )

  it('com duas casas no meio do caminho, o caminho continua curto', () => {
    expect(litPath(0.5)).toMatch(/^M\d+(\.\d{1,2})? \d+(\.\d{1,2})?A/)
  })

  it('o caminho é o mesmo do estudo de UX (ux/build/runtime.js), ponto por ponto', () => {
    expect(litPath(0.05)).toBe('M95.59 29.46A50 50 0 1 1 2.94 66.89A50 50 0 0 0 95.59 29.46Z')
    expect(litPath(0.23)).toBe('M92.19 23.16A50 50 0 1 1 1.01 60A50 50 0 0 0 92.19 23.16Z')
    expect(litPath(0.5)).toBe('M84.84 14.14A50 50 0 1 1 0.03 48.41A50 50 0 0 0 84.84 14.14Z')
    expect(litPath(0.82)).toBe('M69.41 3.92A50 50 0 1 1 4.03 30.34A50 50 0 0 0 69.41 3.92Z')
    expect(litPath(0.99)).toBe('M45.22 0.23A50 50 0 1 1 18.86 10.88A50 50 0 0 0 45.22 0.23Z')
  })

  it('o contorno da lua nova aparece no começo e some de vez em 35%', () => {
    expect(rimOpacity(0)).toBe(1)
    expect(rimOpacity(0.175)).toBeCloseTo(0.5, 5)
    expect(rimOpacity(0.35)).toBe(0)
    expect(rimOpacity(0.8)).toBe(0)
    expect(rimOpacity(-1)).toBe(1)
  })

  it('o contorno tem a espessura dos ícones de traço: 1 px a 16, 1,1 px a 18, 1,5 px a 32 ou mais', () => {
    expect(rimWidth(16)).toBe(1)
    expect(rimWidth(18)).toBe(1.1)
    expect(rimWidth(40)).toBe(1.5)
    expect(rimWidth(48)).toBe(1.5)
  })
})

/** A espessura do crescente no ponto mais largo, em px na tela: a distância entre o centro da lua e o da sombra. */
function crescentPx(d: string, sizePx: number): number {
  const [, ax, ay, bx, by] = d.match(/^M(\S+) (\S+)A50 50 0 1 1 (\S+) (\S+)A/)?.map(Number) ?? []
  const half = Math.hypot(ax - bx, ay - by) / 2
  return (2 * Math.sqrt(Math.max(0, 50 * 50 - half * half)) * sizePx) / 100
}

// Medido no Chrome (18 px, 1x): o crescente de área exata não acende pixel nenhum até 1% e acende um só em 2%; até
// ~10% ele fica debaixo do contorno da lua nova, que tem quase a mesma cor. Por isso qualquer uso desenha pelo menos o
// fio: um crescente que passa do contorno.
describe('a lua: o fio (o menor crescente que aparece na tela)', () => {
  it.each([16, 18, 40, 48])('a %s px, o fio passa do contorno da lua nova por pelo menos 0,7 px', (size) => {
    const thread = litPath(threadFraction(size))
    expect(thread).not.toBe('')
    expect(crescentPx(thread, size)).toBeGreaterThanOrEqual(rimWidth(size) + 0.7)
    // E continua fino: nunca mais de 2 px a 18 px, nem perto de um quarto da lua.
    expect(crescentPx(thread, size)).toBeLessThanOrEqual(rimWidth(size) + 0.8)
    expect(threadFraction(size)).toBeLessThan(0.16)
  })

  it('a lua nova continua vazia: sem uso, nada é desenhado', () => {
    for (const size of [16, 18, 40, 48]) {
      expect(visibleFraction(0, size)).toBe(0)
      expect(visibleFraction(-0.2, size)).toBe(0)
      expect(visibleFraction(Number.NaN, size)).toBe(0)
      expect(litPath(visibleFraction(0, size))).toBe('')
    }
  })

  it.each([TINY_FRACTION, 0.01, 0.02, 0.05])('uso pequeno (%s) desenha o fio, que dá para ver a 18 px', (p) => {
    expect(visibleFraction(p, 18)).toBe(threadFraction(18))
    // Mais de 1,8 px no ponto mais largo (o contorno tem 1,1 px): aparece a 1x.
    expect(crescentPx(litPath(visibleFraction(p, 18)), 18)).toBeGreaterThan(1.8)
  })

  it('do fio em diante a área cheia é exatamente o uso (o fio nunca diminui o que a lua mostra)', () => {
    for (const size of [18, 40, 48]) {
      const thread = threadFraction(size)
      for (const p of [0.14, 0.23, 0.5, 0.61, 0.79, 0.82, 0.99]) {
        if (p >= thread) expect(visibleFraction(p, size)).toBe(p)
      }
      // Cresce sempre: nunca volta para trás ao passar do fio.
      let last = 0
      for (let percent = 0; percent <= 100; percent++) {
        const drawn = visibleFraction(percent / 100, size)
        expect(drawn).toBeGreaterThanOrEqual(last)
        last = drawn
      }
      expect(visibleFraction(1, size)).toBe(1)
      expect(visibleFraction(0.99, size)).toBe(0.99)
    }
    // Na lua grande do detalhe o fio representa menos: ~7% a 40 px e ~6% a 48 px (a 18 px, ~13%).
    expect(threadFraction(18)).toBeGreaterThan(0.12)
    expect(threadFraction(18)).toBeLessThan(0.14)
    expect(threadFraction(40)).toBeLessThan(0.08)
    expect(threadFraction(48)).toBeLessThan(0.065)
  })

  it('99% ainda não é a lua cheia: sobra um pedaço vazio que dá para ver (mais de 0,7 px a 18 px)', () => {
    const d = litPath(visibleFraction(0.99, 18))
    expect(d).not.toBe(MOON_DISC)
    // O pedaço vazio é a lente entre a lua e a sombra: a largura dela é o que falta para a sombra sair de vez.
    const empty = ((100 - (crescentPx(d, 18) * 100) / 18) * 18) / 100
    expect(empty).toBeGreaterThan(0.7)
  })
})

describe('a lua: quanto encher para cada uso', () => {
  it('a porcentagem do servidor vira a fração; ínfimo vira o fio; cheio vira 1', () => {
    expect(moonFraction(makeMeter({ percent: 23 }))).toBeCloseTo(0.23)
    expect(moonFraction(makeMeter({ percent: 0, tiny: false }))).toBe(0)
    expect(moonFraction(makeMeter({ percent: 0, tiny: true }))).toBe(TINY_FRACTION)
    expect(moonFraction(makeMeter({ percent: 99, state: 'warning' }))).toBeCloseTo(0.99)
    expect(moonFraction(makeMeter({ percent: 100, state: 'economy' }))).toBe(1)
    expect(moonFraction(makeMeter({ percent: 100, state: 'paused' }))).toBe(1)
  })

  it('a tinta forte vem de 80% em diante (perto do limite, econômico e pausado)', () => {
    expect(isStrong(makeMeter({ state: 'ok' }))).toBe(false)
    expect(isStrong(makeMeter({ state: 'warning' }))).toBe(true)
    expect(isStrong(makeMeter({ state: 'economy' }))).toBe(true)
    expect(isStrong(makeMeter({ state: 'paused' }))).toBe(true)
  })
})

// Contraste WCAG das cores da lua no branco da caixa (index.css): o contorno é gráfico (3:1), o resto passa de 4,5:1.
const hex = (value: string) => {
  const n = Number.parseInt(value.replace('#', ''), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}
const luminance = (value: string) => {
  const [r, g, b] = hex(value).map((c) => {
    const s = c / 255
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
const ratio = (a: string, b: string) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

describe('a lua: cores', () => {
  it.each([
    ['contorno da lua nova (linha-forte), gráfico', '#7A7970', 3],
    ['parte cheia quieta (apagado)', '#5E5D56', 4.5],
    ['parte cheia forte (noite)', '#0B1530', 4.5],
    ['rótulo ao lado (atenção-texto)', '#8A4B00', 4.5],
  ])('%s passa no branco', (_, color, minimum) => {
    expect(ratio(color, '#FFFFFF')).toBeGreaterThanOrEqual(minimum)
  })

  // Os outros fundos em que a lua e os textos dela aparecem: o papel (mouse em cima do botão, ou o detalhe aberto), o
  // disco (por dentro da lua) e a dica escura.
  it.each([
    ['rótulo ao lado no papel (mouse em cima, detalhe aberto)', '#8A4B00', '#F2F1EC', 4.5],
    ['contorno da lua nova no papel', '#7A7970', '#F2F1EC', 3],
    ['contorno da lua nova no disco', '#7A7970', '#ECEBE5', 3],
    ['parte cheia quieta no disco', '#5E5D56', '#ECEBE5', 3],
    ['parte cheia quieta no papel', '#5E5D56', '#F2F1EC', 3],
    ['parte cheia forte no disco', '#0B1530', '#ECEBE5', 3],
    ['a dica (branco no #26282E)', '#FFFFFF', '#26282E', 4.5],
    ['chip do plano (slate-700 no papel)', '#334155', '#F2F1EC', 4.5],
    ['legendas do detalhe (mira-muted no branco)', '#5B6B86', '#FFFFFF', 4.5],
    ['barra ocre de Planos na trilha (atenção-gráfico no slate-200)', '#A87A00', '#E2E8F0', 3],
    ['barra azul de Planos na trilha (azul-texto no slate-200)', '#1D4ED8', '#E2E8F0', 3],
  ])('%s', (_, color, background, minimum) => {
    expect(ratio(color, background)).toBeGreaterThanOrEqual(minimum)
  })
})
