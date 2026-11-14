import { COLORS } from '../../brand'
import { GENERIC_QR_PATH, QR_MODULES } from './qr'

export interface GenericQrProps {
  /** O lado em px. */
  size: number
  /** `luar` sobre a noite (o cartão do Pix) ou `noite` sobre o claro. */
  tone: 'luar' | 'noite'
  className?: string
}

/** Um QR code genérico: o desenho de um QR, que não codifica nada e não é lido por nenhum leitor. Sempre decoração. */
export function GenericQr({ size, tone, className }: GenericQrProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox={`0 0 ${QR_MODULES} ${QR_MODULES}`}
      fill={tone === 'luar' ? COLORS.luar : COLORS.noite}
      shapeRendering="crispEdges"
      aria-hidden="true"
      focusable="false"
      className={className}
      data-qr="generico"
    >
      <path d={GENERIC_QR_PATH} />
    </svg>
  )
}
