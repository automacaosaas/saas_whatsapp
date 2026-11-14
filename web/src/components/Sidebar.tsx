import { ArrowRight, ChevronUp, LogOut } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useId, useRef, useState } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { waitingForYou, waitingForYouLabel } from '../lib/assist'
import { useNoticeCount } from '../lib/firstSteps'
import { NOTICES_FOCUS } from '../lib/home'
import type { HomeState } from '../lib/home'
import { EASE } from '../lib/motion'
import { accountNav, nav, sidebarNav } from '../lib/nav'
import { hasPlan, planNames } from '../lib/plans'
import { useStore } from '../lib/store'
import { AgentStatus } from './AgentStatus'
import { Logo } from './Logo'

/** Barra lateral do computador: marca, menu, chats recentes e, no rodapé, a conta (Planos, Privacidade e Sair). */
export function Sidebar() {
  const { me, conversations, threadList, watch } = useStore()
  const { pathname } = useLocation()
  const navigate = useNavigate()
  // Conversas em que um cliente espera por você (não as mensagens que a Luvela já respondeu); as de exemplo não contam.
  const forYou = waitingForYou(conversations)
  // O mesmo número da lista de avisos (sem os de primeiro uso enquanto o cartão "Primeiros passos" aparece).
  const noticeCount = useNoticeCount(watch?.notices)

  // "De olho" leva aos avisos: vai ao Início e rola até o painel deles.
  const openNotices = () =>
    navigate('/', { replace: pathname === '/', state: { focus: NOTICES_FOCUS } satisfies HomeState })

  return (
    <div className="flex h-full flex-col px-3 py-4">
      {/* Sem a hora da verificação: não cabe na largura da barra (ela aparece nos avisos da tela inicial). */}
      <div className="mb-4 flex items-center justify-between gap-2 px-2">
        {/* 20 px de altura: com 22, a assinatura não cabe na linha ao lado do "De olho". */}
        <Logo size={20} />
        <AgentStatus count={noticeCount} onOpen={openNotices} />
      </div>

      <div className="mb-3 flex items-center gap-2.5 rounded-xl px-2.5 py-1.5">
        <span className="brand-gradient flex h-7 w-7 items-center justify-center rounded-lg text-xs font-bold text-white">
          {me?.company.name[0]?.toUpperCase() ?? 'E'}
        </span>
        <span className="min-w-0 flex-1 truncate text-sm font-semibold">{me?.company.name ?? 'Sua empresa'}</span>
      </div>

      <nav aria-label="Navegação principal" className="flex flex-col gap-0.5">
        {sidebarNav.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `relative flex min-h-11 items-center gap-2.5 rounded-xl px-2.5 py-2 text-[15px] transition-colors ${
                isActive ? 'font-semibold text-mira-ink' : 'text-slate-600 hover:bg-white/60 hover:text-mira-ink'
              }`
            }
          >
            {({ isActive }) => (
              <>
                {isActive && (
                  <motion.span
                    layoutId="sidebar-pill"
                    className="absolute inset-0 rounded-xl bg-white shadow-soft ring-1 ring-black/5"
                    transition={{ duration: 0.3 }}
                  />
                )}
                <Icon size={18} strokeWidth={1.9} className={`relative ${isActive ? 'text-mira-ink' : ''}`} />
                <span className="relative flex-1">{label}</span>
                {to === nav.conversations.to && forYou > 0 && (
                  <span className="relative rounded-full bg-luvela-atencao-texto px-1.5 text-xs font-semibold text-white">
                    <span aria-hidden="true">{forYou}</span>
                    <span className="sr-only">, {waitingForYouLabel(forYou)}</span>
                  </span>
                )}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <p className="mt-5 px-2.5 text-xs font-semibold text-mira-muted">Chats recentes</p>
      <div className="scrollbar-thin -mx-1 mt-1 min-h-0 flex-1 overflow-y-auto px-1">
        {threadList.length === 0 ? (
          <p className="px-2.5 py-1.5 text-sm text-mira-muted">Nenhum chat ainda</p>
        ) : (
          threadList.slice(0, 12).map((t) => (
            <NavLink
              key={t.id}
              to={`/chat/${t.id}`}
              className={({ isActive }) =>
                `block truncate rounded-lg px-2.5 py-3 text-sm transition-colors ${
                  isActive ? 'bg-white text-mira-ink shadow-soft' : 'text-slate-600 hover:bg-white/60 hover:text-mira-ink'
                }`
              }
            >
              {t.title}
            </NavLink>
          ))
        )}
      </div>

      {!hasPlan(me?.plan, 'pro') && (
        <Link
          to={nav.plans.to}
          className="group relative mt-2 overflow-hidden rounded-2xl bg-white p-3.5 pr-14 shadow-soft ring-1 ring-black/5 transition hover:ring-mira-ink/25"
        >
          <p className="text-sm font-semibold">Deixe a Luvela cuidar</p>
          <p className="mt-0.5 text-xs text-mira-muted">WhatsApp e rotinas chegando no Pro.</p>
          <span className="brand-gradient absolute inset-y-0 right-0 flex w-10 items-center justify-center text-white transition-all duration-300 ease-mira group-hover:w-12">
            <ArrowRight size={16} />
          </span>
        </Link>
      )}

      <AccountMenu />
    </div>
  )
}

const menuMotion = {
  initial: { opacity: 0, y: 6, scale: 0.98 },
  animate: { opacity: 1, y: 0, scale: 1, transition: { duration: 0.2, ease: EASE } },
  exit: { opacity: 0, y: 4, scale: 0.98, transition: { duration: 0.15, ease: EASE } },
}

/**
 * O rodapé da conta: avatar, nome e plano num botão que abre um menu pequeno com Planos, Privacidade e segurança e
 * Sair (os mesmos itens da folha "Mais" do celular). Fecha com Esc, com um toque fora ou ao escolher um item.
 */
function AccountMenu() {
  const { me, signOut } = useStore()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  const menuId = useId()
  const initial = me?.user.name.trim()[0]?.toUpperCase() ?? '?'

  useEffect(() => {
    if (!open) return
    const onPointer = (e: PointerEvent) => {
      if (!box.current?.contains(e.target as Node)) setOpen(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      setOpen(false)
      // Quem estava no menu volta para o botão que abriu (quem estava em outro lugar fica onde está).
      if (box.current?.contains(document.activeElement)) button.current?.focus()
    }
    document.addEventListener('pointerdown', onPointer)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('pointerdown', onPointer)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  const item =
    'flex min-h-11 w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-left text-sm font-medium transition-colors'
  const plan = `Plano ${planNames[me?.plan ?? 'free']}`

  return (
    // O menu abre por cima do botão, mas vem depois dele no código: o Tab entra direto nele.
    <div ref={box} className="relative mt-3">
      <button
        ref={button}
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        className="flex min-h-12 w-full items-center gap-2 rounded-xl px-1 py-1 text-left transition-colors hover:bg-white/60"
      >
        <span
          aria-hidden="true"
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-mira-ink text-sm font-semibold text-white"
        >
          {initial}
        </span>
        {/* O nome do botão é o que está escrito nele (WCAG 2.5.3); "Sua conta:" e a vírgula são só para o leitor de tela. */}
        <span className="min-w-0 flex-1">
          <span className="sr-only">Sua conta:</span> <span className="block truncate text-sm font-semibold">{me?.user.name}</span>
          <span className="sr-only">,</span> <span className="block text-xs text-mira-muted">{plan}</span>
        </span>
        <ChevronUp
          size={16}
          aria-hidden="true"
          className={`shrink-0 text-slate-500 transition-transform duration-200 ease-mira ${open ? '' : 'rotate-180'}`}
        />
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            id={menuId}
            {...menuMotion}
            className="absolute inset-x-0 bottom-full z-20 mb-2 origin-bottom rounded-2xl bg-white p-1.5 shadow-float ring-1 ring-black/5"
          >
            <ul aria-label="Sua conta">
              {accountNav.map(({ to, label, icon: Icon }) => (
                <li key={to}>
                  <NavLink
                    to={to}
                    onClick={() => setOpen(false)}
                    className={({ isActive }) =>
                      `${item} ${isActive ? 'bg-mira-ink/[.06] font-semibold text-mira-ink' : 'text-mira-ink hover:bg-slate-50'}`
                    }
                  >
                    <Icon size={17} strokeWidth={1.9} aria-hidden="true" />
                    {label}
                  </NavLink>
                </li>
              ))}
              <li>
                <button
                  type="button"
                  onClick={() => {
                    setOpen(false)
                    void signOut()
                  }}
                  className={`${item} text-red-700 hover:bg-red-50`}
                >
                  <LogOut size={17} strokeWidth={1.9} aria-hidden="true" />
                  Sair
                </button>
              </li>
            </ul>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
