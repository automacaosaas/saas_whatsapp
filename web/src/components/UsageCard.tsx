import { useCallback, useEffect, useId, useState } from 'react'
import {
  DETAIL_TITLE,
  PART_LABELS,
  carouselRows,
  demoLine,
  meterValueText,
  partValue,
  percentText,
  reserveLine,
  stateLines,
} from '../lib/meter'
import { isFull } from '../lib/moon'
import { useStore } from '../lib/store'
import type { UsageMeter } from '../lib/types'
import { formatResetDay } from '../lib/usage'

/** De 80% em diante, o número e a barra ficam no ocre de atenção (nunca o urucum: a luz da tela é a do robô). */
const NEAR = 80

/**
 * "Seu uso deste mês", no topo de Planos (o "Configurações > Uso" do Claude): quando renova, a barra grande do uso do
 * mês com a linha de estado, uma barra fina por parte (Pedidos, Áudios, Notas fiscais, Leitura do site; "No Pro" quando
 * o plano não inclui), os carrosséis do Studio à parte e a linha da demonstração. Lê a mesma lua da caixa de mensagem
 * (a loja) e busca de novo ao abrir. Sem "Ver planos": já está nos planos.
 */
export function UsageCard({ className = '', id }: { className?: string; id?: string }) {
  const { me, meter, refreshMeter } = useStore()
  const titleId = useId()
  const [failed, setFailed] = useState(false)

  const load = useCallback(() => {
    void refreshMeter().then((ok) => setFailed(!ok))
  }, [refreshMeter])

  useEffect(() => load(), [load])

  return (
    <section
      id={id}
      aria-labelledby={titleId}
      aria-busy={!meter && !failed}
      className={`scroll-mt-4 rounded-3xl bg-white p-5 shadow-soft ring-1 ring-black/5 ${className}`}
    >
      <h2 id={titleId} className="text-base font-semibold">
        {DETAIL_TITLE}
      </h2>
      {meter ? (
        <MeterBody meter={meter} voiceOn={Boolean(me?.voice?.enabled)} />
      ) : failed ? (
        <p className="mt-3 text-sm text-mira-muted">
          Não consegui ver seu uso agora.{' '}
          <button
            type="button"
            onClick={() => {
              setFailed(false)
              load()
            }}
            className="inline-flex min-h-11 items-center font-semibold text-mira-blue underline"
          >
            Tentar de novo
          </button>
        </p>
      ) : (
        <>
          <div className="mt-3 space-y-4" aria-hidden="true">
            {[0, 1, 2].map((n) => (
              <div key={n} className="space-y-2 motion-safe:animate-pulse">
                <div className="h-3 w-1/3 rounded-full bg-slate-100" />
                <div className="h-2 rounded-full bg-slate-100" />
              </div>
            ))}
          </div>
          <span className="sr-only">Carregando seu uso…</span>
        </>
      )}
    </section>
  )
}

function MeterBody({ meter, voiceOn }: { meter: UsageMeter; voiceOn: boolean }) {
  const totalId = useId()
  const reserveId = useId()
  const lines = stateLines(meter)
  const reserve = reserveLine(meter)
  const demo = demoLine(meter, voiceOn)
  const carousels = carouselRows(meter)
  const near = isFull(meter) || meter.percent >= NEAR
  const said = [lines.rest, lines.forecast].filter(Boolean).join(' ')

  return (
    <>
      <p className="mt-0.5 text-sm text-mira-muted">Renova em {formatResetDay(meter.resetsOn)}.</p>

      <div className="mt-4">
        <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5 text-sm">
          <span id={totalId} className="font-medium text-mira-ink">
            Uso do mês
          </span>
          <span className={`tabular-nums ${near ? 'font-semibold text-luvela-atencao-texto' : 'text-mira-ink'}`}>
            {percentText(meter)}
          </span>
        </div>
        <Bar
          labelledBy={totalId}
          now={isFull(meter) ? 100 : meter.percent}
          max={100}
          text={meterValueText(meter)}
          width={barWidth(meter.percent, meter.tiny, isFull(meter))}
          near={near}
          big
        />
        {(lines.status || said) && (
          <p className="mt-2 text-sm text-slate-700">
            {lines.status && <span className="font-semibold text-luvela-atencao-texto">{lines.status}</span>}
            {lines.status && said ? ' ' : ''}
            {said}
          </p>
        )}
        {reserve && (
          <div className="mt-3">
            <div className="flex justify-between gap-2 text-xs text-mira-muted">
              <span id={reserveId}>{reserve.label}</span>
              <span className="tabular-nums">{reserve.value}</span>
            </div>
            <Bar labelledBy={reserveId} now={reserve.percent} max={100} text={reserve.value} width={reserve.percent} near />
          </div>
        )}
      </div>

      {meter.parts.length > 0 && (
        <>
          <h3 className="mt-5 text-sm font-semibold text-mira-ink">Onde foi o uso</h3>
          <ul className="mt-1 divide-y divide-slate-100">
            {meter.parts.map((part) => (
              <Row
                key={part.key}
                label={PART_LABELS[part.key]}
                value={partValue(part)}
                off={part.percent === null}
                bar={
                  part.percent === null
                    ? null
                    : { now: part.percent, max: 100, text: `${partValue(part)} do mês`, width: barWidth(part.percent, part.tiny, false) }
                }
              />
            ))}
          </ul>
        </>
      )}

      {carousels.length > 0 && (
        <>
          <h3 className="mt-5 text-sm font-semibold text-mira-ink">Contam à parte</h3>
          <ul className="mt-1 divide-y divide-slate-100">
            {carousels.map((c) => (
              <Row
                key={c.label}
                label={c.label}
                value={c.value}
                off={false}
                near={c.limit > 0 && c.used / c.limit >= NEAR / 100}
                bar={c.limit > 0 ? { now: Math.min(c.used, c.limit), max: c.limit, text: c.spoken, width: (Math.min(c.used, c.limit) / c.limit) * 100 } : null}
              />
            ))}
          </ul>
        </>
      )}

      {demo && <p className="mt-3 text-sm text-mira-muted">{demo}</p>}
    </>
  )
}

/** Um fio quando o uso é ínfimo (a barra não fica vazia mentindo), cheia quando o mês encheu. */
function barWidth(percent: number, tiny: boolean, full: boolean): number {
  if (full) return 100
  if (tiny && percent < 1) return 0.6
  return Math.max(0, Math.min(100, percent))
}

interface BarProps {
  labelledBy: string
  now: number
  max: number
  text: string
  width: number
  near: boolean
  big?: boolean
}

function Bar({ labelledBy, now, max, text, width, near, big = false }: BarProps) {
  return (
    <div
      role="meter"
      aria-labelledby={labelledBy}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={now}
      aria-valuetext={text}
      className={`mt-2 overflow-hidden rounded-full bg-slate-200 ${big ? 'h-3' : 'h-1.5'}`}
    >
      <div
        className={`h-full rounded-full motion-safe:transition-[width] motion-safe:duration-300 motion-safe:ease-mira ${
          near ? 'bg-luvela-atencao-grafico' : 'bg-mira-blue'
        }`}
        style={{ width: `${width}%` }}
      />
    </div>
  )
}

interface RowProps {
  label: string
  value: string
  off: boolean
  near?: boolean
  bar: { now: number; max: number; text: string; width: number } | null
}

function Row({ label, value, off, near = false, bar }: RowProps) {
  const labelId = useId()
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5 text-sm">
        <span id={labelId} className="font-medium text-mira-ink">
          {label}
        </span>
        <span className={`tabular-nums ${off ? 'text-mira-muted' : near ? 'font-semibold text-luvela-atencao-texto' : 'text-mira-ink'}`}>
          {value}
        </span>
      </div>
      {bar && <Bar labelledBy={labelId} now={bar.now} max={bar.max} text={bar.text} width={bar.width} near={near} />}
    </li>
  )
}
