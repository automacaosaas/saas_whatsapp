import { useEffect, useId } from 'react'
import { Link } from 'react-router-dom'
import type { UsageItem } from '../lib/types'
import { formatCount, formatResetDay, meterLabels, meterSpoken, meterValue, useMonthUsage, usageItem } from '../lib/usage'

const counting = (item: UsageItem) => item.state === 'ok' || item.state === 'warning' || item.state === 'limit'
const near = (item: UsageItem) => item.state === 'warning' || item.state === 'limit'

/**
 * "Seu uso este mês": os 3 medidores da franquia (atendimentos, pedidos e carrosséis), com os números do servidor.
 * O que o plano não inclui diz qual plano inclui; o que ainda não conta de verdade diz "Em breve". A partir de 80% o
 * número fica âmbar. Busca de novo quando o app volta a ficar à vista.
 */
export function UsageCard({
  className = '',
  voiceCounts = false,
}: {
  className?: string
  /**
   * A voz está ligada (`me.voice.enabled`). Ela liga com a chave do transcritor, mesmo no modo demonstração: aí os
   * segundos de áudio contam no mês, e o cartão não pode dizer que nada conta.
   */
  voiceCounts?: boolean
}) {
  const { data: usage, failed, refresh } = useMonthUsage()
  const titleId = useId()

  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState === 'visible') refresh()
    }
    document.addEventListener('visibilitychange', onVisible)
    return () => document.removeEventListener('visibilitychange', onVisible)
  }, [refresh])

  const premium = usageItem(usage, 'carousels_premium')

  return (
    <section
      aria-labelledby={titleId}
      aria-busy={!usage && !failed}
      className={`rounded-3xl bg-white p-5 shadow-soft ring-1 ring-black/5 ${className}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-x-4">
        <div className="min-w-0">
          <h2 id={titleId} className="text-base font-semibold">
            Seu uso este mês
          </h2>
          {usage && (
            <p className="mt-0.5 text-sm text-mira-muted">
              {usage.demo
                ? voiceCounts
                  ? 'No modo demonstração, só os áudios contam na franquia.'
                  : 'No modo demonstração, nada conta na franquia.'
                : `Renova em ${formatResetDay(usage.resetsOn)}.`}
            </p>
          )}
        </div>
        <Link to="/planos" className="-mr-1 inline-flex min-h-11 items-center px-1 text-sm font-semibold text-mira-blue hover:underline">
          Ver planos
        </Link>
      </div>

      {usage ? (
        <ul className="mt-2 divide-y divide-slate-100">
          {usage.meters.map((metric) => {
            const item = usageItem(usage, metric)
            if (!item) return null
            return <Meter key={metric} item={item} extra={metric === 'carousels' && counting(item) ? premium : undefined} />
          })}
        </ul>
      ) : failed ? (
        <p className="mt-3 text-sm text-mira-muted">
          Não consegui ver seu uso agora.{' '}
          <button type="button" onClick={refresh} className="inline-flex min-h-11 items-center font-semibold text-mira-blue underline">
            Tentar de novo
          </button>
        </p>
      ) : (
        <div className="mt-3 space-y-4" aria-hidden="true">
          {[0, 1, 2].map((n) => (
            <div key={n} className="space-y-2 motion-safe:animate-pulse">
              <div className="h-3 w-1/3 rounded-full bg-slate-100" />
              <div className="h-2 rounded-full bg-slate-100" />
            </div>
          ))}
        </div>
      )}
      {!usage && !failed && <span className="sr-only">Carregando seu uso…</span>}
    </section>
  )
}

function Meter({ item, extra }: { item: UsageItem; extra?: UsageItem }) {
  const labelId = useId()
  const limit = item.limit ?? 0
  const width = limit > 0 ? Math.min(100, Math.round((item.used / limit) * 100)) : 0

  return (
    <li className="py-3">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5 text-sm">
        <span id={labelId} className="font-medium text-mira-ink">
          {meterLabels[item.metric]}
        </span>
        <span className={`tabular-nums ${near(item) ? 'font-semibold text-amber-800' : counting(item) ? 'text-mira-ink' : 'text-mira-muted'}`}>
          {meterValue(item)}
        </span>
      </div>
      {counting(item) && limit > 0 && (
        <div
          role="meter"
          aria-labelledby={labelId}
          aria-valuemin={0}
          aria-valuemax={limit}
          aria-valuenow={Math.min(item.used, limit)}
          aria-valuetext={meterSpoken(item)}
          className="mt-2 h-2 overflow-hidden rounded-full bg-slate-200"
        >
          <div
            className={`h-full rounded-full motion-safe:transition-[width] motion-safe:duration-300 motion-safe:ease-mira ${
              near(item) ? 'bg-amber-700' : 'bg-mira-blue'
            }`}
            style={{ width: `${width}%` }}
          />
        </div>
      )}
      {item.state === 'limit' && item.limit !== null && (
        <p className="mt-1.5 text-xs text-mira-muted">
          Usei os {formatCount(item.limit)} deste mês.
        </p>
      )}
      {extra && extra.limit ? (
        <p className={`mt-1.5 text-xs ${near(extra) ? 'font-semibold text-amber-800' : 'text-mira-muted'}`}>
          {meterLabels[extra.metric]}: {extra.state === 'limit' ? 'acabou este mês' : `${formatCount(extra.used)} de ${formatCount(extra.limit)}`}
        </p>
      ) : null}
    </li>
  )
}
