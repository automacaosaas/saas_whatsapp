// A caixa de mensagem: escrever e enviar, o menu "+", e o microfone (tocar, gravar, cancelar, enviar o áudio, o limite
// de 1 minuto, permissão negada, erros do servidor e o "Corrigir"). O microfone e o servidor são de mentira.
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactElement } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { onOpenDocumentUpload } from '../lib/events'
import { StoreProvider } from '../lib/store'
import type { Me, Transcription } from '../lib/types'
import { markIntroSeen, voiceCopy } from '../lib/voice'
import { mockApi } from '../test/api'
import type { Reply } from '../test/api'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { domError, FakeRecorder, hidePage, installMedia, removeMedia, showPage } from '../test/media'
import { PromptBox } from './PromptBox'
import { VoiceMark } from './VoiceMark'

const notices = { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } }
const voiceMe = makeMe({ voice: { enabled: true, maxSeconds: 60, provider: 'Deepgram' } })
const heard: Transcription = {
  text: 'Me lembra de pagar o freelancer na sexta',
  durationSeconds: 3.1,
  language: 'pt-BR',
  confident: true,
}

type Route = Reply | ((body: unknown, url: URL) => Reply | Promise<Reply>)

function renderWithStore(ui: ReactElement, me: Me = makeMe(), routes: Record<string, Route> = {}) {
  const server = mockApi({ ...workspaceRoutes(me), 'GET /api/notices': notices, ...routes })
  const view = render(
    <StoreProvider>
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>{ui}</MemoryRouter>
    </StoreProvider>,
  )
  return Object.assign(server, { unmount: view.unmount })
}

function setup(props: { busy?: boolean; onSubmit?: (text: string) => boolean | void } = {}) {
  const onSubmit = vi.fn(props.onSubmit ?? (() => undefined))
  renderWithStore(<PromptBox onSubmit={onSubmit} busy={props.busy} />)
  return {
    onSubmit,
    input: screen.getByRole('textbox', { name: 'Mensagem para a Luvela' }),
    send: screen.getByRole('button', { name: 'Enviar' }),
  }
}

afterEach(() => {
  removeMedia()
  showPage()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('PromptBox', () => {
  it('Enter envia o texto sem espaços sobrando e limpa a caixa', async () => {
    const { onSubmit, input } = setup()

    await userEvent.type(input, '  Cobre quem está atrasado  {Enter}')

    expect(onSubmit).toHaveBeenCalledExactlyOnceWith('Cobre quem está atrasado')
    expect(input).toHaveValue('')
  })

  it('não deixa enviar vazio nem só com espaços', async () => {
    const { onSubmit, input, send } = setup()
    expect(send).toBeDisabled()

    await userEvent.type(input, '   {Enter}')

    expect(send).toBeDisabled()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('Shift+Enter quebra a linha em vez de enviar', async () => {
    const { onSubmit, input, send } = setup()

    await userEvent.type(input, 'Primeira linha{Shift>}{Enter}{/Shift}segunda')

    expect(onSubmit).not.toHaveBeenCalled()
    expect(input).toHaveValue('Primeira linha\nsegunda')

    await userEvent.click(send)
    expect(onSubmit).toHaveBeenCalledExactlyOnceWith('Primeira linha\nsegunda')
  })

  it('com a Luvela ocupada, dá para escrever mas o envio espera, sem apagar o texto', async () => {
    const { onSubmit, input, send } = setup({ busy: true })

    await userEvent.type(input, 'segunda{Enter}')

    expect(onSubmit).not.toHaveBeenCalled()
    expect(input).toHaveValue('segunda')
    expect(send).toBeDisabled()
  })

  it('quando quem recebe recusa o envio (false), o texto fica na caixa', async () => {
    const { onSubmit, input } = setup({ onSubmit: () => false })

    await userEvent.type(input, 'ainda não{Enter}')

    expect(onSubmit).toHaveBeenCalledOnce()
    expect(input).toHaveValue('ainda não')
  })

  it('não tem a chave "Mira cuida / Só sugerir" (nem com o nome novo): as ações sempre esperam a sua aprovação', async () => {
    setup()

    expect(screen.queryByText(/(Mira|Luvela) cuida/)).not.toBeInTheDocument()
    expect(screen.queryByText(/Só sugerir/)).not.toBeInTheDocument()
    expect(screen.getAllByRole('button').map((b) => b.getAttribute('aria-label'))).toEqual(['Adicionar', 'Enviar'])
  })

  it('os botões têm 44 px de toque e o menu diz o que faz', async () => {
    const { send } = setup()
    const add = screen.getByRole('button', { name: 'Adicionar' })
    expect(add).toHaveClass('h-11', 'w-11')
    expect(send).toHaveClass('h-11', 'w-11')

    await userEvent.click(add)

    const menu = add.parentElement as HTMLElement
    expect(within(menu).getByRole('button', { name: 'Pedir para ler meu site' })).toBeInTheDocument()
    expect(within(menu).getByRole('button', { name: 'Enviar nota ou recibo' })).toBeInTheDocument()
    expect(within(menu).queryByText('Colar link do site')).not.toBeInTheDocument()
  })
})

describe('"Enviar nota ou recibo" no "+"', () => {
  it('pede o envio para quem cuida das notas, dentro do mesmo toque', async () => {
    const opened = vi.fn()
    const off = onOpenDocumentUpload(opened)
    setup()

    await userEvent.click(screen.getByRole('button', { name: 'Adicionar' }))
    await userEvent.click(screen.getByRole('button', { name: 'Enviar nota ou recibo' }))

    expect(opened).toHaveBeenCalledOnce()
    expect(screen.queryByRole('button', { name: 'Enviar nota ou recibo' })).not.toBeInTheDocument()
    expect(screen.queryByText('Ainda não consigo receber notas por aqui.')).not.toBeInTheDocument()
    off()
  })

  it('sem ninguém para receber a nota, diz a verdade em vez de não fazer nada', async () => {
    setup()

    await userEvent.click(screen.getByRole('button', { name: 'Adicionar' }))
    await userEvent.click(screen.getByRole('button', { name: 'Enviar nota ou recibo' }))

    expect(screen.getByRole('status')).toHaveTextContent('Ainda não consigo receber notas por aqui.')
  })
})

// ---------- microfone ----------

interface VoiceSetup {
  onSubmit?: (text: string, options?: { via: 'text' | 'voice' }) => boolean | void
  busy?: boolean
  me?: Me
  transcribe?: Route
  intro?: boolean
}

async function voiceSetup({ onSubmit: handler, busy, me = voiceMe, transcribe = { body: heard }, intro = false }: VoiceSetup = {}) {
  if (!intro) markIntroSeen()
  const onSubmit = vi.fn(handler ?? (() => undefined))
  const server = renderWithStore(<PromptBox onSubmit={onSubmit} busy={busy} compact />, me, {
    'POST /api/voice/transcriptions': transcribe,
  })
  const mic = await screen.findByRole('button', { name: 'Gravar áudio' })
  // O relógio dos testes anda sozinho (para o findBy) e pula quando o teste manda.
  vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'Date'] })
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
  return { onSubmit, server, mic, user }
}

const box = () => screen.queryByRole('textbox', { name: 'Mensagem para a Luvela' })
const announced = () => screen.getAllByRole('status').map((s) => s.textContent).join(' | ')

async function record(user: ReturnType<typeof userEvent.setup>, mic: HTMLElement, seconds = 3) {
  await user.click(mic)
  await screen.findByRole('button', { name: 'Cancelar' })
  // O "Cancelar" já aparece enquanto o microfone abre: o relógio só anda depois que a gravação começou de verdade
  // (o limite marcado). Só promessas aqui, nenhum tempo passa: com a máquina ocupada, o limite não chega antes da hora.
  for (let i = 0; i < 20 && !screen.queryByText('Gravando'); i++) {
    await act(async () => {
      await Promise.resolve()
    })
  }
  act(() => {
    vi.advanceTimersByTime(seconds * 1000)
  })
}

const transcriptionCalls = (server: ReturnType<typeof mockApi>) =>
  server.calls.filter((c) => c.method === 'POST' && c.path.startsWith('/api/voice/transcriptions'))

describe('microfone na caixa', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('sem a voz ligada no servidor, o microfone não aparece', async () => {
    installMedia()
    renderWithStore(<PromptBox onSubmit={vi.fn()} />, makeMe({ voice: { enabled: false, maxSeconds: 60, provider: null } }))

    await waitFor(() => expect(screen.getAllByRole('button').map((b) => b.getAttribute('aria-label'))).toEqual(['Adicionar', 'Enviar']))
    expect(screen.queryByRole('button', { name: 'Gravar áudio' })).not.toBeInTheDocument()
  })

  it('num navegador que não grava, o microfone também não aparece', async () => {
    renderWithStore(<PromptBox onSubmit={vi.fn()} />, voiceMe)

    await screen.findByRole('textbox', { name: 'Mensagem para a Luvela' })
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(screen.queryByRole('button', { name: 'Gravar áudio' })).not.toBeInTheDocument()
  })

  it('a primeira vez a Luvela explica antes do pedido do navegador; "Agora não" não liga nada', async () => {
    const media = installMedia()
    const { mic, user } = await voiceSetup({ intro: true })
    expect(mic).toHaveAttribute('aria-pressed', 'false')
    expect(mic).toHaveClass('h-11', 'w-11')

    await user.click(mic)

    expect(screen.getByText(voiceCopy.intro)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Usar o microfone' })).toHaveFocus()
    await user.click(screen.getByRole('button', { name: 'Agora não' }))

    expect(media.getUserMedia).not.toHaveBeenCalled()
    expect(box()).toBeInTheDocument()
    expect(mic).toHaveFocus()
  })

  it('"Usar o microfone" pede a permissão e começa a gravar; a frase não volta neste aparelho', async () => {
    const media = installMedia()
    const { mic, user } = await voiceSetup({ intro: true })

    await user.click(mic)
    await user.click(screen.getByRole('button', { name: 'Usar o microfone' }))

    await screen.findByRole('button', { name: 'Cancelar' })
    expect(media.getUserMedia).toHaveBeenCalledOnce()
    expect(mic).toHaveAttribute('aria-pressed', 'true')
    expect(mic).toHaveFocus()
    expect(localStorage.getItem('mira-voice-intro-v1')).toBe('1')
  })

  it('com a permissão já dada, o toque grava direto', async () => {
    installMedia({ permission: 'granted' })
    localStorage.clear()
    renderWithStore(<PromptBox onSubmit={vi.fn()} compact />, voiceMe)
    const mic = await screen.findByRole('button', { name: 'Gravar áudio' })
    await act(async () => {}) // a resposta da permissão chega

    await userEvent.click(mic)

    await screen.findByRole('button', { name: 'Cancelar' })
    expect(screen.queryByText(voiceCopy.intro)).not.toBeInTheDocument()
  })

  it('gravando: a caixa vira a barra com Cancelar, o tempo e Enviar, e a Luvela avisa que está ouvindo', async () => {
    installMedia()
    const { mic, user } = await voiceSetup()

    await record(user, mic, 7)

    expect(box()).not.toBeInTheDocument()
    expect(screen.getByText('Gravando')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByText('0:07')).toHaveTextContent('Tempo gravado: 0:07'))
    expect(screen.getByRole('button', { name: 'Cancelar' })).toHaveClass('min-h-11')
    expect(screen.getByRole('button', { name: 'Enviar' })).toBeEnabled()
    expect(mic).toHaveAttribute('aria-pressed', 'true')
    expect(announced()).toContain(voiceCopy.recording)
  })

  it('Enviar manda o áudio e o texto vai direto, marcado "por voz", com o microfone desligado', async () => {
    const media = installMedia()
    const { mic, user, onSubmit, server } = await voiceSetup()
    await record(user, mic, 3)

    await user.click(screen.getByRole('button', { name: 'Enviar' }))

    await waitFor(() => expect(onSubmit).toHaveBeenCalledExactlyOnceWith(heard.text, { via: 'voice' }))
    const [call] = transcriptionCalls(server)
    expect(call.path).toBe('/api/voice/transcriptions?seconds=3.0')
    const [, init] = vi.mocked(globalThis.fetch).mock.calls.find(([url]) => String(url).startsWith('/api/voice'))!
    expect(init?.body).toBeInstanceOf(Blob)
    expect(init?.headers).toEqual({ 'Content-Type': 'audio/webm;codecs=opus' })
    expect(media.streams[0].tracks[0].stopped).toBe(true)
    expect(box()).toHaveValue('')
    expect(mic).toHaveAttribute('aria-pressed', 'false')
    expect(mic).toHaveFocus()
  })

  it('tocar de novo no microfone também envia', async () => {
    installMedia()
    const { mic, user, onSubmit } = await voiceSetup()
    await record(user, mic, 2)

    await user.click(mic)

    await waitFor(() => expect(onSubmit).toHaveBeenCalledExactlyOnceWith(heard.text, { via: 'voice' }))
  })

  it('enquanto o áudio vira texto, a Luvela diz que está entendendo e dá para cancelar', async () => {
    installMedia()
    let answer: (reply: Reply) => void = () => undefined
    const { mic, user, onSubmit } = await voiceSetup({ transcribe: () => new Promise<Reply>((resolve) => (answer = resolve)) })
    await record(user, mic, 2)

    await user.click(screen.getByRole('button', { name: 'Enviar' }))

    await waitFor(() => expect(announced()).toContain(voiceCopy.sending))
    expect(screen.getByRole('button', { name: 'Enviar' })).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Cancelar' }))
    await act(async () => answer({ body: heard }))

    expect(onSubmit).not.toHaveBeenCalled()
    expect(box()).toHaveValue('')
    expect(announced()).toContain(voiceCopy.discarded)
  })

  it('Cancelar desliga o microfone e não manda nada', async () => {
    const media = installMedia()
    const { mic, user, onSubmit, server } = await voiceSetup()
    await record(user, mic, 4)

    await user.click(screen.getByRole('button', { name: 'Cancelar' }))

    expect(media.streams[0].tracks[0].stopped).toBe(true)
    expect(FakeRecorder.instances[0].stop).toHaveBeenCalled()
    expect(transcriptionCalls(server)).toHaveLength(0)
    expect(onSubmit).not.toHaveBeenCalled()
    expect(box()).toBeInTheDocument()
    expect(announced()).toContain(voiceCopy.discarded)
    expect(mic).toHaveFocus()
  })

  it('Esc cancela a gravação', async () => {
    const media = installMedia()
    const { mic, user } = await voiceSetup()
    await record(user, mic, 2)

    await user.keyboard('{Escape}')

    expect(media.streams[0].tracks[0].stopped).toBe(true)
    expect(box()).toBeInTheDocument()
  })

  it('o que eu escrevi antes de gravar continua na caixa', async () => {
    installMedia()
    const { mic, user } = await voiceSetup()
    await user.type(box()!, 'rascunho')

    await record(user, mic, 2)
    await user.click(screen.getByRole('button', { name: 'Cancelar' }))

    expect(box()).toHaveValue('rascunho')
  })

  it('texto duvidoso volta para a caixa com "Confira o que eu entendi"; enviado sem mudar, ainda é por voz', async () => {
    installMedia()
    const { mic, user, onSubmit } = await voiceSetup({ transcribe: { body: { ...heard, confident: false } } })
    await record(user, mic, 3)

    await user.click(screen.getByRole('button', { name: 'Enviar' }))

    await waitFor(() => expect(box()).toHaveValue(heard.text))
    expect(onSubmit).not.toHaveBeenCalled()
    expect(screen.getByText(voiceCopy.check)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Enviar' }))
    expect(onSubmit).toHaveBeenCalledExactlyOnceWith(heard.text, { via: 'voice' })
  })

  it('texto duvidoso corrigido pelo dono vai como digitado', async () => {
    installMedia()
    const { mic, user, onSubmit } = await voiceSetup({ transcribe: { body: { ...heard, text: 'pagar o João', confident: false } } })
    await record(user, mic, 3)
    await user.click(screen.getByRole('button', { name: 'Enviar' }))
    await waitFor(() => expect(box()).toHaveValue('pagar o João'))

    await user.type(box()!, ' dia 10{Enter}')

    expect(onSubmit).toHaveBeenCalledExactlyOnceWith('pagar o João dia 10')
  })

  it('com a Luvela ainda respondendo, o texto do áudio espera na caixa', async () => {
    installMedia()
    const { mic, user, onSubmit } = await voiceSetup({ busy: true })
    await record(user, mic, 3)

    await user.click(screen.getByRole('button', { name: 'Enviar' }))

    await waitFor(() => expect(box()).toHaveValue(heard.text))
    expect(onSubmit).not.toHaveBeenCalled()
    expect(screen.getByText(voiceCopy.waitBusy)).toBeInTheDocument()
  })

  it('quem recebe recusa (false): o texto do áudio fica na caixa', async () => {
    installMedia()
    const { mic, user, onSubmit } = await voiceSetup({ onSubmit: () => false })
    await record(user, mic, 3)

    await user.click(screen.getByRole('button', { name: 'Enviar' }))

    await waitFor(() => expect(box()).toHaveValue(heard.text))
    expect(onSubmit).toHaveBeenCalledOnce()
  })

  it('no limite de 1 minuto a gravação para sozinha e espera Enviar ou Cancelar', async () => {
    const media = installMedia()
    const { mic, user, onSubmit } = await voiceSetup()
    await record(user, mic, 50)

    await waitFor(() => expect(screen.getByText('Faltam 10 s')).toBeInTheDocument())
    expect(announced()).toContain(voiceCopy.almost(10))
    act(() => {
      vi.advanceTimersByTime(10_000)
    })

    expect(await screen.findByText('Chegou ao máximo')).toBeInTheDocument()
    expect(announced()).toContain(voiceCopy.full(60))
    expect(screen.getByText(voiceCopy.fullHint(60))).toBeInTheDocument()
    expect(screen.getByText('1:00')).toHaveTextContent('Tempo gravado: 1:00')
    expect(media.streams[0].tracks[0].stopped).toBe(true)
    await user.click(screen.getByRole('button', { name: 'Enviar' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledExactlyOnceWith(heard.text, { via: 'voice' }))
  })

  it('o limite vem do servidor', async () => {
    installMedia()
    const { mic, user } = await voiceSetup({ me: makeMe({ voice: { enabled: true, maxSeconds: 30, provider: 'Deepgram' } }) })
    await record(user, mic, 30)

    await waitFor(() => expect(announced()).toContain(voiceCopy.full(30)))
    expect(screen.getByText(voiceCopy.fullHint(30))).toBeInTheDocument()
  })

  it('um toque rápido demais não vai para o servidor e explica como gravar', async () => {
    installMedia()
    const { mic, user, server } = await voiceSetup()
    await user.click(mic)
    await screen.findByRole('button', { name: 'Cancelar' })

    await user.click(screen.getByRole('button', { name: 'Enviar' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(voiceCopy.tooShort)
    expect(transcriptionCalls(server)).toHaveLength(0)
  })

  it.each([
    ['NotAllowedError', voiceCopy.denied],
    ['NotFoundError', voiceCopy.noDevice],
    ['NotReadableError', voiceCopy.busyDevice],
  ])('microfone recusado (%s): a Luvela explica e a caixa volta', async (name, message) => {
    installMedia({ getUserMedia: () => Promise.reject(domError(name)) })
    const { mic, user } = await voiceSetup()

    await user.click(mic)

    expect(await screen.findByRole('alert')).toHaveTextContent(message)
    expect(mic).toHaveAttribute('aria-pressed', 'false')
    expect(box()).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Tentar de novo' })).not.toBeInTheDocument()
  })

  it('o app indo para o fundo para a gravação sem enviar', async () => {
    const media = installMedia()
    const { mic, user, server } = await voiceSetup()
    await record(user, mic, 3)

    act(() => hidePage())

    expect(await screen.findByRole('alert')).toHaveTextContent(voiceCopy.background)
    expect(media.streams[0].tracks[0].stopped).toBe(true)
    expect(transcriptionCalls(server)).toHaveLength(0)
  })

  it('o microfone caindo no meio avisa e não envia', async () => {
    const media = installMedia()
    const { mic, user } = await voiceSetup()
    await record(user, mic, 3)

    act(() => media.streams[0].tracks[0].end())

    expect(await screen.findByRole('alert')).toHaveTextContent(voiceCopy.interrupted)
  })

  it('sair da tela no meio da gravação desliga o microfone e não manda nada', async () => {
    const media = installMedia()
    const { mic, user, server } = await voiceSetup()
    await record(user, mic, 3)

    server.unmount()

    expect(media.streams[0].tracks[0].stopped).toBe(true)
    expect(transcriptionCalls(server)).toHaveLength(0)
  })

  it.each([
    [422, 'Não ouvi nada. Tenta de novo, mais perto do microfone?'],
    [413, 'Esse áudio ficou longo demais. Me manda em partes de até 1 minuto?'],
    [415, 'Não consegui abrir esse áudio. Tenta gravar de novo?'],
    [429, 'Seus minutos de voz deste mês acabaram. Eles voltam no dia 1º; até lá, é só escrever pra mim.'],
  ])('o servidor responde %i: a frase dele aparece, sem "Tentar de novo"', async (status, detail) => {
    installMedia()
    const { mic, user, onSubmit } = await voiceSetup({ transcribe: { status, body: { detail } } })
    await record(user, mic, 3)

    await user.click(screen.getByRole('button', { name: 'Enviar' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(detail)
    expect(screen.queryByRole('button', { name: 'Tentar de novo' })).not.toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('o transcritor fora do ar (502): "Tentar de novo" reenvia o mesmo áudio, sem gravar outra vez', async () => {
    const media = installMedia()
    let attempts = 0
    const { mic, user, onSubmit, server } = await voiceSetup({
      transcribe: () => {
        attempts += 1
        return attempts === 1
          ? { status: 502, body: { detail: 'Não consegui entender o áudio agora. Tenta de novo ou escreve pra mim?' } }
          : { body: heard }
      },
    })
    await record(user, mic, 3)
    await user.click(screen.getByRole('button', { name: 'Enviar' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Não consegui entender o áudio agora.')

    await user.click(screen.getByRole('button', { name: 'Tentar de novo' }))

    await waitFor(() => expect(onSubmit).toHaveBeenCalledExactlyOnceWith(heard.text, { via: 'voice' }))
    expect(transcriptionCalls(server)).toHaveLength(2)
    expect(media.getUserMedia).toHaveBeenCalledOnce()
  })

  it('sem internet, "Descartar o áudio" joga fora o que ficou na memória', async () => {
    installMedia()
    const { mic, user } = await voiceSetup()
    await record(user, mic, 3)
    vi.mocked(globalThis.fetch).mockRejectedValueOnce(new TypeError('Failed to fetch'))
    await user.click(screen.getByRole('button', { name: 'Enviar' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Não consegui me conectar agora.')

    await user.click(screen.getByRole('button', { name: 'Descartar o áudio' }))

    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Tentar de novo' })).not.toBeInTheDocument()
    const sent = vi.mocked(globalThis.fetch).mock.calls.filter(([url]) => String(url).startsWith('/api/voice'))
    expect(sent).toHaveLength(1)
  })

  it('"Corrigir" num balão por voz põe o texto de volta nesta caixa', async () => {
    installMedia()
    markIntroSeen()
    renderWithStore(
      <>
        <p>
          {heard.text}
          <VoiceMark text={heard.text} />
        </p>
        <PromptBox onSubmit={vi.fn()} />
      </>,
      voiceMe,
    )

    expect(screen.getByText('por voz')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: `Corrigir: ${heard.text}` }))

    expect(box()).toHaveValue(heard.text)
    expect(screen.getByText(voiceCopy.correct)).toBeInTheDocument()
  })
})

describe('contraste das cores da voz (WCAG AA)', () => {
  const channel = (value: string, shift: number) => ((Number.parseInt(value.slice(1), 16) >> shift) & 255) / 255
  const luminance = (value: string) => {
    const [r, g, b] = [16, 8, 0].map((shift) => {
      const s = channel(value, shift)
      return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
    })
    return 0.2126 * r + 0.7152 * g + 0.0722 * b
  }
  const ratio = (a: string, b: string) => {
    const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
    return (hi + 0.05) / (lo + 0.05)
  }

  it.each([
    ['microfone gravando: ícone branco no noite liso', '#FFFFFF', ['#0B1530']],
    ['"por voz" (mira-muted) no balão do dono (slate-100)', '#5B6B86', ['#F1F5F9']],
    ['"Corrigir" (blue-700) no balão do dono', '#1D4ED8', ['#F1F5F9']],
    ['avisos da voz (atencao-texto, 6,80:1) na caixa branca', '#8A4B00', ['#FFFFFF']],
    ['o tempo gravado (mira-muted) na caixa branca', '#5B6B86', ['#FFFFFF']],
  ])('%s', (_name, color, backgrounds) => {
    for (const background of backgrounds) expect(ratio(color, background)).toBeGreaterThanOrEqual(4.5)
  })
})
