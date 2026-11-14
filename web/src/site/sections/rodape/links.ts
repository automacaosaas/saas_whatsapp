/**
 * Os links do rodapé (spec v2, 2.10): os quatro da navegação e, só no build do app, os da conta e o de instalar. Na
 * vitrine não existe link de conta em lugar nenhum. Servidor apenas (lê `BRAND.links`: nunca importe num cliente).
 */
import { BRAND } from '../../brand'
import type { SiteMode } from '../../brand'
import { NAV_LINKS } from '../../data/sections'

export interface FooterLink {
  readonly href: string
  readonly label: string
  /** Links da conta: o texto da caixa do "Começar" vai junto (`data-handoff`). */
  readonly handoff?: 'entrar' | 'criar-conta'
}

/** A âncora da pergunta "Tem aplicativo para o celular?" (perguntas/faq.ts). */
export const INSTALL_ANCHOR = '#instalar'

export function footerLinks(mode: SiteMode): FooterLink[] {
  const sections: FooterLink[] = NAV_LINKS.map((link) => ({ href: link.href, label: link.label }))
  if (mode !== 'app') return sections
  return [
    ...sections,
    { href: BRAND.links.signIn, label: 'Entrar', handoff: 'entrar' },
    { href: BRAND.links.signUp, label: 'Criar conta grátis', handoff: 'criar-conta' },
    { href: INSTALL_ANCHOR, label: 'Instalar no celular' },
  ]
}

/** A frase ao lado do logo e a linha legal. */
export const FOOTER_COPY = {
  tagline: 'Assistente de IA para pequenas empresas.',
  rights: `© ${BRAND.year} {nome}. Feito no Brasil.`,
  disclaimer: '{A nome} é uma IA e pode errar.',
  privacy: 'Privacidade',
  terms: 'Termos de uso',
} as const
