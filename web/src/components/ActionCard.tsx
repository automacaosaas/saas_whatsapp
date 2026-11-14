import { ArrowRight, Check, CircleAlert, Clock, Lock, ThumbsDown, ThumbsUp, Undo2 } from 'lucide-react'
import { motion } from 'motion/react'
import type { FormEvent } from 'react'
import { useEffect, useId, useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError, isRateLimited } from '../lib/api'
import { companyChanged } from '../lib/company'
import { EASE } from '../lib/motion'
import { describeWhen, moneyText, remindersChanged } from '../lib/reminders'
import { useStore } from '../lib/store'
import type { DismissReason, MessageFeedback, MiraAction, RequirementItem } from '../lib/types'

/*
 * As ações tipadas da Luvela dentro da conversa (F1.3). Quem decide e executa é o servidor; aqui só se mostra o que ele
 * disse que aconteceu, com uma decisão por cartão:
 * - recibo de uma linha do que já foi feito (anotar, lembrete, conta a pagar), com "Corrigir" e "Desfazer" quando dá;
 * - cartão de aprovação (N2) com uma linha do que está em jogo, o botão principal e "Agora não" (com o motivo de um
 *   toque, opcional, depois);
 * - o cartão "o que falta", calculado pelo servidor, com "Quero quando ficar pronto" quando algo chega em breve;
 * - "Abrir <tela>" como botão.
 * Nunca diz que algo foi enviado ou cobrado por conta própria: o único cartão que fala com um cliente (a resposta no
 * WhatsApp) só sai com o "Enviar" do dono, e o recibo é o que o servidor disse que aconteceu (enviado ou simulado).
 */

const asApiError = (err: unknown) => (err instanceof ApiError ? err : new ApiError(0, 'Algo deu errado. Tente de novo.'))

// O que o servidor respondeu por último sobre cada ação, enquanto o app está aberto: o cartão continua certo ao sair da
// conversa e voltar, sem esperar a conversa ser buscada de novo. Recarregar a página começa do que o servidor mandar.
const latest = new Map<string, MiraAction>()
const listeners = new Set<() => void>()
// Cartões descartados agora, nesta sessão: só eles oferecem o motivo (depois de recarregar, não pergunta de novo).
const dismissedHere = new Set<string>()

function remember(action: MiraAction) {
  latest.set(action.id, action)
  listeners.forEach((listener) => listener())
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

/** Até onde a ação andou (criada, feita, decidida, desfeita): a mais adiantada é a que vale. */
function stamp(action: MiraAction) {
  return Math.max(
    ...[action.createdAt, action.executedAt, action.decidedAt, action.undoneAt].map((at) => (at ? Date.parse(at) : 0)),
  )
}

/** A versão mais nova da ação: a da conversa, ou a que o servidor devolveu depois de um toque aqui. */
function useLatest(action: MiraAction): MiraAction {
  const known = useSyncExternalStore(subscribe, () => latest.get(action.id))
  // A conversa buscada de novo pode trazer algo decidido em outra aba; empate fica com a resposta do toque (corrigir
  // muda o recibo sem mudar as datas).
  return known && stamp(known) >= stamp(action) ? known : action
}

const brainTypes = new Set(['remember_fact', 'correct_fact', 'forget_fact'])
// Recibos de anotações já vistos nesta sessão: a primeira vez, o Cérebro da tela é buscado de novo (a Luvela mudou algo
// lá pela conversa). Um pedido só, mesmo com vários recibos na tela.
const brainSynced = new Set<string>()
let brainTimer: ReturnType<typeof setTimeout> | undefined

function syncBrainSoon(refresh: () => Promise<void>) {
  if (brainTimer) return
  brainTimer = setTimeout(() => {
    brainTimer = undefined
    void refresh()
  }, 0)
}

const reminderTypes = new Set(['create_reminder', 'create_payable'])
// Lembretes marcados pela conversa já avisados nesta sessão (a lista de Rotinas busca de novo uma vez por lembrete).
const remindersSynced = new Set<string>()

const pill = 'inline-flex min-h-11 items-center justify-center rounded-full px-4 text-sm'
const primary = `btn-primary ${pill} min-w-fit flex-1 sm:flex-none`
const secondary = `${pill} min-w-fit flex-1 font-medium text-slate-600 ring-1 ring-slate-200 transition-colors hover:bg-slate-100 hover:text-mira-ink disabled:pointer-events-none disabled:text-slate-400 sm:flex-none sm:ring-0`
const textButton =
  'inline-flex min-h-11 items-center font-medium text-mira-blue hover:underline disabled:pointer-events-none disabled:text-slate-400'

/** As ações de uma resposta da Luvela, na ordem em que vieram. */
export function ActionList({ actions }: { actions: MiraAction[] }) {
  const { refreshBrain } = useStore()
  useEffect(() => {
    const fresh = actions.filter((a) => brainTypes.has(a.type) && a.status === 'executed' && !brainSynced.has(a.id))
    if (!fresh.length) return
    fresh.forEach((a) => brainSynced.add(a.id))
    syncBrainSoon(refreshBrain)
  }, [actions, refreshBrain])
  // Um lembrete (ou conta a pagar) marcado pela conversa: a lista "Seus lembretes" aberta em Rotinas busca de novo.
  useEffect(() => {
    const fresh = actions.filter((a) => reminderTypes.has(a.type) && a.status === 'executed' && !remindersSynced.has(a.id))
    if (!fresh.length) return
    fresh.forEach((a) => remindersSynced.add(a.id))
    remindersChanged()
  }, [actions])
  return (
    <div className="mt-3 flex flex-col gap-2">
      {actions.map((action) => (
        <ActionCard key={action.id} action={action} />
      ))}
    </div>
  )
}

/** Uma ação: recibo, cartão de aprovação, "o que falta" ou o botão de abrir uma tela. */
export function ActionCard({ action: initial }: { action: MiraAction }) {
  const action = useLatest(initial)
  const root = useRef<HTMLDivElement>(null)

  // Quando o botão tocado some (o cartão vira recibo, "Desfeito"...), o foco vai para o que ficou no lugar.
  const shown = useRef(action.status)
  useLayoutEffect(() => {
    if (shown.current === action.status) return
    shown.current = action.status
    const active = document.activeElement
    if (active && active !== document.body && !root.current?.contains(active)) return
    root.current?.querySelector<HTMLElement>('[data-anchor]')?.focus({ preventScroll: true })
  }, [action.status])

  let body
  if (action.type === 'show_requirements' && action.status === 'executed') body = <Requirements action={action} />
  else if (action.type === 'open_screen' && action.status === 'executed') body = <OpenScreen action={action} />
  else if (action.status === 'pending' && action.level === 'N2') body = <Approval action={action} />
  else if (action.status === 'dismissed') {
    const reason = dismissedHere.has(action.id)
      ? async (picked: DismissReason) => {
          await api.decideAction(action.id, 'dismiss', picked)
        }
      : undefined
    body = <DismissedLine title={dismissedTitle(action)} onReason={reason} />
  } else body = <Receipt action={action} />

  return (
    <motion.div
      ref={root}
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: EASE }}
    >
      {body}
    </motion.div>
  )
}

// ---------- recibo de uma linha ----------

function undoneText(action: MiraAction) {
  const title = typeof action.payload.title === 'string' ? action.payload.title : ''
  if (action.type === 'create_reminder') return title ? `Lembrete desfeito: ${title}` : 'Lembrete desfeito'
  if (action.type === 'create_payable') return title ? `Conta a pagar desfeita: ${title}` : 'Conta a pagar desfeita'
  // Anotações não repetem o texto: desfazer tira de verdade (pode ser de um cliente).
  return action.receipt ?? 'Desfeito'
}

function Receipt({ action }: { action: MiraAction }) {
  const { refreshBrain, refreshNotices } = useStore()
  const [busy, setBusy] = useState<'undo' | 'correct' | null>(null)
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)
  const redacted = Boolean(action.result?.redacted)
  const correctable = action.status === 'executed' && action.canUndo && !redacted && brainTypes.has(action.type) && action.type !== 'forget_fact'

  const run = async (kind: 'undo' | 'correct', request: () => Promise<{ action: MiraAction }>) => {
    setBusy(kind)
    setError(null)
    try {
      remember((await request()).action)
      setEditing(false)
      if (brainTypes.has(action.type)) void refreshBrain()
      if (reminderTypes.has(action.type)) remindersChanged() // desfeito: sai da lista "Seus lembretes"
      void refreshNotices()
    } catch (err) {
      setError(asApiError(err))
    } finally {
      setBusy(null)
    }
  }

  if (action.status === 'failed') {
    return (
      <p role="status" className="flex items-start gap-1.5 text-sm text-luvela-atencao-texto">
        <CircleAlert size={16} aria-hidden="true" className="mt-0.5 shrink-0" />
        <span>
          <span className="font-medium">Não deu:</span> {action.error ?? 'não consegui fazer isso agora.'}
        </span>
      </p>
    )
  }
  if (action.status === 'undone') {
    return (
      <p data-anchor tabIndex={-1} className="flex items-start gap-1.5 text-sm text-mira-muted">
        <Undo2 size={16} aria-hidden="true" className="mt-0.5 shrink-0" />
        <span>{undoneText(action)}</span>
      </p>
    )
  }
  if (action.status !== 'executed') {
    return (
      <p role="status" className="flex items-center gap-1.5 text-sm text-mira-muted">
        <Clock size={16} aria-hidden="true" /> Fazendo…
      </p>
    )
  }

  return (
    <div>
      <div data-anchor tabIndex={-1} className="flex flex-wrap items-center gap-x-3 text-sm">
        <p className="flex min-w-0 items-start gap-1.5">
          <Check size={16} aria-hidden="true" className="mt-0.5 shrink-0 text-emerald-700" />
          <span className="font-medium text-emerald-700">{action.receipt}</span>
        </p>
        {correctable && !editing && (
          <button type="button" disabled={Boolean(busy)} onClick={() => setEditing(true)} className={textButton}>
            Corrigir
          </button>
        )}
        {action.canUndo && !editing && (
          <button
            type="button"
            disabled={Boolean(busy)}
            onClick={() => void run('undo', () => api.undoAction(action.id))}
            className={textButton}
          >
            {busy === 'undo' ? 'Desfazendo…' : 'Desfazer'}
          </button>
        )}
      </div>
      {editing && (
        <CorrectForm
          initial={typeof action.payload.text === 'string' ? action.payload.text : ''}
          busy={busy === 'correct'}
          onCancel={() => setEditing(false)}
          onSave={(text) => void run('correct', () => api.correctAction(action.id, text))}
        />
      )}
      {error && <CardError error={error} />}
    </div>
  )
}

const FACT_MAX = 500

function CorrectForm({
  initial,
  busy,
  onCancel,
  onSave,
}: {
  initial: string
  busy: boolean
  onCancel: () => void
  onSave: (text: string) => void
}) {
  const [text, setText] = useState(initial)
  const input = useRef<HTMLInputElement>(null)
  const id = useId()
  useEffect(() => {
    input.current?.focus()
    input.current?.select()
  }, [])
  const clean = text.trim()
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (clean && clean !== initial.trim()) onSave(clean)
    else onCancel()
  }
  return (
    <form onSubmit={submit} className="mt-2 flex flex-col gap-2 rounded-2xl bg-slate-50 p-3">
      <label htmlFor={id} className="text-xs font-medium text-mira-muted">
        Como fica certo?
      </label>
      <input
        id={id}
        ref={input}
        value={text}
        maxLength={FACT_MAX}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Escape') {
            e.preventDefault()
            onCancel()
          }
        }}
        className="min-h-11 w-full rounded-xl bg-white px-3 text-base ring-1 ring-slate-200 focus:outline-none focus:ring-2 focus:ring-mira-blue sm:text-sm"
      />
      <div className="flex flex-wrap items-center gap-2">
        <button type="submit" disabled={busy || !clean} className={primary}>
          {busy ? 'Salvando…' : 'Salvar'}
        </button>
        <button type="button" disabled={busy} onClick={onCancel} className={secondary}>
          Cancelar
        </button>
      </div>
    </form>
  )
}

// ---------- cartão de aprovação (N2) ----------

const LAYER_NAMES: Record<string, string> = {
  identity: 'Identidade',
  channels: 'Canais',
  customers: 'Clientes',
  finance: 'Financeiro',
}

const textOf = (action: MiraAction, field: string) =>
  typeof action.payload[field] === 'string' ? (action.payload[field] as string) : ''

/** "2026-11-14T09:00" (hora de Brasília, como o servidor guarda no pedido) em "sáb., 14 nov, 9h". */
function dueText(action: MiraAction): string {
  const raw = textOf(action, 'dueAt')
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(raw)) return ''
  const date = new Date(`${raw}:00-03:00`)
  return Number.isNaN(date.getTime()) ? '' : describeWhen(date, new Date())
}

type CardText = {
  question: string
  detail?: string
  stake?: string
  accept: string
  busy?: string
  // O texto que vai para um cliente sai com as quebras de linha: o cartão mostra o mesmo desenho que ele recebe.
  keepLines?: boolean
  // Até quando o WhatsApp aceita texto livre (ISO). Só informa: quem decide se ainda dá é o servidor.
  windowClosesAt?: string
}

/**
 * O que o cartão diz, por tipo: a pergunta, o que está em jogo (o texto exato que entra ou sai) e o botão. Os
 * cartões de anotar, corrigir, apagar, lembrete e conta a pagar aparecem quando a Luvela precisa do seu ok: apagar
 * sempre; dado de pagamento sempre; e o que não saiu das suas palavras naquela conversa.
 */
function cardOf(action: MiraAction): CardText {
  const layer = LAYER_NAMES[textOf(action, 'layer')] ?? ''
  const amount = typeof action.payload.amountCents === 'number' ? moneyText(action.payload.amountCents) : ''
  const payee = textOf(action, 'payee')
  const when = dueText(action)
  switch (action.type) {
    case 'confirm_segment':
      return {
        question: questionOf(action),
        stake: 'Isso muda as perguntas e as sugestões que eu faço para a sua empresa.',
        accept: 'Sim, acertou',
      }
    case 'forget_fact':
      return {
        question: 'Apagar esta informação do Cérebro?',
        detail: textOf(action, 'match'),
        stake: 'Ela sai de vez do Cérebro e também das conversas, recibos e avisos onde aparecia. Não dá para desfazer.',
        accept: 'Apagar',
      }
    case 'remember_fact':
      return {
        question: layer ? `Anotar em ${layer}?` : 'Anotar no Cérebro?',
        detail: textOf(action, 'text'),
        stake:
          textOf(action, 'layer') === 'customers'
            ? 'Confira antes. Fica só entre nós: não aparece para clientes.'
            : 'Confira antes. Depois de anotado, vale como informação sua e pode aparecer nas respostas para clientes.',
        accept: 'Anotar',
      }
    case 'correct_fact':
      return {
        question: 'Corrigir no Cérebro?',
        detail: `${textOf(action, 'match')} → ${textOf(action, 'text')}`,
        stake: 'Confira antes. A versão antiga fica no histórico.',
        accept: 'Corrigir',
      }
    case 'create_reminder':
      return {
        question: 'Marcar este lembrete?',
        detail: [textOf(action, 'title'), when].filter(Boolean).join(' · '),
        stake: 'Na hora marcada, o aviso aparece aqui no app.',
        accept: 'Marcar',
      }
    case 'create_payable':
      return {
        question: 'Marcar esta conta a pagar?',
        detail: [textOf(action, 'title'), amount, payee ? `para ${payee}` : '', when].filter(Boolean).join(' · '),
        stake: 'Eu só lembro você na hora marcada: não pago nada.',
        accept: 'Marcar',
      }
    case 'whatsapp_reply': {
      // A resposta que eu preparei para um cliente: só sai com o "Enviar", e sai exatamente este texto.
      const customer = textOf(action, 'customerLabel') || 'o cliente'
      const quote = textOf(action, 'customerText')
      return {
        question: `Enviar esta resposta para ${customer}?`,
        detail: textOf(action, 'text'),
        stake: quote ? `${customer} escreveu: “${quote}”. ${routeOf(action)}` : routeOf(action),
        accept: 'Enviar',
        busy: 'Enviando…',
        keepLines: true,
        windowClosesAt: textOf(action, 'windowClosesAt') || undefined,
      }
    }
    default:
      return { question: questionOf(action), accept: 'Pode fazer' }
  }
}

/**
 * Por onde a resposta sai. No modo simulado (o servidor diz em `simulated`, quando o cartão nasce), nada sai: o cartão
 * não pode prometer o número de teste nem o da empresa.
 */
function routeOf(action: MiraAction): string {
  if (action.payload.simulated === true) return 'Modo simulado: ao enviar, nada sai de verdade.'
  return textOf(action, 'mode') === 'test' ? 'Sai pelo número de teste do WhatsApp.' : 'Sai pelo WhatsApp da empresa.'
}

function questionOf(action: MiraAction): string {
  if (typeof action.payload.question === 'string') return action.payload.question
  return action.receipt ?? 'Posso fazer isso?'
}

/** O título do cartão descartado: a pergunta e, quando há, o texto exato que estava em jogo. */
function dismissedTitle(action: MiraAction): string {
  if (action.type === 'confirm_segment') return questionOf(action)
  const card = cardOf(action)
  return card.detail ? `${card.question} ${card.detail}` : card.question
}

function Approval({ action }: { action: MiraAction }) {
  const { refreshBrain, refreshNotices } = useStore()
  const [busy, setBusy] = useState<'accept' | 'dismiss' | null>(null)
  const [error, setError] = useState<ApiError | null>(null)

  const decide = async (decision: 'accept' | 'dismiss') => {
    setBusy(decision)
    setError(null)
    try {
      const { action: decided } = await api.decideAction(action.id, decision)
      if (decision === 'dismiss') dismissedHere.add(decided.id)
      remember(decided)
      // "Sim, acertou" mudou o ramo: os Primeiros passos do Início e o "Tipo de negócio" do Cérebro mostram o novo já.
      if (decided.type === 'confirm_segment' && decided.status === 'executed') companyChanged()
      // Aprovado: o Cérebro e a lista de lembretes abertos na tela buscam de novo (a Luvela anotou, corrigiu ou apagou).
      if (decided.status === 'executed' && brainTypes.has(decided.type)) void refreshBrain()
      if (decided.status === 'executed' && reminderTypes.has(decided.type)) remindersChanged()
      void refreshNotices()
    } catch (err) {
      const e = asApiError(err)
      // Já decidida em outro lugar: o cartão some do jeito que ficou (a conversa é buscada de novo ao abrir).
      setError(e)
    } finally {
      setBusy(null)
    }
  }

  const card = cardOf(action)
  const danger = action.type === 'forget_fact'
  return (
    <div className="overflow-hidden rounded-2xl bg-white shadow-soft ring-1 ring-black/10">
      <div className={`border-l-4 px-4 py-3 ${danger ? 'border-red-500 bg-red-50' : 'border-mira-ink bg-mira-ink/[.04]'}`}>
        <p className="text-sm font-semibold">{card.question}</p>
        {card.detail && (
          <p className={`mt-1 text-sm text-slate-800 [overflow-wrap:anywhere] ${card.keepLines ? 'whitespace-pre-wrap' : ''}`}>
            <q>{card.detail}</q>
          </p>
        )}
      </div>
      <div className="border-t border-slate-100 px-4 py-3">
        {card.stake && <p className="mb-2.5 text-xs text-mira-muted">{card.stake}</p>}
        {card.windowClosesAt && <WindowDeadline closesAt={card.windowClosesAt} />}
        {busy === 'accept' ? (
          <p data-anchor tabIndex={-1} role="status" className="flex min-h-11 items-center text-sm font-medium text-mira-muted">
            {card.busy ?? (danger ? 'Apagando…' : 'Salvando…')}
          </p>
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              data-anchor
              disabled={Boolean(busy)}
              onClick={() => void decide('accept')}
              className={danger ? `btn-danger ${pill} min-w-fit flex-1 sm:flex-none` : primary}
            >
              {card.accept}
            </button>
            <button type="button" disabled={Boolean(busy)} onClick={() => void decide('dismiss')} className={secondary}>
              Agora não
            </button>
          </div>
        )}
        {error && <CardError error={error} />}
      </div>
    </div>
  )
}

// "sáb., 18:00", no fuso de São Paulo (o mesmo dos contadores e dos lembretes), em qualquer aparelho.
const WINDOW_TIME = new Intl.DateTimeFormat('pt-BR', {
  weekday: 'short',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'America/Sao_Paulo',
})
// O setTimeout do navegador não espera mais que isso (uns 24 dias); a janela tem 24 horas, mas fica o limite.
const MAX_DELAY = 2 ** 31 - 1

/**
 * Até quando dá para responder por aqui (a janela de 24 horas do WhatsApp) e, passado o prazo, que ela fechou. O cartão
 * aberto troca a frase sozinho na hora. O botão continua: o servidor é quem confere a janela e recusa, se for o caso.
 */
function WindowDeadline({ closesAt }: { closesAt: string }) {
  const closes = /^\d{4}-\d{2}-\d{2}T/.test(closesAt) ? Date.parse(closesAt) : Number.NaN
  const [now, setNow] = useState(Date.now)
  useEffect(() => {
    if (Number.isNaN(closes)) return
    let timer: ReturnType<typeof setTimeout> | undefined
    const wait = (from: number) => Math.min(Math.max(closes - from, 50), MAX_DELAY)
    const check = () => {
      const current = Date.now()
      setNow(current)
      // O relógio pode disparar um pouco antes: confere de novo em vez de ficar parado.
      if (current < closes) timer = setTimeout(check, wait(current))
    }
    if (Date.now() < closes) timer = setTimeout(check, wait(Date.now()))
    return () => clearTimeout(timer)
  }, [closes])

  if (Number.isNaN(closes)) return null
  if (now >= closes) {
    return (
      <p className="mb-2.5 flex items-start gap-1.5 text-xs font-medium text-luvela-atencao-texto">
        <Clock size={14} aria-hidden="true" className="shrink-0" />
        <span>A janela de 24 horas fechou: responda pelo celular.</span>
      </p>
    )
  }
  return (
    <p className="mb-2.5 flex items-start gap-1.5 text-xs text-mira-muted">
      <Clock size={14} aria-hidden="true" className="shrink-0" />
      <span>Dá para responder por aqui até {WINDOW_TIME.format(closes)}.</span>
    </p>
  )
}

/** Depois do "Agora não", um card só com o título apagado e o motivo opcional de um toque. */
export function DismissedLine({ title, onReason }: { title?: string; onReason?: (reason: DismissReason) => Promise<void> }) {
  return (
    <div data-anchor tabIndex={-1} className="text-sm">
      <p className="flex items-baseline gap-3">
        {title && <span className="min-w-0 flex-1 font-medium text-mira-muted">{title}</span>}
        <span className="shrink-0 text-xs font-medium text-mira-muted">Descartado</span>
      </p>
      {onReason && <DismissReasons onPick={onReason} />}
    </div>
  )
}

const REASONS: { id: DismissReason; label: string }[] = [
  { id: 'wrong', label: 'Está errado' },
  { id: 'already_doing', label: 'Já faço isso' },
  { id: 'not_needed', label: 'Não preciso' },
]

/** O motivo de um toque, opcional, depois do "Agora não". Só o código vai para o servidor. */
export function DismissReasons({ onPick }: { onPick: (reason: DismissReason) => Promise<void> }) {
  const [state, setState] = useState<'idle' | 'sending' | 'sent' | 'failed'>('idle')
  const group = useId()
  const thanks = useRef<HTMLParagraphElement>(null)
  // Os botões somem com o "obrigada": o foco, que estava no motivo tocado, vai para a frase que ficou no lugar.
  useFocusWhenSwapped(state === 'sent', thanks)
  if (state === 'sent') {
    return (
      <p ref={thanks} tabIndex={-1} role="status" className="mt-1 text-xs text-mira-muted focus:outline-none">
        Obrigada, anotei o motivo.
      </p>
    )
  }
  return (
    <div role="group" aria-labelledby={group} className="mt-1 flex flex-wrap items-center gap-x-2">
      <span id={group} className="text-xs text-mira-muted">
        Quer me dizer por quê?
      </span>
      {REASONS.map((reason) => (
        <button
          key={reason.id}
          type="button"
          disabled={state === 'sending'}
          onClick={() => {
            setState('sending')
            onPick(reason.id)
              .then(() => setState('sent'))
              .catch(() => setState('failed'))
          }}
          className="inline-flex min-h-11 items-center rounded-full px-2 text-xs font-medium text-mira-blue hover:underline disabled:text-slate-400"
        >
          {reason.label}
        </button>
      ))}
      {state === 'failed' && (
        <span role="alert" className="text-xs text-luvela-atencao-texto">
          Não consegui guardar agora.
        </span>
      )}
    </div>
  )
}

/**
 * Quando `swapped` passa a valer (o botão tocado sumiu e uma frase ficou no lugar), o foco vai para a frase, em vez de
 * cair no começo da página. Quem já está em outro lugar (escrevendo na caixa, por exemplo) continua onde está.
 */
function useFocusWhenSwapped(swapped: boolean, target: { current: HTMLElement | null }) {
  const before = useRef(swapped)
  useLayoutEffect(() => {
    const changed = swapped && !before.current
    before.current = swapped
    if (!changed) return
    const active = document.activeElement
    if (!active || active === document.body) target.current?.focus({ preventScroll: true })
  }, [swapped, target])
}

// ---------- "o que falta" ----------

function asItems(value: unknown): RequirementItem[] {
  return Array.isArray(value) ? (value as RequirementItem[]) : []
}

function Requirements({ action }: { action: MiraAction }) {
  const result = action.result ?? {}
  const items = asItems(result.items)
  const goal = typeof result.goal === 'string' ? result.goal : 'isso'
  const known = result.known !== false
  const summary = typeof result.summary === 'string' ? result.summary : null
  const soon = items.some((item) => item.status === 'soon') || !known
  const [interested, setInterested] = useState(Boolean(result.interested))
  const [error, setError] = useState<ApiError | null>(null)
  const [busy, setBusy] = useState(false)
  const title = useId()
  const noted = useRef<HTMLParagraphElement>(null)
  // "Quero quando ficar pronto" some com o toque: o foco vai para o "Anotei que você quer isso…".
  useFocusWhenSwapped(interested, noted)

  const want = async () => {
    setBusy(true)
    setError(null)
    try {
      remember((await api.actionInterest(action.id)).action)
      setInterested(true)
    } catch (err) {
      setError(asApiError(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section aria-labelledby={title} className="rounded-2xl bg-white px-4 py-3 ring-1 ring-slate-200">
      <h3 id={title} className="text-sm font-semibold">
        {known ? `Para ${goal}` : `Ainda não sei fazer isso: ${goal}`}
      </h3>
      {items.length > 0 && (
        <ul className="mt-1 divide-y divide-slate-100">
          {items.map((item) => (
            <li key={item.id} className="flex min-h-11 flex-wrap items-center justify-between gap-x-3 py-1 text-sm">
              <span className="text-slate-800">{item.label}</span>
              <RequirementStatus item={item} />
            </li>
          ))}
        </ul>
      )}
      {summary && <p className="mt-1 text-xs text-mira-muted">{summary}</p>}
      {known && items.length === 0 && <p className="mt-1 text-sm text-mira-muted">Nada falta: já dá para fazer.</p>}
      {soon && (
        <div className="mt-2">
          {interested ? (
            <p ref={noted} data-anchor tabIndex={-1} role="status" className="text-xs text-mira-muted">
              Anotei que você quer isso. A equipe da Luvela usa esses pedidos para decidir o que vem primeiro.
            </p>
          ) : (
            <button type="button" data-anchor disabled={busy} onClick={() => void want()} className={secondary}>
              Quero quando ficar pronto
            </button>
          )}
        </div>
      )}
      {error && <CardError error={error} />}
    </section>
  )
}

function RequirementStatus({ item }: { item: RequirementItem }) {
  if (item.status === 'ok') {
    return (
      <span className="inline-flex items-center gap-1 font-medium text-emerald-700">
        <Check size={14} aria-hidden="true" /> Pronto
      </span>
    )
  }
  if (item.status === 'soon') {
    return <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">Em breve</span>
  }
  const label = item.status === 'plan' ? 'Ver planos' : 'Resolver agora'
  return (
    <span className="flex flex-wrap items-center gap-x-2 text-xs text-mira-muted">
      {item.status === 'plan' && <Lock size={12} aria-hidden="true" />}
      {item.detail}
      {item.href && (
        <Link to={item.href} className="inline-flex min-h-11 items-center font-medium text-mira-blue hover:underline">
          {label}
          <span className="sr-only">: {item.label}</span>
        </Link>
      )}
    </span>
  )
}

// ---------- abrir uma tela ----------

function OpenScreen({ action }: { action: MiraAction }) {
  const path = typeof action.result?.path === 'string' ? action.result.path : null
  const title = typeof action.result?.title === 'string' ? action.result.title : null
  if (!path || !title) return null
  return (
    <Link
      to={path}
      className="inline-flex min-h-11 items-center gap-1.5 rounded-full px-4 text-sm font-medium text-mira-ink ring-1 ring-slate-200 transition-colors hover:bg-slate-100"
    >
      Abrir {title}
      <ArrowRight size={14} aria-hidden="true" />
    </Link>
  )
}

// ---------- respostas rápidas e "útil / não ajudou" ----------

/** Até 3 respostas para tocar, no lugar de escrever. Tocar manda o texto como se o dono tivesse escrito. */
export function QuickReplies({ suggestions, onPick }: { suggestions: string[]; onPick: (text: string) => void }) {
  if (!suggestions.length) return null
  return (
    <div role="group" aria-label="Respostas rápidas" className="mt-3 flex flex-wrap gap-2">
      {suggestions.slice(0, 3).map((text) => (
        <button
          key={text}
          type="button"
          onClick={() => onPick(text)}
          className="inline-flex min-h-11 items-center rounded-full bg-white px-4 text-sm font-medium text-mira-ink ring-1 ring-mira-ink/20 transition-colors hover:bg-mira-ink/5"
        >
          {text}
        </button>
      ))}
    </div>
  )
}

// O último toque de cada resposta nesta sessão (o servidor guarda o último também).
const feedbackGiven = new Map<string, MessageFeedback | null>()

/** "Útil / não ajudou": dois botões pequenos, com alvo de 44 px. O último toque vale; tocar de novo não muda nada. */
export function FeedbackButtons({
  threadId,
  messageId,
  value,
}: {
  threadId: string
  messageId: string
  value: MessageFeedback | null
}) {
  const [current, setCurrent] = useState<MessageFeedback | null>(() =>
    feedbackGiven.has(messageId) ? (feedbackGiven.get(messageId) ?? null) : value,
  )
  const [failed, setFailed] = useState(false)
  // O "obrigada" aparece só logo depois do toque, não em toda resposta já avaliada ao abrir a conversa.
  const [justGave, setJustGave] = useState(false)

  const give = (next: MessageFeedback) => {
    if (next === current) return
    const before = current
    setCurrent(next)
    setFailed(false)
    setJustGave(true)
    feedbackGiven.set(messageId, next)
    api.messageFeedback(threadId, messageId, next).catch(() => {
      feedbackGiven.set(messageId, before)
      setCurrent(before)
      setJustGave(false)
      setFailed(true)
    })
  }

  const button = (kind: MessageFeedback, label: string, Icon: typeof ThumbsUp) => (
    <button
      type="button"
      aria-label={label}
      aria-pressed={current === kind}
      onClick={() => give(kind)}
      className={`inline-flex h-11 w-11 items-center justify-center rounded-full transition-colors hover:bg-slate-100 ${
        current === kind ? 'text-mira-ink' : 'text-slate-500 hover:text-slate-700'
      }`}
    >
      <Icon size={16} aria-hidden="true" fill={current === kind ? 'currentColor' : 'none'} />
    </button>
  )

  return (
    <div role="group" aria-label="Esta resposta ajudou?" className="-ml-3 mt-1 flex items-center">
      {button('useful', 'Útil', ThumbsUp)}
      {button('not_useful', 'Não ajudou', ThumbsDown)}
      {current && justGave && (
        <span role="status" className="ml-1 text-xs text-mira-muted">
          {current === 'useful' ? 'Que bom!' : 'Obrigada por avisar.'}
        </span>
      )}
      {failed && (
        <span role="alert" className="ml-1 text-xs text-luvela-atencao-texto">
          Não consegui guardar agora.
        </span>
      )}
    </div>
  )
}

function CardError({ error }: { error: ApiError }) {
  return (
    <p role="alert" className={`mt-2 text-sm ${isRateLimited(error) ? 'text-luvela-atencao-texto' : 'text-red-600'}`}>
      {error.message}
      {error.status === 402 && (
        <>
          {' '}
          <Link to="/planos" className="inline-flex min-h-11 items-center font-semibold underline">
            Ver planos
          </Link>
        </>
      )}
    </p>
  )
}
