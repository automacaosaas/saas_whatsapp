import { describe, expect, it } from 'vitest'
import { BRAND, COLORS, PARTICLE_CLASSES, brandToken, fill, tokensOf } from './brand'
import type { Brand } from './brand'

// A marca do site (docs/MIRA_SITE.md, seção 2): o nome com a gramática certa, os tokens com contraste AA e a regra de
// que nenhum arquivo do site digita o nome.

const MASCULINE: Brand = { ...BRAND, name: 'Liro', article: 'o', pronoun: 'ele' }

describe('fill: o nome dentro das frases', () => {
  it.each([
    ['{nome}', 'Mira', 'Liro'],
    ['{NOME}', 'MIRA', 'LIRO'],
    ['Converse com {a nome}.', 'Converse com a Mira.', 'Converse com o Liro.'],
    ['{A nome} anota.', 'A Mira anota.', 'O Liro anota.'],
    ['o robô {da nome}', 'o robô da Mira', 'o robô do Liro'],
    ['{Da nome} para você', 'Da Mira para você', 'Do Liro para você'],
    ['confia {na nome}', 'confia na Mira', 'confia no Liro'],
    ['30 pedidos {à nome} por mês', '30 pedidos à Mira por mês', '30 pedidos ao Liro por mês'],
    ['feito {pela nome}', 'feito pela Mira', 'feito pelo Liro'],
    ['fale {com a nome}', 'fale com a Mira', 'fale com o Liro'],
    ['{Ela} lembra; {ela} anota; o jeito {dela}', 'Ela lembra; ela anota; o jeito dela', 'Ele lembra; ele anota; o jeito dele'],
  ])('%s', (template, feminine, masculine) => {
    expect(fill(template)).toBe(feminine)
    expect(fill(template, MASCULINE)).toBe(masculine)
  })

  it('reclama de marcador desconhecido', () => {
    expect(() => fill('Oi, {a Nome}')).toThrow(/marcador desconhecido/)
    expect(() => fill('{empresa}')).toThrow()
    expect(brandToken('nomes')).toBeUndefined()
  })

  it('deixa o texto sem marcador como está', () => {
    expect(fill('A IA que aprende a sua empresa.')).toBe('A IA que aprende a sua empresa.')
    expect(tokensOf('{A nome} e {ela}')).toEqual(['A nome', 'ela'])
  })

  it('a descrição da página só usa marcadores conhecidos', () => {
    expect(fill(BRAND.description)).toContain('a Mira anota')
    expect(fill(BRAND.tagline)).toBe('A IA que aprende a sua empresa.')
  })
})

// ---------- contraste (WCAG 2.x) ----------

const hex = (value: string) => {
  const n = Number.parseInt(value.replace('#', ''), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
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

describe('contraste dos tokens do site', () => {
  // Texto: 4,5:1. Contorno de campo, foco, ícone e texto grande: 3:1.
  it.each([
    ['tinta no fundo', COLORS.ink, COLORS.canvas, 4.5],
    ['texto no fundo', COLORS.text, COLORS.canvas, 4.5],
    ['secundário no fundo', COLORS.muted, COLORS.canvas, 4.5],
    ['secundário no rodapé', COLORS.muted, COLORS.canvasDeep, 4.5],
    ['secundário no papel', COLORS.muted, COLORS.paper, 4.5],
    ['link no fundo', COLORS.blueText, COLORS.canvas, 4.5],
    ['verde de texto no fundo', COLORS.greenText, COLORS.canvas, 4.5],
    ['destaque de texto no fundo', COLORS.accentText, COLORS.canvas, 4.5],
    ['branco no botão tinta', COLORS.white, COLORS.ink, 4.5],
    ['contorno forte no fundo', COLORS.lineStrong, COLORS.canvas, 3],
    ['contorno forte no papel', COLORS.lineStrong, COLORS.paper, 3],
    ['foco no fundo', COLORS.blueText, COLORS.canvas, 3],
    ['destaque (gráfico) no fundo', COLORS.accent, COLORS.canvas, 3],
  ])('%s', (_name, fg, bg, min) => {
    expect(ratio(fg, bg)).toBeGreaterThanOrEqual(min)
  })
})

describe('partículas', () => {
  it('as classes de cor somam 100%', () => {
    expect(PARTICLE_CLASSES.reduce((sum, c) => sum + c.share, 0)).toBeCloseTo(1, 6)
  })
})

// ---------- o nome só mora em brand.ts ----------

const sources = import.meta.glob(['./**/*.{ts,tsx}', '!./**/*.test.{ts,tsx}', '!./brand.ts'], {
  query: '?raw',
  import: 'default',
  eager: true,
}) as Record<string, string>

describe('o texto do site', () => {
  it('lê os arquivos do site', () => {
    expect(Object.keys(sources).length).toBeGreaterThan(10)
  })

  it('nenhum arquivo do site digita o nome (tudo passa por BRAND e fill)', () => {
    const typed = Object.entries(sources)
      .filter(([, text]) => /\bMira\b/.test(text))
      .map(([file]) => file)
    expect(typed).toEqual([])
  })

  it('todo marcador de nome escrito no site existe', () => {
    const bad: string[] = []
    for (const [file, text] of Object.entries(sources)) {
      for (const key of tokensOf(text)) {
        // Só o que parece marcador ("{a nome}", "{Ela}"), não as chaves de código do JSX ("{fill(x)}").
        const looksLikeName = /^[\p{L} ]{1,20}$/u.test(key) && /nome|NOME|^[Ee]la$|^[Dd]ela$|^[Ee]le$/.test(key)
        if (looksLikeName && brandToken(key) === undefined) bad.push(`${file}: {${key}}`)
      }
    }
    expect(bad).toEqual([])
  })
})
