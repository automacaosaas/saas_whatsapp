import type { HTMLAttributes } from 'react'
import { cx } from '../tokens'
import { GenericQr } from './GenericQr'

export interface PixCardProps extends Omit<HTMLAttributes<HTMLElement>, 'children'> {
  /** Quem recebe ("Doce Maria"). */
  payee: string
  /** O valor, já formatado ("R$ 180,00"). */
  amount: string
  /**
   * `full` (220 × 138, o azulejo), `compact` (100% × 84, dentro de uma conversa, com "Copiar código") ou `mini`
   * (120 × 76, sem texto nenhum: o cartão de trás do herói; `--obj-w` muda a largura).
   */
  size?: 'full' | 'compact' | 'mini'
  decorative?: boolean
}

/**
 * A cobrança no Pix como um objeto (spec v2, 4.6). NÃO é um cartão de banco: sem chip, sem número, sem marca de
 * ninguém. "Pix" aparece escrito; o QR é genérico e não é lido por nenhum leitor.
 */
export function PixCard({ payee, amount, size = 'full', decorative = true, className, ...rest }: PixCardProps) {
  const common = {
    ...rest,
    className: cx('lv-pix', `lv-pix--${size}`, 'lv-sheen', className),
    'aria-hidden': decorative ? (true as const) : undefined,
    'data-object': 'pix',
  }
  if (size === 'mini') {
    return (
      <span {...common}>
        <GenericQr size={44} tone="luar" />
        <span className="lv-pix__bars">
          <i />
          <i />
        </span>
      </span>
    )
  }
  if (size === 'compact') {
    return (
      <span {...common}>
        <GenericQr size={56} tone="luar" />
        <span>
          <span className="lv-pix__payee">{payee} · Pix</span>
          <span className="lv-pix__amount">{amount}</span>
          <span className="lv-pix__copy">Copiar código</span>
        </span>
      </span>
    )
  }
  return (
    <span {...common}>
      <span className="lv-pix__top">
        <span className="lv-pix__name">Pix</span>
        <span className="lv-pix__kind">cobrança</span>
      </span>
      <span className="lv-pix__foot">
        <span>
          <span className="lv-pix__payee">{payee}</span>
          <span className="lv-pix__amount">{amount}</span>
        </span>
        <GenericQr size={56} tone="luar" />
      </span>
    </span>
  )
}
