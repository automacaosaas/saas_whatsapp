// Cliente da API do backend. A sessão vai no cookie httpOnly; o front nunca toca no token.
import type { Automation, BrainLayer, Connector, ConnectorId, Me, PermissionLevel, Plan, Thread } from './types'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response
  try {
    res = await fetch(`/api${path}`, {
      method,
      credentials: 'same-origin',
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'Sem conexão com o servidor.')
  }
  if (res.status === 204) return undefined as T
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    const detail = data?.detail
    const message =
      typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? 'Confira os campos e tente de novo.'
          : 'Algo deu errado. Tente de novo.'
    throw new ApiError(res.status, message)
  }
  return data as T
}

export const api = {
  me: () => request<Me>('GET', '/me'),
  signup: (b: { name: string; email: string; password: string; company: string }) => request<Me>('POST', '/auth/signup', b),
  login: (b: { email: string; password: string }) => request<Me>('POST', '/auth/login', b),
  logout: () => request<void>('POST', '/auth/logout'),
  setPlan: (plan: Plan) => request<Me>('POST', '/account/plan', { plan }),

  brain: () => request<{ layers: BrainLayer[] }>('GET', '/brain'),
  readSite: (url: string) => request<{ layers: BrainLayer[]; note: string }>('POST', '/brain/site', { url }),

  connections: () => request<{ connectors: Connector[] }>('GET', '/connections'),
  setConnection: (id: ConnectorId, connected: boolean, permission: PermissionLevel) =>
    request<{ connectors: Connector[] }>('PUT', `/connections/${id}`, { connected, permission }),

  automations: () => request<{ automations: Automation[] }>('GET', '/automations'),
  setAutomation: (id: string, active: boolean) =>
    request<{ automations: Automation[] }>('PATCH', `/automations/${id}`, { active }),

  threads: () => request<{ threads: { id: string; title: string }[] }>('GET', '/threads'),
  thread: (id: string) => request<Thread>('GET', `/threads/${id}`),
  createThread: (text: string) => request<Thread>('POST', '/threads', { text }),
  sendMessage: (id: string, text: string) => request<Thread>('POST', `/threads/${id}/messages`, { text }),
  decide: (threadId: string, messageId: string, decision: 'accept' | 'dismiss') =>
    request<{ message: Thread['messages'][number]; note: string | null }>(
      'POST',
      `/threads/${threadId}/messages/${messageId}/decision`,
      { decision },
    ),
}
