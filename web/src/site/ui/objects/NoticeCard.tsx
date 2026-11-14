import type { HTMLAttributes } from 'react'
import { Icon } from '../Icon'
import { PhysicalCard } from '../PhysicalCard'
import { cx } from '../tokens'

export interface NoticeCardProps extends Omit<HTMLAttributes<HTMLElement>, 'children'> {
  /** O aviso ("Ligar para o fornecedor"). */
  title: string
  /** Por que ela está avisando ("Você me pediu para lembrar hoje às 9h."). */
  body: string
  /** Os dois botões desenhados (padrão: "Feito" e "Adiar"). */
  actions?: readonly [string, string]
  decorative?: boolean
}

/** O cartão de aviso: o sino num azulejo anil-noite, o título, o motivo e dois botões desenhados (spec v2, 4.6). */
export function NoticeCard({ title, body, actions = ['Feito', 'Adiar'], decorative = true, className, ...rest }: NoticeCardProps) {
  return (
    <PhysicalCard
      {...rest}
      as="span"
      material="branco"
      thickness={1}
      elevation={2}
      radius="sm"
      className={cx('lv-notice', className)}
      aria-hidden={decorative ? true : undefined}
      data-object="aviso"
    >
      <span className="lv-notice__head">
        <span className="lv-icon-tile" aria-hidden="true">
          <Icon name="bell-ring" size={16} />
        </span>
        <span>
          <span className="lv-notice__title">{title}</span>
          <span className="lv-notice__body">{body}</span>
        </span>
      </span>
      <span className="lv-acts">
        <span className="lv-btn lv-btn--noite">{actions[0]}</span>
        <span className="lv-btn lv-btn--papel">{actions[1]}</span>
      </span>
    </PhysicalCard>
  )
}
