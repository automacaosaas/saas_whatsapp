import { ArrowRight, BellRing, CircleCheck, Clock, Info, Lock, PlugZap, Wallet, Zap } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { PromptBox } from '../components/PromptBox'
import type { PromptSubmitOptions } from '../components/PromptBox'
import { Sheet } from '../components/Sheet'
import { SnoozeOptions } from '../components/SnoozeOptions'
import { Stagger, StaggerItem } from '../components/Stagger'
import { ErrorAlert, PageHeader, Toggle } from '../components/ui'
import type { ApiError } from '../lib/api'
import { composerPaused } from '../lib/meter'
import { NEW_CHAT_PATH, newChatState } from '../lib/newChat'
import { hasPlan } from '../lib/plans'
import {
  asApiError,
  completeReminder,
  deleteReminder,
  doneReceipt,
  isGone,
  reminderDetails,
  reminderState,
  snoozeReceipt,
  snoozeReminder,
  useReminders,
} from '../lib/reminders'
import { useStore } from '../lib/store'
import { pickRoutineSuggestions } from '../lib/suggestions'
import type { Automation, Connector, Reminder } from '../lib/types'
import { useMiraScreen } from '../lib/useMiraScreen'
import { useNow } from '../lib/useNow'

interface Stopped {
  name: string
  /** A conexão ainda não existe (em breve): não há o que ligar agora. */
  comingSoon: boolean
}

/**
 * A rotina está parada quando a conexão de que o canal dela precisa não está ligada. Vale o que a tela sabe das
 * conexões, que muda na hora em que você desconecta; sem essa lista (não carregou), vale o que o servidor disse.
 */
function stoppedBy(routine: Automation, connectors: Connector[]): Stopped | null {
  const id = routine.connectorId ?? routine.blockedBy
  if (!id) return null
  const connector = connectors.find((c) => c.id === id)
  if (connector) return connector.connected ? null : { name: connector.name, comingSoon: connector.comingSoon }
  return routine.blockedBy ? { name: routine.channel || 'canal', comingSoon: false } : null
}

/**
 * Uma linha de estado só. Parada vem primeiro; senão, a agenda em palavras. Nunca "última" ou "próxima execução":
 * nada executa as rotinas ainda, e um horário inventado quebraria a confiança.
 */
function RoutineStatus({ routine, stopped }: { routine: Automation; stopped: Stopped | null }) {
  if (stopped) {
    return (
      <p className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs font-medium text-luvela-atencao-texto">
        <span className="flex items-center gap-1">
          <PlugZap size={13} aria-hidden="true" className="shrink-0" />
          Parada: o {stopped.name} {stopped.comingSoon ? 'ainda não está disponível' : 'não está conectado'}
        </span>
        {!stopped.comingSoon && (
          // A área de toque passa de 44 px sem mudar a linha (o ::before invisível, como no Toggle).
          <Link
            to="/conexoes"
            aria-label={`Conectar o ${stopped.name}`}
            className="relative font-semibold text-mira-blue underline-offset-2 before:absolute before:-inset-x-2 before:-inset-y-3.5 before:content-[''] hover:underline"
          >
            Conectar
          </Link>
        )}
      </p>
    )
  }
  const when = [routine.schedule, routine.channel].filter(Boolean).join(' · ')
  if (!when) return null
  return (
    <p className="mt-2 flex items-center gap-1 text-xs text-mira-muted">
      <Clock size={12} aria-hidden="true" className="shrink-0" /> {when}
    </p>
  )
}

export function Automations() {
  const { me, meter, automations, connectors, toggleAutomation } = useStore()
  // O mês encheu e a caixa virou o aviso: as ideias de um toque (que abrem um pedido no chat) saem até a lua nova.
  const paused = composerPaused(meter)
  const navigate = useNavigate()
  const [error, setError] = useState<Error | null>(null)

  // O pedido abre uma conversa nova; um áudio que virou texto vai marcado "por voz".
  const start = (text: string, options?: PromptSubmitOptions) =>
    navigate(NEW_CHAT_PATH, { state: newChatState(text, options) })

  const toggle = async (id: string, active: boolean) => {
    setError(null)
    try {
      await toggleAutomation(id, active)
    } catch (err) {
      setError(err instanceof Error ? err : new Error('Algo deu errado.'))
    }
  }

  return (
    <div className="scrollbar-thin h-full overflow-y-auto">
      {/* Espaço embaixo para o último lembrete rolar para cima da Íris, que flutua no canto. */}
      <div className="mx-auto max-w-3xl px-5 pb-28 pt-8">
        <PageHeader
          title="Rotinas"
          subtitle="Tarefas que eu vou cumprir sozinha, na hora certa. Para criar uma, é só me contar o que você quer."
        />

        {/* Igual ao aviso de Conexões: diz o que acontece hoje, até as rotinas rodarem de verdade. */}
        <p className="mb-4 flex items-start gap-2 rounded-2xl bg-mira-bg p-4 text-sm text-slate-600">
          <Info size={18} aria-hidden="true" className="mt-0.5 shrink-0 text-mira-blue" />
          Por enquanto eu guardo e organizo cada rotina aqui. Elas começam a rodar quando o WhatsApp estiver conectado de
          verdade.
        </p>

        {!hasPlan(me?.plan, 'pro') && (
          <Link
            to="/planos"
            className="group mb-4 flex items-center gap-3 rounded-2xl bg-mira-ink/[.04] p-4 ring-1 ring-mira-ink/10 transition-colors hover:bg-mira-ink/[.07]"
          >
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white text-mira-ink shadow-soft">
              <Lock size={18} aria-hidden="true" />
            </span>
            <span className="min-w-0 flex-1 text-sm">
              <span className="block font-semibold">Rotinas automáticas fazem parte do plano Pro</span>
              <span className="block text-mira-muted">Pode me contar a ideia agora: ela fica guardada na conversa para você aprovar depois.</span>
            </span>
            <ArrowRight size={17} aria-hidden="true" className="shrink-0 text-mira-ink transition-transform motion-safe:group-hover:translate-x-0.5" />
          </Link>
        )}

        {error && <ErrorAlert error={error} className="mb-4" />}

        <PromptBox compact onSubmit={start} />

        <Stagger className="mt-6 space-y-3">
          {automations.length === 0 ? (
            <StaggerItem className="rounded-2xl border border-dashed border-slate-300 p-6 text-center sm:p-8">
              <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-mira-ink/[.06] text-mira-ink">
                <Zap size={22} aria-hidden="true" />
              </span>
              <p className="mt-3 font-semibold">Nenhuma rotina ainda</p>
              {!paused && (
                <>
                  <p className="mt-1 text-sm text-mira-muted">
                    Toque numa ideia: eu monto a rotina no chat e só guardo depois do seu ok.
                  </p>
                  <Ideas connectors={connectors} onPick={start} />
                </>
              )}
            </StaggerItem>
          ) : (
            automations.map((a) => {
              const stopped = stoppedBy(a, connectors)
              return (
                <StaggerItem key={a.id} className="flex items-start gap-4 rounded-2xl p-4 ring-1 ring-black/10">
                  <span
                    className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl transition-colors ${
                      a.active && !stopped ? 'bg-emerald-50 text-emerald-600' : 'bg-slate-100 text-slate-500'
                    }`}
                  >
                    <Zap size={19} aria-hidden="true" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold">{a.title}</p>
                    {a.description && <p className="mt-0.5 text-sm text-mira-muted">{a.description}</p>}
                    <RoutineStatus routine={a} stopped={stopped} />
                  </div>
                  <Toggle on={a.active} onChange={() => void toggle(a.id, !a.active)} label={`Ativar ${a.title}`} />
                </StaggerItem>
              )
            })
          )}
        </Stagger>

        <Reminders onStart={paused ? undefined : start} />
      </div>
    </div>
  )
}

/** Até 3 rotinas prontas: um toque leva o pedido ao chat, eu proponho e você aprova. */
function Ideas({ connectors, onPick }: { connectors: Connector[]; onPick: (text: string) => void }) {
  const ideas = pickRoutineSuggestions(connectors)
  if (ideas.length === 0) return null
  return (
    <ul aria-label="Ideias de rotina" className="mt-5 grid gap-2 text-left sm:grid-cols-3">
      {ideas.map((idea) => (
        <li key={idea.id}>
          <button
            type="button"
            onClick={() => onPick(idea.prompt)}
            className="group flex h-full min-h-11 w-full items-center gap-3 rounded-2xl bg-white p-3.5 text-left ring-1 ring-black/10 transition duration-200 ease-mira hover:shadow-soft hover:ring-mira-ink/25 motion-safe:hover:-translate-y-0.5"
          >
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-semibold">{idea.title}</span>
              <span className="sr-only">, </span>
              <span className="mt-0.5 flex items-center gap-1 text-xs text-mira-muted">
                <Clock size={12} aria-hidden="true" className="shrink-0" />
                {idea.schedule}
              </span>
            </span>
            <ArrowRight
              size={16}
              aria-hidden="true"
              className="shrink-0 text-mira-ink transition-transform motion-safe:group-hover:translate-x-0.5"
            />
          </button>
        </li>
      ))}
    </ul>
  )
}

// ---------- Seus lembretes (F1.4): o que a Luvela já executa de verdade ----------

/** O pedido de exemplo do vazio: o mesmo do roteiro de demonstração. */
const REMINDER_EXAMPLE = 'Me lembre de pagar o freelancer sexta às 9h'

type SheetMode = 'main' | 'snooze' | 'confirm'

interface SheetState {
  open: boolean
  /** O lembrete da hora em que a folha abriu (fica para a folha sair animada). */
  reminder: Reminder | null
  mode: SheetMode
}

const stateTone = { late: 'font-medium text-luvela-atencao-texto', now: 'font-medium text-mira-ink', snoozed: 'text-mira-muted', upcoming: 'text-mira-muted' }

/**
 * Os lembretes e contas a pagar do dono, na ordem em que eu vou avisar. Cada um tem uma linha de estado, "Feito" na
 * linha e, ao tocar, uma folha com os detalhes, "Adiar" (quando já está avisando) e "Apagar". `#lembretes` rola até
 * aqui (o recibo do chat e o aviso do Início levam para cá).
 */
function Reminders({ onStart }: { onStart?: (text: string) => void }) {
  const { refreshNotices } = useStore()
  const { reminders, error, reload } = useReminders()
  const now = useNow(true, 30_000)
  const location = useLocation()
  const section = useRef<HTMLElement>(null)
  const [sheet, setSheet] = useState<SheetState>({ open: false, reminder: null, mode: 'main' })
  const [busy, setBusy] = useState<string | null>(null)
  const [failure, setFailure] = useState<{ id: string; error: ApiError } | null>(null)
  const [receipt, setReceipt] = useState<{ key: number; text: string } | null>(null)
  const focusReceipt = useRef(false)
  // Com a folha de um lembrete aberta, a Luvela sabe qual é (o servidor confere que ele é desta empresa).
  const openReminder = sheet.open ? sheet.reminder : null
  useMiraScreen(openReminder ? { screen: 'rotinas', entityType: 'reminder', entityId: openReminder.id } : 'rotinas')

  useEffect(() => {
    if (location.hash === '#lembretes') section.current?.scrollIntoView({ block: 'start' })
  }, [location.hash])

  // O que foi tocado sumiu (concluído, adiado ou apagado): o foco vai para o recibo, depois de a folha devolver o
  // foco a quem a abriu. Quem já está em outro lugar continua onde está.
  useEffect(() => {
    if (!focusReceipt.current || sheet.open) return
    focusReceipt.current = false
    const active = document.activeElement
    const here = !active || active === document.body || Boolean(section.current?.contains(active))
    if (here) section.current?.querySelector<HTMLElement>('[data-reminder-receipt]')?.focus({ preventScroll: true })
  }, [receipt, sheet.open])

  const close = () => setSheet((s) => ({ ...s, open: false }))

  const act = async (r: Reminder, work: () => Promise<string>) => {
    if (busy) return
    setBusy(r.id)
    setFailure(null)
    try {
      const text = await work()
      focusReceipt.current = true
      setReceipt({ key: Date.now(), text })
      close()
    } catch (err) {
      const e = asApiError(err)
      if (isGone(e)) {
        // Já resolvido em outro lugar (outra aba, o aviso do Início): a lista busca de novo e mostra como ficou.
        focusReceipt.current = true
        setReceipt({ key: Date.now(), text: e.status === 404 ? 'Esse lembrete já tinha saído da lista.' : e.message })
        close()
        void reload()
      } else setFailure({ id: r.id, error: e })
    } finally {
      setBusy(null)
      // Feito, adiado ou apagado: o aviso do Início some (ou volta) na hora.
      void refreshNotices()
    }
  }

  const done = (r: Reminder) => act(r, async () => doneReceipt(await completeReminder(r), new Date()))
  const snooze = (r: Reminder, until: string) => act(r, async () => snoozeReceipt(await snoozeReminder(r, until), new Date()))
  const remove = (r: Reminder) =>
    act(r, async () => {
      await deleteReminder(r)
      return `Apaguei “${r.title}”.`
    })

  const open = (r: Reminder) => {
    setFailure(null)
    setSheet({ open: true, reminder: r, mode: 'main' })
  }

  return (
    <section id="lembretes" ref={section} aria-labelledby="reminders-title" className="mt-10 scroll-mt-6">
      <h2 id="reminders-title" className="text-lg font-semibold tracking-tight">
        Seus lembretes
      </h2>
      <p className="mt-1 text-sm text-mira-muted">
        Na hora marcada, eu te aviso no Início. Ainda não mando aviso no celular.
      </p>

      {receipt && (
        <p
          key={receipt.key}
          data-reminder-receipt
          tabIndex={-1}
          className="mt-3 flex items-center gap-2 rounded-xl bg-emerald-50 px-3 py-2.5 text-sm text-emerald-800"
        >
          <CircleCheck size={16} aria-hidden="true" className="shrink-0" />
          {receipt.text}
        </p>
      )}

      {reminders === null ? (
        error ? (
          <ErrorAlert error={error} className="mt-3">
            {' '}
            <button type="button" onClick={() => void reload()} className="font-semibold underline">
              Tentar de novo
            </button>
          </ErrorAlert>
        ) : (
          <div className="mt-3 space-y-2" aria-busy="true" aria-label="Carregando seus lembretes">
            <span className="block h-14 animate-pulse rounded-2xl bg-slate-100 motion-reduce:animate-none" />
            <span className="block h-14 animate-pulse rounded-2xl bg-slate-100 motion-reduce:animate-none" />
          </div>
        )
      ) : reminders.length === 0 ? (
        <div className="mt-3 rounded-2xl border border-dashed border-slate-300 p-5 text-center sm:p-6">
          <span className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-mira-ink/[.06] text-mira-ink">
            <BellRing size={20} aria-hidden="true" />
          </span>
          <p className="mt-3 font-semibold">Nenhum lembrete por enquanto</p>
          <p className="mt-1 text-sm text-mira-muted">É só me pedir no chat, do seu jeito. Por exemplo:</p>
          {onStart ? (
            <button
              type="button"
              onClick={() => onStart(REMINDER_EXAMPLE)}
              className="group mt-3 inline-flex min-h-11 items-center gap-2 rounded-full bg-white px-4 py-2 text-left text-sm font-medium ring-1 ring-black/10 transition duration-200 ease-mira hover:shadow-soft hover:ring-mira-ink/25"
            >
              “{REMINDER_EXAMPLE}”
              <ArrowRight size={15} aria-hidden="true" className="shrink-0 text-mira-ink transition-transform motion-safe:group-hover:translate-x-0.5" />
            </button>
          ) : (
            // O mês encheu: o exemplo fica só como texto (o toque abriria um pedido que eu não posso responder agora).
            <p className="mt-2 text-sm font-medium text-slate-700">“{REMINDER_EXAMPLE}”</p>
          )}
        </div>
      ) : (
        <ul aria-labelledby="reminders-title" className="mt-3 divide-y divide-slate-100 rounded-2xl ring-1 ring-black/10">
          {reminders.map((r) => {
            const state = reminderState(r, now)
            const details = reminderDetails(r)
            const Icon = r.kind === 'payable' ? Wallet : BellRing
            const rowError = failure?.id === r.id && !sheet.open ? failure.error : null
            return (
              <li key={r.id} className="px-3 py-2.5 sm:px-4">
                <div className="flex items-center gap-3">
                  <span
                    className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                      state.tone === 'late' ? 'bg-luvela-atencao-fundo text-luvela-atencao-texto' : 'bg-mira-ink/[.06] text-mira-ink'
                    }`}
                  >
                    <Icon size={18} aria-hidden="true" />
                  </span>
                  <button
                    type="button"
                    aria-haspopup="dialog"
                    onClick={() => open(r)}
                    className="min-h-11 min-w-0 flex-1 rounded-xl py-1 text-left"
                  >
                    <span className="block truncate text-sm font-semibold">
                      {r.kind === 'payable' && <span className="sr-only">Conta a pagar: </span>}
                      {r.title}
                    </span>
                    <span className={`block text-xs ${stateTone[state.tone]}`}>
                      {state.text}
                      {details && <span className="font-normal text-mira-muted"> · {details}</span>}
                    </span>
                  </button>
                  <button
                    type="button"
                    disabled={busy !== null}
                    onClick={() => void done(r)}
                    aria-label={`Feito: ${r.title}`}
                    className="btn-secondary min-h-11 shrink-0 px-4 text-sm"
                  >
                    Feito
                  </button>
                </div>
                {rowError && <ErrorAlert error={rowError} className="mt-2" />}
              </li>
            )
          })}
        </ul>
      )}

      <ReminderSheet
        state={sheet}
        now={now}
        busy={busy !== null}
        error={sheet.open && failure && failure.id === sheet.reminder?.id ? failure.error : null}
        onMode={(mode) => setSheet((s) => ({ ...s, mode }))}
        onClose={close}
        onDone={(r) => void done(r)}
        onSnooze={(r, until) => void snooze(r, until)}
        onDelete={(r) => void remove(r)}
      />
    </section>
  )
}

interface ReminderSheetProps {
  state: SheetState
  now: Date
  busy: boolean
  error: ApiError | null
  onMode: (mode: SheetMode) => void
  onClose: () => void
  onDone: (r: Reminder) => void
  onSnooze: (r: Reminder, until: string) => void
  onDelete: (r: Reminder) => void
}

/** A folha do lembrete: o que é, quando, e as três ações (apagar fica por último, com uma confirmação ali mesmo). */
function ReminderSheet({ state, now, busy, error, onMode, onClose, onDone, onSnooze, onDelete }: ReminderSheetProps) {
  const r = state.reminder
  const current = r ? reminderState(r, now) : null
  const details = r ? reminderDetails(r) : ''
  const question = useRef<HTMLParagraphElement>(null)
  const deleteButton = useRef<HTMLButtonElement>(null)
  // O botão tocado some (vira a pergunta, ou a pergunta vira o botão de novo): o foco vai para o que ficou no lugar.
  // Só nas trocas com a folha já aberta; ao abrir, quem cuida do foco é a folha.
  const shown = useRef({ open: state.open, mode: state.mode })
  useEffect(() => {
    const was = shown.current
    shown.current = { open: state.open, mode: state.mode }
    if (!state.open || !was.open || was.mode === state.mode) return
    if (state.mode === 'confirm') question.current?.focus()
    else if (was.mode === 'confirm') deleteButton.current?.focus()
  }, [state.open, state.mode])
  return (
    <Sheet
      open={state.open}
      onClose={onClose}
      title={r?.title ?? 'Lembrete'}
      heading={
        <h2 className="text-lg font-semibold tracking-tight">
          {r?.kind === 'payable' && <span className="sr-only">Conta a pagar: </span>}
          {r?.title}
        </h2>
      }
    >
      {r && current && (
        <div className="pb-1">
          <p className={`mt-1 text-sm ${stateTone[current.tone]}`}>{current.text}</p>
          {details && <p className="mt-0.5 text-sm text-mira-muted">{details}</p>}
          {r.note && <p className="mt-3 whitespace-pre-line rounded-xl bg-mira-bg p-3 text-sm text-slate-700">{r.note}</p>}

          <div className="mt-5 flex flex-col gap-2 sm:flex-row">
            <button type="button" disabled={busy} onClick={() => onDone(r)} className="btn-primary min-h-11 px-5 text-sm">
              Feito
            </button>
            {current.ringing && (
              <button
                type="button"
                disabled={busy}
                aria-expanded={state.mode === 'snooze'}
                onClick={() => onMode(state.mode === 'snooze' ? 'main' : 'snooze')}
                className="btn-secondary min-h-11 px-5 text-sm"
              >
                Adiar
              </button>
            )}
          </div>
          {state.mode === 'snooze' && current.ringing && (
            <div className="mt-4">
              <SnoozeOptions busy={busy} onPick={(until) => onSnooze(r, until)} label={`Quando eu te lembro de novo de “${r.title}”`} />
            </div>
          )}
          {error && <ErrorAlert error={error} className="mt-3" />}

          <div className="mt-6 border-t border-slate-100 pt-3">
            {state.mode === 'confirm' ? (
              <div role="group" aria-label={`Apagar ${r.title}`}>
                <p ref={question} tabIndex={-1} className="text-sm text-slate-700">
                  Apagar “{r.title}”? Eu tiro da lista e não te aviso mais.
                </p>
                <div className="mt-3 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
                  <button type="button" onClick={() => onMode('main')} className="btn-secondary min-h-11 px-5 text-sm">
                    Cancelar
                  </button>
                  <button type="button" disabled={busy} onClick={() => onDelete(r)} className="btn-danger min-h-11 px-5 text-sm">
                    Apagar
                  </button>
                </div>
              </div>
            ) : (
              <button
                ref={deleteButton}
                type="button"
                onClick={() => onMode('confirm')}
                className="min-h-11 rounded-full px-1 text-sm font-semibold text-red-700 transition-colors hover:text-red-800"
              >
                Apagar lembrete
              </button>
            )}
          </div>
        </div>
      )}
    </Sheet>
  )
}
