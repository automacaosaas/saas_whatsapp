/**
 * Os links do rodapé (docs/MIRA_SITE.md, seção 4.12). A coluna "Legal" só existe quando `BRAND.legal` tiver os
 * endereços da política de privacidade e dos termos de uso (hoje não há página pública deles: a LGPD pede a política
 * antes de o site ir ao público).
 */
import { BRAND } from '../../brand'
import type { Brand } from '../../brand'

export interface FooterLink {
  readonly label: string
  readonly href: string
  /** Os links da conta levam o texto do chat (seção 11). */
  readonly handoff?: 'entrar' | 'criar-conta'
}

export interface FooterColumn {
  readonly id: string
  readonly title: string
  readonly links: readonly FooterLink[]
}

export function footerColumns(legal: Brand['legal'] = BRAND.legal): FooterColumn[] {
  const columns: FooterColumn[] = [
    {
      id: 'produto',
      title: 'Produto',
      links: [
        { label: 'Como funciona', href: '#como-funciona' },
        { label: 'Conexões', href: '#conexoes' },
        { label: 'Segurança', href: '#confianca' },
        { label: 'Planos', href: '#planos' },
        { label: 'Perguntas', href: '#perguntas' },
      ],
    },
    {
      id: 'conta',
      title: 'Conta',
      links: [
        { label: 'Entrar', href: BRAND.links.signIn, handoff: 'entrar' },
        { label: 'Criar conta grátis', href: BRAND.links.signUp, handoff: 'criar-conta' },
        { label: 'Instalar no celular', href: '#instalar' },
      ],
    },
  ]
  const legalLinks: FooterLink[] = [
    ...(legal.privacyUrl ? [{ label: 'Política de privacidade', href: legal.privacyUrl }] : []),
    ...(legal.termsUrl ? [{ label: 'Termos de uso', href: legal.termsUrl }] : []),
  ]
  if (legalLinks.length) columns.push({ id: 'legal', title: 'Legal', links: legalLinks })
  return columns
}

export const FOOTER_CALL = 'Sua empresa, de olho em tudo.'

/**
 * O tamanho da marca pontilhada gigante do rodapé: ocupa a largura toda sem passar dela, qualquer que seja o nome
 * (cada letra da Jakarta 800 ocupa uns 0,66 do tamanho da fonte). Entre 64 e 360 px.
 */
export function brandMarkSize(name: string): string {
  const letters = Math.max(1, Array.from(name).length)
  const vw = Math.round((90 / (letters * 0.66)) * 10) / 10
  return `clamp(64px, ${vw}vw, 360px)`
}
