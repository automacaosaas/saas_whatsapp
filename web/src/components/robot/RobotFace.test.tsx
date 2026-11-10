import { render } from '@testing-library/react'
import { renderToString } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import {
  ANTENNA,
  EARS,
  EYE,
  EYE_CENTERS,
  HEAD_DOT_R,
  HEAD_PATH,
  MOUTH,
  ROBOT_COLORS,
  ROBOT_PARTS,
  ROBOT_VIEWBOX,
  SOLID,
  circlesPath,
  headDots,
  quadPath,
} from './geometry'
import { ROBOT_STATES } from './look'
import type { RobotState } from './look'
import { RobotFace } from './RobotFace'
import { createRobotController } from './robotController'

const svgOf = (container: HTMLElement) => container.querySelector<SVGSVGElement>('svg[data-robot]')!
const part = (svg: Element, name: string) => svg.querySelector(`[data-part="${name}"]`)!
const shown = (el: Element) => el.getAttribute('display') !== 'none'

/** O desenho inteiro, parte por parte (sem os ids, que são de cada cópia). */
function drawing(svg: Element) {
  const parts: Record<string, Record<string, string>> = {}
  for (const el of svg.querySelectorAll('[data-part]')) {
    const attrs: Record<string, string> = {}
    for (const a of Array.from(el.attributes)) attrs[a.name] = a.value.replace(/robot[A-Za-z0-9]+/g, 'ID')
    parts[el.getAttribute('data-part')!] = attrs
  }
  const dots = [...svg.querySelectorAll('[data-part="thought"] circle')].map((c) => c.getAttribute('opacity'))
  return { state: svg.getAttribute('data-state'), parts, dots }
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
      const disc = part(svg, `eye-${side}`).querySelector('circle')!
      expect([disc.getAttribute('cx'), disc.getAttribute('cy'), disc.getAttribute('r')]).toEqual(
        [EYE_CENTERS[side].x, EYE_CENTERS[side].y, EYE.discR].map(String),
      )
    }
    expect(part(svg, 'mouth')).toHaveAttribute('d', quadPath(MOUTH.smile))
    const tip = part(svg, 'tip')
    expect([tip.getAttribute('cx'), tip.getAttribute('cy'), tip.getAttribute('r')]).toEqual(
      [ANTENNA.tip.x, ANTENNA.tip.y, ANTENNA.tip.r].map(String),
    )
    expect(tip).toHaveAttribute('fill', ROBOT_COLORS.accent)
  })

  it('em repouso: pupilas como no logo (em cima à direita), olhos e boca sem transform', () => {
    const svg = svgOf(render(<RobotFace size={112} />).container)

    expect(part(svg, 'pupil-left')).toHaveAttribute(
      'transform',
      `translate(${EYE_CENTERS.left.x + EYE.pupilRest.x} ${EYE_CENTERS.left.y + EYE.pupilRest.y})`,
    )
    expect(part(svg, 'eye-left')).not.toHaveAttribute('transform')
    expect(part(svg, 'mouth')).not.toHaveAttribute('transform')
    expect(shown(part(svg, 'open-left'))).toBe(true)
    expect(shown(part(svg, 'arc-left'))).toBe(false)
    expect(shown(part(svg, 'halo'))).toBe(false)
    expect(shown(part(svg, 'ring'))).toBe(false)
    expect(shown(part(svg, 'thought'))).toBe(false)
  })

  it('a variante cheia é o logo com dois olhos: cabeça com o degradê, rosto branco, orelhas azuis', () => {
    const svg = svgOf(render(<RobotFace size={52} />).container)

    expect(part(svg, 'head')).toHaveAttribute('d', HEAD_PATH)
    expect(part(svg, 'head').getAttribute('fill')).toMatch(/^url\(#robot[A-Za-z0-9]+-paint\)$/)
    expect(part(svg, 'mouth')).toHaveAttribute('stroke', ROBOT_COLORS.white)
    expect(part(svg, 'ears')).toHaveAttribute('fill', SOLID.earColor)
    expect(part(svg, 'tip')).toHaveAttribute('r', String(SOLID.tip.r))
    // Sem o disco da aurora e sem os pontinhos do "pensando".
    expect(part(svg, 'eye-left').querySelectorAll(':scope > circle')).toHaveLength(0)
    expect(svg.querySelector('[data-part="thought"]')).toBeNull()
  })

  it.each<[RobotState, (svg: Element) => void]>([
    ['listening', (svg) => expect(part(svg, 'pupil-left').getAttribute('transform')).toContain('scale(1.2)')],
    ['thinking', (svg) => {
      expect(shown(part(svg, 'thought'))).toBe(true)
      expect(part(svg, 'tip')).toHaveAttribute('opacity', '0.4')
      expect(part(svg, 'mouth')).toHaveAttribute('d', quadPath(MOUTH.flat))
    }],
    ['speaking', (svg) => expect(part(svg, 'mouth')).toHaveAttribute('fill', ROBOT_COLORS.ink)],
    ['acting', (svg) => {
      expect(shown(part(svg, 'ring'))).toBe(true)
      expect(part(svg, 'eye-left').getAttribute('transform')).toMatch(/^matrix\(1 0 0 0\.7 /)
    }],
    ['done', (svg) => {
      expect(shown(part(svg, 'arc-left')) && shown(part(svg, 'arc-right'))).toBe(true)
      expect(shown(part(svg, 'open-left'))).toBe(false)
      expect(part(svg, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.done)
      expect(part(svg, 'mouth')).toHaveAttribute('d', quadPath(MOUTH.wide))
    }],
    ['error', (svg) => {
      expect(shown(part(svg, 'line-left'))).toBe(true)
      expect(part(svg, 'face')).toHaveAttribute('opacity', '0.75')
      expect(part(svg, 'face').getAttribute('filter')).toMatch(/^url\(#robot[A-Za-z0-9]+-gray\)$/)
      expect(part(svg, 'tip')).toHaveAttribute('fill', ROBOT_COLORS.error)
    }],
  ])('desenha o estado %s', (state, check) => {
    const svg = svgOf(render(<RobotFace size={112} state={state} />).container)

    expect(svg).toHaveAttribute('data-state', state)
    check(svg)
  })

  it('cada cópia tem os próprios ids (um degradê escondido não apaga as outras), e as referências existem', () => {
    const { container } = render(
      <>
        <RobotFace size={112} />
        <RobotFace size={28} />
      </>,
    )
    const ids = [...container.querySelectorAll('[id]')].map((el) => el.id)

    expect(new Set(ids).size).toBe(ids.length)
    expect(ids.every((id) => /^[a-zA-Z0-9-]+$/.test(id))).toBe(true)
    for (const el of container.querySelectorAll('[fill^="url(#"], [filter^="url(#"]')) {
      const ref = /url\(#([^)]+)\)/.exec(el.getAttribute('fill') ?? el.getAttribute('filter')!)![1]
      expect(el.closest('svg')!.querySelector(`#${ref}`)).not.toBeNull()
    }
  })

  it('roda no servidor (sem janela): o HTML do site já sai com o robô', () => {
    const html = renderToString(<RobotFace size={112} state="idle" />)

    expect(html).toContain('data-robot=""')
    expect(html).toContain('data-state="idle"')
    expect(html).not.toContain('style=')
  })

  it.each(ROBOT_STATES)('%s: o desenho do servidor é o mesmo que o controlador aplica (sem pulo na troca)', (state) => {
    const fromServer = svgOf(render(<RobotFace size={112} state={state} />).container)
    const live = svgOf(render(<RobotFace size={112} />).container)
    const robot = createRobotController(live, { motion: 'reduced', doneMs: null })

    robot.setState(state)

    expect(drawing(live)).toEqual(drawing(fromServer))
    robot.destroy()
  })

  it.each(ROBOT_STATES)('%s também na variante cheia', (state) => {
    const fromServer = svgOf(render(<RobotFace size={40} state={state} />).container)
    const live = svgOf(render(<RobotFace size={40} />).container)
    const robot = createRobotController(live, { motion: 'reduced', doneMs: null })

    robot.setState(state)

    expect(drawing(live)).toEqual(drawing(fromServer))
    robot.destroy()
  })
})
