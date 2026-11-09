import { describe, expect, it } from 'vitest'
import { hasPlan } from './plans'

describe('hasPlan', () => {
  it('Grátis só libera o Grátis', () => {
    expect(hasPlan('free', 'free')).toBe(true)
    expect(hasPlan('free', 'pro')).toBe(false)
    expect(hasPlan('free', 'studio')).toBe(false)
  })

  it('Pro libera o Grátis e o Pro, mas não o Studio', () => {
    expect(hasPlan('pro', 'free')).toBe(true)
    expect(hasPlan('pro', 'pro')).toBe(true)
    expect(hasPlan('pro', 'studio')).toBe(false)
  })

  it('Studio inclui tudo do Pro', () => {
    expect(hasPlan('studio', 'free')).toBe(true)
    expect(hasPlan('studio', 'pro')).toBe(true)
    expect(hasPlan('studio', 'studio')).toBe(true)
  })

  it('sem conta vale como Grátis', () => {
    expect(hasPlan(undefined, 'free')).toBe(true)
    expect(hasPlan(null, 'pro')).toBe(false)
  })
})
