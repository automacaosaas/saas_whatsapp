import { afterEach, describe, expect, it, vi } from 'vitest'
// As rotas do app, como texto: toda tela que abre no app precisa estar na lista fechada (e o contrário).
import appSource from '../App.tsx?raw'
// A lista do servidor, como texto: os dois lados precisam ser a mesma lista.
import serverScreens from '../../../app/services/business/screens.py?raw'
import { mockApi } from '../test/api'
import { api } from './api'
import { nav } from './nav'
import { SCREENS, isScreen, screenEntities, screenFromPath, screenNames, screenPlaces } from './screens'
import type { MiraContext, Screen } from './screens'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('a lista fechada de telas', () => {
  it('são as nove telas do app, nessa ordem', () => {
    expect(SCREENS).toEqual(['inicio', 'chat', 'conversas', 'criar', 'rotinas', 'cerebro', 'conexoes', 'planos', 'privacidade'])
  })

  it('cada rota que abre uma tela do app tem a sua tela na lista, e cada tela da lista tem rota', () => {
    const routes = [...appSource.matchAll(/<Route\s+(?:index|path="([^"]*)")\s+element=\{<(\w+)/g)]
      // Endereços antigos só redirecionam, e "*" é o que não existe.
      .filter(([, , element]) => element !== 'Navigate')
      .map(([, path = '']) => path)
      .filter((path) => path !== '*')
    const screens = routes.map((path) => screenFromPath(`/${path.replace(/:\w+/g, 'x')}`))

    expect(routes.length).toBe(SCREENS.length)
    expect(screens).not.toContain(null)
    expect(new Set(screens)).toEqual(new Set(SCREENS))
  })

  it.each([...SCREENS])('"%s" é uma tela', (screen) => {
    expect(isScreen(screen)).toBe(true)
  })

  it.each(['', 'Conexoes', 'conexões', 'historico', 'conectores', 'novo'])('"%s" não é uma tela', (value) => {
    expect(isScreen(value)).toBe(false)
  })

  it('só texto pode ser uma tela', () => {
    expect(isScreen(null)).toBe(false)
    expect(isScreen(undefined)).toBe(false)
    expect(isScreen(3)).toBe(false)
    expect(isScreen({ screen: 'chat' })).toBe(false)
  })
})

describe('a mesma lista do servidor (app/services/business/screens.py)', () => {
  const server = [
    ...serverScreens.matchAll(/\bScreen\(\s*"([^"]+)",\s*"([^"]+)",\s*"([^"]+)"(?:,\s*\(([^)]*)\))?\s*\)/g),
  ].map(([, id, title, path, entities = '']) => ({
    id,
    title,
    path,
    entities: [...entities.matchAll(/"([^"]+)"/g)].map((m) => m[1]),
  }))

  it('as mesmas telas, na mesma ordem', () => {
    expect(server.map((s) => s.id)).toEqual([...SCREENS])
  })

  it('cada tela com o mesmo nome, o mesmo endereço e o mesmo que pode estar aberto nela', () => {
    for (const s of server) {
      const screen = s.id as Screen
      expect(screenNames[screen], s.id).toBe(s.title)
      expect(screenFromPath(s.path), s.path).toBe(screen)
      expect([...screenEntities[screen]], s.id).toEqual(s.entities)
    }
  })
})

describe('o contexto de onde o dono chamou a Luvela', () => {
  it('só aceita o que a tela abre, com tipo e id juntos (o resto nem compila)', () => {
    const fine: MiraContext[] = [
      { screen: 'inicio' },
      { screen: 'conexoes', entityType: 'connector', entityId: 'whatsapp' },
      { screen: 'cerebro', entityType: 'fact', entityId: '12' },
      { screen: 'rotinas', entityType: 'reminder', entityId: '3f2a1c9e-8d7b-4c6a-9e5f-1a2b3c4d5e6f' },
    ]
    // @ts-expect-error: Conexões não abre uma rotina
    const wrongPlace: MiraContext = { screen: 'conexoes', entityType: 'automation', entityId: '3' }
    // @ts-expect-error: o tipo vem com o id
    const half: MiraContext = { screen: 'conexoes', entityType: 'connector' }
    // @ts-expect-error: o Início não abre nada
    const nothingThere: MiraContext = { screen: 'inicio', entityType: 'thread', entityId: 'x' }
    // @ts-expect-error: tela fora da lista
    const unknown: MiraContext = { screen: 'historico' }

    expect(fine.every((c) => isScreen(c.screen))).toBe(true)
    expect([wrongPlace, half, nothingThere, unknown]).toHaveLength(4)
  })
})

describe('a tela de um endereço', () => {
  it.each<[string, Screen | null]>([
    ['/', 'inicio'],
    ['', 'inicio'],
    ['/chat/novo', 'chat'],
    ['/chat/123', 'chat'],
    ['/conversas', 'conversas'],
    ['/criar', 'criar'],
    ['/rotinas', 'rotinas'],
    ['/cerebro', 'cerebro'],
    ['/conexoes', 'conexoes'],
    ['/conexoes/', 'conexoes'],
    ['/CEREBRO', 'cerebro'],
    ['/planos', 'planos'],
    ['/privacidade', 'privacidade'],
    // Não são telas: o Início mora em "/", e os endereços antigos só redirecionam.
    ['/inicio', null],
    ['/conectores', null],
    ['/automacoes', null],
    ['/qualquer-coisa', null],
  ])('%s → %s', (path, screen) => {
    expect(screenFromPath(path)).toBe(screen)
  })
})

describe('nomes das telas', () => {
  it('são os mesmos do menu', () => {
    for (const item of Object.values(nav)) {
      const screen = screenFromPath(item.to)
      expect(screen, item.to).not.toBeNull()
      expect(screenNames[screen!]).toBe(item.label)
    }
  })

  it('a etiqueta do painel diz onde o dono está, com o nome da tela', () => {
    expect(screenPlaces.conexoes).toBe('Em Conexões')
    expect(screenPlaces.cerebro).toBe('No Cérebro')
    for (const screen of SCREENS) {
      expect(screenPlaces[screen]).toMatch(/^(Em|No) /)
      expect(screenPlaces[screen].endsWith(screenNames[screen])).toBe(true)
    }
  })
})

describe('o contexto da tela no pedido ao servidor', () => {
  const thread = { body: { id: 't1', title: 'Oi', messages: [] } }

  it('sem contexto, só o texto vai (como sempre foi)', async () => {
    const server = mockApi({ 'POST /api/threads': thread, 'POST /api/threads/t1/messages': thread })

    await api.createThread('Oi')
    await api.sendMessage('t1', 'Tudo bem?')

    expect(server.calls.map((c) => c.body)).toEqual([{ text: 'Oi' }, { text: 'Tudo bem?' }])
  })

  it('com contexto, a tela vai junto do texto, na conversa nova e nas seguintes', async () => {
    const server = mockApi({ 'POST /api/threads': thread, 'POST /api/threads/t1/messages': thread })

    await api.createThread('O que falta conectar?', {
      context: { screen: 'conexoes', entityType: 'connector', entityId: 'whatsapp' },
    })
    await api.sendMessage('t1', 'E o Pix?', { context: { screen: 'conexoes' } })

    expect(server.calls.map((c) => c.body)).toEqual([
      { text: 'O que falta conectar?', context: { screen: 'conexoes', entityType: 'connector', entityId: 'whatsapp' } },
      { text: 'E o Pix?', context: { screen: 'conexoes' } },
    ])
  })
})
