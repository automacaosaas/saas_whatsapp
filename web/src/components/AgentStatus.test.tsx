import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { AgentStatus } from './AgentStatus'

describe('AgentStatus', () => {
  it('mostra o selo "De olho" sem data quando não há verificação', () => {
    render(<AgentStatus />)

    expect(screen.getByText('De olho')).toBeInTheDocument()
    expect(screen.queryByText(/verifiquei/)).not.toBeInTheDocument()
  })

  it('diz "verifiquei agora" logo depois da verificação', () => {
    render(<AgentStatus lastCheck={new Date()} />)

    expect(screen.getByText(/verifiquei agora/)).toBeInTheDocument()
  })

  it('diz há quanto tempo verificou', () => {
    render(<AgentStatus lastCheck={new Date(Date.now() - 2 * 60_000 - 5_000)} />)

    expect(screen.getByText(/verifiquei há 2 min/)).toBeInTheDocument()
  })

  it('mostra quantos avisos estão abertos', () => {
    const { rerender } = render(<AgentStatus count={3} />)
    expect(screen.getByText('3').textContent).toBe('3 avisos')

    rerender(<AgentStatus count={1} />)
    expect(screen.getByText('1').textContent).toBe('1 aviso')
  })

  it('esconde o número quando não há avisos', () => {
    render(<AgentStatus count={0} />)

    expect(screen.queryByText(/aviso/)).not.toBeInTheDocument()
  })

  it('sem quem abra os avisos, é só o selo (não parece um botão)', () => {
    render(<AgentStatus count={2} />)

    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })

  it('com quem abra os avisos, vira um botão que diz quantos e o que faz', async () => {
    const onOpen = vi.fn()
    const { rerender } = render(<AgentStatus count={2} lastCheck={new Date()} onOpen={onOpen} />)

    const pill = screen.getByRole('button', { name: 'De olho, verifiquei agora, 2 avisos. Ver avisos' })
    await userEvent.click(pill)
    expect(onOpen).toHaveBeenCalledOnce()
    // A área de toque passa de 44 px sem mudar o desenho (o ::before invisível).
    expect(pill.className).toContain("before:-inset-y-2.5")

    rerender(<AgentStatus count={0} onOpen={onOpen} />)
    expect(screen.getByRole('button', { name: 'De olho, nenhum aviso agora. Ver avisos' })).toBeInTheDocument()
  })

  it('o nome do botão é o texto à vista, na mesma ordem (sem aria-label por cima)', () => {
    render(<AgentStatus count={1} lastCheck={new Date()} onOpen={() => undefined} />)

    const pill = screen.getByRole('button')
    // WCAG 2.5.3: o nome começa pelo que a pessoa vê ("De olho"), e o número vem separado da palavra.
    expect(pill).not.toHaveAttribute('aria-label')
    expect(pill).toHaveAccessibleName('De olho, verifiquei agora, 1 aviso. Ver avisos')
    expect(pill).toHaveTextContent('De olho, · verifiquei agora, 1 aviso. Ver avisos')
  })
})
