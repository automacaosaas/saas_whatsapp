import { describe, expect, it } from 'vitest'
import { MOTION } from '../../site/brand'
import { DOTS_MIN_PX, EYE, EYE_CENTERS, HEAD, HEAD_DOT_R, MOUTH, ROBOT_COLORS, ROBOT_SIZE, SOLID, headDots, quadPath } from './geometry'
import {
  ROBOT_STATES,
  ROBOT_TIMING,
  THINKING_ORBIT_R,
  THOUGHT_DOTS,
  eyeSpec,
  eyeTransform,
  maxTravel,
  mouthPaint,
  mouthPath,
  pupilTransform,
  robotLook,
  scaleAround,
  thinkingCenter,
  variantFor,
} from './look'
import type { RobotVariant } from './look'

const VARIANTS: RobotVariant[] = ['dots', 'solid']

/** Aplica um `matrix(a b c d e f)` do SVG a um ponto. */
function applyMatrix(transform: string, p: { x: number; y: number }) {
  const [a, b, c, d, e, f] = /matrix\(([^)]+)\)/.exec(transform)![1].split(' ').map(Number)
  return { x: a * p.x + c * p.y + e, y: b * p.x + d * p.y + f }
}

describe('variante pelo tamanho', () => {
  it('pontos a partir de 64 px, cheia abaixo', () => {
    expect(variantFor(DOTS_MIN_PX)).toBe('dots')
    expect(variantFor(DOTS_MIN_PX - 1)).toBe('solid')
    expect(variantFor(28)).toBe('solid')
    expect(variantFor(420)).toBe('dots')
  })
})

describe('olhos de cada estado', () => {
  it.each(VARIANTS)('%s: em nenhum estado a pupila chega perto do anel (nem dando voltas, pensando)', (variant) => {
    const e = eyeSpec(variant)
    const ringInner = e.ringR - e.ringWidth / 2
    for (const state of ROBOT_STATES) {
      const look = robotLook(state, variant)
      const reach = Math.hypot(look.pupil.x, look.pupil.y) + (state === 'thinking' ? THINKING_ORBIT_R : 0)
      expect(reach + e.pupilR * look.pupilScale, state).toBeLessThanOrEqual(ringInner - 0.4 + 1e-9)
    }
  })

  it('o quanto a pupila anda: o da geometria, menos quando ela cresce (ouvindo)', () => {
    expect(maxTravel('dots')).toBe(EYE.pupilTravel)
    expect(maxTravel('solid')).toBe(SOLID.pupilTravel)
    expect(maxTravel('dots', 1.2)).toBeLessThan(EYE.pupilTravel)
    expect(maxTravel('solid', 1.2)).toBeLessThan(SOLID.pupilTravel)
  })

  it('pensando, a pupila fica em cima à direita, a (travel − 1) do centro (seção 6.3)', () => {
    const c = thinkingCenter('dots')
    expect(c.x).toBeGreaterThan(0)
    expect(c.y).toBeLessThan(0)
    expect(Math.hypot(c.x, c.y)).toBeCloseTo(EYE.pupilTravel - 1, 2)
  })

  it('repouso, ouvindo, feito e não deu: as formas da tabela', () => {
    expect(robotLook('idle', 'dots').pupil).toEqual(EYE.pupilRest)
    expect(robotLook('idle', 'solid').pupil).toEqual(SOLID.pupilRest)
    expect(robotLook('listening', 'dots')).toMatchObject({ pupil: { x: 0, y: 0 }, pupilScale: 1.2 })
    expect(robotLook('done', 'dots')).toMatchObject({ eyes: 'arc', tip: { color: ROBOT_COLORS.done } })
    expect(robotLook('error', 'dots')).toMatchObject({ eyes: 'line', dim: true, tip: { color: ROBOT_COLORS.error } })
    expect(robotLook('acting', 'dots')).toMatchObject({ eyeScaleY: 0.7, ring: true })
    expect(robotLook('thinking', 'dots')).toMatchObject({ thought: true, tip: { opacity: 0.4 } })
    // Os pontinhos do "pensando" só existem na variante pontos.
    expect(robotLook('thinking', 'solid').thought).toBe(false)
  })
})

describe('boca', () => {
  it('o sorriso do repouso é a mesma curva das partículas', () => {
    expect(mouthPath(robotLook('idle', 'dots').mouth)).toBe(quadPath(MOUTH.smile))
  })

  it('cada estado tem a sua boca (sorriso, reta, "o", fala, sorriso largo, tristeza)', () => {
    const paths = new Set(ROBOT_STATES.map((s) => mouthPath(robotLook(s, 'dots').mouth)))
    // idle, attention e acting sorriem igual; os outros cinco são diferentes.
    expect(paths.size).toBe(6)
  })

  it('tinta na variante pontos, branco na cheia; a boca falando é cheia', () => {
    expect(mouthPaint(robotLook('idle', 'dots').mouth, 'dots')).toMatchObject({ fill: 'none', stroke: ROBOT_COLORS.ink })
    expect(mouthPaint(robotLook('idle', 'solid').mouth, 'solid')).toMatchObject({ fill: 'none', stroke: ROBOT_COLORS.white })
    expect(mouthPaint(robotLook('speaking', 'dots').mouth, 'dots').fill).toBe(ROBOT_COLORS.ink)
  })

  it('o "o" de quem ouve e a boca falando ficam no lugar da boca', () => {
    expect(mouthPath({ kind: 'open', r: MOUTH.open.r })).toMatch(new RegExp(`^M${MOUTH.open.x - MOUTH.open.r} ${MOUTH.open.y}a`))
    expect(mouthPath({ kind: 'talk', ry: 2 })).toMatch(new RegExp(`^M${MOUTH.talk.cx - MOUTH.talk.rx} ${MOUTH.talk.cy}a`))
  })
})

describe('transformações (as mesmas strings no servidor e no DOM)', () => {
  it('sem achatar nem virar, o olho não tem transform', () => {
    expect(eyeTransform(EYE_CENTERS.left, 1)).toBeNull()
  })

  it('piscar achata em volta do centro do olho: o centro não sai do lugar', () => {
    const t = eyeTransform(EYE_CENTERS.left, 0.08)!
    const p = applyMatrix(t, EYE_CENTERS.left)
    expect(p.x).toBeCloseTo(EYE_CENTERS.left.x, 6)
    expect(p.y).toBeCloseTo(EYE_CENTERS.left.y, 6)
  })

  it('virando, o olho anda junto (dx, dy)', () => {
    const p = applyMatrix(eyeTransform(EYE_CENTERS.right, 1, 1.5, -0.5)!, EYE_CENTERS.right)
    expect(p).toEqual({ x: EYE_CENTERS.right.x + 1.5, y: EYE_CENTERS.right.y - 0.5 })
  })

  it('a luz cresce em volta do próprio centro', () => {
    const tip = { x: 60, y: 10.83 }
    expect(scaleAround(tip, 1)).toBeNull()
    const p = applyMatrix(scaleAround(tip, 1.35)!, tip)
    expect(p.x).toBeCloseTo(tip.x, 2)
    expect(p.y).toBeCloseTo(tip.y, 2)
  })

  it('a pupila vai para o centro do olho + o deslocamento, com a escala só quando muda', () => {
    expect(pupilTransform({ x: 43, y: 66 }, { x: 1.6, y: -1.4 })).toBe('translate(44.6 64.6)')
    expect(pupilTransform({ x: 43, y: 66 }, { x: 0, y: 0 }, 1.2)).toBe('translate(43 66) scale(1.2)')
  })
})

describe('pontinhos do "pensando"', () => {
  it('cabem no quadro e não encostam no contorno da cabeça', () => {
    for (const dot of THOUGHT_DOTS) {
      expect(dot.x + dot.r).toBeLessThanOrEqual(ROBOT_SIZE)
      expect(dot.y - dot.r).toBeGreaterThanOrEqual(0)
      for (const head of headDots) expect(Math.hypot(dot.x - head.x, dot.y - head.y)).toBeGreaterThan(dot.r + HEAD_DOT_R + 2)
    }
    // Acima da cabeça, à direita.
    expect(Math.min(...THOUGHT_DOTS.map((d) => d.y + d.r))).toBeLessThan(HEAD.cy - HEAD.ry)
  })
})

describe('tempos', () => {
  it('o balão do site digita no mesmo ritmo da boca', () => {
    expect(ROBOT_TIMING.charMs).toBe(MOTION.robotCharMs)
  })

  it('piscar: fecha 70, segura 40, abre 110 (seção 6.4)', () => {
    expect([ROBOT_TIMING.blinkCloseMs, ROBOT_TIMING.blinkHoldMs, ROBOT_TIMING.blinkOpenMs]).toEqual([70, 40, 110])
  })
})
