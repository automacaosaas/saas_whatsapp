/**
 * Geometria do robô da marca (o rosto em que os pontos do site se transformam). Fonte única para os dois desenhos:
 * o SVG (`RobotFace`) e as partículas do herói do site (o sampler de `web/src/site/particles`). Os dois leem os mesmos
 * números daqui, então o robô de partículas e o robô desenhado batem ponto a ponto: na troca de um pelo outro, nada
 * pula. Spec: docs/MIRA_SITE.md, seção 5.
 *
 * Unidades do viewBox 0 0 120 120, com y para baixo. Nada aqui usa DOM, React ou `Math.random`: roda igual no build
 * (SSR), no navegador e num worker, e o resultado é sempre o mesmo (o HTML do servidor e o do navegador coincidem).
 *
 * Duas variantes, com o mesmo esqueleto (cabeça, olhos, boca e antena nos mesmos lugares):
 * - **pontos** (64 px ou mais: herói, "Por onde começamos?", centro do nexo): a cabeça é um contorno de 48 pontos, os
 *   olhos são o olho do logo como no app (`MiraOrb`: disco com a aurora, anel branco e pupila), a boca é um traço
 *   tinta e a ponta da antena é a luz de status (cor de destaque).
 * - **cheia** (menos de 64 px: botão flutuante, avatar): a cabeça é a superelipse cheia com o degradê do logo, e os
 *   olhos, a boca e a antena viram branco, como o logo.
 */

export interface Point {
  readonly x: number
  readonly y: number
}

export interface Circle extends Point {
  readonly r: number
}

/** Curva quadrática: de `from` a `to`, puxada por `control`. */
export interface Quad {
  readonly from: Point
  readonly control: Point
  readonly to: Point
}

/** Lado do quadro, em unidades. */
export const ROBOT_SIZE = 120
export const ROBOT_VIEWBOX = '0 0 120 120'

/** Abaixo desse tamanho na tela (px), use a variante cheia: os pontos ficam finos demais. */
export const DOTS_MIN_PX = 64

/** Cores do robô. Os tokens do site (`web/src/site/brand.ts`) usam estes mesmos valores. */
export const ROBOT_COLORS = {
  ink: '#0B1530',
  /** A luz de status na ponta da antena ("urucum"). Fica cinza no erro e verde no "feito". */
  accent: '#D9481C',
  done: '#10B981',
  error: '#7A7970',
  white: '#FFFFFF',
  /** O miolo da pupila, como no logo. */
  glint: '#1D4ED8',
  /** O degradê do logo, na diagonal (variante cheia). */
  logo: ['#2563EB', '#14B8A6', '#10B981'],
} as const

/** A aurora dentro de cada olho: o degradê de base da Íris (web/src/components/MiraOrb.tsx), do alto à esquerda. */
export const EYE_GRADIENT: readonly (readonly [offset: number, color: string])[] = [
  [0, '#38BDF8'],
  [0.42, '#2563EB'],
  [0.75, '#14B8A6'],
  [1, '#10B981'],
]

/**
 * O passo dos pontos: o mesmo espaço entre as bordas de dois pontos vizinhos em todo o robô (cabeça, orelhas,
 * antena). É o que faz o robô parecer feito "dos mesmos pontos" do herói.
 */
export const DOT_GAP = 2.49

// ---------- cabeça ----------

/**
 * Cabeça: a superelipse |x/rx|^n + |y/ry|^n = 1 (n = 4, um "quadrado de cantos macios"), centrada em (cx, cy).
 * Ocupa x de 14 a 106 e y de 30 a 110.
 */
export const HEAD = { cx: 60, cy: 70, rx: 46, ry: 40, exponent: 4 } as const

/** Pontos do contorno da cabeça (variante pontos). 48 = múltiplo de 4: há um ponto em cima, embaixo e nos lados. */
export const HEAD_DOT_COUNT = 48
export const HEAD_DOT_R = 1.9
/** Opacidade dos pontos da cabeça (tinta a 90%). */
export const HEAD_DOT_OPACITY = 0.9

/** Um ponto do contorno no ângulo de parâmetro `t` (rad). t = -π/2 é o topo; t crescendo anda no sentido horário. */
export function headPoint(t: number): Point {
  const e = 2 / HEAD.exponent
  const c = Math.cos(t)
  const s = Math.sin(t)
  return {
    x: HEAD.cx + HEAD.rx * Math.sign(c) * Math.abs(c) ** e,
    y: HEAD.cy + HEAD.ry * Math.sign(s) * Math.abs(s) ** e,
  }
}

const round = (value: number, digits = 3) => {
  const f = 10 ** digits
  const r = Math.round(value * f) / f
  return Object.is(r, -0) ? 0 : r
}

const pt = (x: number, y: number): Point => ({ x: round(x), y: round(y) })

/**
 * As 4096 amostras do contorno e o comprimento acumulado, feitas uma vez e divididas pelas chamadas de `headOutline`
 * (os 48 pontos e as 64 amostras do caminho saem das mesmas): menos trabalho quando o módulo carrega.
 */
let samples: { steps: number; raw: Point[]; lengths: number[] } | null = null
function headSamples() {
  if (samples) return samples
  const steps = 4096
  const raw: Point[] = []
  const lengths: number[] = [0]
  for (let i = 0; i <= steps; i += 1) {
    raw.push(headPoint(-Math.PI / 2 + (2 * Math.PI * i) / steps))
    if (i > 0) lengths.push(lengths[i - 1] + Math.hypot(raw[i].x - raw[i - 1].x, raw[i].y - raw[i - 1].y))
  }
  samples = { steps, raw, lengths }
  return samples
}

/**
 * `count` pontos igualmente espaçados pelo comprimento do contorno, começando no topo (12 h) e no sentido horário.
 * Determinístico: a mesma chamada dá sempre os mesmos números (arredondados a 3 casas).
 */
export function headOutline(count: number): Point[] {
  if (!Number.isInteger(count) || count < 3) throw new Error('headOutline: count precisa ser um inteiro a partir de 3')
  const { steps, raw, lengths } = headSamples()
  const total = lengths[steps]
  const out: Point[] = []
  let j = 1
  for (let k = 0; k < count; k += 1) {
    const target = (total * k) / count
    while (j < steps && lengths[j] < target) j += 1
    const span = lengths[j] - lengths[j - 1] || 1
    const f = Math.min(1, Math.max(0, (target - lengths[j - 1]) / span))
    out.push(pt(raw[j - 1].x + (raw[j].x - raw[j - 1].x) * f, raw[j - 1].y + (raw[j].y - raw[j - 1].y) * f))
  }
  return out
}

/** Os 48 pontos da cabeça, do topo no sentido horário (variante pontos e alvo das partículas). */
export const headDots: readonly Point[] = headOutline(HEAD_DOT_COUNT)

/**
 * O contorno da cabeça como caminho SVG fechado e liso (variante cheia e versões em traço): curvas quadráticas que
 * passam pelos pontos médios de 64 amostras do mesmo contorno.
 */
export const HEAD_PATH: string = smoothClosedPath(headOutline(64))

function smoothClosedPath(points: readonly Point[]): string {
  const mid = (a: Point, b: Point) => pt((a.x + b.x) / 2, (a.y + b.y) / 2)
  const n = points.length
  const start = mid(points[n - 1], points[0])
  let d = `M${start.x} ${start.y}`
  for (let i = 0; i < n; i += 1) {
    const p = points[i]
    const m = mid(p, points[(i + 1) % n])
    d += `Q${p.x} ${p.y} ${m.x} ${m.y}`
  }
  return `${d}Z`
}

/** Base da cabeça, no meio: é dali que sai o fio do nexo que percorre a página (docs/MIRA_SITE.md, seção 7.6). */
export const NECK: Point = { x: HEAD.cx, y: HEAD.cy + HEAD.ry }

// ---------- orelhas e antena ----------

const EAR_R = 1.6
const earX = HEAD.cx - HEAD.rx - (HEAD_DOT_R + DOT_GAP + EAR_R)
const earStep = 2 * EAR_R + DOT_GAP

/** Três pontos de cada lado, um passo de ponto para fora da cabeça (x ≈ 8 e 112). */
export const EARS = {
  r: EAR_R,
  opacity: 0.6,
  dots: [-1, 0, 1].flatMap((k) => [pt(earX, HEAD.cy + k * earStep), pt(2 * HEAD.cx - earX, HEAD.cy + k * earStep)]),
} as const

const STEM_R = 1.6
const TIP_R = 3.4
const headTop = HEAD.cy - HEAD.ry
const stem1 = headTop - (HEAD_DOT_R + DOT_GAP + STEM_R)
const stem2 = stem1 - (2 * STEM_R + DOT_GAP)

/** Antena: dois pontos de haste e a luz de status na ponta (a cor de destaque; no herói, a "luz da sua empresa"). */
export const ANTENNA = {
  stem: [pt(HEAD.cx, stem1), pt(HEAD.cx, stem2)] as readonly Point[],
  stemR: STEM_R,
  stemOpacity: 0.75,
  tip: { ...pt(HEAD.cx, stem2 - (STEM_R + DOT_GAP + TIP_R)), r: TIP_R } as Circle,
} as const

// ---------- olhos ----------

/** O centro de cada olho. */
export const EYE_CENTERS = {
  left: { x: 43, y: 66 },
  right: { x: 77, y: 66 },
} as const satisfies Record<string, Point>

/**
 * Cada olho é o olho do logo em miniatura (como o `MiraOrb` do app): o disco com a aurora (`EYE_GRADIENT`), o anel
 * branco e a pupila branca com o miolo azul, deslocada para cima e para a direita como no logo. Medidas relativas ao
 * centro do olho.
 *
 * O olhar: o centro da pupila anda no máximo `pupilTravel` a partir do centro do olho (não do repouso). Assim a
 * pupila nunca encosta no anel: a borda interna do anel fica em ringR - ringWidth/2 = 6,3, e a pupila mais longe
 * chega a 2,5 + 3,2 = 5,7.
 */
export const EYE = {
  discR: 12.5,
  ringR: 7.6,
  ringWidth: 2.6,
  pupilR: 3.2,
  pupilRest: { x: 1.6, y: -1.4 },
  pupilTravel: 2.5,
  glintR: 1,
  /** O miolo azul, relativo ao centro da pupila (para cima e para a esquerda, como no logo). */
  glintOffset: { x: -1.1, y: -1.1 },
} as const

/**
 * Para onde a pupila vai olhando um ponto: a direção do centro do olho até o alvo, com o comprimento crescendo até
 * `travel` quando o alvo está a `reach` unidades ou mais. Sem alvo, o repouso. Mesma conta no SVG e nos testes.
 */
export function pupilOffset(
  eye: Point,
  target: Point | null,
  travel: number = EYE.pupilTravel,
  reach = 140,
  rest: Point = EYE.pupilRest,
): Point {
  if (!target) return rest
  const dx = target.x - eye.x
  const dy = target.y - eye.y
  const dist = Math.hypot(dx, dy)
  if (dist < 1e-6) return { x: 0, y: 0 }
  const length = travel * Math.min(1, dist / reach)
  return { x: round((dx / dist) * length), y: round((dy / dist) * length) }
}

/** Piscar: os olhos achatam até esta escala vertical, em volta do centro de cada olho. */
export const BLINK_SCALE_Y = 0.08

/** "^ ^" (feito) e a piscadela: um arco sobre o centro do olho, relativo a ele. Traço branco sobre o disco. */
export const EYE_ARC: Quad = { from: { x: -6.5, y: 2 }, control: { x: 0, y: -6 }, to: { x: 6.5, y: 2 } }
export const EYE_ARC_WIDTH = 2.8

// ---------- boca ----------

/** Traço da boca (tinta, pontas redondas). */
export const MOUTH_WIDTH = 3

/**
 * As bocas de cada estado (docs/MIRA_SITE.md, seção 5.3). `smile` é a do repouso e a que as partículas desenham.
 * - smile: sorriso; wide: sorriso largo (feito); flat: reta (pensando); frown: leve tristeza (erro);
 * - open: um "o" pequeno (ouvindo); talk: a elipse que abre e fecha enquanto fala (ry entre ryMin e ryMax).
 */
export const MOUTH = {
  smile: { from: { x: 51, y: 90 }, control: { x: 60, y: 97 }, to: { x: 69, y: 90 } },
  wide: { from: { x: 48, y: 88 }, control: { x: 60, y: 100 }, to: { x: 72, y: 88 } },
  flat: { from: { x: 52, y: 92 }, control: { x: 60, y: 92 }, to: { x: 68, y: 92 } },
  frown: { from: { x: 52, y: 94 }, control: { x: 60, y: 88.5 }, to: { x: 68, y: 94 } },
  open: { x: 60, y: 92, r: 3.2 },
  talk: { cx: 60, cy: 92, rx: 7, ryMin: 1, ryMax: 4.5 },
} as const satisfies {
  smile: Quad
  wide: Quad
  flat: Quad
  frown: Quad
  open: Circle
  talk: { cx: number; cy: number; rx: number; ryMin: number; ryMax: number }
}

// ---------- variante cheia (menos de 64 px) ----------

/**
 * Variante cheia: a cabeça (`HEAD_PATH`) pintada com o degradê do logo; os olhos são o anel e a pupila do logo, em
 * branco, sem o disco; a boca é branca; a antena é um traço curto com a luz na ponta. Traços mais grossos, para ler
 * bem a 40–56 px.
 */
export const SOLID = {
  eyeRingR: 8.6,
  eyeRingWidth: 3.6,
  pupilR: 3.9,
  pupilRest: { x: 1.8, y: -1.6 },
  /** Como em `EYE.pupilTravel`: borda interna do anel em 6,8; a pupila mais longe chega a 2,4 + 3,9 = 6,3. */
  pupilTravel: 2.4,
  glintR: 1.2,
  glintOffset: { x: -1.3, y: -1.3 },
  mouthWidth: 4,
  stem: { from: { x: HEAD.cx, y: headTop + 1 }, to: { x: HEAD.cx, y: 17 }, width: 3.6 },
  tip: { x: HEAD.cx, y: 13, r: 5.2 },
  /** Orelhas: retângulos arredondados colados à cabeça, no azul fundo da marca. */
  ears: [
    { x: 7, y: 60, width: 8, height: 20, r: 4 },
    { x: 105, y: 60, width: 8, height: 20, r: 4 },
  ],
  earColor: '#1D4ED8',
} as const

// ---------- amostragem (partículas e testes) ----------

/** O ponto da curva `q` em t ∈ [0, 1]. */
export function quadPoint(q: Quad, t: number): Point {
  const u = 1 - t
  return {
    x: u * u * q.from.x + 2 * u * t * q.control.x + t * t * q.to.x,
    y: u * u * q.from.y + 2 * u * t * q.control.y + t * t * q.to.y,
  }
}

/** Pontos ao longo de `q`, a cada `spacing` unidades (pelo comprimento), incluindo as duas pontas. */
export function sampleQuad(q: Quad, spacing: number): Point[] {
  if (!(spacing > 0)) throw new Error('sampleQuad: spacing precisa ser maior que zero')
  const steps = 512
  const raw: Point[] = []
  const lengths: number[] = [0]
  for (let i = 0; i <= steps; i += 1) {
    raw.push(quadPoint(q, i / steps))
    if (i > 0) lengths.push(lengths[i - 1] + Math.hypot(raw[i].x - raw[i - 1].x, raw[i].y - raw[i - 1].y))
  }
  const total = lengths[steps]
  const count = Math.max(2, Math.round(total / spacing) + 1)
  const out: Point[] = []
  let j = 1
  for (let k = 0; k < count; k += 1) {
    const target = (total * k) / (count - 1)
    while (j < steps && lengths[j] < target) j += 1
    const span = lengths[j] - lengths[j - 1] || 1
    const f = Math.min(1, Math.max(0, (target - lengths[j - 1]) / span))
    out.push(pt(raw[j - 1].x + (raw[j].x - raw[j - 1].x) * f, raw[j - 1].y + (raw[j].y - raw[j - 1].y) * f))
  }
  return out
}

/** Pontos de uma grade hexagonal dentro do disco `c` (preenchimento dos olhos pelas partículas). */
export function discGrid(c: Circle, spacing: number): Point[] {
  if (!(spacing > 0)) throw new Error('discGrid: spacing precisa ser maior que zero')
  const out: Point[] = []
  const rowStep = (spacing * Math.sqrt(3)) / 2
  const rows = Math.floor(c.r / rowStep)
  for (let row = -rows; row <= rows; row += 1) {
    const y = row * rowStep
    const shift = Math.abs(row) % 2 === 1 ? spacing / 2 : 0
    const cols = Math.floor((c.r + spacing) / spacing)
    for (let col = -cols; col <= cols; col += 1) {
      const x = col * spacing + shift
      if (x * x + y * y <= c.r * c.r) out.push(pt(c.x + x, c.y + y))
    }
  }
  return out
}

/** Caminho SVG de uma curva quadrática. */
export function quadPath(q: Quad): string {
  return `M${q.from.x} ${q.from.y}Q${q.control.x} ${q.control.y} ${q.to.x} ${q.to.y}`
}

/** A mesma curva deslocada para (dx, dy): os arcos dos olhos ficam relativos ao centro de cada olho. */
export function offsetQuad(q: Quad, dx: number, dy: number): Quad {
  const move = (p: Point) => ({ x: round(p.x + dx), y: round(p.y + dy) })
  return { from: move(q.from), control: move(q.control), to: move(q.to) }
}

/**
 * Vários pontos de mesmo raio num caminho só (um subcaminho de círculo por ponto). Um `<path>` no lugar de dezenas de
 * `<circle>`: o HTML fica menor e a página tem menos nós (os 48 pontos da cabeça, o cartaz do herói).
 */
export function circlesPath(points: readonly Point[], r: number): string {
  const d = round(2 * r)
  return points.map((p) => `M${round(p.x - r)} ${p.y}a${r} ${r} 0 1 0 ${d} 0a${r} ${r} 0 1 0 ${-d} 0`).join('')
}

/** Folga em volta do robô dentro do palco (fração do menor lado). O SVG e as partículas usam a mesma. */
export const STAGE_PADDING = 0.07

/**
 * Onde o quadro 120 × 120 fica dentro de um palco `width` × `height` (px): centrado, do maior tamanho que cabe com a
 * folga. As partículas convertem unidades em px com isto, e o SVG do robô ocupa exatamente o mesmo quadrado
 * (`left`/`top`/`size`), então a troca de um pelo outro não mexe nenhum ponto.
 */
export function fitToStage(width: number, height: number, padding: number = STAGE_PADDING) {
  const size = Math.max(0, Math.min(width, height) * (1 - 2 * padding))
  const scale = size / ROBOT_SIZE
  return { size, scale, left: (width - size) / 2, top: (height - size) / 2 }
}

// ---------- as partes que os dois desenhos compartilham ----------

/** De que cor cada parte é pintada (e para qual classe de cor as partículas dela vão). */
export type RobotPartColor = 'ink' | 'eye' | 'accent'

export interface RobotPart {
  readonly id: 'head' | 'ears' | 'stem' | 'tip' | 'eye-left' | 'eye-right' | 'mouth'
  /** `dots`: um ponto em cada posição; `disc`: área cheia (as partículas preenchem com `discGrid`); `stroke`: traço. */
  readonly kind: 'dots' | 'disc' | 'stroke'
  readonly color: RobotPartColor
  /** Posições (dots e stroke) ou o centro (disc). */
  readonly points: readonly Point[]
  /** Raio de cada ponto (dots), do disco (disc) ou meia largura do traço (stroke). */
  readonly r: number
  readonly opacity: number
}

/** Espaço entre as amostras da boca para as partículas (unidades). */
export const MOUTH_SAMPLE_SPACING = 1.5

/**
 * O rosto em repouso como uma lista de partes: o `RobotFace` (variante pontos) desenha exatamente isto, e o sampler
 * das partículas usa as mesmas posições como alvo (os discos dos olhos são preenchidos com `discGrid`). A ordem é a do
 * "acordar" no herói: contorno, orelhas, haste, olhos, boca e, por último, a luz da antena.
 */
export const ROBOT_PARTS: readonly RobotPart[] = [
  { id: 'head', kind: 'dots', color: 'ink', points: headDots, r: HEAD_DOT_R, opacity: HEAD_DOT_OPACITY },
  { id: 'ears', kind: 'dots', color: 'ink', points: EARS.dots, r: EARS.r, opacity: EARS.opacity },
  { id: 'stem', kind: 'dots', color: 'ink', points: ANTENNA.stem, r: ANTENNA.stemR, opacity: ANTENNA.stemOpacity },
  { id: 'eye-left', kind: 'disc', color: 'eye', points: [EYE_CENTERS.left], r: EYE.discR, opacity: 1 },
  { id: 'eye-right', kind: 'disc', color: 'eye', points: [EYE_CENTERS.right], r: EYE.discR, opacity: 1 },
  {
    id: 'mouth',
    kind: 'stroke',
    color: 'ink',
    points: sampleQuad(MOUTH.smile, MOUTH_SAMPLE_SPACING),
    r: MOUTH_WIDTH / 2,
    opacity: 1,
  },
  { id: 'tip', kind: 'dots', color: 'accent', points: [ANTENNA.tip], r: ANTENNA.tip.r, opacity: 1 },
]

/** Caixa que contém o robô inteiro (para encaixar no palco do herói com a mesma escala do SVG). */
export const ROBOT_BOUNDS = {
  minX: round(Math.min(...EARS.dots.map((d) => d.x)) - EARS.r),
  maxX: round(Math.max(...EARS.dots.map((d) => d.x)) + EARS.r),
  minY: round(ANTENNA.tip.y - ANTENNA.tip.r),
  maxY: round(HEAD.cy + HEAD.ry + HEAD_DOT_R),
} as const
