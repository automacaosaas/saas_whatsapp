import { ArrowLeft, Hand, MessagesSquare, Send, Sparkles } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { Fragment, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Stagger, StaggerItem } from '../components/Stagger'
import { Avatar, DemoChip } from '../components/ui'
import { customerSamples } from '../lib/agent'
import { aiLabel } from '../lib/ai'
import { needsOwner, waitingMessage } from '../lib/assist'
import { useStore } from '../lib/store'
import type { ControlEvent, Conversation, PhoneMessage } from '../lib/types'

type Filter = 'all' | 'you'

export function Conversations() {
  const { conversations, replying, markRead, answerWaiting } = useStore()
  const [params, setParams] = useSearchParams()
  const [filter, setFilter] = useState<Filter>('all')
  const selectedId = params.get('c')
  const selected = conversations.find((c) => c.id === selectedId)
  // O aviso depende de onde as conversas vêm (do exemplo), não de um botão ligado em Conexões.
  const demo = conversations.some((c) => c.demo)
  const forYou = conversations.filter(needsOwner).length
  // A conversa aberta fica na lista enquanto estiver aberta, mesmo depois de você responder: nada some de repente.
  const shown = filter === 'you' ? conversations.filter((c) => needsOwner(c) || c.id === selectedId) : conversations

  useEffect(() => {
    if (selected && selected.unread > 0) markRead(selected.id)
  }, [selected, markRead])

  // Cliente que já estava esperando numa conversa da Luvela recebe resposta quando as conversas abrem (uma vez só).
  useEffect(() => {
    for (const c of conversations) answerWaiting(c)
  }, [conversations, answerWaiting])

  return (
    <div className="flex h-full">
      {/*
        Lista de conversas. É o conteúdo principal da tela (tem o título dela), não uma área à parte: um <aside> aqui
        virava um segundo "complementar" sem nome, ao lado do menu.
      */}
      <div className={`w-full shrink-0 flex-col border-r border-slate-100 md:flex md:w-80 ${selected ? 'hidden' : 'flex'}`}>
        <div className="px-5 pb-3 pt-5">
          <h1 className="text-xl font-bold tracking-tight">Conversas</h1>
          <p className="mt-0.5 text-sm text-mira-muted">Eu atendo. Você assume quando quiser.</p>
        </div>
        {demo && (
          <p className="mx-4 mb-3 rounded-2xl bg-emerald-50 p-3 text-sm text-emerald-900 ring-1 ring-emerald-100">
            <span className="font-semibold">Exemplo de demonstração.</span> Estas conversas são um exemplo para você ver
            como eu atendo. As conversas reais aparecem aqui quando o WhatsApp estiver conectado de verdade.
          </p>
        )}

        <div role="group" aria-label="Filtrar conversas" className="mx-4 mb-2 flex self-start rounded-full bg-mira-bg p-1 ring-1 ring-black/5">
          <FilterButton active={filter === 'all'} onClick={() => setFilter('all')}>
            Todas
          </FilterButton>
          <FilterButton active={filter === 'you'} onClick={() => setFilter('you')}>
            Precisam de você
            {forYou > 0 && (
              <>
                {' '}
                <span className="rounded-full bg-luvela-atencao-texto px-1.5 text-[11px] font-semibold leading-[18px] text-white">{forYou}</span>
              </>
            )}
          </FilterButton>
        </div>

        {shown.length === 0 ? (
          <div className="px-6 py-10 text-center">
            <p className="text-[15px] font-semibold">
              {filter === 'you' ? 'Ninguém está esperando por você agora.' : 'Nenhuma conversa ainda.'}
            </p>
            <p className="mx-auto mt-1 max-w-xs text-sm text-mira-muted">
              {filter === 'you'
                ? 'Quando um cliente precisar de você, a conversa aparece aqui.'
                : 'As conversas com seus clientes aparecem aqui.'}
            </p>
          </div>
        ) : (
          <Stagger key={filter} className="scrollbar-thin flex-1 overflow-y-auto px-2 pb-24">
            {shown.map((c) => (
              <StaggerItem key={c.id}>
                <button
                  type="button"
                  onClick={() => setParams({ c: c.id })}
                  aria-current={c.id === selectedId ? 'true' : undefined}
                  className={`flex w-full gap-3 rounded-2xl p-3 text-left transition-colors ${
                    c.id === selectedId ? 'bg-mira-ink/5' : 'hover:bg-slate-50'
                  }`}
                >
                  <Avatar name={c.name} color={c.color} />
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center justify-between gap-2">
                      <span className="truncate text-sm font-semibold">{c.name}</span>
                      <span className="shrink-0 text-xs text-mira-muted">{c.messages.at(-1)?.time}</span>
                    </span>
                    {/* Prévia de uma linha, cortada de propósito (a conversa aberta mostra a mensagem inteira). */}
                    <span data-truncate="preview" className="mt-0.5 block truncate text-sm text-mira-muted">
                      {c.messages.at(-1)?.text}
                    </span>
                    <RowStatus conversation={c} typing={Boolean(replying[c.id])} />
                  </span>
                </button>
              </StaggerItem>
            ))}
          </Stagger>
        )}
      </div>

      {/* Conversa aberta (a chave zera o rascunho e a sugestão ao trocar de conversa) */}
      {selected ? (
        <PhoneView key={selected.id} conversation={selected} onBack={() => setParams({})} />
      ) : (
        <div className="hidden flex-1 flex-col items-center justify-center gap-3 text-center md:flex">
          <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-mira-ink/[.06] text-mira-ink" aria-hidden="true">
            <MessagesSquare size={26} />
          </span>
          <p className="text-[15px] font-semibold">Escolha uma conversa</p>
          <p className="max-w-xs text-sm text-mira-muted">Você vê o que eu respondi e pode assumir quando quiser.</p>
        </div>
      )}
    </div>
  )
}

function FilterButton({ active, onClick, children }: { active: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={`relative min-h-11 rounded-full px-3.5 text-sm font-medium transition-colors ${
        active ? 'text-mira-ink' : 'text-mira-muted hover:text-mira-ink'
      }`}
    >
      {active && (
        <motion.span
          layoutId="conversations-filter"
          className="absolute inset-0 rounded-full bg-white shadow-soft ring-1 ring-black/5"
        />
      )}
      <span className="relative">{children}</span>
    </button>
  )
}

/**
 * Um estado por conversa, em palavras. Só "Precisa de você" chama a atenção (ponto e texto no ocre de atenção); o assunto vem
 * depois, apagado.
 */
function RowStatus({ conversation: c, typing }: { conversation: Conversation; typing: boolean }) {
  const forYou = needsOwner(c)
  const writing = typing && c.control === 'agent'
  const tone = forYou ? 'font-semibold text-luvela-atencao-texto' : writing ? 'font-medium text-emerald-700' : 'text-mira-muted'

  return (
    <span className="mt-1 flex min-w-0 items-center gap-1.5 text-xs">
      {forYou && <span aria-hidden="true" className="h-2 w-2 shrink-0 rounded-full bg-luvela-atencao-grafico" />}
      <span className={`shrink-0 ${tone}`}>{statusLabel(c, writing)}</span>
      {/* O assunto também é prévia: cortado com reticências quando a linha não cabe. */}
      <span data-truncate="preview" className="min-w-0 truncate text-mira-muted">
        · {c.tag}
      </span>
      {c.demo && <DemoChip />}
    </span>
  )
}

function statusLabel(c: Conversation, writing: boolean): string {
  if (needsOwner(c)) return 'Precisa de você'
  if (c.control === 'agent') return writing ? 'Luvela respondendo…' : 'Luvela cuidando'
  // Com você e ninguém esperando: só diz "Você respondeu" quando foi mesmo você o último a responder.
  return c.messages.at(-1)?.from === 'human' ? 'Você respondeu' : 'Com você'
}

/** Três pontinhos de "digitando", no ritmo do chat com a Luvela (com menos movimento, só piscam). */
function Dots({ className }: { className: string }) {
  return (
    <span className="flex items-center gap-1" aria-hidden="true">
      {[0, 1, 2].map((i) => (
        <motion.span
          key={i}
          className={`h-1.5 w-1.5 rounded-full ${className}`}
          animate={{ y: [0, -2, 0], opacity: [0.35, 1, 0.35] }}
          transition={{ duration: 0.9, repeat: Infinity, delay: i * 0.15, ease: 'easeInOut' }}
        />
      ))}
    </span>
  )
}

function Bubble({ message: m }: { message: PhoneMessage }) {
  const mine = m.from !== 'customer'
  return (
    <div
      className={`max-w-[82%] rounded-lg px-2.5 pb-1 pt-1.5 text-[14px] leading-snug shadow-sm motion-safe:animate-fade-up ${
        mine ? 'self-end rounded-tr-none bg-[#d9fdd3]' : 'self-start rounded-tl-none bg-white'
      }`}
    >
      {mine && (
        <span
          className={`mb-0.5 flex items-center gap-1 text-[11px] font-medium ${
            m.from === 'agent' ? 'text-emerald-700' : 'text-slate-600'
          }`}
        >
          {m.from === 'agent' ? <Sparkles size={10} aria-hidden="true" /> : <Hand size={10} aria-hidden="true" />}
          {m.from === 'agent' ? 'Luvela' : 'Você'}
        </span>
      )}
      {m.text}
      <span className="ml-2 inline-block translate-y-0.5 text-[10px] text-slate-600">{m.time}</span>
    </div>
  )
}

/** Troca de quem responde, no meio da conversa e no jeito da pílula "Hoje". Só o dono vê. */
function EventLine({ event }: { event: ControlEvent }) {
  return (
    <p className="mx-auto my-1 rounded-md bg-white/90 px-2 py-0.5 text-center text-[11px] text-slate-600 shadow-sm motion-safe:animate-fade-up">
      {event.control === 'human' ? 'Você assumiu a conversa' : 'A Luvela voltou a responder'} · {event.time}
    </p>
  )
}

function PhoneView({ conversation: c, onBack }: { conversation: Conversation; onBack: () => void }) {
  const { me, replying, setControl, sendAsHuman, receiveFromCustomer, suggestReply } = useStore()
  const [text, setText] = useState('')
  // Cada "Outra" abre uma rodada nova; a sugestão só vale para a mensagem e a rodada em que chegou.
  const [round, setRound] = useState(0)
  const [suggestion, setSuggestion] = useState<{ messageId: string; round: number; text: string } | null>(null)
  const [usedFor, setUsedFor] = useState<string | null>(null)
  const log = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLInputElement>(null)
  const reduceMotion = useReducedMotion()
  const isAgent = c.control === 'agent'
  // Se você assumiu enquanto a Luvela escrevia, ela não envia: os pontinhos somem junto.
  const typing = isAgent && Boolean(replying[c.id])
  const waiting = waitingMessage(c)
  const quick = aiLabel(me, 'reply')
  const events = c.events ?? []
  const showSuggestion = !isAgent && waiting !== undefined && usedFor !== waiting.id
  const suggested =
    waiting && suggestion?.messageId === waiting.id && suggestion.round === round ? suggestion.text : null

  // Com você no controle, a Luvela sugere a resposta para o cliente que está esperando. O pedido sai uma vez por
  // mensagem, e de novo a cada "Outra".
  useEffect(() => {
    if (isAgent || !waiting) return
    let alive = true
    suggestReply(c)
      .then((reply) => {
        if (alive) setSuggestion({ messageId: waiting.id, round, text: reply })
      })
      .catch(() => undefined) // só falha com a sessão encerrada, e aí o app já voltou para a tela de entrar
    return () => {
      alive = false
    }
  }, [isAgent, waiting, c, suggestReply, round])

  // Rola só a conversa até o fim: o cabeçalho (com o voltar e quem responde) fica onde está.
  useEffect(() => {
    const el = log.current
    el?.scrollTo({ top: el.scrollHeight, behavior: reduceMotion ? 'auto' : 'smooth' })
  }, [c.messages.length, events.length, typing, reduceMotion])

  const send = () => {
    const value = text.trim()
    if (!value || isAgent) return
    sendAsHuman(c.id, value)
    setText('')
  }

  // "Usar" só põe o texto na caixa, com o cursor no fim: quem envia é você.
  const use = (value: string) => {
    if (!waiting) return
    input.current?.focus()
    setText(value)
    setUsedFor(waiting.id)
  }

  const another = () => {
    void suggestReply(c, { again: true }).catch(() => undefined)
    setRound((r) => r + 1)
  }

  const simulate = () => receiveFromCustomer(c.id, customerSamples[Math.floor(Math.random() * customerSamples.length)])

  const eventsAfter = (id: string | null) =>
    events.filter((e) => e.after === id).map((e) => <EventLine key={e.id} event={e} />)

  return (
    <div className="flex min-w-0 flex-1 flex-col bg-white md:scrollbar-thin md:items-center md:overflow-y-auto md:bg-mira-bg/60 md:px-4 md:pb-5">
      {/*
        Um cabeçalho só. No celular: voltar, quem é o cliente e, embaixo, quem responde. No computador, a moldura já
        mostra o cliente, e fica só quem responde, acima dela.
      */}
      <header className="sticky top-0 z-10 w-full shrink-0 border-b border-slate-100 bg-white md:max-w-[380px] md:border-0 md:bg-mira-bg/95 md:py-4 md:backdrop-blur">
        <div className="flex items-center gap-2 px-2 pt-2 md:hidden">
          <button
            type="button"
            onClick={onBack}
            aria-label="Voltar para a lista"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-slate-600 transition-colors hover:bg-slate-100"
          >
            <ArrowLeft size={18} aria-hidden="true" />
          </button>
          <Avatar name={c.name} color={c.color} />
          <span className="min-w-0 flex-1">
            <span className="flex items-center gap-1.5">
              <span className="truncate text-[15px] font-semibold">{c.name}</span>
              {c.demo && <DemoChip />}
            </span>
            <span className="block truncate text-xs text-mira-muted">{c.phone}</span>
          </span>
        </div>

        {/* Quem responde: um estado e uma ação, com as mesmas palavras da lista (Luvela ou Você). */}
        <div className="flex items-center gap-2 py-2 pl-4 pr-2 md:rounded-full md:bg-white md:py-1.5 md:pr-1.5 md:shadow-soft md:ring-1 md:ring-black/5">
          <span className="flex min-w-0 flex-1 items-center gap-1.5 text-sm font-medium">
            {isAgent ? (
              <Sparkles size={15} aria-hidden="true" className="shrink-0 text-emerald-700" />
            ) : (
              <Hand size={15} aria-hidden="true" className="shrink-0" />
            )}
            {isAgent ? 'A Luvela está respondendo' : 'Você está respondendo'}
          </span>
          <button
            type="button"
            onClick={() => setControl(c.id, isAgent ? 'human' : 'agent')}
            className={`${isAgent ? 'btn-primary' : 'btn-secondary'} min-h-11 shrink-0 px-3.5 text-sm`}
          >
            {isAgent ? 'Assumir' : 'Devolver para a Luvela'}
          </button>
        </div>
      </header>

      {/*
        Moldura do celular só no computador, como vitrine do WhatsApp. No celular, a própria tela já é um celular: a
        conversa ocupa o espaço que sobra, sem moldura nem barra de mentira.
      */}
      <div className="flex min-h-0 w-full flex-1 flex-col md:max-w-[380px] md:flex-none md:rounded-[44px] md:bg-mira-ink md:p-2.5 md:shadow-float">
        <div className="relative flex min-h-0 flex-1 flex-col overflow-hidden bg-white md:h-[min(720px,calc(100dvh-13rem))] md:min-h-[520px] md:flex-none md:rounded-[36px]">
          <div aria-hidden="true" className="absolute left-1/2 top-2 z-10 hidden h-6 w-24 -translate-x-1/2 rounded-full bg-mira-ink md:block" />
          <div className="hidden items-center gap-2 bg-[#008069] px-3 pb-2.5 pt-10 text-white md:flex">
            <Avatar name={c.name} color={c.color} />
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[15px] font-medium">{c.name}</span>
              <span className="block text-xs text-white">{c.phone}</span>
            </span>
          </div>

          <div
            ref={log}
            role="log"
            aria-label={`Conversa com ${c.name}`}
            className="phone-wallpaper scrollbar-thin flex min-h-0 flex-1 flex-col gap-1.5 overflow-y-auto px-3 py-3"
          >
            <span className="mx-auto mb-1 rounded-md bg-white/90 px-2 py-0.5 text-[11px] text-slate-500 shadow-sm">Hoje</span>
            {eventsAfter(null)}
            {c.messages.map((m) => (
              <Fragment key={m.id}>
                <Bubble message={m} />
                {eventsAfter(m.id)}
              </Fragment>
            ))}
            {typing && (
              <div role="status" className="self-end rounded-lg rounded-tr-none bg-[#d9fdd3] px-2.5 pb-2 pt-1.5 shadow-sm motion-safe:animate-fade-up">
                <span className="mb-1 flex items-center gap-1 text-[11px] font-medium text-emerald-700">
                  <Sparkles size={10} aria-hidden="true" /> Luvela · {quick}
                </span>
                <Dots className="bg-emerald-600" />
                <span className="sr-only">A Luvela está escrevendo</span>
              </div>
            )}
          </div>

          {/* A caixa de mensagem só aparece quando é você quem responde. */}
          {!isAgent && (
            <div className="shrink-0 bg-[#f0f2f5] p-2">
              {showSuggestion && (
                <div aria-live="polite">
                  {suggested ? (
                    <div className="mb-2 rounded-xl bg-white px-3 pb-0.5 pt-2 ring-1 ring-black/5 motion-safe:animate-fade-up">
                      <p className="flex items-center gap-1.5 text-xs font-semibold text-emerald-700">
                        <Sparkles size={13} aria-hidden="true" /> Sugestão da Luvela
                      </p>
                      <p className="mt-1 text-[14px] leading-snug text-mira-ink">{suggested}</p>
                      <div className="flex gap-1">
                        <button
                          type="button"
                          onClick={() => use(suggested)}
                          className="-ml-3 min-h-11 rounded-full px-3 text-sm font-semibold text-mira-blue transition-colors hover:bg-mira-blue/5"
                        >
                          Usar
                        </button>
                        {/* No modo demonstração a sugestão segue regras fixas: pedir outra traria a mesma. */}
                        {me?.agentMode === 'ai' && (
                          <button
                            type="button"
                            onClick={another}
                            className="min-h-11 rounded-full px-3 text-sm font-medium text-mira-muted transition-colors hover:bg-slate-100 hover:text-mira-ink"
                          >
                            Outra
                          </button>
                        )}
                      </div>
                    </div>
                  ) : (
                    <p className="mb-2 flex items-center gap-2 rounded-xl bg-white/70 px-3 py-2 text-xs text-mira-muted ring-1 ring-black/5">
                      <Sparkles size={13} aria-hidden="true" className="shrink-0 text-mira-green" />
                      <span className="font-medium">{quick}</span>
                      <Dots className="bg-mira-green" />
                      <span className="sr-only">Estou escrevendo uma sugestão</span>
                    </p>
                  )}
                </div>
              )}
              <form
                onSubmit={(e) => {
                  e.preventDefault()
                  send()
                }}
                className="flex items-end gap-2"
              >
                <input
                  ref={input}
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  placeholder="Mensagem"
                  aria-label="Mensagem para o cliente"
                  className="min-w-0 flex-1 rounded-full bg-white px-4 py-2.5 text-[16px] focus:outline-none focus:ring-2 focus:ring-mira-blue"
                />
                <button
                  type="submit"
                  aria-label="Enviar"
                  disabled={!text.trim()}
                  className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-[#00a884] text-white transition-opacity disabled:opacity-50"
                >
                  <Send size={17} aria-hidden="true" />
                </button>
              </form>
            </div>
          )}
        </div>
      </div>

      {/* Fora da conversa e só no exemplo: um teste de como a Luvela atende, que nunca vai para cliente de verdade. */}
      {c.demo && (
        <button
          type="button"
          onClick={simulate}
          disabled={typing}
          className="mx-auto my-2 min-h-11 shrink-0 rounded-full border border-dashed border-slate-300 px-5 text-sm font-medium text-mira-muted transition-colors hover:border-slate-400 hover:text-mira-ink disabled:opacity-50 md:mb-0 md:mt-4"
        >
          Testar: simular mensagem do cliente
        </button>
      )}
    </div>
  )
}
