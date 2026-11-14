import type { HTMLAttributes } from 'react'
import { cx } from '../tokens'

export interface AgendaRow {
  /** A hora ("14h"). */
  readonly time: string
  /** Quem ("Marina") ou "livre". */
  readonly who: string
  /** `marcado`: uma pílula papel atrás da linha. `livre`: a linha em apagado. */
  readonly state?: 'marcado' | 'livre'
}

export interface AgendaPageProps extends Omit<HTMLAttributes<HTMLElement>, 'children'> {
  /** O dia da semana na faixa de cima ("sex."). */
  weekday: string
  /** O número do dia ("14"). */
  day: string
  rows: readonly AgendaRow[]
  /** `full` (150 × 172, três linhas) ou `mini` (150 × 132, uma linha). */
  size?: 'full' | 'mini'
  decorative?: boolean
}

/**
 * A página de agenda (spec v2, 4.6): uma folha branca sobre duas outras (a espessura do bloco), a faixa noite com os
 * dois furos e o dia da semana, o número grande em Newsreader e as linhas do dia.
 */
export function AgendaPage({ weekday, day, rows, size = 'full', decorative = true, className, ...rest }: AgendaPageProps) {
  const shown = size === 'mini' ? rows.slice(0, 1) : rows
  return (
    <span {...rest} className={cx('lv-agenda', size === 'mini' && 'lv-agenda--mini', className)} aria-hidden={decorative ? true : undefined} data-object="agenda">
      <span className="lv-agenda__leaf">
        <span className="lv-agenda__band">{weekday}</span>
        <span className="lv-agenda__day">{day}</span>
        <span className="lv-agenda__rows">
          {shown.map((row) => (
            <span key={`${row.time}-${row.who}`} className={cx('lv-agenda__row', row.state && `lv-agenda__row--${row.state}`)}>
              <b>{row.time}</b>
              <span aria-hidden="true">·</span>
              <span>{row.who}</span>
            </span>
          ))}
        </span>
      </span>
    </span>
  )
}
