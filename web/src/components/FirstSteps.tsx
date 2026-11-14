import { Check, Loader2 } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, OFFLINE_MESSAGE } from '../lib/api'
import { useCompanyProfile, workspaceVersion } from '../lib/company'
import { cardShows, dismissFirstSteps, firstStepsDismissed } from '../lib/firstSteps'
import { composerPaused, laterLine } from '../lib/meter'
import { transition } from '../lib/motion'
import { useStore } from '../lib/store'
import type { CompanyProfile, FirstStep, SegmentId } from '../lib/types'
import { ErrorAlert } from './ui'

const asApiError = (err: unknown) => (err instanceof ApiError ? err : new ApiError(0, OFFLINE_MESSAGE))

interface Props {
  /**
   * Põe um pedido pronto na caixa de mensagem do Início, sem enviar (o dono confere e envia). Sem ele, o passo mostra o
   * pedido de exemplo para o dono escrever.
   */
  onAsk?: (text: string) => void
  className?: string
}

/**
 * "Primeiros passos" do Início: os 3 passos do roteiro do ramo, com o que já foi feito (calculado pelo servidor),
 * um passo da vez, os feitos riscados, "Estou lendo seu site…" enquanto a leitura corre e "Agora não" para dispensar.
 * Enquanto o ramo não foi escolhido, o cartão pergunta antes (com o meu palpite, quando eu tenho um).
 */
export function FirstSteps({ onAsk, className = '' }: Props) {
  const { me, brain, connectors, automations, threadList, readingSite } = useStore()
  const email = me?.user.email ?? ''
  const [hidden, setHidden] = useState(false)
  const version = workspaceVersion({ me, brain, connectors, automations, threads: threadList, extra: readingSite })
  const { profile, setSegment } = useCompanyProfile(version, me?.user.email)
  const titleId = useId()
  const listRef = useRef<HTMLOListElement>(null)
  const [focusList, setFocusList] = useState(false)

  // Escolhido o ramo, a pergunta some: o foco vai para a lista de passos, que ficou no lugar.
  useEffect(() => {
    if (!focusList) return
    listRef.current?.focus()
    setFocusList(false)
  }, [focusList, profile])

  // O Início se arruma em volta do cartão (IN3) com a mesma conta (`useFirstStepsCard`, em lib/firstSteps): o perfil
  // guardado e o "Agora não". Assim o cartão e o resto mudam juntos, já na primeira pintura.

  // Dispensado agora: o cartão sai, e quem usa leitor de tela ouve o porquê (o botão tocado sumiu junto).
  if (hidden) {
    return (
      <p role="status" className="sr-only">
        Combinado: deixo os primeiros passos para depois.
      </p>
    )
  }
  if (!me || !profile || firstStepsDismissed(email)) return null
  if (!cardShows(profile)) return null // tudo feito: o cartão sai de vez
  const { firstSteps } = profile
  const asking = profile.segment === null

  const firstName = me.user.name.trim().split(' ')[0]
  const demo = me.agentMode === 'demo'

  const dismiss = () => {
    dismissFirstSteps(email)
    setHidden(true)
  }

  const pick = async (segment: SegmentId, source: 'owner' | 'mira') => {
    await setSegment(segment, source)
    setFocusList(true)
  }

  return (
    <section
      aria-labelledby={titleId}
      className={`w-full max-w-2xl rounded-3xl bg-white/95 p-4 text-left shadow-soft ring-1 ring-black/5 backdrop-blur sm:p-5 ${className}`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 id={titleId} className="text-lg font-semibold tracking-tight">
            Vamos começar{firstName ? `, ${firstName}` : ''}
          </h2>
          <Progress done={firstSteps.done} total={firstSteps.total} />
        </div>
        <button
          type="button"
          onClick={dismiss}
          className="-mr-1 min-h-11 shrink-0 rounded-full px-3 text-sm font-medium text-mira-muted transition-colors hover:bg-slate-100 hover:text-mira-ink"
        >
          Agora não
        </button>
      </div>

      {asking && (
        <SegmentQuestion
          key={profile.guess?.segment ?? 'sem-palpite'}
          profile={profile}
          reading={readingSite}
          demo={demo}
          onPick={pick}
        />
      )}

      <ol ref={listRef} tabIndex={-1} aria-label="Primeiros passos" className="mt-4 space-y-1.5 focus:outline-none">
        <AnimatePresence initial={false} mode="popLayout">
          {firstSteps.steps.map((step, index) => (
            <motion.li
              key={`${firstSteps.segment}:${step.id}`}
              layout
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={transition}
            >
              <StepRow step={step} n={index + 1} active={step.active && !asking} reading={readingSite} demo={demo} onAsk={onAsk} />
            </motion.li>
          ))}
        </AnimatePresence>
      </ol>

      <p className="mt-3 text-xs text-mira-muted">Cada passo leva um minuto. O que eu aprender, você vê e corrige no Cérebro.</p>
    </section>
  )
}

function Progress({ done, total }: { done: number; total: number }) {
  return (
    <div className="mt-1 flex items-center gap-2">
      <span className="flex gap-1" aria-hidden="true">
        {Array.from({ length: total }, (_, i) => (
          <span key={i} className={`h-1.5 w-6 rounded-full ${i < done ? 'bg-emerald-600' : 'bg-slate-200'}`} />
        ))}
      </span>
      <span className="text-sm text-mira-muted">
        {done} de {total} feitos
      </span>
    </div>
  )
}

/** Antes dos passos: o tipo do negócio. Com palpite, "Acertei?"; sem palpite (ou "Não, é outro"), a lista. */
function SegmentQuestion({
  profile,
  reading,
  demo,
  onPick,
}: {
  profile: CompanyProfile
  reading: boolean
  demo: boolean
  onPick: (segment: SegmentId, source: 'owner' | 'mira') => Promise<void>
}) {
  const [choosing, setChoosing] = useState(false)
  const [busy, setBusy] = useState<SegmentId | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const groupId = useId()
  const firstOption = useRef<HTMLButtonElement>(null)
  const guess = profile.guess

  useEffect(() => {
    if (choosing) firstOption.current?.focus()
  }, [choosing])

  // O palpite vem do que eu ler no site: enquanto leio, espero em vez de perguntar.
  if (reading) {
    return (
      <p role="status" className="mt-4 flex items-center gap-2 rounded-2xl bg-mira-bg px-3.5 py-3 text-sm">
        <Loader2 size={16} aria-hidden="true" className="shrink-0 text-mira-blue motion-safe:animate-spin" />
        {demo ? 'Guardando o link do seu site…' : 'Estou lendo seu site…'}
      </p>
    )
  }

  const pick = async (segment: SegmentId, source: 'owner' | 'mira') => {
    if (busy) return
    setBusy(segment)
    setError(null)
    try {
      await onPick(segment, source)
    } catch (err) {
      setError(asApiError(err))
      setBusy(null)
    }
  }

  if (guess && !choosing) {
    return (
      <div className="mt-4 rounded-2xl bg-mira-bg p-3.5">
        <p className="font-semibold leading-snug">{guess.question}</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => pick(guess.segment, 'mira')}
            disabled={busy !== null}
            className="btn-primary min-h-11 px-5 text-sm"
          >
            {busy ? 'Salvando…' : 'Sim, acertou'}
          </button>
          <button
            type="button"
            onClick={() => setChoosing(true)}
            disabled={busy !== null}
            className="btn-secondary min-h-11 px-5 text-sm"
          >
            Não, é outro
          </button>
        </div>
        {error && <ErrorAlert error={error} className="mt-3" />}
      </div>
    )
  }

  return (
    <div role="group" aria-labelledby={groupId} className="mt-4 rounded-2xl bg-mira-bg p-3.5">
      <p id={groupId} className="font-semibold">
        Que tipo de negócio é o seu?
      </p>
      <p className="text-sm text-mira-muted">Assim eu sei o que perguntar e que rotinas sugerir.</p>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        {profile.segments.map((option, index) => (
          <button
            key={option.id}
            ref={index === 0 ? firstOption : undefined}
            type="button"
            onClick={() => pick(option.id, 'owner')}
            disabled={busy !== null}
            className="min-h-11 rounded-2xl bg-white px-3.5 py-2.5 text-left ring-1 ring-slate-200 transition duration-200 ease-mira hover:ring-mira-ink/25 disabled:opacity-60"
          >
            <span className="block text-sm font-semibold">{busy === option.id ? 'Salvando…' : option.label}</span>
            <span className="block text-xs text-mira-muted">{option.hint}</span>
          </button>
        ))}
      </div>
      {error && <ErrorAlert error={error} className="mt-3" />}
    </div>
  )
}

function StepRow({
  step,
  n,
  active,
  reading,
  demo,
  onAsk,
}: {
  step: FirstStep
  n: number
  active: boolean
  reading: boolean
  demo: boolean
  onAsk?: (text: string) => void
}) {
  const marker = step.done
    ? 'bg-emerald-600 text-white'
    : active
      ? 'brand-gradient text-white'
      : 'bg-slate-100 text-mira-muted'
  return (
    <div className={`flex gap-3 rounded-2xl p-2.5 ${active ? 'bg-mira-bg ring-1 ring-mira-ink/10' : ''}`}>
      <span
        aria-hidden="true"
        className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold ${marker}`}
      >
        {step.done ? <Check size={15} strokeWidth={3} /> : n}
      </span>
      <div className="min-w-0 flex-1">
        <p
          className={
            step.done ? 'text-[15px] text-mira-muted line-through' : active ? 'text-[15px] font-semibold' : 'text-[15px] text-mira-muted'
          }
        >
          {step.title}
          <span className="sr-only">{step.done ? ' (feito)' : active ? ' (agora)' : ''}</span>
        </p>
        {active && (
          <>
            <p className="mt-0.5 text-sm text-mira-muted">{step.detail}</p>
            <StepAction step={step} reading={reading} demo={demo} onAsk={onAsk} />
          </>
        )}
      </div>
    </div>
  )
}

function StepAction({
  step,
  reading,
  demo,
  onAsk,
}: {
  step: FirstStep
  reading: boolean
  demo: boolean
  onAsk?: (text: string) => void
}) {
  const { meter } = useStore()
  const action = step.action
  if (action.type === 'site') return <SiteForm reading={reading} demo={demo} />
  if (action.type === 'teach') {
    return (
      <Link to={`/cerebro?contar=${encodeURIComponent(action.place)}`} className="btn-primary mt-3 min-h-11 px-5 text-sm">
        Me contar
      </Link>
    )
  }
  // O mês encheu e a caixa de mensagem virou o aviso: o pedido não tem onde ser escrito agora, e o passo diz quando volta.
  if (meter && composerPaused(meter)) {
    return (
      <p data-testid="step-paused" className="mt-2 text-sm text-slate-700">
        {laterLine(meter)}
      </p>
    )
  }
  if (onAsk) {
    return (
      <div className="mt-3">
        <button type="button" onClick={() => onAsk(action.text)} className="btn-primary min-h-11 px-5 text-sm">
          Escrever o pedido
        </button>
        <p className="mt-1.5 text-xs text-mira-muted">Eu deixo o pedido na caixa de mensagem para você conferir e enviar.</p>
      </div>
    )
  }
  return <p className="mt-2 text-sm">Escreva na caixa de mensagem: “{action.text}”</p>
}

/** O link do site ali mesmo no cartão. A leitura segue o "lendo" da loja, que vale também para a do cadastro. */
function SiteForm({ reading, demo }: { reading: boolean; demo: boolean }) {
  const { readSite } = useStore()
  const [url, setUrl] = useState('')
  const [error, setError] = useState<ApiError | null>(null)
  const fieldId = useId()

  if (reading) {
    return (
      <p role="status" className="mt-3 flex items-center gap-2 text-sm font-medium">
        <Loader2 size={16} aria-hidden="true" className="shrink-0 text-mira-blue motion-safe:animate-spin" />
        {demo ? 'Guardando o link do seu site…' : 'Estou lendo seu site…'}
      </p>
    )
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const value = url.trim()
    if (!value) return
    setError(null)
    try {
      await readSite(value)
    } catch (err) {
      setError(asApiError(err))
    }
  }

  return (
    <form onSubmit={submit} className="mt-3">
      <div className="flex flex-col gap-2 sm:flex-row">
        <label htmlFor={fieldId} className="sr-only">
          Link do site
        </label>
        <input
          id={fieldId}
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          inputMode="url"
          autoComplete="url"
          placeholder="seusite.com.br"
          className="min-h-11 min-w-0 flex-1 rounded-xl bg-white px-3 py-2.5 text-[16px] ring-1 ring-slate-200 transition placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-mira-blue"
        />
        <button type="submit" disabled={!url.trim()} className="btn-primary min-h-11 px-5 text-sm">
          {demo ? 'Guardar o link' : 'Ler o site'}
        </button>
      </div>
      {error && <ErrorAlert error={error} className="mt-2" />}
    </form>
  )
}
