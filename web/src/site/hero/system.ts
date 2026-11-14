/**
 * A geometria do sistema do herói (spec v2, seção 1.2): o planeta, as duas órbitas pontilhadas e os cinco cartões
 * físicos em órbita. Tudo em px do palco de referência (o `viewBox` do SVG); o palco de verdade é uma caixa de
 * proporção fixa que escala com a largura, e os cartões são HTML que NÃO escala (o texto fica em 12 px ou mais): cada
 * cartão guarda o centro em % da caixa e o tamanho em px, e o CSS o prende dentro da caixa com 8 px de folga.
 *
 * Sem DOM e sem imports do robô: o servidor (HeroStage.tsx), o motor de partículas e os testes leem daqui.
 */
import { SCRUB, TIMELINE } from './config'

export type SystemSize = 'phone' | 'tablet' | 'laptop' | 'desktop'

export const SYSTEM_SIZE_IDS: readonly SystemSize[] = ['phone', 'tablet', 'laptop', 'desktop']

/**
 * O palco de referência de cada largura (o `viewBox`) e a largura máxima da caixa no CSS. A caixa tem sempre a
 * proporção `width / height`; abaixo de `maxWidth` ela ocupa 100% da largura (o céu atrás é de ponta a ponta).
 */
export const SYSTEM_SIZES: Record<SystemSize, { readonly width: number; readonly height: number; readonly maxWidth: number; readonly from: number }> = {
  phone: { width: 390, height: 380, maxWidth: 430, from: 0 },
  tablet: { width: 768, height: 460, maxWidth: 768, from: 768 },
  laptop: { width: 1024, height: 460, maxWidth: 1024, from: 1024 },
  desktop: { width: 1440, height: 460, maxWidth: 1440, from: 1280 },
}

/** Qual palco vale numa largura de janela. */
export function sizeFor(viewportWidth: number): SystemSize {
  if (viewportWidth >= SYSTEM_SIZES.desktop.from) return 'desktop'
  if (viewportWidth >= SYSTEM_SIZES.laptop.from) return 'laptop'
  if (viewportWidth >= SYSTEM_SIZES.tablet.from) return 'tablet'
  return 'phone'
}

/** A caixa do palco (px de CSS) numa largura de janela: largura até o máximo do tamanho, altura pela proporção. */
export function stageBox(viewportWidth: number): { size: SystemSize; width: number; height: number; scale: number } {
  const size = sizeFor(viewportWidth)
  const ref = SYSTEM_SIZES[size]
  const width = Math.min(viewportWidth, ref.maxWidth)
  return { size, width, height: (width * ref.height) / ref.width, scale: width / ref.width }
}

export interface Orbit {
  readonly rx: number
  readonly ry: number
}

export interface System {
  readonly size: SystemSize
  /** O palco de referência. */
  readonly w: number
  readonly h: number
  /** O raio do planeta e a escala do símbolo da marca (o símbolo tem raio 50). */
  readonly R: number
  readonly k: number
  readonly cx: number
  readonly cy: number
  /** A luz: chama, no colo da lua. */
  readonly light: { readonly x: number; readonly y: number; readonly r: number }
  /** O círculo do lado da noite (o corte da lua): a malha pontilhada aparece só dentro dele. */
  readonly night: { readonly x: number; readonly y: number; readonly r: number }
  readonly inner: Orbit
  readonly outer: Orbit
}

const round = (value: number) => Math.round(value * 100) / 100

/**
 * O sistema para um palco de `w` × `h` (spec 1.2, tabela "Geometry"). O tamanho sai de `w`: < 768 celular, até 1023
 * tablet, até 1279 laptop, daí para cima desktop.
 */
export function computeSystem(w: number, h: number): System {
  const size = sizeFor(w)
  const spec = {
    phone: { R: 60, cy: 152, outer: Math.min(w / 2 - 12, 190), inner: 0.6, ratio: 0.44 },
    tablet: { R: 84, cy: 0.46 * h, outer: Math.min(w / 2 - 40, 344), inner: 0.58, ratio: 0.36 },
    laptop: { R: 96, cy: 0.47 * h, outer: Math.min(w / 2 - 150, 380), inner: 0.58, ratio: 0.32 },
    desktop: { R: 104, cy: 0.47 * h, outer: Math.min(w / 2 - 200, 520), inner: 0.58, ratio: 0.31 },
  }[size]
  const R = spec.R
  const k = R / 50
  const cx = w / 2
  const cy = round(spec.cy)
  const outerRx = round(spec.outer)
  const innerRx = round(spec.outer * spec.inner)
  return {
    size,
    w,
    h,
    R,
    k,
    cx,
    cy,
    // A luz do símbolo: (−2,72; +6,0) do centro, raio 10, na escala do planeta (0,2 R).
    light: { x: round(cx - 2.72 * k), y: round(cy + 6 * k), r: round(0.2 * R) },
    // O corte do símbolo: um círculo de raio 40 a 20 do centro, girado 22°.
    night: { x: round(cx - 7.492 * k), y: round(cy - 18.544 * k), r: round(40 * k) },
    inner: { rx: innerRx, ry: round(innerRx * spec.ratio) },
    outer: { rx: outerRx, ry: round(outerRx * spec.ratio) },
  }
}

/** O sistema de referência de cada tamanho (o que o servidor desenha). */
export function referenceSystem(size: SystemSize): System {
  const ref = SYSTEM_SIZES[size]
  return computeSystem(ref.width, ref.height)
}

/**
 * Os pontos das órbitas: um traço de comprimento zero com ponta redonda a cada 7,5 px de TELA (`non-scaling-stroke`),
 * com 1,9 px de diâmetro; luar a 50% (a de dentro) e a 38% (a de fora). O SVG (HeroStage.tsx) e o motor de partículas
 * (particles/formations.ts) leem daqui: os pontos do canvas caem em cima dos do desenho.
 */
export const ORBIT_DOTS = { dash: 7.5, width: 1.9, inner: 0.5, outer: 0.38 } as const

/**
 * A malha pontilhada do lado da noite: seis latitudes e um meridiano, girados −22°, luar a 22%. Um ponto a cada 7 px
 * do palco (5,5 no celular). `particleAlpha` é a opacidade das partículas apagadas que formam a malha.
 */
export const LATTICE = {
  latitudes: [-58, -34, -10, 14, 38, 62],
  tiltDeg: -22,
  /** A altura de cada latitude como fração da largura dela, e a largura do meridiano como fração do raio. */
  squash: 0.3,
  meridian: 0.42,
  dash: 7,
  dashPhone: 5.5,
  width: 1.5,
  widthPhone: 1.2,
  opacity: 0.22,
  particleAlpha: 0.3,
} as const

/** Um ponto da órbita: 90° = frente, no meio; 270° = atrás, no meio. */
export function orbitPoint(system: System, orbit: 'inner' | 'outer', deg: number): { x: number; y: number } {
  const o = system[orbit]
  const t = (deg * Math.PI) / 180
  return { x: system.cx + o.rx * Math.cos(t), y: system.cy + o.ry * Math.sin(t) }
}

// ---------- os cartões ----------

export type HeroCardId = 'aprovacao' | 'mensagem' | 'agenda' | 'pix' | 'nota'

interface OrbitPlace {
  readonly orbit: 'inner' | 'outer'
  readonly deg: number
  readonly w: number
  readonly h: number
}

interface RectPlace {
  /** Retângulo no palco de referência do celular (390 × 380): x, y, largura, altura. */
  readonly rect: readonly [number, number, number, number]
}

export interface HeroCard {
  readonly id: HeroCardId
  /** Os da frente são nítidos; os de trás não têm texto nenhum e ficam desfocados (1,4 px, 80%). */
  readonly depth: 'front' | 'back'
  /** Onde fica em cada tamanho; `null` = não aparece nesse tamanho. */
  readonly place: { readonly phone: RectPlace | null; readonly tablet: OrbitPlace | null; readonly laptop: OrbitPlace | null; readonly desktop: OrbitPlace | null }
}

const on = (orbit: 'inner' | 'outer', deg: number, w: number, h: number): OrbitPlace => ({ orbit, deg, w, h })

/**
 * Os cinco cartões (spec 1.2). A ordem é a de pouso na história: nota, pix, mensagem, agenda, aprovação
 * (`TIMELINE.cards.at`). No celular são quatro, em retângulos explícitos; a agenda só aparece no desktop.
 *
 * Dois tamanhos são os medidos no Chrome com as fontes da marca, não os da tabela da spec: a mensagem tem 216 px (com
 * 208 a frase "Tem horário amanhã à tarde?" quebrava em duas linhas) e, no celular, a aprovação tem 134 px de altura
 * (em 200 px de largura o detalhe ocupa duas linhas), começando em y = 240 para terminar no mesmo lugar (a folga de
 * 8 px do palco a sobe mais 2 px).
 */
export const HERO_CARDS: readonly HeroCard[] = [
  {
    id: 'nota',
    depth: 'back',
    place: { phone: { rect: [20, 60, 64, 86] }, tablet: on('outer', 208, 84, 112), laptop: on('outer', 205, 84, 112), desktop: on('outer', 205, 84, 112) },
  },
  {
    id: 'pix',
    depth: 'back',
    place: { phone: { rect: [286, 70, 92, 58] }, tablet: on('inner', 325, 120, 76), laptop: on('inner', 330, 120, 76), desktop: on('inner', 322, 120, 76) },
  },
  {
    id: 'mensagem',
    depth: 'front',
    place: { phone: { rect: [12, 226, 184, 56] }, tablet: on('outer', 128, 216, 64), laptop: on('outer', 148, 216, 64), desktop: on('outer', 150, 216, 64) },
  },
  {
    id: 'agenda',
    depth: 'front',
    place: { phone: null, tablet: null, laptop: null, desktop: on('inner', 140, 150, 138) },
  },
  {
    id: 'aprovacao',
    depth: 'front',
    place: { phone: { rect: [178, 240, 200, 134] }, tablet: on('outer', 52, 232, 112), laptop: on('outer', 32, 232, 112), desktop: on('outer', 30, 232, 112) },
  },
]

export const heroCard = (id: HeroCardId): HeroCard => {
  const card = HERO_CARDS.find((c) => c.id === id)
  if (!card) throw new Error(`cartão desconhecido: ${id}`)
  return card
}

/** Folga mínima entre um cartão e a borda do palco (px). */
export const CARD_PAD = 8

export interface CardPlacement {
  /** O centro em % da caixa do palco. */
  readonly xPct: number
  readonly yPct: number
  /** O tamanho em px de CSS (não escala). */
  readonly w: number
  readonly h: number
  /** Quanto o cartão anda na rolagem (+16° na própria órbita), em px do palco de referência. Zero no celular. */
  readonly sx: number
  readonly sy: number
  /** De onde o cartão chega na história: 26° atrás na própria órbita, em px a partir do lugar dele. */
  readonly lx: number
  readonly ly: number
}

/** Quantos graus cada cartão anda na órbita quando a página rola (≥ 768 px). */
export const SCRUB_ORBIT_DEG = SCRUB.orbitDeg

/** Na história, cada cartão pousa vindo de tantos graus atrás na própria órbita (spec 1.4). */
export const LAND_BEHIND_DEG = TIMELINE.cards.behindDeg

/** No celular os cartões ficam em retângulos fixos: o pouso segue a elipse que passa pelo centro deles, até este tanto. */
export const LAND_MAX_PX_PHONE = 44

/** Onde um cartão fica num tamanho (centro em %, tamanho em px, deslocamento da rolagem), ou `null` se não aparece. */
export function cardPlacement(card: HeroCard, size: SystemSize): CardPlacement | null {
  const ref = SYSTEM_SIZES[size]
  if (size === 'phone') {
    const place = card.place.phone
    if (!place) return null
    const [x, y, w, h] = place.rect
    // A elipse (na proporção das órbitas do celular) que passa pelo centro do cartão: 26° atrás, no máximo 44 px.
    const system = referenceSystem(size)
    const ratio = system.outer.ry / system.outer.rx
    const dx = x + w / 2 - system.cx
    const dy = (y + h / 2 - system.cy) / ratio
    const radius = Math.hypot(dx, dy)
    const behind = Math.atan2(dy, dx) - (LAND_BEHIND_DEG * Math.PI) / 180
    let lx = system.cx + radius * Math.cos(behind) - (x + w / 2)
    let ly = system.cy + ratio * radius * Math.sin(behind) - (y + h / 2)
    const length = Math.hypot(lx, ly)
    if (length > LAND_MAX_PX_PHONE) {
      lx = (lx / length) * LAND_MAX_PX_PHONE
      ly = (ly / length) * LAND_MAX_PX_PHONE
    }
    return { xPct: round(((x + w / 2) / ref.width) * 100), yPct: round(((y + h / 2) / ref.height) * 100), w, h, sx: 0, sy: 0, lx: round(lx), ly: round(ly) }
  }
  const place = card.place[size]
  if (!place) return null
  const system = referenceSystem(size)
  const at = orbitPoint(system, place.orbit, place.deg)
  const next = orbitPoint(system, place.orbit, place.deg + SCRUB_ORBIT_DEG)
  const behind = orbitPoint(system, place.orbit, place.deg - LAND_BEHIND_DEG)
  return {
    xPct: round((at.x / ref.width) * 100),
    yPct: round((at.y / ref.height) * 100),
    w: place.w,
    h: place.h,
    sx: round(next.x - at.x),
    sy: round(next.y - at.y),
    lx: round(behind.x - at.x),
    ly: round(behind.y - at.y),
  }
}

export interface Rect {
  readonly x: number
  readonly y: number
  readonly w: number
  readonly h: number
}

/**
 * O retângulo de um cartão em px de CSS numa largura de janela, como o CSS o põe: centro em % da caixa, preso dentro
 * dela com `CARD_PAD` de folga (`left: clamp(8px + w/2, x%, 100% − 8px − w/2)`, o mesmo em `top`). `null` se o cartão
 * não aparece nessa largura.
 */
export function cardRect(card: HeroCard, viewportWidth: number): Rect | null {
  const box = stageBox(viewportWidth)
  const place = cardPlacement(card, box.size)
  if (!place) return null
  const clamp = (center: number, half: number, total: number) => Math.min(Math.max(center, CARD_PAD + half), total - CARD_PAD - half)
  const cx = clamp((place.xPct / 100) * box.width, place.w / 2, box.width)
  const cy = clamp((place.yPct / 100) * box.height, place.h / 2, box.height)
  return { x: cx - place.w / 2, y: cy - place.h / 2, w: place.w, h: place.h }
}

/** O planeta e a luz em px de CSS numa largura de janela (o SVG escala com a caixa). */
export function planetAt(viewportWidth: number): { cx: number; cy: number; r: number; light: { x: number; y: number; r: number } } {
  const box = stageBox(viewportWidth)
  const system = referenceSystem(box.size)
  const s = box.scale
  return { cx: system.cx * s, cy: system.cy * s, r: system.R * s, light: { x: system.light.x * s, y: system.light.y * s, r: system.light.r * s } }
}

/** A menor distância de um retângulo a um ponto (0 se o ponto está dentro). */
export function rectDistance(rect: Rect, x: number, y: number): number {
  const dx = Math.max(rect.x - x, 0, x - (rect.x + rect.w))
  const dy = Math.max(rect.y - y, 0, y - (rect.y + rect.h))
  return Math.hypot(dx, dy)
}

export const rectsOverlap = (a: Rect, b: Rect): boolean => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h
