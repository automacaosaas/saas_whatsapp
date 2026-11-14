import { AlertTriangle, Check, FileText, Pencil } from 'lucide-react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { useId, useLayoutEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, isRateLimited } from '../lib/api'
import {
  CATEGORIES,
  FIELD_LABELS,
  documentsApi,
  documentsChanged,
  formatDay,
  formatInstant,
  formatMoney,
  formatTaxId,
  groupKey,
  numberLine,
  parseMoneyInput,
} from '../lib/documents'
import type { CategoryId, DocumentPatch, FiscalDocument, UncertainField } from '../lib/documents'
import { EASE } from '../lib/motion'
import { Confirm } from './Confirm'

/*
 * A conferência de uma nota (F1.7), separada da folha (DocumentSheet.tsx): é a parte grande, e só chega ao aparelho
 * quando a primeira nota abre (o primeiro carregamento do app fica mais leve). Os campos que não conferiram levam
 * "Confira", e só dá para guardar depois do ok do dono em cada um.
 */

/** De onde a nota veio para a folha: acabou de chegar, já estava aqui, trocou a foto pelo XML ou foi aberta da lista. */
export type Arrival = 'new' | 'duplicate' | 'replaced' | 'opened'

const asApiError = (err: unknown) => (err instanceof ApiError ? err : new ApiError(0, 'Algo deu errado. Tente de novo.'))

const pill = 'min-h-11 min-w-fit flex-1 px-4 text-sm sm:flex-none'
const primary = `btn-primary ${pill}`
const secondary = `inline-flex items-center justify-center rounded-full font-medium text-slate-600 ring-1 ring-slate-200 transition-colors hover:bg-slate-100 hover:text-mira-ink disabled:pointer-events-none disabled:text-slate-400 ${pill}`
const field =
  'mt-1 min-h-11 w-full rounded-xl bg-white px-3 py-2 text-[16px] ring-1 ring-slate-300 transition placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-mira-blue'

/** A linha das parcelas: "9 dez · R$ 625,00 e 8 jan · R$ 625,00". */
function installmentsText(doc: FiscalDocument): string {
  const parts = doc.installments.map((i) =>
    [i.dueOn ? formatDay(i.dueOn) : 'sem data', i.amountCents != null ? formatMoney(i.amountCents) : 'sem valor'].join(
      ' · ',
    ),
  )
  return parts.length > 1 ? `${parts.slice(0, -1).join(', ')} e ${parts[parts.length - 1]}` : (parts[0] ?? '')
}

type Editable = Exclude<UncertainField, 'status'>

function valueOf(doc: FiscalDocument, name: Editable): string {
  switch (name) {
    case 'issuerName':
      return doc.issuerName ?? ''
    case 'issuerTaxId':
      return formatTaxId(doc.issuerTaxId)
    case 'number':
      return numberLine(doc)
    case 'issuedOn':
      return formatDay(doc.issuedOn)
    case 'totalCents':
      return doc.totalCents != null ? formatMoney(doc.totalCents) : ''
    case 'installments':
      return installmentsText(doc)
    case 'accessKey':
      return groupKey(doc.accessKey)
  }
}

const ROWS: Editable[] = ['issuerName', 'issuerTaxId', 'number', 'issuedOn', 'totalCents', 'installments', 'accessKey']
// Recibo não tem chave nem número: a linha só aparece quando há o que mostrar ou conferir.
const OPTIONAL: ReadonlySet<Editable> = new Set(['number', 'installments', 'accessKey'])

const readFromText: Record<FiscalDocument['readFrom'], string> = {
  xml: 'Li o XML',
  pdf: 'Li o PDF',
  photo: 'Li a foto',
  file: 'Li o arquivo',
}

interface ReviewProps {
  doc: FiscalDocument
  arrival: Arrival
  onChange: (doc: FiscalDocument) => void
  onClose: () => void
  onDeleted: () => void
}

export function Review({ doc, arrival, onChange, onClose, onDeleted }: ReviewProps) {
  const [busy, setBusy] = useState<string | null>(null)
  const [failure, setFailure] = useState<{ where: string; error: ApiError } | null>(null)
  const [editing, setEditing] = useState<Editable | null>(null)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const uncertain = new Map(doc.uncertain.map((u) => [u.field, u.reason]))
  const status = uncertain.get('status')
  const pending = doc.uncertain.length
  const saved = doc.status === 'saved'
  // Só a nota que acabou de chegar sai com "Não guardar"; a que já existia (repetida, trocada pelo XML, aberta da
  // lista) só sai com "Apagar nota", que pergunta antes.
  const fresh = arrival === 'new'

  const patch = async (where: string, body: DocumentPatch): Promise<boolean> => {
    setBusy(where)
    setFailure(null)
    try {
      onChange(await documentsApi.update(doc.id, body))
      documentsChanged()
      return true
    } catch (err) {
      setFailure({ where, error: asApiError(err) })
      return false
    } finally {
      setBusy(null)
    }
  }

  const remove = async () => {
    setBusy('delete')
    setFailure(null)
    try {
      await documentsApi.remove(doc.id)
      documentsChanged()
      setConfirmDelete(false)
      onDeleted()
    } catch (err) {
      setFailure({ where: 'delete', error: asApiError(err) })
      setConfirmDelete(false)
    } finally {
      setBusy(null)
    }
  }

  const rows = ROWS.filter((name) => uncertain.has(name) || !OPTIONAL.has(name) || valueOf(doc, name))

  return (
    <div className="mt-1 space-y-4">
      <p className="flex items-center gap-2 text-sm text-mira-muted">
        <FileText size={15} aria-hidden="true" />
        {doc.kindLabel} · {readFromText[doc.readFrom]}
      </p>

      {arrival === 'duplicate' && (
        <p role="status" className="rounded-xl bg-slate-50 px-4 py-3 text-sm text-slate-700 ring-1 ring-slate-200">
          Essa nota já estava aqui. Mostro como ela está.
        </p>
      )}
      {arrival === 'replaced' && (
        <p role="status" className="rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          Troquei a cópia desta nota pelo XML: agora os valores são os do documento fiscal.
        </p>
      )}
      {doc.notes.map((note) => (
        <p key={note} className="rounded-xl bg-luvela-atencao-fundo px-4 py-3 text-sm text-luvela-atencao-texto ring-1 ring-luvela-atencao-grafico/30">
          {note}
        </p>
      ))}
      {status && (
        <div className="rounded-xl bg-luvela-atencao-fundo px-4 py-3 ring-1 ring-luvela-atencao-grafico/30">
          <p className="flex items-start gap-2 text-sm text-luvela-atencao-texto">
            <AlertTriangle size={16} aria-hidden="true" className="mt-0.5 shrink-0" />
            <span>
              <ConfiraTag />
              {status}
            </span>
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy !== null}
              onClick={() => void patch('status', { checked: ['status'] })}
              className={secondary}
            >
              Entendi
            </button>
          </div>
          {failure?.where === 'status' && <FieldError error={failure.error} />}
        </div>
      )}

      <dl className="space-y-2">
        {rows.map((name) => (
          <FieldRow
            key={name}
            name={name}
            doc={doc}
            reason={uncertain.get(name)}
            editing={editing === name}
            busy={busy}
            error={failure?.where === name ? failure.error : null}
            onEdit={() => {
              setFailure(null)
              setEditing(name)
            }}
            onCancel={() => setEditing(null)}
            onCheck={() => void patch(name, { checked: [name] })}
            onSave={async (body) => {
              if (await patch(name, body)) setEditing(null)
            }}
          />
        ))}
        <CategoryRow
          value={doc.category}
          busy={busy !== null}
          error={failure?.where === 'category' ? failure.error : null}
          onPick={(category) => void patch('category', { category })}
        />
      </dl>

      {saved ? (
        <SavedPart doc={doc} onChange={onChange} onClose={onClose} />
      ) : (
        <div className="border-t border-slate-100 pt-4">
          <p className="mb-2.5 text-xs text-mira-muted">
            {pending > 0
              ? `Confira ${pending === 1 ? 'o campo marcado' : `os ${pending} campos marcados`} antes de eu guardar.`
              : 'Nada ficou marcado. Guardada, ela entra no pacote do mês para o seu contador.'}
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={pending > 0 || busy !== null}
              onClick={() => void patch('save', { confirm: true })}
              className={primary}
            >
              {busy === 'save' ? 'Guardando…' : 'Guardar para o contador'}
            </button>
            {fresh ? (
              <button type="button" disabled={busy !== null} onClick={() => void remove()} className={secondary}>
                {busy === 'delete' ? 'Tirando…' : 'Não guardar'}
              </button>
            ) : (
              <button type="button" onClick={onClose} className={secondary}>
                Conferir depois
              </button>
            )}
          </div>
          {(failure?.where === 'save' || failure?.where === 'delete') && <FieldError error={failure.error} />}
        </div>
      )}

      {(saved || !fresh) && (
        <div className="border-t border-slate-100 pt-3">
          <button
            type="button"
            onClick={() => setConfirmDelete(true)}
            className="inline-flex min-h-11 items-center text-sm font-medium text-red-700 hover:underline"
          >
            Apagar nota
          </button>
          {failure?.where === 'delete' && saved && <FieldError error={failure.error} />}
        </div>
      )}

      <Confirm
        open={confirmDelete}
        title="Apagar esta nota?"
        confirmLabel="Apagar"
        busyLabel="Apagando…"
        busy={busy === 'delete'}
        danger
        onConfirm={() => void remove()}
        onClose={() => setConfirmDelete(false)}
      >
        Ela sai do pacote do contador e o arquivo é apagado. As contas a pagar que você já marcou continuam em Rotinas.
      </Confirm>
    </div>
  )
}

function ConfiraTag() {
  return (
    <span className="mr-1.5 inline-flex rounded-full bg-luvela-atencao-grafico/20 px-2 py-0.5 text-xs font-semibold text-luvela-atencao-texto">
      Confira
    </span>
  )
}

function FieldError({ error }: { error: ApiError }) {
  return (
    <p role="alert" className={`mt-2 text-sm ${isRateLimited(error) ? 'text-luvela-atencao-texto' : 'text-red-700'}`}>
      {error.message}
    </p>
  )
}

interface FieldRowProps {
  name: Editable
  doc: FiscalDocument
  reason: string | undefined
  editing: boolean
  busy: string | null
  error: ApiError | null
  onEdit: () => void
  onCancel: () => void
  onCheck: () => void
  onSave: (body: DocumentPatch) => Promise<void>
}

function FieldRow({ name, doc, reason, editing, busy, error, onEdit, onCancel, onCheck, onSave }: FieldRowProps) {
  const label = FIELD_LABELS[name]
  const value = valueOf(doc, name)
  const flagged = reason !== undefined
  const row = useRef<HTMLDivElement>(null)
  // Quem prefere menos movimento vê o editor abrir e fechar na hora, sem a altura animada.
  const still = useReducedMotion()
  const opening = still
    ? {}
    : {
        initial: { height: 0, opacity: 0 },
        animate: { height: 'auto', opacity: 1 },
        exit: { height: 0, opacity: 0 },
        transition: { duration: 0.25, ease: EASE },
      }
  // O botão tocado some (o editor fechou, o "Confira" saiu): o foco fica na própria linha, sem cair no começo.
  const shown = useRef({ editing, flagged })
  useLayoutEffect(() => {
    const before = shown.current
    shown.current = { editing, flagged }
    if ((before.editing && !editing) || (before.flagged && !flagged)) {
      const active = document.activeElement
      if (!active || active === document.body || row.current?.contains(active)) row.current?.focus({ preventScroll: true })
    }
  }, [editing, flagged])
  return (
    <div
      ref={row}
      tabIndex={-1}
      className={`focus:outline-none ${flagged ? 'rounded-xl bg-luvela-atencao-fundo px-3 py-2.5 ring-1 ring-luvela-atencao-grafico/30' : 'px-3 py-1'}`}
    >
      <dt className="text-xs text-mira-muted">{label}</dt>
      <dd>
        <div className="flex items-start justify-between gap-2">
          <p
            className={`mt-0.5 min-w-0 flex-1 text-[15px] font-medium [overflow-wrap:anywhere] ${name === 'accessKey' ? 'font-mono text-sm' : ''}`}
          >
            {value || <span className="font-normal text-mira-muted">Não consegui ler</span>}
          </p>
          {!flagged && !editing && (
            <button
              type="button"
              onClick={onEdit}
              disabled={busy !== null}
              aria-label={`Corrigir ${label}`}
              className="-mr-2 -mt-2.5 flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-slate-500 transition hover:bg-slate-100 hover:text-mira-ink disabled:text-slate-300"
            >
              <Pencil size={15} aria-hidden="true" />
            </button>
          )}
        </div>
        {flagged && !editing && (
          <>
            <p className="mt-1.5 text-sm text-luvela-atencao-texto">
              <ConfiraTag />
              {reason}
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              <button type="button" disabled={busy !== null} onClick={onCheck} className={secondary}>
                {busy === name ? 'Salvando…' : 'Está certo'}
              </button>
              <button type="button" disabled={busy !== null} onClick={onEdit} className={secondary}>
                Corrigir
              </button>
            </div>
          </>
        )}
        <AnimatePresence initial={false}>
          {editing && (
            <motion.div key="editor" className="overflow-hidden" {...opening}>
              {name === 'installments' ? (
                <InstallmentsEditor doc={doc} busy={busy === name} onCancel={onCancel} onSave={onSave} />
              ) : (
                <FieldEditor name={name} doc={doc} busy={busy === name} onCancel={onCancel} onSave={onSave} />
              )}
            </motion.div>
          )}
        </AnimatePresence>
        {error && <FieldError error={error} />}
      </dd>
    </div>
  )
}

interface EditorProps {
  doc: FiscalDocument
  busy: boolean
  onCancel: () => void
  onSave: (body: DocumentPatch) => Promise<void>
}

function EditorButtons({ busy, onCancel }: { busy: boolean; onCancel: () => void }) {
  return (
    <div className="mt-3 flex flex-wrap gap-2">
      <button type="submit" disabled={busy} className={primary}>
        {busy ? 'Salvando…' : 'Salvar'}
      </button>
      <button type="button" onClick={onCancel} className={secondary}>
        Cancelar
      </button>
    </div>
  )
}

function FieldEditor({ name, doc, busy, onCancel, onSave }: EditorProps & { name: Exclude<Editable, 'installments'> }) {
  const id = useId()
  const initial: Record<typeof name, string> = {
    issuerName: doc.issuerName ?? '',
    issuerTaxId: formatTaxId(doc.issuerTaxId),
    number: doc.number ?? '',
    issuedOn: doc.issuedOn ?? '',
    totalCents: doc.totalCents != null ? (doc.totalCents / 100).toFixed(2).replace('.', ',') : '',
    accessKey: groupKey(doc.accessKey),
  }
  const [text, setText] = useState(initial[name])
  const [series, setSeries] = useState(doc.series ?? '')
  const [local, setLocal] = useState<string | null>(null)

  const submit = async () => {
    const value = text.trim()
    let body: DocumentPatch
    if (name === 'totalCents') {
      const cents = value ? parseMoneyInput(value) : null
      if (value && cents === null) {
        setLocal('Não entendi o valor. Escreva assim: 1.250,00')
        return
      }
      body = { totalCents: cents }
    } else if (name === 'number') {
      body = { number: value || null, series: series.trim() || null }
    } else {
      body = { [name]: value || null }
    }
    setLocal(null)
    await onSave(body)
  }

  const inputs: Record<typeof name, { label: string; type?: string; inputMode?: 'decimal' | 'text'; hint?: string }> = {
    issuerName: { label: 'Quem emitiu a nota' },
    issuerTaxId: { label: 'CNPJ ou CPF de quem emitiu', hint: 'Do jeito que está na nota; o CNPJ novo pode ter letras.' },
    number: { label: 'Número da nota' },
    issuedOn: { label: 'Data de emissão', type: 'date' },
    totalCents: { label: 'Valor total (R$)', inputMode: 'decimal' },
    accessKey: { label: 'Chave de acesso', hint: 'Os 44 números da chave (50 na nota de serviço).' },
  }
  const spec = inputs[name]
  return (
    <form
      className="pb-1 pt-3"
      onSubmit={(e) => {
        e.preventDefault()
        void submit()
      }}
    >
      <label htmlFor={id} className="text-sm font-medium">
        {spec.label}
      </label>
      <input
        id={id}
        autoFocus
        type={spec.type ?? 'text'}
        inputMode={spec.inputMode}
        autoComplete="off"
        value={text}
        maxLength={name === 'issuerName' ? 200 : 80}
        onChange={(e) => setText(e.target.value)}
        aria-describedby={spec.hint ? `${id}-hint` : undefined}
        aria-invalid={local ? true : undefined}
        className={field}
      />
      {spec.hint && (
        <p id={`${id}-hint`} className="mt-1 text-xs text-mira-muted">
          {spec.hint}
        </p>
      )}
      {name === 'number' && (
        <>
          <label htmlFor={`${id}-series`} className="mt-3 block text-sm font-medium">
            Série
          </label>
          <input
            id={`${id}-series`}
            autoComplete="off"
            value={series}
            maxLength={10}
            onChange={(e) => setSeries(e.target.value)}
            className={field}
          />
        </>
      )}
      {local && (
        <p role="alert" className="mt-2 text-sm text-red-700">
          {local}
        </p>
      )}
      <EditorButtons busy={busy} onCancel={onCancel} />
    </form>
  )
}

interface InstallmentRow {
  key: number
  number: string | null
  dueOn: string
  amount: string
}

function InstallmentsEditor({ doc, busy, onCancel, onSave }: EditorProps) {
  const id = useId()
  const counter = useRef(doc.installments.length)
  const [rows, setRows] = useState<InstallmentRow[]>(() =>
    doc.installments.map((item, index) => ({
      key: index,
      number: item.number,
      dueOn: item.dueOn ?? '',
      amount: item.amountCents != null ? (item.amountCents / 100).toFixed(2).replace('.', ',') : '',
    })),
  )
  const [local, setLocal] = useState<string | null>(null)

  const update = (key: number, change: Partial<InstallmentRow>) =>
    setRows((current) => current.map((row) => (row.key === key ? { ...row, ...change } : row)))

  const submit = async () => {
    const items = []
    for (const [index, row] of rows.entries()) {
      const cents = parseMoneyInput(row.amount)
      if (!row.dueOn || cents === null) {
        setLocal(`A parcela ${index + 1} precisa de vencimento e valor.`)
        return
      }
      items.push({ number: row.number ?? String(index + 1).padStart(3, '0'), dueOn: row.dueOn, amountCents: cents })
    }
    setLocal(null)
    await onSave({ installments: items })
  }

  return (
    <form
      className="space-y-3 pb-1 pt-3"
      onSubmit={(e) => {
        e.preventDefault()
        void submit()
      }}
    >
      {rows.length === 0 && <p className="text-sm text-mira-muted">Sem parcelas: a nota foi paga de uma vez.</p>}
      {rows.map((row, index) => (
        <fieldset key={row.key} className="rounded-xl bg-white p-3 ring-1 ring-slate-200">
          <legend className="sr-only">Parcela {index + 1}</legend>
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium" aria-hidden="true">
              Parcela {index + 1}
            </span>
            <button
              type="button"
              onClick={() => setRows((current) => current.filter((item) => item.key !== row.key))}
              aria-label={`Tirar a parcela ${index + 1}`}
              className="inline-flex min-h-11 items-center px-2 text-sm font-medium text-slate-600 hover:text-red-700"
            >
              Tirar
            </button>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            <div>
              <label htmlFor={`${id}-due-${row.key}`} className="text-xs text-mira-muted">
                Vencimento
              </label>
              <input
                id={`${id}-due-${row.key}`}
                type="date"
                value={row.dueOn}
                onChange={(e) => update(row.key, { dueOn: e.target.value })}
                className={field}
              />
            </div>
            <div>
              <label htmlFor={`${id}-amount-${row.key}`} className="text-xs text-mira-muted">
                Valor (R$)
              </label>
              <input
                id={`${id}-amount-${row.key}`}
                inputMode="decimal"
                autoComplete="off"
                value={row.amount}
                onChange={(e) => update(row.key, { amount: e.target.value })}
                className={field}
              />
            </div>
          </div>
        </fieldset>
      ))}
      <button
        type="button"
        onClick={() => {
          counter.current += 1
          setRows((current) => [...current, { key: counter.current, number: null, dueOn: '', amount: '' }])
        }}
        className="inline-flex min-h-11 items-center text-sm font-medium text-mira-blue hover:underline"
      >
        Mais uma parcela
      </button>
      {local && (
        <p role="alert" className="text-sm text-red-700">
          {local}
        </p>
      )}
      <EditorButtons busy={busy} onCancel={onCancel} />
    </form>
  )
}

function CategoryRow({
  value,
  busy,
  error,
  onPick,
}: {
  value: CategoryId | null
  busy: boolean
  error: ApiError | null
  onPick: (category: CategoryId) => void
}) {
  const id = useId()
  return (
    <div className="px-3 py-1">
      <dt>
        <label htmlFor={id} className="text-xs text-mira-muted">
          Categoria (para o contador)
        </label>
      </dt>
      <dd>
        <select
          id={id}
          value={value ?? 'outros'}
          disabled={busy}
          onChange={(e) => onPick(e.target.value as CategoryId)}
          className={field}
        >
          {(Object.keys(CATEGORIES) as CategoryId[]).map((category) => (
            <option key={category} value={category}>
              {CATEGORIES[category]}
            </option>
          ))}
        </select>
      </dd>
      {error && <FieldError error={error} />}
    </div>
  )
}

/** Guardada: o recibo e, com parcelas a vencer, a pergunta das contas a pagar. */
function SavedPart({ doc, onChange, onClose }: { doc: FiscalDocument; onChange: (doc: FiscalDocument) => void; onClose: () => void }) {
  const [busy, setBusy] = useState<'accept' | 'dismiss' | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const headingId = useId()
  const { payables } = doc
  const count = payables.items.length

  const decide = async (decision: 'accept' | 'dismiss') => {
    setBusy(decision)
    setError(null)
    try {
      onChange(await documentsApi.decidePayables(doc.id, decision, decision === 'dismiss' ? 'not_now' : undefined))
      documentsChanged()
    } catch (err) {
      setError(asApiError(err))
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="space-y-4 border-t border-slate-100 pt-4">
      <Receipt
        result="Guardada para o contador"
        detail={doc.confirmedAt ? `em ${formatInstant(doc.confirmedAt)}` : ''}
        link={{ to: '/cerebro', label: 'Ver no Cérebro', onClick: onClose }}
      />
      {payables.status === 'proposed' && count > 0 && (
        <section aria-labelledby={headingId} className="overflow-hidden rounded-2xl bg-white shadow-soft ring-1 ring-black/10">
          <div className="border-l-4 border-mira-ink bg-mira-ink/[.04] px-4 py-3">
            <h3 id={headingId} className="text-sm font-semibold">
              {count === 1 ? 'Quer que eu te lembre da parcela?' : `Quer que eu te lembre das ${count} parcelas?`}
            </h3>
            <ul className="mt-1.5 space-y-0.5 text-sm text-slate-700">
              {payables.items.map((item) => (
                <li key={item.position}>
                  {item.of > 1 && `${item.position}ª · `}
                  {formatDay(item.dueOn)} · {formatMoney(item.amountCents)}
                </li>
              ))}
            </ul>
          </div>
          <div className="border-t border-slate-100 px-4 py-3">
            <p className="mb-2.5 text-xs text-mira-muted">
              Eu aviso no Início no dia de cada uma, às 9h. Pagar continua com você.
            </p>
            <div className="flex flex-wrap gap-2">
              <button type="button" disabled={busy !== null} onClick={() => void decide('accept')} className={primary}>
                {busy === 'accept' ? 'Marcando…' : count === 1 ? 'Lembrar da parcela' : 'Lembrar das parcelas'}
              </button>
              <button type="button" disabled={busy !== null} onClick={() => void decide('dismiss')} className={secondary}>
                Agora não
              </button>
            </div>
            {error && <FieldError error={error} />}
          </div>
        </section>
      )}
      {payables.status === 'created' && (
        <Receipt
          result={
            payables.reminderIds.length === 1
              ? 'Conta a pagar marcada'
              : `${payables.reminderIds.length} contas a pagar marcadas`
          }
          detail=""
          link={{ to: '/rotinas', label: 'Ver em Rotinas', onClick: onClose }}
        />
      )}
      {payables.status === 'dismissed' && (
        <p className="text-sm text-mira-muted">Tudo bem: não vou lembrar das parcelas desta nota.</p>
      )}
      <div className="flex">
        <button type="button" onClick={onClose} className={primary}>
          Pronto
        </button>
      </div>
    </div>
  )
}

/** Espaço que não quebra: o "·" fica junto do que vem depois dele quando a linha quebra. */
const NBSP = String.fromCharCode(160)

function Receipt({
  result,
  detail,
  link,
}: {
  result: string
  detail: string
  link: { to: string; label: string; onClick: () => void }
}): ReactNode {
  return (
    <div role="status" className="flex flex-wrap items-center gap-x-3 text-sm">
      <p className="flex min-w-0 items-start gap-1.5">
        <Check size={16} aria-hidden="true" className="mt-0.5 shrink-0 text-emerald-700" />
        <span>
          <span className="font-medium text-emerald-700">{result}</span>
          {detail && <span className="text-mira-muted">{` ·${NBSP}${detail}`}</span>}
        </span>
      </p>
      <Link to={link.to} onClick={link.onClick} className="inline-flex min-h-11 items-center font-medium text-mira-blue hover:underline">
        {link.label}
      </Link>
    </div>
  )
}
