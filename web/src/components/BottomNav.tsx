import { ChevronRight, Ellipsis, LogOut } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { motion } from 'motion/react'
import { useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { waitingForYou, waitingForYouLabel } from '../lib/assist'
import { accountNav, isActivePath, moreNav, nav, tabNav } from '../lib/nav'
import type { NavItem } from '../lib/nav'
import { planNames } from '../lib/plans'
import { useStore } from '../lib/store'
import { Sheet } from './Sheet'

const tabClass = ({ isActive }: { isActive: boolean }) =>
  `flex h-full w-full flex-col items-center justify-center gap-0.5 text-[11px] font-semibold transition-colors ${
    isActive ? 'text-mira-ink' : 'text-slate-500 hover:text-mira-ink'
  }`

/**
 * Abas do celular (< 768 px): Início, Conversas, Criar, Rotinas e "Mais". A folha "Mais" tem as outras telas e, depois
 * de uma divisória fina, os itens da conta (os mesmos do menu da conta no computador) e Sair.
 */
export function BottomNav() {
  const { me, conversations, signOut } = useStore()
  const { pathname } = useLocation()
  const [more, setMore] = useState(false)
  // Conversas em que um cliente espera por você (não as mensagens que a Luvela já respondeu); as de exemplo não contam.
  const forYou = waitingForYou(conversations)
  const moreActive = [...moreNav, ...accountNav].some((item) => isActivePath(pathname, item))
  const close = () => setMore(false)

  return (
    <>
      <nav
        aria-label="Navegação principal"
        className="fixed inset-x-0 bottom-0 z-40 border-t border-slate-200/70 bg-white/90 pb-[env(safe-area-inset-bottom)] backdrop-blur-xl md:hidden"
      >
        <ul className="mx-auto flex h-[var(--tabbar-h)] max-w-lg px-1">
          {tabNav.map((item) => (
            <li key={item.to} className="flex-1">
              <NavLink to={item.to} end={item.end} className={tabClass}>
                {({ isActive }) => (
                  <Tab icon={item.icon} label={item.label} active={isActive} badge={item === nav.conversations ? forYou : 0} />
                )}
              </NavLink>
            </li>
          ))}
          <li className="flex-1">
            <button
              type="button"
              onClick={() => setMore(true)}
              aria-haspopup="dialog"
              aria-expanded={more}
              className={tabClass({ isActive: moreActive })}
            >
              <Tab icon={Ellipsis} label="Mais" active={moreActive} />
            </button>
          </li>
        </ul>
      </nav>

      <Sheet
        open={more}
        onClose={close}
        title="Mais opções"
        heading={
          me && (
            <p className="truncate px-1 text-sm text-mira-muted">
              <span className="font-semibold text-mira-ink">{me.user.name}</span> · Plano {planNames[me.plan]}
            </p>
          )
        }
      >
        <ul aria-label="Telas" className="mt-1 space-y-1">
          {moreNav.map((item) => (
            <MoreLink key={item.to} item={item} onClick={close} />
          ))}
        </ul>
        <hr className="mx-2 my-2 border-slate-100" />
        <ul aria-label="Sua conta" className="space-y-1">
          {accountNav.map((item) => (
            <MoreLink key={item.to} item={item} onClick={close} />
          ))}
          <li>
            <button
              type="button"
              onClick={() => {
                close()
                void signOut()
              }}
              className="flex min-h-12 w-full items-center gap-3 rounded-2xl px-2 py-1.5 text-left text-[15px] font-medium text-red-700 transition-colors hover:bg-red-50"
            >
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-red-50">
                <LogOut size={18} strokeWidth={1.9} />
              </span>
              Sair
            </button>
          </li>
        </ul>
      </Sheet>
    </>
  )
}

function MoreLink({ item: { to, label, icon: Icon }, onClick }: { item: NavItem; onClick: () => void }) {
  return (
    <li>
      <NavLink
        to={to}
        onClick={onClick}
        className={({ isActive }) =>
          `flex min-h-12 items-center gap-3 rounded-2xl px-2 py-1.5 text-[15px] font-medium transition-colors ${
            isActive ? 'bg-mira-ink/[.06] font-semibold text-mira-ink' : 'hover:bg-slate-50'
          }`
        }
      >
        <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-100">
          <Icon size={18} strokeWidth={1.9} />
        </span>
        <span className="flex-1">{label}</span>
        <ChevronRight size={16} className="text-slate-300" />
      </NavLink>
    </li>
  )
}

function Tab({ icon: Icon, label, active, badge = 0 }: { icon: LucideIcon; label: string; active: boolean; badge?: number }) {
  return (
    <>
      <span className="relative flex h-8 w-14 items-center justify-center">
        {active && (
          <motion.span layoutId="tab-pill" className="absolute inset-0 rounded-full bg-mira-ink/[.08]" transition={{ duration: 0.3 }} />
        )}
        <Icon size={21} strokeWidth={active ? 2.2 : 1.9} className="relative" />
        {badge > 0 && (
          <span aria-hidden="true" className="absolute right-2 top-0 min-w-4 rounded-full bg-luvela-atencao-texto px-1 text-[10px] leading-4 text-white">
            {badge}
          </span>
        )}
      </span>
      {label}
      {/* Lido depois do nome da aba: "Conversas, 2 precisam de você". */}
      {badge > 0 && <span className="sr-only">, {waitingForYouLabel(badge)}</span>}
    </>
  )
}
