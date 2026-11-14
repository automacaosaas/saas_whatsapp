import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError, isUsagePaused, setUnauthorizedHandler, setUsageStateHandler, usageStateOf } from './api'

function reply(status: number, body?: unknown) {
  const text = body === undefined ? '' : typeof body === 'string' ? body : JSON.stringify(body)
  return new Response(status === 204 ? null : text, {
    status,
    headers: { 'Content-Type': typeof body === 'string' ? 'text/html' : 'application/json' },
  })
}

function mockFetch(response: Response | Error) {
  const fn = vi.fn(() => (response instanceof Error ? Promise.reject(response) : Promise.resolve(response)))
  vi.stubGlobal('fetch', fn)
  return fn
}

async function failure(promise: Promise<unknown>): Promise<ApiError> {
  const error = await promise.then(
    () => null,
    (err: unknown) => err,
  )
  expect(error).toBeInstanceOf(ApiError)
  return error as ApiError
}

afterEach(() => {
  vi.unstubAllGlobals()
  setUnauthorizedHandler(null)
})

describe('cliente da API', () => {
  it('manda JSON pela mesma origem e devolve o corpo da resposta', async () => {
    const fetch = mockFetch(reply(200, { connectors: [] }))

    await expect(api.setConnection('whatsapp', true, 'approve')).resolves.toEqual({ connectors: [] })

    expect(fetch).toHaveBeenCalledWith('/api/connections/whatsapp', {
      method: 'PUT',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ connected: true, permission: 'approve' }),
    })
  })

  it('não manda corpo nem cabeçalho em GET', async () => {
    const fetch = mockFetch(reply(200, { layers: [] }))

    await api.brain()

    expect(fetch).toHaveBeenCalledWith('/api/brain', {
      method: 'GET',
      credentials: 'same-origin',
      headers: undefined,
      body: undefined,
    })
  })

  it('trata 204 como sucesso sem corpo', async () => {
    mockFetch(reply(204))

    await expect(api.logout()).resolves.toBeUndefined()
  })

  it('usa a mensagem do servidor quando o detail é um texto', async () => {
    mockFetch(reply(401, { detail: 'E-mail ou senha incorretos.' }))

    const error = await failure(api.login({ email: 'ana@exemplo.com', password: 'x' }))

    expect(error.status).toBe(401)
    expect(error.message).toBe('E-mail ou senha incorretos.')
  })

  it('pede para conferir os campos quando a validação devolve uma lista', async () => {
    mockFetch(reply(422, { detail: [{ loc: ['body', 'email'], msg: 'value is not a valid email' }] }))

    const error = await failure(api.signup({ name: 'Ana', email: 'x', password: '12345678', company: 'Clínica' }))

    expect(error.status).toBe(422)
    expect(error.message).toBe('Confira os campos e tente de novo.')
  })

  it('cai numa mensagem amigável quando a resposta não é JSON', async () => {
    mockFetch(reply(500, '<html>Internal Server Error</html>'))

    const error = await failure(api.me())

    expect(error.status).toBe(500)
    expect(error.message).toBe('Algo deu errado. Tente de novo.')
  })

  it('apagar a conta manda a senha no corpo do DELETE', async () => {
    const fetch = mockFetch(reply(204))

    await expect(api.deleteAccount('minha-senha')).resolves.toBeUndefined()

    expect(fetch).toHaveBeenCalledWith('/api/account', {
      method: 'DELETE',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ password: 'minha-senha' }),
    })
  })

  it('pede a resposta para o cliente com a conversa até a mensagem dele', async () => {
    const fetch = mockFetch(reply(200, { reply: 'Oi!' }))

    await expect(api.assistReply('Ana', [{ from: 'customer', text: 'Oi' }])).resolves.toEqual({ reply: 'Oi!' })

    expect(fetch).toHaveBeenCalledWith('/api/assist/reply', expect.objectContaining({
      method: 'POST',
      body: JSON.stringify({ customerName: 'Ana', messages: [{ from: 'customer', text: 'Oi' }] }),
    }))
  })

  it('o histórico pede só o tamanho da página', async () => {
    const fetch = mockFetch(reply(200, { items: [] }))

    await api.activity(30)

    expect(fetch).toHaveBeenCalledWith('/api/activity?limit=30', expect.objectContaining({ method: 'GET' }))
  })

  it('avisa quando não consegue falar com o servidor', async () => {
    mockFetch(new TypeError('Failed to fetch'))

    const error = await failure(api.threads())

    expect(error.status).toBe(0)
    expect(error.message).toBe('Não consegui me conectar agora. Confira sua internet e tente de novo.')
  })

  it('um 401 fora do login avisa que a sessão acabou', async () => {
    const ended = vi.fn()
    setUnauthorizedHandler(ended)
    mockFetch(reply(401, { detail: 'Sua sessão expirou. Entre de novo.' }))

    const error = await failure(api.notices())

    expect(error.status).toBe(401)
    expect(ended).toHaveBeenCalledOnce()
  })

  it('senha errada no login (401) não conta como sessão encerrada', async () => {
    const ended = vi.fn()
    setUnauthorizedHandler(ended)
    mockFetch(reply(401, { detail: 'E-mail ou senha incorretos.' }))

    await failure(api.login({ email: 'ana@exemplo.com', password: 'x' }))
    mockFetch(reply(401, { detail: 'Faça login para continuar.' }))
    await failure(api.logout())

    expect(ended).not.toHaveBeenCalled()
  })
})

describe('a lua do mês nos erros (X-Usage-State)', () => {
  const usageReply = (state: string) =>
    new Response(JSON.stringify({ detail: 'O uso de novembro acabou.' }), {
      status: 429,
      headers: { 'Content-Type': 'application/json', 'X-Usage-State': state },
    })

  afterEach(() => setUsageStateHandler(null))

  it('um 429 da lua traz o estado (pausado ou econômico) e avisa quem guarda a lua', async () => {
    const heard = vi.fn()
    setUsageStateHandler(heard)
    mockFetch(usageReply('paused'))

    const error = await failure(api.createThread('Oi'))

    expect(error.status).toBe(429)
    expect(error.message).toBe('O uso de novembro acabou.')
    expect(error.usageState).toBe('paused')
    expect(isUsagePaused(error)).toBe(true)
    expect(usageStateOf(error)).toBe('paused')
    expect(heard).toHaveBeenCalledExactlyOnceWith('paused')
  })

  it('econômico: a tarefa espera o dia 1º (não é o mês pausado)', async () => {
    mockFetch(usageReply('economy'))
    const error = await failure(api.readSite('sorriso.com.br'))
    expect(error.usageState).toBe('economy')
    expect(isUsagePaused(error)).toBe(false)
  })

  it('sem o cabeçalho (ou com um valor estranho), não é da lua', async () => {
    const heard = vi.fn()
    setUsageStateHandler(heard)
    mockFetch(reply(429, { detail: 'Muitas mensagens em pouco tempo.' }))
    expect((await failure(api.createThread('Oi'))).usageState).toBeNull()
    mockFetch(usageReply('cheio'))
    expect((await failure(api.createThread('Oi'))).usageState).toBeNull()
    expect(heard).not.toHaveBeenCalled()
    expect(usageStateOf(new Error('x'))).toBeNull()
  })

  it('busca a lua em /usage/meter', async () => {
    const fetch = mockFetch(reply(200, { percent: 37 }))
    await api.usageMeter()
    expect(fetch).toHaveBeenCalledWith('/api/usage/meter', expect.objectContaining({ method: 'GET' }))
  })
})
