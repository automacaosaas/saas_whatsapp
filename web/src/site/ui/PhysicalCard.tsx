import type { CSSProperties, HTMLAttributes, ReactNode } from 'react'
import { cx } from './tokens'

export type CardMaterial = 'branco' | 'papel' | 'luar' | 'noite'

export interface PhysicalCardProps extends Omit<HTMLAttributes<HTMLElement>, 'children'> {
  as?: 'div' | 'article' | 'li' | 'span'
  /** Do que o cartão é feito: `branco`, `papel`, `luar` (o crachá) ou `noite` (degradê anil → noite). */
  material: CardMaterial
  /** A espessura: 0, 1 ou 2 filetes de borda embaixo (padrão 1). */
  thickness?: 0 | 1 | 2
  /** A altura do chão: `--sombra-1` (repouso), `2` (flutuando) ou `3` (aparelhos, o cartão do envelope). */
  elevation?: 1 | 2 | 3
  /** O raio: 16 / 20 / 28 px. */
  radius?: 'sm' | 'md' | 'lg'
  /** O brilho do material (um degradê a 115°); a posição acompanha o tilt. */
  sheen?: boolean
  /** Giro em graus. */
  rotate?: number
  /** `mid`: sombra pela metade (sobre a noite). `back`: desfocado 1,4 px e SEM texto dentro. */
  depth?: 'front' | 'mid' | 'back'
  children?: ReactNode
}

/**
 * O cartão físico (spec v2, 4.4 e 4.5): material, fio, borda de espessura e sombra, nessa ordem. Sobre a noite (dentro
 * de um contêiner com `data-surface="noite"`) a sombra vira `--sombra-noite` sozinha.
 */
export function PhysicalCard({
  as: Tag = 'div',
  material,
  thickness = 1,
  elevation = 1,
  radius = 'md',
  sheen = false,
  rotate,
  depth = 'front',
  className,
  style,
  children,
  ...rest
}: PhysicalCardProps) {
  const styles = rotate !== undefined ? ({ ...style, '--rot': `${rotate}deg` } as CSSProperties) : style
  return (
    <Tag
      {...rest}
      className={cx(
        'lv-card',
        `lv-card--${material}`,
        `lv-card--${radius}`,
        thickness > 0 && `lv-card--t${thickness}`,
        elevation > 1 && `lv-card--e${elevation}`,
        depth !== 'front' && `lv-card--${depth}`,
        sheen && 'lv-sheen',
        rotate !== undefined && 'lv-rot',
        className,
      )}
      style={styles}
    >
      {children}
    </Tag>
  )
}
