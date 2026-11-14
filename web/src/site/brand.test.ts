import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { BRAND, COLORS, CONTRAST_PAIRS, EDGES, MOTION, NAV_OVER_HERO, PARTICLE_CLASSES, SHADOWS, SITE_MODE, TYPE, VITRINE_URL, brandFor, brandToken, fill, tokensOf } from './brand'
import type { Brand } from './brand'

// O Vitest não processa CSS (nem com ?raw): o arquivo é lido do disco.
// (O caminho é a partir de web/, a raiz do Vitest.)
const css = readFileSync('src/site/site.css', 'utf8')

// A marca do site (spec v2, seção 4): o nome com a gramática certa, os tokens, a tabela de contraste e as mesmas cores
// no CSS.

const MASCULINE: Brand = { ...BRAND, name: 'Liro', article: 'o', pronoun: 'ele' }

describe('fill: o nome dentro das frases', () => {
  it.each([
    ['{nome}', 'Luvela', 'Liro'],
    ['{NOME}', 'LUVELA', 'LIRO'],
    ['Converse com {a nome}.', 'Converse com a Luvela.', 'Converse com o Liro.'],
    ['{A nome} anota.', 'A Luvela anota.', 'O Liro anota.'],
    ['o rosto {da nome}', 'o rosto da Luvela', 'o rosto do Liro'],
    ['confia {na nome}', 'confia na Luvela', 'confia no Liro'],
    ['escreva {à nome}', 'escreva à Luvela', 'escreva ao Liro'],
    ['feito {pela nome}', 'feito pela Luvela', 'feito pelo Liro'],
    ['fale {com a nome}', 'fale com a Luvela', 'fale com o Liro'],
    ['{Ela} lembra; {ela} anota; o jeito {dela}', 'Ela lembra; ela anota; o jeito dela', 'Ele lembra; ele anota; o jeito dele'],
  ])('%s', (template, feminine, masculine) => {
    expect(fill(template)).toBe(feminine)
    expect(fill(template, MASCULINE)).toBe(masculine)
  })

  it('reclama de marcador desconhecido e deixa o texto sem marcador como está', () => {
    expect(() => fill('Oi, {a Nome}')).toThrow(/marcador desconhecido/)
    expect(brandToken('nomes')).toBeUndefined()
    expect(fill('A IA que aprende a sua empresa.')).toBe('A IA que aprende a sua empresa.')
    expect(tokensOf('{A nome} e {ela}')).toEqual(['A nome', 'ela'])
  })
})

describe('a marca e os dois builds', () => {
  it('o nome é Luvela, feminino', () => {
    expect(BRAND).toMatchObject({ name: 'Luvela', article: 'a', pronoun: 'ela', locale: 'pt-BR' })
    expect(fill(BRAND.description)).toBe(
      'A Luvela atende seus clientes, organiza a agenda, cobra no Pix e te avisa do que importa. Uma IA que pede o seu ok. Comece grátis.',
    )
  })

  it('sem a troca de texto do build, o modo é "app"', () => {
    expect(SITE_MODE).toBe('app')
  })

  it('a vitrine tem o endereço público e a descrição sem "Comece grátis."', () => {
    const vitrine = brandFor('vitrine')
    expect(vitrine.siteUrl).toBe(VITRINE_URL)
    expect(VITRINE_URL).toBe('https://luvela.com.br/')
    expect(fill(vitrine.description)).toBe('A Luvela atende seus clientes, organiza a agenda, cobra no Pix e te avisa do que importa. Uma IA que pede o seu ok.')
    expect(brandFor('app')).toBe(BRAND)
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

describe('cores (spec 4.1)', () => {
  it('os valores da marca', () => {
    expect(COLORS).toMatchObject({
      noite: '#0B1530',
      anilNoite: '#14215A',
      anil: '#1B2B6E',
      luar: '#F6EDD8',
      urucum: '#D9481C',
      chama: '#F5A23A',
      papel: '#F2F1EC',
      canvas: '#E8E7E1',
      canvasFundo: '#DEDDD6',
      apagado: '#5E5D56',
      escuroApagado: '#AEB3C7',
      azulTexto: '#1D4ED8',
      verdeTexto: '#047857',
    })
  })

  it.each(CONTRAST_PAIRS.map((pair) => [pair.use, pair] as const))('%s', (_use, pair) => {
    const measured = ratio(pair.fg, pair.bg)
    // O número da tabela da spec é o medido (a nota de papel é um degradê: vale o pior ponto, o pé).
    expect(measured).toBeGreaterThanOrEqual(pair.min)
    expect(Math.abs(measured - pair.ratio)).toBeLessThan(0.06)
  })

  it('a pílula da navegação sobre o herói é o papel a 94% por cima da noite', () => {
    const mix = hex(COLORS.papel).map((c, i) => Math.round(c * 0.94 + hex(COLORS.noite)[i] * 0.06))
    expect(mix).toEqual(hex(NAV_OVER_HERO))
  })

  it('o que a spec proíbe continua reprovado: chama no claro e o cinza #6B7079 no papel', () => {
    expect(ratio(COLORS.chama, COLORS.papel)).toBeLessThan(3)
    expect(ratio('#6B7079', COLORS.papel)).toBeLessThan(4.5)
  })

  it('o CSS traz as mesmas cores em variáveis (--noite, --escuro-apagado…)', () => {
    const kebab = (name: string) => name.replace(/[A-Z]/g, (l) => `-${l.toLowerCase()}`)
    const special: Record<string, string> = { branco: '#fff', bordaNoite: '', grafite: '#2a2d36' }
    for (const [name, value] of Object.entries(COLORS)) {
      if (name === 'bordaNoite') continue
      const expected = special[name] ?? value.toLowerCase()
      expect(css, name).toContain(`--${kebab(name)}: ${expected};`)
    }
    expect(css).toContain(`--borda-noite-cor: ${COLORS.bordaNoite.toLowerCase()};`)
  })
})

describe('sombras, bordas, movimento e texto', () => {
  it('as sombras e as bordas do CSS são as de brand.ts', () => {
    const flat = (value: string) => value.replace(/\s+/g, '').replace(/0\./g, '.').toLowerCase()
    const cssFlat = flat(css)
    for (const [name, value] of [
      ['--sombra-1', SHADOWS.s1],
      ['--sombra-2', SHADOWS.s2],
      ['--sombra-3', SHADOWS.s3],
      ['--sombra-noite', SHADOWS.noite],
      ['--borda-papel-1', EDGES.papel1],
      ['--borda-papel-2', EDGES.papel2],
      ['--borda-noite', EDGES.noite],
    ] as const) {
      expect(cssFlat, name).toContain(`${name}:${flat(value).replace(/\.30\)/g, '.3)')};`)
    }
  })

  it('as três curvas', () => {
    expect(MOTION.easeCss).toBe('cubic-bezier(.22,1,.36,1)')
    expect(MOTION.morphCss).toBe('cubic-bezier(.65,0,.35,1)')
    expect(MOTION.popCss).toBe('cubic-bezier(.2,1.35,.35,1)')
    expect(MOTION.decodeMs).toEqual({ label: 350, fact: 600, tell: 900 })
  })

  it('nenhum tamanho de texto abaixo de 12 px', () => {
    for (const style of Object.values(TYPE)) {
      for (const size of style.size) {
        const px = typeof size === 'number' ? size : Number(/clamp\((\d+)px/.exec(size)?.[1])
        expect(px).toBeGreaterThanOrEqual(12)
      }
    }
    // No CSS também: nenhum font-size em px menor que 12.
    const sizes = Array.from(css.matchAll(/font-size:\s*([\d.]+)px/g), (m) => Number(m[1]))
    expect(sizes.length).toBeGreaterThan(20)
    expect(Math.min(...sizes)).toBeGreaterThanOrEqual(12)
  })
})

describe('partículas', () => {
  it('luar 88%, apagado 12% e exatamente uma chama', () => {
    expect(PARTICLE_CLASSES.map((c) => c.id)).toEqual(['luar', 'apagado', 'chama'])
    expect(PARTICLE_CLASSES.reduce((sum, c) => sum + c.share, 0)).toBeCloseTo(1, 6)
    const chama = PARTICLE_CLASSES[2]
    expect(chama.count).toBe(1)
    expect(chama.color).toBe(COLORS.chama)
  })
})

// ---------- o nome antigo não volta ----------

const sources = import.meta.glob(['./**/*.{ts,tsx}', '!./**/*.test.{ts,tsx}'], { query: '?raw', import: 'default', eager: true }) as Record<string, string>

describe('o texto do site', () => {
  it('lê os arquivos do site', () => {
    expect(Object.keys(sources).length).toBeGreaterThan(40)
  })

  it('nenhum arquivo da fundação escreve o nome antigo', () => {
    // As pastas das seções têm dono próprio (e arquivos antigos à espera de serem reescritos): cada uma confere a sua.
    const typed = Object.entries(sources)
      .filter(([file]) => !/^\.\/sections\/(?!Nav|Hero)/.test(file))
      .filter(([, text]) => /\bMira\b/.test(text))
      .map(([file]) => file)
    expect(typed).toEqual([])
  })

  it('todo marcador de nome escrito no site existe', () => {
    const bad: string[] = []
    for (const [file, text] of Object.entries(sources)) {
      for (const key of tokensOf(text)) {
        const looksLikeName = /^[\p{L} ]{1,20}$/u.test(key) && /nome|NOME|^[Ee]la$|^[Dd]ela$|^[Ee]le$/.test(key)
        if (looksLikeName && brandToken(key) === undefined) bad.push(`${file}: {${key}}`)
      }
    }
    expect(bad).toEqual([])
  })
})
