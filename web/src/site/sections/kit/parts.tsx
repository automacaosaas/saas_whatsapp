import type { ReactNode } from 'react'
import { CHIP, PILL, PILL_SIZE } from './tw'

/**
 * Peças pequenas das seções (docs/MIRA_SITE.md, seções 2 e 4): cantoneiras, chips mono e botões em pílula. O texto
 * dos chips fica em caixa normal no DOM (o CSS põe em maiúsculas: o leitor de tela não soletra).
 */

const CORNER = 'pointer-events-none absolute h-2 w-2 border-[#7A7970]'

/**
 * Cantoneiras do Antimetal: quatro "L" de 8 × 8 px, 1 px `lineStrong`, nos cantos do conteúdo, sem mexer no tamanho
 * dele. Decoração (`aria-hidden`).
 */
export function Brackets({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <div className={`relative ${className}`}>
      <span aria-hidden="true" className={`${CORNER} left-0 top-0 border-l border-t`} />
      <span aria-hidden="true" className={`${CORNER} right-0 top-0 border-r border-t`} />
      <span aria-hidden="true" className={`${CORNER} bottom-0 left-0 border-b border-l`} />
      <span aria-hidden="true" className={`${CORNER} bottom-0 right-0 border-b border-r`} />
      {children}
    </div>
  )
}

export function Chip({ tone, children, className = '' }: { tone: keyof typeof CHIP; children: ReactNode; className?: string }) {
  return <span className={`${CHIP[tone]} ${className}`}>{children}</span>
}

export interface PillLinkProps {
  href: string
  variant: keyof typeof PILL
  size?: keyof typeof PILL_SIZE
  /** Os links da conta levam o texto do chat (seção 11): "entrar" ou "criar-conta". */
  handoff?: 'entrar' | 'criar-conta'
  className?: string
  children: ReactNode
}

/** Botão em pílula, sempre um `<a>` (navegação inteira para o app, ou âncora da página). */
export function PillLink({ href, variant, size = 'md', handoff, className = '', children }: PillLinkProps) {
  return (
    <a href={href} data-handoff={handoff} className={`${PILL[variant]} ${variant === 'text' ? 'min-h-11 px-2' : PILL_SIZE[size]} ${className}`}>
      {children}
    </a>
  )
}

/** A bolinha verde de "pronto" (gráfica: nunca é texto). */
export function ReadyDot() {
  return <span aria-hidden="true" className="inline-block h-1.5 w-1.5 shrink-0 rounded-full bg-[#10B981]" />
}
