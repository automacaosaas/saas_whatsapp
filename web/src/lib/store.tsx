// Estado do app. Conta, cérebro, conexões, rotinas, avisos e chat com a Luvela vêm da API.
// As conversas com clientes no WhatsApp ainda são de demonstração e ficam só no navegador; as respostas da Luvela
// para elas vêm do servidor, com as regras locais de plano B.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { now, uid } from './agent'
import { api, ApiError, OFFLINE_MESSAGE, setUnauthorizedHandler, setUsageStateHandler } from './api'
import type { MessageOptions } from './api'
import { waitingMessage, writeReply } from './assist'
import { forgetCompanyProfile, primeCompanyProfile } from './company'
import { readMeter } from './meter'
import { seedConversations } from './seed'
import type {
  Automation,
  BrainLayer,
  Connector,
  ConnectorId,
  Control,
  Conversation,
  Me,
  PermissionLevel,
  Plan,
  TeachableLayerId,
  Thread,
  UsageMeter,
  Watch,
} from './types'

// v2: as conversas de exemplo ganharam a marca `demo` e respostas que não inventam nada.
const DEMO_KEY = 'mira-demo-conversations-v2'
const NOTICES_EVERY_MS = 60_000
// A lua do mês anda devagar (um pedido comum move ~0,2%): com a tela à vista, ela é buscada de novo a cada 10 minutos.
const METER_EVERY_MS = 10 * 60_000
// O perfil da empresa costuma chegar logo depois do resto da empresa: o app espera por ele até este tempo, para o Início
// abrir já arrumado em volta do cartão "Primeiros passos" (sem o cartão entrar depois, empurrando a tela).
const PROFILE_GRACE_MS = 300
// Resposta que chega em milissegundos parece robô; a Luvela "digita" pelo menos este tempo.
const MIN_TYPING_MS = 600

function loadLocal<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key)
    if (raw) return JSON.parse(raw) as T
  } catch {
    /* sem armazenamento local: usa o padrão */
  }
  return fallback
}

function saveLocal(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    /* ignora */
  }
}

const pause = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

const isUnauthorized = (err: unknown) => err instanceof ApiError && err.status === 401

interface Store {
  booting: boolean
  /** A conta não abriu por falta de conexão ou erro do servidor (não por falta de login). */
  bootError: ApiError | null
  retryBoot: () => void
  me: Me | null
  /** A sessão acabou enquanto o app estava aberto (senha trocada, "sair de todos" ou prazo vencido). */
  sessionEnded: boolean
  brain: BrainLayer[]
  connectors: Connector[]
  automations: Automation[]
  threadList: { id: string; title: string }[]
  /** Alguma parte da empresa (cérebro, conexões, rotinas ou chats) não carregou ao entrar. */
  workspaceFailed: boolean
  reloadWorkspace: () => Promise<void>
  threads: Record<string, Thread>
  conversations: Conversation[]
  /** Vigia da Luvela (avisos abertos, resumo e hora da última verificação); `null` até a primeira resposta. */
  watch: Watch | null
  /** A última verificação dos avisos falhou (sem conexão ou erro do servidor). */
  noticesFailed: boolean
  /** Conversas com clientes em que a Luvela está escrevendo agora. */
  replying: Record<string, boolean>
  signUp: (b: { name: string; email: string; password: string; company: string }) => Promise<void>
  logIn: (b: { email: string; password: string }) => Promise<void>
  /** Sai deste aparelho e vai para "/" (o site, com `onLeave`). */
  signOut: () => Promise<void>
  /** Encerra as sessões em todos os aparelhos, inclusive este, e vai para "/" (o site, com `onLeave`). */
  logOutEverywhere: () => Promise<void>
  /** Apaga a conta (confere a senha no servidor) e vai para "/" (o site, com `onLeave`). */
  deleteAccount: (password: string) => Promise<void>
  setPlan: (plan: Plan) => Promise<void>
  setConnection: (id: ConnectorId, connected: boolean, permission: PermissionLevel) => Promise<void>
  toggleAutomation: (id: string, active: boolean) => Promise<void>
  loadThread: (id: string) => Promise<Thread>
  /** Apaga a conversa (as mensagens saem de vez) e tira ela da lista. */
  deleteThread: (id: string) => Promise<void>
  /** `options`: o que vai junto da mensagem além do texto (a tela de onde o dono chamou a Luvela, no painel). */
  createThread: (text: string, options?: MessageOptions) => Promise<Thread>
  sendMessage: (threadId: string, text: string, options?: MessageOptions) => Promise<Thread>
  decide: (threadId: string, messageId: string, decision: 'accept' | 'dismiss') => Promise<string | null>
  readSite: (url: string) => Promise<string>
  /** Uma leitura do site está a caminho (o cadastro nem espera por ela): o Início mostra "Estou lendo seu site…". */
  readingSite: boolean
  /**
   * Você me ensina, corrige ou apaga uma informação do Cérebro (o servidor devolve as camadas atualizadas). Com
   * `options.key`, é a resposta a um lugar que eu perguntei ("Ainda não sei seus horários").
   */
  teachFact: (layer: TeachableLayerId, text: string, options?: { key?: string }) => Promise<void>
  correctFact: (id: string, text: string) => Promise<void>
  forgetFact: (id: string) => Promise<void>
  /** F1.3: busca o Cérebro de novo (a Luvela anotou, corrigiu ou apagou algo pela conversa). Falhar não é erro. */
  refreshBrain: () => Promise<void>
  refreshNotices: () => Promise<void>
  dismissNotice: (id: string) => Promise<void>
  /** Quem responde a conversa (Luvela ou você). A troca fica escrita nela, só para o dono. */
  setControl: (conversationId: string, control: Control) => void
  markRead: (conversationId: string) => void
  sendAsHuman: (conversationId: string, text: string) => void
  receiveFromCustomer: (conversationId: string, text: string) => void
  /**
   * Sugestão para a mensagem do cliente que espera resposta. Cada mensagem gera um pedido só; `again` pede outra e
   * ela passa a ser a guardada (é a que a Luvela envia se a conversa voltar para ela).
   */
  suggestReply: (conversation: Conversation, options?: { again?: boolean }) => Promise<string>
  /** A Luvela responde ao cliente que espera numa conversa que está com ela. Uma vez por mensagem, chame quanto quiser. */
  answerWaiting: (conversation: Conversation) => void
  /**
   * A lua do mês, uma só para todas as caixas: chega com a conta, anda com a resposta de cada mensagem e é buscada de
   * novo na volta da aba, ao abrir o detalhe, a cada 10 minutos com a tela à vista, depois de uma nota ou de um áudio e
   * depois de qualquer erro que veio dela. `null` enquanto não chegou ou se a busca falhou: aí a lua não aparece.
   */
  meter: UsageMeter | null
  /** Busca a lua de novo. `true` quando ela está na mão (a busca chegou, ou uma mais nova chegou antes). */
  refreshMeter: () => Promise<boolean>
}

const Ctx = createContext<Store | null>(null)

interface StoreProviderProps {
  children: ReactNode
  /**
   * Depois de sair (este aparelho, todos ou a conta apagada), com tudo já limpo: o app passa a navegação inteira para
   * "/", e o servidor, sem o cookie de sessão, entrega o site (lib/siteHandoff.ts). Sem ela (os testes), a tela de
   * entrar aparece no lugar, como antes.
   */
  onLeave?: () => void
}

export function StoreProvider({ children, onLeave }: StoreProviderProps) {
  const [booting, setBooting] = useState(true)
  const [bootError, setBootError] = useState<ApiError | null>(null)
  const [me, setMe] = useState<Me | null>(null)
  const [sessionEnded, setSessionEnded] = useState(false)
  const [brain, setBrain] = useState<BrainLayer[]>([])
  const [connectors, setConnectors] = useState<Connector[]>([])
  const [automations, setAutomations] = useState<Automation[]>([])
  const [threadList, setThreadList] = useState<{ id: string; title: string }[]>([])
  const [workspaceFailed, setWorkspaceFailed] = useState(false)
  const [threads, setThreads] = useState<Record<string, Thread>>({})
  const [conversations, setConversations] = useState<Conversation[]>(() => loadLocal(DEMO_KEY, seedConversations))
  const [watch, setWatch] = useState<Watch | null>(null)
  const [noticesFailed, setNoticesFailed] = useState(false)
  const [replying, setReplying] = useState<Record<string, boolean>>({})
  // Leituras do site a caminho (pode haver mais de uma: o cadastro e a tela Cérebro).
  const [siteReads, setSiteReads] = useState(0)
  const [meter, setMeter] = useState<UsageMeter | null>(null)
  // Cada lua que chega ganha um número: uma busca que saiu antes de uma lua mais nova (a da resposta do chat) não a
  // troca pela velha. A busca em curso é uma só (abrir o detalhe e voltar para a aba ao mesmo tempo pedem uma vez).
  const meterRun = useRef(0)
  const meterLoading = useRef<Promise<boolean> | null>(null)
  // Só a verificação mais recente vale: uma resposta atrasada não pode trazer de volta um aviso já dispensado.
  const noticesRun = useRef(0)
  const replies = useRef(new Map<string, Promise<string>>())
  // Respostas da Luvela a caminho, uma por mensagem do cliente (o StrictMode roda os efeitos duas vezes). A sessão entra
  // na chave e é conferida antes de gravar: uma resposta que chega depois de sair não vai para quem entrar em seguida.
  const answering = useRef(new Set<string>())
  const session = useRef(0)
  const signedIn = me !== null
  const signedInRef = useRef(signedIn)
  useEffect(() => {
    signedInRef.current = signedIn
  }, [signedIn])
  const leaveRef = useRef(onLeave)
  useEffect(() => {
    leaveRef.current = onLeave
  }, [onLeave])

  useEffect(() => saveLocal(DEMO_KEY, conversations), [conversations])

  /** Uma lua já conferida (`readMeter`) que veio junto de outra resposta (a conta, uma mensagem): vale na hora. */
  const applyMeter = useCallback((next: UsageMeter) => {
    meterRun.current += 1
    meterLoading.current = null
    setMeter(next)
  }, [])

  const refreshMeter = useCallback((): Promise<boolean> => {
    if (meterLoading.current) return meterLoading.current
    const at = session.current
    const run = ++meterRun.current
    const loading = api
      .usageMeter()
      .then((fresh) => {
        if (at !== session.current) return false
        // Uma resposta torta (sem o estado, a porcentagem ou a data) vale como uma busca que falhou: fica a lua que
        // já estava, ou nenhuma, e a caixa continua de pé.
        const read = readMeter(fresh)
        if (!read) return run !== meterRun.current
        // Uma lua mais nova chegou enquanto esta vinha: fica a mais nova.
        if (run === meterRun.current) setMeter(read)
        return true
      })
      // Falhou: fica a lua que já estava (ou nenhuma, e ela não aparece). Tenta de novo na volta da aba e depois da
      // próxima resposta.
      .catch(() => at === session.current && run !== meterRun.current)
      .finally(() => {
        if (meterLoading.current === loading) meterLoading.current = null
      })
    meterLoading.current = loading
    return loading
  }, [])

  /**
   * A lua que veio junto de outra resposta (a conta, uma mensagem), conferida antes de ir para a tela. O servidor sempre
   * manda; sem ela (um servidor mais antigo) ou com ela torta, a lua é buscada à parte.
   */
  const takeMeter = useCallback(
    (fresh: unknown) => {
      const read = readMeter(fresh)
      if (read) applyMeter(read)
      else void refreshMeter()
    },
    [applyMeter, refreshMeter],
  )

  /** A conta que o servidor mandou: a lua que veio junto vai para o lugar dela. */
  const takeMe = useCallback(
    (who: Me) => {
      const { meter: fresh, ...rest } = who
      setMe(rest)
      takeMeter(fresh)
    },
    [takeMeter],
  )

  /**
   * Busca tudo da empresa e só então abre o app (a conta entra por último). Se uma parte falhar, o app abre com o que
   * veio e mostra um aviso com "Tentar de novo", em vez de parecer uma empresa vazia.
   */
  const loadWorkspace = useCallback(async (who: Me) => {
    // O perfil da empresa (ramo e primeiros passos) começa a vir junto, e o cartão "Primeiros passos" aproveita essa
    // busca. Ele é um extra: se falhar, o aviso de "não carregou tudo" não aparece; se demorar, o app abre sem ele, e o
    // Início segura os avisos de primeiro uso até ele chegar.
    const profile = primeCompanyProfile(who.user.email)
    const results = await Promise.allSettled([api.brain(), api.connections(), api.automations(), api.threads()])
    const expired = results.find((r) => r.status === 'rejected' && isUnauthorized(r.reason))
    if (expired?.status === 'rejected') throw expired.reason
    await Promise.race([profile, pause(PROFILE_GRACE_MS)])
    const [b, c, a, t] = results
    if (b.status === 'fulfilled') setBrain(b.value.layers)
    if (c.status === 'fulfilled') setConnectors(c.value.connectors)
    if (a.status === 'fulfilled') setAutomations(a.value.automations)
    if (t.status === 'fulfilled') setThreadList(t.value.threads)
    setWorkspaceFailed(results.some((r) => r.status === 'rejected'))
    takeMe(who)
  }, [takeMe])

  // Abrir o app: sem sessão o servidor responde `{ me: null }` (e um 401 ainda quer dizer "sem login"). Sem internet ou
  // com o servidor fora, a pessoa vê isso e tenta de novo.
  const boot = useCallback(() => {
    setBooting(true)
    setBootError(null)
    api
      .session()
      .then(({ me: who }) => (who ? loadWorkspace(who) : setMe(null)))
      .catch((err: unknown) => {
        if (isUnauthorized(err)) setMe(null)
        else setBootError(err instanceof ApiError ? err : new ApiError(0, OFFLINE_MESSAGE))
      })
      .finally(() => setBooting(false))
  }, [loadWorkspace])

  useEffect(() => boot(), [boot])

  const refreshNotices = useCallback(async () => {
    const run = ++noticesRun.current
    try {
      const res = await api.notices()
      if (run === noticesRun.current) {
        setWatch({ brief: res.brief, checkedAt: new Date(res.checkedAt), notices: res.notices })
        setNoticesFailed(false)
      }
    } catch {
      // A vigia é um extra: fica o que já estava na tela, com o aviso de que esta verificação não deu certo.
      if (run === noticesRun.current) setNoticesFailed(true)
    }
  }, [])

  // A Luvela verifica ao abrir o app e a cada minuto, mas só com a tela à vista.
  useEffect(() => {
    if (!signedIn) return
    let timer: ReturnType<typeof setInterval> | undefined
    const stop = () => clearInterval(timer)
    const start = () => {
      stop()
      void refreshNotices()
      timer = setInterval(() => void refreshNotices(), NOTICES_EVERY_MS)
    }
    const onVisibility = () => (document.visibilityState === 'visible' ? start() : stop())
    onVisibility()
    document.addEventListener('visibilitychange', onVisibility)
    return () => {
      stop()
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }, [signedIn, refreshNotices])

  // A lua acompanha a tela à vista: volta da aba busca de novo (e recomeça a contar os 10 minutos); escondida, para.
  useEffect(() => {
    if (!signedIn) return
    let timer: ReturnType<typeof setInterval> | undefined
    const stop = () => clearInterval(timer)
    const start = () => {
      stop()
      timer = setInterval(() => void refreshMeter(), METER_EVERY_MS)
    }
    const onVisibility = () => {
      if (document.visibilityState !== 'visible') return stop()
      void refreshMeter()
      start()
    }
    // Ao entrar, a lua já veio com a conta: só começa a contar.
    if (document.visibilityState === 'visible') start()
    document.addEventListener('visibilitychange', onVisibility)
    return () => {
      stop()
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }, [signedIn, refreshMeter])

  // Um pedido que voltou da lua (o mês encheu, ou a tarefa espera o dia 1º): a lua é buscada de novo, e a caixa muda.
  useEffect(() => {
    setUsageStateHandler(() => void refreshMeter())
    return () => setUsageStateHandler(null)
  }, [refreshMeter])

  const clearSession = useCallback(() => {
    noticesRun.current += 1
    session.current += 1
    replies.current.clear()
    forgetCompanyProfile()
    meterRun.current += 1
    meterLoading.current = null
    setMeter(null)
    setMe(null)
    setBrain([])
    setConnectors([])
    setAutomations([])
    setThreads({})
    setThreadList([])
    setWorkspaceFailed(false)
    setWatch(null)
    setNoticesFailed(false)
    // As conversas de exemplo deste aparelho voltam ao começo: quem entrar depois não vê o que a outra pessoa escreveu.
    setConversations(seedConversations)
    setReplying({})
    setSiteReads(0)
  }, [])

  // Qualquer pedido que volte com 401 (fora o login) quer dizer que a sessão acabou: volta para a tela de entrar.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      if (!signedInRef.current) return
      signedInRef.current = false
      clearSession()
      setSessionEnded(true)
    })
    return () => setUnauthorizedHandler(null)
  }, [clearSession])

  const enter = useCallback(
    async (who: Me) => {
      await loadWorkspace(who)
      setSessionEnded(false)
    },
    [loadWorkspace],
  )

  const rememberThread = useCallback((thread: Thread) => {
    setThreads((all) => ({ ...all, [thread.id]: thread }))
    setThreadList((list) => [{ id: thread.id, title: thread.title }, ...list.filter((t) => t.id !== thread.id)])
  }, [])

  const patchConversation = useCallback((id: string, fn: (c: Conversation) => Conversation) => {
    setConversations((all) => all.map((c) => (c.id === id ? fn(c) : c)))
  }, [])

  const replyFor = useCallback(
    (c: Conversation, options?: { again?: boolean }) => {
      const key = `${c.id}:${waitingMessage(c)?.id}`
      let reply = options?.again ? undefined : replies.current.get(key)
      if (!reply) {
        reply = writeReply(c, me?.company.name ?? 'a gente', brain)
        replies.current.set(key, reply)
      }
      return reply
    },
    [me, brain],
  )

  /**
   * A Luvela responde ao cliente que está esperando numa conversa que está com ela: a mensagem nova, a que já estava
   * lá quando a conversa abriu e a de uma conversa devolvida pelo dono. Uma vez por mensagem; se o dono assumir antes
   * de a resposta ficar pronta, ela não envia (e responde de novo se a conversa voltar para ela).
   */
  const answer = useCallback(
    (c: Conversation) => {
      const waiting = waitingMessage(c)
      if (c.control !== 'agent' || !waiting) return
      const at = session.current
      const key = `${at}:${c.id}:${waiting.id}`
      if (answering.current.has(key)) return
      answering.current.add(key)
      setReplying((all) => ({ ...all, [c.id]: true }))
      void Promise.all([replyFor(c), pause(MIN_TYPING_MS)])
        .then(([text]) => {
          if (at !== session.current) return // a sessão acabou: a resposta não vai para a próxima conta do aparelho
          const reply = { id: uid(), from: 'agent' as const, text, time: now() }
          patchConversation(c.id, (x) =>
            x.control === 'agent' && x.messages.at(-1)?.id === waiting.id ? { ...x, messages: [...x.messages, reply] } : x,
          )
        })
        .catch(() => undefined) // só falha com a sessão encerrada, quando a conversa já voltou para o exemplo
        .finally(() => {
          answering.current.delete(key)
          if (at !== session.current) return
          setReplying((all) => {
            const rest = { ...all }
            delete rest[c.id]
            return rest
          })
        })
    },
    [replyFor, patchConversation],
  )

  const reloadWorkspace = useCallback(async () => {
    if (me) await loadWorkspace(me).catch(() => undefined)
  }, [me, loadWorkspace])

  const store = useMemo<Store>(
    () => ({
      booting,
      bootError,
      retryBoot: boot,
      me,
      sessionEnded,
      brain,
      connectors,
      automations,
      threadList,
      workspaceFailed,
      reloadWorkspace,
      threads,
      conversations,
      watch,
      noticesFailed,
      replying,
      signUp: async (b) => enter(await api.signup(b)),
      logIn: async (b) => enter(await api.login(b)),
      signOut: async () => {
        await api.logout().catch(() => undefined)
        clearSession()
        leaveRef.current?.()
      },
      logOutEverywhere: async () => {
        await api.logoutAll()
        clearSession()
        leaveRef.current?.()
      },
      deleteAccount: async (password) => {
        await api.deleteAccount(password)
        clearSession()
        leaveRef.current?.()
      },
      setPlan: async (plan) => {
        // A lua vem recalculada contra o plano novo (90% do Pro é ~51% do Studio).
        takeMe(await api.setPlan(plan))
        void refreshNotices()
        // Voltando para o Grátis, o servidor pausa as rotinas e desliga as conexões do Pro: as telas pegam o estado
        // novo. O plano já mudou; se essa busca falhar, fica o que estava, sem erro na tela de Planos.
        await Promise.all([api.connections(), api.automations()])
          .then(([c, a]) => {
            setConnectors(c.connectors)
            setAutomations(a.automations)
          })
          .catch(() => undefined)
      },
      setConnection: async (id, connected, permission) => {
        setConnectors((await api.setConnection(id, connected, permission)).connectors)
        // A conexão já ficou salva; o resto só acompanha. Se uma dessas buscas falhar, fica o que estava, sem erro na
        // folha de Conexões (que senão diria que não salvou).
        await api
          .brain()
          .then((b) => setBrain(b.layers))
          .catch(() => undefined)
        void refreshNotices()
        if (!connected) return
        // Conectar dá como feito o pedido da Luvela para esta ferramenta (o servidor aprova): o chat que já estava aberto
        // passa a mostrar o recibo, em vez de um "Pronto, conectei" que só daria 409.
        const at = session.current
        const asking = Object.values(threads).filter((t) =>
          t.messages.some(
            (m) => m.proposal?.kind === 'connect' && m.proposal.status === 'pending' && m.proposal.connectorId === id,
          ),
        )
        await Promise.all(
          asking.map((t) =>
            api
              .thread(t.id)
              .then((fresh) => {
                if (at === session.current) setThreads((all) => ({ ...all, [t.id]: fresh }))
              })
              .catch(() => undefined),
          ),
        )
      },
      toggleAutomation: async (id, active) => {
        setAutomations((await api.setAutomation(id, active)).automations)
        void refreshNotices()
      },
      loadThread: async (id) => {
        const thread = await api.thread(id)
        setThreads((all) => ({ ...all, [id]: thread }))
        return thread
      },
      deleteThread: async (id) => {
        await api.deleteThread(id)
        setThreadList((list) => list.filter((t) => t.id !== id))
        setThreads((all) => {
          const rest = { ...all }
          delete rest[id]
          return rest
        })
        void refreshNotices()
      },
      createThread: async (text, options) => {
        const at = session.current
        const { meter: fresh, ...thread } = await api.createThread(text, options)
        if (at === session.current) {
          // A lua anda com a resposta, sem outra ida ao servidor (um servidor sem ela: a lua é buscada à parte).
          takeMeter(fresh)
        }
        rememberThread(thread)
        void refreshNotices()
        return thread
      },
      sendMessage: async (threadId, text, options) => {
        const at = session.current
        const { meter: fresh, ...thread } = await api.sendMessage(threadId, text, options)
        if (at === session.current) takeMeter(fresh)
        rememberThread(thread)
        return thread
      },
      decide: async (threadId, messageId, decision) => {
        const { message, note } = await api.decide(threadId, messageId, decision)
        setThreads((all) => {
          const t = all[threadId]
          if (!t) return all
          return { ...all, [threadId]: { ...t, messages: t.messages.map((m) => (m.id === message.id ? message : m)) } }
        })
        void refreshNotices()
        if (decision === 'accept') {
          const [b, a, who] = await Promise.all([api.brain(), api.automations(), api.me()])
          setBrain(b.layers)
          setAutomations(a.automations)
          takeMe(who)
        }
        return note
      },
      readSite: async (url) => {
        const at = session.current
        setSiteReads((n) => n + 1)
        try {
          const res = await api.readSite(url)
          // A leitura pode levar minutos (o cadastro nem espera por ela): se a sessão acabou no meio, o que voltou é da
          // conta que saiu e não vai para quem entrou depois no aparelho.
          if (at !== session.current) return res.note
          setBrain(res.layers)
          takeMe(await api.me())
          void refreshNotices()
          return res.note
        } finally {
          if (at === session.current) setSiteReads((n) => Math.max(0, n - 1))
        }
      },
      readingSite: siteReads > 0,
      // Ensinar e apagar mudam quanto eu sei (o aviso "Ainda sei pouco" depende disso); corrigir não muda a conta.
      teachFact: async (layer, text, options) => {
        setBrain((await api.teachFact(layer, text, options)).layers)
        void refreshNotices()
      },
      correctFact: async (id, text) => setBrain((await api.correctFact(id, text)).layers),
      forgetFact: async (id) => {
        setBrain((await api.forgetFact(id)).layers)
        void refreshNotices()
      },
      refreshBrain: async () => {
        const at = session.current
        await api
          .brain()
          .then((b) => {
            if (at === session.current) setBrain(b.layers)
          })
          .catch(() => undefined)
      },
      refreshNotices,
      dismissNotice: async (id) => {
        noticesRun.current += 1
        setWatch((w) => w && { ...w, notices: w.notices.filter((n) => n.id !== id) })
        await api.dismissNotice(id).catch(() => undefined)
        // O resumo fala dos avisos abertos, então muda junto. Se a dispensa falhou, o aviso volta por aqui.
        await refreshNotices()
      },
      setControl: (id, control) => {
        const c = conversations.find((x) => x.id === id)
        if (!c) return
        const event = { id: uid(), control, time: now() }
        // A troca fica escrita na conversa, só para o dono. Pedir o mesmo controle de novo não escreve nada.
        patchConversation(id, (x) =>
          x.control === control
            ? x
            : { ...x, control, events: [...(x.events ?? []), { ...event, after: x.messages.at(-1)?.id ?? null }] },
        )
        // Devolvida para a Luvela com o cliente esperando: ela responde (com a última sugestão que o dono viu).
        if (control === 'agent') answer({ ...c, control })
      },
      markRead: (id) => patchConversation(id, (c) => ({ ...c, unread: 0 })),
      sendAsHuman: (id, text) => {
        const message = { id: uid(), from: 'human' as const, text, time: now() }
        patchConversation(id, (c) => ({ ...c, messages: [...c.messages, message] }))
      },
      receiveFromCustomer: (id, text) => {
        const c = conversations.find((x) => x.id === id)
        if (!c) return
        const message = { id: uid(), from: 'customer' as const, text, time: now() }
        patchConversation(id, (x) => ({ ...x, unread: x.unread + 1, messages: [...x.messages, message] }))
        // Com a Luvela no controle, ela responde; se o dono assumiu, ela fica quieta e só sugere.
        answer({ ...c, messages: [...c.messages, message] })
      },
      suggestReply: replyFor,
      answerWaiting: answer,
      meter,
      refreshMeter,
    }),
    [
      booting,
      bootError,
      boot,
      me,
      sessionEnded,
      brain,
      connectors,
      automations,
      threadList,
      workspaceFailed,
      reloadWorkspace,
      threads,
      conversations,
      watch,
      noticesFailed,
      replying,
      siteReads,
      enter,
      clearSession,
      refreshNotices,
      rememberThread,
      patchConversation,
      replyFor,
      answer,
      meter,
      refreshMeter,
      takeMeter,
      takeMe,
    ],
  )

  return <Ctx.Provider value={store}>{children}</Ctx.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useStore() {
  const ctx = useContext(Ctx)
  if (!ctx) throw new Error('useStore fora do StoreProvider')
  return ctx
}
