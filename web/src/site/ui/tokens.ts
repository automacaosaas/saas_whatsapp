/**
 * Os tokens do kit para quem monta as seções (spec v2, seção 4): as cores, os raios, as sombras e o movimento vêm de
 * `brand.ts`; aqui ficam os tamanhos dos objetos e o ajudante de classes. Sem React: serve aos realces também.
 */
export { COLORS, EDGES, HAIRLINES, LAYOUT, MOTION, RADII, SHADOWS, SITE_MODE, TYPE } from '../brand'
export type { ColorToken, SiteMode } from '../brand'

/** Junta classes, pulando o que for falso: `cx('lv-card', sheen && 'lv-sheen', className)`. */
export const cx = (...parts: readonly (string | false | null | undefined)[]): string => parts.filter(Boolean).join(' ')

/** O celular (ui/Phone.tsx), em px de CSS: nunca é escalado. A tela é a caixa menos 28 px (moldura 4 + vidro 10). */
export const PHONE_SIZES = {
  lg: { width: 300, height: 620, screen: { width: 272, height: 592 } },
  sm: { width: 262, height: 540, screen: { width: 234, height: 512 } },
} as const

export type PhoneSize = keyof typeof PHONE_SIZES

/** Larguras e alturas dos objetos (px), para quem precisa reservar espaço. */
export const OBJECT_SIZES = {
  approval: { md: 232, sm: 200 },
  notice: 232,
  pix: { full: [220, 138], compact: [null, 84], mini: [120, 76] },
  nota: { full: [132, 180], thumb: [44, 58], mini: [84, 112] },
  agenda: { full: [150, 172], mini: [150, 132] },
  tile: { width: 300, height: 268 },
} as const

/** A superfície escura: espalhe no contêiner (herói, painel da Confiança) → `data-surface="noite"`. */
export const SURFACE_NOITE = { 'data-surface': 'noite' } as const
