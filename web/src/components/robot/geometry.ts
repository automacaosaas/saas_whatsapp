/**
 * Geometria do robô da marca: o rosto da Luvela (brand/persona/README.md), em que os pontos do site se transformam.
 * Fonte única para os dois desenhos: o SVG (`RobotFace`) e as partículas do herói do site (o sampler de
 * `web/src/site/particles`). Os dois leem os mesmos números daqui, então o robô de partículas e o robô desenhado batem
 * ponto a ponto: na troca de um pelo outro, nada pula. Spec: docs/MIRA_SITE.md, seção 5, e os SVGs de brand/persona,
 * que são a referência exata (os caminhos das luas foram copiados de lá, e os testes conferem).
 *
 * Unidades do viewBox 0 0 120 120, com y para baixo. Nada aqui usa DOM, React ou `Math.random`: roda igual no build
 * (SSR), no navegador e num worker, e o resultado é sempre o mesmo (o HTML do servidor e o do navegador coincidem).
 *
 * Duas variantes, com o mesmo esqueleto (cabeça, olhos, boca e antena nos mesmos lugares), em cores chapadas:
 * - **pontos** (64 px ou mais: herói, "Por onde começamos?", centro do nexo): a cabeça é um contorno de 48 pontos, os
 *   olhos são luas cheias noite com o brilho luar, a boca é a lua deitada em noite e a ponta da antena é a luz de
 *   status (urucum).
 * - **cheia** (menos de 64 px: botão flutuante, avatar): a cabeça é a superelipse anil-noite com as orelhas noite; os
 *   olhos (luas cheias luar com a pupila noite) e a boca são luar.
 */

export interface Point {
  readonly x: number
  readonly y: number
}

export interface Circle extends Point {
  readonly r: number
}

/** Lado do quadro, em unidades. */
export const ROBOT_SIZE = 120
export const ROBOT_VIEWBOX = '0 0 120 120'

/** Abaixo desse tamanho na tela (px), use a variante cheia: os pontos ficam finos demais. */
export const DOTS_MIN_PX = 64

/**
 * Cores do robô (brand/tokens/colors.json). `ink`, `accent`, `done` e `error` são também tokens do site
 * (`web/src/site/brand.ts`).
 */
export const ROBOT_COLORS = {
  /** Noite: os pontos, os olhos e a boca da variante pontos; as orelhas e as pupilas da cheia. */
  ink: '#0B1530',
  /** Luar: os olhos e a boca da variante cheia, e o brilho dos olhos na de pontos. */
  luar: '#F6EDD8',
  /** Anil-noite: a cabeça e a haste da variante cheia (e a ponta da antena dela, apagada). */
  anilNoite: '#14215A',
  /** A luz de status na ponta da antena (urucum), a única luz do rosto. Fica cinza no erro e verde no "feito". */
  accent: '#D9481C',
  done: '#10B981',
  error: '#7A7970',
  /** O azul da interface: o arco do "agindo" na variante pontos. */
  blue: '#2563EB',
} as const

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
 * Cada olho da variante pontos é uma lua cheia: o disco noite com o brilho luar, deslocado para cima e para a direita
 * (brand/persona/rosto-pontos.svg). Medidas relativas ao centro do olho.
 *
 * O olhar: o centro do brilho anda no máximo `pupilTravel` a partir do centro do olho (não do repouso, que fica a 3,26
 * dele: o alcance é maior que o repouso, senão seguir o ponteiro puxaria o brilho para dentro). O brilho mais longe
 * chega a 4,677 + 3,9 = 8,58 do centro, bem dentro do disco.
 */
export const EYE = {
  discR: 12.5,
  /** O brilho luar: a "pupila" que o olhar move. */
  pupilR: 3.9,
  pupilRest: { x: 2.4, y: -2.2 },
  pupilTravel: 4.677,
  /** O raio de fora da pálpebra de lua (`EYE_LID`). */
  lidR: 11.5,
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

/**
 * A pálpebra de lua da variante pontos (a piscadinha e o "feito"): a lua de cabeça para baixo, um crescente de raio
 * `EYE.lidR` com o corte embaixo e as pontas redondas, relativo ao centro do olho. No olho esquerdo,
 * `offsetPath(EYE_LID, 43, 66)` é o `eye-left` de brand/persona/rosto-pontos-piscadinha.svg, número a número.
 */
export const EYE_LID =
  'M-11.126 6.232A11.5 11.5 0 1 1 11.126 6.232A1.1 1.1 0 0 1 8.988 6.189A9.2 9.2 0 0 0 -8.988 6.189A1.1 1.1 0 0 1 -11.126 6.232Z'

// ---------- boca ----------

/** Traço da boca reta (pensando) na variante pontos, pontas redondas. */
export const MOUTH_WIDTH = 3

/**
 * As bocas de cada estado (brand/persona/README.md). As luas são caminhos cheios, copiados dos SVGs de brand/persona:
 * - smile: a lua deitada do repouso (o crescente do símbolo, sem a inclinação): raio 11 com a base em y ≈ 95,5, o
 *   corte de raio 9,24 e as pontas de raio 1,3. É a que as partículas desenham (`ROBOT_PARTS`);
 * - wide: a lua deitada maior do "feito" (raio 12,5, base em y ≈ 97);
 * - flat: a reta do "pensando" (o único traço);
 * - frown: a lua de cabeça para baixo do "não deu" (a deitada a 84%, virada);
 * - open: um "o" pequeno (ouvindo); talk: a elipse que abre e fecha enquanto fala (ry entre ryMin e ryMax).
 */
export const MOUTH = {
  smile:
    'M70.991 84.957A11 11 0 0 1 49.009 84.957A1.3 1.3 0 0 1 51.504 84.392A9.24 9.24 0 0 0 68.496 84.392A1.3 1.3 0 0 1 70.991 84.957Z',
  wide: 'M72.487 83.94A12.5 12.5 0 1 1 47.513 83.94A1.3 1.3 0 0 1 50.044 83.586A10.5 10.5 0 0 0 69.956 83.586A1.3 1.3 0 0 1 72.487 83.94Z',
  flat: 'M53 91H67',
  frown:
    'M50.768 96.926A9.24 9.24 0 0 1 69.232 96.926A1.092 1.092 0 0 1 67.137 97.401A7.762 7.762 0 0 0 52.863 97.401A1.092 1.092 0 0 1 50.768 96.926Z',
  open: { x: 60, y: 91, r: 3.2 },
  talk: { cx: 60, cy: 90.5, rx: 7, ryMin: 1, ryMax: 4.5 },
} as const satisfies {
  smile: string
  wide: string
  flat: string
  frown: string
  open: Circle
  talk: { cx: number; cy: number; rx: number; ryMin: number; ryMax: number }
}

// ---------- variante cheia (menos de 64 px) ----------

/**
 * Variante cheia (brand/persona/rosto-cheio.svg): a cabeça (`HEAD_PATH`) em anil-noite, as orelhas em noite, os olhos
 * luas cheias luar com a pupila noite, a boca luar e a antena um traço anil-noite com a luz na ponta. Medidas maiores,
 * para ler bem a 22–56 px.
 */
export const SOLID = {
  eyeDiscR: 10,
  pupilR: 4.4,
  pupilRest: { x: 2.1, y: -1.9 },
  /** Como em `EYE.pupilTravel`: a pupila mais longe chega a 4,677 + 4,4 = 9,08 do centro, dentro do disco de raio 10. */
  pupilTravel: 4.677,
  /** A pálpebra de lua da cheia (raio 9,6), relativa ao centro do olho: o `eye-left` de rosto-cheio-piscadinha.svg. */
  lid: 'M-9.466 4.379A9.6 9.6 0 1 1 9.466 4.379A1.1 1.1 0 0 1 7.331 4.524A7.68 7.68 0 0 0 -7.331 4.524A1.1 1.1 0 0 1 -9.466 4.379Z',
  mouthWidth: 4,
  stem: { from: { x: HEAD.cx, y: headTop + 1 }, to: { x: HEAD.cx, y: 17 }, width: 3.6 },
  tip: { x: HEAD.cx, y: 13, r: 5.2 },
  /** Orelhas: retângulos arredondados colados à cabeça, em noite (`ROBOT_COLORS.ink`). */
  ears: [
    { x: 7, y: 60, width: 8, height: 20, r: 4 },
    { x: 105, y: 60, width: 8, height: 20, r: 4 },
  ],
} as const

// ---------- caminhos (as luas da boca e das pálpebras) ----------

interface PathCommand {
  readonly op: string
  readonly args: readonly number[]
}

/** Quantos números cada comando leva. Só os absolutos que as luas usam. */
const PATH_ARITY: Readonly<Record<string, number>> = { M: 2, L: 2, H: 1, V: 1, A: 7, Z: 0 }

function parsePath(d: string): PathCommand[] {
  const tokens = d.match(/[A-Za-z]|-?(?:\d+\.?\d*|\.\d+)/g) ?? []
  const out: PathCommand[] = []
  let i = 0
  while (i < tokens.length) {
    const op = tokens[i]
    const arity = PATH_ARITY[op]
    if (arity === undefined) throw new Error(`caminho: só M, L, H, V, A e Z absolutos (veio "${op}")`)
    const args = tokens.slice(i + 1, i + 1 + arity).map(Number)
    if (args.length !== arity || args.some((v) => !Number.isFinite(v))) throw new Error(`caminho: "${op}" pede ${arity} números`)
    out.push({ op, args })
    i += 1 + arity
  }
  return out
}

/**
 * O caminho `d` deslocado de (dx, dy), escrito como nos SVGs de brand/persona (até 3 casas): as pálpebras, relativas
 * ao centro do olho, vão para cada olho.
 */
export function offsetPath(d: string, dx: number, dy: number): string {
  return parsePath(d)
    .map(({ op, args }) => {
      const moved = args.map((v, k) => {
        if (op === 'H') return v + dx
        if (op === 'V') return v + dy
        // No arco, só o ponto final (os dois últimos números) anda; raios, giro e flags ficam.
        const at = op === 'A' ? k - 5 : k
        if (at < 0) return v
        return v + (at % 2 === 0 ? dx : dy)
      })
      return op + moved.map((v) => String(round(v))).join(' ')
    })
    .join('')
}

/** Os pontos do arco de círculo de `from` a `to` (as flags do SVG), sem o primeiro e com o último, a cada `step`. */
function arcPoints(from: Point, to: Point, r: number, large: boolean, sweep: boolean, step: number): Point[] {
  // A conversão do SVG (SVG 1.1, anexo F.6.5) para um círculo sem giro.
  const hx = (from.x - to.x) / 2
  const hy = (from.y - to.y) / 2
  const h2 = hx * hx + hy * hy
  if (h2 === 0) return []
  // Raio pequeno demais para ligar os dois pontos: o SVG aumenta até caber.
  const radius = Math.max(r, Math.sqrt(h2))
  const k = (large !== sweep ? 1 : -1) * Math.sqrt(Math.max(0, (radius * radius - h2) / h2))
  const cx = k * hy + (from.x + to.x) / 2
  const cy = -k * hx + (from.y + to.y) / 2
  const start = Math.atan2(from.y - cy, from.x - cx)
  let delta = Math.atan2(to.y - cy, to.x - cx) - start
  if (sweep && delta < 0) delta += 2 * Math.PI
  if (!sweep && delta > 0) delta -= 2 * Math.PI
  const n = Math.max(1, Math.ceil((Math.abs(delta) * radius) / step))
  const out: Point[] = []
  for (let i = 1; i < n; i += 1) {
    const a = start + (delta * i) / n
    out.push({ x: cx + radius * Math.cos(a), y: cy + radius * Math.sin(a) })
  }
  out.push(to)
  return out
}

/**
 * O contorno de um caminho fechado de um subcaminho só (as luas de `MOUTH` e as pálpebras) como polígono, com os arcos
 * em pontos a cada `step` unidades no máximo. Para saber o que fica dentro da lua: as partículas da boca e os testes.
 */
export function pathPolygon(d: string, step = 0.2): Point[] {
  if (!(step > 0)) throw new Error('pathPolygon: step precisa ser maior que zero')
  const out: Point[] = []
  let at: Point = { x: 0, y: 0 }
  for (const { op, args } of parsePath(d)) {
    switch (op) {
      case 'M':
        if (out.length > 0) throw new Error('pathPolygon: um subcaminho só')
        at = { x: args[0], y: args[1] }
        out.push(at)
        break
      case 'L':
        at = { x: args[0], y: args[1] }
        out.push(at)
        break
      case 'H':
        at = { x: args[0], y: at.y }
        out.push(at)
        break
      case 'V':
        at = { x: at.x, y: args[0] }
        out.push(at)
        break
      case 'A': {
        if (args[0] !== args[1] || args[2] !== 0) throw new Error('pathPolygon: só arcos de círculo, sem giro')
        const to = { x: args[5], y: args[6] }
        out.push(...arcPoints(at, to, args[0], args[3] === 1, args[4] === 1, step))
        at = to
        break
      }
    }
  }
  return out
}

/** Se `p` cai dentro do polígono (regra par ou ímpar). */
export function insidePolygon(p: Point, polygon: readonly Point[]): boolean {
  let inside = false
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i, i += 1) {
    const a = polygon[i]
    const b = polygon[j]
    if (a.y > p.y !== b.y > p.y && p.x < ((b.x - a.x) * (p.y - a.y)) / (b.y - a.y) + a.x) inside = !inside
  }
  return inside
}

/**
 * Pontos de uma grade hexagonal dentro do caminho fechado `d` (o preenchimento da boca pelas partículas), como
 * `discGrid` faz no disco: fileiras a partir do pé da forma e colunas espelhadas em volta de x = `axis`, então a lua
 * deitada sai simétrica. Só pontos de dentro da lua de verdade, sem os chifres que os círculos dela teriam.
 */
export function pathGrid(d: string, spacing: number, axis: number = HEAD.cx): Point[] {
  if (!(spacing > 0)) throw new Error('pathGrid: spacing precisa ser maior que zero')
  const polygon = pathPolygon(d)
  const xs = polygon.map((p) => p.x)
  const ys = polygon.map((p) => p.y)
  // A caixa em 2 casas: a grade não depende do último bit do seno e do cosseno (servidor e navegador dão o mesmo).
  const top = round(Math.min(...ys), 2)
  const bottom = round(Math.max(...ys), 2)
  const reach = round(Math.max(axis - Math.min(...xs), Math.max(...xs) - axis), 2)
  const rowStep = (spacing * Math.sqrt(3)) / 2
  const out: Point[] = []
  for (let row = 0; bottom - rowStep * (row + 0.5) >= top; row += 1) {
    const y = bottom - rowStep * (row + 0.5)
    const shift = row % 2 === 1 ? spacing / 2 : 0
    const cols = Math.ceil(reach / spacing) + 1
    for (let col = -cols; col <= cols; col += 1) {
      const p = pt(axis + col * spacing + shift, y)
      if (insidePolygon(p, polygon)) out.push(p)
    }
  }
  return out
}

// ---------- amostragem (partículas e testes) ----------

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
export type RobotPartColor = 'ink' | 'accent'

export interface RobotPart {
  readonly id: 'head' | 'ears' | 'stem' | 'tip' | 'eye-left' | 'eye-right' | 'mouth'
  /**
   * `dots`: um ponto em cada posição; `disc`: área cheia (as partículas preenchem com `discGrid`), menos o furo `hole`;
   * `moon`: a lua deitada da boca, cheia (`points` é a grade de `pathGrid(MOUTH.smile)`; outra grade sai da mesma conta).
   */
  readonly kind: 'dots' | 'disc' | 'moon'
  readonly color: RobotPartColor
  /** Posições (dots e moon) ou o centro (disc). */
  readonly points: readonly Point[]
  /** Raio de cada ponto (dots e moon) ou do disco (disc). */
  readonly r: number
  readonly opacity: number
  /** O furo do disco: o brilho luar do olho em repouso (centro + `EYE.pupilRest`, raio `EYE.pupilR`). */
  readonly hole?: Circle
}

/** Espaço entre os pontos da grade da boca nas partículas (unidades). */
export const MOUTH_SAMPLE_SPACING = 1.5
/** Raio de cada ponto da boca nas partículas: 42% do passo da grade, como os pontos dos olhos no herói. */
export const MOUTH_DOT_R = round(0.42 * MOUTH_SAMPLE_SPACING)

function eyePart(id: 'eye-left' | 'eye-right', c: Point): RobotPart {
  const hole = { ...pt(c.x + EYE.pupilRest.x, c.y + EYE.pupilRest.y), r: EYE.pupilR }
  return { id, kind: 'disc', color: 'ink', points: [c], r: EYE.discR, opacity: 1, hole }
}

/**
 * O rosto em repouso como uma lista de partes: o `RobotFace` (variante pontos) desenha exatamente isto, e o sampler
 * das partículas usa as mesmas posições como alvo (os discos dos olhos preenchidos com `discGrid`, sem o brilho; a
 * boca, a grade dentro da lua). A ordem é a do "acordar" no herói: contorno, orelhas, haste, olhos, boca e, por último,
 * a luz da antena.
 */
export const ROBOT_PARTS: readonly RobotPart[] = [
  { id: 'head', kind: 'dots', color: 'ink', points: headDots, r: HEAD_DOT_R, opacity: HEAD_DOT_OPACITY },
  { id: 'ears', kind: 'dots', color: 'ink', points: EARS.dots, r: EARS.r, opacity: EARS.opacity },
  { id: 'stem', kind: 'dots', color: 'ink', points: ANTENNA.stem, r: ANTENNA.stemR, opacity: ANTENNA.stemOpacity },
  eyePart('eye-left', EYE_CENTERS.left),
  eyePart('eye-right', EYE_CENTERS.right),
  {
    id: 'mouth',
    kind: 'moon',
    color: 'ink',
    points: pathGrid(MOUTH.smile, MOUTH_SAMPLE_SPACING),
    r: MOUTH_DOT_R,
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
