import { Brain, Gem, House, MessagesSquare, Plug, ShieldCheck, WandSparkles, Zap } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  /** Ativo só na rota exata (a tela inicial). */
  end?: boolean
}

// Fonte única dos menus: barra lateral, abas do celular, folha "Mais" e menu da conta leem daqui.
export const nav = {
  home: { to: '/', label: 'Início', icon: House, end: true },
  conversations: { to: '/conversas', label: 'Conversas', icon: MessagesSquare },
  create: { to: '/criar', label: 'Criar', icon: WandSparkles },
  routines: { to: '/rotinas', label: 'Rotinas', icon: Zap },
  brain: { to: '/cerebro', label: 'Cérebro', icon: Brain },
  connections: { to: '/conexoes', label: 'Conexões', icon: Plug },
  plans: { to: '/planos', label: 'Planos', icon: Gem },
  privacy: { to: '/privacidade', label: 'Privacidade e segurança', icon: ShieldCheck },
} satisfies Record<string, NavItem>

/** Abas fixas do celular; o resto mora na folha "Mais". */
export const tabNav: NavItem[] = [nav.home, nav.conversations, nav.create, nav.routines]

/** As outras telas do dia a dia, na folha "Mais" do celular (antes da divisória). */
export const moreNav: NavItem[] = [nav.brain, nav.connections]

/**
 * Os itens da conta num lugar só, iguais no celular (folha "Mais", depois da divisória) e no computador (o menu do
 * rodapé da barra lateral). Depois deles vem Sair.
 */
export const accountNav: NavItem[] = [nav.plans, nav.privacy]

/** Barra lateral do computador: as mesmas telas do celular (abas + "Mais"); a conta fica no rodapé. */
export const sidebarNav: NavItem[] = [...tabNav, ...moreNav]

export function isActivePath(pathname: string, item: NavItem): boolean {
  return item.end ? pathname === item.to : pathname === item.to || pathname.startsWith(`${item.to}/`)
}
