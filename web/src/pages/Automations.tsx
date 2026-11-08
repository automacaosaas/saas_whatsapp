import { Clock, Zap } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { PromptBox } from '../components/PromptBox'
import { PageHeader, Toggle } from '../components/ui'
import { useStore } from '../lib/store'

export function Automations() {
  const { state, toggleAutomation, createThread } = useStore()
  const navigate = useNavigate()

  return (
    <div className="scrollbar-thin h-full overflow-y-auto">
      <div className="mx-auto max-w-3xl px-5 py-8">
        <PageHeader
          title="Automações"
          subtitle="Rotinas que o agente cumpre sozinho. Para criar uma, é só descrever o que você quer."
        />

        <PromptBox compact onSubmit={(text) => navigate(`/chat/${createThread(text)}`)} />

        <div className="mt-6 space-y-3">
          {state.automations.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-neutral-300 p-8 text-center">
              <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-neutral-100 text-neutral-400">
                <Zap size={22} />
              </span>
              <p className="mt-3 font-medium">Nenhuma automação ainda</p>
              <p className="mt-1 text-sm text-neutral-500">
                Tente: “cobre quem está atrasado todo dia 5” ou “lembre os clientes 1 dia antes”.
              </p>
            </div>
          ) : (
            state.automations.map((a) => (
              <div key={a.id} className="flex items-start gap-4 rounded-2xl p-4 ring-1 ring-black/10">
                <span
                  className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                    a.active ? 'bg-emerald-50 text-emerald-600' : 'bg-neutral-100 text-neutral-400'
                  }`}
                >
                  <Zap size={19} />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="font-medium">{a.title}</p>
                  <p className="mt-0.5 text-sm text-neutral-500">{a.description}</p>
                  <p className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-neutral-500">
                    <span className="flex items-center gap-1">
                      <Clock size={12} /> {a.schedule}
                    </span>
                    <span>{a.channel}</span>
                    <span className={a.active ? 'text-emerald-600' : ''}>{a.active ? 'Ativa' : 'Pausada'}</span>
                  </p>
                </div>
                <Toggle on={a.active} onChange={() => toggleAutomation(a.id)} label={`Ativar ${a.title}`} />
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  )
}
