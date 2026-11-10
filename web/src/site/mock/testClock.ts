import type { Clock } from './timeline'

/**
 * Um relógio de mentira para os testes das cenas: o tempo só anda quando o teste manda, quadro a quadro (16 ms).
 * Fica fora dos arquivos `.test` para os testes de cena e da linha do tempo usarem o mesmo.
 */
export interface TestClock extends Clock {
  advance(ms: number): void
  readonly pending: number
}

export function fakeClock(): TestClock {
  let t = 0
  let id = 0
  const frames = new Map<number, () => void>()
  return {
    now: () => t,
    frame: (callback) => {
      id += 1
      frames.set(id, callback)
      return id
    },
    cancel: (handle) => {
      frames.delete(handle)
    },
    advance(ms: number) {
      const end = t + ms
      do {
        t = Math.min(end, t + 16)
        const due = [...frames.values()]
        frames.clear()
        due.forEach((callback) => callback())
      } while (t < end)
    },
    get pending() {
      return frames.size
    },
  }
}
