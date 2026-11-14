/**
 * O logo da Luvela, sempre o arquivo desenhado de `brand/logo` (o nome nunca é digitado com uma fonte). Os SVG entram
 * como texto (`?raw`) e daqui saem só a caixa e os caminhos: o site mostra a marca em UMA cor (ui/SiteLogo.tsx), então
 * as cores do arquivo não são usadas. A luz quente da página é outra coisa (o planeta, a lua do Cérebro, a antena).
 *
 * Cada marca é calculada só se alguém a importar (`#__PURE__`): a ilha das cenas leva só o símbolo pequeno.
 */
import lockupSmallRaw from '../../../../brand/logo/lockup-horizontal-small.svg?raw'
import lockupRaw from '../../../../brand/logo/lockup-horizontal.svg?raw'
import symbolMediumRaw from '../../../../brand/logo/symbol-medium.svg?raw'
import symbolSmallRaw from '../../../../brand/logo/symbol-small.svg?raw'
import symbolRaw from '../../../../brand/logo/symbol.svg?raw'
import wordmarkRaw from '../../../../brand/logo/wordmark.svg?raw'

export interface BrandMark {
  /** Largura e altura do viewBox (ele encosta na tinta). */
  readonly box: readonly [number, number]
  /** Os caminhos, na ordem do arquivo (nos símbolos: a lua e depois a luz). */
  readonly paths: readonly string[]
}

/** Lê a caixa e os caminhos de um SVG da marca (só `<path d>`: os arquivos de `brand/logo` não têm outra coisa). */
export function parseBrandSvg(raw: string): BrandMark {
  const box = /viewBox="0 0 ([\d.]+) ([\d.]+)"/.exec(raw)
  if (!box) throw new Error('SVG da marca sem viewBox "0 0 largura altura"')
  const paths = Array.from(raw.matchAll(/<path\b[^>]*?\sd="([^"]+)"/g), (m) => m[1])
  if (!paths.length) throw new Error('SVG da marca sem caminhos')
  return { box: [Number(box[1]), Number(box[2])], paths }
}

/** A assinatura horizontal (rodapé, 30 px ou mais de altura). */
export const LOCKUP = /*#__PURE__*/ parseBrandSvg(lockupRaw)
/** A assinatura horizontal para menos de 30 px de altura (a navegação tem 22). */
export const LOCKUP_SMALL = /*#__PURE__*/ parseBrandSvg(lockupSmallRaw)
/** O símbolo mestre (64 px ou mais; o crescente do planeta do herói é este desenho). */
export const SYMBOL = /*#__PURE__*/ parseBrandSvg(symbolRaw)
/** O símbolo de 32 a 63 px. */
export const SYMBOL_MEDIUM = /*#__PURE__*/ parseBrandSvg(symbolMediumRaw)
/** O símbolo até 31 px. */
export const SYMBOL_SMALL = /*#__PURE__*/ parseBrandSvg(symbolSmallRaw)
/** O nome desenhado (o nome gigante de pontos do rodapé). */
export const WORDMARK = /*#__PURE__*/ parseBrandSvg(wordmarkRaw)
