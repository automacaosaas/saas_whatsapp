import { Check, Lock, ShieldCheck, X } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ConnectorIcon, PageHeader, permissionLabels } from '../components/ui'
import { useStore } from '../lib/store'
import type { Connector, PermissionLevel } from '../lib/types'

export function Connectors() {
  const { me, connectors, setConnection } = useStore()
  const [open, setOpen] = useState<Connector | null>(null)
  const [error, setError] = useState('')
  const isPro = me?.plan === 'pro'

  const disconnect = async (c: Connector) => {
    setError('')
    try {
      await setConnection(c.id, false, c.permission)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Algo deu errado.')
    }
  }

  return (
    <div className="scrollbar-thin h-full overflow-y-auto">
      <div className="mx-auto max-w-4xl px-5 py-8">
        <PageHeader
          title="Conectores"
          subtitle="Cada ferramenta conectada alimenta uma camada do cérebro da sua empresa. Você decide o que o agente pode fazer em cada uma."
        />

        {error && (
          <p role="alert" className="mb-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </p>
        )}

        <div className="grid gap-3 sm:grid-cols-2">
          {connectors.map((c) => {
            const locked = c.proOnly && !isPro
            return (
              <div key={c.id} className="flex flex-col rounded-2xl p-4 ring-1 ring-black/10">
                <div className="flex items-start gap-3">
                  <ConnectorIcon id={c.id} />
                  <div className="min-w-0 flex-1">
                    <p className="flex items-center gap-2 font-medium">
                      {c.name}
                      {c.connected && (
                        <span className="flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
                          <Check size={12} /> Conectado
                        </span>
                      )}
                    </p>
                    <p className="mt-1 text-sm leading-relaxed text-neutral-500">{c.description}</p>
                  </div>
                </div>
                <div className="mt-4 flex items-center justify-between gap-2 border-t border-neutral-100 pt-3">
                  <span className="text-xs text-neutral-500">
                    {c.connected ? permissionLabels[c.permission].label : `Alimenta: ${c.feeds}`}
                  </span>
                  {c.comingSoon ? (
                    <span className="rounded-full bg-neutral-100 px-3 py-1.5 text-xs font-medium text-neutral-500">Em breve</span>
                  ) : c.connected ? (
                    <span className="flex gap-1">
                      <button
                        type="button"
                        onClick={() => setOpen(c)}
                        className="rounded-full px-3 py-1.5 text-sm font-medium text-neutral-700 hover:bg-neutral-100"
                      >
                        Permissões
                      </button>
                      <button
                        type="button"
                        onClick={() => disconnect(c)}
                        className="rounded-full px-3 py-1.5 text-sm font-medium text-rose-600 hover:bg-rose-50"
                      >
                        Desconectar
                      </button>
                    </span>
                  ) : locked ? (
                    <Link
                      to="/planos"
                      className="flex items-center gap-1.5 rounded-full bg-neutral-100 px-3.5 py-1.5 text-sm font-medium text-neutral-700"
                    >
                      <Lock size={13} /> Pro
                    </Link>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setOpen(c)}
                      className="rounded-full bg-neutral-900 px-4 py-1.5 text-sm font-medium text-white"
                    >
                      Conectar
                    </button>
                  )}
                </div>
              </div>
            )
          })}
        </div>

        <p className="mt-6 flex items-start gap-2 rounded-2xl bg-neutral-50 p-4 text-sm text-neutral-600">
          <ShieldCheck size={18} className="mt-0.5 shrink-0 text-emerald-600" />
          Você pode mudar as permissões ou desconectar a qualquer momento. Tudo o que o agente faz fica registrado no
          histórico.
        </p>
      </div>

      {open && <ConnectDialog connector={open} onClose={() => setOpen(null)} />}
    </div>
  )
}

function ConnectDialog({ connector, onClose }: { connector: Connector; onClose: () => void }) {
  const { setConnection } = useStore()
  const [level, setLevel] = useState<PermissionLevel>(connector.permission)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const levels = Object.keys(permissionLabels) as PermissionLevel[]

  const save = async () => {
    setBusy(true)
    setError('')
    try {
      await setConnection(connector.id, true, level)
      onClose()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Algo deu errado.')
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/30 p-0 sm:items-center sm:p-4" onClick={onClose}>
      <div
        className="w-full max-w-md animate-fade-up rounded-t-3xl bg-white p-6 shadow-float sm:rounded-3xl"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label={`Conectar ${connector.name}`}
      >
        <div className="flex items-start justify-between">
          <ConnectorIcon id={connector.id} />
          <button type="button" onClick={onClose} className="rounded-lg p-1.5 text-neutral-400 hover:bg-neutral-100" aria-label="Fechar">
            <X size={18} />
          </button>
        </div>
        <h2 className="mt-4 text-lg font-semibold">Conectar {connector.name}</h2>
        <p className="mt-1 text-sm text-neutral-500">O que o agente pode fazer aqui?</p>

        <div className="mt-4 space-y-2">
          {levels.map((l) => (
            <label
              key={l}
              className={`flex cursor-pointer gap-3 rounded-2xl p-3 ring-1 transition ${
                level === l ? 'bg-neutral-50 ring-neutral-900' : 'ring-black/10 hover:bg-neutral-50'
              }`}
            >
              <input
                type="radio"
                name="level"
                checked={level === l}
                onChange={() => setLevel(l)}
                className="mt-1 accent-neutral-900"
              />
              <span>
                <span className="block text-sm font-medium">{permissionLabels[l].label}</span>
                <span className="block text-xs text-neutral-500">{permissionLabels[l].hint}</span>
              </span>
            </label>
          ))}
        </div>

        {error && (
          <p role="alert" className="mt-4 rounded-xl bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
            {error}
          </p>
        )}

        <button
          type="button"
          onClick={save}
          disabled={busy}
          className="mt-5 w-full rounded-full bg-neutral-900 py-3 text-sm font-medium text-white disabled:bg-neutral-400"
        >
          {connector.connected ? 'Salvar permissões' : `Autorizar ${connector.name}`}
        </button>
        <p className="mt-3 text-center text-xs text-neutral-400">
          Por enquanto isso registra a permissão. A autorização real com {connector.name} vem na próxima etapa.
        </p>
      </div>
    </div>
  )
}
