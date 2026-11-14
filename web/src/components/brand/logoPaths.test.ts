import { describe, expect, it } from 'vitest'
// Os arquivos aprovados da marca, como texto (só o teste lê ../brand; o app nunca importa de lá).
import lockupSmall from '../../../../brand/logo/lockup-horizontal-small.svg?raw'
import lockup from '../../../../brand/logo/lockup-horizontal.svg?raw'
import symbolMedium from '../../../../brand/logo/symbol-medium.svg?raw'
import symbolSmall from '../../../../brand/logo/symbol-small.svg?raw'
import symbol from '../../../../brand/logo/symbol.svg?raw'
import { LOCKUP, SYMBOL } from './logoPaths'

const NOITE = '#0B1530'
const URUCUM = '#D9481C'

/** A caixa e os caminhos de um SVG da marca, com a cor de cada um. */
function parse(svg: string) {
  const box = svg.match(/viewBox="0 0 ([\d.]+) ([\d.]+)"/)
  const paths = [...svg.matchAll(/<path fill="(#[0-9A-Fa-f]{6})" d="([^"]+)"\s*\/>/g)].map(([, fill, d]) => ({ fill, d }))
  return { viewBox: box ? [Number(box[1]), Number(box[2])] : null, paths }
}

describe('os caminhos do logo, copiados de brand/logo', () => {
  it.each([
    ['master', symbol],
    ['medium', symbolMedium],
    ['small', symbolSmall],
  ] as const)('o símbolo %s tem a mesma caixa, a lua e a luz do arquivo da marca', (cut, file) => {
    const brand = parse(file)
    expect(brand.paths).toHaveLength(2)
    expect(SYMBOL[cut].viewBox).toEqual(brand.viewBox)
    expect(brand.paths[0].fill).toBe(NOITE)
    expect(SYMBOL[cut].moon).toBe(brand.paths[0].d)
    expect(brand.paths[1].fill).toBe(URUCUM)
    expect(SYMBOL[cut].light).toBe(brand.paths[1].d)
  })

  it.each([
    ['master', lockup],
    ['small', lockupSmall],
  ] as const)('a assinatura %s tem a mesma caixa, a lua, a luz e o nome do arquivo da marca', (cut, file) => {
    const brand = parse(file)
    expect(brand.paths).toHaveLength(3)
    expect(LOCKUP[cut].viewBox).toEqual(brand.viewBox)
    expect(LOCKUP[cut].viewBox).toEqual([681.5, 144.6])
    expect(brand.paths[0].fill).toBe(NOITE)
    expect(LOCKUP[cut].moon).toBe(brand.paths[0].d)
    expect(brand.paths[1].fill).toBe(URUCUM)
    expect(LOCKUP[cut].light).toBe(brand.paths[1].d)
    expect(brand.paths[2].fill).toBe(NOITE)
    expect(LOCKUP[cut].name).toBe(brand.paths[2].d)
  })

  it('o nome desenhado é o mesmo nos dois cortes da assinatura', () => {
    expect(LOCKUP.small.name).toBe(LOCKUP.master.name)
    expect(parse(lockupSmall).paths[2].d).toBe(parse(lockup).paths[2].d)
  })
})
