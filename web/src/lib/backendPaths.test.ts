import { describe, expect, it } from 'vitest'
// O próprio arquivo do servidor, como texto: a lista dos dois lados precisa ser a mesma.
import webBuild from '../../../app/core/web_build.py?raw'
import { BACKEND_PREFIXES, navigateFallbackDenylist } from './backendPaths'

const blocked = (path: string) => navigateFallbackDenylist.some((rule) => rule.test(path))

describe('caminhos do backend no service worker', () => {
  it('são os mesmos de BACKEND_PREFIXES em app/core/web_build.py', () => {
    const tuple = webBuild.match(/^BACKEND_PREFIXES = \(([^)]*)\)/m)?.[1] ?? ''
    const server = [...tuple.matchAll(/"([^"]+)"/g)].map((m) => m[1])

    expect(server.length).toBeGreaterThan(0)
    expect([...BACKEND_PREFIXES].sort()).toEqual([...server].sort())
  })

  it.each(['/api', '/api/me', '/webhook/x', '/health', '/docs', '/docs/oauth2-redirect', '/redoc', '/openapi.json'])(
    '%s nunca vira a tela do app',
    (path) => {
      expect(blocked(path)).toBe(true)
    },
  )

  it.each(['/', '/cerebro', '/chat/novo', '/criar', '/apiario', '/documentos'])('%s continua sendo tela do app', (path) => {
    expect(blocked(path)).toBe(false)
  })
})
