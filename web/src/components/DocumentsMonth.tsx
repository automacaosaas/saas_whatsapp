import { ChevronLeft, ChevronRight, Download, FileText, Lock, Plus } from 'lucide-react'
import { useCallback, useEffect, useId, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, isRateLimited } from '../lib/api'
import {
  documentsApi,
  formatDay,
  formatMoney,
  onDocumentsChanged,
  openDocument,
  shiftMonth,
} from '../lib/documents'
import type { DocumentsMonthData, FiscalDocument } from '../lib/documents'
import { saveFile } from '../lib/download'
import { openDocumentUpload } from '../lib/events'
import { hasPlan } from '../lib/plans'
import { useStore } from '../lib/store'

/*
 * "Notas de <mês>" (F1.7), para o Cérebro › Financeiro: as notas do mês, as que esperam você conferir e o pacote do
 * contador ("Baixar para o contador", um ZIP com as notas guardadas e a planilha). Tocar numa nota abre a folha de
 * conferência (DocumentSheet). Só entram no pacote as notas que você conferiu e guardou.
 */

const asApiError = (err: unknown) => (err instanceof ApiError ? err : new ApiError(0, 'Algo deu errado. Tente de novo.'))

function countText(count: number, one: string, many: string) {
  return `${count} ${count === 1 ? one : many}`
}

export function DocumentsMonth() {
  const { me } = useStore()
  const headingId = useId()
  // null: o mês de agora (quem decide é o servidor, em São Paulo).
  const [month, setMonth] = useState<string | null>(null)
  const [data, setData] = useState<DocumentsMonthData | null>(null)
  const [loadError, setLoadError] = useState<ApiError | null>(null)
  const [downloading, setDownloading] = useState(false)
  const [downloadError, setDownloadError] = useState<ApiError | null>(null)
  const request = useRef(0)
  const isPro = hasPlan(me?.plan, 'pro')

  const load = useCallback(async (target: string | null) => {
    const mine = ++request.current
    setLoadError(null)
    try {
      const next = await documentsApi.month(target ?? undefined)
      if (mine === request.current) setData(next)
    } catch (err) {
      if (mine === request.current) setLoadError(asApiError(err))
    }
  }, [])

  useEffect(() => {
    void load(month)
  }, [load, month])

  // Uma nota chegou, foi guardada ou apagada (pela folha de conferência): a lista acompanha.
  useEffect(() => onDocumentsChanged(() => void load(month)), [load, month])

  const shown = data && (month === null || data.month === month) ? data : null
  const current = shown?.currentMonth ?? null
  const onCurrent = !shown || shown.month === current

  const go = (delta: number) => {
    if (!shown) return
    setDownloadError(null)
    setMonth(shiftMonth(shown.month, delta))
  }

  const download = async () => {
    if (!shown || downloading) return
    setDownloading(true)
    setDownloadError(null)
    try {
      const blob = await documentsApi.accountantPackage(shown.month)
      saveFile(blob, `luvela-notas-${shown.month}.zip`)
    } catch (err) {
      setDownloadError(asApiError(err))
    } finally {
      setDownloading(false)
    }
  }

  const review = shown?.documents.filter((d) => d.status === 'review') ?? []
  const saved = shown?.documents.filter((d) => d.status === 'saved') ?? []

  return (
    <section aria-labelledby={headingId} className="rounded-2xl bg-white p-4 ring-1 ring-black/10">
      <div className="flex items-center justify-between gap-2">
        <h3 id={headingId} className="min-w-0 font-semibold">
          {shown ? `Notas de ${shown.label}` : 'Notas do mês'}
        </h3>
        <div className="-mr-2 flex shrink-0 items-center">
          <button
            type="button"
            onClick={() => go(-1)}
            disabled={!shown}
            aria-label="Mês anterior"
            className="flex h-11 w-11 items-center justify-center rounded-full text-slate-600 transition hover:bg-slate-100 hover:text-mira-ink disabled:text-slate-300"
          >
            <ChevronLeft size={18} aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => go(1)}
            disabled={onCurrent}
            aria-label="Próximo mês"
            className="flex h-11 w-11 items-center justify-center rounded-full text-slate-600 transition hover:bg-slate-100 hover:text-mira-ink disabled:text-slate-300"
          >
            <ChevronRight size={18} aria-hidden="true" />
          </button>
        </div>
      </div>

      {loadError && (
        <div className="mt-2">
          <p role="alert" className={`text-sm ${isRateLimited(loadError) ? 'text-luvela-atencao-texto' : 'text-red-700'}`}>
            {loadError.status === 0 ? loadError.message : 'Não consegui abrir as notas agora.'}
          </p>
          <button
            type="button"
            onClick={() => void load(month)}
            className="mt-1 inline-flex min-h-11 items-center text-sm font-semibold text-mira-blue hover:underline"
          >
            Tentar de novo
          </button>
        </div>
      )}

      {!shown && !loadError && (
        <p role="status" className="mt-2 text-sm text-mira-muted">
          Buscando as notas…
        </p>
      )}

      {shown && (
        <>
          <p className="mt-1 text-sm text-mira-muted">
            {saved.length > 0
              ? `${countText(saved.length, 'guardada', 'guardadas')} · ${formatMoney(shown.savedTotalCents)}`
              : 'Nenhuma nota guardada neste mês.'}
            {review.length > 0 && ` · ${countText(review.length, 'para conferir', 'para conferir')}`}
          </p>

          {shown.documents.length > 0 && (
            <ul className="mt-3 divide-y divide-slate-100">
              {shown.documents.map((doc) => (
                <li key={doc.id}>
                  <DocumentRow doc={doc} />
                </li>
              ))}
            </ul>
          )}

          <div className="mt-4 space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => void download()}
                disabled={saved.length === 0 || downloading}
                className="btn-primary min-h-11 px-5 text-sm"
              >
                <Download size={16} aria-hidden="true" />
                {downloading ? 'Montando o pacote…' : 'Baixar para o contador'}
              </button>
              {isPro && (
                <button
                  type="button"
                  onClick={() => openDocumentUpload()}
                  className="btn-secondary min-h-11 px-4 text-sm"
                >
                  <Plus size={16} aria-hidden="true" />
                  Enviar nota ou recibo
                </button>
              )}
            </div>
            <p className="text-xs text-mira-muted">
              {saved.length === 0
                ? 'Guarde uma nota conferida e eu monto o pacote: os arquivos e uma planilha para o contador.'
                : 'Vão os arquivos das notas que você conferiu e guardou, com uma planilha para o contador.'}
            </p>
            {downloadError && (
              <p role="alert" className={`text-sm ${isRateLimited(downloadError) ? 'text-luvela-atencao-texto' : 'text-red-700'}`}>
                {downloadError.message}
              </p>
            )}
            {!isPro && (
              <p className="flex flex-wrap items-center gap-x-2 text-sm text-slate-700">
                <Lock size={14} aria-hidden="true" className="text-mira-muted" />
                Ler notas fiscais faz parte do plano Pro.
                <Link to="/planos?plano=pro" className="inline-flex min-h-11 items-center font-semibold text-mira-blue hover:underline">
                  Conhecer o Pro
                </Link>
              </p>
            )}
          </div>
        </>
      )}
    </section>
  )
}

function DocumentRow({ doc }: { doc: FiscalDocument }) {
  const review = doc.status === 'review'
  const when = formatDay(doc.issuedOn)
  const detail = [when, doc.number ? `${doc.kindLabel} ${doc.number}` : doc.kindLabel].filter(Boolean).join(' · ')
  const name = doc.issuerName ?? 'Sem emitente'
  return (
    <button
      type="button"
      onClick={() => openDocument(doc)}
      aria-label={`${name}, ${detail}${doc.totalCents != null ? `, ${formatMoney(doc.totalCents)}` : ''}${review ? ', para conferir' : ''}`}
      className="flex min-h-11 w-full items-center gap-3 rounded-xl px-1 py-2.5 text-left transition hover:bg-slate-50"
    >
      <FileText size={16} aria-hidden="true" className="shrink-0 text-mira-muted" />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-medium">{name}</span>
        <span className="block truncate text-xs text-mira-muted">{detail}</span>
      </span>
      <span className="flex shrink-0 flex-col items-end gap-0.5">
        {doc.totalCents != null && <span className="text-sm font-medium tabular-nums">{formatMoney(doc.totalCents)}</span>}
        {review && (
          <span className="rounded-full bg-luvela-atencao-fundo px-2 py-0.5 text-[11px] font-semibold text-luvela-atencao-texto">Para conferir</span>
        )}
      </span>
    </button>
  )
}
