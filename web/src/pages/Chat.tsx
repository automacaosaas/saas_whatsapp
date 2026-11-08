import { Check, Lock, Sparkles } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, Navigate, useParams } from 'react-router-dom'
import { PromptBox } from '../components/PromptBox'
import { respond, uid } from '../lib/agent'
import { useStore } from '../lib/store'
import type { ChatMessage, Proposal } from '../lib/types'

export function Chat() {
  const { id = '' } = useParams()
  const store = useStore()
  const { state, addToThread } = store
  const thread = state.threads.find((t) => t.id === id)
  const [typing, setTyping] = useState(false)
  const bottom = useRef<HTMLDivElement>(null)

  const last = thread?.messages.at(-1)

  // Responde sempre que a última mensagem for do dono. Depois da resposta a última
  // mensagem passa a ser do agente, então o efeito não roda de novo.
  useEffect(() => {
    if (!thread || !last || last.role !== 'user') return
    setTyping(true)
    const timer = setTimeout(() => {
      addToThread(thread.id, respond(last.text, state))
      setTyping(false)
    }, 900)
    return () => {
      clearTimeout(timer)
      setTyping(false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [last?.id])

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth' })
  }, [thread?.messages.length, typing])

  if (!thread) return <Navigate to="/" replace />

  const send = (text: string) => addToThread(thread.id, { id: uid(), role: 'user', text })

  return (
    <div className="flex h-full flex-col">
      <header className="border-b border-neutral-100 px-5 py-3.5">
        <h1 className="truncate text-[15px] font-medium">{thread.title}</h1>
      </header>

      <div className="scrollbar-thin flex-1 overflow-y-auto">
        <div className="mx-auto flex max-w-2xl flex-col gap-5 px-4 py-8">
          {thread.messages.map((m) => (
            <Bubble key={m.id} message={m} threadId={thread.id} />
          ))}
          {typing && (
            <div className="flex items-center gap-1 pl-10">
              {[0, 1, 2].map((i) => (
                <span
                  key={i}
                  className="h-2 w-2 animate-blink rounded-full bg-neutral-400"
                  style={{ animationDelay: `${i * 0.2}s` }}
                />
              ))}
            </div>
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

function Bubble({ message, threadId }: { message: ChatMessage; threadId: string }) {
  if (message.role === 'user') {
    return (
      <div className="ml-auto max-w-[85%] animate-fade-up rounded-3xl rounded-br-lg bg-neutral-100 px-4 py-2.5 text-[15px]">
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
        <p className="text-[15px] leading-relaxed text-neutral-800">{message.text}</p>
        {message.proposal && <ProposalCard proposal={message.proposal} messageId={message.id} threadId={threadId} />}
      </div>
    </div>
  )
}

function ProposalCard({ proposal, messageId, threadId }: { proposal: Proposal; messageId: string; threadId: string }) {
  const { state, addAutomation, updateProposal, learn, setSite } = useStore()
  const isPro = state.plan === 'pro'
  const accepted = proposal.status === 'accepted'

  const accept = () => {
    if (proposal.kind === 'automation' && proposal.automation) addAutomation(proposal.automation)
    if (proposal.kind === 'brain') {
      if (proposal.url) setSite(proposal.url)
      learn('identity', [
        `Site: ${proposal.url ?? ''}`,
        'Serviços e preços lidos do site',
        'Horário de atendimento: seg a sex, 8h às 18h',
        'Tom de voz: próximo e direto, com emojis leves',
      ])
      learn('channels', ['Formulário de contato do site'])
    }
    updateProposal(threadId, messageId, 'accepted')
  }

  const blocked = proposal.kind === 'automation' && !isPro

  return (
    <div className="mt-3 overflow-hidden rounded-2xl ring-1 ring-black/10">
      <div className="bg-neutral-50 px-4 py-3">
        <p className="text-sm font-semibold">{proposal.title}</p>
        {proposal.automation && (
          <p className="mt-0.5 text-xs text-neutral-500">
            {proposal.automation.schedule} · {proposal.automation.channel}
          </p>
        )}
      </div>
      <ol className="space-y-2 px-4 py-3">
        {proposal.steps.map((s, i) => (
          <li key={s} className="flex gap-2.5 text-sm text-neutral-700">
            <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-neutral-100 text-xs font-medium">
              {i + 1}
            </span>
            {s}
          </li>
        ))}
      </ol>
      <div className="flex flex-wrap items-center gap-2 border-t border-neutral-100 px-4 py-3">
        {accepted ? (
          <span className="flex items-center gap-1.5 text-sm font-medium text-emerald-600">
            <Check size={16} />
            {proposal.kind === 'automation' ? 'Automação ativada' : proposal.kind === 'brain' ? 'Adicionado ao cérebro' : 'Feito'}
          </span>
        ) : proposal.status === 'dismissed' ? (
          <span className="text-sm text-neutral-400">Descartado</span>
        ) : proposal.kind === 'connect' ? (
          <Link to="/conectores" className="rounded-full bg-neutral-900 px-4 py-2 text-sm font-medium text-white">
            Ir para Conectores
          </Link>
        ) : blocked ? (
          <Link
            to="/planos"
            className="flex items-center gap-1.5 rounded-full bg-neutral-900 px-4 py-2 text-sm font-medium text-white"
          >
            <Lock size={14} /> Ativar no plano Pro
          </Link>
        ) : (
          <>
            <button
              type="button"
              onClick={accept}
              className="rounded-full bg-neutral-900 px-4 py-2 text-sm font-medium text-white"
            >
              {proposal.kind === 'automation' ? 'Aprovar e ativar' : 'Pode fazer'}
            </button>
            <button
              type="button"
              onClick={() => updateProposal(threadId, messageId, 'dismissed')}
              className="rounded-full px-4 py-2 text-sm font-medium text-neutral-600 hover:bg-neutral-100"
            >
              Agora não
            </button>
          </>
        )}
      </div>
    </div>
  )
}
