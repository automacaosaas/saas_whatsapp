// O microfone no painel da Luvela (W1), com a loja de verdade, o servidor e o microfone de mentira: fechar o painel (que
// só some, sem desmontar) desliga o microfone na hora e não manda nada; o Esc no meio da gravação cancela a gravação e
// deixa o painel aberto (o Esc seguinte fecha).
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { StoreProvider } from '../lib/store'
import { markIntroSeen } from '../lib/voice'
import { mockApi } from '../test/api'
import { makeMe, workspaceRoutes } from '../test/fixtures'
import { FakeRecorder, installMedia, removeMedia } from '../test/media'
import { AssistantPanel } from './AssistantPanel'

const voiceMe = makeMe({ voice: { enabled: true, maxSeconds: 60, provider: 'Deepgram' } })

function Harness() {
  const [open, setOpen] = useState(true)
  return (
    <AssistantPanel
      id="painel"
      open={open}
      openId={1}
      context={{ screen: 'rotinas' }}
      onClose={() => setOpen(false)}
      onActivity={() => undefined}
      onOpenNotices={() => undefined}
    />
  )
}

function renderPanel() {
  const server = mockApi({
    ...workspaceRoutes(voiceMe),
    'GET /api/notices': { body: { brief: 'Tudo certo por aqui!', checkedAt: new Date().toISOString(), notices: [] } },
  })
  render(
    <StoreProvider>
      <MemoryRouter initialEntries={['/rotinas']} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Harness />
      </MemoryRouter>
    </StoreProvider>,
  )
  return server
}

const panel = () => screen.queryByRole('complementary', { name: 'Luvela' })

async function startRecording() {
  const media = installMedia()
  const server = renderPanel()
  await userEvent.click(await within(panel()!).findByRole('button', { name: 'Gravar áudio' }))
  await within(panel()!).findByText('Gravando')
  return { media, server }
}

beforeEach(() => {
  localStorage.clear()
  markIntroSeen()
})

afterEach(() => {
  removeMedia()
  vi.unstubAllGlobals()
})

describe('o microfone no painel (W1)', () => {
  it('fechar o painel no meio da gravação desliga o microfone e não manda nada', async () => {
    const { media, server } = await startRecording()

    await userEvent.click(within(panel()!).getByRole('button', { name: 'Fechar' }))

    await waitFor(() => expect(panel()).not.toBeInTheDocument())
    expect(media.streams[0].tracks[0].stopped).toBe(true)
    expect(FakeRecorder.instances[0].stop).toHaveBeenCalled()
    expect(server.calls.filter((c) => c.path.startsWith('/api/voice'))).toHaveLength(0)
  })

  it('o Esc no meio da gravação cancela a gravação e o painel continua aberto; o Esc seguinte fecha', async () => {
    const { media } = await startRecording()
    within(panel()!).getByRole('button', { name: 'Cancelar' }).focus()

    await userEvent.keyboard('{Escape}')

    expect(media.streams[0].tracks[0].stopped).toBe(true)
    expect(panel()).toBeInTheDocument()
    expect(within(panel()!).getByRole('textbox', { name: 'Mensagem para a Luvela' })).toBeInTheDocument()

    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(panel()).not.toBeInTheDocument())
  })
})
