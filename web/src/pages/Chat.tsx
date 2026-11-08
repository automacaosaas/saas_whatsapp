import { Check, Lock, Sparkles } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { PromptBox } from '../components/PromptBox'
import { ApiError } from '../lib/api'
import { useStore } from '../lib/store'
import type { ChatMessage, Proposal } from '../lib/types'

const NEW = 'novo'

export function Chat() {
  const { id = NEW } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const { me, threads, loadThread, createThread, sendMessage } = useStore()
  const [pending, setPending] = useState<string | null>(null)
  const [error, setError] = useState('')
  const [notFound, setNotFound] = useState(false)
  const started = useRef<string | null>(null)
  const bottom = useRef<HTMLDivElement>(null)

  const thread = id === NEW ? null : threads[id]
  const initialText = (location.state as { text?: string } | null)?.text

  // Conversa nova vinda da tela inicial: cria no servidor e troca a URL pelo id real.
  useEffect(() => {
    if (id !== NEW) return
    if (!initialText) {
      navigate('/', { replace: true })
      return
    }
    if (started.current === location.key) return
    started.current = location.key
    setPending(initialText)
    setError('')
    createThread(initialText)
      .then((t) => navigate(`/chat/${t.id}`, { replace: true }))
      .catch((err) => setError(err instanceof Error ? err.message : 'Algo deu errado.'))
      .finally(() => setPending(null))
  }, [id, initialText, location.key, createThread, navigate])

  // Conversa existente que ainda não está na memória (veio do menu ou de um link).
  useEffect(() => {
    if (id === NEW || threads[id]) return
    setNotFound(false)
    loadThread(id).catch(() => setNotFound(true))
  }, [id, threads, loadThread])

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth' })
  }, [thread?.messages.length, pending])

  const send = async (text: string) => {
    if (id === NEW || pending) return
    setPending(text)
    setError('')
    try {
      await sendMessage(id, text)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Algo deu errado.')
    } finally {
      setPending(null)
    }
  }

  if (notFound) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-3 text-center">
        <p className="font-medium">Conversa não encontrada</p>
        <Link to="/" className="text-sm text-neutral-500 underline">
          Voltar para o início
        </Link>
      </div>
    )
  }

  const title = thread?.title ?? initialText ?? ''

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-3 border-b border-neutral-100 px-5 py-3.5">
        <h1 className="min-w-0 flex-1 truncate text-[15px] font-medium">{title}</h1>
        {me?.agentMode === 'demo' && (
          <span
            className="shrink-0 rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-700"
            title="Defina ANTHROPIC_API_KEY no servidor para ligar a IA"
          >
            IA desligada: respostas de demonstração
          </span>
        )}
      </header>

      <div className="scrollbar-thin flex-1 overflow-y-auto">
        <div className="mx-auto flex max-w-2xl flex-col gap-5 px-4 py-8">
          {thread?.messages.map((m) => <Bubble key={m.id} message={m} threadId={thread.id} />)}
          {pending && (
            <>
              <Bubble message={{ id: 'pending', role: 'user', text: pending, proposal: null }} threadId="" />
              <Typing />
            </>
          )}
          {!thread && !pending && !error && <Typing />}
          {error && (
            <p role="alert" className="rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </p>
          )}
          <div ref={bottom} />
        </div>
      </div>

      <div className="mx-auto w-full max-w-2xl px-4 pb-4">
        <PromptBox onSubmit={send} compact autoFocus />
      </div>
    </div>
  )
}

function Typing() {
  return (
    <div className="flex items-center gap-1 pl-10" aria-label="O agente está pensando">
      {[0, 1, 2].map((i) => (
        <span key={i} className="h-2 w-2 animate-blink rounded-full bg-neutral-400" style={{ animationDelay: `${i * 0.2}s` }} />
      ))}
    </div>
  )
}

function Bubble({ message, threadId }: { message: ChatMessage; threadId: string }) {
  if (message.role === 'user') {
    return (
      <div className="ml-auto max-w-[85%] animate-fade-up whitespace-pre-wrap rounded-3xl rounded-br-lg bg-neutral-100 px-4 py-2.5 text-[15px]">
        {message.text}
      </div>
    )
  }
  return (
    <div className="flex animate-fade-up gap-3">
      <span className="brand-gradient mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-white">
        <Sparkles size={14} />
      </span>
      <div className="min-w-0 flex-1">
        <p className="whitespace-pre-wrap text-[15px] leading-relaxed text-neutral-800">{message.text}</p>
        {message.proposal && <ProposalCard proposal={message.proposal} messageId={message.id} threadId={threadId} />}
      </div>
    </div>
  )
}

function ProposalCard({ proposal, messageId, threadId }: { proposal: Proposal; messageId: string; threadId: string }) {
  const { me, decide } = useStore()
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)
  const [note, setNote] = useState<string | null>(null)
  const isPro = me?.plan === 'pro'

  const run = async (decision: 'accept' | 'dismiss') => {
    setBusy(true)
    setError(null)
    try {
      setNote(await decide(threadId, messageId, decision))
    } catch (err) {
      setError(err instanceof ApiError ? err : new ApiError(0, 'Algo deu errado.'))
    } finally {
      setBusy(false)
    }
  }

  const blocked = proposal.kind === 'automation' && !isPro

  return (
    <div className="mt-3 overflow-hidden rounded-2xl ring-1 ring-black/10">
      <div className="bg-neutral-50 px-4 py-3">
        <p className="text-sm font-semibold">{proposal.title}</p>
        {proposal.kind === 'automation' && (proposal.schedule || proposal.channel) && (
          <p className="mt-0.5 text-xs text-neutral-500">{[proposal.schedule, proposal.channel].filter(Boolean).join(' · ')}</p>
        )}
        {proposal.kind === 'brain' && proposal.url && <p className="mt-0.5 truncate text-xs text-neutral-500">{proposal.url}</p>}
      </div>
      {proposal.steps.length > 0 && (
        <ol className="space-y-2 px-4 py-3">
          {proposal.steps.map((s, i) => (
            <li key={`${i}-${s}`} className="flex gap-2.5 text-sm text-neutral-700">
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-neutral-100 text-xs font-medium">
                {i + 1}
              </span>
              {s}
            </li>
          ))}
        </ol>
      )}
      <div className="flex flex-wrap items-center gap-2 border-t border-neutral-100 px-4 py-3">
        {proposal.status === 'accepted' ? (
          <span className="flex items-center gap-1.5 text-sm font-medium text-emerald-600">
            <Check size={16} />
            {note ?? (proposal.kind === 'automation' ? 'Automação ativada' : proposal.kind === 'brain' ? 'Adicionado ao cérebro' : 'Feito')}
          </span>
        ) : proposal.status === 'dismissed' ? (
          <span className="text-sm text-neutral-400">Descartado</span>
        ) : proposal.kind === 'connect' ? (
          <button
            type="button"
            onClick={() => navigate('/conectores')}
            className="rounded-full bg-neutral-900 px-4 py-2 text-sm font-medium text-white"
          >
            Ir para Conectores
          </button>
        ) : blocked ? (
          <Link to="/planos" className="flex items-center gap-1.5 rounded-full bg-neutral-900 px-4 py-2 text-sm font-medium text-white">
            <Lock size={14} /> Ativar no plano Pro
          </Link>
        ) : (
          <>
            <button
              type="button"
              disabled={busy}
              onClick={() => run('accept')}
              className="rounded-full bg-neutral-900 px-4 py-2 text-sm font-medium text-white disabled:bg-neutral-400"
            >
              {busy ? 'Fazendo…' : proposal.kind === 'automation' ? 'Aprovar e ativar' : 'Pode fazer'}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => run('dismiss')}
              className="rounded-full px-4 py-2 text-sm font-medium text-neutral-600 hover:bg-neutral-100"
            >
              Agora não
            </button>
          </>
        )}
        {error && (
          <span role="alert" className="flex w-full flex-wrap items-center gap-2 text-sm text-rose-600">
            {error.message}
            {error.status === 402 && (
              <Link to="/planos" className="font-medium underline">
                Ver planos
              </Link>
            )}
            {error.status === 409 && error.message.startsWith('Conecte') && (
              <Link to="/conectores" className="font-medium underline">
                Ir para Conectores
              </Link>
            )}
          </span>
        )}
      </div>
    </div>
  )
}
