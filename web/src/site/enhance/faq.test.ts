import { fireEvent } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import faq from './faq'
import type { EnhanceContext } from './types'

const CTX: EnhanceContext = { motion: 'full', tier: 'high', saveData: false }
const nextFrame = () => new Promise((resolve) => requestAnimationFrame(() => resolve(undefined)))

let root: HTMLElement
let cleanup: () => void = () => undefined

beforeEach(() => {
  document.body.innerHTML = `
    <section id="perguntas">
      <details name="faq" open><summary>É uma pessoa?</summary><p>Não.</p></details>
      <details name="faq"><summary id="sum-7">Tem aplicativo?</summary><div id="instalar">Tem.</div></details>
    </section>
    <footer><a id="link" href="#instalar">Instalar no celular</a><a id="outro" href="#perguntas">Perguntas</a></footer>`
  root = document.getElementById('perguntas') as HTMLElement
})

afterEach(() => {
  cleanup()
  window.location.hash = ''
})

const install = () => document.querySelectorAll('details')[1] as HTMLDetailsElement

describe('FAQ: link para uma pergunta abre a pergunta', () => {
  it('o clique no link do rodapé abre o details antes da rolagem e põe o foco no summary', async () => {
    cleanup = faq(root, CTX)
    expect(install().open).toBe(false)
    fireEvent.click(document.getElementById('link') as HTMLElement)
    expect(install().open).toBe(true)
    await nextFrame()
    expect(document.activeElement?.id).toBe('sum-7')
  })

  it('a página que abre com #instalar já mostra a resposta', async () => {
    window.location.hash = '#instalar'
    cleanup = faq(root, CTX)
    expect(install().open).toBe(true)
  })

  it('link para fora de uma pergunta, ou com tecla de abrir em outra aba, não mexe em nada', () => {
    cleanup = faq(root, CTX)
    fireEvent.click(document.getElementById('outro') as HTMLElement)
    fireEvent.click(document.getElementById('link') as HTMLElement, { ctrlKey: true })
    expect(install().open).toBe(false)
  })

  it('desligado, para de ouvir', () => {
    faq(root, CTX)()
    fireEvent.click(document.getElementById('link') as HTMLElement)
    expect(install().open).toBe(false)
  })
})
