/**
 * A marca no site de apresentação (docs/MIRA_SITE.md, seção 2). O nome do produto vai mudar: todo nome visível no site
 * (texto, título, meta, JSON-LD, aria-label) sai daqui, por `fill()`. Trocar o nome = trocar `BRAND` (e, se o nome
 * novo for masculino, `article` e `pronoun`); o resto do site se ajusta.
 *
 * Também moram aqui os tokens do site: cores, fontes, tamanhos de texto, grade e movimento. O
 * `tailwind.site.config.js` e os componentes leem estes valores. Sem imports: este arquivo roda no build (SSR), no
 * navegador e na configuração do Tailwind.
 */

export type BrandArticle = 'a' | 'o'
export type BrandPronoun = 'ela' | 'ele'

export interface Brand {
  /** O nome, como aparece na tela ("Mira" por enquanto). */
  readonly name: string
  /** O artigo do nome em português: "a Mira", "o Liro". */
  readonly article: BrandArticle
  /** O pronome: "ela" ou "ele". */
  readonly pronoun: BrandPronoun
  /** Frase curta da marca (um modelo: passe por `fill()`). */
  readonly tagline: string
  /** A descrição da página para buscadores e redes (um modelo: passe por `fill()`). */
  readonly description: string
  /** O endereço público do site (canonical, Open Graph). Nulo até o domínio existir. */
  readonly siteUrl: string | null
  readonly links: {
    readonly home: string
    readonly signIn: string
    readonly signUp: string
  }
  /** Política de privacidade e termos: o rodapé só mostra os links quando existirem. */
  readonly legal: {
    readonly privacyUrl: string | null
    readonly termsUrl: string | null
  }
  readonly locale: 'pt-BR'
  /** O ano do "©" do rodapé. */
  readonly year: number
}

export const BRAND: Brand = {
  name: 'Mira',
  article: 'a',
  pronoun: 'ela',
  tagline: 'A IA que aprende a sua empresa.',
  description:
    'Converse por texto ou áudio: {a nome} anota, lembra, lê notas fiscais e fica de olho na sua empresa. Uma IA que pede o seu ok. Comece grátis.',
  siteUrl: null,
  links: { home: '/', signIn: '/entrar', signUp: '/criar-conta' },
  legal: { privacyUrl: null, termsUrl: null },
  locale: 'pt-BR',
  year: 2026,
}

// ---------- o nome dentro das frases ----------

const capitalize = (text: string) => (text ? text[0].toLocaleUpperCase('pt-BR') + text.slice(1) : text)

/**
 * O valor de um marcador (sem as chaves), ou `undefined` se ele não existe. Marcadores:
 * `nome`, `NOME`, `a nome`, `A nome`, `da nome`, `Da nome`, `na nome`, `Na nome`, `à nome`, `À nome`, `pela nome`,
 * `Pela nome`, `com a nome`, `Com a nome`, `ela`, `Ela`, `dela`, `Dela` (docs/MIRA_SITE.md, seção 2.1).
 */
export function brandToken(key: string, brand: Brand = BRAND): string | undefined {
  const feminine = brand.article === 'a'
  const n = brand.name
  const lower: Record<string, string> = {
    nome: n,
    'a nome': `${brand.article} ${n}`,
    'da nome': `${feminine ? 'da' : 'do'} ${n}`,
    'na nome': `${feminine ? 'na' : 'no'} ${n}`,
    'à nome': `${feminine ? 'à' : 'ao'} ${n}`,
    'pela nome': `${feminine ? 'pela' : 'pelo'} ${n}`,
    'com a nome': `com ${brand.article} ${n}`,
    ela: brand.pronoun,
    dela: brand.pronoun === 'ela' ? 'dela' : 'dele',
  }
  if (key === 'NOME') return n.toLocaleUpperCase('pt-BR')
  if (key in lower) return lower[key]
  const first = key[0] ?? ''
  const asLower = first.toLocaleLowerCase('pt-BR') + key.slice(1)
  // A versão com maiúscula ("A nome", "Ela", "Da nome"): só quando a primeira letra muda de verdade.
  if (asLower !== key && asLower in lower) return capitalize(lower[asLower])
  return undefined
}

const TOKEN = /\{([^{}]+)\}/g

/**
 * Troca os marcadores do texto pelo nome com a gramática certa: `fill('Converse com {a nome}.')` → "Converse com a
 * Mira.". Marcador desconhecido é erro (um teste passa por todo o texto do site).
 */
export function fill(text: string, brand: Brand = BRAND): string {
  return text.replace(TOKEN, (match: string, key: string) => {
    const value = brandToken(key, brand)
    if (value === undefined) throw new Error(`fill: marcador desconhecido ${match}`)
    return value
  })
}

/** Os marcadores de um texto (para os testes conferirem o texto do site inteiro). */
export function tokensOf(text: string): string[] {
  return Array.from(text.matchAll(TOKEN), (m) => m[1])
}

// ---------- cores (docs/MIRA_SITE.md, seção 2.2) ----------

/**
 * Cores do site. Contraste WCAG medido no `canvas`: ink 14,6:1; text 11,9:1; muted 5,3:1 (4,9:1 no canvasDeep);
 * lineStrong 3,5:1 (só contorno); blueText 5,4:1; greenText 6,2:1; accentText 5,2:1; accent 3,5:1 (só gráfico e texto
 * grande). `brand.test.ts` confere.
 */
export const COLORS = {
  canvas: '#E8E7E1',
  canvasDeep: '#DEDDD6',
  paper: '#F2F1EC',
  white: '#FFFFFF',
  /** Fundo dentro das molduras do app (o `mira-bg` do app). */
  appBg: '#F5F8FC',
  ink: '#0B1530',
  text: '#26282E',
  muted: '#5E5D56',
  rule: '#CFCEC6',
  dashed: '#C9C8C0',
  lineStrong: '#7A7970',
  blue: '#2563EB',
  blueText: '#1D4ED8',
  sky: '#38BDF8',
  teal: '#14B8A6',
  green: '#10B981',
  greenText: '#065F46',
  /** "Urucum": a luz da antena, a capitular, uma bolinha por formação. No máximo uma vez por tela. */
  accent: '#D9481C',
  accentText: '#A8380F',
} as const

export type ColorToken = keyof typeof COLORS

/** As quatro classes de cor das partículas do herói (docs/MIRA_SITE.md, seção 5.2). As partes somam 1. */
export const PARTICLE_CLASSES = [
  { id: 'ink', color: COLORS.ink, share: 0.72, radius: [1.4, 2.2], alpha: [0.55, 0.95] },
  { id: 'blue', color: COLORS.blue, share: 0.14, radius: [2, 2], alpha: [0.9, 0.9] },
  { id: 'green', color: COLORS.green, share: 0.12, radius: [2, 2], alpha: [0.9, 0.9] },
  { id: 'accent', color: COLORS.accent, share: 0.02, radius: [2.6, 2.6], alpha: [1, 1], min: 2 },
] as const

export type ParticleClass = (typeof PARTICLE_CLASSES)[number]['id']

// ---------- fontes (seção 2.3) ----------

/**
 * As três famílias, todas servidas pelo próprio site (@fontsource, só o subconjunto latin; a CSP não deixa CDN).
 * `preload`: entra como <link rel="preload"> no HTML (o arquivo exato sai do manifesto do build).
 */
export const FONTS = {
  serif: {
    family: 'Newsreader',
    fallback: 'Newsreader Fallback',
    stack: '"Newsreader", "Newsreader Fallback", Georgia, "Times New Roman", serif',
    package: '@fontsource/newsreader',
    version: '5.3.0',
    file: 'newsreader-latin-400-normal.woff2',
    weight: 400,
    display: 'swap',
    preload: true,
  },
  sans: {
    family: 'Plus Jakarta Sans Variable',
    fallback: 'Jakarta Fallback',
    stack: '"Plus Jakarta Sans Variable", "Jakarta Fallback", system-ui, -apple-system, "Segoe UI", sans-serif',
    package: '@fontsource-variable/plus-jakarta-sans',
    version: '5.3.0',
    file: 'plus-jakarta-sans-latin-wght-normal.woff2',
    weight: '200 800',
    display: 'swap',
    preload: true,
  },
  mono: {
    family: 'IBM Plex Mono',
    fallback: null,
    stack: '"IBM Plex Mono", ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace',
    package: '@fontsource/ibm-plex-mono',
    version: '5.3.0',
    file: 'ibm-plex-mono-latin-400-normal.woff2',
    weight: 400,
    /** Sem troca de fonte depois de pintar: se não chegar logo, a página fica com a mono do sistema (CLS zero). */
    display: 'optional',
    preload: false,
  },
} as const

/**
 * Tamanhos de texto em px nas larguras 375, 768 e 1280 (seção 2.3). `fluid` é o `clamp()` que liga os três. Nenhum
 * texto abaixo de 12 px.
 */
export const TYPE = {
  h1: { font: 'serif', size: [40, 60, 84], lineHeight: [1.05, 1.03, 1.02], tracking: '-0.02em', fluid: 'clamp(40px, 5.2vw + 20px, 84px)' },
  h2: { font: 'serif', size: [32, 42, 56], lineHeight: [1.1, 1.08, 1.08], tracking: '-0.015em', fluid: 'clamp(32px, 2.6vw + 22px, 56px)' },
  chapter: { font: 'serif', size: [26, 28, 32], lineHeight: [1.15, 1.15, 1.15] },
  manifesto: { font: 'serif', size: [21, 24, 28], lineHeight: [1.45, 1.42, 1.4] },
  question: { font: 'serif', size: [19, 22, 22], lineHeight: [1.3, 1.3, 1.3] },
  stat: { font: 'serif', size: [48, 56, 72], lineHeight: [1, 1, 1] },
  subSplit: { font: 'serif', size: [17, 17, 20], lineHeight: [1.45, 1.45, 1.4] },
  lead: { font: 'sans', size: [17, 18, 19], lineHeight: [1.55, 1.55, 1.55] },
  body: { font: 'sans', size: [16, 17, 17], lineHeight: [1.6, 1.6, 1.6] },
  ui: { font: 'sans', size: [14, 15, 15], lineHeight: [1.4, 1.4, 1.4], weight: 600 },
  label: { font: 'mono', size: [12, 12, 12], lineHeight: [1.3, 1.3, 1.3], tracking: '0.08em', uppercase: true },
  note: { font: 'mono', size: [13, 13, 13], lineHeight: [1.45, 1.45, 1.45] },
} as const

// ---------- grade, forma e espaço (seção 2.4) ----------

export const LAYOUT = {
  /** Larguras de referência e as quebras do Tailwind (md 768, lg 1024, xl 1280). */
  widths: [375, 768, 1280],
  breakpoints: { md: 768, lg: 1024, xl: 1280, navLinks: 1200 },
  gutter: [16, 32, 40],
  maxContent: 1200,
  columns: [4, 8, 12],
  gap: [16, 24, 24],
  sectionPadding: [72, 96, 128],
  /** O fio do nexo fica a esta distância à esquerda do conteúdo (a partir de 1024 px). */
  fioOffset: 20,
  navTop: [12, 20],
  navHeight: 44,
  scrollMarginTop: 88,
  /** Alvo de toque mínimo. */
  touch: 44,
  radius: { pill: 999, frame: 28, card: 20, tray: 32 },
  spacing: [4, 8, 12, 16, 24, 32, 48, 64, 96, 128],
  shadow: {
    pill: 'inset 0 1px 0 rgba(255,255,255,.7), 0 1px 2px rgba(11,21,48,.06), 0 8px 24px -12px rgba(11,21,48,.18)',
  },
} as const

// ---------- movimento (seção 2.5) ----------

export const MOTION = {
  /** A curva do app (web/src/lib/motion.ts). */
  ease: [0.22, 1, 0.36, 1],
  easeCss: 'cubic-bezier(0.22, 1, 0.36, 1)',
  /** Transformação dos pontos do herói. */
  morph: [0.65, 0, 0.35, 1],
  morphCss: 'cubic-bezier(0.65, 0, 0.35, 1)',
  reveal: { durationMs: 350, distancePx: 8, staggerMs: 60 },
  /** Digitação das cenas: ms por letra, variação (com semente) e a pausa depois de pontuação. */
  typing: { charMs: 32, jitterMs: 12, punctuationMs: 120 },
  /** Digitação do balão do robô. */
  robotCharMs: 24,
} as const
