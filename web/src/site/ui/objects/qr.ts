/**
 * O desenho do QR genérico do site (spec v2, 4.6): a matriz e o caminho. Separado do componente (ui/objects/GenericQr.tsx)
 * para os testes e para quem quiser o caminho sem o React.
 */

/** O lado da matriz (módulos), como um QR da versão 1. */
export const QR_MODULES = 21
/** A semente do desenho (spec v2, 4.6). */
export const QR_SEED = 20261112

/** Gerador com semente (mulberry32): o mesmo desenho no servidor, no navegador e nos testes. */
function seeded(seed: number): () => number {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/**
 * A matriz de um QR de faz de conta: os três quadrados de canto (com a margem clara em volta) e, no resto, módulos
 * sorteados com a semente. Não tem linhas de sincronismo, nem o módulo escuro fixo, nem informação de formato, nem
 * correção de erro: não codifica nada e nenhum leitor lê.
 */
export function qrMatrix(seed: number = QR_SEED): boolean[][] {
  const n = QR_MODULES
  const random = seeded(seed)
  const corners = [
    [0, 0],
    [n - 7, 0],
    [0, n - 7],
  ] as const
  const cornerAt = (x: number, y: number) => corners.find(([ox, oy]) => x >= ox - 1 && x <= ox + 7 && y >= oy - 1 && y <= oy + 7)
  const rows: boolean[][] = []
  for (let y = 0; y < n; y++) {
    const row: boolean[] = []
    for (let x = 0; x < n; x++) {
      // O sorteio anda sempre (mesmo dentro dos cantos): mexer nos cantos não muda o resto do desenho.
      const dark = random() < 0.5
      const corner = cornerAt(x, y)
      if (!corner) {
        row.push(dark)
        continue
      }
      const dx = x - corner[0]
      const dy = y - corner[1]
      const inside = dx >= 0 && dx <= 6 && dy >= 0 && dy <= 6
      const ring = dx === 0 || dx === 6 || dy === 0 || dy === 6
      const core = dx >= 2 && dx <= 4 && dy >= 2 && dy <= 4
      row.push(inside && (ring || core))
    }
    rows.push(row)
  }
  // De propósito diferente de um QR de verdade: o módulo escuro fixo (coluna 8, linha 13) fica claro, e as linhas de
  // sincronismo (linha 6 e coluna 6, que num QR alternam escuro e claro) começam com dois módulos iguais.
  rows[13][8] = false
  rows[6][9] = rows[6][8]
  rows[9][6] = rows[8][6]
  return rows
}

/** A matriz num caminho só: um retângulo por sequência de módulos escuros de cada linha. */
export function qrPath(matrix: readonly (readonly boolean[])[]): string {
  let d = ''
  matrix.forEach((row, y) => {
    let x = 0
    while (x < row.length) {
      if (!row[x]) {
        x++
        continue
      }
      let end = x
      while (end < row.length && row[end]) end++
      d += `M${x} ${y}h${end - x}v1h${x - end}z`
      x = end
    }
  })
  return d
}

/** O caminho do QR genérico do site (um teste fixa este texto). */
export const GENERIC_QR_PATH = /*#__PURE__*/ qrPath(/*#__PURE__*/ qrMatrix())
