import { ArrowRight, Check, Zap } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { PromptBox } from '../components/PromptBox'
import { Avatar, ConnectorIcon } from '../components/ui'
import { useStore } from '../lib/store'

const suggestions = [
  'Leia meu site e monte o cérebro da empresa',
  'Cobre quem está atrasado todo dia 5',
  'Lembre os clientes 1 dia antes do horário',
  'Responda as avaliações do Google',
]

type Tab = 'conversas' | 'automacoes' | 'conectores'

export function Home() {
  const { state, createThread } = useStore()
  const navigate = useNavigate()
  const [tab, setTab] = useState<Tab>('conversas')
  const firstName = state.user?.name.split(' ')[0] ?? ''
  const connected = state.connectors.filter((c) => c.connected).length

  const start = (text: string) => navigate(`/chat/${createThread(text)}`)

  const tabs: { id: Tab; label: string; to: string }[] = [
    { id: 'conversas', label: 'Conversas', to: '/conversas' },
    { id: 'automacoes', label: 'Automações', to: '/automacoes' },
    { id: 'conectores', label: 'Conectores', to: '/conectores' },
  ]

  return (
    <div className="scrollbar-thin flex h-full flex-col overflow-y-auto">
      <section className="flex flex-1 flex-col items-center px-4 pb-16 pt-8 sm:pt-12">
        <Link
          to="/conectores"
          className="flex items-center gap-2.5 rounded-full bg-white/90 py-1.5 pl-2 pr-4 text-sm font-medium shadow-soft ring-1 ring-black/5 backdrop-blur transition hover:bg-white"
        >
          <span className="flex -space-x-1.5">
            <ConnectorIcon id="whatsapp" size="sm" />
            <ConnectorIcon id="google_maps" size="sm" />
            <ConnectorIcon id="gmail" size="sm" />
          </span>
          {connected > 0 ? `${connected} ${connected === 1 ? 'ferramenta conectada' : 'ferramentas conectadas'}` : 'Conecte sua empresa'}
          <ArrowRight size={16} />
        </Link>

        <h1 className="mt-12 text-center text-[32px] font-semibold leading-tight tracking-tight sm:mt-16 sm:text-[40px]">
          Tem uma tarefa, {firstName}?
        </h1>
        <p className="mt-2 text-center text-[15px] text-neutral-700 sm:text-base">
          Conecte sua empresa ou deixe o agente cuidar dela.
        </p>

        <div className="mt-8 w-full max-w-2xl">
          <PromptBox onSubmit={start} autoFocus />
          <div className="mt-4 flex flex-wrap justify-center gap-2">
            {suggestions.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => start(s)}
                className="rounded-full bg-white/60 px-3.5 py-1.5 text-sm text-neutral-800 ring-1 ring-white/70 backdrop-blur transition hover:bg-white/90"
              >
                {s}
              </button>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto w-full max-w-5xl px-2 sm:px-4">
        <div className="rounded-t-3xl bg-neutral-50 p-4 shadow-float sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex rounded-full bg-white p-1 ring-1 ring-black/5">
              {tabs.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setTab(t.id)}
                  className={`rounded-full px-3.5 py-1.5 text-sm transition ${
                    tab === t.id ? 'bg-neutral-100 font-medium ring-1 ring-black/10' : 'text-neutral-500 hover:text-neutral-800'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
            <Link to={tabs.find((t) => t.id === tab)!.to} className="flex items-center gap-1 text-sm font-medium">
              Ver tudo <ArrowRight size={15} />
            </Link>
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {tab === 'conversas' &&
              state.conversations.map((c) => (
                <Link
                  key={c.id}
                  to={`/conversas?c=${c.id}`}
                  className="flex gap-3 rounded-2xl bg-white p-3.5 ring-1 ring-black/5 transition hover:shadow-soft"
                >
                  <Avatar name={c.name} color={c.color} />
                  <span className="min-w-0 flex-1">
                    <span className="flex items-center justify-between gap-2">
                      <span className="truncate text-sm font-medium">{c.name}</span>
                      <span className={`shrink-0 text-xs ${c.control === 'agent' ? 'text-emerald-600' : 'text-amber-600'}`}>
                        {c.control === 'agent' ? 'Agente' : 'Você'}
                      </span>
                    </span>
                    <span className="mt-0.5 block truncate text-sm text-neutral-500">{c.messages.at(-1)?.text}</span>
                  </span>
                </Link>
              ))}

            {tab === 'automacoes' &&
              (state.automations.length === 0 ? (
                <EmptyCard text="Nenhuma automação ainda. Descreva uma no campo acima." />
              ) : (
                state.automations.map((a) => (
                  <Link key={a.id} to="/automacoes" className="rounded-2xl bg-white p-3.5 ring-1 ring-black/5 hover:shadow-soft">
                    <span className="flex items-center gap-2 text-sm font-medium">
                      <Zap size={15} className={a.active ? 'text-emerald-600' : 'text-neutral-400'} />
                      {a.title}
                    </span>
                    <span className="mt-1 block text-sm text-neutral-500">{a.schedule}</span>
                  </Link>
                ))
              ))}

            {tab === 'conectores' &&
              state.connectors
                .filter((c) => !c.comingSoon)
                .map((c) => (
                  <Link
                    key={c.id}
                    to="/conectores"
                    className="flex items-center gap-3 rounded-2xl bg-white p-3.5 ring-1 ring-black/5 hover:shadow-soft"
                  >
                    <ConnectorIcon id={c.id} />
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium">{c.name}</span>
                      <span className="block text-sm text-neutral-500">{c.connected ? 'Conectado' : 'Não conectado'}</span>
                    </span>
                    {c.connected && <Check size={18} className="text-emerald-600" />}
                  </Link>
                ))}
          </div>
        </div>
      </section>
    </div>
  )
}

function EmptyCard({ text }: { text: string }) {
  return (
    <p className="rounded-2xl border border-dashed border-neutral-300 p-4 text-sm text-neutral-500 sm:col-span-2 lg:col-span-3">
      {text}
    </p>
  )
}
