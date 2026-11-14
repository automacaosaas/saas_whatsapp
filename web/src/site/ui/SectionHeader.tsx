import { TwoTone } from './TwoTone'
import { cx } from './tokens'

export interface SectionHeaderProps {
  /** O id da seção: o título recebe `${id}-titulo` (o `aria-labelledby` da `<section>`). */
  id: string
  /** O rótulo mono acima do título (opcional). Ele se resolve de 0s e 1s uma vez, ao entrar na tela. */
  label?: string
  /** As duas frases do título: a primeira na tinta, a segunda no segundo tom. */
  title: readonly [string, string?]
  /** Uma linha de apoio (opcional). */
  sub?: string
  align?: 'center' | 'left'
  tone?: 'claro' | 'noite'
  className?: string
}

/**
 * O cabeçalho de uma seção: rótulo mono (opcional) + título de dois tons + subtítulo (opcional).
 *
 * O cabeçalho inteiro leva `data-reveal` e o rótulo leva `data-decode`: com `data-enhance="reveal"` na `<section>`, ele
 * entra uma vez (opacidade + 8 px) e o rótulo se resolve de 0s e 1s (spec v2, 4.7). Sem JavaScript, fica como está.
 */
export function SectionHeader({ id, label, title, sub, align = 'left', tone = 'claro', className }: SectionHeaderProps) {
  return (
    <header className={cx('lv-head', align === 'center' && 'lv-head--center', tone === 'noite' && 'lv-head--noite', className)} data-reveal="">
      {label ? (
        <p className="t-label lv-head__label">
          <span data-decode="">{label}</span>
        </p>
      ) : null}
      <TwoTone as="h2" id={`${id}-titulo`} first={title[0]} second={title[1]} tone={tone} size="h2" align={align} />
      {sub ? <p className="t-sub lv-head__sub">{sub}</p> : null}
    </header>
  )
}
