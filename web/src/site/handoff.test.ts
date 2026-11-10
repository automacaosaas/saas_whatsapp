import { describe, expect, it } from 'vitest'
import {
  HANDOFF_KEY,
  HANDOFF_MAX_CHARS,
  HANDOFF_TTL_MS,
  cleanPrompt,
  peekPendingPrompt,
  savePendingPrompt,
  takePendingPrompt,
} from './handoff'

// A passagem do chat do site para o cadastro (docs/MIRA_SITE.md, seção 11): limpa, curta, uma vez só e nunca na URL.

class MemoryStorage {
  private data = new Map<string, string>()
  get length() {
    return this.data.size
  }
  clear() {
    this.data.clear()
  }
  getItem(key: string) {
    return this.data.get(key) ?? null
  }
  key(index: number) {
    return Array.from(this.data.keys())[index] ?? null
  }
  removeItem(key: string) {
    this.data.delete(key)
  }
  setItem(key: string, value: string) {
    this.data.set(key, String(value))
  }
}

class BrokenStorage extends MemoryStorage {
  getItem(): string | null {
    throw new Error('bloqueado')
  }
  setItem() {
    throw new Error('cheio')
  }
  removeItem() {
    throw new Error('bloqueado')
  }
}

// Invisíveis montados por código (nada de caractere invisível solto no arquivo).
const BEL = String.fromCharCode(0x07)
const ZWSP = String.fromCharCode(0x200b)
const RLO = String.fromCharCode(0x202e)
const LRI = String.fromCharCode(0x2066)

const NOW = new Date('2026-11-09T15:00:00Z')
const later = (ms: number) => new Date(NOW.getTime() + ms)

describe('cleanPrompt', () => {
  it('tira espaços nas pontas e caracteres de controle, e mantém as quebras de linha', () => {
    expect(cleanPrompt(`  Me lembre${BEL} de pagar${ZWSP} o freelancer \r\nsexta  `)).toBe('Me lembre de pagar o freelancer\nsexta')
  })

  it('no máximo duas quebras seguidas', () => {
    expect(cleanPrompt('a\n\n\n\n\nb')).toBe('a\n\nb')
  })

  it('corta em 1000 caracteres de verdade (um emoji conta um)', () => {
    const text = '😀'.repeat(HANDOFF_MAX_CHARS + 5)
    const clean = cleanPrompt(text)
    expect(Array.from(clean)).toHaveLength(HANDOFF_MAX_CHARS)
    expect(clean.endsWith('\uD83D')).toBe(false)
  })

  it('tira os controles de direção do texto', () => {
    expect(cleanPrompt(`abc${RLO}def${LRI}`)).toBe('abcdef')
  })
})

describe('salvar e ler', () => {
  it('lê uma vez e apaga antes de devolver', () => {
    const storage = new MemoryStorage()
    expect(savePendingPrompt('  Me lembre de pagar o freelancer sexta ', storage, NOW)).toBe(true)
    expect(JSON.parse(storage.getItem(HANDOFF_KEY) ?? '{}')).toEqual({
      v: 1,
      text: 'Me lembre de pagar o freelancer sexta',
      at: NOW.toISOString(),
    })
    expect(takePendingPrompt(storage, later(60_000))).toBe('Me lembre de pagar o freelancer sexta')
    expect(storage.getItem(HANDOFF_KEY)).toBeNull()
    expect(takePendingPrompt(storage, later(61_000))).toBeNull()
  })

  it('olhar não apaga', () => {
    const storage = new MemoryStorage()
    savePendingPrompt('Leia meu site', storage, NOW)
    expect(peekPendingPrompt(storage, later(1000))).toBe('Leia meu site')
    expect(peekPendingPrompt(storage, later(2000))).toBe('Leia meu site')
    expect(takePendingPrompt(storage, later(3000))).toBe('Leia meu site')
  })

  it('vale por 30 minutos; vencido, some sem ser usado', () => {
    const storage = new MemoryStorage()
    savePendingPrompt('Anote nosso horário', storage, NOW)
    expect(peekPendingPrompt(storage, later(HANDOFF_TTL_MS))).toBe('Anote nosso horário')
    expect(takePendingPrompt(storage, later(HANDOFF_TTL_MS + 1))).toBeNull()
    expect(storage.getItem(HANDOFF_KEY)).toBeNull()
  })

  it('ignora outra versão, JSON estragado e data do futuro', () => {
    const storage = new MemoryStorage()
    storage.setItem(HANDOFF_KEY, JSON.stringify({ v: 2, text: 'oi', at: NOW.toISOString() }))
    expect(takePendingPrompt(storage, NOW)).toBeNull()
    storage.setItem(HANDOFF_KEY, '{nada')
    expect(takePendingPrompt(storage, NOW)).toBeNull()
    storage.setItem(HANDOFF_KEY, JSON.stringify({ v: 1, text: 'oi', at: later(10 * 60_000).toISOString() }))
    expect(takePendingPrompt(storage, NOW)).toBeNull()
  })

  it('não grava texto vazio', () => {
    const storage = new MemoryStorage()
    expect(savePendingPrompt('   \n  ', storage, NOW)).toBe(false)
    expect(storage.length).toBe(0)
  })

  it('armazenamento bloqueado: não quebra, só não passa o texto', () => {
    const storage = new BrokenStorage()
    expect(savePendingPrompt('Me lembre de pagar a conta', storage, NOW)).toBe(false)
    expect(takePendingPrompt(storage, NOW)).toBeNull()
    expect(peekPendingPrompt(storage, NOW)).toBeNull()
    expect(savePendingPrompt('Me lembre', null, NOW)).toBe(false)
    expect(takePendingPrompt(null, NOW)).toBeNull()
  })
})
