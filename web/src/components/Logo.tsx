import { APP_NAME } from '../config'
import { LOCKUP, SYMBOL } from './brand/logoPaths'
import type { LockupCut, SymbolCut } from './brand/logoPaths'

/** As cores da marca no claro: a lua e o nome em noite, a luz em urucum. */
const NOITE = '#0B1530'
const URUCUM = '#D9481C'

export interface LogoProps {
  /** `lockup`: o símbolo com o nome desenhado ao lado (o padrão); `symbol`: só a lua com a luz. */
  kind?: 'lockup' | 'symbol'
  /** Em px: a altura da assinatura (`lockup`) ou a largura do símbolo (`symbol`). Padrão: 20. */
  size?: number
  /**
   * `mono` (o padrão): tudo na cor do texto em volta (`currentColor`), como no menu e no cabeçalho. `color`: a lua e o
   * nome em noite e a luz acesa em urucum, só onde a marca é a luz da tela (entrar, criar conta e a abertura do app).
   */
  tone?: 'color' | 'mono'
  /** O nome acessível (padrão: "Luvela"). `null` quando o texto ao lado já diz o nome: o desenho fica escondido. */
  label?: string | null
  className?: string
}

/**
 * O corte certo para o tamanho (brand/logo): a assinatura pequena abaixo de 30 px de altura; o símbolo pequeno até
 * 31 px de largura, o médio de 32 a 63 e o principal de 64 para cima. Os cortes pequenos têm pontas e luz mais grossas.
 */
function logoCut(kind: 'lockup' | 'symbol', size: number): SymbolCut | LockupCut {
  if (kind === 'lockup') return size < 30 ? LOCKUP.small : LOCKUP.master
  if (size < 32) return SYMBOL.small
  if (size < 64) return SYMBOL.medium
  return SYMBOL.master
}

const round = (value: number) => Math.round(value * 100) / 100

/**
 * O logo da Luvela desenhado (os caminhos de brand/logo, copiados em ./brand/logoPaths.ts): sem degradê, sem <title> e
 * sem texto digitado, porque o nome é sempre o desenho. Com `label`, é uma imagem com nome; sem, só decoração.
 */
export function Logo({ kind = 'lockup', size = 20, tone = 'mono', label = APP_NAME, className = '' }: LogoProps) {
  const cut = logoCut(kind, size)
  const [boxWidth, boxHeight] = cut.viewBox
  const width = kind === 'lockup' ? (size * boxWidth) / boxHeight : size
  const height = kind === 'lockup' ? size : (size * boxHeight) / boxWidth
  const body = tone === 'color' ? NOITE : 'currentColor'
  const light = tone === 'color' ? URUCUM : 'currentColor'
  const named = label !== null && label !== ''
  return (
    <svg
      width={round(width)}
      height={round(height)}
      viewBox={`0 0 ${boxWidth} ${boxHeight}`}
      className={`shrink-0 ${className}`.trim()}
      role={named ? 'img' : undefined}
      aria-label={named ? label : undefined}
      aria-hidden={named ? undefined : true}
      focusable="false"
    >
      <path fill={body} d={cut.moon} />
      <path fill={light} d={cut.light} />
      {'name' in cut && <path fill={body} d={cut.name} />}
    </svg>
  )
}
