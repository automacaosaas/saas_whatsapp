// Estado do app. Conta, cérebro, conectores, automações e chat com o agente vêm da API.
// As conversas com clientes no WhatsApp ainda são de demonstração e ficam só no navegador.
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { api } from './api'
import { now, replyToCustomer, uid } from './agent'
import { seedConversations } from './seed'
import type {
  AgentMode,
  Automation,
  BrainLayer,
  Connector,
  ConnectorId,
  Control,
  Conversation,
  Me,
  PermissionLevel,
  Plan,
  Thread,
} from './types'

const DEMO_KEY = 'nexo-demo-conversations-v1'
const MODE_KEY = 'nexo-agent-mode'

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

interface Store {
  booting: boolean
  me: Me | null
  brain: BrainLayer[]
  connectors: Connector[]
  automations: Automation[]
  threadList: { id: string; title: string }[]
  threads: Record<string, Thread>
  conversations: Conversation[]
  mode: AgentMode
  signUp: (b: { name: string; email: string; password: string; company: string }) => Promise<void>
  logIn: (b: { email: string; password: string }) => Promise<void>
  signOut: () => Promise<void>
  setPlan: (plan: Plan) => Promise<void>
  setMode: (mode: AgentMode) => void
  setConnection: (id: ConnectorId, connected: boolean, permission: PermissionLevel) => Promise<void>
  toggleAutomation: (id: string, active: boolean) => Promise<void>
  loadThread: (id: string) => Promise<Thread>
  createThread: (text: string) => Promise<Thread>
  sendMessage: (threadId: string, text: string) => Promise<Thread>
  decide: (threadId: string, messageId: string, decision: 'accept' | 'dismiss') => Promise<string | null>
  readSite: (url: string) => Promise<string>
  setControl: (conversationId: string, control: Control) => void
  markRead: (conversationId: string) => void
  sendAsHuman: (conversationId: string, text: string) => void
  receiveFromCustomer: (conversationId: string, text: string) => void
}

const Ctx = createContext<Store | null>(null)

export function StoreProvider({ children }: { children: ReactNode }) {
  const [booting, setBooting] = useState(true)
  const [me, setMe] = useState<Me | null>(null)
  const [brain, setBrain] = useState<BrainLayer[]>([])
  const [connectors, setConnectors] = useState<Connector[]>([])
  const [automations, setAutomations] = useState<Automation[]>([])
  const [threadList, setThreadList] = useState<{ id: string; title: string }[]>([])
  const [threads, setThreads] = useState<Record<string, Thread>>({})
  const [conversations, setConversations] = useState<Conversation[]>(() => loadLocal(DEMO_KEY, seedConversations))
  const [mode, setModeState] = useState<AgentMode>(() => loadLocal<AgentMode>(MODE_KEY, 'auto'))

  useEffect(() => saveLocal(DEMO_KEY, conversations), [conversations])

  const loadWorkspace = useCallback(async (who: Me) => {
    setMe(who)
    const [b, c, a, t] = await Promise.all([api.brain(), api.connections(), api.automations(), api.threads()])
    setBrain(b.layers)
    setConnectors(c.connectors)
    setAutomations(a.automations)
    setThreadList(t.threads)
  }, [])

  useEffect(() => {
    api
      .me()
      .then(loadWorkspace)
      .catch(() => setMe(null))
      .finally(() => setBooting(false))
  }, [loadWorkspace])

  const rememberThread = useCallback((thread: Thread) => {
    setThreads((all) => ({ ...all, [thread.id]: thread }))
    setThreadList((list) => [{ id: thread.id, title: thread.title }, ...list.filter((t) => t.id !== thread.id)])
  }, [])

  const patchConversation = useCallback((id: string, fn: (c: Conversation) => Conversation) => {
    setConversations((all) => all.map((c) => (c.id === id ? fn(c) : c)))
  }, [])

  const store = useMemo<Store>(
    () => ({
      booting,
      me,
      brain,
      connectors,
      automations,
      threadList,
      threads,
      conversations,
      mode,
      signUp: async (b) => loadWorkspace(await api.signup(b)),
      logIn: async (b) => loadWorkspace(await api.login(b)),
      signOut: async () => {
        await api.logout().catch(() => undefined)
        setMe(null)
        setThreads({})
        setThreadList([])
      },
      setPlan: async (plan) => setMe(await api.setPlan(plan)),
      setMode: (m) => {
        setModeState(m)
        saveLocal(MODE_KEY, m)
      },
      setConnection: async (id, connected, permission) => {
        setConnectors((await api.setConnection(id, connected, permission)).connectors)
        setBrain((await api.brain()).layers)
      },
      toggleAutomation: async (id, active) => setAutomations((await api.setAutomation(id, active)).automations),
      loadThread: async (id) => {
        const thread = await api.thread(id)
        setThreads((all) => ({ ...all, [id]: thread }))
        return thread
      },
      createThread: async (text) => {
        const thread = await api.createThread(text)
        rememberThread(thread)
        return thread
      },
      sendMessage: async (threadId, text) => {
        const thread = await api.sendMessage(threadId, text)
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
        if (decision === 'accept') {
          const [b, a, who] = await Promise.all([api.brain(), api.automations(), api.me()])
          setBrain(b.layers)
          setAutomations(a.automations)
          setMe(who)
        }
        return note
      },
      readSite: async (url) => {
        const res = await api.readSite(url)
        setBrain(res.layers)
        setMe(await api.me())
        return res.note
      },
      setControl: (id, control) => patchConversation(id, (c) => ({ ...c, control })),
      markRead: (id) => patchConversation(id, (c) => ({ ...c, unread: 0 })),
      sendAsHuman: (id, text) =>
        patchConversation(id, (c) => ({ ...c, messages: [...c.messages, { id: uid(), from: 'human', text, time: now() }] })),
      receiveFromCustomer: (id, text) => {
        patchConversation(id, (c) => ({
          ...c,
          unread: c.unread + 1,
          messages: [...c.messages, { id: uid(), from: 'customer', text, time: now() }],
        }))
        // Agente no controle responde; se o dono assumiu, o agente fica quieto.
        setTimeout(() => {
          setConversations((all) =>
            all.map((c) =>
              c.id === id && c.control === 'agent'
                ? {
                    ...c,
                    messages: [
                      ...c.messages,
                      { id: uid(), from: 'agent', text: replyToCustomer(text, me?.company.name ?? 'a gente'), time: now() },
                    ],
                  }
                : c,
            ),
          )
        }, 1200)
      },
    }),
    [booting, me, brain, connectors, automations, threadList, threads, conversations, mode, loadWorkspace, rememberThread, patchConversation],
  )

  return <Ctx.Provider value={store}>{children}</Ctx.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useStore() {
  const ctx = useContext(Ctx)
  if (!ctx) throw new Error('useStore fora do StoreProvider')
  return ctx
}
