import { describe, expect, it } from 'vitest'
import { MOTION } from '../../site/brand'
import {
  ANTENNA,
  DOTS_MIN_PX,
  EYE,
  EYE_CENTERS,
  EYE_LID,
  HEAD,
  HEAD_DOT_R,
  MOUTH,
  MOUTH_WIDTH,
  ROBOT_COLORS,
  ROBOT_SIZE,
  SOLID,
  headDots,
} from './geometry'
import {
  ROBOT_STATES,
  ROBOT_TIMING,
  THINKING_ORBIT_R,
  THOUGHT_DOTS,
  eyeSpec,
  eyeTransform,
  featureColor,
  maxTravel,
  mouthPaint,
  mouthPath,
  pupilColor,
  pupilTransform,
  robotLook,
  scaleAround,
  thinkingCenter,
  unlitTip,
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
  it.each(VARIANTS)('%s: em nenhum estado a pupila chega perto da borda do disco (nem dando voltas, pensando)', (variant) => {
    const e = eyeSpec(variant)
    for (const state of ROBOT_STATES) {
      const look = robotLook(state, variant)
      const reach = Math.hypot(look.pupil.x, look.pupil.y) + (state === 'thinking' ? THINKING_ORBIT_R : 0)
      expect(reach + e.pupilR * look.pupilScale, state).toBeLessThanOrEqual(e.discR - 0.4 + 1e-9)
    }
  })

  it('as medidas de brand/persona: lua cheia noite com o brilho luar (pontos), lua cheia luar com a pupila noite (cheia)', () => {
    expect(eyeSpec('dots')).toMatchObject({ discR: 12.5, pupilR: 3.9, rest: { x: 2.4, y: -2.2 }, travel: 4.677, lid: EYE_LID })
    expect(eyeSpec('solid')).toMatchObject({ discR: 10, pupilR: 4.4, rest: { x: 2.1, y: -1.9 }, travel: 4.677, lid: SOLID.lid })
    expect([featureColor('dots'), pupilColor('dots')]).toEqual([ROBOT_COLORS.ink, ROBOT_COLORS.luar])
    expect([featureColor('solid'), pupilColor('solid')]).toEqual([ROBOT_COLORS.luar, ROBOT_COLORS.ink])
  })

  it('o quanto a pupila anda: o da geometria, além do repouso, e só menos quando o disco não comporta', () => {
    expect(maxTravel('dots')).toBe(EYE.pupilTravel)
    expect(maxTravel('solid')).toBe(SOLID.pupilTravel)
    // O alcance passa do repouso (3,26 e 2,83 do centro): seguir o ponteiro nunca puxa o brilho para dentro.
    expect(EYE.pupilTravel).toBeGreaterThan(Math.hypot(EYE.pupilRest.x, EYE.pupilRest.y))
    expect(SOLID.pupilTravel).toBeGreaterThan(Math.hypot(SOLID.pupilRest.x, SOLID.pupilRest.y))
    // Ouvindo (× 1,2): o disco de 12,5 ainda comporta tudo; o de 10 da cheia, não.
    expect(maxTravel('dots', 1.2)).toBe(EYE.pupilTravel)
    expect(maxTravel('solid', 1.2)).toBeLessThan(SOLID.pupilTravel)
    expect(maxTravel('solid', 1.2) + SOLID.pupilR * 1.2).toBeCloseTo(SOLID.eyeDiscR - 0.4, 9)
  })

  it.each(VARIANTS)('%s: pensando, a pupila fica em cima à direita, em (2,6; −2,6), a (travel − 1) do centro', (variant) => {
    const c = thinkingCenter(variant)
    expect(c).toEqual({ x: 2.6, y: -2.6 })
    expect(Math.hypot(c.x, c.y)).toBeCloseTo(eyeSpec(variant).travel - 1, 2)
  })

  it('repouso, ouvindo, feito e não deu: as formas da tabela', () => {
    expect(robotLook('idle', 'dots').pupil).toEqual(EYE.pupilRest)
    expect(robotLook('idle', 'solid').pupil).toEqual(SOLID.pupilRest)
    expect(robotLook('listening', 'dots')).toMatchObject({ pupil: { x: 0, y: 0 }, pupilScale: 1.2 })
    expect(robotLook('done', 'dots')).toMatchObject({ eyes: 'arc', tip: { color: ROBOT_COLORS.done } })
    expect(robotLook('error', 'dots')).toMatchObject({ eyes: 'line', dim: true, tip: { color: ROBOT_COLORS.error } })
    expect(robotLook('acting', 'dots')).toMatchObject({ eyeScaleY: 0.7, ring: true })
    expect(robotLook('thinking', 'dots')).toMatchObject({ thought: true, tip: { color: ROBOT_COLORS.accent, opacity: 0.4 } })
    // Os pontinhos do "pensando" só existem na variante pontos.
    expect(robotLook('thinking', 'solid').thought).toBe(false)
  })
})

describe('a luz da antena', () => {
  it.each(VARIANTS)('%s: acesa (o padrão), urucum; 40%% pensando, verde no "feito", cinza no "não deu"', (variant) => {
    for (const state of ROBOT_STATES) {
      const expected =
        state === 'done'
          ? { color: ROBOT_COLORS.done, opacity: 1 }
          : state === 'error'
            ? { color: ROBOT_COLORS.error, opacity: 1 }
            : { color: ROBOT_COLORS.accent, opacity: state === 'thinking' ? 0.4 : 1 }
      expect(robotLook(state, variant).tip, state).toEqual(expected)
      expect(robotLook(state, variant, true)).toEqual(robotLook(state, variant))
    }
  })

  it('apagada, a ponta é da cor do corpo: anil-noite na cheia, noite na opacidade da haste na de pontos', () => {
    expect(unlitTip('solid')).toEqual({ color: ROBOT_COLORS.anilNoite, opacity: 1 })
    expect(unlitTip('dots')).toEqual({ color: ROBOT_COLORS.ink, opacity: ANTENNA.stemOpacity })
  })

  it.each(VARIANTS)('%s: apagada, a ponta é a mesma em todos os estados (sem os 40%%, o verde ou o cinza); o resto do rosto não muda', (variant) => {
    for (const state of ROBOT_STATES) {
      const lit = robotLook(state, variant)
      const unlit = robotLook(state, variant, false)
      expect(unlit.tip, state).toEqual(unlitTip(variant))
      expect({ ...unlit, tip: lit.tip }, state).toEqual(lit)
    }
  })
})

describe('boca', () => {
  it('o repouso é a lua deitada, o mesmo caminho das partículas', () => {
    expect(robotLook('idle', 'dots').mouth).toEqual({ kind: 'moon', d: MOUTH.smile })
    expect(mouthPath(robotLook('idle', 'dots').mouth)).toBe(MOUTH.smile)
    expect(mouthPath(robotLook('idle', 'solid').mouth)).toBe(MOUTH.smile)
  })

  it('cada estado tem a sua boca (lua deitada, reta, "o", fala, lua maior, lua de cabeça para baixo)', () => {
    const paths = new Set(ROBOT_STATES.map((s) => mouthPath(robotLook(s, 'dots').mouth)))
    // idle, attention e acting sorriem igual; os outros cinco são diferentes.
    expect(paths.size).toBe(6)
    expect(mouthPath(robotLook('thinking', 'dots').mouth)).toBe(MOUTH.flat)
    expect(mouthPath(robotLook('done', 'dots').mouth)).toBe(MOUTH.wide)
    expect(mouthPath(robotLook('error', 'dots').mouth)).toBe(MOUTH.frown)
  })

  it('noite na variante pontos, luar na cheia; as luas e a fala são cheias, a reta e o "o" são traço', () => {
    expect(mouthPaint(robotLook('idle', 'dots').mouth, 'dots')).toEqual({ fill: ROBOT_COLORS.ink, stroke: 'none', width: 0 })
    expect(mouthPaint(robotLook('idle', 'solid').mouth, 'solid')).toEqual({ fill: ROBOT_COLORS.luar, stroke: 'none', width: 0 })
    expect(mouthPaint(robotLook('error', 'solid').mouth, 'solid').fill).toBe(ROBOT_COLORS.luar)
    expect(mouthPaint(robotLook('thinking', 'dots').mouth, 'dots')).toEqual({ fill: 'none', stroke: ROBOT_COLORS.ink, width: MOUTH_WIDTH })
    expect(mouthPaint(robotLook('thinking', 'solid').mouth, 'solid')).toEqual({ fill: 'none', stroke: ROBOT_COLORS.luar, width: SOLID.mouthWidth })
    expect(mouthPaint(robotLook('listening', 'solid').mouth, 'solid')).toMatchObject({ fill: 'none', stroke: ROBOT_COLORS.luar })
    expect(mouthPaint(robotLook('speaking', 'dots').mouth, 'dots').fill).toBe(ROBOT_COLORS.ink)
    expect(mouthPaint(robotLook('speaking', 'solid').mouth, 'solid').fill).toBe(ROBOT_COLORS.luar)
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
    expect(pupilTransform({ x: 43, y: 66 }, { x: 2.4, y: -2.2 })).toBe('translate(45.4 63.8)')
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
