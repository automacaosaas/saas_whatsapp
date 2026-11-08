import { Brain, ChevronDown, LogOut, Menu, MessagesSquare, Plug, SquarePen, X, Zap } from 'lucide-react'
import { useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { useStore } from '../lib/store'
import { Logo } from './ui'

const nav = [
  { to: '/', label: 'Novo', icon: SquarePen, end: true },
  { to: '/conversas', label: 'Conversas', icon: MessagesSquare },
  { to: '/conectores', label: 'Conectores', icon: Plug },
  { to: '/cerebro', label: 'Cérebro', icon: Brain },
  { to: '/automacoes', label: 'Automações', icon: Zap },
]

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { state, signOut } = useStore()
  const unread = state.conversations.reduce((n, c) => n + c.unread, 0)
  const initial = state.user?.name.trim()[0]?.toUpperCase() ?? '?'

  return (
    <div className="flex h-full flex-col gap-1 px-3 py-4">
      <div className="mb-3 px-2">
        <Logo />
      </div>

      <button
        type="button"
        className="mb-2 flex w-full items-center gap-2.5 rounded-xl bg-white px-2.5 py-2 text-left shadow-soft ring-1 ring-black/5"
      >
        <span className="brand-gradient flex h-7 w-7 items-center justify-center rounded-lg text-xs font-bold text-white">
          {state.company?.name[0]?.toUpperCase() ?? 'E'}
        </span>
        <span className="min-w-0 flex-1 truncate text-sm font-medium">{state.company?.name ?? 'Sua empresa'}</span>
        <ChevronDown size={16} className="text-neutral-400" />
      </button>

      <nav className="flex flex-col gap-0.5">
        {nav.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onNavigate}
            className={({ isActive }) =>
              `flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-[15px] transition ${
                isActive ? 'bg-neutral-200/70 font-medium text-neutral-900' : 'text-neutral-600 hover:bg-neutral-200/40'
              }`
            }
          >
            <Icon size={18} strokeWidth={1.9} />
            <span className="flex-1">{label}</span>
            {label === 'Conversas' && unread > 0 && (
              <span className="rounded-full bg-emerald-500 px-1.5 text-xs font-semibold text-white">{unread}</span>
            )}
          </NavLink>
        ))}
      </nav>

      <p className="mt-5 px-2.5 text-xs font-medium text-neutral-400">Chats recentes</p>
      <div className="scrollbar-thin -mx-1 flex-1 overflow-y-auto px-1">
        {state.threads.length === 0 ? (
          <p className="px-2.5 py-1.5 text-sm text-neutral-400">Nenhum chat ainda</p>
        ) : (
          state.threads.slice(0, 12).map((t) => (
            <NavLink
              key={t.id}
              to={`/chat/${t.id}`}
              onClick={onNavigate}
              className={({ isActive }) =>
                `block truncate rounded-lg px-2.5 py-1.5 text-sm ${
                  isActive ? 'bg-neutral-200/70 text-neutral-900' : 'text-neutral-600 hover:bg-neutral-200/40'
                }`
              }
            >
              {t.title}
            </NavLink>
          ))
        )}
      </div>

      {state.plan === 'free' && (
        <Link
          to="/planos"
          onClick={onNavigate}
          className="group relative mt-2 overflow-hidden rounded-2xl bg-white p-3.5 pr-16 shadow-soft ring-1 ring-black/5"
        >
          <p className="text-sm font-semibold">Deixe o agente cuidar</p>
          <p className="mt-0.5 text-xs text-neutral-500">Conecte o WhatsApp e ative as automações.</p>
          <span className="brand-gradient absolute bottom-0 right-0 top-0 w-12 transition group-hover:w-14" />
        </Link>
      )}

      <div className="mt-2 flex items-center gap-2 px-1">
        <span className="flex h-8 w-8 items-center justify-center rounded-full bg-neutral-900 text-sm font-semibold text-white">
          {initial}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-medium">{state.user?.name}</span>
          <span className="block text-xs text-neutral-500">{state.plan === 'pro' ? 'Plano Pro' : 'Plano grátis'}</span>
        </span>
        <button
          type="button"
          onClick={signOut}
          className="rounded-lg p-2 text-neutral-400 hover:bg-neutral-200/60 hover:text-neutral-700"
          aria-label="Sair"
          title="Sair"
        >
          <LogOut size={16} />
        </button>
      </div>
    </div>
  )
}

export function AppLayout() {
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  const isHome = pathname === '/'

  return (
    <div className="flex h-full bg-neutral-100">
      <aside className="hidden w-64 shrink-0 md:block">
        <Sidebar />
      </aside>

      {open && (
        <div className="fixed inset-0 z-40 md:hidden">
          <button type="button" className="absolute inset-0 bg-black/30" onClick={() => setOpen(false)} aria-label="Fechar menu" />
          <aside className="absolute inset-y-0 left-0 w-72 bg-neutral-100 shadow-xl">
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="absolute right-3 top-4 rounded-lg p-1.5 text-neutral-500 hover:bg-neutral-200"
              aria-label="Fechar menu"
            >
              <X size={18} />
            </button>
            <Sidebar onNavigate={() => setOpen(false)} />
          </aside>
        </div>
      )}

      <main className="flex min-w-0 flex-1 flex-col md:py-2 md:pr-2">
        <div className="flex items-center gap-3 px-4 py-3 md:hidden">
          <button type="button" onClick={() => setOpen(true)} className="rounded-lg p-1.5 hover:bg-neutral-200" aria-label="Abrir menu">
            <Menu size={20} />
          </button>
          <Logo size={24} />
        </div>
        <div
          className={`relative min-h-0 flex-1 overflow-hidden md:rounded-3xl ${
            isHome ? 'hero-gradient' : 'bg-white md:shadow-soft md:ring-1 md:ring-black/5'
          }`}
        >
          <Outlet />
        </div>
      </main>
    </div>
  )
}
