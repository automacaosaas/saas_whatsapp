/**
 * A marca no site de apresentação (v2: "Sua empresa em órbita. A Luvela no centro."). O nome visível no site sai
 * daqui, por `fill()`; o logo é sempre o arquivo desenhado de `brand/logo` (ui/SiteLogo.tsx), nunca o nome digitado.
 *
 * Também moram aqui os tokens do site: cores, fontes, tamanhos de texto, grade, raios, sombras e movimento. O
 * `tailwind.site.config.js`, o `site.css` (as mesmas cores em variáveis CSS) e os componentes leem estes valores.
 * Sem imports: este arquivo roda no build (SSR), no navegador, no `vite.config.ts` e na configuração do Tailwind.
 */

// ---------- os dois builds ----------

/**
 * `app`: o site em "/" do app, com "Entrar" e "Criar conta grátis". `vitrine`: a página pública em luvela.com.br antes
 * de o app abrir (`npm run build:vitrine`): sem links de conta, sem guardar nada, o botão vira "Abre em breve".
 */
export type SiteMode = 'app' | 'vitrine'

/**
 * O `vite.config.ts` e o servidor da pré-renderização trocam `__SITE_MODE__` pelo modo do build (`vite build --mode
 * vitrine` → "vitrine"). Onde ninguém troca (Vitest, a configuração do Tailwind, o próprio `vite.config.ts`), vale
 * "app". Como a troca é por texto, o empacotador joga fora o ramo do outro modo (nada de `/criar-conta` no JS da
 * vitrine). Todo componente que muda com o modo aceita `mode` e usa `SITE_MODE` como padrão: os testes renderizam os
 * dois.
 */
declare const __SITE_MODE__: string | undefined
export const SITE_MODE: SiteMode = typeof __SITE_MODE__ !== 'undefined' && __SITE_MODE__ === 'vitrine' ? 'vitrine' : 'app'

/** O endereço público da vitrine (canonical, Open Graph, sitemap e robots do `build:vitrine`). */
export const VITRINE_URL = 'https://luvela.com.br/'

// ---------- a marca ----------

export type BrandArticle = 'a' | 'o'
export type BrandPronoun = 'ela' | 'ele'

export interface Brand {
  /** O nome, como aparece no texto corrido ("Luvela"). */
  readonly name: string
  /** O artigo do nome em português: "a Luvela". */
  readonly article: BrandArticle
  /** O pronome: "ela" ou "ele". */
  readonly pronoun: BrandPronoun
  /** Frase curta da marca (um modelo: passe por `fill()`). */
  readonly tagline: string
  /** A descrição da página para buscadores e redes (um modelo: passe por `fill()`). */
  readonly description: string
  /** O endereço público do site (canonical, Open Graph). Nulo no build do app até o domínio do app existir. */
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

/** A descrição sem a chamada final (a vitrine ainda não tem cadastro). */
export const DESCRIPTION_BASE =
  '{A nome} atende seus clientes, organiza a agenda, cobra no Pix e te avisa do que importa. Uma IA que pede o seu ok.'

export const BRAND: Brand = {
  name: 'Luvela',
  article: 'a',
  pronoun: 'ela',
  tagline: 'A IA que aprende a sua empresa.',
  description: `${DESCRIPTION_BASE} Comece grátis.`,
  siteUrl: null,
  links: { home: '/', signIn: '/entrar', signUp: '/criar-conta' },
  legal: { privacyUrl: null, termsUrl: null },
  locale: 'pt-BR',
  year: 2026,
}

/** A marca como o build `vitrine` a publica: o endereço público e a descrição sem "Comece grátis.". */
export function brandFor(mode: SiteMode, brand: Brand = BRAND): Brand {
  return mode === 'vitrine' ? { ...brand, siteUrl: VITRINE_URL, description: DESCRIPTION_BASE } : brand
}

// ---------- o nome dentro das frases ----------

const capitalize = (text: string) => (text ? text[0].toLocaleUpperCase('pt-BR') + text.slice(1) : text)

/**
 * O valor de um marcador (sem as chaves), ou `undefined` se ele não existe. Marcadores:
 * `nome`, `NOME`, `a nome`, `A nome`, `da nome`, `Da nome`, `na nome`, `Na nome`, `à nome`, `À nome`, `pela nome`,
 * `Pela nome`, `com a nome`, `Com a nome`, `ela`, `Ela`, `dela`, `Dela`.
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
 * Luvela.". Marcador desconhecido é erro.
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

// ---------- cores (spec v2, seção 4.1) ----------

/**
 * As cores do site, com os nomes da marca (brand/tokens/colors.json). No Tailwind do site viram `bg-noite`,
 * `text-escuro-apagado`, `border-linha-forte`…; no CSS, `var(--noite)`, `var(--escuro-apagado)`…
 * Os pares de texto e fundo permitidos (e o contraste de cada um) estão em `CONTRAST_PAIRS`; `brand.test.ts` confere.
 */
export const COLORS = {
  /** Céu do herói, painel da Confiança, envelope, moldura do celular, cartão do Pix, botões e títulos no claro. */
  noite: '#0B1530',
  /** Balão de quem envia, azulejos de ícone, degradês dos objetos noite. */
  anilNoite: '#14215A',
  /** O lado da noite do planeta, o avesso da aba do envelope, o azulejo do robô. */
  anil: '#1B2B6E',
  /** A pílula de estado sobre o herói. */
  escuroSuperficie: '#131D40',
  /** H1 linha 1, o crescente, os pontos das órbitas, o botão do herói, o cartão-crachá, a aura. */
  luar: '#F6EDD8',
  /** O segundo tom sobre a noite. */
  escuroApagado: '#AEB3C7',
  /** Contorno de controles sobre a noite. */
  escuroLinhaForte: '#7380AE',
  /** Foco sobre a noite. */
  escuroLink: '#9DB8FF',
  /** A luz no escuro: só a do planeta. */
  chama: '#F5A23A',
  /** A luz no claro: a lua do Cérebro e a antena do robô. */
  urucum: '#D9481C',
  /** O fundo da página, as pílulas, o cartão do envelope. */
  papel: '#F2F1EC',
  /** Azulejos e bandejas sobre o papel. */
  canvas: '#E8E7E1',
  /** O rodapé. */
  canvasFundo: '#DEDDD6',
  /** Objetos físicos, linhas do FAQ, cartões dos planos, balões recebidos. */
  branco: '#FFFFFF',
  /** O fundo da tela do app da Luvela. */
  fundoApp: '#F5F8FC',
  /** Texto corrido no claro. */
  texto: '#26282E',
  /** O segundo tom no claro, texto secundário, rótulos mono, horários. */
  apagado: '#5E5D56',
  /** Contorno de controles no claro, os pontos de "digitando". */
  linhaForte: '#7A7970',
  /** Fios e pontos de decoração (nunca texto). */
  linha: '#CFCEC6',
  tracejado: '#C9C8C0',
  /** Foco no claro, "Desfazer". */
  azulTexto: '#1D4ED8',
  /** O check dos recibos, "Lida". */
  verdeTexto: '#047857',
  // Derivadas, só do site (spec 4.1): a borda do papel, a borda dos objetos noite e a moldura grafite do celular.
  bordaPapel: '#D9D7CF',
  bordaNoite: '#050A18',
  grafite: '#2A2D36',
} as const

export type ColorToken = keyof typeof COLORS

/** O papel a 94% por cima da noite: a cor que as pílulas da navegação têm sobre o herói (contraste do texto nelas). */
export const NAV_OVER_HERO = '#E4E4E1'

/**
 * Os pares de texto (ou gráfico) e fundo que o site usa, com o contraste da spec (4.1). `min` é o piso WCAG do par:
 * 4,5 para texto, 3 para texto grande e gráficos. Fora desta lista, não use (por exemplo: `#6B7079` no papel dá 4,40;
 * chama em fundo claro; urucum em texto pequeno; baixar o contraste com opacidade).
 */
export const CONTRAST_PAIRS: readonly { readonly fg: string; readonly bg: string; readonly ratio: number; readonly min: 4.5 | 3; readonly use: string }[] = [
  { fg: COLORS.luar, bg: COLORS.noite, ratio: 15.48, min: 4.5, use: 'H1 linha 1, frase da Confiança linha 1, texto do cartão do Pix' },
  { fg: COLORS.escuroApagado, bg: COLORS.noite, ratio: 8.65, min: 4.5, use: 'H1 linha 2, frase linha 2, rótulos sobre a noite' },
  { fg: COLORS.luar, bg: COLORS.escuroSuperficie, ratio: 14.11, min: 4.5, use: 'a pílula "Abre em breve"' },
  { fg: COLORS.noite, bg: COLORS.luar, ratio: 15.48, min: 4.5, use: 'o botão do herói, o cartão-crachá' },
  { fg: COLORS.apagado, bg: COLORS.luar, ratio: 5.67, min: 4.5, use: 'texto secundário do cartão-crachá' },
  { fg: COLORS.luar, bg: COLORS.anilNoite, ratio: 12.92, min: 4.5, use: 'balão de quem envia' },
  { fg: COLORS.escuroApagado, bg: COLORS.anilNoite, ratio: 7.22, min: 4.5, use: 'horário no balão de quem envia' },
  { fg: COLORS.luar, bg: COLORS.anil, ratio: 11.14, min: 4.5, use: 'ícones nos azulejos anil' },
  { fg: COLORS.noite, bg: COLORS.papel, ratio: 15.95, min: 4.5, use: 'H2 linha 1, títulos' },
  { fg: COLORS.texto, bg: COLORS.papel, ratio: 13.03, min: 4.5, use: 'texto corrido' },
  { fg: COLORS.apagado, bg: COLORS.papel, ratio: 5.85, min: 4.5, use: 'H2 linha 2, subtítulos, rótulos mono, legendas' },
  { fg: COLORS.noite, bg: NAV_OVER_HERO, ratio: 14.16, min: 4.5, use: 'as pílulas da navegação sobre o herói' },
  { fg: COLORS.noite, bg: COLORS.canvas, ratio: 14.56, min: 4.5, use: 'texto nos azulejos, a pílula de estado no claro' },
  { fg: COLORS.apagado, bg: COLORS.canvas, ratio: 5.34, min: 4.5, use: 'texto secundário nos azulejos, os dias nas conversas' },
  { fg: COLORS.texto, bg: '#FAF8F2', ratio: 13.87, min: 4.5, use: 'as linhas da nota impressa (o pé do papel)' },
  { fg: COLORS.apagado, bg: '#FAF8F2', ratio: 6.23, min: 4.5, use: 'os rótulos da nota lida' },
  { fg: COLORS.noite, bg: COLORS.branco, ratio: 18.04, min: 4.5, use: 'cartões, pílulas, balões, preços' },
  { fg: COLORS.texto, bg: COLORS.branco, ratio: 14.73, min: 4.5, use: 'texto dos cartões' },
  { fg: COLORS.apagado, bg: COLORS.branco, ratio: 6.61, min: 4.5, use: 'detalhes, horários, dicas dos campos' },
  { fg: COLORS.branco, bg: COLORS.noite, ratio: 18.04, min: 4.5, use: 'texto do botão principal, a pílula apertada' },
  { fg: COLORS.verdeTexto, bg: COLORS.branco, ratio: 5.48, min: 4.5, use: 'o check do recibo e "Lida"' },
  { fg: COLORS.azulTexto, bg: COLORS.branco, ratio: 6.7, min: 4.5, use: '"Desfazer"' },
  { fg: COLORS.noite, bg: COLORS.fundoApp, ratio: 16.93, min: 4.5, use: 'texto da tela do app' },
  { fg: COLORS.apagado, bg: COLORS.fundoApp, ratio: 6.21, min: 4.5, use: 'texto secundário da tela do app' },
  { fg: COLORS.apagado, bg: COLORS.canvasFundo, ratio: 4.85, min: 4.5, use: 'a linha legal do rodapé' },
  { fg: COLORS.noite, bg: COLORS.canvasFundo, ratio: 13.25, min: 4.5, use: 'os links do rodapé' },
  // Gráficos (luzes, contornos, anéis de foco): piso 3.
  { fg: COLORS.chama, bg: COLORS.noite, ratio: 8.69, min: 3, use: 'a luz do planeta' },
  { fg: COLORS.urucum, bg: COLORS.papel, ratio: 3.79, min: 3, use: 'a luz no claro' },
  { fg: COLORS.urucum, bg: COLORS.branco, ratio: 4.29, min: 3, use: 'a luz sobre o branco' },
  { fg: COLORS.linhaForte, bg: COLORS.papel, ratio: 3.87, min: 3, use: 'contorno de controle no papel' },
  { fg: COLORS.linhaForte, bg: COLORS.branco, ratio: 4.38, min: 3, use: 'contorno de controle no branco' },
  { fg: COLORS.escuroLinhaForte, bg: COLORS.noite, ratio: 4.66, min: 3, use: 'contorno de controle na noite' },
  { fg: COLORS.escuroLink, bg: COLORS.noite, ratio: 9.22, min: 3, use: 'foco na noite' },
  { fg: COLORS.azulTexto, bg: COLORS.papel, ratio: 5.93, min: 3, use: 'foco no papel' },
]

/**
 * As classes de cor das partículas do herói (spec 1.7): `luar` 88%, `apagado` 12% (estrelas fracas) e exatamente uma
 * `chama` (a luz). `share` é a parte das partículas comuns; `count` fixa a quantidade.
 */
export const PARTICLE_CLASSES = [
  { id: 'luar', color: COLORS.luar, share: 0.88, radius: [0.9, 1.6], alpha: [0.35, 0.9] },
  { id: 'apagado', color: COLORS.escuroApagado, share: 0.12, radius: [0.9, 1.6], alpha: [0.35, 0.9] },
  { id: 'chama', color: COLORS.chama, share: 0, count: 1, radius: [2.6, 2.6], alpha: [1, 1] },
] as const

export type ParticleClass = (typeof PARTICLE_CLASSES)[number]['id']

// ---------- fontes ----------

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
 * Tamanhos de texto em px nas larguras 390, 768 e 1280 ou mais (spec 4.2). Nenhum texto abaixo de 12 px, nem dentro
 * dos objetos e dos celulares. As classes de site.css (`t-h1`, `t-h2`, `t-statement`, `t-sub`, `t-label`…) aplicam.
 */
export const TYPE = {
  h1: { font: 'serif', size: ['clamp(32px, 9.4vw, 36px)', 56, 72], lineHeight: [1.06, 1.04, 1.04], tracking: '-0.02em' },
  h2: { font: 'serif', size: ['clamp(28px, 7.6vw, 32px)', 40, 52], lineHeight: [1.1, 1.08, 1.06], tracking: '-0.015em' },
  statement: { font: 'serif', size: [30, 44, 60], lineHeight: [1.16, 1.12, 1.1], tracking: '-0.015em' },
  title: { font: 'serif', size: [22, 22, 24], lineHeight: [1.2, 1.2, 1.2] },
  price: { font: 'serif', size: [48, 56, 56], lineHeight: [1, 1, 1] },
  sub: { font: 'sans', size: [17, 18, 19], lineHeight: [1.5, 1.5, 1.5] },
  body: { font: 'sans', size: [16, 16, 17], lineHeight: [1.6, 1.6, 1.6] },
  ui: { font: 'sans', size: [14, 15, 15], lineHeight: [1.4, 1.4, 1.4], weight: 600 },
  label: { font: 'mono', size: [12, 12, 12], lineHeight: [1.3, 1.3, 1.3], tracking: '0.08em', uppercase: true },
} as const

/** O menor texto permitido no site (px). */
export const MIN_TEXT_PX = 12

// ---------- grade, forma e espaço (spec 2 e 4.3) ----------

export const LAYOUT = {
  /** Larguras de referência e as quebras do Tailwind (md 768, lg 1024, xl 1280). */
  widths: [390, 768, 1440],
  breakpoints: { md: 768, lg: 1024, xl: 1280, navLinks: 1200 },
  gutter: [16, 32, 40],
  maxContent: 1200,
  sectionPadding: [88, 112, 152],
  /** Do cabeçalho da seção ao conteúdo. */
  headerGap: 48,
  /** A navegação é fixa: as âncoras e o foco param abaixo dela. */
  scrollMarginTop: 88,
  /** Alvo de toque mínimo. */
  touch: 44,
  spacing: [4, 8, 12, 16, 24, 32, 48, 64, 96, 128, 152],
} as const

/** Raios em px (spec 4.3). O celular: 0,18 × a largura por fora, 0,13 × na tela. */
export const RADII = {
  pill: 999,
  objectSm: 16,
  objectMd: 20,
  objectLg: 28,
  tile: 28,
  sheet: 40,
  sheetPhone: 28,
  panel: 36,
  panelPhone: 28,
  faq: 18,
  envelope: 14,
  phoneOuter: 0.18,
  phoneScreen: 0.13,
} as const

/**
 * Sombras e material (spec 4.4). Numa `box-shadow`, a ordem é: fio (`hairline`), borda (`edge`, a espessura do
 * objeto) e por último a sombra. As mesmas listas estão em site.css como `--sombra-1`…, `--borda-papel-1`…
 */
export const SHADOWS = {
  /** Em repouso: pílulas, objetos nos azulejos, linhas do FAQ. */
  s1: '0 1px 1px rgba(11,21,48,.08), 0 6px 14px -6px rgba(11,21,48,.16)',
  /** Flutuando: cartões dos planos, cartão do Cérebro, cartões dentro dos celulares. */
  s2: '0 2px 3px rgba(11,21,48,.08), 0 18px 36px -14px rgba(11,21,48,.28)',
  /** Aparelhos e o cartão do envelope. */
  s3: '0 30px 60px -16px rgba(11,21,48,.42), 0 10px 22px -10px rgba(11,21,48,.30)',
  /** Tudo o que flutua sobre a noite (cartões do herói e da Confiança). */
  noite: '0 2px 4px rgba(2,6,20,.5), 0 20px 40px -14px rgba(2,6,20,.7)',
} as const

export const EDGES = {
  papel1: '0 1px 0 #D9D7CF',
  papel2: '0 1px 0 #D9D7CF, 0 2px 0 #CFCEC6',
  noite: '0 1px 0 #1B2B6E, 0 2px 0 #050A18',
} as const

export const HAIRLINES = {
  claro: 'inset 0 0 0 1px rgba(11,21,48,.06)',
  noite: 'inset 0 0 0 1px rgba(246,237,216,.08)',
} as const

// ---------- movimento (spec 4.3) ----------

export const MOTION = {
  /** `--ease-ui`: a curva do app. */
  ease: [0.22, 1, 0.36, 1],
  easeCss: 'cubic-bezier(.22,1,.36,1)',
  /** `--ease-morph`: a transformação dos pontos do herói. */
  morph: [0.65, 0, 0.35, 1],
  morphCss: 'cubic-bezier(.65,0,.35,1)',
  /** `--ease-pop`: o que estala (cartões, pílulas, pontos da lua). */
  pop: [0.2, 1.35, 0.35, 1],
  popCss: 'cubic-bezier(.2,1.35,.35,1)',
  /** Só `transform` e `opacity` animam (e `grid-template-rows` nas mensagens). Durações entre 150 e 420 ms. */
  durations: { min: 150, max: 420 },
  reveal: { durationMs: 350, distancePx: 8, staggerMs: 60 },
  /** Os rótulos mono (`data-decode`) se resolvem de 0s e 1s em tanto tempo (spec 4.7). */
  decodeMs: { label: 350, fact: 600, tell: 900 },
  /** O ritmo de fala do robô, ms por letra: o robô do app (components/robot/look.ts) confere este número num teste. */
  robotCharMs: 24,
} as const
