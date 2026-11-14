import { describe, expect, it } from 'vitest'

// Contraste WCAG das cores que o app usa para texto e para sinais (docs/MIRA_PRODUCT.md, seção 2: contraste AA). As
// cores são as da marca Luvela (brand/tokens/colors.json, nos tokens mira-* e luvela-* do tailwind.config.js).
// Texto precisa de 4,5:1; texto grande, ícones, gráficos e contornos de foco, de 3:1.

type Rgb = [number, number, number]

const hex = (value: string): Rgb => {
  const n = Number.parseInt(value.replace('#', ''), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

/** Cor com transparência por cima de um fundo (ex.: text-white/70, bg-mira-ink/[.06]). */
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
/** Fundo do app (mira-bg). */
const APP_BG = '#F5F8FC'
/** A tinta da marca (mira-ink). */
const NOITE = '#0B1530'
/** As superfícies escuras da marca (.brand-gradient, o cartão do Studio, a lâmina "Claro"). */
const ANIL_NOITE = '#14215A'
const LUAR = '#F6EDD8'
const MUTED = '#5B6B86'

describe('contraste das cores de texto e de sinal', () => {
  it.each([
    ['texto secundário (mira-muted) no branco', MUTED, WHITE],
    ['texto secundário (mira-muted) no fundo do app', MUTED, APP_BG],
    ['texto secundário (mira-muted) num realce noite/5 (4,87:1)', MUTED, over(NOITE, 0.05, WHITE)],
    ['texto secundário (mira-muted) num realce noite/7 (4,69:1)', MUTED, over(NOITE, 0.07, WHITE)],
    ['número branco no selo verde (emerald-700)', WHITE, '#047857'],
    ['"Luvela cuidando", "Ligada", "Rotina salva" (emerald-700)', '#047857', WHITE],
    ['"Precisa de você" (atencao-texto) no branco (6,80:1)', '#8A4B00', WHITE],
    ['número branco no selo de atenção (atencao-texto, 6,80:1)', WHITE, '#8A4B00'],
    ['aviso de atenção (atencao-texto) no fundo de atenção (6,04:1)', '#8A4B00', '#FBF1D6'],
    ['etiqueta "Confira" (atencao-texto) no ocre/20 por cima do fundo de atenção (4,86:1)', '#8A4B00', over('#A87A00', 0.2, '#FBF1D6')],
    ['rótulo apagado (mira-muted) numa linha a conferir, no fundo de atenção (4,79:1)', MUTED, '#FBF1D6'],
    ['link (azul-texto) dentro de um aviso de atenção', '#1D4ED8', '#FBF1D6'],
    ['iniciais brancas no avatar de exemplo verde (emerald-700, 5,48:1)', WHITE, '#047857'],
    ['tinta noite num realce noite/6: passo, "Seu plano", etiqueta da tela (15,96:1)', NOITE, over(NOITE, 0.06, WHITE)],
    ['tinta noite num realce noite/8 (o número do passo)', NOITE, over(NOITE, 0.08, WHITE)],
    ['palavra de destaque (.brand-text, noite) no branco', NOITE, WHITE],
    ['texto branco no anil-noite (.brand-gradient, Studio, 15,05:1)', WHITE, ANIL_NOITE],
    ['texto branco/70 no anil-noite (o /mês e as notas do Studio, ~8:1)', over(WHITE, 0.7, ANIL_NOITE), ANIL_NOITE],
    ['o "pronto" do escuro (escuro-sucesso) no anil-noite', '#4ADE9C', ANIL_NOITE],
    ['ícone branco no microfone gravando (noite)', WHITE, NOITE],
    ['hora no balão do WhatsApp (slate-600)', '#475569', '#D9FDD3'],
    ['telefone na barra do WhatsApp', WHITE, '#008069'],
    ['lâmina Luar: tinta noite no luar (15,48:1)', NOITE, LUAR],
    ['lâmina Luar: texto apagado no luar (5,67:1)', '#5E5D56', LUAR],
    ['lâmina Noite: luar no noite', LUAR, NOITE],
    ['lâmina Noite: texto apagado do escuro (escuro-apagado, 8,65:1)', '#AEB3C7', NOITE],
  ])('%s: 4,5:1 ou mais', (_name, text, background) => {
    expect(ratio(text, background)).toBeGreaterThanOrEqual(4.5)
  })

  it.each([
    ['ícones de fechar, apagar e sair (slate-500)', '#64748B', WHITE],
    ['chave ligada (emerald-600)', '#059669', WHITE],
    ['chave desligada (slate-500)', '#64748B', WHITE],
    ['passos feitos dos "Primeiros passos" (emerald-600, 3,77:1)', '#059669', WHITE],
    ['contorno de foco (azul-texto) no branco (6,70:1)', '#1D4ED8', WHITE],
    ['contorno de foco (azul-texto) no fundo do app (6,29:1)', '#1D4ED8', APP_BG],
    ['contorno de foco no escuro (escuro-link) no noite (9,22:1)', '#9DB8FF', NOITE],
    ['contorno de foco no escuro (escuro-link) no anil-noite (7,69:1)', '#9DB8FF', ANIL_NOITE],
    ['ponto e medidor de atenção (atencao-grafico) no branco (3,85:1)', '#A87A00', WHITE],
    ['ponto de atenção (atencao-grafico) no fundo do app', '#A87A00', APP_BG],
    ['contorno tracejado de atenção (atencao-grafico) no fundo de atenção (3,42:1)', '#A87A00', '#FBF1D6'],
    ['ícone do Financeiro no Cérebro (violet-700 no violet-50)', '#6D28D9', '#F5F3FF'],
    ['a luz acesa (urucum) no branco (4,29:1)', '#D9481C', WHITE],
    ['a luz acesa (urucum) no fundo do app (4,03:1)', '#D9481C', APP_BG],
  ])('%s: 3:1 ou mais', (_name, color, background) => {
    expect(ratio(color, background)).toBeGreaterThanOrEqual(3)
  })

  it('as cores antigas eram fracas (por isso trocaram)', () => {
    expect(ratio('#94A3B8', WHITE)).toBeLessThan(3) // slate-400
    expect(ratio(WHITE, '#10B981')).toBeLessThan(3) // branco no mira-green
    expect(ratio(WHITE, '#14B8A6')).toBeLessThan(3) // branco no teal do degradê antigo
    // O foco azul-texto some no escuro: por isso as superfícies escuras levam a classe `on-dark` (escuro-link).
    expect(ratio('#1D4ED8', NOITE)).toBeLessThan(3)
    expect(ratio('#1D4ED8', ANIL_NOITE)).toBeLessThan(3)
  })
})
