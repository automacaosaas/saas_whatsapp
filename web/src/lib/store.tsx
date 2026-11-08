// Estado local do protótipo. Cada ação aqui vira uma chamada à API do backend
// (FastAPI) quando cadastro, conectores e agente estiverem ligados de verdade.
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { emptyState, seedBrain } from './seed'
import { now, replyToCustomer, uid } from './agent'
import type {
  AgentMode,
  AppState,
  Automation,
  ChatMessage,
  ConnectorId,
  Control,
  LayerId,
  PermissionLevel,
  Plan,
} from './types'

const KEY = 'nexo-state-v1'

function load(): AppState {
  try {
    const raw = localStorage.getItem(KEY)
    if (raw) return { ...emptyState, ...(JSON.parse(raw) as AppState) }
  } catch {
    /* sem armazenamento: começa limpo */
  }
  return emptyState
}

interface Store {
  state: AppState
  signUp: (name: string, email: string, company: string) => void
  signOut: () => void
  setPlan: (plan: Plan) => void
  setMode: (mode: AgentMode) => void
  connect: (id: ConnectorId, permission: PermissionLevel) => void
  disconnect: (id: ConnectorId) => void
  setControl: (conversationId: string, control: Control) => void
  markRead: (conversationId: string) => void
  sendAsHuman: (conversationId: string, text: string) => void
  receiveFromCustomer: (conversationId: string, text: string) => void
  addAutomation: (a: Omit<Automation, 'id' | 'active'>) => void
  toggleAutomation: (id: string) => void
  createThread: (text: string) => string
  addToThread: (threadId: string, msg: ChatMessage) => void
  updateProposal: (threadId: string, messageId: string, status: 'accepted' | 'dismissed') => void
  learn: (layer: LayerId, facts: string[]) => void
  setSite: (site: string) => void
}

const Ctx = createContext<Store | null>(null)

export function StoreProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AppState>(load)

  useEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(state))
    } catch {
      /* ignora: o app funciona sem persistir */
    }
  }, [state])

  const patchConversation = useCallback(
    (id: string, fn: (c: AppState['conversations'][number]) => AppState['conversations'][number]) =>
      setState((s) => ({ ...s, conversations: s.conversations.map((c) => (c.id === id ? fn(c) : c)) })),
    [],
  )

  const learn = useCallback((layer: LayerId, facts: string[]) => {
    setState((s) => ({
      ...s,
      brain: s.brain.map((l) =>
        l.id === layer ? { ...l, facts: [...l.facts, ...facts.filter((f) => !l.facts.includes(f))] } : l,
      ),
    }))
  }, [])

  const receiveFromCustomer = useCallback(
    (id: string, text: string) => {
      patchConversation(id, (c) => ({
        ...c,
        unread: c.unread + 1,
        messages: [...c.messages, { id: uid(), from: 'customer', text, time: now() }],
      }))
      // Se o agente está no controle, ele responde. Se o dono assumiu, o agente fica quieto.
      setTimeout(() => {
        setState((s) => {
          const conv = s.conversations.find((c) => c.id === id)
          if (!conv || conv.control !== 'agent') return s
          return {
            ...s,
            conversations: s.conversations.map((c) =>
              c.id === id
                ? {
                    ...c,
                    messages: [
                      ...c.messages,
                      { id: uid(), from: 'agent', text: replyToCustomer(text, s), time: now() },
                    ],
                  }
                : c,
            ),
          }
        })
      }, 1200)
    },
    [patchConversation],
  )

  const store = useMemo<Store>(
    () => ({
      state,
      signUp: (name, email, company) =>
        setState((s) => ({
          ...s,
          user: { name, email },
          company: { name: company, site: '' },
          brain: seedBrain(company),
        })),
      signOut: () => setState(emptyState),
      setPlan: (plan) => setState((s) => ({ ...s, plan })),
      setMode: (mode) => setState((s) => ({ ...s, mode })),
      connect: (id, permission) => {
        setState((s) => ({
          ...s,
          connectors: s.connectors.map((c) => (c.id === id ? { ...c, connected: true, permission } : c)),
        }))
        const facts: Partial<Record<ConnectorId, [LayerId, string[]]>> = {
          whatsapp: ['channels', ['WhatsApp Business conectado']],
          google_maps: ['identity', ['Perfil no Google Maps com endereço e horários', 'Nota média 4,8 (126 avaliações)']],
          payments: ['finance', ['Gateway de pagamento conectado', '38 assinaturas ativas, 4 em atraso']],
          gmail: ['channels', ['Gmail conectado']],
          site: ['identity', ['Site oficial conectado']],
        }
        const f = facts[id]
        if (f) learn(f[0], f[1])
        if (id === 'whatsapp') learn('customers', ['3 conversas ativas', '1 cliente pediu para pagar depois'])
      },
      disconnect: (id) =>
        setState((s) => ({
          ...s,
          connectors: s.connectors.map((c) => (c.id === id ? { ...c, connected: false } : c)),
        })),
      setControl: (id, control) => patchConversation(id, (c) => ({ ...c, control })),
      markRead: (id) => patchConversation(id, (c) => ({ ...c, unread: 0 })),
      sendAsHuman: (id, text) =>
        patchConversation(id, (c) => ({
          ...c,
          messages: [...c.messages, { id: uid(), from: 'human', text, time: now() }],
        })),
      receiveFromCustomer,
      addAutomation: (a) => {
        setState((s) => ({ ...s, automations: [{ ...a, id: uid(), active: true }, ...s.automations] }))
        learn('routines', [`${a.title} — ${a.schedule}`])
      },
      toggleAutomation: (id) =>
        setState((s) => ({
          ...s,
          automations: s.automations.map((a) => (a.id === id ? { ...a, active: !a.active } : a)),
        })),
      createThread: (text) => {
        const id = uid()
        const title = text.length > 42 ? `${text.slice(0, 42)}…` : text
        setState((s) => ({
          ...s,
          threads: [{ id, title, messages: [{ id: uid(), role: 'user', text }] }, ...s.threads],
        }))
        return id
      },
      addToThread: (threadId, msg) =>
        setState((s) => ({
          ...s,
          threads: s.threads.map((t) => (t.id === threadId ? { ...t, messages: [...t.messages, msg] } : t)),
        })),
      updateProposal: (threadId, messageId, status) =>
        setState((s) => ({
          ...s,
          threads: s.threads.map((t) =>
            t.id === threadId
              ? {
                  ...t,
                  messages: t.messages.map((m) =>
                    m.id === messageId && m.proposal ? { ...m, proposal: { ...m.proposal, status } } : m,
                  ),
                }
              : t,
          ),
        })),
      learn,
      setSite: (site) =>
        setState((s) => ({ ...s, company: s.company ? { ...s.company, site } : s.company })),
    }),
    [state, learn, patchConversation, receiveFromCustomer],
  )

  return <Ctx.Provider value={store}>{children}</Ctx.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useStore() {
  const ctx = useContext(Ctx)
  if (!ctx) throw new Error('useStore fora do StoreProvider')
  return ctx
}
