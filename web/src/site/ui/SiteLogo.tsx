import { COLORS } from '../brand'
import { LOCKUP, LOCKUP_SMALL, SYMBOL_MEDIUM, SYMBOL_SMALL, WORDMARK } from './brandSvg'
import type { BrandMark } from './brandSvg'

export type SiteLogoVariant = 'lockup' | 'lockup-small' | 'symbol-small' | 'symbol-medium' | 'wordmark'

export interface SiteLogoProps {
  /**
   * Qual desenho de `brand/logo`: `lockup` (30 px ou mais de altura), `lockup-small` (menos de 30: a navegação),
   * `symbol-small` (até 31 px), `symbol-medium` (32 a 63 px) e `wordmark` (só o nome).
   */
  variant: SiteLogoVariant
  /** Uma cor só: o site nunca mostra a marca colorida (a luz quente da tela é outra). */
  tone: 'noite' | 'luar'
  /** A altura em px; a largura sai da proporção do desenho. */
  height: number
  /** Com `label`, é uma imagem com nome (`role="img"`); sem, é decoração (`aria-hidden`). */
  label?: string
  className?: string
}

const MARKS: Record<SiteLogoVariant, BrandMark> = {
  lockup: LOCKUP,
  'lockup-small': LOCKUP_SMALL,
  'symbol-small': SYMBOL_SMALL,
  'symbol-medium': SYMBOL_MEDIUM,
  wordmark: WORDMARK,
}

const round = (value: number) => Math.round(value * 100) / 100

/** O logo no site: sempre o arquivo desenhado (ui/brandSvg.ts), em uma cor. O nome nunca é digitado. */
export function SiteLogo({ variant, tone, height, label, className }: SiteLogoProps) {
  const mark = MARKS[variant]
  const [boxWidth, boxHeight] = mark.box
  const named = label !== undefined && label !== ''
  return (
    <svg
      width={round((height * boxWidth) / boxHeight)}
      height={round(height)}
      viewBox={`0 0 ${boxWidth} ${boxHeight}`}
      fill={tone === 'luar' ? COLORS.luar : COLORS.noite}
      role={named ? 'img' : undefined}
      aria-label={named ? label : undefined}
      aria-hidden={named ? undefined : true}
      focusable="false"
      className={className}
      data-logo={variant}
    >
      {mark.paths.map((d, index) => (
        <path key={index} d={d} />
      ))}
    </svg>
  )
}
