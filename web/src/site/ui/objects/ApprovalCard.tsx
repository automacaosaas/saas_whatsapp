import type { HTMLAttributes } from 'react'
import { COLORS } from '../../brand'
import { PhysicalCard } from '../PhysicalCard'
import { SYMBOL_SMALL } from '../brandSvg'
import { cx } from '../tokens'

/** O símbolo do azulejo: 10 px de altura, a largura pela proporção do desenho (como o `<SiteLogo>` faz). */
const MARK_HEIGHT = 10
const MARK_WIDTH = Math.round((MARK_HEIGHT * SYMBOL_SMALL.box[0] * 100) / SYMBOL_SMALL.box[1]) / 100

export interface ApprovalInteractive {
  onAccept: () => void
  onDecline: () => void
  /** O nome acessível do botão de aceitar, dizendo o que ele faz ali ("Marcar (confirmar na cena)"). */
  acceptName: string
  /** O nome acessível do botão de recusar ("Agora não (recusar na cena)"). */
  declineName: string
}

export interface ApprovalCardProps extends Omit<HTMLAttributes<HTMLElement>, 'children'> {
  /** A pergunta ("Marcar este lembrete?"). */
  question: string
  /** O detalhe ("Ligar para o fornecedor · sex., 9h"). */
  detail?: string
  /** O botão de aceitar ("Marcar", "Enviar"). */
  accept: string
  /** O botão de recusar (padrão "Agora não"). */
  decline?: string
  /** 232 px (`md`) ou 200 px (`sm`). Dentro de um `<Phone>`, a largura é a da conversa. */
  size?: 'sm' | 'md'
  /** O azulejo de 20 px com o símbolo em uma cor, no canto de cima à direita (o cartão do herói). */
  mark?: boolean
  /** Só a ilha das cenas passa: os dois viram botões de verdade (44 px), com `data-acao-confirm` e `data-acao-decline`. */
  interactive?: ApprovalInteractive
  /** Decoração (`aria-hidden`), o padrão. Com `interactive`, o cartão nunca é escondido. */
  decorative?: boolean
}

/**
 * O cartão em que a Luvela pede o ok (spec v2, 4.6): pergunta, detalhe e dois botões de largura igual. Fora da ilha é
 * desenho (botões inertes de 36 px, `aria-hidden`).
 */
export function ApprovalCard({
  question,
  detail,
  accept,
  decline = 'Agora não',
  size = 'md',
  mark = false,
  interactive,
  decorative = true,
  className,
  ...rest
}: ApprovalCardProps) {
  const hidden = decorative && !interactive
  return (
    <PhysicalCard
      {...rest}
      as="span"
      material="branco"
      thickness={1}
      elevation={2}
      radius="sm"
      className={cx('lv-approval', size === 'sm' && 'lv-approval--sm', mark && 'lv-approval--mark', className)}
      aria-hidden={hidden ? true : undefined}
      data-object="aprovacao"
    >
      {mark ? (
        <span className="lv-approval__mark" aria-hidden="true">
          {/* O símbolo pequeno direto do desenho (sem o <SiteLogo>, que traz os cinco cortes do logo para a ilha). */}
          <svg width={MARK_WIDTH} height={MARK_HEIGHT} viewBox={`0 0 ${SYMBOL_SMALL.box[0]} ${SYMBOL_SMALL.box[1]}`} fill={COLORS.noite} aria-hidden="true" focusable="false" data-logo="symbol-small">
            {SYMBOL_SMALL.paths.map((d, index) => (
              <path key={index} d={d} />
            ))}
          </svg>
        </span>
      ) : null}
      <span className="lv-approval__q">{question}</span>
      {detail ? <span className="lv-approval__d">{detail}</span> : null}
      <span className="lv-acts">
        {interactive ? (
          <>
            <button type="button" className="lv-btn lv-btn--noite" aria-label={interactive.acceptName} onClick={interactive.onAccept} data-acao-confirm="">
              {accept}
            </button>
            <button type="button" className="lv-btn lv-btn--papel" aria-label={interactive.declineName} onClick={interactive.onDecline} data-acao-decline="">
              {decline}
            </button>
          </>
        ) : (
          <>
            <span className="lv-btn lv-btn--noite">{accept}</span>
            <span className="lv-btn lv-btn--papel">{decline}</span>
          </>
        )}
      </span>
    </PhysicalCard>
  )
}
