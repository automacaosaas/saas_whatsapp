import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { AVATAR_PALETTE, PERSONAS } from '../data/personas'
import type { PersonaId } from '../data/personas'
import { robotAvatarSvg } from '../mock/robotSvg'
import { PersonaAvatar } from './Avatar'
import { FEATURES, personaSvg, svgDataUri } from './svg'

// Os retratos das pessoas fictícias (docs/MIRA_SITE.md, seção 8): desenho chapado, sempre decoração, um nó só (imagem
// `data:`), sem ids que possam se repetir, nas cores da paleta e com um desenho diferente para cada pessoa.

const IDS = Object.keys(PERSONAS) as PersonaId[]
const palette = new Set<string>(
  [
    ...Object.values(AVATAR_PALETTE.backgrounds),
    ...AVATAR_PALETTE.skins,
    ...AVATAR_PALETTE.hairs,
    ...AVATAR_PALETTE.clothes,
    FEATURES,
  ].map((c) => c.toUpperCase()),
)

const colorsOf = (svg: string) => Array.from(svg.matchAll(/(?:fill|stroke)="(#[0-9A-Fa-f]{6})"/g), (m) => m[1].toUpperCase())

describe('PersonaAvatar', () => {
  it.each(IDS)('%s: imagem decorativa (alt vazio), no tamanho pedido', (id) => {
    const { container } = render(<PersonaAvatar persona={id} size={40} />)
    const img = container.querySelector('img') as HTMLImageElement
    expect(img).toHaveAttribute('alt', '')
    expect(img).toHaveAttribute('width', '40')
    expect(img).toHaveAttribute('height', '40')
    expect(img.getAttribute('src')).toBe(svgDataUri(personaSvg(id)))
  })

  it.each(IDS)('%s: o desenho usa só a paleta, sem ids, com o fundo da pessoa', (id) => {
    const svg = personaSvg(id)
    expect(svg).not.toMatch(/\sid="/)
    const colors = colorsOf(svg)
    expect(colors.length).toBeGreaterThan(4)
    for (const color of colors) expect(palette.has(color), color).toBe(true)
    expect(svg).toContain(`fill="${PERSONAS[id].background}"`)
    expect(svg.startsWith('<svg xmlns="http://www.w3.org/2000/svg"')).toBe(true)
  })

  it('cada pessoa tem o seu desenho (cabelo, pele, fundo)', () => {
    expect(new Set(IDS.map(personaSvg)).size).toBe(IDS.length)
  })

  it.each([24, 28, 40] as const)('tamanho %i', (size) => {
    const { container } = render(<PersonaAvatar persona="paula" size={size} />)
    expect(container.querySelector('img')).toHaveAttribute('height', String(size))
  })
})

describe('o avatar parado da IA', () => {
  it('é o robô da variante cheia, com as cores do logo e a luz da antena', () => {
    const svg = robotAvatarSvg()
    expect(svg).toContain('stop-color="#2563EB"')
    expect(svg).toContain('stop-color="#10B981"')
    expect(svg).toContain('fill="#D9481C"')
    // O sorriso é o da geometria do robô.
    expect(svg).toContain('d="M51 90Q60 97 69 90"')
    // O único id fica dentro da imagem (não vaza para a página).
    expect(svg.match(/\sid="/g)).toHaveLength(1)
  })
})
