import { BellRing, CircleCheck, Eye, Info, Lightbulb, Moon, PartyPopper, Sparkles, TriangleAlert, Wallet, X } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useId, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import type { ApiError } from '../lib/api'
import { visibleNotices } from '../lib/firstSteps'
import { EASE } from '../lib/motion'
import { asApiError, completeReminder, doneReceipt, isGone, snoozeReceipt, snoozeReminder } from '../lib/reminders'
import { useStore } from '../lib/store'
import { timeAgo } from '../lib/time'
import type { LearningNoticeKind, Notice, NoticeSeverity, Reminder } from '../lib/types'
import { useNow } from '../lib/useNow'
import { SnoozeOptions } from './SnoozeOptions'

/** Quantos avisos aparecem antes do "Ver mais". */
const VISIBLE = 3

const tones: Record<NoticeSeverity, { icon: LucideIcon; label: string }> = {
  warning: { icon: TriangleAlert, label: 'Atenção' },
  tip: { icon: Lightbulb, label: 'Dica' },
  info: { icon: Info, label: 'Para você saber' },
  success: { icon: PartyPopper, label: 'Boa notícia' },
}

// Os avisos do aprendizado têm ícone próprio (a lua da conferência da manhã, o brilho do resumo da semana); a cor e o
// rótulo para o leitor de tela continuam os da severidade.
const learningIcons: Record<LearningNoticeKind, LucideIcon> = { sleep_review: Moon, weekly_summary: Sparkles }
const iconOf = (kind: string): LucideIcon | undefined => learningIcons[kind as LearningNoticeKind]

const itemMotion = {
  initial: { opacity: 0, y: 8 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.3, ease: EASE } },
  exit: { opacity: 0, x: 24, transition: { duration: 0.2, ease: EASE } },
}

// Só a primeira linha (a de que o resumo fala) tem o botão escuro; nas outras, a ação é uma pílula discreta.
const strongAction = 'btn-primary min-h-11 px-4 text-sm'
const softAction = 'btn-secondary min-h-11 px-4 text-sm'

// Só um caminho do próprio app vira botão ("//site" levaria para outro endereço).
const appPath = (href: string | null): href is string => href !== null && /^\/(?!\/)/.test(href)

const FAILED_TEXT = 'Não consegui verificar agora. Tento de novo em 1 minuto.'
const GONE_TEXT = 'Esse lembrete já tinha saído da lista.'

/**
 * Um aviso resolvido aqui ("Feito" ou "Adiar") some na hora, até o servidor confirmar. Quando o mesmo aviso volta (o
 * lembrete venceu de novo), ele chega com outra data de criação e aparece normalmente.
 */
const handledKey = (n: Notice) => `${n.id}@${n.createdAt}`

interface Receipt {
  id: string
  text: string
}

interface Props {
  className?: string
  /**
   * Mostra o resumo da Luvela no painel. No Início ele fica no topo, sob a saudação (IN2), então o padrão é não repetir;
   * a folha de avisos, aberta de outras telas, pode pedir.
   */
  showBrief?: boolean
  /**
   * O cartão "Primeiros passos" está no Início (só o Início manda): os avisos de primeiro uso saem, e nenhum botão
   * daqui fica escuro.
   */
  firstSteps?: boolean
}

/**
 * "A Luvela está de olho": os avisos abertos numa lista calma, na ordem do resumo (o servidor já manda assim), com uma
 * ação por aviso e "Ver mais" depois de 3. O aviso de um lembrete tem "Feito" e "Adiar" com horários exatos.
 */
export function NoticeFeed({ className = '', showBrief = false, firstSteps = false }: Props) {
  const { watch, noticesFailed, dismissNotice, refreshNotices } = useStore()
  // "verifiquei há 2 min" continua certo entre uma verificação e a próxima.
  const now = useNow(Boolean(watch))
  const root = useRef<HTMLElement>(null)
  const [expanded, setExpanded] = useState(false)
  const [handled, setHandled] = useState<ReadonlySet<string>>(() => new Set())
  const [receipts, setReceipts] = useState<Receipt[]>([])
  // O botão tocado some (o aviso foi resolvido ou dispensado): o foco vai para o que ficou no lugar.
  const pendingFocus = useRef<string | null>(null)
  useEffect(() => {
    const selector = pendingFocus.current
    if (!selector) return
    pendingFocus.current = null
    const panel = root.current
    const active = document.activeElement
    // Quem já está em outro lugar (escrevendo na caixa, por exemplo) continua onde está.
    const here = !active || active === document.body || Boolean(panel?.contains(active))
    if (panel && here) panel.querySelector<HTMLElement>(selector)?.focus({ preventScroll: true })
  })

  // Painel claro e opaco: embaixo dele o degradê já é azul, e texto direto nele perderia contraste.
  const panelClass = `w-full max-w-2xl rounded-3xl bg-white/90 p-3 shadow-float ring-1 ring-black/5 backdrop-blur-xl sm:p-4 ${className}`

  if (!watch) {
    // Antes da primeira resposta: o mesmo painel, com linhas "respirando" (ou o aviso de que não deu para verificar).
    return (
      <section aria-labelledby="watch-title" aria-busy={!noticesFailed} className={panelClass}>
        <WatchTitle status={noticesFailed ? null : 'verificando…'} />
        {noticesFailed ? (
          <p className="mt-1 px-1 text-sm text-mira-muted">{FAILED_TEXT}</p>
        ) : (
          <div className="mt-2 space-y-2 px-1 pb-1" aria-hidden="true">
            <span className="block h-3 w-4/5 animate-pulse rounded-full bg-slate-200 motion-reduce:animate-none" />
            <span className="block h-3 w-3/5 animate-pulse rounded-full bg-slate-200 motion-reduce:animate-none" />
          </div>
        )}
      </section>
    )
  }

  // Com o cartão "Primeiros passos" na tela, os avisos de primeiro uso saem (ele já pede o mesmo) e nenhum botão daqui
  // fica escuro: o botão forte do Início é o do passo da vez.
  const rows = visibleNotices(watch.notices, firstSteps).filter((n) => !handled.has(handledKey(n)))
  const shown = expanded ? rows : rows.slice(0, VISIBLE)
  const rest = rows.length - shown.length

  const settle = (n: Notice, text: string) => {
    setHandled((all) => new Set(all).add(handledKey(n)))
    const id = `${n.id}-${Date.now()}`
    setReceipts((list) => [{ id, text }, ...list].slice(0, VISIBLE))
    pendingFocus.current = `[data-receipt="${id}"]`
    void refreshNotices()
  }

  const dismiss = (n: Notice) => {
    const at = rows.findIndex((x) => x.id === n.id)
    const next = rows[at + 1] ?? rows[at - 1]
    pendingFocus.current = next ? `[data-notice="${next.id}"]` : receipts.length ? '[data-receipt]' : '[data-all-good]'
    void dismissNotice(n.id)
  }

  const showAll = () => {
    pendingFocus.current = `[data-notice="${rows[VISIBLE]?.id}"]`
    setExpanded(true)
  }

  return (
    <motion.section
      ref={root}
      aria-labelledby="watch-title"
      className={panelClass}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: EASE }}
    >
      <WatchTitle status={`verifiquei ${timeAgo(watch.checkedAt, now)}`} />
      {noticesFailed && <p className="mt-1 px-1 text-xs text-mira-muted">{FAILED_TEXT}</p>}
      {showBrief && rows.length > 0 && <p className="mt-1 px-1 text-[15px] leading-relaxed text-slate-700">{watch.brief}</p>}

      <ul className="relative mt-1 divide-y divide-slate-100">
        <AnimatePresence initial={false} mode="popLayout">
          {receipts.map((r) => (
            <motion.li key={r.id} data-receipt={r.id} tabIndex={-1} layout {...itemMotion} className="flex items-center gap-3 px-1 py-3">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
                <CircleCheck size={19} aria-hidden="true" />
              </span>
              <p className="min-w-0 flex-1 text-sm text-slate-700">{r.text}</p>
            </motion.li>
          ))}
          {rows.length === 0 ? (
            <motion.li key="all-good" data-all-good tabIndex={-1} layout {...itemMotion} className="flex items-center gap-3 px-1 py-3">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
                <CircleCheck size={19} aria-hidden="true" />
              </span>
              <p className="min-w-0 flex-1 text-sm">
                <span className="font-semibold">Tudo certo por aqui.</span>{' '}
                <span className="text-mira-muted">Sigo de olho e te aviso quando algo precisar de você.</span>
              </p>
            </motion.li>
          ) : (
            shown.map((n, i) => (
              // A linha é o filho direto da animação (o popLayout mede o elemento); o conteúdo vem do NoticeRow.
              <motion.li key={n.id} data-notice={n.id} tabIndex={-1} layout {...itemMotion} className="flex gap-3 py-3 pl-1">
                <NoticeRow
                  notice={n}
                  strong={i === 0 && !firstSteps}
                  onDismiss={() => dismiss(n)}
                  onSettled={(text) => settle(n, text)}
                />
              </motion.li>
            ))
          )}
        </AnimatePresence>
      </ul>
      {rest > 0 && (
        <button
          type="button"
          onClick={showAll}
          className="mt-1 inline-flex min-h-11 items-center rounded-full px-2 text-sm font-semibold text-mira-blue transition-colors hover:text-mira-ink"
        >
          Ver mais ({rest})
        </button>
      )}
    </motion.section>
  )
}

function WatchTitle({ status }: { status: string | null }) {
  return (
    <div className="flex items-center justify-between gap-3 px-1 pt-0.5">
      <h2 id="watch-title" className="flex items-center gap-2 text-sm font-semibold">
        <Eye size={16} className="text-mira-ink" aria-hidden="true" />
        A Luvela está de olho
      </h2>
      {status && <span className="shrink-0 text-xs text-mira-muted">{status}</span>}
    </div>
  )
}

interface RowProps {
  notice: Notice
  /** A primeira linha: a ação dela é o único botão escuro da lista. */
  strong: boolean
  onDismiss: () => void
  /** O aviso foi resolvido aqui; `text` é o recibo que fica no lugar dele. */
  onSettled: (text: string) => void
}

function NoticeRow({ notice: n, strong, onDismiss, onSettled }: RowProps) {
  const reminder = n.kind === 'reminder' ? (n.reminder ?? null) : null
  const tone = tones[n.severity] ?? tones.info
  const Icon = reminder ? (reminder.kind === 'payable' ? Wallet : BellRing) : (iconOf(n.kind) ?? tone.icon)
  const label = reminder ? (reminder.kind === 'payable' ? 'Conta a pagar' : 'Lembrete') : tone.label
  return (
    <>
      {/* Ícone neutro; o ocre de atenção só num aviso de atenção (um lembrete que chegou na hora também é um): nunca
          uma segunda luz quente ao lado da antena do robô. */}
      <span
        className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
          n.severity === 'warning' ? 'bg-luvela-atencao-fundo text-luvela-atencao-texto' : 'bg-slate-100 text-slate-600'
        }`}
      >
        <Icon size={19} aria-hidden="true" />
      </span>
      <div className="min-w-0 flex-1 pt-0.5">
        <p className="text-sm font-semibold">
          <span className="sr-only">{label}: </span>
          {n.title}
        </p>
        <p className="mt-0.5 line-clamp-2 text-sm leading-relaxed text-slate-600">{n.body}</p>
        {reminder ? (
          <ReminderActions reminder={reminder} strong={strong} onSettled={onSettled} />
        ) : (
          n.actionLabel &&
          appPath(n.actionHref) && (
            <Link to={n.actionHref} className={`mt-2.5 ${strong ? strongAction : softAction}`}>
              {n.actionLabel}
            </Link>
          )
        )}
      </div>
      {/*
        O aviso de um lembrete não tem o ×: "Feito" e "Adiar" já dizem o que acontece com ele. Dispensar calava o
        lembrete inteiro, e um lembrete que se repete não avisava mais nas próximas vezes.
      */}
      {!reminder && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label={`Dispensar aviso: ${n.title}`}
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-slate-500 transition-colors hover:bg-black/5 hover:text-mira-ink"
        >
          <X size={17} />
        </button>
      )}
    </>
  )
}

/** "Feito" (o principal) e "Adiar", que abre os horários ali mesmo, sem outra folha por cima. */
function ReminderActions({
  reminder,
  strong,
  onSettled,
}: {
  reminder: Reminder
  strong: boolean
  onSettled: (text: string) => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)
  const [snoozing, setSnoozing] = useState(false)
  const optionsId = useId()

  const run = async (work: () => Promise<string>) => {
    if (busy) return
    setBusy(true)
    setError(null)
    try {
      onSettled(await work())
    } catch (err) {
      const e = asApiError(err)
      // Já concluído ou apagado em outro lugar (outra aba, a tela Rotinas): só sai da lista, com o motivo.
      if (isGone(e)) onSettled(e.status === 404 ? GONE_TEXT : e.message)
      else setError(e)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <div className="mt-2.5 flex flex-wrap gap-2" aria-busy={busy || undefined}>
        <button
          type="button"
          disabled={busy}
          onClick={() => void run(async () => doneReceipt(await completeReminder(reminder), new Date()))}
          aria-label={`Feito: ${reminder.title}`}
          className={strong ? strongAction : softAction}
        >
          Feito
        </button>
        <button
          type="button"
          disabled={busy}
          aria-expanded={snoozing}
          aria-controls={optionsId}
          onClick={() => setSnoozing((open) => !open)}
          aria-label={`Adiar: ${reminder.title}`}
          className={softAction}
        >
          Adiar
        </button>
      </div>
      <div id={optionsId} hidden={!snoozing} className="mt-3">
        {snoozing && (
          <SnoozeOptions
            busy={busy}
            label={`Quando eu te lembro de novo de “${reminder.title}”`}
            onPick={(until) => void run(async () => snoozeReceipt(await snoozeReminder(reminder, until), new Date()))}
          />
        )}
      </div>
      {error && (
        <p role="alert" className="mt-2 text-sm text-red-700">
          {error.message}
        </p>
      )}
    </>
  )
}
