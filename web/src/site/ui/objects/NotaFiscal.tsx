import type { CSSProperties, HTMLAttributes } from 'react'
import { NOTA } from '../../data/cenario'
import { Icon } from '../Icon'
import { cx } from '../tokens'

export interface NotaFiscalProps extends Omit<HTMLAttributes<HTMLElement>, 'children'> {
  /** `papel`: a nota impressa em papel térmico. `lida`: o cartão com o que a Luvela leu dela. */
  face: 'papel' | 'lida'
  /** `full` (132 × 180), `thumb` (44 × 58) ou `mini` (84 × 112). As duas pequenas são só barras cinza, sem texto. */
  size?: 'full' | 'thumb' | 'mini'
  /** O giro em graus (padrão 3; a `thumb` fica reta). */
  rotate?: number
  decorative?: boolean
}

/** O fornecedor em duas linhas: em mono de 12 px o nome inteiro não cabe nos 112 px úteis do papel. */
function supplierLines(name: string): [string, string?] {
  const at = name.indexOf(' ')
  return at > 0 ? [name.slice(0, at), name.slice(at + 1)] : [name]
}

/**
 * A nota fiscal impressa (spec v2, 4.6): papel térmico com o pé em zigue-zague, linhas em mono e uma fileira de barras
 * finas (não é um código de barras de verdade). A face `lida` é um cartão branco do mesmo tamanho com fornecedor,
 * valor e vencimento. Os dados são os de `data/cenario.ts` (os mesmos da cena 3).
 *
 * Para virar a nota (azulejo 04), quem usa põe as duas faces num invólucro e gira o invólucro.
 */
export function NotaFiscal({ face, size = 'full', rotate, decorative = true, className, style, ...rest }: NotaFiscalProps) {
  const styles = rotate !== undefined ? ({ ...style, '--rot': `${rotate}deg` } as CSSProperties) : style
  const common = {
    ...rest,
    style: styles,
    'aria-hidden': decorative ? (true as const) : undefined,
    'data-object': 'nota',
  }
  if (size !== 'full') {
    return (
      <span {...common} className={cx('lv-nota', `lv-nota--${size}`, className)}>
        <span className="lv-nota__paper">
          <i />
          <i />
          <i />
          <i />
          {size === 'mini' ? (
            <>
              <i />
              <i />
            </>
          ) : null}
        </span>
      </span>
    )
  }
  if (face === 'lida') {
    return (
      <span {...common} className={cx('lv-nota lv-nota--lida', className)}>
        <span className="lv-nota__read">
          <span>
            <span className="lv-nota__k">Fornecedor</span>
            <span className="lv-nota__v">{NOTA.fornecedor}</span>
          </span>
          <span>
            <span className="lv-nota__k">Valor</span>
            <span className="lv-nota__v">{NOTA.valor}</span>
          </span>
          <span>
            <span className="lv-nota__k">Vence</span>
            <span className="lv-nota__v">{NOTA.vence}</span>
          </span>
          <span className="lv-nota__ok">
            <Icon name="check" size={14} strokeWidth={2.5} />
            Lida
          </span>
        </span>
      </span>
    )
  }
  const [first, second] = supplierLines(NOTA.fornecedor)
  return (
    <span {...common} className={cx('lv-nota', className)}>
      <span className="lv-nota__paper">
        <span>{NOTA.numero}</span>
        <span className="lv-nota__rule" />
        <span>{first}</span>
        {second ? <span>{second}</span> : null}
        <span>{NOTA.entrega}</span>
        <span className="lv-nota__rule" />
        <span className="lv-nota__total">
          <span>Total</span>
          <span>{NOTA.valor}</span>
        </span>
        <span className="lv-nota__bars" />
      </span>
    </span>
  )
}
