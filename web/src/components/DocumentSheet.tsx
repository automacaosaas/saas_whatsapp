import { Lock } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { Suspense, lazy, useEffect, useId, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Link } from 'react-router-dom'
import { ApiError, isRateLimited } from '../lib/api'
import { ACCEPTED_FILES, NEEDS_AI, documentsApi, documentsChanged, isXmlFile, onOpenDocument, preparePhoto } from '../lib/documents'
import type { FiscalDocument, UploadedDocument } from '../lib/documents'
import { onOpenDocumentUpload } from '../lib/events'
import { hasPlan } from '../lib/plans'
import { useStore } from '../lib/store'
import { useNow } from '../lib/useNow'
import type { Arrival } from './DocumentReview'
import { Sheet } from './Sheet'

// A conferência da nota (a parte grande) chega sob demanda: o app abre sem ela. O "+" da caixa já começa a buscá-la,
// enquanto a pessoa escolhe o arquivo.
const loadReview = () => import('./DocumentReview')
const Review = lazy(() => loadReview().then((m) => ({ default: m.Review })))
const preloadReview = () => void loadReview().catch(() => undefined)

/*
 * Notas fiscais e comprovantes (F1.7). O "+" da caixa (ou o "Enviar nota" do Cérebro) chama `openDocumentUpload()`;
 * esta folha abre o seletor de arquivos, reduz a foto, manda e mostra "Lendo sua nota…" até o servidor responder. Aí
 * vira o cartão de conferência: os campos que não conferiram levam "Confira", e só dá para guardar depois do ok do
 * dono em cada um. Guardada, a nota vai para o pacote do contador; com parcelas a vencer, eu pergunto se lembro delas.
 * Fica montada uma vez no app: fechar a folha no meio da leitura não para nada.
 */

type Job =
  | { phase: 'reading'; since: number }
  | { phase: 'ready'; doc: FiscalDocument; arrival: Arrival }
  | { phase: 'error'; error: ApiError }
  | { phase: 'plan' }

const SHOW_TIME_AFTER_S = 8
const asApiError = (err: unknown) => (err instanceof ApiError ? err : new ApiError(0, 'Algo deu errado. Tente de novo.'))

const pill = 'min-h-11 min-w-fit flex-1 px-4 text-sm sm:flex-none'
const primary = `btn-primary ${pill}`

function titleOf(job: Job | null): string {
  if (!job) return 'Nota fiscal'
  if (job.phase === 'reading') return 'Lendo sua nota…'
  if (job.phase === 'plan') return 'Notas fiscais'
  if (job.phase === 'error') return 'Não consegui ler essa nota'
  return job.doc.status === 'saved' ? 'Nota guardada' : 'Confira a nota'
}

export function DocumentSheet() {
  const { me, refreshMeter } = useStore()
  const [open, setOpen] = useState(false)
  const [job, setJob] = useState<Job | null>(null)
  // Leitura que terminou com a folha fechada: o próximo "+" mostra o resultado antes de abrir o seletor de novo.
  const [unseen, setUnseen] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  const headingId = useId()
  const latest = useRef({ job, open, unseen, plan: me?.plan, mode: me?.agentMode })
  const run = useRef(0)
  useEffect(() => {
    latest.current = { job, open, unseen, plan: me?.plan, mode: me?.agentMode }
  })

  // Saiu da conta: nada de uma leitura antiga aparece para quem entrar depois.
  const signedIn = me !== null
  useEffect(() => {
    if (signedIn) return
    run.current += 1
    setOpen(false)
    setJob(null)
    setUnseen(false)
  }, [signedIn])

  useEffect(
    () =>
      onOpenDocumentUpload(() => {
        preloadReview()
        const now = latest.current
        if (now.job?.phase === 'reading' || (now.unseen && now.job)) {
          setUnseen(false)
          setOpen(true)
          return
        }
        if (!hasPlan(now.plan, 'pro')) {
          setJob({ phase: 'plan' })
          setOpen(true)
          return
        }
        // Dentro do mesmo toque: o navegador só abre o seletor de arquivos a partir de um gesto da pessoa.
        input.current?.click()
      }),
    [],
  )

  useEffect(
    () =>
      onOpenDocument((doc) => {
        preloadReview()
        run.current += 1
        setUnseen(false)
        setJob({ phase: 'ready', doc, arrival: 'opened' })
        setOpen(true)
      }),
    [],
  )

  // Mudou a fase (lendo → conferir, conferir → guardada): o foco vai para o título novo, e o leitor de tela ouve.
  const phase = job ? (job.phase === 'ready' ? `ready-${job.doc.id}-${job.doc.status}` : job.phase) : 'none'
  useEffect(() => {
    if (!open) return
    document.getElementById(headingId)?.focus({ preventScroll: true })
  }, [phase, open, headingId])

  const send = async (file: File) => {
    const mine = ++run.current
    setUnseen(false)
    if (latest.current.mode === 'demo' && !isXmlFile(file)) {
      setJob({ phase: 'error', error: new ApiError(503, NEEDS_AI) })
      setOpen(true)
      return
    }
    setJob({ phase: 'reading', since: Date.now() })
    setOpen(true)
    let next: Job
    try {
      const { blob, name } = await preparePhoto(file)
      const doc: UploadedDocument = await documentsApi.upload(blob, name)
      next = { phase: 'ready', doc, arrival: doc.replaced ? 'replaced' : doc.duplicate ? 'duplicate' : 'new' }
      documentsChanged()
      // Ler a nota conta no uso do mês (Notas fiscais): a lua é buscada de novo. Um erro que veio da lua já busca sozinho.
      void refreshMeter()
    } catch (err) {
      next = { phase: 'error', error: asApiError(err) }
    }
    if (mine !== run.current) return
    setJob(next)
    if (!latest.current.open) setUnseen(true)
  }

  const pickFile = () => input.current?.click()

  return (
    <>
      {/* Fora do #root: com uma folha aberta o app fica inerte, e o seletor ainda precisa abrir. */}
      {createPortal(
        <input
          ref={input}
          type="file"
          accept={ACCEPTED_FILES}
          hidden
          aria-hidden="true"
          tabIndex={-1}
          data-testid="document-file"
          onChange={(e) => {
            const file = e.target.files?.[0]
            e.target.value = '' // o mesmo arquivo de novo também dispara
            if (file) void send(file)
          }}
        />,
        document.body,
      )}
      <Sheet
        open={open}
        onClose={() => setOpen(false)}
        title={titleOf(job)}
        heading={
          <h2 id={headingId} tabIndex={-1} className="text-lg font-semibold tracking-tight focus:outline-none">
            {titleOf(job)}
          </h2>
        }
      >
        <div className="pb-1">
          {job?.phase === 'reading' && <Reading since={job.since} />}
          {job?.phase === 'plan' && <PlanBarrier onDone={() => setOpen(false)} />}
          {job?.phase === 'error' && <ReadError error={job.error} onPick={pickFile} demo={me?.agentMode === 'demo'} />}
          {job?.phase === 'ready' && (
            <Suspense fallback={<ReviewLoading />}>
              <Review
                key={job.doc.id}
                doc={job.doc}
                arrival={job.arrival}
                onChange={(doc: FiscalDocument) => setJob({ phase: 'ready', doc, arrival: job.arrival })}
                onClose={() => setOpen(false)}
                onDeleted={() => {
                  setOpen(false)
                  setJob(null)
                }}
              />
            </Suspense>
          )}
        </div>
      </Sheet>
    </>
  )
}

/** A conferência ainda chegando (só na primeira nota, e só numa internet lenta). */
function ReviewLoading() {
  return (
    <p role="status" className="px-2 pb-4 pt-6 text-center text-sm text-mira-muted">
      Abrindo a nota…
    </p>
  )
}

/** "12 s", "1 min 5 s". */
function elapsedText(seconds: number) {
  if (seconds < 60) return `${seconds} s`
  const rest = seconds % 60
  return `${Math.floor(seconds / 60)} min${rest ? ` ${rest} s` : ''}`
}

/** A Luvela lendo: os três pontos (parados para quem prefere menos movimento) e, depois de alguns segundos, o tempo. */
function Reading({ since }: { since: number }) {
  const now = useNow(true, 1000)
  const reduceMotion = useReducedMotion()
  const seconds = Math.max(0, Math.floor((now.getTime() - since) / 1000))
  return (
    <div className="flex flex-col items-center gap-3 px-2 pb-4 pt-6 text-center">
      <span className="flex items-center gap-1 rounded-full bg-slate-100 px-3 py-2.5" aria-hidden="true">
        {[0, 1, 2].map((i) =>
          reduceMotion ? (
            <span key={i} className="h-1.5 w-1.5 rounded-full bg-mira-blue" />
          ) : (
            <motion.span
              key={i}
              className="h-1.5 w-1.5 rounded-full bg-mira-blue"
              animate={{ y: [0, -3, 0], opacity: [0.35, 1, 0.35] }}
              transition={{ duration: 0.9, repeat: Infinity, delay: i * 0.15, ease: 'easeInOut' }}
            />
          ),
        )}
      </span>
      <p role="status" className="text-[15px] font-medium">
        Lendo sua nota…
        {seconds >= SHOW_TIME_AFTER_S && (
          <span aria-hidden="true" className="tabular-nums text-mira-muted">
            {' · '}
            {elapsedText(seconds)}
          </span>
        )}
      </p>
      <p className="max-w-xs text-sm text-mira-muted">
        Pode fechar: eu continuo lendo. Depois ela fica em Cérebro › Financeiro para você conferir.
      </p>
    </div>
  )
}

function PlanBarrier({ onDone }: { onDone: () => void }) {
  return (
    <div className="mt-2 space-y-4">
      <p className="flex items-start gap-2 text-[15px] text-slate-700">
        <Lock size={16} aria-hidden="true" className="mt-1 shrink-0 text-mira-muted" />
        Ler notas fiscais faz parte do plano Pro. Eu leio o XML na hora e, com a IA, foto e PDF também.
      </p>
      <Link to="/planos?plano=pro" onClick={onDone} className={`${primary} w-full sm:w-auto`}>
        Conhecer o Pro
      </Link>
    </div>
  )
}

function ReadError({ error, onPick, demo }: { error: ApiError; onPick: () => void; demo: boolean }) {
  const calm = isRateLimited(error) || error.status === 503
  return (
    <div className="mt-2 space-y-4">
      <p
        role="alert"
        className={`rounded-xl px-4 py-3 text-sm ${calm ? 'bg-luvela-atencao-fundo text-luvela-atencao-texto ring-1 ring-luvela-atencao-grafico/30' : 'bg-red-50 text-red-700'}`}
      >
        {error.message}
      </p>
      <div className="flex flex-wrap gap-2">
        {error.status === 402 ? (
          <Link to="/planos?plano=pro" className={primary}>
            Conhecer o Pro
          </Link>
        ) : (
          <button type="button" onClick={onPick} className={primary}>
            {demo && error.message === NEEDS_AI ? 'Enviar o XML' : 'Enviar outro arquivo'}
          </button>
        )}
      </div>
    </div>
  )
}
