import axe from 'axe-core'
import { createElement } from 'react'
import { renderToString } from 'react-dom/server'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import type { EnhanceContext } from '../../enhance/types'
import { Tudo } from './Tudo'
import enhance from './notaClient'
import { NOTA_ALT } from './tiles'

// O interruptor Papel / Lida (spec v2, 2.4): só troca o estado (`data-nota`, `aria-pressed`, a frase do leitor de
// tela); o giro é do CSS.

const FULL: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }

let root: HTMLElement
let cleanup: (() => void) | null = null

const button = (face: 'papel' | 'lida') => root.querySelector(`[data-nota-pick="${face}"]`) as HTMLButtonElement
const alt = () => document.querySelector('[data-tile-alt="04"]') as HTMLElement
const pressed = () => [button('papel').getAttribute('aria-pressed'), button('lida').getAttribute('aria-pressed')]

beforeEach(() => {
  document.body.innerHTML = renderToString(createElement(Tudo))
  root = document.querySelector('[data-enhance="nota"]') as HTMLElement
  cleanup = enhance(root, FULL)
})

afterEach(() => {
  cleanup?.()
  cleanup = null
  document.body.innerHTML = ''
})

describe('realce nota', () => {
  it('"Lida" vira a nota: o azulejo passa a data-nota="lida", os botões trocam e a frase descreve a nota lida', () => {
    expect(root.dataset.nota).toBe('papel')
    button('lida').click()
    expect(root.dataset.nota).toBe('lida')
    expect(pressed()).toEqual(['false', 'true'])
    expect(alt().textContent).toBe(NOTA_ALT.lida)
    expect(alt().textContent).toMatch(/Hortifruti Bom Dia.*R\$ 486,90.*20 nov/)
  })

  it('"Papel" traz o papel de volta; apertar o que já está apertado não muda nada', () => {
    button('lida').click()
    button('papel').click()
    expect(root.dataset.nota).toBe('papel')
    expect(pressed()).toEqual(['true', 'false'])
    expect(alt().textContent).toBe(NOTA_ALT.papel)
    const before = alt().firstChild
    button('papel').click()
    expect(alt().firstChild).toBe(before)
  })

  it('desligar devolve o papel e solta os botões', () => {
    button('lida').click()
    cleanup?.()
    cleanup = null
    expect(root.dataset.nota).toBe('papel')
    expect(pressed()).toEqual(['true', 'false'])
    button('lida').click()
    expect(root.dataset.nota).toBe('papel')
  })

  it('sem os botões (HTML inesperado), não quebra', () => {
    const empty = document.createElement('div')
    expect(() => enhance(empty, FULL)()).not.toThrow()
  })

  it('com a nota em "Lida", sem violações do axe', async () => {
    button('lida').click()
    const results = await axe.run(document.body, {
      runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] },
      rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
    })
    expect(results.violations.map((v) => v.id)).toEqual([])
  })
})
