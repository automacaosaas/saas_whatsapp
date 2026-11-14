import type { HTMLAttributes, ReactNode } from 'react'
import { cx } from '../tokens'

export interface BubbleProps extends Omit<HTMLAttributes<HTMLElement>, 'children'> {
  /** `outro`: mensagem recebida (branca, à esquerda). `eu`: enviada pelo dono do aparelho (anil-noite, à direita). */
  from: 'outro' | 'eu'
  /** Uma etiqueta mono acima do texto ("Luvela · IA"). */
  tag?: string
  /** A hora, em mono, embaixo à direita. */
  time?: string
  /** Decoração (`aria-hidden`), o padrão. Dentro das conversas das cenas, a ilha passa `false`. */
  decorative?: boolean
  children: ReactNode
}

/**
 * O balão de mensagem (spec v2, 4.6): até 82% da conversa, raio 16 com um canto de 4 px do lado de quem fala. Texto de
 * 14 px (13 dentro de um `<Phone size="sm">`). Tela genérica de mensagens, nos nossos tons: sem verde, sem "visto".
 */
export function Bubble({ from, tag, time, decorative = true, className, children, ...rest }: BubbleProps) {
  return (
    <span
      {...rest}
      className={cx('lv-bubble', `lv-bubble--${from}`, className)}
      aria-hidden={decorative ? true : undefined}
      data-object="balao"
      data-from={from}
    >
      {tag ? <span className="lv-bubble__tag">{tag}</span> : null}
      {children}
      {time ? <span className="lv-bubble__time">{time}</span> : null}
    </span>
  )
}
