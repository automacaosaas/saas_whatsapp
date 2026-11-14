import type { CSSProperties, HTMLAttributes, ReactNode } from 'react'
import { Icon } from './Icon'
import type { IconName } from './Icon'
import { cx } from './tokens'

export type PillTone = 'branco' | 'papel' | 'noite' | 'luar' | 'contorno' | 'estado'

export interface PillProps extends Omit<HTMLAttributes<HTMLElement>, 'children'> {
  /** `span` (desenho, o padrão), `a` (com `href`) ou `button` (com `pressed`, se for de ligar e desligar). */
  as?: 'span' | 'a' | 'button'
  /**
   * `branco` (adesivo com sombra), `papel`, `noite` (botão principal no claro), `luar` (botão sobre a noite),
   * `contorno` e `estado` (o estado da vitrine: tracejado, nunca focável, nunca um link).
   */
  tone: PillTone
  /** 32 / 44 / 52 px de altura. Tudo o que é clicável é `md` ou `lg`. */
  size?: 'sm' | 'md' | 'lg'
  /** Um ícone genérico num círculo de 28 px, antes do texto (a pílula-adesivo). */
  icon?: IconName
  /** Giro em graus (os adesivos da seção "Na órbita da sua empresa"). */
  rotate?: number
  /** Só com `as="button"`: vira `aria-pressed` (apertada = fundo noite, texto branco). */
  pressed?: boolean
  /** Só com `as="a"`. */
  href?: string
  children: ReactNode
}

/** A pílula: botão, link, adesivo ou estado (spec v2, 4.5). */
export function Pill({ as = 'span', tone, size = 'md', icon, rotate, pressed, href, className, style, children, ...rest }: PillProps) {
  const classes = cx(
    'lv-pill',
    `lv-pill--${tone}`,
    size !== 'md' && `lv-pill--${size}`,
    icon && 'lv-pill--icon',
    rotate !== undefined && 'lv-rot',
    className,
  )
  const styles = rotate !== undefined ? ({ ...style, '--rot': `${rotate}deg` } as CSSProperties) : style
  const content = (
    <>
      {icon ? (
        <span className="lv-pill__ic" aria-hidden="true">
          <Icon name={icon} size={size === 'sm' ? 14 : 16} />
        </span>
      ) : null}
      {children}
    </>
  )
  // O estado nunca é um controle: mesmo que peçam `a` ou `button`, sai um `span`.
  if (tone === 'estado' || as === 'span') {
    return (
      <span {...rest} className={classes} style={styles}>
        {content}
      </span>
    )
  }
  if (as === 'a') {
    return (
      <a {...rest} href={href} className={classes} style={styles}>
        {content}
      </a>
    )
  }
  return (
    <button {...rest} type="button" aria-pressed={pressed} className={classes} style={styles}>
      {content}
    </button>
  )
}
