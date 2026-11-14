/**
 * Quais partículas existem e para qual alvo cada uma vai (spec v2, 1.4 e 1.7).
 *
 * - `particleIndices`: os índices das partículas do motor (o aparelho fraco usa um sim, um não; as do cartaz, que são
 *   múltiplos de 4, continuam todas lá).
 * - `mapTargets`: por classe de cor, origens e alvos ordenados pelo ângulo em volta do centro do planeta (depois o
 *   raio), ligados i → i, com algumas trocas entre vizinhos (com semente). Alvos sobrando são subamostrados por igual;
 *   faltando, repetidos (as partículas empilhadas dividem a opacidade do alvo).
 */
import { mulberry32 } from './random'

export interface Point {
  readonly x: number
  readonly y: number
}

/** Os índices das partículas do motor: `count` partículas, uma a cada `stride` índices. */
export function particleIndices(count: number, stride = 1): number[] {
  const n = Math.max(0, Math.floor(count))
  const step = Math.max(1, Math.floor(stride))
  return Array.from({ length: n }, (_, k) => k * step)
}

function sortByAngle(points: readonly Point[], ids: readonly number[], center: Point): number[] {
  const keys = ids.map((i) => {
    const dx = points[i].x - center.x
    const dy = points[i].y - center.y
    return { a: Math.atan2(dy, dx), r: dx * dx + dy * dy }
  })
  return ids
    .map((id, k) => ({ id, k }))
    .sort((p, q) => keys[p.k].a - keys[q.k].a || keys[p.k].r - keys[q.k].r || p.id - q.id)
    .map((e) => e.id)
}

/** Parte das ligações trocadas de lugar com um vizinho próximo (o movimento fica orgânico sem cruzar o palco todo). */
export const SWAP_SHARE = 0.3

/**
 * Liga cada origem a um alvo (índices de `to`). Ordena origens e alvos pelo ângulo em volta de `center` (depois o
 * raio) e liga i → i, com `swapShare` de trocas entre vizinhos (com semente). Com mais alvos que origens, os alvos são
 * subamostrados por igual (na ordem da forma); com menos, repetidos. Sem alvos, −1 para todas.
 */
export function mapTargets(from: readonly Point[], to: readonly Point[], seed: number, center: Point, swapShare: number = SWAP_SHARE): number[] {
  const n = from.length
  const m = to.length
  if (n === 0) return []
  if (m === 0) return from.map(() => -1)
  const slots = Array.from({ length: n }, (_, k) => Math.min(m - 1, Math.floor((k * m) / n)))
  const all = Array.from({ length: n }, (_, k) => k)
  const origins = sortByAngle(from, all, center)
  const slotOrder = sortByAngle(
    slots.map((s) => to[s]),
    all,
    center,
  )
  const result = new Array<number>(n)
  for (let k = 0; k < n; k += 1) result[origins[k]] = slots[slotOrder[k]]
  const random = mulberry32(seed)
  const swaps = Math.floor((n * swapShare) / 2)
  const window = Math.max(2, Math.round(n * 0.04))
  for (let s = 0; s < swaps; s += 1) {
    const i = Math.floor(random() * n)
    const j = i + 1 + Math.floor(random() * window)
    if (j >= n) continue
    const a = origins[i]
    const b = origins[j]
    const t = result[a]
    result[a] = result[b]
    result[b] = t
  }
  return result
}

/**
 * A opacidade de cada uma de `k` partículas empilhadas para o conjunto parecer uma só com opacidade `alpha`
 * (k camadas de α' compõem 1 − (1 − α')^k).
 */
export function stackedAlpha(alpha: number, k: number): number {
  if (k <= 1 || alpha >= 1) return alpha
  return 1 - Math.pow(1 - alpha, 1 / k)
}
