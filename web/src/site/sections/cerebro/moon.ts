/**
 * A lua do Cérebro (spec v2, 2.5; geometria da v1, 3.4): o crescente são os 125 pontos de
 * `brand/persona/lua-de-pontos.svg`, e o lado da noite enche de pontos a cada informação. Tudo em unidades do
 * `viewBox` (−58 −58 116 116, a lua tem raio 50 e o centro em 0,0). Puro: roda no servidor (o SVG entra como texto).
 *
 * Para o HTML ficar leve, cada grupo de pontos é UM caminho: um ponto é um traço de comprimento zero com a ponta
 * redonda (`M x y h0`, o diâmetro é a espessura do traço). Só os pontos ocos (o que ela ainda não sabe) são arcos.
 */
import luaRaw from '../../../../../brand/persona/lua-de-pontos.svg?raw'

export interface Point {
  readonly x: number
  readonly y: number
}

export const MOON = {
  /** O raio da lua. */
  r: 50,
  viewBox: '-58 -58 116 116',
  /** O centro da lua dentro do arquivo da marca (o `viewBox` dele encosta na tinta). */
  fileCenter: { x: 52, y: 38.72 },
  /** O círculo que recorta o crescente: o lado da noite fica dentro dele. */
  cut: { x: -7.492, y: -18.544, r: 40 },
  /** A luz (urucum), a única luz quente desta seção. */
  light: { x: -2.72, y: 6, r: 10 },
  /** O raio dos pontos do crescente, dos pontos que enchem e dos ocos. */
  dotR: 1.62,
  fillR: 1.1,
  hollowR: 1.15,
  /** A grade hexagonal dos pontos que enchem. */
  grid: 4.4,
  /** A parte da grade que ela já sabe (em cinco ondas, uma por informação); o resto são os pontos ocos. */
  knownShare: 0.86,
  waves: 5,
} as const

export const MOON_VIEWBOX = MOON.viewBox

const round = (value: number) => Math.round(value * 100) / 100
const num = (value: number) => String(round(value))

/** Os centros dos círculos de um caminho feito de `M x y a r r …` (como os da marca). */
export function circleCenters(d: string): { x: number; y: number; r: number }[] {
  return Array.from(d.matchAll(/M(-?[\d.]+)[ ,](-?[\d.]+)a([\d.]+)/g), (m) => {
    const r = Number(m[3])
    return { x: Number(m[1]) + r, y: Number(m[2]), r }
  })
}

/** Os caminhos de `lua-de-pontos.svg`: os pontos do crescente e a luz. */
export function parseMoonFile(raw: string): { dots: Point[]; light: { x: number; y: number; r: number } } {
  const paths = Array.from(raw.matchAll(/<path\b[^>]*?\sd="([^"]+)"/g), (m) => m[1])
  if (paths.length < 2) throw new Error('lua-de-pontos.svg: esperava os pontos e a luz')
  const center = MOON.fileCenter
  const shift = (p: { x: number; y: number }) => ({ x: round(p.x - center.x), y: round(p.y - center.y) })
  const [light] = circleCenters(paths[1])
  if (!light) throw new Error('lua-de-pontos.svg: sem a luz')
  return { dots: circleCenters(paths[0]).map(shift), light: { ...shift(light), r: light.r } }
}

/** Os 125 pontos do crescente, com o centro da lua em 0,0. */
export const CRESCENT_DOTS: readonly Point[] = /*#__PURE__*/ parseMoonFile(luaRaw).dots

export interface MoonFill {
  /** Os pontos que ela já sabe, em cinco ondas (a primeira é a mais perto do crescente). */
  readonly waves: readonly (readonly Point[])[]
  /** O que ela ainda não sabe (pontos ocos, perto do centro do lado da noite). */
  readonly unknown: readonly Point[]
}

/**
 * A grade que enche o lado da noite: hexagonal (4,4), dentro do círculo de recorte (com 2,3 de folga), dentro da lua e
 * fora de uma margem de 2,4 em volta da luz. Do mais longe do centro do recorte (junto ao crescente) para o mais perto.
 */
export function moonFill(): MoonFill {
  const { r, cut, light, grid, knownShare, waves } = MOON
  const points: { x: number; y: number; d: number }[] = []
  for (let row = 0, y = -r; y <= r; row += 1, y += grid * 0.866) {
    for (let x = -r + (row % 2 ? grid / 2 : 0); x <= r; x += grid) {
      if (Math.hypot(x, y) > r - 2.6) continue
      const d = Math.hypot(x - cut.x, y - cut.y)
      if (d > cut.r - 2.3) continue
      if (Math.hypot(x - light.x, y - light.y) < light.r + 2.4) continue
      points.push({ x: round(x), y: round(y), d })
    }
  }
  points.sort((a, b) => b.d - a.d)
  const known = Math.round(points.length * knownShare)
  const out: Point[][] = Array.from({ length: waves }, () => [])
  points.slice(0, known).forEach((p, i) => out[Math.min(waves - 1, Math.floor((i / known) * waves))].push({ x: p.x, y: p.y }))
  return { waves: out, unknown: points.slice(known).map((p) => ({ x: p.x, y: p.y })) }
}

/** Um caminho de pontos: cada um é um traço de comprimento zero (desenhe com `stroke-linecap="round"`). */
export function dotsPath(points: readonly Point[]): string {
  return points.map((p) => `M${num(p.x)} ${num(p.y)}h0`).join('')
}

/** Um caminho de círculos ocos de raio `r`. */
export function ringsPath(points: readonly Point[], r: number): string {
  const d = num(r * 2)
  return points.map((p) => `M${num(p.x - r)} ${num(p.y)}a${num(r)} ${num(r)} 0 1 0 ${d} 0a${num(r)} ${num(r)} 0 1 0 -${d} 0Z`).join('')
}

const FILL = /*#__PURE__*/ moonFill()

/** O crescente (traço noite, espessura `2 × dotR`). */
export const CRESCENT_PATH: string = /*#__PURE__*/ dotsPath(CRESCENT_DOTS)
/** As cinco ondas (traço anil a 50%, espessura `2 × fillR`). */
export const WAVE_PATHS: readonly string[] = /*#__PURE__*/ FILL.waves.map(dotsPath)
/** O que ela ainda não sabe: os ocos, e os mesmos pontos cheios (aparecem com a sexta informação). */
export const UNKNOWN_RINGS_PATH: string = /*#__PURE__*/ ringsPath(FILL.unknown, MOON.hollowR)
export const UNKNOWN_DOTS_PATH: string = /*#__PURE__*/ dotsPath(FILL.unknown)
