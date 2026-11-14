import { render } from '@testing-library/react'
import { renderToString } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import cheiaPiscadinhaSvg from '../../../../brand/persona/rosto-cheio-piscadinha.svg?raw'
import cheiaSvg from '../../../../brand/persona/rosto-cheio.svg?raw'
import pontosPiscadinhaSvg from '../../../../brand/persona/rosto-pontos-piscadinha.svg?raw'
import pontosSvg from '../../../../brand/persona/rosto-pontos.svg?raw'
import {
  ANTENNA,
  EARS,
  EYE,
  EYE_CENTERS,
  EYE_LID,
  HEAD_DOT_R,
  HEAD_PATH,
  MOUTH,
  ROBOT_COLORS,
  ROBOT_PARTS,
  ROBOT_VIEWBOX,
  SOLID,
  circlesPath,
  headDots,
  offsetPath,
} from './geometry'
import { ROBOT_STATES } from './look'
import type { RobotState, RobotVariant } from './look'
import { RobotFace } from './RobotFace'
import { createRobotController } from './robotController'

const svgOf = (container: HTMLElement) => container.querySelector<SVGSVGElement>('svg[data-robot]')!
const part = (svg: Element, name: string) => svg.querySelector(`[data-part="${name}"]`)!
const shown = (el: Element) => el.getAttribute('display') !== 'none'

/** O desenho inteiro, parte por parte. */
function drawing(svg: Element) {
  const parts: Record<string, Record<string, string>> = {}
  for (const el of svg.querySelectorAll('[data-part]')) {
    const attrs: Record<string, string> = {}
    for (const a of Array.from(el.attributes)) attrs[a.name] = a.value
    parts[el.getAttribute('data-part')!] = attrs
  }
  const dots = [...svg.querySelectorAll('[data-part="thought"] circle')].map((c) => c.getAttribute('opacity'))
  return { state: svg.getAttribute('data-state'), lit: svg.getAttribute('data-lit'), parts, dots }
}

/** Um SVG de brand/persona, para comparar parte por parte (`data-part` igual ao do `RobotFace`). */
const brand = (raw: string) => new DOMParser().parseFromString(raw, 'image/svg+xml').documentElement
/** Os círculos de um caminho como os de brand/persona ("M{x − r} {y}a{r} {r} 0 1 0 {2r} 0…"), em centro e raio. */
const circles = (d: string | null) =>
  Array.from(d?.matchAll(/M(-?[\d.]+) (-?[\d.]+)a([\d.]+) /g) ?? [], (m) => ({
    x: Math.round((Number(m[1]) + Number(m[3])) * 1000) / 1000,
    y: Number(m[2]),
    r: Number(m[3]),
  }))
/** Onde a pupila do `RobotFace` está: o translate do grupo, com o raio do círculo de dentro. */
const pupilCircle = (svg: Element, side: 'left' | 'right') => {
  const g = part(svg, `pupil-${side}`)
  const m = /^translate\(([-\d.]+) ([-\d.]+)\)$/.exec(g.getAttribute('transform')!)!
  return { x: Number(m[1]), y: Number(m[2]), r: Number(g.querySelector('circle')!.getAttribute('r')) }
}
const discCircle = (svg: Element, side: 'left' | 'right') => {
  const c = part(svg, `open-${side}`).querySelector(':scope > circle')!
  return { x: Number(c.getAttribute('cx')), y: Number(c.getAttribute('cy')), r: Number(c.getAttribute('r')) }
}
const tipCircleOf = (svg: Element) => {
  const c = part(svg, 'tip')
  return { x: Number(c.getAttribute('cx')), y: Number(c.getAttribute('cy')), r: Number(c.getAttribute('r')) }
}

describe('RobotFace', () => {
  it('é só o desenho: escondido do leitor de tela, sem foco, do tamanho pedido', () => {
    const svg = svgOf(render(<RobotFace size={112} />).container)

    expect(svg).toHaveAttribute('aria-hidden', 'true')
    expect(svg).toHaveAttribute('focusable', 'false')
    expect(svg).toHaveAttribute('viewBox', ROBOT_VIEWBOX)
    expect(svg).toHaveAttribute('width', '112')
    expect(svg).toHaveAttribute('height', '112')
    expect(svg.textContent).toBe('')
  })

  it('pontos a partir de 64 px; cheia abaixo; a variante pode ser forçada', () => {
    expect(svgOf(render(<RobotFace size={64} />).container)).toHaveAttribute('data-variant', 'dots')
    expect(svgOf(render(<RobotFace size={63} />).container)).toHaveAttribute('data-variant', 'solid')
    expect(svgOf(render(<RobotFace size={160} variant="solid" />).container)).toHaveAttribute('data-variant', 'solid')
  })

  it('desenha as partes de ROBOT_PARTS nas posições da geometria (as mesmas das partículas)', () => {
    const svg = svgOf(render(<RobotFace size={420} />).container)

    expect(ROBOT_PARTS.map((p) => p.id)).toEqual(['head', 'ears', 'stem', 'eye-left', 'eye-right', 'mouth', 'tip'])
    expect(part(svg, 'head')).toHaveAttribute('d', circlesPath(headDots, HEAD_DOT_R))
    expect(part(svg, 'ears')).toHaveAttribute('d', circlesPath(EARS.dots, EARS.r))
    expect(part(svg, 'stem')).toHaveAttribute('d', circlesPath(ANTENNA.stem, ANTENNA.stemR))
    for (const side of ['left', 'right'] as const) {
      const eye = ROBOT_PARTS.find((p) => p.id === `eye-${side}`)!
      expect(discCircle(svg, side)).toEqual({ ...eye.points[0], r: eye.r })
      expect(part(svg, `open-${side}`).querySelector(':scope > circle')).toHaveAttribute('fill', ROBOT_COLORS.ink)
      // O furo das partículas é o brilho luar em repouso.
      expect(pupilCircle(svg, side)).toEqual(eye.hole)
    }
    expect(part(svg, 'mouth')).toHaveAttribute('d', MOUTH.smile)
    expect(part(svg, 'mouth')).toHaveAttribute('fill', ROBOT_COLORS.ink)
    expect(tipCircleOf(svg)).toEqual({ x: ANTENNA.tip.x, y: ANTENNA.tip.y, r: ANTENNA.tip.r })
    expect(part(svg, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.accent)
  })

  it('em repouso: luas cheias olhando para cima e à direita, olhos e boca sem transform', () => {
    const svg = svgOf(render(<RobotFace size={112} />).container)

    expect(part(svg, 'pupil-left')).toHaveAttribute(
      'transform',
      `translate(${EYE_CENTERS.left.x + EYE.pupilRest.x} ${EYE_CENTERS.left.y + EYE.pupilRest.y})`,
    )
    expect(part(svg, 'pupil-left').querySelector('circle')).toHaveAttribute('fill', ROBOT_COLORS.luar)
    expect(part(svg, 'eye-left')).not.toHaveAttribute('transform')
    expect(part(svg, 'mouth')).not.toHaveAttribute('transform')
    expect(shown(part(svg, 'open-left'))).toBe(true)
    expect(shown(part(svg, 'arc-left'))).toBe(false)
    expect(shown(part(svg, 'halo'))).toBe(false)
    expect(shown(part(svg, 'ring'))).toBe(false)
    expect(shown(part(svg, 'thought'))).toBe(false)
  })

  it('a variante cheia: cabeça e haste anil-noite, orelhas noite, olhos e boca luar com a pupila noite', () => {
    const svg = svgOf(render(<RobotFace size={52} />).container)

    expect(part(svg, 'head')).toHaveAttribute('d', HEAD_PATH)
    expect(part(svg, 'head')).toHaveAttribute('fill', ROBOT_COLORS.anilNoite)
    expect(part(svg, 'stem')).toHaveAttribute('stroke', ROBOT_COLORS.anilNoite)
    expect(part(svg, 'ears')).toHaveAttribute('fill', ROBOT_COLORS.ink)
    expect(part(svg, 'mouth')).toHaveAttribute('fill', ROBOT_COLORS.luar)
    expect(part(svg, 'tip')).toHaveAttribute('r', String(SOLID.tip.r))
    expect(discCircle(svg, 'left')).toEqual({ ...EYE_CENTERS.left, r: SOLID.eyeDiscR })
    expect(part(svg, 'open-left').querySelector(':scope > circle')).toHaveAttribute('fill', ROBOT_COLORS.luar)
    expect(part(svg, 'pupil-left').querySelector('circle')).toHaveAttribute('fill', ROBOT_COLORS.ink)
    expect(part(svg, 'pupil-left').querySelector('circle')).toHaveAttribute('r', String(SOLID.pupilR))
    // O disco fica dentro de `open-*`: a pálpebra troca o olho inteiro. Sem os pontinhos do "pensando".
    expect(part(svg, 'eye-left').querySelectorAll(':scope > circle')).toHaveLength(0)
    expect(svg.querySelector('[data-part="thought"]')).toBeNull()
  })

  it('cores chapadas, sem degradê, filtro ou id: muitos robôs na mesma tela não dividem nada', () => {
    const { container } = render(
      <>
        <RobotFace size={112} state="error" />
        <RobotFace size={28} state="error" />
      </>,
    )
    const tags = new Set([...container.querySelectorAll('svg *')].map((el) => el.tagName.toLowerCase()))

    // Só formas: nada de <defs>, degradê ou filtro.
    expect([...tags].sort()).toEqual(['circle', 'g', 'path', 'rect'])
    expect(container.querySelectorAll('[id]')).toHaveLength(0)
    expect(container.querySelectorAll('[fill^="url("], [stroke^="url("], [filter]')).toHaveLength(0)
  })

  it.each<[RobotState, (svg: Element) => void]>([
    ['listening', (svg) => expect(part(svg, 'pupil-left').getAttribute('transform')).toContain('scale(1.2)')],
    ['thinking', (svg) => {
      expect(shown(part(svg, 'thought'))).toBe(true)
      expect(part(svg, 'tip')).toHaveAttribute('opacity', '0.4')
      expect(part(svg, 'mouth')).toHaveAttribute('d', MOUTH.flat)
      expect(part(svg, 'mouth')).toHaveAttribute('stroke', ROBOT_COLORS.ink)
    }],
    ['speaking', (svg) => expect(part(svg, 'mouth')).toHaveAttribute('fill', ROBOT_COLORS.ink)],
    ['acting', (svg) => {
      expect(shown(part(svg, 'ring'))).toBe(true)
      expect(part(svg, 'ring')).toHaveAttribute('stroke', ROBOT_COLORS.blue)
      expect(part(svg, 'eye-left').getAttribute('transform')).toMatch(/^matrix\(1 0 0 0\.7 /)
    }],
    ['done', (svg) => {
      expect(shown(part(svg, 'arc-left')) && shown(part(svg, 'arc-right'))).toBe(true)
      expect(shown(part(svg, 'open-left'))).toBe(false)
      expect(part(svg, 'arc-left')).toHaveAttribute('fill', ROBOT_COLORS.ink)
      expect(part(svg, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.done)
      expect(part(svg, 'mouth')).toHaveAttribute('d', MOUTH.wide)
    }],
    ['error', (svg) => {
      expect(shown(part(svg, 'line-left'))).toBe(true)
      expect(shown(part(svg, 'open-left'))).toBe(false)
      expect(part(svg, 'face')).toHaveAttribute('opacity', '0.75')
      expect(part(svg, 'face')).not.toHaveAttribute('filter')
      expect(part(svg, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.error)
      expect(part(svg, 'mouth')).toHaveAttribute('d', MOUTH.frown)
    }],
  ])('desenha o estado %s', (state, check) => {
    const svg = svgOf(render(<RobotFace size={112} state={state} />).container)

    expect(svg).toHaveAttribute('data-state', state)
    check(svg)
  })

  it('agindo na variante cheia: o arco corre por dentro da cabeça, em luar', () => {
    const svg = svgOf(render(<RobotFace size={40} state="acting" />).container)

    expect(shown(part(svg, 'ring'))).toBe(true)
    expect(part(svg, 'ring')).toHaveAttribute('stroke', ROBOT_COLORS.luar)
    expect(part(svg, 'ring')).toHaveAttribute('stroke-opacity', '0.9')
    expect(part(svg, 'ring')).toHaveAttribute('stroke-width', '6')
  })

  it('a luz acesa é o padrão (sem `data-lit`); o anel do "tem algo para você" sai dela', () => {
    const svg = svgOf(render(<RobotFace size={112} />).container)

    expect(svg).not.toHaveAttribute('data-lit')
    expect(part(svg, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.accent)
    expect(part(svg, 'halo')).toHaveAttribute('stroke', ROBOT_COLORS.accent)
  })

  it.each<[RobotVariant, number, string, string | null]>([
    ['solid', 28, ROBOT_COLORS.anilNoite, null],
    ['dots', 112, ROBOT_COLORS.ink, String(ANTENNA.stemOpacity)],
  ])('%s apagada (`lit={false}`): a ponta é da cor do corpo em todos os estados, e o resto do rosto é o mesmo', (variant, size, color, opacity) => {
    for (const state of ROBOT_STATES) {
      const unlit = svgOf(render(<RobotFace size={size} state={state} lit={false} />).container)
      const lit = svgOf(render(<RobotFace size={size} state={state} />).container)

      expect(unlit).toHaveAttribute('data-variant', variant)
      expect(unlit).toHaveAttribute('data-lit', 'false')
      expect(part(unlit, 'tip')).toHaveAttribute('fill', color)
      expect(part(unlit, 'tip').getAttribute('opacity'), state).toBe(opacity)
      const { parts: a } = drawing(unlit)
      const { parts: b } = drawing(lit)
      expect({ ...a, tip: b.tip }, state).toEqual(b)
    }
  })

  it('roda no servidor (sem janela): o HTML do site já sai com o robô', () => {
    const html = renderToString(<RobotFace size={112} state="idle" />)

    expect(html).toContain('data-robot=""')
    expect(html).toContain('data-state="idle"')
    expect(html).not.toContain('style=')
    expect(html).not.toContain('data-lit')
    expect(renderToString(<RobotFace size={28} lit={false} />)).toContain('data-lit="false"')
  })

  describe.each<[string, boolean]>([
    ['acesa', true],
    ['apagada', false],
  ])('luz %s', (_, lit) => {
    it.each(ROBOT_STATES)('%s: o desenho do servidor é o mesmo que o controlador aplica (sem pulo na troca)', (state) => {
      const fromServer = svgOf(render(<RobotFace size={112} state={state} lit={lit} />).container)
      const live = svgOf(render(<RobotFace size={112} lit={lit} />).container)
      const robot = createRobotController(live, { motion: 'reduced', doneMs: null })

      robot.setState(state)

      expect(drawing(live)).toEqual(drawing(fromServer))
      robot.destroy()
    })

    it.each(ROBOT_STATES)('%s também na variante cheia', (state) => {
      const fromServer = svgOf(render(<RobotFace size={40} state={state} lit={lit} />).container)
      const live = svgOf(render(<RobotFace size={40} lit={lit} />).container)
      const robot = createRobotController(live, { motion: 'reduced', doneMs: null })

      robot.setState(state)

      expect(drawing(live)).toEqual(drawing(fromServer))
      robot.destroy()
    })
  })
})

describe('o desenho é o de brand/persona (os SVGs de referência da marca)', () => {
  it.each<[string, string, number]>([
    ['rosto-cheio.svg', cheiaSvg, 40],
    ['rosto-pontos.svg', pontosSvg, 112],
  ])('%s: a boca, as cores, a luz e os círculos de cada parte', (_, raw, size) => {
    const ref = brand(raw)
    const svg = svgOf(render(<RobotFace size={size} />).container)
    const solid = size < 64

    for (const name of ['head', 'ears', 'stem', 'tip', 'mouth']) {
      for (const attr of ['fill', 'stroke', 'stroke-width']) {
        const want = ref.querySelector(`[data-part="${name}"]`)!.getAttribute(attr)
        if (want !== null) expect(part(svg, name).getAttribute(attr), `${name} ${attr}`).toBe(want)
      }
    }
    expect(part(svg, 'mouth')).toHaveAttribute('d', ref.querySelector('[data-part="mouth"]')!.getAttribute('d'))
    expect(tipCircleOf(svg)).toEqual(circles(ref.querySelector('[data-part="tip"]')!.getAttribute('d'))[0])
    for (const side of ['left', 'right'] as const) {
      const eye = ref.querySelector(`[data-part="eye-${side}"]`)!
      const disc = eye.querySelector(':scope > path:not([data-part])')!
      const pupil = eye.querySelector(`[data-part="pupil-${side}"]`)!
      expect(discCircle(svg, side)).toEqual(circles(disc.getAttribute('d'))[0])
      expect(pupilCircle(svg, side)).toEqual(circles(pupil.getAttribute('d'))[0])
      expect(part(svg, `open-${side}`).querySelector(':scope > circle')).toHaveAttribute('fill', disc.getAttribute('fill'))
      expect(part(svg, `pupil-${side}`).querySelector('circle')).toHaveAttribute('fill', pupil.getAttribute('fill'))
    }
    if (solid) {
      expect(part(svg, 'head')).toHaveAttribute('d', ref.querySelector('[data-part="head"]')!.getAttribute('d'))
      expect(part(svg, 'stem')).toHaveAttribute('d', ref.querySelector('[data-part="stem"]')!.getAttribute('d'))
    } else {
      for (const name of ['head', 'ears', 'stem']) {
        const want = ref.querySelector(`[data-part="${name}"]`)!
        expect(circles(part(svg, name).getAttribute('d')), name).toEqual(circles(want.getAttribute('d')))
        expect(part(svg, name)).toHaveAttribute('fill-opacity', String(Number(want.getAttribute('fill-opacity'))))
      }
    }
  })

  it.each<[string, string, number, string]>([
    ['rosto-cheio-piscadinha.svg', cheiaPiscadinhaSvg, 40, SOLID.lid],
    ['rosto-pontos-piscadinha.svg', pontosPiscadinhaSvg, 112, EYE_LID],
  ])('%s: a pálpebra de lua da piscadinha é o caminho de lá, número a número', (_, raw, size, lid) => {
    const ref = brand(raw).querySelector('[data-part="eye-left"]')!
    const svg = svgOf(render(<RobotFace size={size} state="done" />).container)

    expect(offsetPath(lid, EYE_CENTERS.left.x, EYE_CENTERS.left.y)).toBe(ref.getAttribute('d'))
    expect(part(svg, 'arc-left')).toHaveAttribute('d', ref.getAttribute('d'))
    expect(part(svg, 'arc-left')).toHaveAttribute('fill', ref.getAttribute('fill'))
    expect(part(svg, 'arc-right')).toHaveAttribute('d', offsetPath(lid, EYE_CENTERS.right.x, EYE_CENTERS.right.y))
  })
})
