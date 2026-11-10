import { describe, expect, it } from 'vitest'
import {
  ANTENNA,
  EARS,
  EYE,
  EYE_CENTERS,
  HEAD,
  HEAD_DOT_COUNT,
  HEAD_DOT_R,
  MOUTH,
  ROBOT_BOUNDS,
  ROBOT_COLORS,
  ROBOT_PARTS,
  ROBOT_SIZE,
  SOLID,
  circlesPath,
  discGrid,
  fitToStage,
  headDots,
  headOutline,
  pupilOffset,
  sampleQuad,
} from '../components/robot/geometry'
import { COLORS } from './brand'

// O contrato do rosto do robô (docs/MIRA_SITE.md, seção 6.1): o SVG e as partículas usam estes números, então eles
// precisam ser estáveis, simétricos e caber no quadro.

const dist = (a: { x: number; y: number }, b: { x: number; y: number }) => Math.hypot(a.x - b.x, a.y - b.y)

describe('cabeça', () => {
  it('48 pontos, do topo no sentido horário', () => {
    expect(headDots).toHaveLength(HEAD_DOT_COUNT)
    expect(headDots[0]).toEqual({ x: HEAD.cx, y: HEAD.cy - HEAD.ry })
    expect(headDots[12].x).toBeCloseTo(HEAD.cx + HEAD.rx, 2)
    expect(headDots[24].y).toBeCloseTo(HEAD.cy + HEAD.ry, 2)
    expect(headDots[36].x).toBeCloseTo(HEAD.cx - HEAD.rx, 2)
  })

  it('espelhada: cada ponto tem o par do outro lado', () => {
    for (let i = 1; i < HEAD_DOT_COUNT; i += 1) {
      const mirror = headDots[HEAD_DOT_COUNT - i]
      expect(headDots[i].x + mirror.x).toBeCloseTo(2 * HEAD.cx, 2)
      expect(headDots[i].y).toBeCloseTo(mirror.y, 2)
    }
  })

  it('passo constante entre os pontos (±3%)', () => {
    const steps = headDots.map((p, i) => dist(p, headDots[(i + 1) % HEAD_DOT_COUNT]))
    const mean = steps.reduce((a, b) => a + b, 0) / steps.length
    for (const s of steps) expect(Math.abs(s - mean) / mean).toBeLessThan(0.03)
    // Pontos de raio 1,9 sem encostar uns nos outros.
    expect(Math.min(...steps)).toBeGreaterThan(2 * HEAD_DOT_R + 1)
  })

  it('sempre os mesmos números', () => {
    expect(headOutline(HEAD_DOT_COUNT)).toEqual(headDots)
  })

  it('um caminho só para os 48 pontos', () => {
    expect(circlesPath(headDots, HEAD_DOT_R).match(/M/g)).toHaveLength(HEAD_DOT_COUNT)
  })
})

describe('olhos', () => {
  const ringInner = EYE.ringR - EYE.ringWidth / 2

  it('a pupila nunca encosta no anel, olhando para qualquer lado', () => {
    const eye = EYE_CENTERS.left
    for (let a = 0; a < 360; a += 15) {
      for (const d of [5, 60, 140, 1000]) {
        const rad = (a * Math.PI) / 180
        const o = pupilOffset(eye, { x: eye.x + d * Math.cos(rad), y: eye.y + d * Math.sin(rad) })
        expect(Math.hypot(o.x, o.y) + EYE.pupilR).toBeLessThanOrEqual(ringInner - 0.4)
      }
    }
    const rest = Math.hypot(EYE.pupilRest.x, EYE.pupilRest.y)
    expect(rest + EYE.pupilR).toBeLessThanOrEqual(ringInner - 0.4)
    expect(Math.hypot(SOLID.pupilRest.x, SOLID.pupilRest.y) + SOLID.pupilR).toBeLessThanOrEqual(
      SOLID.eyeRingR - SOLID.eyeRingWidth / 2,
    )
    expect(SOLID.pupilTravel + SOLID.pupilR).toBeLessThanOrEqual(SOLID.eyeRingR - SOLID.eyeRingWidth / 2)
  })

  it('olhos simétricos e dentro da cabeça', () => {
    expect(EYE_CENTERS.left.x + EYE_CENTERS.right.x).toBe(2 * HEAD.cx)
    expect(EYE_CENTERS.left.x - EYE.discR).toBeGreaterThan(HEAD.cx - HEAD.rx + 2 * HEAD_DOT_R)
    expect(EYE_CENTERS.right.x - EYE_CENTERS.left.x).toBeGreaterThan(2 * EYE.discR)
  })

  it('a grade de partículas do olho fica dentro do disco', () => {
    const grid = discGrid({ ...EYE_CENTERS.left, r: EYE.discR }, 2.1)
    expect(grid.length).toBeGreaterThan(100)
    for (const p of grid) expect(dist(p, EYE_CENTERS.left)).toBeLessThanOrEqual(EYE.discR + 1e-6)
  })
})

describe('o rosto inteiro', () => {
  it('as partes na ordem do acordar, com a luz da antena por último', () => {
    expect(ROBOT_PARTS.map((p) => p.id)).toEqual(['head', 'ears', 'stem', 'eye-left', 'eye-right', 'mouth', 'tip'])
    expect(ROBOT_PARTS.at(-1)?.color).toBe('accent')
  })

  it('a boca das partículas é a mesma curva do SVG', () => {
    const mouth = ROBOT_PARTS.find((p) => p.id === 'mouth')
    expect(mouth?.points[0]).toEqual(MOUTH.smile.from)
    expect(mouth?.points.at(-1)).toEqual(MOUTH.smile.to)
    expect(mouth?.points).toEqual(sampleQuad(MOUTH.smile, 1.5))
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

  it('orelhas e antena no mesmo passo de pontos', () => {
    expect(EARS.dots).toHaveLength(6)
    expect(ANTENNA.stem[0].y).toBeLessThan(HEAD.cy - HEAD.ry)
    expect(ANTENNA.tip.y).toBeLessThan(ANTENNA.stem[1].y)
  })

  it('as cores do robô são os tokens do site', () => {
    expect(ROBOT_COLORS.ink).toBe(COLORS.ink)
    expect(ROBOT_COLORS.accent).toBe(COLORS.accent)
    expect(ROBOT_COLORS.done).toBe(COLORS.green)
    expect(ROBOT_COLORS.error).toBe(COLORS.lineStrong)
  })

  it('encaixe no palco: centrado, com a mesma folga para o SVG e as partículas', () => {
    const fit = fitToStage(560, 520)
    expect(fit.size).toBeCloseTo(520 * 0.86, 6)
    expect(fit.left + fit.size / 2).toBeCloseTo(280, 6)
    expect(fit.top + fit.size / 2).toBeCloseTo(260, 6)
    expect(fit.scale).toBeCloseTo(fit.size / ROBOT_SIZE, 9)
  })
})
