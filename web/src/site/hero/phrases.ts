/**
 * O que o herói diz (docs/MIRA_SITE.md, seção 4.2). Modelos com marcadores: passe por `fill()` de brand.ts.
 * Frente HERO.
 */
import type { StepId } from './config'

/** O texto do herói (a coluna da esquerda). */
export const HERO_COPY = {
  overline: 'Assistente de IA para pequenas empresas',
  /** O H1 em três pedaços: o do meio ganha o sublinhado pontilhado parado. */
  title: ['A IA que ', 'aprende', ' a sua empresa.'],
  sub: 'Converse por texto ou áudio. {A nome} anota, lembra você na hora certa, lê suas notas fiscais e fica de olho no que importa. Quanto mais você usa, menos precisa explicar.',
  primary: 'Criar conta grátis',
  secondary: 'Ver como funciona',
  trust: ['É uma IA, e diz isso', 'Pede o seu ok antes de algo sensível', 'Segue a LGPD'],
} as const

/** O balão que aparece quando o rosto se forma (digitado a 24 ms por letra). */
export const GREETING = 'Oi! Eu sou {a nome}, uma IA.'

export interface Phrase {
  readonly text: string
  readonly link?: { readonly label: string; readonly href: string }
}

/**
 * Uma frase por toque no rosto, nesta ordem; depois da última, volta à primeira. Na última, "Comece por aqui" é um link
 * para `#comecar` (`link`).
 */
export const PHRASES: readonly Phrase[] = [
  { text: 'Você me conta uma vez, e eu anoto no Cérebro.' },
  { text: 'Quer um lembrete? É só pedir, do seu jeito.' },
  { text: 'Pode mandar áudio. Eu entendo português.' },
  { text: 'Antes de algo sensível, eu peço o seu ok.' },
  { text: 'Quer conversar de verdade?', link: { label: 'Comece por aqui.', href: '#comecar' } },
]

/** O texto inteiro de uma frase (o que a região viva anuncia). */
export const phraseText = (p: Phrase) => (p.link ? `${p.text} ${p.link.label}` : p.text)

/** O nome do botão do rosto. */
export const FACE_BUTTON_LABEL = 'Ouvir outra frase {da nome}'

/** O nome do palco (o `role="img"`). */
export const STAGE_LABEL =
  'Animação: pontos soltos formam uma pequena loja, depois uma rede de pontos conectados e, no fim, o rosto do robô {da nome}.'

/** As formações, na ordem, e a legenda de cada uma (aria-hidden). */
export const STEP_IDS: readonly StepId[] = ['pontos', 'empresa', 'nexo', 'rosto']
export const STEP_CAPTIONS = ['pontos soltos', 'sua empresa', 'tudo conectado', '{nome}'] as const

/**
 * Os controles do palco. "Pausar animação" é um botão de alternar (`aria-pressed`): o nome não muda com o estado
 * (o ícone vira ▶ quando pausado), como pede o padrão de botão de alternar do WAI-ARIA.
 */
export const CONTROL_LABELS = {
  pause: 'Pausar animação',
  replay: 'Ver de novo',
} as const
