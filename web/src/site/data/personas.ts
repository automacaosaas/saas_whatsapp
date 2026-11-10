/**
 * As pessoas fictícias dos exemplos (docs/MIRA_SITE.md, seção 8). Sempre desenhadas (avatars/Avatar.tsx), nunca foto, e
 * sempre com "exemplo" por perto. Frente SEC.
 */

export type PersonaId = 'paula' | 'carla' | 'antonio' | 'rafa'

export interface Persona {
  readonly name: string
  /** O negócio, em minúsculas ("clínica"). */
  readonly business: string
  readonly background: string
  readonly skin: string
  readonly hair: string
  readonly hairStyle: 'coque' | 'cacheado' | 'curto-bigode' | 'curto'
  readonly clothes: string
}

/** Paleta dos retratos: fundos, peles, cabelos e roupas (seção 8). */
export const AVATAR_PALETTE = {
  backgrounds: { areia: '#E9DCCB', salvia: '#D8E3D3', ceu: '#D9E4F2', argila: '#E7D6CC', lavanda: '#E3DDEF' },
  skins: ['#F1D3B5', '#D9A77C', '#A86F4C', '#6B4532'],
  hairs: ['#1F1A17', '#3B2A20', '#6B4A2E', '#9A9590'],
  clothes: ['#5E5D56', '#2F5D50', '#34507A', '#8A5A44'],
} as const

const { backgrounds, skins, hairs, clothes } = AVATAR_PALETTE

export const PERSONAS: Record<PersonaId, Persona> = {
  paula: {
    name: 'Paula',
    business: 'clínica',
    background: backgrounds.salvia,
    skin: skins[1],
    hair: hairs[0],
    hairStyle: 'coque',
    clothes: clothes[1],
  },
  carla: {
    name: 'Carla',
    business: 'salão de beleza',
    background: backgrounds.lavanda,
    skin: skins[2],
    hair: hairs[1],
    hairStyle: 'cacheado',
    clothes: clothes[3],
  },
  antonio: {
    name: 'Antônio',
    business: 'restaurante e delivery',
    background: backgrounds.areia,
    skin: skins[0],
    hair: hairs[3],
    hairStyle: 'curto-bigode',
    clothes: clothes[0],
  },
  rafa: {
    name: 'Rafa',
    business: 'personal trainer',
    background: backgrounds.ceu,
    skin: skins[3],
    hair: hairs[0],
    hairStyle: 'curto',
    clothes: clothes[2],
  },
}
