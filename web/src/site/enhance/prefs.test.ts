import { afterEach, describe, expect, it, vi } from 'vitest'
import { readContext, watchMotion } from './prefs'

type Listener = () => void

/** `matchMedia` de mentira: "reduzir movimento" ligável e a largura de celular. */
function fakeMedia(reduced: boolean, narrow = false) {
  const listeners = new Set<Listener>()
  const motion = {
    get matches() {
      return reduced
    },
    addEventListener: (_: string, listener: Listener) => listeners.add(listener),
    removeEventListener: (_: string, listener: Listener) => listeners.delete(listener),
  }
  const width = { matches: narrow, addEventListener: () => undefined, removeEventListener: () => undefined }
  const queries: string[] = []
  vi.stubGlobal('matchMedia', (query: string) => {
    queries.push(query)
    return query.includes('reduced-motion') ? motion : width
  })
  return {
    listeners,
    queries,
    set(value: boolean) {
      reduced = value
      for (const listener of listeners) listener()
    },
  }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('preferências do aparelho', () => {
  it('lê "reduzir movimento" e a força do aparelho', () => {
    fakeMedia(true)
    expect(readContext().motion).toBe('reduced')
    fakeMedia(false)
    expect(readContext()).toMatchObject({ motion: 'full', tier: 'high' })
    fakeMedia(false, true)
    expect(readContext().tier).toBe('mid')
    vi.stubGlobal('navigator', { hardwareConcurrency: 2, connection: { saveData: true } })
    expect(readContext()).toMatchObject({ tier: 'low', saveData: true })
  })

  it('a largura sai da media query (ler innerWidth forçaria o layout da página no começo)', () => {
    const media = fakeMedia(false, true)
    readContext()
    expect(media.queries).toContain('(max-width: 767.98px)')
  })

  it('sem matchMedia (navegador antigo ou build), movimento normal e nada quebra', () => {
    vi.stubGlobal('matchMedia', undefined)
    expect(readContext().motion).toBe('full')
    const stop = watchMotion(() => undefined)
    expect(() => stop()).not.toThrow()
  })

  it('avisa quando a pessoa troca a preferência com a página aberta, até parar de ouvir', () => {
    const media = fakeMedia(false)
    const seen: string[] = []
    const stop = watchMotion((ctx) => seen.push(ctx.motion))
    media.set(true)
    media.set(false)
    stop()
    media.set(true)
    expect(seen).toEqual(['reduced', 'full'])
    expect(media.listeners.size).toBe(0)
  })
})
