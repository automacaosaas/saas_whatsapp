import { Check, CircleCheck, ShieldCheck } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Confirm } from '../components/Confirm'
import { ConnectSheet } from '../components/ConnectForm'
import type { ConnectResult } from '../components/ConnectForm'
import { Stagger, StaggerItem } from '../components/Stagger'
import { ConnectorIcon, ErrorAlert, PageHeader } from '../components/ui'
import { permissionLabels } from '../lib/permissions'
import { hasPlan } from '../lib/plans'
import { useStore } from '../lib/store'
import type { Connector, ConnectorId } from '../lib/types'
import { useMiraScreen } from '../lib/useMiraScreen'

const card = 'flex flex-col rounded-2xl p-4 ring-1 ring-black/10 transition-shadow duration-200 hover:shadow-soft'
const groupTitle = 'mb-3 text-sm font-semibold text-mira-muted'

/** "A", "A e B", "A, B e C". */
const joinNames = (names: string[]) =>
  names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} e ${names[names.length - 1]}`

/** Recibo da última mudança, mostrado no cartão da ferramenta. */
interface Receipt {
  id: ConnectorId
  text: string
}

/**
 * Conexões em dois grupos: as conectadas primeiro (uma ação só, "Ajustar") e depois as que faltam, com as do Pro e as
 * que chegam em breve por último. Desconectar fica dentro da folha, atrás de uma confirmação.
 */
export function Connectors() {
  const { me, connectors, setConnection } = useStore()
  // A ferramenta escolhida fica guardada depois de fechar, para a folha sair animada com o conteúdo.
  const [selected, setSelected] = useState<Connector | null>(null)
  const [sheetOpen, setSheetOpen] = useState(false)
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [disconnecting, setDisconnecting] = useState(false)
  const [disconnectError, setDisconnectError] = useState<Error | null>(null)
  const [receipt, setReceipt] = useState<Receipt | null>(null)
  const receiptLine = useRef<HTMLParagraphElement>(null)
  const connectedTitle = useId()
  const availableTitle = useId()
  const isPro = hasPlan(me?.plan, 'pro')
  // Com a folha de uma ferramenta aberta, a Luvela sabe qual é (o servidor confere o id).
  useMiraScreen(sheetOpen && selected ? { screen: 'conexoes', entityType: 'connector', entityId: selected.id } : 'conexoes')

  // Depois de conectar, salvar ou desconectar, o foco vai para o recibo, no cartão (que pode ter mudado de grupo).
  useEffect(() => {
    receiptLine.current?.focus()
  }, [receipt])

  const connected = connectors.filter((c) => c.connected)
  const waiting = connectors.filter((c) => !c.connected)
  const available = waiting.filter((c) => !c.comingSoon && !(c.proOnly && !isPro))
  const locked = waiting.filter((c) => !c.comingSoon && c.proOnly && !isPro)
  const soon = waiting.filter((c) => c.comingSoon)

  const openSheet = (c: Connector) => {
    setSelected(c)
    setSheetOpen(true)
  }

  const saved = ({ connector, level, connectedNow }: ConnectResult) => {
    // O nome do nível não quebra no meio da linha ("“Agir com aprovação”" fica inteiro).
    const label = permissionLabels[level].label.replace(/ /g, '\u00a0')
    setReceipt({
      id: connector.id,
      text: connectedNow
        ? `Pronto! Guardei a permissão “${label}” para ${connector.name}.`
        : `Pronto! Salvei a permissão “${label}”.`,
    })
    setSheetOpen(false)
  }

  // A folha fecha antes da confirmação abrir: uma folha por vez.
  const askDisconnect = () => {
    setDisconnectError(null)
    setSheetOpen(false)
    setConfirmOpen(true)
  }

  const disconnect = async () => {
    if (!selected) return
    setDisconnecting(true)
    setDisconnectError(null)
    try {
      await setConnection(selected.id, false, selected.permission)
      setReceipt({ id: selected.id, text: 'Pronto! Desconectei. Quando quiser, é só conectar de novo.' })
      setConfirmOpen(false)
    } catch (err) {
      setDisconnectError(err instanceof Error ? err : new Error('Algo deu errado. Tente de novo.'))
    } finally {
      setDisconnecting(false)
    }
  }

  const receiptFor = (c: Connector) =>
    receipt?.id === c.id && (
      <p
        ref={receiptLine}
        role="status"
        tabIndex={-1}
        className="mt-3 flex items-start gap-2 text-sm text-emerald-700 focus:outline-none"
      >
        <CircleCheck size={16} aria-hidden="true" className="mt-0.5 shrink-0" />
        {receipt.text}
      </p>
    )

  return (
    <div className="scrollbar-thin h-full overflow-y-auto">
      {/* Espaço embaixo para o fim da tela rolar para cima da Íris, que flutua no canto. */}
      <div className="mx-auto max-w-4xl px-5 pb-28 pt-8">
        <PageHeader
          title="Conexões"
          subtitle="Você decide a que ferramentas eu fico ligada e o que eu posso fazer em cada uma."
        />

        {connectors.length > 0 && (
          <div className="space-y-8">
            <section aria-labelledby={connectedTitle}>
              <h2 id={connectedTitle} className={groupTitle}>
                Conectadas
              </h2>
              {connected.length === 0 ? (
                <p className="rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-mira-muted">
                  Ainda não estou ligada a nenhuma ferramenta.
                  {available[0]?.id === 'site' && ' Comece pelo seu site, logo abaixo.'}
                </p>
              ) : (
                <Stagger className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {connected.map((c) => (
                    <StaggerItem key={c.id} className={card}>
                      <div className="flex items-start gap-3">
                        <ConnectorIcon id={c.id} />
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                            <h3 className="font-semibold">{c.name}</h3>
                            <span className="flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
                              <Check size={12} aria-hidden="true" /> Autorizado
                            </span>
                          </div>
                          <p className="mt-1 text-sm text-mira-muted">Permissão: {permissionLabels[c.permission].label}</p>
                        </div>
                        <button
                          type="button"
                          onClick={() => openSheet(c)}
                          className="-mr-1 min-h-11 shrink-0 rounded-full px-3 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-100 hover:text-mira-ink"
                        >
                          Ajustar <span className="sr-only">{c.name}</span>
                        </button>
                      </div>
                      {receiptFor(c)}
                    </StaggerItem>
                  ))}
                </Stagger>
              )}
            </section>

            {waiting.length > 0 && (
              <section aria-labelledby={availableTitle}>
                <h2 id={availableTitle} className={groupTitle}>
                  Para conectar
                </h2>
                <Stagger className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {available.map((c, i) => (
                    <ToolCard key={c.id} connector={c} receipt={receiptFor(c)}>
                      {/* Uma ação forte por tela: só a próxima ferramenta leva o botão escuro. */}
                      <button
                        type="button"
                        onClick={() => openSheet(c)}
                        className={`${i === 0 ? 'btn-primary' : 'btn-secondary'} min-h-11 shrink-0 px-4 text-sm`}
                      >
                        Conectar <span className="sr-only">{c.name}</span>
                      </button>
                    </ToolCard>
                  ))}

                  {locked.length > 0 && (
                    <StaggerItem className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-mira-bg px-4 py-3 sm:col-span-2">
                      <p className="text-sm text-slate-700">No Pro, você também conecta {joinNames(locked.map((c) => c.name))}.</p>
                      <Link to="/planos?plano=pro" className="btn-secondary min-h-11 shrink-0 px-4 text-sm">
                        Conhecer o Pro
                      </Link>
                    </StaggerItem>
                  )}
                  {locked.map((c) => (
                    <ToolCard key={c.id} connector={c} receipt={receiptFor(c)} />
                  ))}

                  {soon.map((c) => (
                    <ToolCard key={c.id} connector={c} receipt={receiptFor(c)} soon />
                  ))}
                </Stagger>
              </section>
            )}
          </div>
        )}

        <p className="mt-8 flex items-start gap-2 rounded-2xl bg-mira-bg p-4 text-sm text-slate-600">
          <ShieldCheck size={18} aria-hidden="true" className="mt-0.5 shrink-0 text-emerald-600" />
          Você pode mudar as permissões ou desconectar a qualquer momento. As mudanças nas conexões e o que eu ativo
          ficam registrados no histórico.
        </p>
      </div>

      <ConnectSheet
        open={sheetOpen}
        connector={selected}
        onClose={() => setSheetOpen(false)}
        onSaved={saved}
        onDisconnect={askDisconnect}
      />

      <Confirm
        open={confirmOpen}
        title={selected ? `Desconectar ${selected.name}?` : ''}
        confirmLabel="Desconectar"
        busyLabel="Desconectando…"
        busy={disconnecting}
        danger
        onConfirm={() => void disconnect()}
        onClose={() => setConfirmOpen(false)}
      >
        Eu deixo de contar com essa ferramenta. Você pode conectar de novo quando quiser, e a mudança fica no Histórico.
        {disconnectError && <ErrorAlert error={disconnectError} className="mt-3" />}
      </Confirm>
    </div>
  )
}

interface ToolCardProps {
  connector: Connector
  receipt: ReactNode
  /** Ainda não dá para conectar: o cartão fica curto, só com o "Em breve". */
  soon?: boolean
  children?: ReactNode
}

/** Ferramenta que ainda não está conectada: para que serve, o que alimenta no Cérebro e a ação (se houver). */
function ToolCard({ connector: c, receipt, soon, children }: ToolCardProps) {
  return (
    <StaggerItem className={card}>
      <div className="flex flex-1 items-start gap-3">
        <ConnectorIcon id={c.id} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <h3 className="font-semibold">{c.name}</h3>
            {soon && <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-mira-muted">Em breve</span>}
          </div>
          <p className="mt-1 text-sm leading-relaxed text-mira-muted">{c.description}</p>
        </div>
      </div>
      {!soon && (
        <div className="mt-4 flex min-h-11 items-center justify-between gap-2 border-t border-slate-100 pt-3">
          <span className="text-xs text-mira-muted">Alimenta: {c.feeds}</span>
          {children}
        </div>
      )}
      {receipt}
    </StaggerItem>
  )
}
