import { Check, Lock } from 'lucide-react'
import { AnimatePresence, MotionGlobalConfig, motion, useReducedMotion } from 'motion/react'
import type { ReactNode, Ref } from 'react'
import { useCallback, useEffect, useImperativeHandle, useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { chatLabel } from '../lib/ai'
import { api, ApiError, isRateLimited, usageStateOf } from '../lib/api'
import type { MessageOptions } from '../lib/api'
import type { IrisState } from '../lib/iris'
import { blockedAction, composerPaused } from '../lib/meter'
import { EASE } from '../lib/motion'
import { hasPlan } from '../lib/plans'
import type { MiraContext } from '../lib/screens'
import { useStore } from '../lib/store'
import type { ChatMessage, Connector, DismissReason, Me, MiraAction, Proposal, Thread } from '../lib/types'
import { useNow } from '../lib/useNow'
import { ActionList, DismissReasons, FeedbackButtons, QuickReplies } from './ActionCard'
import { ConnectSheet } from './ConnectForm'
import { MiraOrb } from './MiraOrb'
import { PromptBox } from './PromptBox'
import type { PromptSubmitOptions } from './PromptBox'
import { ErrorAlert } from './ui'
import { VoiceMark } from './VoiceMark'

/** A conversa que ainda não existe no servidor: ela nasce com a primeira mensagem. */
const NEW = 'novo'

/** A mensagem que a Luvela está respondendo e desde quando (o contador de tempo parte daí). */
interface Waiting {
  text: string
  since: number
}

interface Failed {
  error: ApiError
  /** O que a pessoa tinha escrito, para tentar de novo sem digitar outra vez. */
  text: string
  /** A marca "por voz" do envio que falhou: tentar de novo manda igual. */
  extra?: PromptSubmitOptions
}

const asApiError = (err: unknown) => (err instanceof ApiError ? err : new ApiError(0, 'Algo deu errado. Tente de novo.'))

/** A última resposta da Luvela na conversa (as do dono não contam). */
function lastReply(thread: Thread | null | undefined): ChatMessage | undefined {
  const messages = thread?.messages ?? []
  for (let i = messages.length - 1; i >= 0; i--) if (messages[i].role !== 'user') return messages[i]
  return undefined
}

/** As tarefas que, feitas, contam como "feito": anotar, corrigir uma informação e marcar um lembrete. */
const TASK_TYPES = new Set<string>(['remember_fact', 'correct_fact', 'create_reminder'])
/** Dinheiro, imposto e notas fiscais: uma resposta com qualquer um deles nunca mostra o "feito", nem quando deu certo. */
const SENSITIVE_TYPES = new Set<string>(['create_payable', 'ingest_document', 'accountant_package'])
/** Anotar ou corrigir uma informação do Financeiro (preço, chave Pix, forma de pagamento): o recibo mostra dinheiro. */
const FACT_TYPES = new Set<string>(['remember_fact', 'correct_fact'])

/**
 * A camada da informação: o pedido de anotar traz `layer`; o de corrigir não traz, mas o resultado dele, depois de
 * feito, traz (o mesmo que o servidor devolve para o Cérebro).
 */
const factLayer = (action: MiraAction) => action.payload?.layer ?? action.result?.layer

/** Uma ação que mexe com dinheiro, imposto ou notas: um tipo sensível ou uma informação do Financeiro. */
const touchesMoney = (action: MiraAction) =>
  SENSITIVE_TYPES.has(action.type) || (FACT_TYPES.has(action.type) && factLayer(action) === 'finance')

/**
 * O que a resposta foi, para o robô do botão (a regra do "feito", em brand/persona): `task` só quando ela concluiu uma
 * tarefa (anotou, corrigiu ou marcou um lembrete) sem pedir o ok do dono para nada, sem nada que falhou e sem mostrar
 * dinheiro, imposto ou notas (nem numa anotação do Financeiro). Qualquer outra resposta é `other` (o robô só fica com o
 * ponto de "tem resposta").
 */
function replyKind(message: ChatMessage | undefined): ThreadActivity['reply'] {
  if (!message) return null
  const actions = message.actions ?? []
  const task =
    actions.some((a) => a.status === 'executed' && TASK_TYPES.has(a.type)) &&
    !actions.some((a) => a.status === 'pending' || a.status === 'failed') &&
    !actions.some(touchesMoney) &&
    message.proposal?.status !== 'pending'
  return task ? 'task' : 'other'
}

/** O que o leitor de tela ouve de uma resposta nova: quem fala, o texto e os recibos do que eu fiz nela. */
function spoken(message: ChatMessage): string {
  const receipts = (message.actions ?? []).filter((a) => a.status === 'executed' && a.receipt).map((a) => a.receipt)
  return `Luvela: ${[message.text, ...receipts].join(' ')}`
}

/** Uma resposta que o envio daqui está esperando: a conversa (o id, ou "novo") e a última resposta de antes. */
interface Expecting {
  key: string
  before: string | null
}

/**
 * O que vai junto do texto: a tela de onde o dono chamou a Luvela (o painel) e a marca "por voz" (o texto veio de um
 * áudio). Sem nenhum dos dois, o pedido é só o texto.
 */
function messageOptions(context?: MiraContext, extra?: PromptSubmitOptions): MessageOptions | undefined {
  const options: MessageOptions = {}
  if (context) options.context = context
  if (extra?.via === 'voice') options.via = 'voice'
  return Object.keys(options).length > 0 ? options : undefined
}

function without<T>(all: Record<string, T>, key: string): Record<string, T> {
  if (!(key in all)) return all
  const rest = { ...all }
  delete rest[key]
  return rest
}

/** O que dá para pedir à conversa de fora dela: a página do Chat e, depois, o painel da Luvela. */
export interface ChatThreadHandle {
  /**
   * Começa uma conversa nova com este pedido (o que veio do Início, por exemplo), sem passar pela caixa. Com
   * `{ via: 'voice' }`, o pedido veio de um áudio e a mensagem fica marcada "por voz".
   */
  start: (text: string, options?: PromptSubmitOptions) => void
  /** O mesmo que escrever na caixa e enviar. `false`: ainda não dá (a Luvela está respondendo ou a conversa não abriu). */
  send: (text: string, options?: PromptSubmitOptions) => boolean
}

export interface ChatThreadProps {
  /** A conversa aberta, ou `null` para uma conversa nova, que nasce no servidor com a primeira mensagem. */
  threadId: string | null
  /** De onde o dono chamou a Luvela (o painel manda a tela). Vai junto de cada mensagem; sem ele, só o texto vai. */
  context?: MiraContext
  /** Painel estreito: sem o título da conversa (quem usa mostra o seu) e com menos espaço em volta. */
  compact?: boolean
  /** O título enquanto a conversa nova ainda não existe no servidor (o pedido que abriu o chat). */
  draftTitle?: string
  /** A conversa nova está saindo agora, antes de o servidor responder (a página marca o histórico do navegador). */
  onStart?: (text: string) => void
  /** A conversa nova foi criada: a página vai para o endereço dela; o painel guarda o id. */
  onCreated?: (thread: Thread) => void
  /** A Luvela começou ou parou de responder aqui, ou o envio não saiu (o painel mostra isso no robô do botão). */
  onActivity?: (activity: ThreadActivity) => void
  /** O que vem antes das mensagens, dentro da rolagem (o painel põe a saudação e as sugestões da tela). */
  lead?: ReactNode
  /** No cabeçalho, ao lado do título (a página do Chat põe o "Apagar conversa"). */
  headerAction?: ReactNode
  /** A conversa está à vista (o painel fechado só some): fora dela, uma gravação em curso para. Padrão: sim. */
  active?: boolean
  ref?: Ref<ChatThreadHandle>
}

/** O que a conversa está vivendo agora, para quem está de fora (o robô do botão, com o painel fechado). */
export interface ThreadActivity {
  /** Desde quando a Luvela está respondendo; `null` quando não está. */
  waitingSince: number | null
  /** O último envio não saiu (a conversa mostra o erro com "Tentar de novo"). */
  failed: boolean
  /**
   * A última resposta, quando a espera acaba: `task` se ela concluiu uma tarefa (o robô mostra o "feito"), `other`
   * para qualquer outra; `null` enquanto espera, com erro ou sem resposta.
   */
  reply: 'task' | 'other' | null
}

/**
 * A conversa com a Luvela: as mensagens, os cartões de proposta e os recibos, a espera, os erros e a caixa. Serve à
 * página do Chat e ao painel da Luvela; quem usa cuida do endereço e do que fica em volta.
 */
export function ChatThread({
  threadId,
  context,
  compact = false,
  draftTitle,
  onStart,
  onCreated,
  onActivity,
  lead,
  headerAction,
  active = true,
  ref,
}: ChatThreadProps) {
  const { me, meter, threads, threadList, loadThread, createThread, sendMessage } = useStore()
  const reduceMotion = Boolean(useReducedMotion())
  // Tudo é guardado pelo id da conversa: trocar de chat não leva junto a espera, o erro ou o "não achei".
  const [pending, setPending] = useState<Record<string, Waiting>>({})
  const [failed, setFailed] = useState<Record<string, Failed>>({})
  const [loadErrors, setLoadErrors] = useState<Record<string, ApiError>>({})
  const latest = useRef({ loadThread, createThread, sendMessage, context, onStart, onCreated, onActivity })
  const bottom = useRef<HTMLDivElement>(null)
  // A conversa que nasceu aqui com o primeiro pedido (de "novo" para o id dela continua sendo a mesma caixa).
  const born = useRef<string | null>(null)
  // A resposta que o último envio daqui espera: só ela é anunciada ao leitor de tela.
  const expecting = useRef<Expecting | null>(null)
  const [heard, setHeard] = useState({ text: '', n: 0 })

  useEffect(() => {
    latest.current = { loadThread, createThread, sendMessage, context, onStart, onCreated, onActivity }
  })

  const isNew = threadId === null
  const key = threadId ?? NEW
  const thread = threadId === null ? null : threads[threadId]
  const waiting = pending[key]
  const failure = failed[key]
  const loadError = threadId === null ? undefined : loadErrors[threadId]
  const loading = !isNew && !thread && !loadError

  // Conversa nova: nasce no servidor com o primeiro pedido. Quem usa fica sabendo quando ela sai e quando fica pronta.
  const startNew = useCallback((text: string, extra?: PromptSubmitOptions) => {
    const { createThread, context, onStart } = latest.current
    setPending((all) => ({ ...all, [NEW]: { text, since: Date.now() } }))
    setFailed((all) => without(all, NEW))
    expecting.current = { key: NEW, before: null }
    onStart?.(text)
    // Sem contexto nem voz, o pedido é o de sempre: só o texto.
    const options = messageOptions(context, extra)
    const request = options ? createThread(text, options) : createThread(text)
    request
      .then((t) => {
        born.current = t.id
        if (expecting.current?.key === NEW) expecting.current = { key: t.id, before: null }
        latest.current.onCreated?.(t)
      })
      .catch((err) => setFailed((all) => ({ ...all, [NEW]: { error: asApiError(err), text, extra } })))
      .finally(() => setPending((all) => without(all, NEW)))
  }, [])

  // Conversa existente que ainda não está na memória (veio do menu, de um aviso ou de um link).
  const cached = Boolean(thread)
  useEffect(() => {
    if (threadId === null || cached || loadError) return
    let alive = true
    latest.current.loadThread(threadId).catch((err) => {
      if (alive) setLoadErrors((all) => ({ ...all, [threadId]: asApiError(err) }))
    })
    return () => {
      alive = false
    }
  }, [threadId, cached, loadError])

  // Para quem pede menos movimento, a conversa pula para o fim, sem rolar animada (como no Início e em Conversas).
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth' })
  }, [thread?.messages.length, waiting, failure, reduceMotion])

  // O histórico não é lido de novo ao abrir ou trocar de conversa: quando a resposta que o envio daqui esperava chega,
  // só ela vai para a região de status (o mesmo texto duas vezes seguidas ganha um espaço, para ser lido de novo).
  useEffect(() => {
    const wanted = expecting.current
    if (!wanted || wanted.key !== key || waiting) return
    if (failure) {
      expecting.current = null
      return
    }
    const reply = lastReply(thread)
    if (!reply || reply.id === wanted.before) return
    expecting.current = null
    setHeard((h) => ({ text: spoken(reply), n: h.n + 1 }))
  }, [key, thread, waiting, failure])

  // A caixa é de uma conversa só: trocar de conversa (ou começar uma nova) abre a caixa vazia, e um rascunho nunca vai
  // para a conversa errada. A conversa que acabou de nascer aqui é a mesma: o que a pessoa escreveu enquanto eu
  // respondia continua na caixa.
  const [composer, setComposer] = useState({ thread: threadId, n: 0 })
  if (composer.thread !== threadId) {
    const continued = composer.thread === null && threadId !== null && born.current === threadId
    setComposer({ thread: threadId, n: continued ? composer.n : composer.n + 1 })
  }

  // Quem está de fora (o painel fechado) fica sabendo quando a Luvela começa ou para de responder aqui, e o que foi a
  // resposta. A conversa entra nas dependências: no mesmo render em que a espera acaba, a resposta nova já está nela.
  // Só o que mudou é contado (a conversa buscada de novo durante a leitura de um site não acorda quem está de fora).
  const reported = useRef<ThreadActivity | null>(null)
  useEffect(() => {
    const reply = waiting || failure ? null : replyKind(lastReply(thread))
    const next: ThreadActivity = { waitingSince: waiting?.since ?? null, failed: Boolean(failure), reply }
    const last = reported.current
    if (last && last.waitingSince === next.waitingSince && last.failed === next.failed && last.reply === next.reply) return
    reported.current = next
    latest.current.onActivity?.(next)
  }, [waiting, failure, thread])

  const send = (text: string, extra?: PromptSubmitOptions): boolean => {
    // A Luvela ainda está respondendo aqui (ou a conversa nem abriu): o texto fica na caixa.
    if (pending[key] || loading || loadError) return false
    if (threadId === null) {
      startNew(text, extra)
      return true
    }
    const target = threadId
    const { sendMessage, context } = latest.current
    expecting.current = { key: target, before: lastReply(thread)?.id ?? null }
    setPending((all) => ({ ...all, [target]: { text, since: Date.now() } }))
    setFailed((all) => without(all, target))
    const options = messageOptions(context, extra)
    const request = options ? sendMessage(target, text, options) : sendMessage(target, text)
    request
      .catch((err) => setFailed((all) => ({ ...all, [target]: { error: asApiError(err), text, extra } })))
      .finally(() => setPending((all) => without(all, target)))
    return true
  }

  useImperativeHandle(ref, () => ({ start: startNew, send }))

  if (loadError) {
    return loadError.status === 404 ? (
      <div className="flex h-full flex-col items-center justify-center gap-3 px-6 text-center">
        <p className="font-semibold">Não achei essa conversa</p>
        <Link to="/" className="inline-flex min-h-11 items-center text-sm font-medium text-mira-blue hover:underline">
          Voltar para o início
        </Link>
      </div>
    ) : (
      <div className="flex h-full flex-col items-center justify-center gap-3 px-6 text-center">
        <p role="alert" className="font-semibold">
          Não consegui abrir essa conversa agora.
        </p>
        <p className="max-w-xs text-sm text-mira-muted">{loadError.message}</p>
        <button
          type="button"
          onClick={() => setLoadErrors((all) => (threadId === null ? all : without(all, threadId)))}
          className="btn-primary min-h-11 px-5 text-sm"
        >
          Tentar de novo
        </button>
      </div>
    )
  }

  const title =
    thread?.title ?? (isNew ? (waiting?.text ?? failure?.text ?? draftTitle) : threadList.find((t) => t.id === threadId)?.title) ?? ''
  const demo = me?.agentMode === 'demo'

  return (
    <div className="flex h-full flex-col">
      {compact ? (
        demo && (
          <p className="bg-luvela-atencao-fundo px-4 py-2 text-xs text-luvela-atencao-texto">
            <span className="font-semibold">Modo demonstração:</span> por enquanto eu respondo com exemplos.
          </p>
        )
      ) : (
        <header className="border-b border-slate-100">
          <div className="flex min-h-[3.25rem] items-center gap-3 px-5 py-3.5">
            {/* Até duas linhas: no celular, o título inteiro de um pedido comum cabe (ele não aparece em outro lugar). */}
            <h1 className="line-clamp-2 min-w-0 flex-1 break-words text-[15px] font-semibold">{title}</h1>
            {headerAction}
          </div>
          {demo && (
            <p className="border-t border-luvela-atencao-grafico/30 bg-luvela-atencao-fundo px-5 py-2 text-xs text-luvela-atencao-texto">
              <span className="font-semibold">Modo demonstração:</span> por enquanto eu respondo com exemplos.
            </p>
          )}
        </header>
      )}

      <div className="scrollbar-thin flex-1 overflow-y-auto">
        {lead}
        {/*
          aria-live="off": abrir ou trocar de conversa não lê o histórico inteiro em voz alta. O que chega de novo vai para
          a região de status lá embaixo (a resposta da Luvela) ou tem a sua própria (a espera, o erro).
        */}
        <div
          role="log"
          aria-label="Conversa com a Luvela"
          aria-live="off"
          className={compact ? 'flex flex-col gap-4 px-4 py-4' : 'mx-auto flex max-w-2xl flex-col gap-5 px-4 py-8'}
        >
          {thread?.messages.map((m, i, all) => (
            <Bubble
              key={m.id}
              message={m}
              threadId={thread.id}
              last={i === all.length - 1}
              // As respostas rápidas valem só na última resposta e enquanto a Luvela não está respondendo. Com o mês
              // cheio (a caixa virou o aviso), elas saem: o toque mandaria um pedido que eu não posso responder agora.
              onQuickReply={waiting || composerPaused(meter) ? undefined : send}
            />
          ))}
          {loading && (
            <p role="status" className="text-center text-sm text-mira-muted">
              Abrindo a conversa…
            </p>
          )}
          {waiting && <Bubble message={{ id: 'pending', role: 'user', text: waiting.text, proposal: null }} threadId="" />}
          {failure && (
            <>
              <Bubble message={{ id: 'failed', role: 'user', text: failure.text, proposal: null }} threadId="" />
              <ErrorAlert error={failure.error}>
                <FailureAction
                  error={failure.error}
                  plan={meter?.plan ?? me?.plan}
                  onRetry={() => send(failure.text, failure.extra)}
                />
              </ErrorAlert>
            </>
          )}
          <AnimatePresence>
            {waiting && (
              <Typing
                key="typing"
                // No modo econômico (o mês encheu, Pro e Studio), eu respondo pela resposta rápida.
                label={me?.agentMode === 'ai' ? `${chatLabel(me, meter)}…` : 'Preparando um exemplo…'}
                since={waiting.since}
              />
            )}
          </AnimatePresence>
          <div ref={bottom} />
        </div>
      </div>

      <div className={compact ? 'w-full px-3 pb-3' : 'mx-auto w-full max-w-2xl px-4 pb-4'}>
        <PromptBox key={composer.n} onSubmit={send} busy={Boolean(waiting)} compact autoFocus active={active} />
      </div>
      {/* A resposta nova da Luvela, dita uma vez (uma região viva sem o papel "status": a espera e os erros têm o deles). */}
      <p aria-live="polite" aria-atomic="true" data-testid="mira-reply-said" className="sr-only">
        {heard.text}
        {heard.n % 2 === 1 ? NBSP : ''}
      </p>
    </div>
  )
}

/**
 * O que vem depois do erro de um envio: "Tentar de novo"; quando o envio voltou da lua do mês (o mês encheu), tentar de
 * novo não adianta até o dia 1º, então o caminho é o dos planos: "Ver planos" no Pro, "Conhecer o Pro" no Grátis e
 * nada no Studio (a frase do servidor já diz a data).
 */
function FailureAction({ error, plan, onRetry }: { error: ApiError; plan: Me['plan'] | undefined; onRetry: () => void }) {
  if (usageStateOf(error)) {
    const action = blockedAction(plan)
    if (!action) return null
    return (
      <>
        {' '}
        <Link to={action.to} className="inline-flex min-h-11 items-center font-semibold underline">
          {action.label}
        </Link>
      </>
    )
  }
  return (
    <>
      {' '}
      <button type="button" onClick={onRetry} className="inline-flex min-h-11 items-center font-semibold underline">
        Tentar de novo
      </button>
    </>
  )
}

/**
 * A Luvela escrevendo a resposta: no lugar do avatar, o robô pensando (a pupila dá voltas lentas; parada para quem pede
 * menos movimento) e, ao lado, o modo de trabalho da IA ("Pensando a fundo…").
 */
function Typing({ label, since }: { label: string; since: number }) {
  return (
    <motion.div
      className="flex items-center gap-3"
      role="status"
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, transition: { duration: 0.15 } }}
    >
      <MiraAvatar state="thinking" />
      <Working label={label} since={since} />
    </motion.div>
  )
}

/** Antes disso a espera é normal, e um número correndo só distrairia. */
const SHOW_TIME_AFTER_S = 8

/** "12 s", "1 min 5 s". */
function elapsedText(seconds: number) {
  if (seconds < 60) return `${seconds} s`
  const rest = seconds % 60
  return `${Math.floor(seconds / 60)} min${rest ? ` ${rest} s` : ''}`
}

/**
 * A Luvela trabalhando: a tarefa em poucas palavras e, depois de alguns segundos, o tempo passando, para o dono ver
 * que ela não travou. Com `iris`, o robô pequeno agindo vem antes (o cartão de uma proposta aprovada); na resposta,
 * quem mostra que ela pensa é o robô do avatar. O tempo fica escondido do leitor de tela: a região de status não é
 * anunciada de novo a cada segundo. Nunca mostra etapas: o servidor não conta em qual delas a Luvela está.
 */
function Working({ label, since, iris = false }: { label: string; since: number; iris?: boolean }) {
  const now = useNow(true, 1000)
  const seconds = Math.max(0, Math.floor((now.getTime() - since) / 1000))
  return (
    <>
      {iris && <MiraOrb size={22} state="acting" />}
      <span className="text-sm font-medium text-mira-muted">
        {label}
        {seconds >= SHOW_TIME_AFTER_S && (
          <span aria-hidden="true" className="tabular-nums">
            {' · '}
            {elapsedText(seconds)}
          </span>
        )}
      </span>
    </>
  )
}

/** O robô de 28 px no lugar do avatar da Luvela: parado nas mensagens, pensando enquanto ela responde. */
function MiraAvatar({ state = 'idle' }: { state?: IrisState }) {
  return (
    <span className="mt-0.5 shrink-0" aria-hidden="true">
      <MiraOrb size={28} state={state} />
    </span>
  )
}

interface BubbleProps {
  message: ChatMessage
  threadId: string
  /** A última mensagem da conversa: só nela aparecem as respostas rápidas. */
  last?: boolean
  onQuickReply?: (text: string) => void
}

function Bubble({ message, threadId, last = false, onQuickReply }: BubbleProps) {
  if (message.role === 'user') {
    return (
      <motion.div
        className="ml-auto max-w-[85%] whitespace-pre-wrap rounded-3xl rounded-br-lg bg-slate-100 px-4 py-2.5 text-[15px]"
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
      >
        {message.text}
        {/* Veio de um áudio: "por voz · Corrigir" (o texto volta para a caixa desta conversa). */}
        {message.via === 'voice' && <VoiceMark text={message.text} />}
      </motion.div>
    )
  }
  return (
    <motion.div className="flex gap-3" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
      <MiraAvatar />
      <div className="min-w-0 flex-1">
        <p className="whitespace-pre-wrap text-[15px] leading-relaxed text-slate-800">{message.text}</p>
        {message.proposal && <ProposalCard proposal={message.proposal} messageId={message.id} threadId={threadId} />}
        {/* F1.3: o que a Luvela fez (recibos) ou pede (cartões) nesta resposta. */}
        {message.actions && message.actions.length > 0 && <ActionList actions={message.actions} />}
        {last && onQuickReply && message.suggestions && message.suggestions.length > 0 && (
          <QuickReplies suggestions={message.suggestions} onPick={onQuickReply} />
        )}
        {threadId && <FeedbackButtons threadId={threadId} messageId={message.id} value={message.feedback ?? null} />}
      </div>
    </motion.div>
  )
}

type Decision = 'accept' | 'dismiss'

/** O que um cartão de proposta está vivendo agora (veja `useCard`). */
interface CardState {
  /** A decisão a caminho do servidor e desde quando (o contador parte daí). */
  busy?: { decision: Decision; since: number }
  /** O que a Luvela contou ao aceitar, por exemplo "Li o site e guardei 5 informações novas no Cérebro.". */
  note?: string
  error?: ApiError
  /** Descartada agora, aqui: o cartão oferece o motivo de um toque (depois de recarregar, não pergunta de novo). */
  asked?: boolean
}

/**
 * O estado de cada cartão mora fora dele, pelo id da mensagem: aprovar a leitura do site pode levar minutos, e quem sai
 * da conversa e volta continua vendo a Luvela trabalhar (com o tempo certo), em vez dos botões de novo. Vale enquanto o
 * app está aberto; recarregar a página começa do que o servidor mandar.
 */
const cards = new Map<string, CardState>()
const cardListeners = new Set<() => void>()
const NO_CARD: CardState = {}

function patchCard(messageId: string, patch: CardState) {
  const next = { ...cards.get(messageId), ...patch }
  if (next.busy || next.note || next.error || next.asked) cards.set(messageId, next)
  else cards.delete(messageId)
  cardListeners.forEach((listener) => listener())
}

function subscribeCards(listener: () => void) {
  cardListeners.add(listener)
  return () => {
    cardListeners.delete(listener)
  }
}

function useCard(messageId: string): CardState {
  return useSyncExternalStore(subscribeCards, () => cards.get(messageId) ?? NO_CARD)
}

/** Espaço que não quebra: o "·" fica junto do que vem depois dele quando a linha quebra. */
const NBSP = String.fromCharCode(160)

/** De quanto em quanto tempo a conversa é buscada de novo enquanto o site está sendo lido (estado `reading`). */
const READING_POLL_MS = 4000

/** "Todo dia 5, às 9h · WhatsApp". */
const scheduleLine = (p: Proposal) => [p.schedule, p.channel].filter(Boolean).join(` ·${NBSP}`)

/** O endereço do jeito que o dono fala: "clinicasorriso.com.br", sem "https://" nem "www.". */
function siteName(url: string) {
  try {
    return new URL(/^https?:\/\//i.test(url) ? url : `https://${url}`).hostname.replace(/^www\./, '')
  } catch {
    return url
  }
}

/**
 * Uma linha verdadeira hoje do que está em jogo, antes de decidir: o que acontece e como voltar atrás. Rotinas ficam
 * guardadas (ainda não rodam) e têm a chave de pausa em Rotinas; sem a IA ligada, aprovar a leitura só guarda o link.
 */
function stakeLine(p: Proposal, me: Me | null): string | null {
  switch (p.kind) {
    case 'automation':
      return 'Eu guardo em Rotinas, e você pausa quando quiser.'
    case 'brain':
      return me?.agentMode === 'demo'
        ? 'Por enquanto eu só guardo o link. Nada muda no seu site.'
        : 'Eu só leio o site, não mudo nada nele.'
    case 'connect':
      return 'Você muda a permissão ou desconecta quando quiser.'
    default:
      return null
  }
}

/** A tarefa em poucas palavras, enquanto o servidor responde (no lugar de um "Fazendo…" genérico). */
function workingLabel(p: Proposal, me: Me | null) {
  if (p.kind === 'brain') return me?.agentMode === 'demo' ? 'Guardando o link…' : 'Lendo seu site…'
  if (p.kind === 'automation') return 'Salvando a rotina…'
  return 'Salvando…'
}

interface ReceiptInfo {
  result: string
  /** O detalhe principal, tirado da própria proposta: a agenda e o canal, ou o site. */
  detail: string
  link: { to: string; label: string } | null
}

/** O recibo de uma proposta aceita: o que foi feito, o detalhe principal e onde ver o resultado. */
function receiptOf(p: Proposal, note?: string): ReceiptInfo {
  // A nota do servidor diz melhor o que aconteceu; ela só vive na memória do app (recarregar volta ao texto fixo).
  const said = note?.trim().replace(/\.$/, '')
  switch (p.kind) {
    case 'automation':
      return { result: said || 'Rotina salva', detail: scheduleLine(p), link: { to: '/rotinas', label: 'Ver em Rotinas' } }
    case 'brain':
      return {
        result: said || 'Site adicionado ao Cérebro',
        detail: p.url ? siteName(p.url) : '',
        link: { to: '/cerebro', label: 'Ver no Cérebro' },
      }
    case 'connect':
      // Conectar, hoje, guarda a permissão: a ligação de verdade com a ferramenta vem depois.
      return { result: said || 'Permissão guardada', detail: '', link: { to: '/conexoes', label: 'Ver em Conexões' } }
    default:
      return { result: said || 'Feito', detail: '', link: null }
  }
}

// Decisão do tamanho do dedo: abaixo de 640 px, duas pílulas iguais lado a lado (44 px); acima, o par compacto.
// Com um rótulo comprido que não cabe na metade, cada pílula fica com a sua largura ou desce para a linha de baixo.
const pill = 'min-h-11 min-w-fit flex-1 px-4 text-sm sm:flex-none'
const action = `btn-primary ${pill}`
const secondary = `inline-flex items-center justify-center rounded-full font-medium text-slate-600 ring-1 ring-slate-200 transition-colors hover:bg-slate-100 hover:text-mira-ink disabled:pointer-events-none disabled:text-slate-400 sm:ring-0 ${pill}`

/** A folha de conectar, aberta sobre a conversa, com a ferramenta da hora em que abriu (para sair animada igual). */
interface ConnectSheetState {
  open: boolean
  tool: Connector | null
}

function ProposalCard({ proposal, messageId, threadId }: { proposal: Proposal; messageId: string; threadId: string }) {
  const { me, connectors, decide, loadThread } = useStore()
  const navigate = useNavigate()
  const reduceMotion = useReducedMotion()
  const { busy, note, error, asked } = useCard(messageId)
  const root = useRef<HTMLDivElement>(null)
  const [sheet, setSheet] = useState<ConnectSheetState>({ open: false, tool: null })
  const connectedHere = useRef(false)
  // O site está sendo lido (o dono aprovou em outra aba, ou recarregou no meio): a Luvela segue trabalhando, sem recibo
  // antes da hora, e a conversa é buscada de novo até a leitura acabar.
  const reading = proposal.status === 'reading' && !busy
  const [readingStart] = useState(() => (proposal.readingSince ? Date.parse(proposal.readingSince) : Date.now()))
  useEffect(() => {
    if (!reading) return
    const timer = setInterval(() => void loadThread(threadId).catch(() => undefined), READING_POLL_MS)
    return () => clearInterval(timer)
  }, [reading, loadThread, threadId])

  // Aprovada, a Luvela trabalha até o servidor responder; descartar é rápido e só desliga os botões.
  const phase = busy?.decision === 'accept' || reading ? 'busy' : proposal.status
  const decided = phase === 'accepted' || phase === 'dismissed'
  const dismissed = phase === 'dismissed'
  // Os passos se recolhem e o recibo abre pela altura. Para quem pede menos movimento (ou com as animações
  // desligadas), a troca é na hora, sem nem medir a altura.
  const still = Boolean(reduceMotion) || MotionGlobalConfig.skipAnimations
  const collapse = { duration: 0.3, ease: EASE }
  const opening = still ? {} : { initial: { height: 0, opacity: 0 }, animate: { height: 'auto', opacity: 1 }, transition: collapse }
  const closing = still ? {} : { exit: { height: 0, opacity: 0 }, transition: collapse }

  // O botão tocado some (vira "trabalhando" e depois o recibo): o foco vai para o que ficou no lugar, sem cair no
  // começo da página. Quem já está em outro lugar (escrevendo na caixa, por exemplo) continua onde está.
  const shown = useRef(phase)
  useLayoutEffect(() => {
    if (shown.current === phase) return
    shown.current = phase
    const active = document.activeElement
    if (active && active !== document.body && !root.current?.contains(active)) return
    root.current?.querySelector<HTMLElement>('[data-anchor]')?.focus({ preventScroll: true })
  }, [phase])

  // Conectou pela folha: o botão que a abriu sumiu (o cartão virou o recibo), então o foco vai para o que ficou no
  // lugar. Roda depois de a folha fechar e devolver o foco a quem a abriu.
  useEffect(() => {
    if (sheet.open || !connectedHere.current) return
    connectedHere.current = false
    root.current?.querySelector<HTMLElement>('[data-anchor]')?.focus({ preventScroll: true })
  }, [sheet.open])

  const run = async (decision: Decision) => {
    if (cards.get(messageId)?.busy) return
    patchCard(messageId, { busy: { decision, since: Date.now() }, error: undefined })
    let outcome: CardState = {}
    try {
      const said = await decide(threadId, messageId, decision)
      if (said) outcome = { note: said }
      if (decision === 'dismiss') outcome = { ...outcome, asked: true }
    } catch (err) {
      const e = asApiError(err)
      // Já decidida em outro lugar (outra aba, ou o servidor aprovou sozinho): mostra como ela ficou de verdade.
      if (e.status === 409 && e.message.includes('já foi decidida')) {
        try {
          await loadThread(threadId)
        } catch {
          outcome = { error: e }
        }
      } else outcome = { error: e }
    }
    patchCard(messageId, { busy: undefined, ...outcome })
  }

  const isPro = hasPlan(me?.plan, 'pro')
  // A ferramenta que a Luvela pede, como a loja conhece (sem a lista de conexões, o pedido leva para Conexões).
  const tool = proposal.kind === 'connect' ? connectors.find((c) => c.id === proposal.connectorId) : undefined
  // A ferramenta pedida já está conectada: a proposta pode ser dada como feita.
  const connected = Boolean(tool?.connected)
  // Ainda não dá para conectar: a ferramenta chega em breve (o servidor recusaria).
  const soon = Boolean(tool?.comingSoon && !connected)
  // É do Pro e a empresa está no Grátis: a rotina, ou a ferramenta que ela pede, espera o plano.
  const blocked =
    proposal.kind === 'automation' ? !isPro : Boolean(tool && !connected && !soon && tool.proOnly && !isPro)
  const detail = proposal.kind === 'automation' ? scheduleLine(proposal) : proposal.kind === 'brain' ? (proposal.url ?? '') : ''
  const stake = blocked
    ? null
    : soon && tool
      ? `Ainda não dá para conectar ${tool.name}: chega em breve.`
      : stakeLine(proposal, me)

  let primary: ReactNode = null
  if (blocked) {
    primary = (
      <Link to="/planos" data-anchor className={action}>
        <Lock size={14} aria-hidden="true" /> Ativar no plano Pro
      </Link>
    )
  } else if (proposal.kind === 'connect' && !connected) {
    // Conectar sem sair da conversa: a folha de Conexões abre aqui, para a ferramenta pedida.
    if (tool && !soon) {
      primary = (
        <button
          type="button"
          data-anchor
          disabled={Boolean(busy)}
          onClick={() => setSheet({ open: true, tool })}
          className={action}
        >
          Conectar {tool.name}
        </button>
      )
    } else if (!tool) {
      primary = (
        <button type="button" data-anchor onClick={() => navigate('/conexoes')} className={action}>
          Ir para Conexões
        </button>
      )
    }
  } else {
    primary = (
      <button type="button" data-anchor disabled={Boolean(busy)} onClick={() => void run('accept')} className={action}>
        {proposal.kind === 'connect' ? 'Pronto, conectei' : proposal.kind === 'automation' ? 'Aprovar' : 'Pode fazer'}
      </button>
    )
  }

  return (
    // A proposta "abre": cresce a partir do topo logo depois da resposta da Luvela. Decidida, fica calma, sem a faixa.
    <motion.div
      ref={root}
      className={`mt-3 origin-top overflow-hidden rounded-2xl bg-white ring-1 transition-shadow duration-300 ease-mira motion-reduce:transition-none ${
        decided ? 'ring-slate-200' : 'shadow-soft ring-black/10'
      }`}
      initial={{ opacity: 0, y: 10, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ delay: 0.12, duration: 0.35, ease: EASE }}
    >
      <div
        className={`border-l-4 px-4 py-3 transition-colors duration-300 ease-mira motion-reduce:transition-none ${
          decided ? 'border-transparent' : 'border-mira-ink bg-mira-ink/[.04]'
        }`}
      >
        <div data-anchor={dismissed || undefined} tabIndex={dismissed ? -1 : undefined} className="flex items-baseline gap-3">
          <p className={`min-w-0 flex-1 text-sm ${dismissed ? 'font-medium text-mira-muted' : 'font-semibold'}`}>
            {proposal.title}
          </p>
          {dismissed && <span className="shrink-0 text-xs font-medium text-mira-muted">Descartado</span>}
        </div>
        {dismissed && asked && (
          <DismissReasons
            onPick={async (reason: DismissReason) => {
              await api.decide(threadId, messageId, 'dismiss', reason)
            }}
          />
        )}
        {!decided && detail && <p className="mt-0.5 truncate text-xs text-mira-muted">{detail}</p>}
        <AnimatePresence initial={false}>
          {phase === 'accepted' && (
            <motion.div key="receipt" data-anchor tabIndex={-1} className="overflow-hidden" {...opening}>
              <Receipt {...receiptOf(proposal, note)} />
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Decidida, os passos e os botões se recolhem: uma conversa longa não se enche de cartões grandes. */}
      <AnimatePresence initial={false}>
        {!decided && (
          <motion.div key="body" className="overflow-hidden" {...closing}>
            {proposal.steps.length > 0 && (
              <ol className="space-y-2 px-4 py-3">
                {proposal.steps.map((s, i) => (
                  <li key={`${i}-${s}`} className="flex gap-2.5 text-sm text-slate-700">
                    <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-mira-ink/[.08] text-xs font-semibold text-mira-ink">
                      {i + 1}
                    </span>
                    {s}
                  </li>
                ))}
              </ol>
            )}
            <div className="border-t border-slate-100 px-4 py-3">
              {phase === 'busy' ? (
                <div data-anchor tabIndex={-1} role="status" className="flex min-h-11 items-center gap-2.5">
                  <Working iris label={workingLabel(proposal, me)} since={busy?.since ?? readingStart} />
                </div>
              ) : (
                <>
                  {stake && <p className="mb-2.5 text-xs text-mira-muted">{stake}</p>}
                  <div className="flex flex-wrap items-center gap-2">
                    {primary}
                    <button type="button" disabled={Boolean(busy)} onClick={() => void run('dismiss')} className={secondary}>
                      Agora não
                    </button>
                  </div>
                  {error && <DecisionError error={error} />}
                </>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Fora do que se recolhe: conectar dá a proposta como feita, e a folha continua aberta até salvar. */}
      {proposal.kind === 'connect' && (
        <ConnectSheet
          open={sheet.open}
          connector={sheet.tool}
          onClose={() => setSheet((s) => ({ ...s, open: false }))}
          onSaved={() => {
            connectedHere.current = true
            setSheet((s) => ({ ...s, open: false }))
          }}
        />
      )}
    </motion.div>
  )
}

/** Uma linha: check, o resultado, o detalhe principal e um link para onde o resultado ficou. */
function Receipt({ result, detail, link }: ReceiptInfo) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 pt-1 text-sm">
      <p className="flex min-w-0 items-start gap-1.5">
        <Check size={16} aria-hidden="true" className="mt-0.5 shrink-0 text-emerald-700" />
        <span>
          <span className="font-medium text-emerald-700">{result}</span>
          {detail && <span className="text-mira-muted">{` ·${NBSP}${detail}`}</span>}
        </span>
      </p>
      {link && (
        <Link to={link.to} className="inline-flex min-h-11 items-center font-medium text-mira-blue hover:underline">
          {link.label}
        </Link>
      )}
    </div>
  )
}

function DecisionError({ error }: { error: ApiError }) {
  return (
    <p
      role="alert"
      className={`mt-2 flex flex-wrap items-center gap-x-2 text-sm ${isRateLimited(error) ? 'text-luvela-atencao-texto' : 'text-red-600'}`}
    >
      {error.message}
      {error.status === 402 && (
        <Link to="/planos" className="inline-flex min-h-11 items-center font-semibold underline">
          Ver planos
        </Link>
      )}
      {error.status === 409 && error.message.startsWith('Conecte') && (
        <Link to="/conexoes" className="inline-flex min-h-11 items-center font-semibold underline">
          Ir para Conexões
        </Link>
      )}
    </p>
  )
}
