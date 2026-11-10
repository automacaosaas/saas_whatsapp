/**
 * Gerador com semente (mulberry32): o cartaz do servidor e o motor no navegador sorteiam os mesmos pontos, então o
 * canvas aparece exatamente por cima do cartaz (docs/MIRA_SITE.md, seção 5.1). Frente HERO.
 */
export function mulberry32(seed: number): () => number {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** Normal padrão (Box–Muller) a partir de um gerador uniforme. */
export function gaussian(random: () => number): number {
  const u = Math.max(random(), 1e-12)
  const v = random()
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v)
}

/**
 * Uma semente de 32 bits por ponto, a partir da semente geral e do índice do ponto. Cada ponto tem o próprio gerador:
 * o ponto 40 cai no mesmo lugar com 520 ou com 1400 pontos (o cartaz, feito com poucos pontos, bate com qualquer
 * quantidade do motor).
 */
export function hashSeed(seed: number, index: number): number {
  let h = (seed ^ Math.imul(index + 1, 0x9e3779b1)) >>> 0
  h = Math.imul(h ^ (h >>> 16), 0x85ebca6b) >>> 0
  h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35) >>> 0
  return (h ^ (h >>> 16)) >>> 0
}
