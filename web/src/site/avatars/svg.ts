/**
 * O desenho dos retratos das pessoas fictícias (docs/MIRA_SITE.md, seção 8) como texto SVG: fundo, ombros, rosto,
 * cabelo, dois pontos nos olhos e um sorrisinho. Chapado, sem contorno, sem foto e sem rosto realista. Vira uma imagem
 * `data:` (um nó só na página, sem ids que possam se repetir); a CSP do site aceita `img-src data:`.
 */
import { PERSONAS } from '../data/personas'
import type { Persona, PersonaId } from '../data/personas'

/** Os traços do rosto: olhos e sorriso na cor mais escura da paleta. */
export const FEATURES = '#1F1A17'

const SHOULDERS = 'M7 40C7.5 32 12.6 28.6 20 28.6S32.5 32 33 40Z'
const CAP = 'M12.5 17.2C12.2 10.9 15.7 7.9 20 7.9s7.8 3 7.5 9.3c-1.7-3.6-4.1-4.9-7.5-4.9s-5.8 1.3-7.5 4.9Z'
const CURLY_FRINGE = 'M13 15.6c.8-4.5 3.6-6.6 7-6.6s6.2 2.1 7 6.6c-1.6-2.4-3.8-3.4-7-3.4s-5.4 1-7 3.4Z'
const SHORT = 'M12.7 16.4c-.4-5.8 2.8-8.9 7.3-8.9 4.3 0 7.6 2.9 7.3 8.6-1.2-2.5-3.1-3.9-6-4.2-2.1 1.6-5.3 2.6-8.6 4.5Z'
const MUSTACHE = 'M17.1 20.6c1-.9 2-1.2 2.9-.8.9-.4 1.9-.1 2.9.8-1 .6-1.9.8-2.9.4-1 .4-1.9.2-2.9-.4Z'
const CURLS: readonly (readonly [number, number, number])[] = [
  [13.2, 13.2, 4],
  [16.2, 9.6, 4],
  [20, 8.4, 4.2],
  [23.8, 9.6, 4],
  [26.8, 13.2, 4],
  [12.6, 18.2, 3.4],
  [27.4, 18.2, 3.4],
  [13.9, 22.6, 3],
  [26.1, 22.6, 3],
]

const path = (d: string, fill: string) => `<path d="${d}" fill="${fill}"/>`

/** O cabelo atrás do rosto (o volume do cacheado) e o da frente (franja, coque, bigode). */
function hair(p: Persona): { back: string; front: string } {
  switch (p.hairStyle) {
    case 'coque':
      return { back: '', front: `<circle cx="20" cy="6.6" r="3.7" fill="${p.hair}"/>${path(CAP, p.hair)}` }
    case 'cacheado':
      return {
        back: `<g fill="${p.hair}">${CURLS.map(([cx, cy, r]) => `<circle cx="${cx}" cy="${cy}" r="${r}"/>`).join('')}</g>`,
        front: path(CURLY_FRINGE, p.hair),
      }
    case 'curto-bigode':
      return { back: '', front: path(CAP, p.hair) + path(MUSTACHE, p.hair) }
    case 'curto':
      return { back: '', front: path(SHORT, p.hair) }
  }
}

/** O SVG do retrato (40 × 40). */
export function personaSvg(id: PersonaId): string {
  const p = PERSONAS[id]
  const { back, front } = hair(p)
  const mustache = p.hairStyle === 'curto-bigode'
  const smile = mustache ? 'M18 22.6Q20 23.9 22 22.6' : 'M17.7 21.3Q20 23.1 22.3 21.3'
  return [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40">',
    `<rect width="40" height="40" fill="${p.background}"/>`,
    back,
    path(SHOULDERS, p.clothes),
    `<rect x="17" y="22.5" width="6" height="7" rx="2" fill="${p.skin}"/>`,
    `<ellipse cx="20" cy="17.6" rx="7" ry="8" fill="${p.skin}"/>`,
    front,
    `<g fill="${FEATURES}"><circle cx="17.3" cy="17.4" r=".95"/><circle cx="22.7" cy="17.4" r=".95"/></g>`,
    `<path d="${smile}" fill="none" stroke="${FEATURES}" stroke-opacity=".7" stroke-width="1.2" stroke-linecap="round"/>`,
    '</svg>',
  ].join('')
}

/**
 * O SVG como endereço de imagem (`data:`), pronto para um `<img>`. Codifica só o que precisa (`%`, `#`, `<`, `>` e as
 * aspas): fica bem menor que o `encodeURIComponent` e continua um endereço válido. As aspas viram `%22` (e não aspas
 * simples, que o React escreveria como `&#x27;` no HTML).
 */
export const svgDataUri = (svg: string) =>
  `data:image/svg+xml,${svg
    .replace(/%/g, '%25')
    .replace(/"/g, '%22')
    .replace(/#/g, '%23')
    .replace(/</g, '%3C')
    .replace(/>/g, '%3E')}`
