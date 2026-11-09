import { describe, expect, it } from 'vitest'

// Contraste WCAG das cores que o app usa para texto e para sinais (docs/MIRA_PRODUCT.md, seção 2: contraste AA).
// Texto precisa de 4,5:1; texto grande, ícones e contornos de foco, de 3:1.

type Rgb = [number, number, number]

const hex = (value: string): Rgb => {
  const n = Number.parseInt(value.replace('#', ''), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

/** Cor com transparência por cima de um fundo (ex.: text-white/90, bg-mira-blue/10). */
const over = (color: string, alpha: number, background: string): string => {
  const [a, b] = [hex(color), hex(background)]
  const mixed = a.map((c, i) => Math.round(c * alpha + b[i] * (1 - alpha)))
  return `#${mixed.map((c) => c.toString(16).padStart(2, '0')).join('')}`
}

const luminance = (value: string) => {
  const [r, g, b] = hex(value).map((c) => {
    const s = c / 255
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

const ratio = (a: string, b: string) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

const WHITE = '#FFFFFF'
const MIRA_BG = '#F5F8FC'

describe('contraste das cores de texto e de sinal', () => {
  it.each([
    ['texto secundário (mira-muted) no branco', '#5B6B86', WHITE],
    ['texto secundário (mira-muted) no fundo do app', '#5B6B86', MIRA_BG],
    ['número branco no selo verde (emerald-700)', WHITE, '#047857'],
    ['"Mira", "Ligada", "Rotina salva" (emerald-700)', '#047857', WHITE],
    ['"Você" (amber-700)', '#B45309', WHITE],
    ['número do passo e "Seu plano" (blue-700 em azul/10)', '#1D4ED8', over('#2563EB', 0.1, WHITE)],
    ['hora no balão do WhatsApp (slate-600)', '#475569', '#D9FDD3'],
    ['telefone na barra do WhatsApp', WHITE, '#008069'],
    ['texto em degradê (.brand-text), azul', '#1D4ED8', WHITE],
    ['texto em degradê (.brand-text), verde-azulado', '#0F766E', WHITE],
    ['texto em degradê (.brand-text), verde', '#047857', WHITE],
    ['lâmina Mira: texto branco no azul', WHITE, '#1D4ED8'],
    ['lâmina Mira: texto branco no verde-azulado', WHITE, '#0F766E'],
    ['lâmina Mira: texto branco no verde', WHITE, '#047857'],
    ['lâmina Mira: corpo (branco/90) no verde-azulado', over(WHITE, 0.9, '#0F766E'), '#0F766E'],
    ['lâmina Mira: corpo (branco/90) no verde', over(WHITE, 0.9, '#047857'), '#047857'],
  ])('%s: 4,5:1 ou mais', (_name, text, background) => {
    expect(ratio(text, background)).toBeGreaterThanOrEqual(4.5)
  })

  it.each([
    ['ícones de fechar, apagar e sair (slate-500)', '#64748B', WHITE],
    ['chave ligada (emerald-600)', '#059669', WHITE],
    ['chave desligada (slate-500)', '#64748B', WHITE],
    ['contorno de foco (mira-blue)', '#2563EB', WHITE],
  ])('%s: 3:1 ou mais', (_name, color, background) => {
    expect(ratio(color, background)).toBeGreaterThanOrEqual(3)
  })

  it('as cores antigas eram fracas (por isso trocaram)', () => {
    expect(ratio('#94A3B8', WHITE)).toBeLessThan(3) // slate-400
    expect(ratio(WHITE, '#10B981')).toBeLessThan(3) // branco no mira-green
    expect(ratio(WHITE, '#14B8A6')).toBeLessThan(3) // branco no mira-teal
  })
})
