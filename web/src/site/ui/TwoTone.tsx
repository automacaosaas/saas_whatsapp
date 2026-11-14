import { cx } from './tokens'

export interface TwoToneProps {
  as: 'h1' | 'h2' | 'p'
  id?: string
  /** A primeira frase, na tinta da faixa (luar na noite, noite no claro). */
  first: string
  /** A segunda frase, no segundo tom (escuro-apagado na noite, apagado no claro). */
  second?: string
  /** A faixa onde o título está: `claro` (papel, canvas, branco) ou `noite`. */
  tone: 'claro' | 'noite'
  size: 'h1' | 'h2' | 'statement'
  align?: 'center' | 'left'
  className?: string
}

const SIZE = { h1: 't-h1', h2: 't-h2', statement: 't-statement' } as const

/**
 * O título de dois tons (spec v2, 4.2): duas frases curtas, uma por linha. Nunca mais de dois tons, nunca uma palavra
 * colorida dentro da linha. Texto do servidor, sem animação (o H1 é o LCP).
 */
export function TwoTone({ as: Tag, id, first, second, tone, size, align = 'left', className }: TwoToneProps) {
  return (
    <Tag id={id} className={cx(SIZE[size], 'tt', `tt--${tone}`, align === 'center' && 'text-center', className)}>
      <span className="tt-1">{first}</span>
      {second ? (
        <>
          {' '}
          <span className="tt-2">{second}</span>
        </>
      ) : null}
    </Tag>
  )
}
