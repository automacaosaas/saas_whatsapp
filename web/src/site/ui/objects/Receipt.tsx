import type { HTMLAttributes } from 'react'
import { Icon } from '../Icon'
import { cx } from '../tokens'

export interface ReceiptProps extends Omit<HTMLAttributes<HTMLElement>, 'children'> {
  /** O que foi feito ("Horário marcado: Marina, sex., 14h"). O check é um ícone, nunca o caractere "✓". */
  text: string
  /** Mostra "Desfazer" (desenho: aqui ele não desfaz nada). */
  undo?: boolean
  /** `feito` (o padrão) ou `recebido` (um filete verde à esquerda: "Pix recebido"). */
  tone?: 'feito' | 'recebido'
  /** Decoração (`aria-hidden`), o padrão. A ilha das cenas passa `false` e dá o foco ao recibo depois do toque. */
  decorative?: boolean
}

/** O recibo: o que a Luvela fez, com o check verde (spec v2, 4.6). */
export function Receipt({ text, undo = false, tone = 'feito', decorative = true, className, ...rest }: ReceiptProps) {
  return (
    <span
      {...rest}
      className={cx('lv-receipt', tone === 'recebido' && 'lv-receipt--recebido', className)}
      aria-hidden={decorative ? true : undefined}
      data-object="recibo"
    >
      <Icon name="check" size={16} strokeWidth={2.25} className="lv-receipt__ic" />
      <span>
        {text}
        {undo ? <span className="lv-receipt__undo">Desfazer</span> : null}
      </span>
    </span>
  )
}
