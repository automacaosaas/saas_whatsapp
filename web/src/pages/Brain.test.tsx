import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../lib/api'
import type { BrainFact, BrainLayer, Connector, Me } from '../lib/types'
import { makeMe } from '../test/fixtures'
import { renderAt } from '../test/utils'
import { Brain } from './Brain'

const state = vi.hoisted(() => ({
  me: null as Me | null,
  brain: [] as BrainLayer[],
  connectors: [] as Connector[],
  readSite: vi.fn(),
  readingSite: false,
  reloadWorkspace: vi.fn(),
  teachFact: vi.fn(),
  correctFact: vi.fn(),
  forgetFact: vi.fn(),
}))

vi.mock('../lib/store', () => ({ useStore: () => state }))

// Meio-dia em UTC: "3 nov" em qualquer fuso do Brasil. O ano é o de agora, então a data aparece sem o ano.
const NOV_3 = `${new Date().getFullYear()}-11-03T15:00:00+00:00`

const fact = (id: string, text: string, source: string): BrainFact => ({ id, text, source, createdAt: NOV_3 })

function layer(id: BrainLayer['id'], title: string, items: BrainFact[]): BrainLayer {
  return { id, title, description: `Sobre ${title}`, facts: items.map((i) => i.text), items }
}

function makeBrain(): BrainLayer[] {
  return [
    layer('identity', 'Identidade', [fact('11', 'Atende até 18h', 'site')]),
    layer('channels', 'Canais', [fact('12', 'WhatsApp Business conectado', 'connector:whatsapp')]),
    layer('customers', 'Clientes', []),
    layer('finance', 'Financeiro', [fact('14', 'Aceitamos Pix', 'owner')]),
    layer('routines', 'Rotinas', [fact('15', 'Cobrança mensal no dia 5 — Todo dia 5, às 9h', 'agent')]),
  ]
}

const whatsapp: Connector = {
  id: 'whatsapp',
  name: 'WhatsApp Business',
  description: '',
  feeds: 'Canais e Clientes',
  connected: true,
  permission: 'approve',
  proOnly: true,
  comingSoon: false,
}

beforeEach(() => {
  state.me = makeMe()
  state.brain = makeBrain()
  state.connectors = [whatsapp]
  state.readSite = vi.fn()
  state.teachFact = vi.fn().mockResolvedValue(undefined)
  state.correctFact = vi.fn().mockResolvedValue(undefined)
  state.forgetFact = vi.fn().mockResolvedValue(undefined)
})

const openFact = async (text: string) => {
  await userEvent.click(screen.getByRole('button', { name: text }))
  return screen.findByRole('dialog')
}

describe('Cérebro', () => {
  it('no limite de leituras do dia (429), mostra o aviso do servidor em tom calmo', async () => {
    state.brain = []
    const limit = 'Já li muitos sites hoje. Amanhã eu leio de novo.'
    state.readSite.mockRejectedValueOnce(new ApiError(429, limit))
    renderAt(<Brain />, '/cerebro')

    await userEvent.type(screen.getByRole('textbox', { name: 'Link do site' }), 'sorriso.com.br{Enter}')

    const alert = await screen.findByRole('alert')
    expect(alert.textContent).toBe(limit)
    expect(alert.className).toContain('bg-luvela-atencao-fundo')
  })

  it('o campo do link usa 16 px (sem zoom no iPhone) e o botão tem 44 px', () => {
    renderAt(<Brain />, '/cerebro')

    expect(screen.getByRole('textbox', { name: 'Link do site' })).toHaveClass('text-[16px]', 'min-h-11')
    expect(screen.getByRole('button', { name: 'Ler e aprender' })).toHaveClass('min-h-11')
  })

  it('as etiquetas continuam iguais, mas cada uma é um botão de 44 px que abre os detalhes', () => {
    renderAt(<Brain />, '/cerebro')

    const tag = screen.getByRole('button', { name: 'Atende até 18h' })
    expect(tag).toHaveClass('min-h-11')
    expect(tag).toHaveAttribute('aria-haspopup', 'dialog')
    // Nada de origem ou data em cada etiqueta: os detalhes ficam só na folha.
    expect(screen.queryByText(/Do seu site/)).not.toBeInTheDocument()
  })
})

describe('Cérebro: de onde veio cada informação', () => {
  it('a folha mostra a informação, de onde eu aprendi e quando', async () => {
    renderAt(<Brain />, '/cerebro')

    const sheet = await openFact('Atende até 18h')

    expect(sheet).toHaveAccessibleName('Informação de Identidade')
    expect(within(sheet).getByText('Atende até 18h')).toBeInTheDocument()
    expect(within(sheet).getByText('Do seu site · 3 nov')).toBeInTheDocument()
    expect(within(sheet).getByRole('button', { name: 'Corrigir' })).toHaveClass('min-h-11')
    expect(within(sheet).getByRole('button', { name: 'Apagar' })).toHaveClass('min-h-11')
  })

  it.each([
    ['WhatsApp Business conectado', 'Da conexão WhatsApp Business · 3 nov'],
    ['Aceitamos Pix', 'Você me contou · 3 nov'],
  ])('"%s" mostra a origem "%s"', async (text, from) => {
    renderAt(<Brain />, '/cerebro')

    const sheet = await openFact(text)

    expect(within(sheet).getByText(from)).toBeInTheDocument()
  })

  it('o que veio de uma rotina muda na tela Rotinas, não aqui', async () => {
    renderAt(<Brain />, '/cerebro')

    const sheet = await openFact('Cobrança mensal no dia 5 — Todo dia 5, às 9h')

    expect(within(sheet).getByText('De uma rotina que você aprovou · 3 nov')).toBeInTheDocument()
    expect(within(sheet).getByRole('link', { name: 'Ver em Rotinas' })).toHaveAttribute('href', '/rotinas')
    expect(within(sheet).queryByRole('button', { name: 'Corrigir' })).not.toBeInTheDocument()
    expect(within(sheet).queryByRole('button', { name: 'Apagar' })).not.toBeInTheDocument()
  })
})

describe('Cérebro: corrigir', () => {
  it('corrige ali mesmo, salva e diz que corrigiu', async () => {
    renderAt(<Brain />, '/cerebro')
    const sheet = await openFact('Atende até 18h')

    await userEvent.click(within(sheet).getByRole('button', { name: 'Corrigir' }))
    const box = within(sheet).getByRole('textbox', { name: 'Corrigir a informação' })
    expect(box).toHaveValue('Atende até 18h')
    expect(box).toHaveFocus()
    expect(box).toHaveClass('text-[16px]')
    await userEvent.clear(box)
    await userEvent.type(box, 'Atende até 19h')
    await userEvent.click(within(sheet).getByRole('button', { name: 'Salvar' }))

    expect(state.correctFact).toHaveBeenCalledWith('11', 'Atende até 19h')
    expect(await within(sheet).findByText('Pronto, corrigi. A versão antiga fica no histórico.')).toBeInTheDocument()
    expect(within(sheet).getByRole('button', { name: 'Corrigir' })).toHaveFocus()
  })

  it('Enter salva, e o mesmo texto nem vai para o servidor', async () => {
    renderAt(<Brain />, '/cerebro')
    const sheet = await openFact('Atende até 18h')

    await userEvent.click(within(sheet).getByRole('button', { name: 'Corrigir' }))
    await userEvent.type(within(sheet).getByRole('textbox', { name: 'Corrigir a informação' }), ' {Enter}')

    expect(within(sheet).getByRole('button', { name: 'Corrigir' })).toBeInTheDocument()
    expect(state.correctFact).not.toHaveBeenCalled()
  })

  it('se eu já sei o texto novo, avisa com calma e deixa você ajustar', async () => {
    state.correctFact.mockRejectedValueOnce(new ApiError(409, 'Eu já sei disso: essa informação já está no Cérebro.'))
    renderAt(<Brain />, '/cerebro')
    const sheet = await openFact('Atende até 18h')

    await userEvent.click(within(sheet).getByRole('button', { name: 'Corrigir' }))
    const box = within(sheet).getByRole('textbox', { name: 'Corrigir a informação' })
    await userEvent.type(box, ' e sábado{Enter}')

    const alert = await within(sheet).findByRole('alert')
    expect(alert).toHaveTextContent('Eu já sei disso')
    expect(alert.className).toContain('bg-luvela-atencao-fundo')
    expect(box).toHaveValue('Atende até 18h e sábado')
    await waitFor(() => expect(box).toHaveFocus())
  })
})

describe('Cérebro: apagar', () => {
  it('pede confirmação num passo só, apaga e devolve o foco para a camada', async () => {
    renderAt(<Brain />, '/cerebro')
    const sheet = await openFact('Atende até 18h')

    await userEvent.click(within(sheet).getByRole('button', { name: 'Apagar' }))
    const ask = within(sheet).getByRole('group', { name: 'Apagar esta informação?' })
    // Apagar é de verdade (decisão D5): a frase diz de onde mais a informação sai.
    expect(within(ask).getByText(/sai de vez do Cérebro e também das conversas, recibos e avisos/)).toBeInTheDocument()
    expect(within(ask).getByRole('button', { name: 'Cancelar' })).toHaveFocus()
    await userEvent.click(within(ask).getByRole('button', { name: 'Apagar' }))

    expect(state.forgetFact).toHaveBeenCalledWith('11')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.getByRole('button', { name: 'Ensinar algo sobre Identidade' })).toHaveFocus()
    expect(screen.getByText('Apaguei essa informação.')).toHaveAttribute('role', 'status')
  })

  it('cancelar não apaga nada', async () => {
    renderAt(<Brain />, '/cerebro')
    const sheet = await openFact('Atende até 18h')

    await userEvent.click(within(sheet).getByRole('button', { name: 'Apagar' }))
    await userEvent.click(within(sheet).getByRole('button', { name: 'Cancelar' }))

    expect(state.forgetFact).not.toHaveBeenCalled()
    expect(within(sheet).getByRole('button', { name: 'Corrigir' })).toHaveFocus()
  })

  it('se apagar falhar, a informação fica e o erro aparece', async () => {
    state.forgetFact.mockRejectedValueOnce(new ApiError(404, 'Não achei essa informação no Cérebro.'))
    renderAt(<Brain />, '/cerebro')
    const sheet = await openFact('Atende até 18h')

    await userEvent.click(within(sheet).getByRole('button', { name: 'Apagar' }))
    const ask = within(sheet).getByRole('group', { name: 'Apagar esta informação?' })
    await userEvent.click(within(ask).getByRole('button', { name: 'Apagar' }))

    expect(await within(sheet).findByRole('alert')).toHaveTextContent('Não achei essa informação no Cérebro.')
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    expect(within(ask).getByRole('button', { name: 'Cancelar' })).toHaveFocus()
  })
})

describe('Cérebro: ensinar a Luvela', () => {
  it('cada camada do que eu sei tem "Ensinar", menos Rotinas', () => {
    renderAt(<Brain />, '/cerebro')

    for (const title of ['Identidade', 'Canais', 'Clientes', 'Financeiro']) {
      expect(screen.getByRole('button', { name: `Ensinar algo sobre ${title}` })).toHaveClass('min-h-11')
    }
    expect(screen.queryByRole('button', { name: 'Ensinar algo sobre Rotinas' })).not.toBeInTheDocument()
  })

  it('camada vazia diz que está vazia sem prometer que o chat ensina', () => {
    state.brain = makeBrain().map((l) => ({ ...l, facts: [], items: [] }))
    renderAt(<Brain />, '/cerebro')

    expect(screen.getAllByText('Ainda vazio.')).toHaveLength(4)
    expect(screen.getByText('Ainda vazio. As rotinas que você aprovar no chat aparecem aqui.')).toBeInTheDocument()
    expect(screen.queryByText(/converse comigo/)).not.toBeInTheDocument()
  })

  it('guarda o que você me conta e deixa a folha aberta para a próxima', async () => {
    renderAt(<Brain />, '/cerebro')

    await userEvent.click(screen.getByRole('button', { name: 'Ensinar algo sobre Clientes' }))
    const sheet = await screen.findByRole('dialog', { name: 'Ensinar a Luvela' })
    expect(within(sheet).getByText('Clientes')).toBeInTheDocument()
    const box = within(sheet).getByRole('textbox', { name: 'O que eu devo saber sobre seus clientes?' })
    await waitFor(() => expect(box).toHaveFocus())
    expect(box).toHaveAccessibleDescription(/Fica só entre nós: não uso isso nas respostas para clientes nem nos carrosséis/)
    expect(within(sheet).getByRole('button', { name: 'Guardar' })).toBeDisabled()

    await userEvent.type(box, 'A maioria chega por indicação{Enter}')

    expect(state.teachFact).toHaveBeenCalledWith('customers', 'A maioria chega por indicação')
    expect(await within(sheet).findByText('Aprendi! Pode me contar mais, se quiser.')).toBeInTheDocument()
    expect(box).toHaveValue('')
    expect(box).toHaveFocus()
    expect(screen.getByRole('dialog', { name: 'Ensinar a Luvela' })).toBeInTheDocument()
  })

  it('o que eu já sei aparece em tom calmo, e o texto fica para você ajustar', async () => {
    state.teachFact.mockRejectedValueOnce(new ApiError(409, 'Eu já sei disso: essa informação já está no Cérebro.'))
    renderAt(<Brain />, '/cerebro')

    await userEvent.click(screen.getByRole('button', { name: 'Ensinar algo sobre Financeiro' }))
    const sheet = await screen.findByRole('dialog', { name: 'Ensinar a Luvela' })
    const box = within(sheet).getByRole('textbox', { name: 'O que eu devo saber sobre preços e pagamentos?' })
    await userEvent.type(box, 'aceitamos pix')
    await userEvent.click(within(sheet).getByRole('button', { name: 'Guardar' }))

    const alert = await within(sheet).findByRole('alert')
    expect(alert).toHaveTextContent('Eu já sei disso')
    expect(alert.className).toContain('bg-luvela-atencao-fundo')
    expect(box).toHaveValue('aceitamos pix')
    expect(within(sheet).queryByText(/Aprendi!/)).not.toBeInTheDocument()
  })

  it('o campo tem 16 px, mostra quanto falta e não passa de 500 caracteres', async () => {
    renderAt(<Brain />, '/cerebro')

    await userEvent.click(screen.getByRole('button', { name: 'Ensinar algo sobre Identidade' }))
    const sheet = await screen.findByRole('dialog', { name: 'Ensinar a Luvela' })
    const box = within(sheet).getByRole('textbox', { name: 'O que eu devo saber sobre a empresa?' })

    expect(box).toHaveClass('text-[16px]')
    expect(box).toHaveAttribute('maxLength', '500')
    expect(within(sheet).getByText('0/500')).toBeInTheDocument()
    await userEvent.type(box, 'Oi')
    expect(within(sheet).getByText('2/500')).toBeInTheDocument()
  })

  it('servidor sem os detalhes de cada fato: as etiquetas só mostram o texto', () => {
    state.brain = makeBrain().map((l) => ({ id: l.id, title: l.title, description: l.description, facts: l.facts }))
    renderAt(<Brain />, '/cerebro')

    expect(screen.getByText('Atende até 18h')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Atende até 18h' })).not.toBeInTheDocument()
  })
})
