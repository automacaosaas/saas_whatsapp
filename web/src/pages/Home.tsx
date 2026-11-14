import { ArrowRight, Check, Clock, Zap } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { FirstSteps } from '../components/FirstSteps'
import { NoticeFeed } from '../components/NoticeFeed'
import { PromptBox } from '../components/PromptBox'
import type { PromptFill, PromptSubmitOptions } from '../components/PromptBox'
import { Stagger, StaggerItem } from '../components/Stagger'
import { Avatar, ConnectorIcon } from '../components/ui'
import { needsOwner } from '../lib/assist'
import { FIRST_USE_NOTICES, useFirstStepsCard } from '../lib/firstSteps'
import { NOTICES_FOCUS, conversationState, dayLine, homeConnectors, homeConversations, homeRoutines } from '../lib/home'
import type { HomeState } from '../lib/home'
import { composerPaused } from '../lib/meter'
import { EASE } from '../lib/motion'
import { NEW_CHAT_PATH, newChatState } from '../lib/newChat'
import { useStore } from '../lib/store'
import { pickRoutineSuggestions } from '../lib/suggestions'
import type { RoutineSuggestion } from '../lib/suggestions'
import type { Conversation } from '../lib/types'
import { useMiraScreen } from '../lib/useMiraScreen'

const suggestions = [
  'Leia meu site e monte o cérebro da empresa',
  'Cobre quem está atrasado todo dia 5',
  'Lembre os clientes 1 dia antes do horário',
]

type Tab = 'conversas' | 'rotinas' | 'conexoes'

const tabs: { id: Tab; label: string; to: string }[] = [
  { id: 'conversas', label: 'Conversas', to: '/conversas' },
  { id: 'rotinas', label: 'Rotinas', to: '/rotinas' },
  { id: 'conexoes', label: 'Conexões', to: '/conexoes' },
]

/** Quantas rotinas prontas a aba Rotinas vazia oferece. */
const ROUTINE_IDEAS = 2

const card =
  'flex h-full gap-3 rounded-2xl bg-white p-3.5 ring-1 ring-black/5 transition duration-200 ease-mira hover:shadow-soft motion-safe:hover:-translate-y-0.5'
const emptyCard = 'rounded-2xl border border-dashed border-slate-300 p-4 sm:col-span-2 lg:col-span-3'

/**
 * O Início: a saudação com o resumo da Luvela, a caixa de mensagem, os avisos e, embaixo, até 3 itens por aba. Nada de
 * cliente de exemplo como se fosse real: as conversas de exemplo ficam na tela Conversas, e aqui o vazio explica.
 */
export function Home() {
  const { me, meter, connectors, automations, conversations, replying, watch } = useStore()
  const navigate = useNavigate()
  const location = useLocation()
  const reduceMotion = useReducedMotion()
  const [tab, setTab] = useState<Tab>('conversas')
  // O pedido que um passo dos "Primeiros passos" deixa na caixa, para o dono conferir e enviar (cada toque conta).
  const [fill, setFill] = useState<PromptFill | null>(null)
  const notices = useRef<HTMLDivElement>(null)
  const today = useMemo(() => dayLine(new Date()), [])
  const firstSteps = useFirstStepsCard()
  // O mês encheu e a caixa virou o aviso com a data de volta: os atalhos de um toque (as sugestões, as ideias de
  // rotina) levariam a um pedido que eu não posso responder agora, então saem junto. Voltam com a lua nova.
  const paused = composerPaused(meter)
  useMiraScreen('inicio')

  const firstName = me?.user.name.trim().split(' ')[0]
  const connected = connectors.filter((c) => c.connected).length
  const whatsapp = connectors.find((c) => c.id === 'whatsapp')
  const shownConversations = homeConversations(conversations)
  const shownRoutines = homeRoutines(automations)
  const shownConnectors = homeConnectors(connectors)
  const ideas = pickRoutineSuggestions(connectors, ROUTINE_IDEAS)
  // Com o cartão na tela, o aviso mais importante pode ser um dos que ele cobre (e saíram da lista): aí o resumo da
  // Luvela falaria de algo que não aparece, então fica a linha do dia.
  const briefHidden = firstSteps && FIRST_USE_NOTICES.has(watch?.notices[0]?.kind ?? '')
  const subtitle = (!briefHidden && watch?.brief) || today

  const start = (text: string, options?: PromptSubmitOptions) =>
    navigate(NEW_CHAT_PATH, { state: newChatState(text, options) })

  // A pílula "De olho" (no topo do celular ou na barra lateral) traz até aqui: rola até os avisos e põe o foco neles.
  // Depois o pedido sai do histórico, para recarregar a página não rolar de novo.
  const focus = (location.state as HomeState | null)?.focus
  useEffect(() => {
    if (focus !== NOTICES_FOCUS) return
    const panel = notices.current
    if (!panel) return
    panel.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' })
    panel.focus({ preventScroll: true })
    navigate(location.pathname, { replace: true, state: null })
  }, [focus, location.key, location.pathname, navigate, reduceMotion])

  return (
    <div className="relative h-full overflow-hidden">
      <div className="scrollbar-thin relative flex h-full flex-col overflow-y-auto">
        <Stagger className="flex flex-1 flex-col items-center px-4 pb-16 pt-8 sm:pt-12">
          {/* Com os "Primeiros passos" na tela, o cartão já pede o que esta pílula pede (IN3). */}
          {!firstSteps && (
            <StaggerItem>
              <Link
                to="/conexoes"
                className="flex min-h-11 items-center gap-2.5 rounded-full bg-white/90 py-1.5 pl-2 pr-4 text-sm font-medium shadow-soft ring-1 ring-black/5 backdrop-blur transition hover:bg-white"
              >
                <span className="flex -space-x-1.5">
                  <ConnectorIcon id="whatsapp" size="sm" />
                  <ConnectorIcon id="google_maps" size="sm" />
                  <ConnectorIcon id="site" size="sm" />
                </span>
                {connected > 0
                  ? `${connected} ${connected === 1 ? 'ferramenta autorizada' : 'ferramentas autorizadas'}`
                  : 'Conecte sua empresa'}
                <ArrowRight size={16} />
              </Link>
            </StaggerItem>
          )}

          <StaggerItem className={`${firstSteps ? 'mt-6 sm:mt-10' : 'mt-12 sm:mt-16'} text-center`}>
            {/* A saudação na voz da marca (Newsreader). */}
            <h1 className="font-serif text-[36px] font-normal leading-[1.05] tracking-[-0.02em] sm:text-[48px]">
              Oi{firstName ? `, ${firstName}` : ''}! Como posso ajudar?
            </h1>
            {/* O resumo da Luvela em uma frase (o aviso mais importante primeiro); enquanto ele não chega, a linha do dia. */}
            <p className="mx-auto mt-2 max-w-xl text-[15px] text-slate-700 sm:text-base">{subtitle}</p>
          </StaggerItem>

          <StaggerItem className="mt-8 w-full max-w-2xl">
            <PromptBox onSubmit={start} autoFocus fill={fill} />
          </StaggerItem>

          {!firstSteps && !paused && (
            <StaggerItem className="mt-4 flex max-w-2xl flex-wrap justify-center gap-2">
              {suggestions.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => start(s)}
                  className="min-h-11 rounded-full bg-mira-bg px-3.5 py-2 text-sm text-mira-ink ring-1 ring-black/5 transition duration-200 ease-mira hover:bg-white hover:ring-mira-ink/25 motion-safe:hover:-translate-y-0.5"
                >
                  {s}
                </button>
              ))}
            </StaggerItem>
          )}

          {/*
            "Primeiros passos" (IN3): os 3 passos do roteiro do ramo, logo abaixo da caixa. Ele mesmo decide se aparece
            (some no "Agora não" e quando tudo foi feito); enquanto aparece, saem a pílula, as sugestões e as abas.
          */}
          <FirstSteps onAsk={(text) => setFill((last) => ({ text, n: (last?.n ?? 0) + 1 }))} className="mt-6" />

          {/* Os avisos. A pílula "De olho" rola até aqui e põe o foco no painel. */}
          <div
            ref={notices}
            id="avisos"
            role="group"
            aria-labelledby="watch-title"
            tabIndex={-1}
            className="mt-10 w-full max-w-2xl scroll-mt-4 rounded-3xl"
          >
            <NoticeFeed firstSteps={firstSteps} />
          </div>
          {/* O uso do mês mora na lua, ao lado do microfone da caixa; o detalhe e a página ficam em Planos. */}
        </Stagger>

        {!firstSteps && (
          <motion.section
            aria-label="Resumo da empresa"
            className="mx-auto w-full max-w-5xl px-2 sm:px-4"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.25, duration: 0.35, ease: EASE }}
          >
            <div className="rounded-t-3xl bg-mira-bg/95 p-4 shadow-float backdrop-blur sm:p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex rounded-full bg-white p-1 ring-1 ring-black/5">
                  {tabs.map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      aria-pressed={tab === t.id}
                      onClick={() => setTab(t.id)}
                      className={`relative min-h-11 rounded-full px-3.5 py-1.5 text-sm transition-colors ${
                        tab === t.id ? 'font-semibold text-mira-ink' : 'text-mira-muted hover:text-mira-ink'
                      }`}
                    >
                      {tab === t.id && (
                        <motion.span layoutId="home-tab" className="absolute inset-0 rounded-full bg-mira-bg ring-1 ring-black/10" />
                      )}
                      <span className="relative">{t.label}</span>
                    </button>
                  ))}
                </div>
                <Link
                  to={tabs.find((t) => t.id === tab)!.to}
                  className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-mira-blue transition-colors hover:text-mira-ink"
                >
                  Ver tudo <ArrowRight size={15} />
                </Link>
              </div>

              <Stagger key={tab} className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {tab === 'conversas' &&
                  (shownConversations.length === 0 ? (
                    <StaggerItem className={emptyCard}>
                      <p className="text-sm text-slate-700">
                        As conversas com seus clientes aparecem aqui quando o WhatsApp estiver conectado de verdade.
                      </p>
                      <p className="mt-1 text-sm text-mira-muted">Enquanto isso, a tela Conversas tem um exemplo de como eu atendo.</p>
                      {!whatsapp?.connected && (
                        <Link to="/conexoes" className="btn-secondary mt-3 min-h-11 px-4 text-sm">
                          Conectar o WhatsApp
                        </Link>
                      )}
                    </StaggerItem>
                  ) : (
                    shownConversations.map((c) => (
                      <StaggerItem key={c.id}>
                        <ConversationCard conversation={c} writing={Boolean(replying[c.id])} />
                      </StaggerItem>
                    ))
                  ))}

                {tab === 'rotinas' &&
                  (automations.length === 0 ? (
                    <StaggerItem className={emptyCard}>
                      <p className="text-sm text-slate-700">
                        {paused
                          ? 'Nenhuma rotina ainda.'
                          : 'Nenhuma rotina ainda. Toque numa ideia: eu monto a rotina no chat e só guardo depois do seu ok.'}
                      </p>
                      {ideas.length > 0 && !paused && <RoutineIdeas ideas={ideas} onPick={start} />}
                    </StaggerItem>
                  ) : (
                    shownRoutines.map((a) => (
                      <StaggerItem key={a.id}>
                        <Link to="/rotinas" className={`${card} flex-col gap-1`}>
                          <span className="flex items-center gap-2 text-sm font-semibold">
                            <Zap size={15} aria-hidden="true" className={a.active ? 'text-emerald-600' : 'text-slate-500'} />
                            {a.title}
                          </span>
                          <span className="text-sm text-mira-muted">
                            {a.schedule}
                            {!a.active && ' · Pausada'}
                          </span>
                        </Link>
                      </StaggerItem>
                    ))
                  ))}

                {tab === 'conexoes' &&
                  shownConnectors.map((c) => (
                    <StaggerItem key={c.id}>
                      <Link to="/conexoes" className={`${card} items-center`}>
                        <ConnectorIcon id={c.id} />
                        <span className="min-w-0 flex-1">
                          <span className="block text-sm font-semibold">{c.name}</span>
                          <span className="block text-sm text-mira-muted">{c.connected ? 'Autorizado' : 'Não conectado'}</span>
                        </span>
                        {c.connected && <Check size={18} aria-hidden="true" className="text-emerald-600" />}
                      </Link>
                    </StaggerItem>
                  ))}
              </Stagger>
            </div>
          </motion.section>
        )}
      </div>
    </div>
  )
}

/** Uma conversa de cliente de verdade: o nome, a última mensagem e o estado dela numa linha, como na tela Conversas. */
function ConversationCard({ conversation: c, writing }: { conversation: Conversation; writing: boolean }) {
  const forYou = needsOwner(c)
  const mira = writing && c.control === 'agent'
  const tone = forYou ? 'font-semibold text-luvela-atencao-texto' : mira ? 'font-medium text-emerald-700' : 'text-mira-muted'
  return (
    <Link to={`/conversas?c=${c.id}`} className={card}>
      <Avatar name={c.name} color={c.color} />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-semibold">{c.name}</span>
        <span className="mt-0.5 block truncate text-sm text-mira-muted">{c.messages.at(-1)?.text}</span>
        <span className="mt-1 flex min-w-0 items-center gap-1.5 text-xs">
          {forYou && <span aria-hidden="true" className="h-2 w-2 shrink-0 rounded-full bg-luvela-atencao-grafico" />}
          <span className={`shrink-0 ${tone}`}>{conversationState(c, mira)}</span>
          <span className="min-w-0 truncate text-mira-muted">· {c.tag}</span>
        </span>
      </span>
    </Link>
  )
}

/** Rotinas prontas para começar com um toque (as mesmas da tela Rotinas): o pedido vai para o chat. */
function RoutineIdeas({ ideas, onPick }: { ideas: RoutineSuggestion[]; onPick: (text: string) => void }) {
  return (
    <ul aria-label="Ideias de rotina" className="mt-3 grid gap-2 sm:grid-cols-2">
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
