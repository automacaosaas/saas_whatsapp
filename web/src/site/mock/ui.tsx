import {
  ArrowUp,
  Building2,
  Check,
  ChevronLeft,
  ChevronRight,
  CircleCheck,
  CircleDollarSign,
  Download,
  Eye,
  FileText,
  Globe,
  MessageSquareText,
  Mic,
  Plus,
  Sparkles,
  TriangleAlert,
  Undo2,
  Wallet,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { ReactNode, Ref } from 'react'
import { MiraOrb } from '../../components/MiraOrb'
import type { IrisState } from '../../lib/iris'
import { fill } from '../brand'
import { RobotAvatar } from './RobotAvatar'
import {
  AGENT_TEXT,
  APP_MUTED,
  BTN_PRIMARY,
  COMPOSER,
  DECISION_CARD,
  DECISION_STRIPE,
  NOTICE_PANEL,
  OWNER_BUBBLE,
  PILL_SECONDARY,
} from './classes'

/*
 * Peças das réplicas do app (docs/MIRA_SITE.md, seção 9.1): a mesma aparência e as mesmas frases dos componentes de
 * verdade, sem store e sem API (nunca importe ChatThread, ActionCard, NoticeFeed, PromptBox ou páginas; o olho do app
 * pode). Sem estado e sem movimento: quem anima são as cenas. Servem também aos cartões estáticos do 02.
 *
 * Botões: `LookButton` é um botão de verdade quando recebe `onClick` (a interação do fim de cada cena, com "(exemplo)"
 * no nome) e um desenho (`aria-hidden`, sem clique) quando não recebe: o leitor de tela não encontra botão que não faz
 * nada, e o ponteiro fantasma acha o alvo por `data-ghost`.
 */

/** "Paula (exemplo): " antes da fala, só para o leitor de tela. */
const ownerWho = (name: string) => `${name} (exemplo): `
const agentWho = () => fill('{nome}: ')

/**
 * O avatar da IA na conversa (o `MiraAvatar` do app). Parado, o desenho leve (`RobotAvatar`); pensando ou agindo, o
 * olho de verdade do app, que se mexe.
 */
export function AgentOrb({ state = 'idle', size = 28 }: { state?: IrisState; size?: number }) {
  if (state === 'idle') return <RobotAvatar size={size} />
  return (
    <span className="mt-0.5 shrink-0" aria-hidden="true">
      <MiraOrb size={size} state={state} />
    </span>
  )
}

export function OwnerBubble({ who, children, after }: { who: string; children: ReactNode; after?: ReactNode }) {
  return (
    <div className={OWNER_BUBBLE}>
      <span className="sr-only">{ownerWho(who)}</span>
      {children}
      {after}
    </div>
  )
}

/** Uma fala ou um recibo do lado da IA: o olho do app e o conteúdo. */
export function AgentRow({ state, children }: { state?: IrisState; children: ReactNode }) {
  return (
    <div className="flex gap-3">
      <AgentOrb state={state} />
      <div className="min-w-0 flex-1">
        <span className="sr-only">{agentWho()}</span>
        {children}
      </div>
    </div>
  )
}

export function AgentText({ children }: { children: ReactNode }) {
  return <p className={AGENT_TEXT}>{children}</p>
}

/** "Pensando a fundo…" com o olho em `thinking` (o tempo nunca aparece aqui: o app só mostra depois de 8 s). */
export function ThinkingRow({ label = 'Pensando a fundo…' }: { label?: string }) {
  return (
    <div className="flex items-center gap-3">
      <AgentOrb state="thinking" />
      <span className={`text-sm font-medium ${APP_MUTED}`}>{label}</span>
    </div>
  )
}

export interface LookButtonProps {
  className: string
  children: ReactNode
  /** Com clique: um botão de verdade. Sem: só o desenho. */
  onClick?: () => void
  /** O nome acessível do botão de verdade ("Desfazer (exemplo)"); contém o texto visível. */
  label?: string
  /** Para o ponteiro fantasma achar o alvo. */
  ghost?: string
  pressed?: boolean
  expanded?: boolean
  controls?: string
}

export function LookButton({ className, children, onClick, label, ghost, pressed, expanded, controls }: LookButtonProps) {
  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        aria-label={label}
        aria-pressed={pressed}
        aria-expanded={expanded}
        aria-controls={controls}
        data-ghost={ghost}
        className={className}
      >
        {children}
      </button>
    )
  }
  return (
    <span aria-hidden="true" data-ghost={ghost} className={`${className} pointer-events-none select-none`}>
      {children}
    </span>
  )
}

/** Um recibo de uma linha: o check verde, o que foi feito e as ações ("Corrigir", "Desfazer"). */
export function ReceiptLine({ text, detail, children }: { text: string; detail?: string; children?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 text-sm">
      <p className="flex min-w-0 items-start gap-1.5 py-0.5">
        <Check size={16} aria-hidden="true" className="mt-0.5 shrink-0 text-emerald-700" />
        <span>
          <span className="font-medium text-emerald-700">{text}</span>
          {detail ? <span className={APP_MUTED}>{` · ${detail}`}</span> : null}
        </span>
      </p>
      {children}
    </div>
  )
}

/**
 * O recibo depois do "Desfazer". Recebe o foco (como a linha `data-anchor` do app): o botão tocado sumiu, e o foco
 * não pode cair no começo da página.
 */
export function UndoneLine({ text, ref }: { text: string; ref?: Ref<HTMLParagraphElement> }) {
  return (
    <p ref={ref} tabIndex={-1} className={`flex min-h-11 items-center gap-1.5 text-sm outline-none ${APP_MUTED}`}>
      <Undo2 size={16} aria-hidden="true" className="shrink-0" />
      <span>{text}</span>
    </p>
  )
}

/** "por voz · Corrigir" dentro do balão de uma mensagem que veio de um áudio (VoiceMark). */
export function VoiceMarkLook({ correct }: { correct?: ReactNode }) {
  return (
    <span className={`-mb-1 mt-1 flex items-center justify-end gap-1 text-xs ${APP_MUTED}`}>
      <Mic size={12} aria-hidden="true" />
      <span>por voz</span>
      {correct ? (
        <>
          <span aria-hidden="true">·</span>
          {correct}
        </>
      ) : null}
    </span>
  )
}

/** O cartão de aprovação (N2) do ActionCard: pergunta, o texto exato em jogo, o que acontece e os botões. */
export function ApprovalCardLook({
  question,
  detail,
  stake,
  dismissed = false,
  children,
}: {
  question: string
  detail?: string
  stake?: string
  dismissed?: boolean
  children?: ReactNode
}) {
  if (dismissed) {
    return (
      <p className="flex items-baseline gap-3 text-sm">
        <span className={`min-w-0 flex-1 font-medium ${APP_MUTED}`}>{detail ? `${question} ${detail}` : question}</span>
        <span className={`shrink-0 text-xs font-medium ${APP_MUTED}`}>Descartado</span>
      </p>
    )
  }
  return (
    <div className={DECISION_CARD}>
      <div className={DECISION_STRIPE}>
        <p className="text-sm font-semibold text-[#0B1530]">{question}</p>
        {detail ? (
          <p className="mt-1 text-sm text-slate-800 [overflow-wrap:anywhere]">
            <q>{detail}</q>
          </p>
        ) : null}
      </div>
      <div className="border-t border-slate-100 px-4 py-3">
        {stake ? <p className={`mb-2.5 text-xs ${APP_MUTED}`}>{stake}</p> : null}
        {children}
      </div>
    </div>
  )
}

/** O cartão de proposta da conversa (ChatThread), aberto, trabalhando ou decidido com o recibo. */
export function ProposalCardLook({
  title,
  detail,
  stake,
  phase,
  working,
  receipt,
  actions,
}: {
  title: string
  detail: string
  stake: string
  phase: 'open' | 'busy' | 'accepted'
  working: string
  receipt?: ReactNode
  actions?: ReactNode
}) {
  const decided = phase === 'accepted'
  return (
    <div
      className={`mt-3 overflow-hidden rounded-2xl bg-white ring-1 transition-shadow duration-300 ${
        decided ? 'ring-slate-200' : 'shadow-soft ring-black/10'
      }`}
    >
      <div className={`border-l-4 px-4 py-3 ${decided ? 'border-transparent' : 'border-[#2563EB] bg-[#2563EB]/5'}`}>
        <p className="text-sm font-semibold text-[#0B1530]">{title}</p>
        {decided ? receipt : <p className={`mt-0.5 truncate text-xs ${APP_MUTED}`}>{detail}</p>}
      </div>
      {decided ? null : (
        <div className="border-t border-slate-100 px-4 py-3">
          {phase === 'busy' ? (
            <div className="flex min-h-11 items-center gap-2.5">
              <MiraOrb size={22} state="acting" />
              <span className={`text-sm font-medium ${APP_MUTED}`}>{working}</span>
            </div>
          ) : (
            <>
              <p className={`mb-2.5 text-xs ${APP_MUTED}`}>{stake}</p>
              {actions}
            </>
          )}
        </div>
      )}
    </div>
  )
}

// ---------- a caixa de escrever ----------

export type ComposerMode = 'text' | 'recording' | 'sending'

/**
 * A caixa de escrever do app (PromptBox), só o desenho (`aria-hidden`: é a camada da digitação). `text` é o que a
 * pessoa "digita"; vazio, aparece a dica. Gravando: a bolinha verde, "Gravando áudio", o tempo e as ondas.
 *
 * No celular, a caixa compacta do app (uma linha, com o microfone e o enviar ao lado): a conversa ganha espaço na
 * moldura. A partir de 640 px, a caixa grande, com a fileira de botões embaixo.
 */
export function ComposerLook({
  mode = 'text',
  text = '',
  placeholder,
  clock = '0:00',
  micGlow = false,
  selected = false,
  caret = false,
  hint,
}: {
  mode?: ComposerMode
  text?: string
  placeholder: string
  clock?: string
  micGlow?: boolean
  /** O texto volta selecionado (o "Corrigir" de um áudio). */
  selected?: boolean
  /** O cursor depois do texto, enquanto a pessoa digita. */
  caret?: boolean
  hint?: string
}) {
  return (
    <div aria-hidden="true" className={`${COMPOSER} flex flex-wrap items-end gap-x-1.5 !py-2 sm:block sm:!py-3`}>
      {mode === 'text' ? (
        <p className="min-h-11 min-w-0 flex-1 whitespace-pre-wrap px-2 py-[9px] text-[16px] leading-relaxed text-[#0B1530] sm:min-h-[52px] sm:pb-0 sm:pt-1.5">
          {text ? (
            <>
              <span className={selected ? 'bg-[#2563EB]/20' : undefined}>{text}</span>
              {caret ? <span className="ml-px inline-block h-[1.1em] w-[2px] translate-y-[3px] bg-[#2563EB]" /> : null}
            </>
          ) : (
            <span className="text-slate-500">{placeholder}</span>
          )}
        </p>
      ) : (
        <div className="flex min-h-11 min-w-0 flex-1 items-center gap-2.5 px-2 sm:min-h-[52px] sm:pt-1.5">
          {mode === 'sending' ? (
            <span className="flex shrink-0 items-center gap-1">
              {[0, 1, 2].map((i) => (
                <span key={i} className="h-1.5 w-1.5 rounded-full bg-[#2563EB]" style={{ opacity: 0.4 + i * 0.3 }} />
              ))}
            </span>
          ) : (
            <span className="h-2.5 w-2.5 shrink-0 rounded-full bg-[#10B981]" />
          )}
          <span className="min-w-0 truncate text-[15px] font-medium text-[#0B1530]">
            {mode === 'sending' ? 'Entendendo o áudio…' : 'Gravando áudio'}
          </span>
          {mode === 'recording' ? (
            <>
              <span className={`text-[15px] tabular-nums ${APP_MUTED}`}>{clock}</span>
              <Wave />
            </>
          ) : null}
        </div>
      )}
      {hint ? <p className={`order-last basis-full px-2 pb-1 pt-1 text-xs sm:pb-0 ${APP_MUTED}`}>{hint}</p> : null}
      <div className="flex shrink-0 items-center justify-between gap-2 sm:mt-1">
        {mode === 'recording' ? (
          <span className="hidden min-h-11 items-center rounded-full px-4 text-sm font-medium text-slate-600 ring-1 ring-slate-200 sm:inline-flex">
            Cancelar
          </span>
        ) : (
          <span className="hidden h-11 w-11 items-center justify-center rounded-full text-slate-600 sm:flex">
            <Plus size={20} />
          </span>
        )}
        <div className="flex items-center gap-1.5">
          {mode === 'text' ? (
            <span
              data-ghost="mic"
              className={`relative flex h-11 w-11 items-center justify-center rounded-full transition-colors duration-300 ${
                micGlow ? 'bg-[linear-gradient(135deg,#1D4ED8,#0F766E,#047857)] text-white' : 'text-slate-600'
              }`}
            >
              <Mic size={20} />
            </span>
          ) : null}
          {mode === 'recording' ? (
            <span data-ghost="send-audio" className={`${BTN_PRIMARY} h-11 px-4 text-sm sm:px-5`}>
              Enviar <ArrowUp size={16} />
            </span>
          ) : (
            <span
              data-ghost="send"
              className={`${BTN_PRIMARY} h-11 w-11 ${text && mode === 'text' ? '' : 'bg-slate-200 text-slate-400'}`}
            >
              <ArrowUp size={18} />
            </span>
          )}
        </div>
      </div>
    </div>
  )
}

/** As ondas de pontos azuis da gravação (desenho). */
function Wave() {
  const heights = [4, 9, 6, 12, 7, 10, 5, 8, 11, 6, 4, 9]
  return (
    <span className="ml-auto hidden items-center gap-[3px] sm:flex">
      {heights.map((h, i) => (
        <span key={i} className="w-[3px] rounded-full bg-[#2563EB]/70" style={{ height: h }} />
      ))}
    </span>
  )
}

// ---------- avisos ("está de olho") ----------

export function NoticePanelLook({ status, children }: { status: string; children: ReactNode }) {
  return (
    <div className={NOTICE_PANEL}>
      <div className="flex items-center justify-between gap-3 px-1 pt-0.5">
        <p className="flex items-center gap-2 text-sm font-semibold text-[#0B1530]">
          <Eye size={16} className="text-[#2563EB]" aria-hidden="true" />
          {fill('{A nome} está de olho')}
        </p>
        <span className={`shrink-0 text-xs ${APP_MUTED}`}>{status}</span>
      </div>
      <ul className="relative mt-1 divide-y divide-slate-100">{children}</ul>
    </div>
  )
}

export function NoticeRowLook({
  kind,
  title,
  body,
  children,
}: {
  kind: 'payable' | 'warning'
  title: string
  body: string
  children?: ReactNode
}) {
  const Icon: LucideIcon = kind === 'payable' ? Wallet : TriangleAlert
  return (
    <div className="flex gap-3 py-3 pl-1">
      <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-amber-50 text-amber-700">
        <Icon size={19} aria-hidden="true" />
      </span>
      <div className="min-w-0 flex-1 pt-0.5">
        <p className="text-sm font-semibold text-[#0B1530]">
          <span className="sr-only">{kind === 'payable' ? 'Conta a pagar: ' : 'Atenção: '}</span>
          {title}
        </p>
        <p className="mt-0.5 text-sm leading-relaxed text-slate-600">{body}</p>
        {children}
      </div>
    </div>
  )
}

/** O recibo que fica no lugar do aviso resolvido. */
export function NoticeDoneLook({ text }: { text: string }) {
  return (
    <div className="flex items-center gap-3 px-1 py-3">
      <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
        <CircleCheck size={19} aria-hidden="true" />
      </span>
      <p className="min-w-0 flex-1 text-sm text-slate-700">{text}</p>
    </div>
  )
}

// ---------- Cérebro ----------

/** A linha do que falta, no topo do Cérebro ("Ainda não sei o horário de sábado." + "Me contar"). */
export function GapLineLook({ text, children }: { text: string; children?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 rounded-2xl bg-white px-4 py-2 ring-1 ring-black/10">
      <p className="flex min-h-11 items-center gap-2 text-[15px] text-[#0B1530]">
        <Sparkles size={16} aria-hidden="true" className="shrink-0 text-[#2563EB]" />
        {text}
      </p>
      {children}
    </div>
  )
}

export type FactOrigin = 'site' | 'chat'

export interface BrainFactLook {
  readonly text: string
  readonly origin: FactOrigin
  /** "9 nov". */
  readonly date: string
}

const ORIGIN: Record<FactOrigin, { icon: LucideIcon; text: string }> = {
  site: { icon: Globe, text: 'Do seu site' },
  chat: { icon: MessageSquareText, text: 'Você me contou no chat' },
}

/** Uma camada do Cérebro com as informações e a origem de cada uma ("Do seu site · 9 nov"). */
export function BrainLayerLook({
  layer,
  facts,
  shown,
}: {
  layer: 'identity' | 'finance'
  facts: readonly BrainFactLook[]
  /** Quantas já entraram (as linhas entram uma a uma). */
  shown?: number
}) {
  const visible = shown ?? facts.length
  const identity = layer === 'identity'
  const Icon = identity ? Building2 : CircleDollarSign
  return (
    <div className="rounded-2xl bg-white p-3 ring-1 ring-black/10 sm:p-4">
      <div className="flex items-start gap-3">
        <span
          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
            identity ? 'bg-blue-50 text-[#2563EB]' : 'bg-amber-50 text-amber-600'
          }`}
        >
          <Icon size={19} aria-hidden="true" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-2">
            <p className="font-semibold text-[#0B1530]">{identity ? 'Identidade' : 'Financeiro'}</p>
            <span className={`text-xs tabular-nums ${APP_MUTED}`}>
              {visible} {visible === 1 ? 'informação' : 'informações'}
            </span>
          </div>
          <ul className="mt-2 space-y-2">
            {facts.map((fact, i) => {
              const origin = ORIGIN[fact.origin]
              const OriginIcon = origin.icon
              return (
                <li key={fact.text} hidden={i >= visible}>
                  <span className="inline-block rounded-lg bg-[#F5F8FC] px-2.5 py-1 text-sm text-slate-700 ring-1 ring-black/5 [overflow-wrap:anywhere]">
                    {fact.text}
                  </span>
                  <span className={`mt-0.5 flex items-center gap-1 text-xs ${APP_MUTED}`}>
                    <OriginIcon size={12} aria-hidden="true" />
                    {`${origin.text} · ${fact.date}`}
                  </span>
                </li>
              )
            })}
          </ul>
        </div>
      </div>
    </div>
  )
}

// ---------- notas fiscais ----------

export interface DocumentLook {
  readonly issuer: string
  /** "3 nov · NFC-e 77". */
  readonly detail: string
  /** "R$ 212,40". */
  readonly total: string
}

/** O cartão "Notas de <mês>" (DocumentsMonth): resumo, as notas e o pacote do contador. */
export function DocumentsMonthLook({
  title,
  summary,
  documents,
  download,
}: {
  title: string
  summary: string
  documents: readonly DocumentLook[]
  download: ReactNode
}) {
  return (
    <div className="rounded-2xl bg-white p-4 ring-1 ring-black/10">
      <div className="flex items-center justify-between gap-2">
        <p className="min-w-0 font-semibold text-[#0B1530]">{title}</p>
        <span aria-hidden="true" className="-mr-2 flex shrink-0 items-center text-slate-600">
          <span className="flex h-11 w-11 items-center justify-center">
            <ChevronLeft size={18} />
          </span>
          <span className="flex h-11 w-11 items-center justify-center text-slate-300">
            <ChevronRight size={18} />
          </span>
        </span>
      </div>
      <p className={`mt-1 text-sm tabular-nums ${APP_MUTED}`}>{summary}</p>
      <ul className="mt-2 divide-y divide-slate-100">
        {documents.map((doc) => (
          <li key={doc.issuer} className="flex min-h-11 items-center gap-3 px-1 py-2">
            <FileText size={16} aria-hidden="true" className="shrink-0 text-[#5B6B86]" />
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium text-[#0B1530]">{doc.issuer}</span>
              <span className={`block truncate text-xs ${APP_MUTED}`}>{doc.detail}</span>
            </span>
            <span className="shrink-0 text-sm font-medium tabular-nums text-[#0B1530]">{doc.total}</span>
          </li>
        ))}
      </ul>
      <div className="mt-3">{download}</div>
    </div>
  )
}

export function DownloadIcon() {
  return <Download size={16} aria-hidden="true" />
}

/** O selo âmbar "Confira" de um campo que a leitura não garantiu. */
export function ConfiraTag() {
  return (
    <span className="mr-1.5 inline-flex rounded-full bg-amber-200/70 px-2 py-0.5 text-xs font-semibold text-amber-950">
      Confira
    </span>
  )
}

export interface FieldLook {
  readonly label: string
  readonly value: string
  /** O motivo do "Confira" (a leitura não garantiu este campo). */
  readonly flag?: string
}

/** A folha "Confira a nota" (DocumentReview), por cima do cartão. */
export function ReviewSheetLook({
  title,
  readFrom,
  fields,
  flagActions,
  footer,
  children,
}: {
  title: string
  readFrom: string
  fields: readonly FieldLook[]
  /** "Está certo" e "Corrigir", embaixo do campo marcado. */
  flagActions?: ReactNode
  footer?: string
  children?: ReactNode
}) {
  return (
    <div className="rounded-t-[24px] bg-white px-4 pb-4 pt-3 shadow-[0_-12px_32px_-16px_rgba(11,21,48,.35)] ring-1 ring-black/10">
      <span aria-hidden="true" className="mx-auto mb-2 block h-1 w-10 rounded-full bg-slate-200" />
      <p className="text-[17px] font-semibold text-[#0B1530]">{title}</p>
      <p className={`mt-0.5 flex items-center gap-1.5 text-sm ${APP_MUTED}`}>
        <FileText size={15} aria-hidden="true" />
        {readFrom}
      </p>
      <dl className="mt-2 grid grid-cols-2 gap-x-2 gap-y-1">
        {fields.map((f) => (
          <div
            key={f.label}
            className={f.flag ? 'col-span-2 rounded-xl bg-amber-50 px-3 py-2 ring-1 ring-amber-200' : 'px-3 py-1'}
          >
            <dt className={`text-xs ${APP_MUTED}`}>{f.label}</dt>
            <dd className="text-[15px] font-medium text-[#0B1530] [overflow-wrap:anywhere]">{f.value}</dd>
            {f.flag ? (
              <dd className="mt-1 text-sm text-amber-900">
                <ConfiraTag />
                {f.flag}
              </dd>
            ) : null}
            {f.flag && flagActions ? <dd className="mt-1.5 flex flex-wrap gap-2">{flagActions}</dd> : null}
          </div>
        ))}
      </dl>
      {footer ? <p className={`mt-2 border-t border-slate-100 pt-2 text-xs ${APP_MUTED}`}>{footer}</p> : null}
      {children ? <div className="mt-2 flex flex-wrap items-center gap-2">{children}</div> : null}
    </div>
  )
}

/** Um botão secundário do app em forma de pílula (desenho ou de verdade, pelo `LookButton`). */
export const SECONDARY_PILL = PILL_SECONDARY
