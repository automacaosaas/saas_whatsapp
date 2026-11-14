import {
  BadgeCheck,
  Building2,
  Check,
  CircleDollarSign,
  FileText,
  Globe,
  Link2,
  Loader2,
  MapPin,
  MessageSquareText,
  Pencil,
  Plug,
  Plus,
  Repeat,
  Sparkles,
  Users,
  Waypoints,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent, KeyboardEvent, Ref } from 'react'
import { createPortal } from 'react-dom'
import { Link, useSearchParams } from 'react-router-dom'
import { DocumentsMonth } from '../components/DocumentsMonth'
import { Sheet } from '../components/Sheet'
import { Stagger, StaggerItem } from '../components/Stagger'
import { Alert, ErrorAlert, PageHeader } from '../components/ui'
import { api, ApiError, isRateLimited } from '../lib/api'
import { gapLine, gapQuestion, useBrainGaps, useCompanyProfile, workspaceVersion } from '../lib/company'
import { siteReadLine } from '../lib/meter'
import { transition } from '../lib/motion'
import { useStore } from '../lib/store'
import { useMiraScreen } from '../lib/useMiraScreen'
import type {
  BrainFact,
  BrainGap,
  BrainLayer,
  Connector,
  LayerId,
  SegmentId,
  SegmentOption,
  TeachableLayerId,
} from '../lib/types'

const layerStyle: Record<LayerId, { icon: typeof Users; color: string }> = {
  identity: { icon: Building2, color: 'bg-blue-50 text-mira-blue' },
  channels: { icon: Waypoints, color: 'bg-emerald-50 text-emerald-600' },
  customers: { icon: Users, color: 'bg-sky-50 text-sky-600' },
  finance: { icon: CircleDollarSign, color: 'bg-violet-50 text-violet-700' },
  routines: { icon: Repeat, color: 'bg-teal-50 text-teal-600' },
}

const FACT_MAX = 500 // o mesmo tamanho que o servidor aceita
const ONE_AT_A_TIME = 'Uma informação por vez. Dá para corrigir ou apagar depois.'
// Verdade no servidor: respostas para clientes e carrosséis usam só Identidade, Canais e Financeiro.
const JUST_BETWEEN_US = 'Fica só entre nós: não uso isso nas respostas para clientes nem nos carrosséis.'

// O que eu pergunto em cada camada quando você quer me ensinar algo (o exemplo some quando você começa a escrever).
const teachPrompts: Record<TeachableLayerId, { label: string; example: string; hint: string }> = {
  identity: {
    label: 'O que eu devo saber sobre a empresa?',
    example: 'Ex.: Atendemos de segunda a sexta, das 8h às 18h.',
    hint: ONE_AT_A_TIME,
  },
  channels: {
    label: 'Por onde os clientes falam com vocês?',
    example: 'Ex.: Os clientes costumam chamar no WhatsApp.',
    hint: ONE_AT_A_TIME,
  },
  customers: {
    label: 'O que eu devo saber sobre seus clientes?',
    example: 'Ex.: A maioria chega por indicação.',
    hint: JUST_BETWEEN_US,
  },
  finance: {
    label: 'O que eu devo saber sobre preços e pagamentos?',
    example: 'Ex.: Aceitamos Pix e cartão em até 3x.',
    hint: ONE_AT_A_TIME,
  },
}

const isTeachable = (id: LayerId): id is TeachableLayerId => id !== 'routines'

const MONTHS = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']

/** "3 nov", ou "3 nov 2025" quando é de outro ano. */
function shortDate(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return ''
  const day = `${date.getDate()} ${MONTHS[date.getMonth()]}`
  return date.getFullYear() === new Date().getFullYear() ? day : `${day} ${date.getFullYear()}`
}

/** A conversa em que você me contou, quando a origem guarda ("thread:<id>/message:<id>"). */
function threadOf(item: BrainFact): string | null {
  const match = /^thread:([0-9a-f-]{36})(?:\/|$)/i.exec(item.sourceRef ?? '')
  return match ? match[1] : null
}

/** De onde eu aprendi e quando, em palavras: só o que a origem guardada no servidor garante. */
function origin(item: BrainFact, connectors: Connector[]): { icon: LucideIcon; text: string } {
  const date = shortDate(item.createdAt)
  const ref = item.sourceRef ?? ''
  const known: Record<string, [LucideIcon, string]> = {
    site: [Globe, 'Do seu site'],
    maps: [MapPin, 'Do Google Maps'],
    signup: [BadgeCheck, 'Do seu cadastro'],
    owner: [MessageSquareText, 'Você me contou'],
    owner_edit: [Pencil, 'Você corrigiu'],
    agent: [Repeat, 'De uma rotina que você aprovou'],
    document: [FileText, 'De uma nota fiscal'],
    connection: [Plug, 'De uma conexão'],
    inference: [Sparkles, 'Eu deduzi'],
  }
  let found = known[item.source]
  // Pelo cartão do chat ("/approved"): não saiu das suas palavras; você aprovou o texto que eu mostrei.
  if (item.source === 'owner' && threadOf(item) && ref.endsWith('/approved')) found = [MessageSquareText, 'Você aprovou no chat']
  else if (item.source === 'owner' && threadOf(item)) found = [MessageSquareText, 'Você me contou no chat']
  else if (item.source === 'owner' && ref.startsWith('document:')) found = [FileText, 'Você confirmou, de uma nota fiscal']
  else if (item.source === 'owner' && /^https?:\/\//i.test(ref)) found = [Globe, 'Você confirmou, do seu site']
  if (!found && item.source.startsWith('connector:')) {
    const name = connectors.find((c) => c.id === item.source.slice('connector:'.length))?.name
    found = [Plug, name ? `Da conexão ${name}` : 'De uma conexão']
  }
  if (!found) return { icon: BadgeCheck, text: date ? `Aprendi em ${date}` : 'Aprendi' }
  return { icon: found[0], text: date ? `${found[1]} · ${date}` : found[1] }
}

const asApiError = (err: unknown) => (err instanceof ApiError ? err : new ApiError(0, 'Algo deu errado. Tente de novo.'))

/** "Eu já sei disso" (409) e o limite de uso (429) não são falhas de quem pediu: tom calmo. */
function FactError({ error }: { error: ApiError }) {
  return (
    <Alert className="mt-3" tone={error.status === 409 || isRateLimited(error) ? 'wait' : 'error'}>
      {error.message}
    </Alert>
  )
}

/** Enter guarda (o fato é uma linha só); no meio de uma composição de acento, não. */
function submitOnEnter(e: KeyboardEvent<HTMLTextAreaElement>) {
  if (e.key !== 'Enter' || e.shiftKey || e.nativeEvent.isComposing) return
  e.preventDefault()
  e.currentTarget.form?.requestSubmit()
}

const field =
  'mt-2 w-full resize-none rounded-2xl bg-white px-3.5 py-3 text-[16px] leading-snug ring-1 ring-slate-200 transition placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-mira-blue'

const chip = 'rounded-lg bg-mira-bg px-2.5 py-1 text-sm text-slate-700 ring-1 ring-black/5 [overflow-wrap:anywhere]'
const proposalChip =
  'rounded-lg border border-dashed border-luvela-atencao-grafico bg-luvela-atencao-fundo px-2.5 py-1 text-sm text-luvela-atencao-texto [overflow-wrap:anywhere]'

/** A informação aberta na folha. O texto acompanha a correção: corrigir cria um fato novo, com outro id. */
interface Picked {
  layerId: LayerId
  id: string
  text: string
  proposal: boolean
  /** A última versão vista, para a folha sair animada com o conteúdo depois de apagar. */
  last: BrainFact
}

/** Uma pergunta minha (o que falta saber) ou "Ensinar" numa camada. */
type Teaching = { layer: BrainLayer; gap?: BrainGap }

export function Brain() {
  const { me, meter, brain, readSite, readingSite, reloadWorkspace } = useStore()
  const [url, setUrl] = useState(me?.company.site ?? '')
  const [reading, setReading] = useState(false)
  const [done, setDone] = useState<string | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [picked, setPicked] = useState<Picked | null>(null)
  const [opened, setOpened] = useState(0) // cada abertura da folha do fato é uma folha nova
  const [factOpen, setFactOpen] = useState(false)
  const [teaching, setTeaching] = useState<Teaching | null>(null)
  const [teachOpen, setTeachOpen] = useState(false)
  const [segmentOpen, setSegmentOpen] = useState(false)
  const [announce, setAnnounce] = useState('')
  const [search, setSearch] = useSearchParams()
  const teachButtons = useRef<Partial<Record<LayerId, HTMLButtonElement | null>>>({})
  const gapLineRef = useRef<HTMLDivElement>(null)
  const focusAfterClose = useRef<HTMLElement | null>(null)
  const version = workspaceVersion({ me, brain })
  const { profile, setSegment } = useCompanyProfile(version, me?.user.email)
  const { report } = useBrainGaps(`${version}|${profile?.segment ?? ''}`)
  const busy = reading || readingSite
  // Quanto ler o site usa do mês (a primeira leitura não conta; reler é do Pro), a partir da lua.
  const siteLine = meter ? siteReadLine(meter) : null
  const askedKey = search.get('contar')
  const topGap = report?.gaps[0] ?? null
  // Chamada daqui, a Luvela sabe qual informação está aberta (o servidor confere que ela é desta empresa).
  useMiraScreen(factOpen && picked ? { screen: 'cerebro', entityType: 'fact', entityId: picked.id } : 'cerebro')

  const openLayer = picked && brain.find((l) => l.id === picked.layerId)
  const pool = picked && openLayer ? ((picked.proposal ? openLayer.proposals : openLayer.items) ?? []) : []
  const openItem = picked && (pool.find((i) => i.id === picked.id) ?? pool.find((i) => i.text === picked.text) ?? picked.last)

  // Uma folha que fecha porque o que a abriu sumiu (apagar, recusar, responder a última pergunta) manda o foco para o
  // que ficou no lugar.
  useEffect(() => {
    if (factOpen || teachOpen || !focusAfterClose.current) return
    focusAfterClose.current.focus()
    focusAfterClose.current = null
  }, [factOpen, teachOpen])

  // "/cerebro?contar=hours.week" (dos Primeiros passos ou do cartão do que falta): abre a pergunta desse lugar.
  useEffect(() => {
    if (!askedKey || !report) return
    const gap = report.gaps.find((g) => g.key === askedKey)
    if (gap) {
      const layer = brain.find((l) => l.id === gap.layer)
      if (!layer) return // o Cérebro ainda está chegando (a página acabou de abrir): espera por ele
      setAnnounce('')
      setTeaching({ layer, gap })
      setTeachOpen(true)
    } else {
      setAnnounce('Isso eu já sei. Se quiser mudar, toque na informação.')
    }
    setSearch(
      (params) => {
        params.delete('contar')
        return params
      },
      { replace: true },
    )
  }, [askedKey, report, brain, setSearch])

  const read = async () => {
    const value = url.trim()
    if (!value || busy) return
    setReading(true)
    setDone(null)
    setError(null)
    try {
      setDone(await readSite(value))
    } catch (err) {
      // A mensagem do servidor já é amigável, inclusive no limite de leituras do dia (429, mostrado em tom calmo).
      setError(asApiError(err))
    } finally {
      setReading(false)
    }
  }

  const openFact = (layer: BrainLayer, item: BrainFact, proposal = false) => {
    setAnnounce('')
    setPicked({ layerId: layer.id, id: item.id, text: item.text, proposal, last: item })
    setOpened((n) => n + 1)
    setFactOpen(true)
  }

  const openTeach = (layer: BrainLayer, gap?: BrainGap) => {
    setAnnounce('')
    setTeaching({ layer, gap })
    setTeachOpen(true)
  }

  const openGap = (gap: BrainGap) => {
    const layer = brain.find((l) => l.id === gap.layer)
    if (layer) openTeach(layer, gap)
  }

  const corrected = (text: string) => {
    setPicked((p) => p && { ...p, text, last: { ...p.last, text } })
  }

  const closedFact = (message: string) => {
    if (picked) focusAfterClose.current = teachButtons.current[picked.layerId] ?? null
    setFactOpen(false)
    setAnnounce(message)
  }

  const learnedGap = () => {
    focusAfterClose.current = gapLineRef.current
    setTeachOpen(false)
    setAnnounce('Aprendi! Anotei no Cérebro.')
  }

  const chosenSegment = (label: string) => {
    setSegmentOpen(false)
    setAnnounce(`Pronto: agora eu sigo o roteiro de ${label}.`)
  }

  return (
    <div className="scrollbar-thin h-full overflow-y-auto">
      {/* Espaço embaixo para o fim da tela rolar para cima da Íris, que flutua no canto. */}
      <div className="mx-auto max-w-4xl px-5 pb-28 pt-8">
        <PageHeader
          title={`Cérebro da ${me?.company.name ?? 'empresa'}`}
          subtitle="Tudo o que eu sei sobre a sua empresa, em camadas. Toque numa informação para ver de onde ela veio, corrigir ou apagar."
          action={
            report && (
              <div className="text-right">
                {/* O número grande na voz da marca (Newsreader). */}
                <p className="font-serif text-4xl font-normal tabular-nums text-mira-ink">{report.percent}%</p>
                <p className="text-xs text-mira-muted">do essencial</p>
              </div>
            )
          }
        />

        {profile && (
          <div className="-mt-3 mb-4 flex flex-wrap items-center gap-x-2 text-sm">
            <span className="text-mira-muted">Tipo de negócio:</span>
            <button
              type="button"
              aria-haspopup="dialog"
              onClick={() => setSegmentOpen(true)}
              aria-label={`Tipo de negócio: ${profile.segmentLabel ?? 'ainda não escolhido'}. ${profile.segment ? 'Mudar' : 'Escolher'}`}
              className="group flex min-h-11 items-center focus-visible:outline-none"
            >
              <span className="rounded-full bg-white px-3 py-1 font-medium ring-1 ring-slate-200 transition-colors duration-200 ease-mira group-hover:ring-mira-ink/25 group-focus-visible:ring-2 group-focus-visible:ring-mira-blue">
                {profile.segmentLabel ?? 'Ainda não escolhido'}
                <span className="text-mira-blue"> · {profile.segment ? 'Mudar' : 'Escolher'}</span>
              </span>
            </button>
          </div>
        )}

        {report && (
          <div
            ref={gapLineRef}
            tabIndex={-1}
            className="mb-6 flex flex-wrap items-center justify-between gap-x-3 gap-y-2 rounded-2xl bg-white px-4 py-2.5 ring-1 ring-black/10 focus:outline-none focus-visible:ring-2 focus-visible:ring-mira-blue"
          >
            <p className="flex min-h-11 items-center gap-2 text-[15px]">
              <Sparkles size={16} aria-hidden="true" className="shrink-0 text-mira-ink" />
              {topGap ? gapLine(topGap) : `Já sei o essencial da ${me?.company.name ?? 'empresa'}. Quando quiser, me conte mais.`}
            </p>
            {topGap && (
              <button
                type="button"
                aria-haspopup="dialog"
                onClick={() => openGap(topGap)}
                className="btn-secondary min-h-11 px-5 text-sm"
              >
                Me contar
              </button>
            )}
          </div>
        )}

        <div className="mb-6 flex flex-col gap-2 rounded-2xl bg-mira-bg p-3 sm:flex-row">
          <label className="flex min-h-11 flex-1 items-center gap-2 rounded-xl bg-white px-3 ring-1 ring-slate-200 transition focus-within:ring-2 focus-within:ring-mira-blue">
            <Link2 size={16} className="text-slate-500" aria-hidden="true" />
            <input
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && read()}
              placeholder="Cole o link do site ou do Google Maps"
              aria-label="Link do site"
              className="min-h-11 min-w-0 flex-1 bg-transparent py-2.5 text-[16px] focus:outline-none"
            />
          </label>
          <button
            type="button"
            onClick={read}
            disabled={busy || !url.trim()}
            className="btn-primary min-h-11 rounded-xl px-5 py-2.5 text-sm"
          >
            {busy && <Loader2 size={15} className="motion-safe:animate-spin" aria-hidden="true" />}
            {busy ? 'Lendo…' : 'Ler e aprender'}
          </button>
        </div>
        {siteLine && (
          <p data-testid="site-read-line" className="-mt-4 mb-6 px-1 text-sm text-mira-muted">
            {siteLine.text}
            {siteLine.link && (
              <>
                {' '}
                <Link to={siteLine.link.to} className="inline-flex min-h-11 items-center font-semibold text-mira-blue hover:underline">
                  {siteLine.link.label}
                </Link>
              </>
            )}
          </p>
        )}

        {done && (
          <p role="status" className="-mt-3 mb-6 rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            {done}
          </p>
        )}
        {error && <ErrorAlert error={error} className="-mt-3 mb-6" />}

        <Stagger className="space-y-3">
          {brain.map((layer, i) => {
            const style = layerStyle[layer.id]
            const Icon = style.icon
            return (
              <StaggerItem key={layer.id} className="rounded-2xl p-4 ring-1 ring-black/10">
                <section className="flex items-start gap-3">
                  <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${style.color}`}>
                    <Icon size={19} aria-hidden="true" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <h2 className="font-semibold">
                        {/* O número só ordena as camadas: o leitor de tela lê "Identidade", não "1Identidade". */}
                        <span className="mr-1.5 text-mira-muted" aria-hidden="true">
                          {i + 1}
                        </span>
                        {layer.title}
                      </h2>
                      <span className="text-xs text-mira-muted">
                        {layer.facts.length} {layer.facts.length === 1 ? 'informação' : 'informações'}
                      </span>
                    </div>
                    <p className="mt-0.5 text-sm text-mira-muted">{layer.description}</p>
                    <LayerFacts
                      layer={layer}
                      onOpen={openFact}
                      onTeach={openTeach}
                      teachRef={(el) => {
                        teachButtons.current[layer.id] = el
                      }}
                    />
                    {/* As notas fiscais do mês e o pacote do contador moram no Financeiro (F1.7). */}
                    {layer.id === 'finance' && (
                      <div className="mt-4">
                        <DocumentsMonth />
                      </div>
                    )}
                  </div>
                </section>
              </StaggerItem>
            )
          })}
        </Stagger>
      </div>

      <Sheet
        open={factOpen}
        onClose={() => setFactOpen(false)}
        title={openLayer ? `Informação de ${openLayer.title}` : 'Informação'}
        heading={openLayer && <LayerLabel layer={openLayer} />}
      >
        {openLayer && openItem && picked && (
          picked.proposal ? (
            <ProposalDetails
              key={opened}
              item={openItem}
              onDecided={(confirmed) =>
                closedFact(confirmed ? 'Confirmei: agora eu uso essa informação.' : 'Tirei essa sugestão do Cérebro.')
              }
              reload={reloadWorkspace}
            />
          ) : (
            <FactDetails
              key={opened}
              layer={openLayer}
              item={openItem}
              onCorrected={corrected}
              onDeleted={() => closedFact('Apaguei essa informação.')}
            />
          )
        )}
      </Sheet>

      <Sheet
        open={teachOpen}
        onClose={() => setTeachOpen(false)}
        title="Ensinar a Luvela"
        heading={
          <div>
            <h2 className="text-lg font-semibold tracking-tight">Ensinar a Luvela</h2>
            {teaching && <p className="text-sm text-mira-muted">{teaching.layer.title}</p>}
          </div>
        }
      >
        {teaching && isTeachable(teaching.layer.id) && (
          <TeachForm
            key={`${teaching.layer.id}:${teaching.gap?.key ?? ''}`}
            layer={teaching.layer.id}
            gap={teaching.gap}
            onLearned={teaching.gap ? learnedGap : undefined}
          />
        )}
      </Sheet>

      <Sheet open={segmentOpen} onClose={() => setSegmentOpen(false)} title="Tipo de negócio" heading={<SegmentHeading />}>
        {profile && (
          <SegmentPicker
            current={profile.segment}
            options={profile.segments}
            choose={async (segment) => {
              const next = await setSegment(segment, 'owner')
              chosenSegment(next.segmentLabel ?? '')
            }}
          />
        )}
      </Sheet>

      {/* Fora do app (que fica inerte com uma folha aberta), para o leitor de tela sempre ouvir o recado. */}
      {createPortal(
        <p role="status" className="sr-only">
          {announce}
        </p>,
        document.body,
      )}
    </div>
  )
}

/** As informações de uma camada, cada uma tocável, as que esperam o seu ok e o "Ensinar" no fim (menos em Rotinas). */
function LayerFacts({
  layer,
  onOpen,
  onTeach,
  teachRef,
}: {
  layer: BrainLayer
  onOpen: (layer: BrainLayer, item: BrainFact, proposal?: boolean) => void
  onTeach: (layer: BrainLayer) => void
  teachRef: Ref<HTMLButtonElement>
}) {
  const teachable = isTeachable(layer.id)
  const proposals = layer.proposals ?? []
  const empty = layer.facts.length === 0 && proposals.length === 0
  return (
    <div className="mt-2 flex flex-wrap items-center gap-x-2">
      {empty && (
        <p className="text-sm text-mira-muted">
          {teachable ? 'Ainda vazio.' : 'Ainda vazio. As rotinas que você aprovar no chat aparecem aqui.'}
        </p>
      )}
      {(!empty || teachable) && (
        <ul className="flex max-w-full flex-wrap items-center gap-x-1.5">
          {layer.items ? (
            <AnimatePresence initial={false}>
              {layer.items.map((item) => (
                <motion.li
                  key={item.id}
                  className="max-w-full"
                  initial={{ opacity: 0, scale: 0.96 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.96 }}
                  transition={transition}
                >
                  {/* O botão tem 44 px de altura; a etiqueta dentro dele continua do mesmo tamanho de antes. */}
                  <button
                    type="button"
                    aria-haspopup="dialog"
                    onClick={() => onOpen(layer, item)}
                    className="group flex min-h-11 max-w-full items-center text-left focus-visible:outline-none"
                  >
                    <span
                      className={`${chip} transition-colors duration-200 ease-mira group-hover:bg-white group-hover:ring-mira-ink/25 group-focus-visible:ring-2 group-focus-visible:ring-mira-blue`}
                    >
                      {item.text}
                    </span>
                  </button>
                </motion.li>
              ))}
              {proposals.map((item) => (
                <motion.li
                  key={`p${item.id}`}
                  className="max-w-full"
                  initial={{ opacity: 0, scale: 0.96 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.96 }}
                  transition={transition}
                >
                  <button
                    type="button"
                    aria-haspopup="dialog"
                    aria-label={`${item.text} (para confirmar)`}
                    onClick={() => onOpen(layer, item, true)}
                    className="group flex min-h-11 max-w-full items-center text-left focus-visible:outline-none"
                  >
                    <span
                      className={`${proposalChip} transition-colors duration-200 ease-mira group-hover:ring-1 group-hover:ring-luvela-atencao-grafico group-focus-visible:ring-2 group-focus-visible:ring-mira-blue`}
                    >
                      {item.text}
                    </span>
                  </button>
                </motion.li>
              ))}
            </AnimatePresence>
          ) : (
            // Servidor antigo, sem os detalhes de cada fato: as etiquetas só mostram o texto.
            layer.facts.map((text) => (
              <li key={text} className="flex min-h-11 max-w-full items-center">
                <span className={chip}>{text}</span>
              </li>
            ))
          )}
          {teachable && (
            <li>
              <button
                ref={teachRef}
                type="button"
                aria-haspopup="dialog"
                aria-label={`Ensinar algo sobre ${layer.title}`}
                onClick={() => onTeach(layer)}
                className="group flex min-h-11 items-center focus-visible:outline-none"
              >
                <span className="flex items-center gap-1 rounded-lg border border-dashed border-slate-400 px-2.5 py-1 text-sm font-medium text-mira-blue transition-colors duration-200 ease-mira group-hover:border-mira-blue group-hover:bg-mira-blue/5 group-focus-visible:ring-2 group-focus-visible:ring-mira-blue">
                  <Plus size={14} aria-hidden="true" />
                  Ensinar
                </span>
              </button>
            </li>
          )}
        </ul>
      )}
    </div>
  )
}

function LayerLabel({ layer }: { layer: BrainLayer }) {
  const { icon: Icon, color } = layerStyle[layer.id]
  return (
    <p className="flex items-center gap-2 text-sm font-semibold text-mira-muted">
      <span className={`flex h-8 w-8 items-center justify-center rounded-lg ${color}`}>
        <Icon size={16} aria-hidden="true" />
      </span>
      {layer.title}
    </p>
  )
}

function FactOrigin({ item }: { item: BrainFact }) {
  const { connectors } = useStore()
  const from = origin(item, connectors ?? [])
  const FromIcon = from.icon
  const thread = threadOf(item)
  return (
    <p className="mt-2 flex flex-wrap items-center gap-x-1.5 text-sm text-mira-muted">
      <FromIcon size={15} aria-hidden="true" className="shrink-0" />
      {from.text}
      {thread && (
        <Link to={`/chat/${thread}`} className="inline-flex min-h-11 items-center font-semibold text-mira-blue hover:text-mira-ink">
          · Ver a conversa
        </Link>
      )}
    </p>
  )
}

type Mode = 'view' | 'edit' | 'confirm'

/** A informação, de onde veio e quando, e as duas ações: corrigir ali mesmo ou apagar (com uma confirmação). */
function FactDetails({
  layer,
  item,
  onCorrected,
  onDeleted,
}: {
  layer: BrainLayer
  item: BrainFact
  onCorrected: (text: string) => void
  onDeleted: () => void
}) {
  const { correctFact, forgetFact } = useStore()
  const [mode, setMode] = useState<Mode>('view')
  const [draft, setDraft] = useState(item.text)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)
  const [saved, setSaved] = useState(false)
  const fieldId = useId()
  const countId = useId()
  const askId = useId()
  const fieldRef = useRef<HTMLTextAreaElement>(null)
  const editRef = useRef<HTMLButtonElement>(null)
  const keepRef = useRef<HTMLButtonElement>(null)
  // Para onde vai o foco na próxima troca de modo: o botão que sumiu não pode levar o foco junto.
  const focusNext = useRef<Mode | null>(null)

  useEffect(() => {
    if (focusNext.current !== mode) return
    focusNext.current = null
    if (mode === 'edit') {
      const el = fieldRef.current
      el?.focus()
      el?.setSelectionRange(el.value.length, el.value.length)
    } else if (mode === 'confirm') {
      keepRef.current?.focus()
    } else {
      editRef.current?.focus()
    }
  }, [mode])

  const go = (next: Mode) => {
    focusNext.current = next
    setError(null)
    setMode(next)
  }

  const save = async (e: FormEvent) => {
    e.preventDefault()
    const text = draft.trim()
    if (!text || busy) return
    const clean = text.split(/\s+/).join(' ')
    if (clean === item.text) {
      go('view') // nada mudou: nem precisa perguntar ao servidor
      return
    }
    setBusy(true)
    setError(null)
    try {
      // Corrigir encerra a informação antiga (ela fica no histórico) e cria outra: a folha segue o texto novo.
      await correctFact(item.id, text)
      onCorrected(clean)
      setSaved(true)
      go('view')
    } catch (err) {
      setError(asApiError(err))
      fieldRef.current?.focus() // o botão desabilitado perdeu o foco: volta para o texto, para ajustar
    } finally {
      setBusy(false)
    }
  }

  const remove = async () => {
    setBusy(true)
    setError(null)
    try {
      await forgetFact(item.id)
      onDeleted()
    } catch (err) {
      setError(asApiError(err))
      setBusy(false)
      keepRef.current?.focus()
    }
  }

  if (mode === 'edit') {
    return (
      <form onSubmit={save} className="mt-2">
        <label htmlFor={fieldId} className="block text-sm font-semibold">
          Corrigir a informação
        </label>
        <textarea
          id={fieldId}
          ref={fieldRef}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={submitOnEnter}
          rows={3}
          maxLength={FACT_MAX}
          enterKeyHint="done"
          aria-describedby={countId}
          className={field}
        />
        <p id={countId} className="mt-1 text-right text-xs text-mira-muted">
          {draft.length}/{FACT_MAX}
        </p>
        {error && <FactError error={error} />}
        <div className="mt-4 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <button type="button" onClick={() => go('view')} className="btn-secondary min-h-11 px-5 text-sm">
            Cancelar
          </button>
          <button type="submit" disabled={busy || !draft.trim()} className="btn-primary min-h-11 px-6 text-sm">
            {busy ? 'Salvando…' : 'Salvar'}
          </button>
        </div>
      </form>
    )
  }

  return (
    <div>
      <p className="mt-3 text-lg font-semibold leading-snug tracking-tight [overflow-wrap:anywhere]">{item.text}</p>
      <FactOrigin item={item} />
      <div role="status">
        {saved && (
          <p className="mt-3 rounded-xl bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
            Pronto, corrigi. A versão antiga fica no histórico.
          </p>
        )}
      </div>

      {!isTeachable(layer.id) ? (
        <div className="mt-6">
          <p className="text-sm text-mira-muted">Para mudar, pause ou combine outra rotina na tela Rotinas.</p>
          <Link to="/rotinas" className="btn-secondary mt-3 min-h-11 w-full px-5 text-sm">
            Ver em Rotinas
          </Link>
        </div>
      ) : mode === 'confirm' ? (
        <div role="group" aria-labelledby={askId} className="mt-5 rounded-2xl bg-red-50 p-4">
          <p id={askId} className="font-semibold text-red-800">
            Apagar esta informação?
          </p>
          <p className="mt-1 text-sm text-slate-700">
            Ela sai de vez do Cérebro e também das conversas, recibos e avisos onde aparecia. Se mudar de ideia, é só me
            ensinar de novo.
          </p>
          {error && <FactError error={error} />}
          <div className="mt-4 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <button ref={keepRef} type="button" onClick={() => go('view')} className="btn-secondary min-h-11 px-5 text-sm">
              Cancelar
            </button>
            <button type="button" onClick={remove} disabled={busy} className="btn-danger min-h-11 px-5 text-sm">
              {busy ? 'Apagando…' : 'Apagar'}
            </button>
          </div>
        </div>
      ) : (
        <>
          {error && <FactError error={error} />}
          <div className="mt-6 flex flex-col gap-2 sm:flex-row-reverse sm:justify-between">
            <button
              ref={editRef}
              type="button"
              onClick={() => {
                setDraft(item.text)
                setSaved(false)
                go('edit')
              }}
              className="btn-primary min-h-11 px-6 text-sm"
            >
              Corrigir
            </button>
            <button
              type="button"
              onClick={() => go('confirm')}
              className="min-h-11 rounded-full px-4 text-sm font-medium text-red-700 transition-colors hover:bg-red-50"
            >
              Apagar
            </button>
          </div>
        </>
      )}
    </div>
  )
}

/** Uma informação que eu propus e ainda não vale: você confirma ou diz que não está certa. */
function ProposalDetails({
  item,
  onDecided,
  reload,
}: {
  item: BrainFact
  onDecided: (confirmed: boolean) => void
  reload: () => Promise<void>
}) {
  const [busy, setBusy] = useState<'confirm' | 'reject' | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const confirmRef = useRef<HTMLButtonElement>(null)

  const decide = async (confirmed: boolean) => {
    if (busy) return
    setBusy(confirmed ? 'confirm' : 'reject')
    setError(null)
    try {
      await (confirmed ? api.confirmFact(item.id) : api.rejectFact(item.id))
      await reload() // o Cérebro do app acompanha: a informação passa a valer ou sai
      onDecided(confirmed)
    } catch (err) {
      setError(asApiError(err))
      setBusy(null)
      confirmRef.current?.focus()
    }
  }

  return (
    <div>
      <p className="mt-3 text-lg font-semibold leading-snug tracking-tight [overflow-wrap:anywhere]">{item.text}</p>
      <FactOrigin item={item} />
      <p className="mt-3 rounded-xl bg-luvela-atencao-fundo px-3 py-2 text-sm text-luvela-atencao-texto">
        Ainda não uso isso nas minhas respostas. Está certo?
      </p>
      {error && <FactError error={error} />}
      <div className="mt-6 flex flex-col gap-2 sm:flex-row-reverse sm:justify-between">
        <button
          ref={confirmRef}
          type="button"
          onClick={() => decide(true)}
          disabled={busy !== null}
          className="btn-primary min-h-11 px-6 text-sm"
        >
          {busy === 'confirm' ? 'Salvando…' : 'Está certo'}
        </button>
        <button
          type="button"
          onClick={() => decide(false)}
          disabled={busy !== null}
          className="btn-secondary min-h-11 px-5 text-sm"
        >
          {busy === 'reject' ? 'Tirando…' : 'Não está certo'}
        </button>
      </div>
    </div>
  )
}

/**
 * Você me ensina uma informação. Pela camada ("Ensinar"), a folha continua aberta depois de guardar, para quem quiser
 * me contar mais. Por uma pergunta minha ("Me contar"), a resposta ocupa o lugar dela e a folha fecha (`onLearned`).
 */
function TeachForm({ layer, gap, onLearned }: { layer: TeachableLayerId; gap?: BrainGap; onLearned?: () => void }) {
  const { teachFact } = useStore()
  const prompt = teachPrompts[layer]
  const label = gap ? gapQuestion(gap) : prompt.label
  const hint = layer === 'customers' ? JUST_BETWEEN_US : prompt.hint
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)
  const [learned, setLearned] = useState(false)
  const fieldRef = useRef<HTMLTextAreaElement>(null)
  const fieldId = useId()
  const hintId = useId()

  // Abriu para escrever: o cursor vai para o campo logo depois que a folha recebe o foco.
  useEffect(() => {
    const frame = requestAnimationFrame(() => fieldRef.current?.focus())
    return () => cancelAnimationFrame(frame)
  }, [])

  const save = async (e: FormEvent) => {
    e.preventDefault()
    const value = text.trim()
    if (!value || busy) return
    setBusy(true)
    setError(null)
    setLearned(false)
    try {
      await (gap ? teachFact(layer, value, { key: gap.key }) : teachFact(layer, value))
      if (onLearned) {
        onLearned()
        return
      }
      setText('')
      setLearned(true)
    } catch (err) {
      setError(asApiError(err))
    } finally {
      setBusy(false)
      fieldRef.current?.focus() // o botão desabilitado perdeu o foco: volta para o campo, para a próxima ou para ajustar
    }
  }

  return (
    <form onSubmit={save} className="mt-3">
      <label htmlFor={fieldId} className="block text-sm font-semibold">
        {label}
      </label>
      <textarea
        id={fieldId}
        ref={fieldRef}
        value={text}
        onChange={(e) => {
          setText(e.target.value)
          setLearned(false)
        }}
        onKeyDown={submitOnEnter}
        rows={3}
        maxLength={FACT_MAX}
        enterKeyHint="done"
        placeholder={gap ? undefined : prompt.example}
        aria-describedby={hintId}
        className={field}
      />
      <p id={hintId} className="mt-1.5 flex justify-between gap-3 text-xs text-mira-muted">
        <span>{hint}</span>
        <span className="shrink-0">
          {text.length}/{FACT_MAX}
        </span>
      </p>
      <div role="status">
        {learned && (
          <p className="mt-3 rounded-xl bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
            Aprendi! Pode me contar mais, se quiser.
          </p>
        )}
      </div>
      {error && <FactError error={error} />}
      <button type="submit" disabled={busy || !text.trim()} className="btn-primary mt-5 min-h-11 w-full py-3 text-sm">
        {busy ? 'Guardando…' : 'Guardar'}
      </button>
    </form>
  )
}

function SegmentHeading() {
  return <h2 className="text-lg font-semibold tracking-tight">Tipo de negócio</h2>
}

/** A lista de ramos: o atual marcado, os outros a um toque. */
function SegmentPicker({
  current,
  options,
  choose,
}: {
  current: SegmentId | null
  options: SegmentOption[]
  choose: (segment: SegmentId) => Promise<void>
}) {
  const [busy, setBusy] = useState<SegmentId | null>(null)
  const [error, setError] = useState<ApiError | null>(null)

  const pick = async (segment: SegmentId) => {
    if (busy) return
    if (segment === current) return
    setBusy(segment)
    setError(null)
    try {
      await choose(segment)
    } catch (err) {
      setError(asApiError(err))
      setBusy(null)
    }
  }

  return (
    <div className="mt-2">
      <p className="text-sm text-mira-muted">Eu uso o tipo de negócio para saber o que perguntar e que rotinas sugerir.</p>
      <ul className="mt-4 space-y-2">
        {options.map((option) => {
          const selected = option.id === current
          return (
            <li key={option.id}>
              <button
                type="button"
                aria-pressed={selected}
                onClick={() => pick(option.id)}
                disabled={busy !== null}
                className={`flex min-h-11 w-full items-center gap-3 rounded-2xl px-3.5 py-2.5 text-left ring-1 transition duration-200 ease-mira disabled:opacity-60 ${
                  selected ? 'bg-mira-ink/5 ring-mira-ink' : 'bg-white ring-slate-200 hover:ring-mira-ink/25'
                }`}
              >
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold">{busy === option.id ? 'Salvando…' : option.label}</span>
                  <span className="block text-xs text-mira-muted">{option.hint}</span>
                </span>
                {selected && <Check size={18} aria-hidden="true" className="shrink-0 text-mira-ink" />}
              </button>
            </li>
          )
        })}
      </ul>
      {error && <ErrorAlert error={error} className="mt-3" />}
    </div>
  )
}
