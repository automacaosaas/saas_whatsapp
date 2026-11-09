import { useId, useState } from 'react'
import { permissionLabels } from '../lib/permissions'
import { useStore } from '../lib/store'
import type { Connector, PermissionLevel } from '../lib/types'
import { Sheet } from './Sheet'
import { ConnectorIcon, ErrorAlert } from './ui'

/** O que a folha salvou no servidor. */
export interface ConnectResult {
  connector: Connector
  level: PermissionLevel
  /** A ferramenta não estava conectada e passou a estar; `false` quando só a permissão mudou. */
  connectedNow: boolean
}

interface FormProps {
  connector: Connector
  /** O servidor salvou e a loja já tem as conexões novas. Quem chama fecha a folha. */
  onSaved: (result: ConnectResult) => void
  /** Ferramenta já conectada: mostra um "Desconectar" discreto no fim. Quem chama confirma antes de desligar. */
  onDisconnect?: () => void
}

const LEVELS = Object.keys(permissionLabels) as PermissionLevel[]

/** Já conectada, a folha é para mudar as permissões; senão, para conectar. */
const titleFor = (c: Connector) => (c.connected ? `${c.name} · Permissões` : `Conectar ${c.name}`)

/** O que conectar faz hoje. Ainda não há ligação de verdade com as ferramentas: só a permissão fica guardada. */
const noteFor = (c: Connector) =>
  c.id === 'site'
    ? 'Por enquanto eu só guardo a permissão. Para eu ler o seu site, me passe o link no Cérebro.'
    : `Por enquanto eu só guardo a permissão. A ligação de verdade com ${c.name} vem depois.`

/** Escolher o que a Mira pode fazer numa ferramenta e conectar (ou salvar a permissão nova). */
export function ConnectForm({ connector, onSaved, onDisconnect }: FormProps) {
  const { setConnection } = useStore()
  const group = useId()
  const [level, setLevel] = useState<PermissionLevel>(connector.permission)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<Error | null>(null)

  const save = async () => {
    setBusy(true)
    setError(null)
    try {
      await setConnection(connector.id, true, level)
      // Continua ocupado: a folha fecha em seguida e não pisca o botão de novo na saída.
      onSaved({ connector, level, connectedNow: !connector.connected })
    } catch (err) {
      setError(err instanceof Error ? err : new Error('Algo deu errado. Tente de novo.'))
      setBusy(false)
    }
  }

  return (
    <div>
      <h2 className="mt-3 text-lg font-semibold tracking-tight">{titleFor(connector)}</h2>
      <p className="mt-1 text-sm text-mira-muted">O que eu posso fazer aqui?</p>

      <div className="mt-4 space-y-2" role="radiogroup" aria-label="Permissão">
        {LEVELS.map((l) => (
          <label
            key={l}
            className={`flex cursor-pointer gap-3 rounded-2xl p-3 ring-1 transition ${
              level === l ? 'bg-mira-blue/5 ring-2 ring-mira-blue' : 'ring-slate-200 hover:bg-slate-50'
            }`}
          >
            <input
              type="radio"
              name={group}
              checked={level === l}
              onChange={() => setLevel(l)}
              className="mt-1 accent-mira-blue"
            />
            <span>
              <span className="block text-sm font-semibold">{permissionLabels[l].label}</span>
              <span className="block text-xs text-mira-muted">{permissionLabels[l].hint}</span>
            </span>
          </label>
        ))}
      </div>

      {error && <ErrorAlert error={error} className="mt-4" />}

      <button type="button" onClick={() => void save()} disabled={busy} className="btn-primary mt-5 min-h-11 w-full py-3 text-sm">
        {busy ? 'Salvando…' : connector.connected ? 'Salvar permissões' : `Autorizar ${connector.name}`}
      </button>
      <p className="mt-3 text-center text-xs text-mira-muted">{noteFor(connector)}</p>

      {connector.connected && onDisconnect && (
        <div className="mt-4 flex justify-center border-t border-slate-100 pt-3">
          <button
            type="button"
            onClick={onDisconnect}
            disabled={busy}
            className="inline-flex min-h-11 items-center rounded-full px-4 text-sm font-medium text-red-700 transition-colors hover:bg-red-50 disabled:text-slate-400"
          >
            Desconectar
          </button>
        </div>
      )}
    </div>
  )
}

interface SheetProps extends Omit<FormProps, 'connector'> {
  open: boolean
  /** Use dados que continuam lá depois de fechar (uma cópia da hora em que abriu), para a saída animada. */
  connector: Connector | null
  onClose: () => void
}

/**
 * A folha de conectar uma ferramenta, ou de mudar as permissões de uma já conectada.
 * Serve para Conexões e para qualquer tela que peça uma conexão sem sair dela (por exemplo, o chat).
 */
export function ConnectSheet({ open, connector, onClose, onSaved, onDisconnect }: SheetProps) {
  return (
    <Sheet
      open={open}
      onClose={onClose}
      title={connector ? titleFor(connector) : ''}
      heading={connector && <ConnectorIcon id={connector.id} />}
    >
      {connector && <ConnectForm key={connector.id} connector={connector} onSaved={onSaved} onDisconnect={onDisconnect} />}
    </Sheet>
  )
}
