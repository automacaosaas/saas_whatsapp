import { describe, expect, it } from 'vitest'
import { timeAgo } from './time'

const now = new Date('2026-11-08T15:00:00Z')
const ago = (ms: number) => new Date(now.getTime() - ms)
const MIN = 60_000

describe('timeAgo', () => {
  it.each([
    [0, 'agora'],
    [59 * 1000, 'agora'],
    [-5 * MIN, 'agora'],
    [MIN, 'há 1 min'],
    [2 * MIN + 30_000, 'há 2 min'],
    [59 * MIN, 'há 59 min'],
    [3 * 60 * MIN, 'há 3 h'],
    [26 * 60 * MIN, 'ontem'],
    [4 * 24 * 60 * MIN, 'há 4 dias'],
  ])('%i ms atrás → %s', (ms, expected) => {
    expect(timeAgo(ago(ms), now)).toBe(expected)
  })
})
