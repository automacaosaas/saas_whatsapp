import { render, screen } from '@testing-library/react'
import { siGmail, siGooglemaps, siInstagram, siWhatsapp } from 'simple-icons'
import { describe, expect, it } from 'vitest'
import { ConnectorIcon } from './ui'

describe('ConnectorIcon', () => {
  it.each([
    ['whatsapp', siWhatsapp, 'Logo do WhatsApp'],
    ['google_maps', siGooglemaps, 'Logo do Google Maps'],
    ['gmail', siGmail, 'Logo do Gmail'],
    ['instagram', siInstagram, 'Logo do Instagram'],
  ] as const)('%s: a marca oficial, sem nenhuma mudança, com nome para leitores de tela', (id, mark, name) => {
    render(<ConnectorIcon id={id} />)

    const logo = screen.getByRole('img', { name })
    // Desenho e cor exatamente como no simple-icons: nada redesenhado nem recolorido.
    expect(logo).toHaveAttribute('viewBox', '0 0 24 24')
    expect(logo).toHaveAttribute('fill', `#${mark.hex}`)
    expect(logo.querySelectorAll('path')).toHaveLength(1)
    expect(logo.querySelector('path')).toHaveAttribute('d', mark.path)
  })

  it('usa a cor da própria marca (o verde do WhatsApp), não uma cor da Luvela', () => {
    render(<ConnectorIcon id="whatsapp" />)
    expect(screen.getByRole('img', { name: 'Logo do WhatsApp' })).toHaveAttribute('fill', '#25D366')
  })

  it.each(['site', 'payments'] as const)('%s: ícone neutro, que não imita a marca de ninguém', (id) => {
    const { container } = render(<ConnectorIcon id={id} />)

    // Ao lado do nome da ferramenta, o ícone genérico só enfeita: fica fora da leitura de tela.
    expect(screen.queryByRole('img')).not.toBeInTheDocument()
    const icon = container.querySelector('svg')
    expect(icon).toHaveAttribute('aria-hidden', 'true')
    expect(icon).toHaveAttribute('fill', 'none')
    expect(icon).toHaveAttribute('stroke', 'currentColor')
  })

  it('o tamanho pequeno cabe nas listas, com a mesma marca', () => {
    const { container } = render(<ConnectorIcon id="google_maps" size="sm" />)

    expect(container.firstElementChild).toHaveClass('h-7', 'w-7')
    expect(screen.getByRole('img', { name: 'Logo do Google Maps' })).toHaveAttribute('width', '15')
  })
})
