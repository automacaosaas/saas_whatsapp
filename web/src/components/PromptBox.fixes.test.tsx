// A caixa de mensagem depois da revisão da Fase 1: a gravação para quando a caixa sai da vista (W1), o pedido pronto
// dos Primeiros passos entra sem apagar o que a pessoa escreveu (W7), o menu "+" devolve o foco e não perde o texto
// (W9) e a caixa compacta tem 44 px de altura para o dedo. O microfone e o servidor são de mentira.
import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import type { ReactElement } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { StoreProvider } from '../lib/store'
import { markIntroSeen, voiceCopy } from '../lib/voice'
import { mockApi } from '../test/api'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { FakeRecorder, installMedia, removeMedia } from '../test/media'
import { LocationProbe } from '../test/LocationProbe'
import { PromptBox } from './PromptBox'
import type { PromptFill } from './PromptBox'

const notices = { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } }
const voiceMe = makeMe({ voice: { enabled: true, maxSeconds: 60, provider: 'Deepgram' } })

function renderBox(ui: ReactElement, me = makeMe()) {
  const server = mockApi({ ...workspaceRoutes(me), 'GET /api/notices': notices })
  render(
    <StoreProvider>
      <MemoryRouter initialEntries={['/rotinas']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Routes>
          <Route path="*" element={ui} />
        </Routes>
        <LocationProbe />
      </MemoryRouter>
    </StoreProvider>,
  )
  return server
}

const box = () => screen.getByRole('textbox', { name: 'Mensagem para a Luvela' })

afterEach(() => {
  removeMedia()
  vi.unstubAllGlobals()
})

/** A caixa dentro de algo que aparece e some (como o painel da Luvela). */
function Toggled() {
  const [active, setActive] = useState(true)
  return (
    <>
      <PromptBox onSubmit={() => undefined} compact active={active} />
      <button type="button" onClick={() => setActive(false)}>
        Esconder
      </button>
    </>
  )
}

describe('a caixa saiu da vista no meio da gravação (W1)', () => {
  it('o microfone desliga na hora e nada é enviado', async () => {
    markIntroSeen()
    const media = installMedia()
    const server = renderBox(<Toggled />, voiceMe)
    await userEvent.click(await screen.findByRole('button', { name: 'Gravar áudio' }))
    await screen.findByText('Gravando')
    const root = document.querySelector('[data-composer]')
    expect(root).toHaveAttribute('data-capturing')

    await userEvent.click(screen.getByRole('button', { name: 'Esconder' }))

    expect(media.streams[0].tracks[0].stopped).toBe(true)
    expect(FakeRecorder.instances[0].stop).toHaveBeenCalled()
    expect(server.calls.filter((c) => c.path.startsWith('/api/voice'))).toHaveLength(0)
    expect(document.querySelector('[data-composer]')).not.toHaveAttribute('data-capturing')
    expect(screen.getAllByRole('status').map((s) => s.textContent).join(' | ')).toContain(voiceCopy.discarded)
  })
})

/** O Início: um botão de fora põe um pedido pronto na caixa (o "Escrever o pedido"). */
function WithFill({ text }: { text: string }) {
  const [fill, setFill] = useState<PromptFill | null>(null)
  return (
    <>
      <PromptBox onSubmit={() => undefined} fill={fill} />
      <button type="button" onClick={() => setFill((last) => ({ text, n: (last?.n ?? 0) + 1 }))}>
        Escrever o pedido
      </button>
    </>
  )
}

describe('o pedido pronto dos Primeiros passos (W7)', () => {
  const ask = 'Me lembre de pagar o contador todo dia 10'

  it('entra depois do que a pessoa já escreveu, sem apagar nada', async () => {
    renderBox(<WithFill text={ask} />)
    await userEvent.type(box(), 'Quanto eu faturei esse mês?')

    await userEvent.click(screen.getByRole('button', { name: 'Escrever o pedido' }))

    expect(box()).toHaveValue(`Quanto eu faturei esse mês? ${ask}`)
  })

  it('tocado de novo depois de apagar a caixa, volta (e não entra duas vezes)', async () => {
    renderBox(<WithFill text={ask} />)
    await userEvent.click(screen.getByRole('button', { name: 'Escrever o pedido' }))
    expect(box()).toHaveValue(ask)
    await userEvent.click(screen.getByRole('button', { name: 'Escrever o pedido' }))
    expect(box()).toHaveValue(ask)

    await userEvent.clear(box())
    await userEvent.click(screen.getByRole('button', { name: 'Escrever o pedido' }))

    expect(box()).toHaveValue(ask)
  })
})

describe('o menu "+" (W9)', () => {
  it('Esc fecha o menu e o foco volta para o "+"', async () => {
    renderBox(<PromptBox onSubmit={() => undefined} />)
    const add = screen.getByRole('button', { name: 'Adicionar' })
    await userEvent.click(add)
    screen.getByRole('button', { name: 'Pedir para ler meu site' }).focus()

    await userEvent.keyboard('{Escape}')

    expect(screen.queryByRole('button', { name: 'Pedir para ler meu site' })).not.toBeInTheDocument()
    expect(add).toHaveFocus()
    expect(add).toHaveAttribute('aria-expanded', 'false')
  })

  it('"Pedir para ler meu site" com algo já escrito põe o pedido numa linha nova, sem perder o texto', async () => {
    renderBox(<PromptBox onSubmit={() => undefined} />)
    await userEvent.type(box(), 'oi Luvela')

    await userEvent.click(screen.getByRole('button', { name: 'Adicionar' }))
    await userEvent.click(screen.getByRole('button', { name: 'Pedir para ler meu site' }))

    expect(box()).toHaveValue('oi Luvela\nLeia meu site: ')
    expect(box()).toHaveFocus()

    // De novo: o pedido já está lá, nada muda.
    await userEvent.click(screen.getByRole('button', { name: 'Adicionar' }))
    await userEvent.click(screen.getByRole('button', { name: 'Pedir para ler meu site' }))
    expect(box()).toHaveValue('oi Luvela\nLeia meu site: ')
  })

  it('com a caixa vazia, o pedido começa a frase', async () => {
    renderBox(<PromptBox onSubmit={() => undefined} />)

    await userEvent.click(screen.getByRole('button', { name: 'Adicionar' }))
    await userEvent.click(screen.getByRole('button', { name: 'Pedir para ler meu site' }))

    expect(box()).toHaveValue('Leia meu site: ')
  })

  it('"Conectar uma ferramenta" fecha o menu antes de ir para Conexões', async () => {
    renderBox(<PromptBox onSubmit={() => undefined} />)
    const add = screen.getByRole('button', { name: 'Adicionar' })

    await userEvent.click(add)
    await userEvent.click(screen.getByRole('button', { name: 'Conectar uma ferramenta' }))

    expect(screen.getByTestId('location')).toHaveTextContent('/conexoes')
    expect(add).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('button', { name: 'Conectar uma ferramenta' })).not.toBeInTheDocument()
  })
})

describe('tamanho para o dedo', () => {
  it('a caixa compacta tem pelo menos 44 px de altura (a de duas linhas já tem)', () => {
    renderBox(<PromptBox onSubmit={() => undefined} compact />)
    expect(box()).toHaveClass('min-h-11')
  })
})

describe('sem gravação, o Esc não é da caixa', () => {
  it('a caixa não diz que está gravando', async () => {
    renderBox(<PromptBox onSubmit={() => undefined} compact />)
    await act(async () => undefined)
    expect(document.querySelector('[data-composer]')).not.toHaveAttribute('data-capturing')
  })
})
