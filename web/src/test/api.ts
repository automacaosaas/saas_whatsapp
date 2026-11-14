import { vi } from 'vitest'

export interface Reply {
  status?: number
  body?: unknown
  /** Cabeçalhos a mais na resposta (ex.: `X-Usage-State` num 429 da lua do mês). */
  headers?: Record<string, string>
}

type Route = Reply | ((body: unknown, url: URL) => Reply | Promise<Reply>)

export interface Call {
  method: string
  /** Caminho com a query, ex.: "/api/activity?limit=10". */
  path: string
  body: unknown
}

/**
 * Troca o `fetch` por respostas por rota, no formato "MÉTODO /caminho" (sem a query).
 * Rota que o teste não descreveu responde 404, como o servidor faria.
 */
export function mockApi(routes: Record<string, Route>) {
  const calls: Call[] = []
  const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), 'http://localhost')
    const method = init?.method ?? 'GET'
    const body = typeof init?.body === 'string' ? JSON.parse(init.body) : undefined
    calls.push({ method, path: url.pathname + url.search, body })
    const route = routes[`${method} ${url.pathname}`]
    const reply = typeof route === 'function' ? await route(body, url) : route
    const { status = 200, body: payload = {}, headers = {} } = reply ?? { status: 404, body: { detail: 'Rota fora do teste.' } }
    return new Response(status === 204 ? null : JSON.stringify(payload), {
      status,
      headers: { 'Content-Type': 'application/json', ...headers },
    })
  })
  vi.stubGlobal('fetch', fetch)
  return {
    calls,
    /** Pedidos feitos para um método e caminho (com a query, se houver). */
    called: (method: string, path: string) => calls.filter((c) => c.method === method && c.path === path),
  }
}
