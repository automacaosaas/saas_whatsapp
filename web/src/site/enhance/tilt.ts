import { createTilt } from '../ui/bits/TiltedCard/tilt'
import type { Enhancer } from './types'

/**
 * O tilt dos objetos físicos (spec v2, 4.7 e 5.1). Em `[data-enhance~="tilt"]`:
 * - escreve `--tx`, `--ty` (de −1 a 1, pela mola de ui/bits/TiltedCard/tilt.ts) e `--gx`, `--gy` (o reflexo) enquanto
 *   o ponteiro está em cima, e volta a zero quando ele sai (cerca de 400 ms). O CSS faz o resto: `.lv-tile__obj`
 *   inclina até 4°, `.lv-sheen` desliza o brilho;
 * - com `data-tilt="glare"`, só o reflexo (o palco dos celulares: `.lv-phone__glare` lê `--gx`).
 *
 * Só com ponteiro fino e movimento permitido. Nunca o giroscópio, nunca um flutuar parado.
 */
const FINE_POINTER = '(hover: hover) and (pointer: fine)'

function finePointer(view: Window | null): boolean {
  try {
    return typeof view?.matchMedia === 'function' && view.matchMedia(FINE_POINTER).matches
  } catch {
    return false
  }
}

const enhance: Enhancer = (root, ctx) => {
  if (ctx.motion === 'reduced' || !finePointer(root.ownerDocument.defaultView)) return () => undefined
  const tilt = createTilt(root, { mode: root.dataset.tilt === 'glare' ? 'glare' : 'tilt' })
  return () => tilt.destroy()
}

export default enhance
