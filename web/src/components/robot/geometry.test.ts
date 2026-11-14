import { describe, expect, it } from 'vitest'
import {
  ANTENNA,
  EYE,
  EYE_CENTERS,
  EYE_LID,
  HEAD,
  HEAD_DOT_R,
  MOUTH,
  MOUTH_SAMPLE_SPACING,
  ROBOT_BOUNDS,
  ROBOT_COLORS,
  ROBOT_PARTS,
  ROBOT_SIZE,
  SOLID,
  insidePolygon,
  offsetPath,
  pathGrid,
  pathPolygon,
  pupilOffset,
} from './geometry'

// O contrato do rosto da Luvela que o desenho (`RobotFace`) e as partículas do herói dividem: as posições não mudaram
// com a marca nova (só o desenho de três partes e as cores), e a boca das partículas cai dentro da lua de verdade.

const dist = (a: { x: number; y: number }, b: { x: number; y: number }) => Math.hypot(a.x - b.x, a.y - b.y)

describe('as cores', () => {
  it('as da marca (brand/tokens/colors.json), chapadas', () => {
    expect(ROBOT_COLORS).toEqual({
      ink: '#0B1530',
      luar: '#F6EDD8',
      anilNoite: '#14215A',
      accent: '#D9481C',
      done: '#10B981',
      error: '#7A7970',
      blue: '#2563EB',
    })
  })
})

describe('as posições não mudaram', () => {
  it('olhos em (43, 66) e (77, 66), cabeça em (60, 70), luz em (60, 10,83) na pontos e (60, 13) na cheia', () => {
    expect(EYE_CENTERS).toEqual({ left: { x: 43, y: 66 }, right: { x: 77, y: 66 } })
    expect(HEAD).toMatchObject({ cx: 60, cy: 70, rx: 46, ry: 40 })
    expect(ANTENNA.tip).toEqual({ x: 60, y: 10.83, r: 3.4 })
    expect(SOLID.tip).toEqual({ x: 60, y: 13, r: 5.2 })
  })
})

describe('olhos', () => {
  it.each<[string, number, number, number, { x: number; y: number }]>([
    ['pontos', EYE.discR, EYE.pupilR, EYE.pupilTravel, EYE.pupilRest],
    ['cheia', SOLID.eyeDiscR, SOLID.pupilR, SOLID.pupilTravel, SOLID.pupilRest],
  ])('%s: a pupila nunca sai do disco, olhando para qualquer lado', (_, discR, pupilR, travel, rest) => {
    const eye = EYE_CENTERS.left
    for (let a = 0; a < 360; a += 15) {
      for (const d of [5, 60, 140, 1000]) {
        const rad = (a * Math.PI) / 180
        const o = pupilOffset(eye, { x: eye.x + d * Math.cos(rad), y: eye.y + d * Math.sin(rad) }, travel, 140, rest)
        expect(Math.hypot(o.x, o.y) + pupilR).toBeLessThanOrEqual(discR - 0.4)
      }
    }
    expect(Math.hypot(rest.x, rest.y) + pupilR).toBeLessThanOrEqual(discR - 0.4)
    // O alcance passa do repouso: seguir o ponteiro leva a pupila para fora, nunca para dentro.
    expect(travel).toBeGreaterThan(Math.hypot(rest.x, rest.y))
  })

  it('olhos simétricos e dentro da cabeça', () => {
    expect(EYE_CENTERS.left.x + EYE_CENTERS.right.x).toBe(2 * HEAD.cx)
    expect(EYE_CENTERS.left.x - EYE.discR).toBeGreaterThan(HEAD.cx - HEAD.rx + 2 * HEAD_DOT_R)
    expect(EYE_CENTERS.right.x - EYE_CENTERS.left.x).toBeGreaterThan(2 * EYE.discR)
  })

  it.each<[string, string, number, number]>([
    ['pontos', EYE_LID, EYE.lidR, EYE.discR],
    ['cheia', SOLID.lid, 9.6, SOLID.eyeDiscR],
  ])('%s: a pálpebra de lua troca o olho, de lado a lado, sem chegar no outro olho nem na boca', (_, lid, r, discR) => {
    const polygon = pathPolygon(lid)
    const xs = polygon.map((p) => p.x)
    expect(Math.max(...xs) + Math.min(...xs)).toBeCloseTo(0, 3)
    expect(Math.max(...xs)).toBeCloseTo(r, 1)
    // Da largura do olho (o raio da lua é perto do raio do disco)…
    expect(r).toBeGreaterThan(0.9 * discR)
    expect(r).toBeLessThan(discR)
    // … e longe do outro olho e da lua da boca.
    expect(EYE_CENTERS.left.x + r).toBeLessThan(EYE_CENTERS.right.x - r)
    expect(EYE_CENTERS.left.y + Math.max(...polygon.map((p) => p.y))).toBeLessThan(83.6)
    // A lua de cabeça para baixo: o arco por cima, o corte embaixo (o centro do olho fica no corte).
    expect(insidePolygon({ x: 0, y: -0.4 * r }, polygon)).toBe(true)
    expect(insidePolygon({ x: 0, y: 0 }, polygon)).toBe(false)
  })
})

describe('as luas: caminhos e polígonos', () => {
  it('deslocar não muda o caminho além dos pontos (raios e flags ficam)', () => {
    expect(offsetPath(MOUTH.smile, 0, 0)).toBe(MOUTH.smile)
    expect(offsetPath(MOUTH.flat, 1, 2)).toBe('M54 93H68')
    expect(offsetPath('M0 0A2 2 0 1 0 4 0Z', 10, -1)).toBe('M10 -1A2 2 0 1 0 14 -1Z')
    expect(() => offsetPath('m0 0l1 1', 0, 0)).toThrow()
  })

  it.each<[string, string, number, number]>([
    ['deitada (repouso)', MOUTH.smile, 83.6, 95.512],
    ['maior (feito)', MOUTH.wide, 82.7, 97.01],
    ['de cabeça para baixo (não deu)', MOUTH.frown, 88.07, 98.06],
  ])('a lua %s é simétrica em volta de x = 60 e fica entre os olhos e o queixo', (_, d, top, bottom) => {
    const polygon = pathPolygon(d)
    const xs = polygon.map((p) => p.x)
    const ys = polygon.map((p) => p.y)
    expect(Math.max(...xs) + Math.min(...xs)).toBeCloseTo(120, 3)
    expect(Math.min(...ys)).toBeCloseTo(top, 1)
    expect(Math.max(...ys)).toBeCloseTo(bottom, 1)
    expect(Math.min(...ys)).toBeGreaterThan(EYE_CENTERS.left.y + EYE.discR)
    expect(Math.max(...ys)).toBeLessThan(HEAD.cy + HEAD.ry)
  })
})

describe('o rosto das partículas', () => {
  it('as partes na ordem do acordar, com a luz da antena por último; só tinta e destaque', () => {
    expect(ROBOT_PARTS.map((p) => p.id)).toEqual(['head', 'ears', 'stem', 'eye-left', 'eye-right', 'mouth', 'tip'])
    expect(ROBOT_PARTS.at(-1)?.color).toBe('accent')
    expect(ROBOT_PARTS.slice(0, -1).every((p) => p.color === 'ink')).toBe(true)
  })

  it('os olhos são discos noite com o furo do brilho em repouso', () => {
    for (const side of ['left', 'right'] as const) {
      const eye = ROBOT_PARTS.find((p) => p.id === `eye-${side}`)!
      expect(eye).toMatchObject({ kind: 'disc', color: 'ink', points: [EYE_CENTERS[side]], r: EYE.discR })
      expect(eye.hole).toEqual({
        x: EYE_CENTERS[side].x + EYE.pupilRest.x,
        y: EYE_CENTERS[side].y + EYE.pupilRest.y,
        r: EYE.pupilR,
      })
    }
  })

  describe('a boca: a grade dentro da lua deitada de verdade (o caminho de MOUTH.smile, não os círculos dela)', () => {
    const mouth = ROBOT_PARTS.find((p) => p.id === 'mouth')!
    // O caminho bem fino: o contorno real da lua, com as pontas redondas e sem os chifres dos círculos.
    const real = pathPolygon(MOUTH.smile, 0.01)

    it('é a grade de `pathGrid` no passo da boca, em tinta', () => {
      expect(mouth).toMatchObject({ kind: 'moon', color: 'ink', opacity: 1 })
      expect(mouth.points).toEqual(pathGrid(MOUTH.smile, MOUTH_SAMPLE_SPACING))
      expect(mouth.points.length).toBeGreaterThan(50)
      expect(mouth.r).toBeLessThan(MOUTH_SAMPLE_SPACING / 2)
    })

    it.each([MOUTH_SAMPLE_SPACING, 1.2, 1.6, 2.1])('passo %s: todos os pontos caem dentro da lua', (spacing) => {
      const grid = spacing === MOUTH_SAMPLE_SPACING ? mouth.points : pathGrid(MOUTH.smile, spacing)
      expect(grid.length).toBeGreaterThan(10)
      for (const p of grid) expect(insidePolygon(p, real), `${p.x}, ${p.y}`).toBe(true)
      // Nada nos chifres: acima das pontas redondas (y < 83,6), a lua não tem tinta.
      expect(Math.min(...grid.map((p) => p.y))).toBeGreaterThan(83.6)
    })

    it('espelhada em volta de x = 60, como a lua', () => {
      const key = (x: number, y: number) => `${Math.round(x * 1000)},${Math.round(y * 1000)}`
      const all = new Set(mouth.points.map((p) => key(p.x, p.y)))
      for (const p of mouth.points) expect(all.has(key(120 - p.x, p.y))).toBe(true)
    })

    it('cobre a lua inteira: nenhum pedaço dela fica a mais de um passo de um ponto', () => {
      const fine = pathGrid(MOUTH.smile, 0.4)
      for (const q of fine) {
        expect(Math.min(...mouth.points.map((p) => dist(p, q))), `${q.x}, ${q.y}`).toBeLessThanOrEqual(MOUTH_SAMPLE_SPACING)
      }
    })
  })

  it('tudo cabe no quadro 120 × 120', () => {
    expect(ROBOT_BOUNDS.minX).toBeGreaterThanOrEqual(0)
    expect(ROBOT_BOUNDS.minY).toBeGreaterThanOrEqual(0)
    expect(ROBOT_BOUNDS.maxX).toBeLessThanOrEqual(ROBOT_SIZE)
    expect(ROBOT_BOUNDS.maxY).toBeLessThanOrEqual(ROBOT_SIZE)
    for (const part of ROBOT_PARTS) {
      for (const p of part.points) {
        expect(p.x - part.r).toBeGreaterThanOrEqual(ROBOT_BOUNDS.minX - 1e-6)
        expect(p.x + part.r).toBeLessThanOrEqual(ROBOT_BOUNDS.maxX + 1e-6)
        expect(p.y - part.r).toBeGreaterThanOrEqual(ROBOT_BOUNDS.minY - 1e-6)
        expect(p.y + part.r).toBeLessThanOrEqual(ROBOT_BOUNDS.maxY + 1e-6)
      }
    }
  })
})
