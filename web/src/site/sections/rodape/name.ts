/**
 * O nome dentro da assinatura horizontal: em `lockup-horizontal.svg` o último caminho é o nome desenhado, deslocado
 * para a direita do símbolo, na mesma escala de `wordmark.svg`. O rodapé desenha esse caminho uma vez só (na
 * assinatura) e o nome gigante de pontos o reaproveita com `<use>`: o HTML não leva o desenho duas vezes.
 */
import { LOCKUP, WORDMARK } from '../../ui/brandSvg'

export const NAME_ID = 'rodape-nome'
export const DOTS_ID = 'rodape-pontos'
/** Onde o nome começa dentro da assinatura (unidades do desenho). */
export const NAME_OFFSET = Math.round((LOCKUP.box[0] - WORDMARK.box[0]) * 100) / 100
/** O passo e o raio dos pontos do nome gigante (unidades do desenho). */
export const NAME_DOTS = { step: 5.6, r: 1.75 } as const
