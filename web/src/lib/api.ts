// Cliente da API do backend. A sessão vai no cookie httpOnly; o front nunca toca no token.
import type {
  ActivityItem,
  Automation,
  BrainLayer,
  Carousel,
  CarouselPatch,
  CarouselRequest,
  CarouselSummary,
  Connector,
  ConnectorId,
  Me,
  MonthUsage,
  Notice,
  NoticesOverview,
  PermissionLevel,
  PhoneMessage,
  Plan,
  PlansCatalog,
  TeachableLayerId,
  Thread,
  CompanyProfile,
  GapReport,
  JobStatus,
  MeterState,
  SegmentId,
  UsageMeter,
} from './types'
import type { MessageVia, Transcription } from './types'
import type { Reminder } from './types'
import type { DismissReason, MessageFeedback, MiraAction } from './types'
import type { LearningSettings } from './types'
import type { MiraContext } from './screens'

/** O que vai junto de uma mensagem para a Luvela além do texto: a tela de onde o dono a chamou (o painel manda). */
export interface MessageOptions {
  context?: MiraContext
  /** "voice": o texto veio de um áudio do dono (a mensagem fica marcada "por voz"). Sem o campo: digitado. */
  via?: MessageVia
}

/**
 * O cabeçalho `X-Usage-State` de um 429 da lua do mês: `paused` (o mês encheu) ou `economy` (essa tarefa espera o dia 1º
 * no modo econômico, como ler o site de novo).
 */
export type UsageHeaderState = Extract<MeterState, 'paused' | 'economy'>

export class ApiError extends Error {
  status: number
  /** Veio da lua do mês (o 429 com `X-Usage-State`); `null` em qualquer outro erro. */
  usageState: UsageHeaderState | null
  constructor(status: number, message: string, usageState: UsageHeaderState | null = null) {
    super(message)
    this.status = status
    this.usageState = usageState
  }
}

export const OFFLINE_MESSAGE = 'Não consegui me conectar agora. Confira sua internet e tente de novo.'

/** Pediu demais em pouco tempo (429)? A mensagem do servidor já diz, em pt-BR, quando dá para tentar de novo. */
export const isRateLimited = (error: unknown) => error instanceof ApiError && error.status === 429

/** O estado da lua que veio com o erro (o mês encheu, ou a tarefa espera no econômico); `null` fora disso. */
export const usageStateOf = (error: unknown): UsageHeaderState | null => (error instanceof ApiError ? error.usageState : null)

/** O pedido não saiu porque o mês encheu (a caixa vira o aviso até o dia 1º). */
export const isUsagePaused = (error: unknown) => usageStateOf(error) === 'paused'

/** Lê `X-Usage-State` de uma resposta; só os dois valores conhecidos valem. */
export function readUsageState(res: Response): UsageHeaderState | null {
  const value = res.headers?.get?.('X-Usage-State')?.trim().toLowerCase()
  return value === 'paused' || value === 'economy' ? value : null
}

let onUsageState: ((state: UsageHeaderState) => void) | null = null

/** Quem guarda a lua (a loja) fica sabendo de todo erro que veio dela, para buscar a lua de novo. */
export function setUsageStateHandler(handler: ((state: UsageHeaderState) => void) | null) {
  onUsageState = handler
}

/** Para quem fala com o servidor por fora de `request` (o envio de notas): o mesmo aviso da lua. */
export function notifyUsageState(state: UsageHeaderState | null) {
  if (state) onUsageState?.(state)
}

// Nessas rotas o 401 não quer dizer "a sessão acabou": no login e no cadastro é senha errada, e quem sai já está saindo.
const NO_SESSION_PATHS = new Set(['/auth/login', '/auth/signup', '/auth/logout'])
let onUnauthorized: (() => void) | null = null

/**
 * Quem cuida da sessão (a loja) fica sabendo quando o servidor diz que ela acabou: senha trocada em outro aparelho,
 * "Sair de todos os aparelhos" ou o fim do prazo. Aí o app volta para a tela de entrar.
 */
export function setUnauthorizedHandler(handler: (() => void) | null) {
  onUnauthorized = handler
}

/**
 * Para quem fala com o servidor por fora de `request` (enviar uma nota com o nome do arquivo, baixar o pacote do
 * contador): o mesmo aviso de que a sessão acabou.
 */
export function notifyUnauthorized() {
  onUnauthorized?.()
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  // Um arquivo (o áudio do dono, por exemplo) vai como veio, com o tipo dele; o resto vai em JSON.
  const file = body instanceof Blob ? body : null
  let res: Response
  try {
    res = await fetch(`/api${path}`, {
      method,
      credentials: 'same-origin',
      headers: body === undefined ? undefined : { 'Content-Type': file ? file.type : 'application/json' },
      body: body === undefined ? undefined : (file ?? JSON.stringify(body)),
    })
  } catch {
    throw new ApiError(0, OFFLINE_MESSAGE)
  }
  if (res.status === 401 && !NO_SESSION_PATHS.has(path)) onUnauthorized?.()
  if (res.status === 204) return undefined as T
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    const detail = data?.detail
    const message =
      typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? 'Confira os campos e tente de novo.'
          : 'Algo deu errado. Tente de novo.'
    const usage = readUsageState(res)
    notifyUsageState(usage)
    throw new ApiError(res.status, message, usage)
  }
  return data as T
}

export const api = {
  me: () => request<Me>('GET', '/me'),
  /** Quem está usando o app, para abrir: sem sessão vem `{ me: null }` (200), e o navegador não registra um erro 401. */
  session: () => request<{ me: Me | null }>('GET', '/session'),
  signup: (b: { name: string; email: string; password: string; company: string }) => request<Me>('POST', '/auth/signup', b),
  login: (b: { email: string; password: string }) => request<Me>('POST', '/auth/login', b),
  logout: () => request<void>('POST', '/auth/logout'),
  setPlan: (plan: Plan) => request<Me>('POST', '/account/plan', { plan }),

  brain: () => request<{ layers: BrainLayer[] }>('GET', '/brain'),
  readSite: (url: string) => request<{ layers: BrainLayer[]; note: string }>('POST', '/brain/site', { url }),
  /** Você me ensina, corrige ou apaga uma informação; o servidor devolve o Cérebro já atualizado. */
  /** Com `key`, é a resposta a um lugar que eu perguntei ("Ainda não sei seus horários"). */
  teachFact: (layer: TeachableLayerId, text: string, options: { key?: string } = {}) =>
    request<{ layers: BrainLayer[] }>('POST', '/brain/facts', options.key ? { layer, text, key: options.key } : { layer, text }),
  correctFact: (id: string, text: string) => request<{ layers: BrainLayer[] }>('PATCH', `/brain/facts/${id}`, { text }),
  forgetFact: (id: string) => request<{ layers: BrainLayer[] }>('DELETE', `/brain/facts/${id}`),

  connections: () => request<{ connectors: Connector[] }>('GET', '/connections'),
  setConnection: (id: ConnectorId, connected: boolean, permission: PermissionLevel) =>
    request<{ connectors: Connector[] }>('PUT', `/connections/${id}`, { connected, permission }),

  automations: () => request<{ automations: Automation[] }>('GET', '/automations'),
  setAutomation: (id: string, active: boolean) =>
    request<{ automations: Automation[] }>('PATCH', `/automations/${id}`, { active }),

  threads: () => request<{ threads: { id: string; title: string }[] }>('GET', '/threads'),
  thread: (id: string) => request<Thread>('GET', `/threads/${id}`),
  /** "Apagar conversa": as mensagens saem de vez; o que a Luvela anotou no Cérebro e os lembretes continuam. */
  deleteThread: (id: string) => request<void>('DELETE', `/threads/${id}`),
  createThread: (text: string, options: MessageOptions = {}) => request<Thread>('POST', '/threads', { text, ...options }),
  sendMessage: (id: string, text: string, options: MessageOptions = {}) =>
    request<Thread>('POST', `/threads/${id}/messages`, { text, ...options }),
  decide: (threadId: string, messageId: string, decision: 'accept' | 'dismiss', reason?: DismissReason) =>
    request<{ message: Thread['messages'][number]; note: string | null }>(
      'POST',
      `/threads/${threadId}/messages/${messageId}/decision`,
      reason ? { decision, reason } : { decision },
    ),

  // ---------- ações tipadas da Luvela (F1.3) ----------
  /** Aprovar (o servidor executa e devolve o recibo) ou "Agora não"; descartar de novo só acrescenta o motivo. */
  decideAction: (id: string, decision: 'accept' | 'dismiss', reason?: DismissReason) =>
    request<{ action: MiraAction }>('POST', `/mira/actions/${id}/decision`, reason ? { decision, reason } : { decision }),
  undoAction: (id: string) => request<{ action: MiraAction }>('POST', `/mira/actions/${id}/undo`),
  /** O "Corrigir" do recibo de uma anotação: o Cérebro passa a dizer o texto certo. */
  correctAction: (id: string, text: string) =>
    request<{ action: MiraAction }>('POST', `/mira/actions/${id}/correct`, { text }),
  /** "Quero quando ficar pronto" no cartão do que falta (vira um pedido para a equipe). */
  actionInterest: (id: string) => request<{ action: MiraAction }>('POST', `/mira/actions/${id}/interest`),
  /** "Útil / não ajudou" numa resposta da Luvela (o último toque vale). */
  messageFeedback: (threadId: string, messageId: string, value: MessageFeedback) =>
    request<{ feedback: MessageFeedback }>('POST', `/threads/${threadId}/messages/${messageId}/feedback`, { value }),
  /** O áudio do dono vira texto (o servidor não guarda o áudio). `seconds`: quanto durou a gravação. */
  transcribe: (audio: Blob, seconds: number) =>
    request<Transcription>('POST', `/voice/transcriptions?seconds=${seconds.toFixed(1)}`, audio),

  /** Próxima mensagem para um cliente no WhatsApp. A última mensagem precisa ser do cliente. */
  assistReply: (customerName: string, messages: Pick<PhoneMessage, 'from' | 'text'>[]) =>
    request<{ reply: string }>('POST', '/assist/reply', { customerName, messages }),

  notices: () => request<NoticesOverview>('GET', '/notices'),
  dismissNotice: (id: string) => request<{ notices: Notice[] }>('POST', `/notices/${id}/dismiss`),
  activity: (limit: number) => request<{ items: ActivityItem[] }>('GET', `/activity?limit=${limit}`),

  // ---------- lembretes e contas a pagar do dono (F1.4) ----------
  /** Os abertos, na ordem em que eu vou avisar. */
  reminders: () => request<{ reminders: Reminder[] }>('GET', '/reminders'),
  /** "Feito". `dueAt`: a vez que a tela mostrava; repetir o mesmo toque não pula uma vez de um lembrete repetido. */
  completeReminder: (id: string, dueAt?: string) =>
    request<{ reminder: Reminder }>('POST', `/reminders/${id}/done`, dueAt ? { dueAt } : {}),
  /** "Adiar" até `until` (ISO; sem fuso, hora de Brasília). O servidor confere que é no futuro. */
  snoozeReminder: (id: string, until: string) =>
    request<{ reminder: Reminder }>('POST', `/reminders/${id}/snooze`, { until }),
  deleteReminder: (id: string) => request<void>('DELETE', `/reminders/${id}`),

  carousels: () => request<{ carousels: CarouselSummary[] }>('GET', '/carousels'),
  carousel: (id: string) => request<Carousel>('GET', `/carousels/${id}`),
  createCarousel: (body: CarouselRequest) => request<Carousel>('POST', '/carousels', body),
  updateCarousel: (id: string, patch: CarouselPatch) => request<Carousel>('PATCH', `/carousels/${id}`, patch),
  deleteCarousel: (id: string) => request<void>('DELETE', `/carousels/${id}`),

  /** Planos, preços e o que cada um inclui (fonte única: o servidor). Não depende de login. */
  plans: () => request<PlansCatalog>('GET', '/plans'),
  /** O uso do mês da empresa: as medidas (o Criar lê o capricho máximo delas) e a lua. */
  usage: () => request<MonthUsage>('GET', '/usage'),
  /** A lua do mês: a porcentagem, o estado, as partes e quando renova (nunca dinheiro). */
  usageMeter: () => request<UsageMeter>('GET', '/usage/meter'),

  // ---------- empresa e roteiro do ramo (F1.2) ----------
  /** O ramo (ou meu palpite), a lista de ramos e os primeiros passos do roteiro. */
  company: () => request<CompanyProfile>('GET', '/company'),
  /** `source` "mira": você confirmou o meu palpite ("Acertei?"); "owner": você escolheu na lista. */
  setSegment: (segment: SegmentId, source: 'owner' | 'mira' = 'owner') =>
    request<CompanyProfile>('PUT', '/company/segment', { segment, source }),
  /** O que eu ainda não sei, na ordem em que vale perguntar, e quanto do essencial eu já sei. */
  brainGaps: () => request<GapReport>('GET', '/brain/gaps'),
  /** O que falta para cada trabalho, calculado pelo servidor (plano, conexões e o que já existe de verdade). */
  jobs: () => request<{ jobs: JobStatus[] }>('GET', '/company/jobs'),
  /** Você confirma ou recusa uma informação que eu propus; o servidor devolve o Cérebro atualizado. */
  confirmFact: (id: string) => request<{ layers: BrainLayer[] }>('POST', `/brain/facts/${id}/confirm`),
  rejectFact: (id: string) => request<{ layers: BrainLayer[] }>('POST', `/brain/facts/${id}/reject`),

  // ---------- aprendizado (Privacidade e segurança, "Como eu fico melhor") ----------
  /** As chaves "Organizar meu Cérebro à noite" e "Ajudar a melhorar a Luvela" e o que o servidor tem ligado. */
  learningSettings: () => request<LearningSettings>('GET', '/learning/settings'),
  /** Liga ou desliga uma chave (a que não vem fica como está); o servidor devolve como ficou. */
  setLearningSettings: (change: Partial<Pick<LearningSettings, 'sleep' | 'network'>>) =>
    request<LearningSettings>('PUT', '/learning/settings', change),

  /** Tudo o que é da conta, em JSON (sem a senha). */
  exportData: () => request<unknown>('GET', '/account/export'),
  changePassword: (currentPassword: string, newPassword: string) =>
    request<void>('POST', '/account/password', { currentPassword, newPassword }),
  logoutAll: () => request<void>('POST', '/auth/logout-all'),
  deleteAccount: (password: string) => request<void>('DELETE', '/account', { password }),
}
