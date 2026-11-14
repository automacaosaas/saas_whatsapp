import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../lib/api'
import type { ActivityItem, LearningSettings } from '../lib/types'
import { mockApi } from '../test/api'
import { makeMe } from '../test/fixtures'
import { renderAt } from '../test/utils'
import { Privacy } from './Privacy'

const store = vi.hoisted(() => ({
  logOutEverywhere: vi.fn(() => Promise.resolve()),
  deleteAccount: vi.fn<(password: string) => Promise<void>>(() => Promise.resolve()),
}))
// O plano de quem está usando (a noite do Grátis é uma vez por semana).
const account = vi.hoisted(() => ({ plan: 'free' as 'free' | 'pro' | 'studio' }))

vi.mock('../lib/store', () => ({
  useStore: () => ({
    me: makeMe({ plan: account.plan }),
    brain: [
      { id: 'identity', title: 'Identidade', description: '', facts: ['Nome: Clínica Sorriso', 'Abre às 8h'] },
      { id: 'channels', title: 'Canais', description: '', facts: ['WhatsApp Business conectado'] },
      { id: 'customers', title: 'Clientes', description: '', facts: [] },
    ],
    connectors: [
      { id: 'whatsapp', name: 'WhatsApp Business', connected: true, permission: 'approve', comingSoon: false },
      { id: 'payments', name: 'Pagamentos', connected: false, permission: 'suggest', comingSoon: false },
      { id: 'gmail', name: 'Gmail', connected: false, permission: 'suggest', comingSoon: true },
    ],
    ...store,
  }),
}))

const item = (id: number, actor: ActivityItem['actor'], summary: string): ActivityItem => ({
  id: String(id),
  actor,
  action: 'x',
  summary,
  createdAt: new Date().toISOString(),
})

const history = [item(3, 'agent', 'Criei o carrossel “Dicas”.'), item(2, 'owner', 'Plano alterado para Pro'), item(1, 'system', 'Conta criada')]

function server(routes = {}) {
  return mockApi({
    'GET /api/activity': (_body, url) => ({ body: { items: history.slice(0, Number(url.searchParams.get('limit'))) } }),
    ...routes,
  })
}

let downloads: { name: string; blob: Blob }[]

beforeEach(() => {
  downloads = []
  let blob: Blob
  vi.spyOn(URL, 'createObjectURL').mockImplementation((b) => {
    blob = b as Blob
    return 'blob:mira'
  })
  vi.spyOn(URL, 'revokeObjectURL').mockReturnValue(undefined)
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    downloads.push({ name: this.download, blob })
  })
})

afterEach(() => {
  account.plan = 'free'
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

/** Só os pedidos do Histórico (a tela também pergunta as chaves do aprendizado ao abrir). */
const activityCalls = (calls: { path: string }[]) => calls.map((c) => c.path).filter((path) => path.startsWith('/api/activity'))

describe('Privacidade e segurança', () => {
  it('mostra o que a Luvela sabe, as permissões e o histórico', async () => {
    server()
    renderAt(<Privacy />, '/privacidade')

    expect(screen.getByText(/Guardo 3 informações sobre a sua empresa/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Abrir o Cérebro/ })).toHaveAttribute('href', '/cerebro')
    const tools = screen.getByRole('region', { name: 'Conexões e permissões' })
    // Só as conectadas, com o nível; as outras viram uma linha (a lista completa fica em PrivacyConnections.test.tsx).
    expect(within(tools).getByText('Agir com aprovação')).toBeInTheDocument()
    expect(within(tools).queryByText('Pagamentos')).not.toBeInTheDocument()
    expect(within(tools).getByText('As outras ferramentas estão desligadas.')).toBeInTheDocument()
    expect(within(tools).queryByText('Gmail')).not.toBeInTheDocument()

    const timeline = screen.getByRole('region', { name: 'Histórico' })
    expect(await within(timeline).findByText('Criei o carrossel “Dicas”.')).toBeInTheDocument()
    expect(within(timeline).getByText(/^Luvela ·/)).toBeInTheDocument()
    expect(within(timeline).getByText(/^Você ·/)).toBeInTheDocument()
    expect(within(timeline).getByText(/^Sistema ·/)).toBeInTheDocument()
  })

  it('diz só o que o código faz: o que eu faço sozinha, o que apagar apaga e a marca de segurança do navegador', async () => {
    server()
    renderAt(<Privacy />, '/privacidade')

    const knows = screen.getByRole('region', { name: 'O que a Luvela sabe' })
    expect(within(knows).getByText(/Sozinha, eu só anoto, corrijo e marco o que saiu das suas mensagens/)).toBeInTheDocument()
    expect(within(knows).getByText(/apagar é sempre com o seu ok/)).toBeInTheDocument()
    expect(within(knows).queryByText(/no máximo vira um cartão/)).not.toBeInTheDocument()
    const data = screen.getByRole('region', { name: 'Seus dados' })
    expect(within(data).getByText(/os\s+nomes, contatos, chaves ou números longos que ela tinha/)).toBeInTheDocument()
    expect(within(data).getByText(/você pode apagar a conversa inteira/)).toBeInTheDocument()
    const security = screen.getByRole('region', { name: 'Segurança' })
    expect(within(security).getByText(/Este navegador guarda uma marca de segurança/)).toBeInTheDocument()
    await within(screen.getByRole('region', { name: 'Histórico' })).findByText('Criei o carrossel “Dicas”.')
  })

  it('o Histórico diz o que entra nele, sem prometer que é tudo', async () => {
    server()
    renderAt(<Privacy />, '/privacidade')

    const timeline = screen.getByRole('region', { name: 'Histórico' })
    expect(within(timeline).getByText(/^Aqui ficam as ações importantes, como conexões, propostas, rotinas/)).toBeInTheDocument()
    expect(screen.queryByText(/Tudo o que/)).not.toBeInTheDocument()
    expect(screen.queryByText(/tudo o que eu fiz/)).not.toBeInTheDocument()
    await within(timeline).findByText('Criei o carrossel “Dicas”.')
  })

  it('um "Ver mais" que falha avisa e deixa tentar de novo, sem sumir com o botão', async () => {
    let failNext = false
    const api = mockApi({
      'GET /api/activity': (_body, url) => {
        if (failNext) return { status: 502, body: { detail: 'Fora do ar.' } }
        const limit = Number(url.searchParams.get('limit'))
        return { body: { items: Array.from({ length: limit }, (_, i) => item(i, 'owner', `Ação ${i}`)) } }
      },
    })
    renderAt(<Privacy />, '/privacidade')
    const more = await screen.findByRole('button', { name: 'Ver mais' })

    failNext = true
    await userEvent.click(more)
    expect(await screen.findByText(/Não consegui carregar mais agora/)).toBeInTheDocument()
    expect(screen.getByText('Ação 9')).toBeInTheDocument()

    failNext = false
    await userEvent.click(screen.getByRole('button', { name: 'Tentar de novo' }))
    expect(await screen.findByText('Ação 29')).toBeInTheDocument()
    expect(activityCalls(api.calls)).toEqual(['/api/activity?limit=10', '/api/activity?limit=30', '/api/activity?limit=30'])
  })

  it('"Ver mais" busca um pedaço maior do histórico', async () => {
    const api = mockApi({
      'GET /api/activity': (_body, url) => {
        const limit = Number(url.searchParams.get('limit'))
        return { body: { items: Array.from({ length: limit }, (_, i) => item(i, 'owner', `Ação ${i}`)) } }
      },
    })
    renderAt(<Privacy />, '/privacidade')

    await userEvent.click(await screen.findByRole('button', { name: 'Ver mais' }))

    expect(await screen.findByText('Ação 29')).toBeInTheDocument()
    expect(activityCalls(api.calls)).toEqual(['/api/activity?limit=10', '/api/activity?limit=30'])
  })

  it('"Baixar meus dados" salva o arquivo JSON e o registro aparece no histórico', async () => {
    const data = { account: { name: 'Luiz', email: 'luiz@exemplo.com' }, brain: [] }
    const api = server({ 'GET /api/account/export': { body: data } })
    renderAt(<Privacy />, '/privacidade')

    await userEvent.click(screen.getByRole('button', { name: /Baixar meus dados/ }))

    expect(await screen.findByText(/Pronto! Baixei o arquivo luvela-dados\.json/)).toBeInTheDocument()
    expect(downloads).toHaveLength(1)
    expect(downloads[0].name).toBe('luvela-dados.json')
    expect(JSON.parse(await downloads[0].blob.text())).toEqual(data)
    await waitFor(() => expect(api.called('GET', '/api/activity?limit=10')).toHaveLength(2))
  })

  it('a troca de senha confere os campos antes de enviar', async () => {
    const api = server({ 'POST /api/account/password': { status: 204 } })
    renderAt(<Privacy />, '/privacidade')
    const form = screen.getByRole('form', { name: 'Trocar senha' })
    const submit = within(form).getByRole('button', { name: 'Trocar senha' })

    await userEvent.type(within(form).getByLabelText('Senha atual'), 'senha-antiga')
    await userEvent.type(within(form).getByLabelText('Nova senha'), '1234567')
    expect(within(form).getByText('A nova senha precisa ter pelo menos 8 caracteres.')).toBeInTheDocument()
    expect(submit).toBeDisabled()

    await userEvent.type(within(form).getByLabelText('Nova senha'), '8')
    await userEvent.type(within(form).getByLabelText('Repita a nova senha'), '1234')
    expect(within(form).getByText('As duas senhas novas não são iguais.')).toBeInTheDocument()
    expect(submit).toBeDisabled()

    await userEvent.type(within(form).getByLabelText('Repita a nova senha'), '5678')
    expect(submit).toBeEnabled()
    await userEvent.click(submit)

    expect(await within(form).findByText(/Senha trocada!/)).toBeInTheDocument()
    expect(api.called('POST', '/api/account/password')[0].body).toEqual({
      currentPassword: 'senha-antiga',
      newPassword: '12345678',
    })
    expect(within(form).getByLabelText('Senha atual')).toHaveValue('')
  })

  it('a troca de senha mostra o erro do servidor', async () => {
    server({
      'POST /api/account/password': { status: 400, body: { detail: 'Essa não é a sua senha atual. Confira e tente de novo.' } },
    })
    renderAt(<Privacy />, '/privacidade')
    const form = screen.getByRole('form', { name: 'Trocar senha' })

    await userEvent.type(within(form).getByLabelText('Senha atual'), 'errada')
    await userEvent.type(within(form).getByLabelText('Nova senha'), '12345678')
    await userEvent.type(within(form).getByLabelText('Repita a nova senha'), '12345678')
    await userEvent.click(within(form).getByRole('button', { name: 'Trocar senha' }))

    expect((await within(form).findByRole('alert')).textContent).toBe('Essa não é a sua senha atual. Confira e tente de novo.')
  })

  it('sair de todos os aparelhos pede confirmação', async () => {
    server()
    renderAt(<Privacy />, '/privacidade')

    await userEvent.click(screen.getByRole('button', { name: /Sair de todos os aparelhos/ }))
    expect(store.logOutEverywhere).not.toHaveBeenCalled()
    const dialog = screen.getByRole('alertdialog', { name: 'Sair de todos os aparelhos?' })
    // A pergunta de confirmação é lida junto com a explicação.
    expect(dialog).toHaveAccessibleDescription('Você vai precisar entrar de novo aqui e em qualquer outro aparelho.')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Sair de todos' }))

    expect(store.logOutEverywhere).toHaveBeenCalledOnce()
  })

  it('apagar a conta exige a senha e uma confirmação', async () => {
    server()
    renderAt(<Privacy />, '/privacidade')
    const zone = screen.getByRole('form', { name: 'Apagar conta' })
    const erase = within(zone).getByRole('button', { name: /Apagar minha conta/ })
    expect(erase).toBeDisabled()

    await userEvent.type(within(zone).getByLabelText('Sua senha, para confirmar'), 'minha-senha')
    await userEvent.click(erase)
    expect(store.deleteAccount).not.toHaveBeenCalled()

    const dialog = screen.getByRole('alertdialog', { name: 'Apagar a conta de vez?' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Sim, apagar tudo' }))

    expect(store.deleteAccount).toHaveBeenCalledExactlyOnceWith('minha-senha')
  })

  it('senha errada ao apagar a conta: nada some e o motivo aparece', async () => {
    store.deleteAccount.mockRejectedValueOnce(new ApiError(400, 'Essa não é a sua senha atual. Confira e tente de novo.'))
    server()
    renderAt(<Privacy />, '/privacidade')
    const zone = screen.getByRole('form', { name: 'Apagar conta' })

    await userEvent.type(within(zone).getByLabelText('Sua senha, para confirmar'), 'errada')
    await userEvent.click(within(zone).getByRole('button', { name: /Apagar minha conta/ }))
    await userEvent.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Sim, apagar tudo' }))

    expect((await within(zone).findByRole('alert')).textContent).toBe('Essa não é a sua senha atual. Confira e tente de novo.')
  })
})

const learning = (overrides: Partial<LearningSettings> = {}): LearningSettings => ({
  sleep: true,
  network: true,
  sleepAvailable: true,
  sleepAi: true,
  networkAvailable: false,
  changedAt: null,
  ...overrides,
})

describe('Privacidade e segurança: como eu fico melhor', () => {
  it('não aparece quando o aprendizado está desligado no servidor, nem quando a pergunta falha', async () => {
    const api = server({ 'GET /api/learning/settings': { body: learning({ sleepAvailable: false }) } })
    renderAt(<Privacy />, '/privacidade')

    await waitFor(() => expect(api.called('GET', '/api/learning/settings')).toHaveLength(1))
    await within(screen.getByRole('region', { name: 'Histórico' })).findByText('Criei o carrossel “Dicas”.')
    expect(screen.queryByRole('region', { name: 'Como eu fico melhor' })).not.toBeInTheDocument()
    expect(screen.queryByRole('switch')).not.toBeInTheDocument()
  })

  it('a chave da noite diz o que acontece com os dados e, desligada, entra no Histórico', async () => {
    account.plan = 'pro'
    let current = learning()
    const api = server({
      'GET /api/learning/settings': () => ({ body: current }),
      'PUT /api/learning/settings': (body: unknown) => {
        current = { ...current, ...(body as Partial<LearningSettings>), changedAt: '2026-11-10T10:00:00+00:00' }
        return { body: current }
      },
    })
    renderAt(<Privacy />, '/privacidade')

    const region = await screen.findByRole('region', { name: 'Como eu fico melhor' })
    const sleep = within(region).getByRole('switch', { name: 'Organizar meu Cérebro à noite' })
    expect(sleep).toHaveAttribute('aria-checked', 'true')
    expect(within(region).getByText(/^De madrugada, eu releio o que você me contou/)).toHaveTextContent(
      /De manhã, você confere cada uma: nada muda sem o seu ok\.$/,
    )
    expect(within(region).getByText(/vão para o serviço de IA, sem a camada Clientes/)).toHaveTextContent(
      /telefone, e-mail ou CPF de outra pessoa\), com CNPJ e números de cartão escondidos\.$/,
    )
    expect(within(region).queryByRole('switch', { name: 'Ajudar a melhorar a Luvela' })).not.toBeInTheDocument()

    await userEvent.click(sleep)

    await waitFor(() => expect(sleep).toHaveAttribute('aria-checked', 'false'))
    expect(api.called('PUT', '/api/learning/settings')[0].body).toEqual({ sleep: false })
    expect(
      within(region).getByText(
        'Desligado: à noite eu não releio nada. O que você me conta no chat continua sendo anotado na hora.',
      ),
    ).toBeInTheDocument()
    await waitFor(() => expect(api.called('GET', '/api/activity?limit=10')).toHaveLength(2))
  })

  it('sem o serviço de IA, a noite só olha os lembretes e diz que nada vai para a IA; no Grátis, uma vez por semana', async () => {
    server({ 'GET /api/learning/settings': { body: learning({ sleepAi: false }) } })
    renderAt(<Privacy />, '/privacidade')

    const region = await screen.findByRole('region', { name: 'Como eu fico melhor' })
    expect(within(region).getByText(/^Uma vez por semana, na noite de domingo, eu confiro os lembretes/)).toBeInTheDocument()
    expect(within(region).getByText('Por enquanto, isso é feito só com regras: nada vai para o serviço de IA.')).toBeInTheDocument()
    expect(within(region).queryByText(/sem a camada Clientes/)).not.toBeInTheDocument()
  })

  it('se não der para salvar, a chave fica como estava e o motivo aparece', async () => {
    server({
      'GET /api/learning/settings': { body: learning() },
      'PUT /api/learning/settings': { status: 503, body: { detail: 'Não consegui salvar agora. Tente de novo.' } },
    })
    renderAt(<Privacy />, '/privacidade')

    const region = await screen.findByRole('region', { name: 'Como eu fico melhor' })
    const sleep = within(region).getByRole('switch', { name: 'Organizar meu Cérebro à noite' })
    await userEvent.click(sleep)

    expect((await within(region).findByRole('alert')).textContent).toBe('Não consegui salvar agora. Tente de novo.')
    expect(sleep).toHaveAttribute('aria-checked', 'true')
  })

  it('"Ajudar a melhorar a Luvela" só aparece ligada no servidor, dizendo o que entra e o que não entra', async () => {
    const api = server({
      'GET /api/learning/settings': { body: learning({ sleepAvailable: false, networkAvailable: true }) },
      'PUT /api/learning/settings': (body: unknown) => ({
        body: learning({ sleepAvailable: false, networkAvailable: true, ...(body as Partial<LearningSettings>) }),
      }),
    })
    renderAt(<Privacy />, '/privacidade')

    const region = await screen.findByRole('region', { name: 'Como eu fico melhor' })
    expect(within(region).queryByRole('switch', { name: 'Organizar meu Cérebro à noite' })).not.toBeInTheDocument()
    const network = within(region).getByRole('switch', { name: 'Ajudar a melhorar a Luvela' })
    expect(within(region).getByText(/sempre de pelo menos 5 empresas juntas/)).toHaveTextContent(/e nada do WhatsApp\./)

    await userEvent.click(network)

    await waitFor(() => expect(network).toHaveAttribute('aria-checked', 'false'))
    expect(api.called('PUT', '/api/learning/settings')[0].body).toEqual({ network: false })
    expect(
      within(region).getByText('Desligado: a sua empresa fica fora dessas contagens a partir da próxima semana.'),
    ).toBeInTheDocument()
  })
})
