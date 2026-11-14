import type { Ref } from 'react'
import { useId } from 'react'
import { Link } from 'react-router-dom'
import {
  DETAIL_TITLE,
  PART_LABELS,
  bigNumber,
  carouselRows,
  demoLine,
  detailAction,
  footNote,
  meterValueText,
  partValue,
  planChip,
  reserveLine,
  stateLines,
} from '../lib/meter'
import { isFull, isStrong, moonFraction } from '../lib/moon'
import type { UsageMeter } from '../lib/types'
import { Moon } from './Moon'

type Variant = 'popover' | 'sheet'

interface HeadingProps {
  meter: UsageMeter
  titleId: string
  variant: Variant
}

/** "Seu uso deste mês" e o chip do plano. Na folha do celular, vai no topo do `Sheet`, ao lado do "×". */
export function UsageDetailsHeading({ meter, titleId, variant }: HeadingProps) {
  return (
    <div className="flex min-w-0 items-center gap-2">
      <h2 id={titleId} className={`min-w-0 flex-1 font-[650] text-mira-ink ${variant === 'sheet' ? 'text-[17px]' : 'text-[15px]'}`}>
        {DETAIL_TITLE}
      </h2>
      <span className="shrink-0 whitespace-nowrap rounded-full bg-[var(--luvela-papel)] px-2.5 py-1 text-xs font-semibold text-slate-700">
        {planChip(meter.plan)}
      </span>
    </div>
  )
}

interface UsageDetailsProps {
  meter: UsageMeter
  /**
   * `popover`: o cartão ancorado na lua (768 px ou mais), não modal, com o próprio título e o papel de diálogo.
   * `sheet`: só o conteúdo, dentro do `Sheet` do celular (que já é o diálogo, com o título e o "×").
   */
  variant: Variant
  titleId: string
  /** O id das linhas de estado (`aria-describedby` do diálogo). */
  descId: string
  /** A voz está ligada: na demonstração, os áudios contam de verdade. */
  voiceOn: boolean
  /** Tocou no caminho para os planos: o detalhe fecha (o painel da Luvela continua aberto na outra tela). */
  onNavigate?: () => void
  /** No popover: o id e a referência do diálogo (a lua aponta para ele, e o foco vai para ele ao abrir). */
  id?: string
  dialogRef?: Ref<HTMLDivElement>
  /** No popover: a altura que cabe na tela (numa tela baixa, ele rola por dentro). */
  maxHeight?: number
}

/**
 * "Seu uso deste mês": a porcentagem e a lua grande (o medidor), quando renova, o que acontece agora, a reserva do modo
 * econômico, onde foi o uso, os carrosséis do Studio (à parte), o porquê e o caminho para os planos. Nunca dinheiro.
 * O mesmo conteúdo serve o popover do computador e a folha do celular.
 */
export function UsageDetails({ meter, variant, titleId, descId, voiceOn, onNavigate, id, dialogRef, maxHeight }: UsageDetailsProps) {
  const sheet = variant === 'sheet'
  const body = <DetailsBody meter={meter} sheet={sheet} titleId={titleId} descId={descId} voiceOn={voiceOn} onNavigate={onNavigate} />
  if (sheet) return <div className="pb-1 pt-1">{body}</div>
  return (
    <div
      ref={dialogRef}
      id={id}
      role="dialog"
      aria-labelledby={titleId}
      aria-describedby={descId}
      tabIndex={-1}
      style={maxHeight ? { maxHeight } : undefined}
      className="scrollbar-thin overflow-y-auto rounded-[20px] bg-white px-4 pb-2 pt-4 text-mira-ink shadow-float ring-1 ring-black/5 focus:outline-none"
    >
      <UsageDetailsHeading meter={meter} titleId={titleId} variant={variant} />
      {body}
    </div>
  )
}

function DetailsBody({
  meter,
  sheet,
  titleId,
  descId,
  voiceOn,
  onNavigate,
}: {
  meter: UsageMeter
  sheet: boolean
  titleId: string
  descId: string
  voiceOn: boolean
  onNavigate?: () => void
}) {
  const reserveId = useId()
  const number = bigNumber(meter)
  const lines = stateLines(meter)
  const reserve = reserveLine(meter)
  const foot = footNote(meter)
  const action = detailAction(meter)
  const demo = demoLine(meter, voiceOn)
  const carousels = carouselRows(meter)
  const text = sheet ? 'text-[15px]' : 'text-sm'
  const row = sheet ? 'py-[11px] text-[15px]' : 'py-2 text-sm'

  return (
    <>
      <div className={`flex items-center gap-3 ${sheet ? 'mt-3' : 'mt-3.5'}`}>
        {/* O medidor é a lua grande (o filho de um botão não pode ter papel, então o da caixa vai no nome do botão). */}
        <span
          role="meter"
          aria-labelledby={titleId}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={isFull(meter) ? 100 : meter.percent}
          aria-valuetext={meterValueText(meter)}
          className="shrink-0"
        >
          <Moon p={moonFraction(meter)} size={sheet ? 48 : 40} strong={isStrong(meter)} />
        </span>
        <span className="min-w-0">
          <span className={`block font-[650] leading-none tracking-[-0.01em] tabular-nums text-mira-ink ${sheet ? 'text-[32px]' : 'text-[28px]'}`}>
            {number.value}
          </span>
          <span className="mt-1 block text-[13px] text-mira-muted">{number.caption}</span>
        </span>
      </div>

      <div id={descId} className={`mt-3 leading-normal ${text}`}>
        {lines.status && <p className="font-[650] text-luvela-atencao-texto">{lines.status}</p>}
        {(lines.renew || lines.rest || lines.forecast) && (
          <p className="text-slate-700">{[lines.renew, lines.rest, lines.forecast].filter(Boolean).join(' ')}</p>
        )}
      </div>

      {reserve && (
        <div className="mt-3">
          <div className="flex justify-between gap-2 text-[13px] text-mira-muted">
            <span id={reserveId}>{reserve.label}</span>
            <span className="tabular-nums">{reserve.value}</span>
          </div>
          <div
            role="meter"
            aria-labelledby={reserveId}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={reserve.percent}
            aria-valuetext={reserve.value}
            className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-[var(--luvela-lua-disco)]"
          >
            <span className="block h-full rounded-full bg-[var(--luvela-noite)]" style={{ width: `${reserve.percent}%` }} />
          </div>
        </div>
      )}

      {meter.parts.length > 0 && (
        <>
          <p className="mb-1 mt-4 text-xs font-[650] text-mira-muted">Onde foi o uso</p>
          <dl className="border-t border-slate-200">
            {meter.parts.map((part) => (
              <div key={part.key} className={`flex justify-between gap-3 border-b border-slate-200 ${row}`}>
                <dt className="text-slate-700">{PART_LABELS[part.key]}</dt>
                <dd className={part.percent === null ? 'font-medium text-mira-muted' : 'font-[650] tabular-nums text-mira-ink'}>
                  {partValue(part)}
                </dd>
              </div>
            ))}
          </dl>
        </>
      )}

      {carousels.length > 0 && (
        <>
          <p className="mb-1 mt-4 text-xs font-[650] text-mira-muted">Contam à parte</p>
          <dl className="border-t border-slate-200">
            {carousels.map((c) => (
              <div key={c.label} className={`flex justify-between gap-3 border-b border-slate-200 ${row}`}>
                <dt className="text-slate-700">{c.label}</dt>
                <dd className="font-[650] tabular-nums text-mira-ink">{c.value}</dd>
              </div>
            ))}
          </dl>
        </>
      )}

      {foot && <p className="mt-2.5 text-[13px] leading-snug text-mira-muted">{foot}</p>}
      {demo && <p className="mt-2.5 text-[13px] leading-snug text-mira-muted">{demo}</p>}

      <div className={sheet ? 'mt-4' : 'mt-1 flex min-h-11 items-center justify-end'}>
        <Link
          to={action.to}
          onClick={onNavigate}
          className={
            action.strong
              ? `btn-primary min-h-11 px-5 text-sm ${sheet ? 'w-full' : 'mt-1.5'}`
              : sheet
                ? 'btn-secondary min-h-11 w-full px-5 text-sm text-mira-blue'
                : '-mr-1 inline-flex min-h-11 items-center px-1 text-sm font-semibold text-mira-blue hover:underline'
          }
        >
          {action.label}
        </Link>
      </div>
    </>
  )
}
