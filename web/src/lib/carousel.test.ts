import { describe, expect, it } from 'vitest'
import { fileSlug } from './carousel'

describe('fileSlug', () => {
  it('tira acentos, símbolos e espaços do nome do arquivo', () => {
    expect(fileSlug('Promoção de Verão: 30% OFF!')).toBe('promocao-de-verao-30-off')
  })

  it('corta nomes longos sem deixar hífen no fim e tem um nome padrão', () => {
    expect(fileSlug('a'.repeat(47) + ' bcd')).toBe('a'.repeat(47))
    expect(fileSlug('✨✨')).toBe('carrossel')
  })
})
