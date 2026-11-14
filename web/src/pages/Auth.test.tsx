import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { PasswordField } from '../components/privacy/PasswordField'
import { ApiError } from '../lib/api'
import { StoreProvider } from '../lib/store'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { deferred, sleep } from '../test/deferred'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { Auth } from './Auth'

const fake = vi.hoisted(() => ({
  on: true,
  store: {
    signUp: vi.fn<(b: { name: string; email: string; password: string; company: string }) => Promise<void>>(),
    logIn: vi.fn<(b: { email: string; password: string }) => Promise<void>>(),
    readSite: vi.fn<(url: string) => Promise<string>>(),
    sessionEnded: false,
  },
}))

vi.mock('../lib/store', async (importOriginal) => {
  const real = await importOriginal<typeof import('../lib/store')>()
  // Quase todos os testes usam esta loja de mentira. Os do fim usam a de verdade, com o servidor de mentira.
  return { ...real, useStore: () => (fake.on ? fake.store : real.useStore()) }
})

const field = (name: string | RegExp) => screen.getByLabelText(name)
const button = (name: string | RegExp) => screen.getByRole('button', { name })
const LINK = /Link do site ou do Google Maps/
const TRUST = 'Grátis e sem cartão. O que eu anotar, você confere e desfaz.'

async function fillAccount({ name = 'Ana', email = 'ana@clinica.com', password = '12345678' } = {}) {
  await userEvent.type(field('Seu nome'), name)
  await userEvent.type(field('E-mail'), email)
  await userEvent.type(field('Senha'), password)
}

/** Preenche a tela 1 (a conta) e passa para a tela 2, "Sua empresa". */
async function toCompanyStep() {
  await fillAccount()
  await userEvent.click(button(/Continuar/))
}

beforeEach(() => {
  fake.on = true
  fake.store.sessionEnded = false
  fake.store.signUp.mockReset().mockResolvedValue(undefined)
  fake.store.logIn.mockReset().mockResolvedValue(undefined)
  fake.store.readSite.mockReset().mockResolvedValue('Li o site e guardei 3 informações novas no cérebro.')
})

describe('Auth', () => {
  it('quem perdeu a sessão volta direto em "Entrar", com o aviso', () => {
    fake.store.sessionEnded = true
    render(<Auth />)

    expect(screen.getByRole('button', { name: 'Entrar', pressed: true })).toBeInTheDocument()
    expect(screen.getByRole('status').textContent).toBe('Sua sessão terminou. Entre de novo.')
    expect(screen.queryByLabelText('Seu nome')).not.toBeInTheDocument()
    // Entrar não tem a regra do tamanho da senha nem a linha do cadastro.
    expect(screen.queryByText('Pelo menos 8 caracteres')).not.toBeInTheDocument()
    expect(screen.queryByText(TRUST)).not.toBeInTheDocument()
  })

  it('os campos usam 16 px (o iPhone não dá zoom) e os toques têm 44 px, nas duas telas', async () => {
    render(<Auth />)

    for (const name of ['Seu nome', 'E-mail', 'Senha']) expect(field(name)).toHaveClass('text-[16px]', 'min-h-11')
    expect(screen.getByRole('button', { name: 'Criar conta', pressed: true })).toHaveClass('min-h-11')
    expect(button('Mostrar senha')).toHaveClass('w-11', 'inset-y-0')
    expect(button('Como eu cuido dos seus dados')).toHaveClass('min-h-11')
    expect(screen.queryByText('Sua sessão terminou. Entre de novo.')).not.toBeInTheDocument()

    await toCompanyStep()
    for (const name of ['Nome da empresa', LINK]) expect(field(name)).toHaveClass('text-[16px]', 'min-h-11')
    expect(button('Voltar')).toHaveClass('h-11', 'w-11')
    expect(field('Nome da empresa')).toHaveAttribute('autocomplete', 'organization')
    expect(field(LINK)).toHaveAttribute('inputmode', 'url')
    expect(field(LINK)).toHaveAttribute('autocapitalize', 'none')
  })

  it('tela 1 (a conta) e tela 2 (a empresa): cada botão só liga com o que falta à vista', async () => {
    render(<Auth />)
    expect(screen.getByRole('heading', { name: 'Sua conta' })).toBeInTheDocument()
    expect(screen.getByText('1 de 2')).toBeInTheDocument()
    expect(screen.queryByLabelText('Nome da empresa')).not.toBeInTheDocument()
    const next = button(/Continuar/)
    expect(next).toBeDisabled()

    await fillAccount({ password: '1234567' })
    expect(next).toBeDisabled()
    await userEvent.type(field('Senha'), '8')
    expect(next).toBeEnabled()
    await userEvent.click(next)

    expect(screen.getByRole('heading', { name: 'Sua empresa' })).toBeInTheDocument()
    expect(screen.getByText('2 de 2')).toBeInTheDocument()
    // O foco já está no campo da empresa: no celular, é só continuar digitando.
    expect(field('Nome da empresa')).toHaveFocus()
    expect(screen.queryByLabelText('Senha')).not.toBeInTheDocument()
    expect(field(LINK)).toHaveAccessibleDescription('Eu leio e já aprendo o que vocês fazem.')
    const create = button(/Criar conta grátis/)
    expect(create).toBeDisabled()
    expect(fake.store.signUp).not.toHaveBeenCalled()

    await userEvent.type(field('Nome da empresa'), '  Clínica Sorriso ')
    await userEvent.click(create)

    expect(fake.store.signUp).toHaveBeenCalledExactlyOnceWith({
      name: 'Ana',
      email: 'ana@clinica.com',
      password: '12345678',
      company: 'Clínica Sorriso',
    })
    await sleep(0)
    // Sem link, nada de leitura do site.
    expect(fake.store.readSite).not.toHaveBeenCalled()
  })

  it('com o link, a Luvela lê o site logo depois do cadastro, nunca antes', async () => {
    const signing = deferred<void>()
    fake.store.signUp.mockReturnValue(signing.promise)
    render(<Auth />)
    await toCompanyStep()
    await userEvent.type(field('Nome da empresa'), 'Clínica Sorriso')
    await userEvent.type(field(LINK), '  clinicasorriso.com.br ')
    await userEvent.click(button(/Criar conta grátis/))

    expect(fake.store.signUp).toHaveBeenCalledOnce()
    expect(button(/Um instante/)).toBeDisabled()
    expect(fake.store.readSite).not.toHaveBeenCalled()

    signing.resolve()
    await waitFor(() => expect(fake.store.readSite).toHaveBeenCalledExactlyOnceWith('clinicasorriso.com.br'))
  })

  it('link do Google Maps vale; se a leitura falhar, nada trava nem aparece erro, porque a conta já existe', async () => {
    fake.store.readSite.mockRejectedValue(new ApiError(502, 'Não consegui ler o site agora.'))
    render(<Auth />)
    await toCompanyStep()
    await userEvent.type(field('Nome da empresa'), 'Clínica Sorriso')
    await userEvent.type(field(LINK), 'https://maps.app.goo.gl/x1Y2z3')
    await userEvent.click(button(/Criar conta grátis/))

    await waitFor(() => expect(fake.store.readSite).toHaveBeenCalledExactlyOnceWith('https://maps.app.goo.gl/x1Y2z3'))
    await sleep(0)
    expect(fake.store.signUp).toHaveBeenCalledOnce()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('se o cadastro falhar, mostra a mensagem do servidor, libera o botão e não lê o site', async () => {
    fake.store.signUp.mockRejectedValue(new ApiError(409, 'Já existe uma conta com esse e-mail. Tente entrar.'))
    render(<Auth />)
    await toCompanyStep()
    await userEvent.type(field('Nome da empresa'), 'Clínica Sorriso')
    await userEvent.type(field(LINK), 'clinicasorriso.com.br')
    await userEvent.click(button(/Criar conta grátis/))

    expect((await screen.findByRole('alert')).textContent).toBe('Já existe uma conta com esse e-mail. Tente entrar.')
    expect(button(/Criar conta grátis/)).toBeEnabled()
    expect(screen.getByRole('heading', { name: 'Sua empresa' })).toBeInTheDocument()
    expect(fake.store.readSite).not.toHaveBeenCalled()
  })

  it('e-mail incompleto: avisa no próprio campo e fica na tela 1', async () => {
    render(<Auth />)
    await fillAccount({ email: 'ana@clinica' })
    await userEvent.click(button(/Continuar/))

    const input = field('E-mail')
    expect(input).toHaveFocus()
    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(input).toHaveAccessibleDescription('Confira o e-mail. Ele fica assim: nome@empresa.com.br')
    expect(screen.getByRole('heading', { name: 'Sua conta' })).toBeInTheDocument()

    await userEvent.type(input, '.com')
    expect(input).not.toHaveAttribute('aria-invalid')
    await userEvent.click(button(/Continuar/))
    expect(screen.getByRole('heading', { name: 'Sua empresa' })).toBeInTheDocument()
  })

  it('link que não parece um endereço: avisa no campo e ainda não cria a conta', async () => {
    render(<Auth />)
    await toCompanyStep()
    await userEvent.type(field('Nome da empresa'), 'Clínica Sorriso')
    await userEvent.type(field(LINK), 'clinica sorriso')
    await userEvent.click(button(/Criar conta grátis/))

    expect(fake.store.signUp).not.toHaveBeenCalled()
    expect(field(LINK)).toHaveFocus()
    expect(field(LINK)).toHaveAttribute('aria-invalid', 'true')
    expect(field(LINK)).toHaveAccessibleDescription('Confira o link (por exemplo, suaempresa.com.br) ou deixe em branco.')

    // O link é opcional: em branco, a conta sai sem leitura.
    await userEvent.clear(field(LINK))
    expect(field(LINK)).toHaveAccessibleDescription('Eu leio e já aprendo o que vocês fazem.')
    await userEvent.click(button(/Criar conta grátis/))
    expect(fake.store.signUp).toHaveBeenCalledOnce()
    await sleep(0)
    expect(fake.store.readSite).not.toHaveBeenCalled()
  })

  it('"Voltar" leva para a tela 1 com tudo o que foi digitado', async () => {
    render(<Auth />)
    await toCompanyStep()
    await userEvent.type(field('Nome da empresa'), 'Clínica Sorriso')
    await userEvent.click(button('Voltar'))

    expect(screen.getByRole('heading', { name: 'Sua conta' })).toHaveFocus()
    expect(field('Seu nome')).toHaveValue('Ana')
    expect(field('E-mail')).toHaveValue('ana@clinica.com')
    expect(field('Senha')).toHaveValue('12345678')

    await userEvent.click(button(/Continuar/))
    expect(field('Nome da empresa')).toHaveValue('Clínica Sorriso')
  })

  it('o olho mostra e esconde a senha sem tirar o foco do campo', async () => {
    render(<Auth />)
    const input = field('Senha')
    const eye = button('Mostrar senha')
    expect(input).toHaveAttribute('type', 'password')
    expect(eye).toHaveAttribute('aria-pressed', 'false')
    // À mostra, a senha não pode ganhar maiúscula nem "correção" do teclado do celular.
    expect(input).toHaveAttribute('autocorrect', 'off')
    expect(input).toHaveAttribute('autocapitalize', 'none')
    expect(input).toHaveAttribute('spellcheck', 'false')

    await userEvent.type(input, 'segredo1')
    await userEvent.click(eye)
    expect(input).toHaveAttribute('type', 'text')
    expect(eye).toHaveAttribute('aria-pressed', 'true')
    expect(input).toHaveFocus()
    expect(input).toHaveValue('segredo1')

    await userEvent.click(eye)
    expect(input).toHaveAttribute('type', 'password')
  })

  it('a regra dos 8 caracteres fica verde, com check, quando a senha chega lá', async () => {
    render(<Auth />)
    const input = field('Senha')
    const rule = screen.getByText('Pelo menos 8 caracteres')
    expect(rule).toHaveClass('text-mira-muted')
    // O leitor de tela ouve a mudança uma vez, ao chegar lá (e ao sair), e não a cada letra.
    expect(rule).toHaveAttribute('aria-live', 'polite')
    expect(input).toHaveAccessibleDescription('Pelo menos 8 caracteres: ainda não')

    await userEvent.type(input, '1234567')
    expect(rule).toHaveClass('text-mira-muted')
    await userEvent.type(input, '8')
    expect(rule).toHaveClass('text-emerald-700')
    expect(input).toHaveAccessibleDescription('Pelo menos 8 caracteres: pronto')

    await userEvent.type(input, '{Backspace}')
    expect(rule).toHaveClass('text-mira-muted')
    expect(input).toHaveAccessibleDescription('Pelo menos 8 caracteres: ainda não')
  })

  it('a linha de confiança diz só o que é verdade, sem aceite de Termos ainda, e some em "Entrar"', async () => {
    render(<Auth />)
    expect(screen.getByText(TRUST)).toHaveClass('text-mira-muted')
    expect(screen.queryByText(/Termos/)).not.toBeInTheDocument()

    await toCompanyStep()
    expect(screen.getByText(TRUST)).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Entrar', pressed: false }))
    expect(screen.queryByText(TRUST)).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Como eu cuido dos seus dados' })).not.toBeInTheDocument()
  })

  it('"Como eu cuido dos seus dados" abre a folha com as promessas de verdade, e "Entendi" devolve o foco', async () => {
    render(<Auth />)
    const opener = button('Como eu cuido dos seus dados')
    await userEvent.click(opener)

    const sheet = screen.getByRole('dialog', { name: 'Como eu cuido dos seus dados' })
    expect(within(sheet).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      'O que você me conta eu anoto e lembro na hora, com recibo e Desfazer. Apagar, dado de pagamento e rotina nova só com o seu ok.',
      'As ações importantes ficam no Histórico: o que foi feito, por quem e quando.',
      'Em Privacidade e segurança, você baixa uma cópia dos seus dados ou apaga a conta quando quiser.',
    ])

    await userEvent.click(within(sheet).getByRole('button', { name: 'Entendi' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(opener).toHaveFocus()
  })

  it('mostra a mensagem do servidor quando o login falha', async () => {
    fake.store.logIn.mockRejectedValue(new ApiError(401, 'E-mail ou senha incorretos.'))
    render(<Auth />)

    await userEvent.click(screen.getByRole('button', { name: 'Entrar', pressed: false }))
    expect(screen.queryByLabelText('Seu nome')).not.toBeInTheDocument()
    // No modo "Entrar" há dois botões com esse nome: a aba (aria-pressed) e o de enviar.
    const submit = screen.getAllByRole('button', { name: 'Entrar' }).find((b) => b.getAttribute('type') === 'submit')!
    expect(submit).toBeDisabled()

    await userEvent.type(field('E-mail'), 'ana@clinica.com')
    await userEvent.type(field('Senha'), 'errada')
    await userEvent.click(submit)

    expect((await screen.findByRole('alert')).textContent).toBe('E-mail ou senha incorretos.')
    expect(fake.store.logIn).toHaveBeenCalledExactlyOnceWith({ email: 'ana@clinica.com', password: 'errada' })
    expect(submit).toBeEnabled()
  })
})

describe('PasswordField (o mesmo de Privacidade e segurança)', () => {
  const noop = () => undefined

  it('com erro, a mensagem vermelha toma o lugar da regra e marca o campo', () => {
    const message = 'A nova senha precisa ter pelo menos 8 caracteres.'
    const { rerender } = render(
      <PasswordField label="Nova senha" value="" onChange={noop} autoComplete="new-password" minLength={8} />,
    )
    expect(screen.getByText('Pelo menos 8 caracteres')).toBeInTheDocument()

    rerender(
      <PasswordField label="Nova senha" value="1234" onChange={noop} autoComplete="new-password" minLength={8} invalid hint={message} />,
    )
    const input = screen.getByLabelText('Nova senha')
    expect(screen.queryByText('Pelo menos 8 caracteres')).not.toBeInTheDocument()
    expect(screen.getByText(message)).toHaveClass('text-red-600')
    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(input).toHaveAccessibleDescription(message)
  })

  it('cada olho diz de qual campo é e fica desligado junto com o campo', () => {
    render(
      <>
        <PasswordField label="Senha atual" value="" onChange={noop} autoComplete="current-password" />
        <PasswordField label="Sua senha, para confirmar" value="" onChange={noop} autoComplete="current-password" disabled />
      </>,
    )
    const [current, confirm] = screen.getAllByRole('button', { name: 'Mostrar senha' })
    expect(current).toHaveAccessibleDescription('Senha atual')
    expect(current).toBeEnabled()
    expect(confirm).toHaveAccessibleDescription('Sua senha, para confirmar')
    expect(confirm).toBeDisabled()
    // Sem regra nem dica, o campo não aponta para uma descrição que não existe.
    expect(screen.getByLabelText('Senha atual')).not.toHaveAttribute('aria-describedby')
  })
})

describe('cadastro com a loja de verdade (e o servidor de mentira)', () => {
  const me = makeMe({ user: { name: 'Ana Souza', email: 'ana@clinica.com' } })
  const home = { level: 1, name: 'Oi, Ana! Como posso ajudar?' }

  function server(site: Reply | (() => Promise<Reply>)) {
    return mockApi({
      ...workspaceRoutes(me),
      'GET /api/session': { body: { me: null } },
      'GET /api/me': { status: 401, body: { detail: 'Faça login para continuar.' } },
      'POST /api/auth/signup': { status: 201, body: me },
      'GET /api/notices': { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } },
      'POST /api/brain/site': site,
    })
  }

  async function signUpWithLink(link: string) {
    render(
      <StoreProvider>
        <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <AppRoutes />
        </MemoryRouter>
      </StoreProvider>,
    )
    await userEvent.type(await screen.findByLabelText('Seu nome'), 'Ana Souza')
    await userEvent.type(field('E-mail'), 'ana@clinica.com')
    await userEvent.type(field('Senha'), '12345678')
    await userEvent.click(button(/Continuar/))
    await userEvent.type(field('Nome da empresa'), 'Clínica Sorriso')
    await userEvent.type(field(LINK), link)
    await userEvent.click(button(/Criar conta grátis/))
  }

  beforeEach(() => {
    fake.on = false
    localStorage.clear()
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('entra no app na hora; a leitura do site começa depois do cadastro e não segura ninguém', async () => {
    const reading = deferred<Reply>()
    const api = server(() => reading.promise)
    await signUpWithLink('clinicasorriso.com.br')

    expect(await screen.findByRole('heading', home)).toBeInTheDocument()
    await waitFor(() => expect(api.called('POST', '/api/brain/site')).toHaveLength(1))
    expect(api.called('POST', '/api/brain/site')[0].body).toEqual({ url: 'clinicasorriso.com.br' })
    const order = api.calls.map((c) => `${c.method} ${c.path}`)
    expect(order.indexOf('POST /api/auth/signup')).toBeLessThan(order.indexOf('POST /api/brain/site'))
  })

  it('se a leitura do site falhar, a pessoa continua dentro do app, sem erro na tela', async () => {
    const api = server({ status: 502, body: { detail: 'Não consegui ler o site agora. Tente de novo.' } })
    await signUpWithLink('clinicasorriso.com.br')

    expect(await screen.findByRole('heading', home)).toBeInTheDocument()
    await waitFor(() => expect(api.called('POST', '/api/brain/site')).toHaveLength(1))
    await sleep(50)
    expect(screen.queryByText(/Não consegui ler o site/)).not.toBeInTheDocument()
    expect(screen.getByRole('heading', home)).toBeInTheDocument()
  })
})
