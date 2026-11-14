/** Studio inclui tudo do Pro, que inclui tudo do Grátis (veja lib/plans.ts). */
export type Plan = 'free' | 'pro' | 'studio'

/** Quanto o agente pode fazer em cada ferramenta conectada. */
export type PermissionLevel = 'read' | 'suggest' | 'approve' | 'auto'

export type ConnectorId = 'whatsapp' | 'google_maps' | 'gmail' | 'site' | 'payments' | 'instagram'

export interface Me {
  user: { name: string; email: string }
  /** `segment`: o ramo confirmado pelo dono (null: ainda não escolhido); `segmentLabel`, o nome dele na tela. */
  company: { name: string; site: string; segment?: SegmentId | null; segmentLabel?: string | null }
  plan: Plan
  agentMode: 'ai' | 'demo'
  /** Rótulos amigáveis de cada modo de trabalho da IA (ex.: "Pensando a fundo"). Leia com `aiLabel()`. */
  ai?: Record<AiTier, string>
  canSwitchPlan: boolean
  /** A voz do dono. Sem ela (ou desligada), a caixa não mostra o microfone. */
  voice?: VoiceSettings
  /** A lua do mês na hora em que a conta veio (sessão, login, cadastro, `/me`, troca de plano). A loja guarda à parte. */
  meter?: UsageMeter
}

export type AiTier = 'deep' | 'reply' | 'fast' | 'creative'

// ---------- a lua do mês (GET /usage/meter; `meter` em /me, /usage e nas respostas do chat) ----------

/**
 * ok (0–79%) · warning (80–99%) · economy (100% até 115%, Pro e Studio: respostas mais simples) · paused (115% no Pro
 * e no Studio, 100% no Grátis: a caixa vira um aviso até o dia 1º).
 */
export type MeterState = 'ok' | 'warning' | 'economy' | 'paused'

/** As partes do uso: Pedidos, Áudios, Notas fiscais e Leitura do site (carrosséis contam à parte). */
export type MeterPart = 'chat' | 'voice' | 'documents' | 'site'

export interface MeterPartUsage {
  key: MeterPart
  /** Quanto desta parte foi no mês (somam `percent`); `null`: o plano não inclui. */
  percent: number | null
  /** Usou algo, mas ficou com 0 (a tela diz "menos de 1%"). */
  tiny: boolean
}

/**
 * O uso do mês da empresa, em porcentagem do que o plano inclui. Nunca traz dinheiro, tokens nem modelo: o servidor faz
 * a conta e manda só a porcentagem, as datas e o estado.
 */
export interface UsageMeter {
  plan: Plan
  /** "AAAA-MM", o mês de São Paulo. */
  period: string
  /** Quando o mês renova, "AAAA-MM-DD" (sempre o dia 1º do mês seguinte). */
  resetsOn: string
  /** Inteiro de 0 a 100, piso; 100 só quando o mês encheu. */
  percent: number
  /** Usou algo, mas menos de 1%. */
  tiny: boolean
  state: MeterState
  /** Só em `economy`: quanto da reserva do modo econômico já foi, de 0 a 100 (piso). */
  economyReserve: number | null
  /** As quatro partes, sempre nesta ordem: chat, voice, documents, site. */
  parts: MeterPartUsage[]
  /** O que está pausado agora (`site` no econômico; todas as partes do plano quando pausado). */
  paused: MeterPart[]
  /** Os carrosséis do Studio, contados à parte (`null` fora do Studio). */
  carousels: { used: number; limit: number; premiumUsed: number; premiumLimit: number } | null
  /** "AAAA-MM-DD": no ritmo de agora, o mês enche antes de renovar (só em `ok` e `warning`, com as guardas do servidor). */
  fillsAround: string | null
  /** Ler o site: a primeira leitura não conta; reler é do Pro; `percent` é quanto uma releitura usa do mês. */
  siteRead: { firstIsFree: boolean; inPlan: boolean; percent: number | null }
  /** Modo demonstração (sem a IA ligada): só os áudios contam, e a conversa nunca é pausada pela lua. */
  demo: boolean
}

// ---------- avisos ("A Luvela está de olho") ----------

export type NoticeSeverity = 'info' | 'tip' | 'warning' | 'success'

export interface Notice {
  id: string
  kind: string
  severity: NoticeSeverity
  title: string
  body: string
  actionLabel: string | null
  actionHref: string | null
  createdAt: string
  /** No aviso de um lembrete que chegou na hora (kind "reminder"): o lembrete, para "Feito" e "Adiar". */
  reminder?: Reminder | null
}

export interface NoticesOverview {
  brief: string
  checkedAt: string
  notices: Notice[]
}

/** Avisos do aprendizado: a conferência da manhã ("Enquanto você dormia…") e "Sua semana com a Luvela". */
export type LearningNoticeKind = 'sleep_review' | 'weekly_summary'

// ---------- aprendizado (Privacidade e segurança, "Como eu fico melhor") ----------

/** As chaves do aprendizado da empresa e o que o servidor tem ligado (GET e PUT /api/learning/settings). */
export interface LearningSettings {
  /** "Organizar meu Cérebro à noite". */
  sleep: boolean
  /** "Ajudar a melhorar a Luvela" (contagens somadas entre empresas, sem dados de nenhuma). */
  network: boolean
  /** A organização da noite está ligada no servidor: sem isso, a chave nem aparece. */
  sleepAvailable: boolean
  /** A noite também usa o serviço de IA; sem isso, ela só usa regras. */
  sleepAi: boolean
  /** As contagens entre empresas estão ligadas no servidor. */
  networkAvailable: boolean
  /** Quando o dono mudou uma das chaves pela última vez. */
  changedAt: string | null
}

/** Estado da vigia no app: o resumo, quando a Luvela verificou e os avisos abertos. */
export interface Watch {
  brief: string
  checkedAt: Date
  notices: Notice[]
}

// ---------- histórico ----------

export type Actor = 'owner' | 'agent' | 'system'

export interface ActivityItem {
  id: string
  actor: Actor
  action: string
  summary: string
  createdAt: string
}

// ---------- Criar (carrosséis) ----------

export type SlideKind = 'cover' | 'content' | 'list' | 'quote' | 'cta'
export type CarouselGoal = 'sell' | 'teach' | 'engage'
export type CarouselStyle = 'mira' | 'light' | 'night'

export interface Slide {
  kind: SlideKind
  headline: string
  body: string
  bullets: string[]
  emoji: string | null
}

export interface Carousel {
  id: string
  title: string
  topic: string
  goal: CarouselGoal
  style: CarouselStyle
  caption: string
  slides: Slide[]
  createdAt: string
  updatedAt: string
}

export interface CarouselSummary {
  id: string
  title: string
  style: CarouselStyle
  slideCount: number
  createdAt: string
}

export interface CarouselRequest {
  topic: string
  goal: CarouselGoal
  slides: number
  style: CarouselStyle
  /** "Capricho máximo" (Studio): a IA mais capaz, com franquia própria no mês. Ausente = o carrossel comum. */
  premium?: boolean
}

export type CarouselPatch = Partial<Pick<Carousel, 'title' | 'caption' | 'style' | 'slides'>>

export interface Connector {
  id: ConnectorId
  name: string
  description: string
  feeds: string
  connected: boolean
  permission: PermissionLevel
  proOnly: boolean
  comingSoon: boolean
  /** A ligação de verdade existe? Hoje nenhuma: conectar só guarda a permissão. */
  live?: boolean
}

export type Control = 'agent' | 'human'

export interface PhoneMessage {
  id: string
  from: 'customer' | 'agent' | 'human'
  text: string
  time: string
}

export interface Conversation {
  id: string
  name: string
  phone: string
  color: string
  tag: string
  control: Control
  unread: number
  messages: PhoneMessage[]
  /** Conversa de exemplo, que mora só no navegador (ainda não veio do WhatsApp de verdade). */
  demo?: boolean
  /** Trocas de quem responde (Luvela ou você), escritas na conversa só para o dono. Fora de `messages` de propósito. */
  events?: ControlEvent[]
}

/** "Você assumiu a conversa · 14:02" / "A Luvela voltou a responder · 14:10": linha só para o dono, nunca vai ao cliente. */
export interface ControlEvent {
  id: string
  /** Quem passou a responder. */
  control: Control
  time: string
  /** Mensagem depois da qual a troca aconteceu (`null`: antes da primeira). */
  after: string | null
}

export interface Automation {
  id: string
  title: string
  description: string
  schedule: string
  channel: string
  active: boolean
  /** Conexão de que o canal da rotina precisa (`null`: nenhuma). */
  connectorId?: ConnectorId | null
  /** Essa conexão, quando ela não está ligada: a rotina está parada. */
  blockedBy?: ConnectorId | null
}

export interface Proposal {
  kind: 'automation' | 'connect' | 'brain'
  title: string
  steps: string[]
  description: string | null
  schedule: string | null
  channel: string | null
  connectorId: ConnectorId | null
  url: string | null
  /** `reading`: o dono aprovou a leitura do site e ela ainda está acontecendo (o recibo só vem no fim). */
  status: 'pending' | 'accepted' | 'dismissed' | 'reading'
  /** Desde quando o site está sendo lido (só em `reading`). */
  readingSince?: string | null
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
  proposal: Proposal | null
  /** Como o dono mandou: digitando ou por um áudio que virou texto (sem o campo: digitando). */
  via?: MessageVia
  /** F1.3: o que a Luvela fez ou pede nesta resposta (recibos e cartões), na ordem. */
  actions?: MiraAction[]
  /** F1.3: até 3 respostas rápidas para tocar ("Sexta, 9h"). */
  suggestions?: string[]
  /** F1.3: o "útil / não ajudou" que o dono deu nesta resposta. */
  feedback?: MessageFeedback | null
  /** F1.5: de que tela o dono mandou a mensagem (o painel da Luvela). */
  context?: { screen: string; entityType?: string | null; entityId?: string | null } | null
}

// ---------- ações tipadas da Luvela (F1.3) ----------

export type MessageFeedback = 'useful' | 'not_useful'

/** Motivos de um toque no "Agora não" (o código vai para os sinais de uso). */
export type DismissReason = 'not_now' | 'wrong' | 'already_doing' | 'not_needed'

export type MiraActionType =
  | 'remember_fact'
  | 'correct_fact'
  | 'forget_fact'
  | 'create_reminder'
  | 'create_payable'
  | 'show_requirements'
  | 'open_screen'
  | 'confirm_segment'
  | 'ingest_document'
  | 'accountant_package'

/** Um item do cartão "o que falta", calculado pelo servidor. */
export interface RequirementItem {
  id: string
  label: string
  status: 'ok' | 'plan' | 'soon' | 'missing'
  detail: string | null
  href: string | null
}

/**
 * Uma ação tipada: N0 e N3 já foram feitas pelo servidor (recibo, "Desfazer" quando dá); N2 espera o ok do dono
 * (cartão de aprovação). `payload` e `result` dependem do tipo (veja ActionCard.tsx).
 */
export interface MiraAction {
  id: string
  type: MiraActionType | string
  level: 'N0' | 'N1' | 'N2' | 'N3'
  status: 'pending' | 'executing' | 'executed' | 'failed' | 'dismissed' | 'undone'
  payload: Record<string, unknown>
  receipt: string | null
  error: string | null
  result: Record<string, unknown> | null
  canUndo: boolean
  threadId: string | null
  messageId: string | null
  createdAt: string
  decidedAt: string | null
  executedAt: string | null
  undoneAt: string | null
}

export interface Thread {
  id: string
  title: string
  messages: ChatMessage[]
  /** Na resposta de uma mensagem (POST): a lua do mês já com este pedido, sem outra ida ao servidor. */
  meter?: UsageMeter
}

export type LayerId = 'identity' | 'channels' | 'customers' | 'finance' | 'routines'

export interface BrainLayer {
  id: LayerId
  title: string
  description: string
  facts: string[]
  /** Os mesmos fatos, na mesma ordem, com id, origem e data (para ver de onde veio, corrigir ou apagar). */
  items?: BrainFact[]
  /** O que ainda espera o seu ok (uma dedução minha, um dado de nota fiscal, um valor em conflito). Não vale ainda. */
  proposals?: BrainFact[]
}

/** Camadas em que o dono me ensina, corrige e apaga. Rotinas espelha as rotinas aprovadas e muda na tela Rotinas. */
export type TeachableLayerId = Exclude<LayerId, 'routines'>

export interface BrainFact {
  id: string
  text: string
  /**
   * De onde eu aprendi: "site", "signup" (cadastro), "owner" (você me contou no Cérebro), "owner_edit" (você
   * corrigiu), "agent" (uma rotina que você aprovou) ou "connector:<id>" (quando você conectou a ferramenta).
   */
  source: string
  /** Quando eu aprendi (ou quando você corrigiu). */
  createdAt: string
  /** O lugar do fato no cérebro (ex.: "hours.week"), quando ele tem um. */
  key?: string | null
  /** De onde exatamente: "thread:<id>/message:<id>" (você me contou no chat), o link do site, "document:<id>"... */
  sourceRef?: string | null
  /** "internal" nunca vai para clientes nem para os carrosséis. */
  visibility?: 'public' | 'internal'
  /** "proposed": espera o seu ok; "confirmed": vale. */
  status?: 'proposed' | 'confirmed'
}

// ---------- planos e uso do mês (F1.1: GET /plans e GET /usage) ----------

/**
 * As medidas do mês. O limite que a pessoa vê é a lua (`UsageMeter`); estas são trilhos de uso justo, escondidos, e
 * regras de produto (os carrosséis do Studio, as leituras do site).
 */
export type UsageMetric =
  | 'owner_requests'
  | 'customer_replies'
  | 'carousels'
  | 'carousels_premium'
  | 'documents'
  | 'voice_seconds'
  | 'site_reads'

export interface PlanInfo {
  id: Plan
  name: string
  /** Preços em centavos de real. */
  monthlyCents: number
  annualCents: number
  /** Quanto o plano inclui por mês; 0 = não faz parte do plano; `null` = sem teto. Áudio em segundos. */
  limits: Record<UsageMetric, number | null>
  /** Quanto uso por mês este plano tem perto do anterior (Studio: 1,75 do Pro); `null` quando a conta não se compara. */
  usageVsPrevious: number | null
}

export interface PlansCatalog {
  currency: 'BRL'
  annualMonthsFree: number
  founderMonths: number
  /** A assinatura pelo app já existe? Enquanto não, a tela diz "em breve". */
  subscriptionOpen: boolean
  meters: UsageMetric[]
  /** O que já conta de verdade (atendimentos só com o WhatsApp de verdade). */
  liveMetrics: UsageMetric[]
  plans: PlanInfo[]
}

/** ok · warning (80% ou mais) · limit (acabou no mês) · not_included (o plano não inclui) · soon (ainda não conta). */
export type UsageState = 'ok' | 'warning' | 'limit' | 'not_included' | 'soon'

export interface UsageItem {
  metric: UsageMetric
  used: number
  limit: number | null
  remaining: number | null
  percent: number | null
  period: string
  state: UsageState
  /** O primeiro plano que inclui esta franquia (para "No Studio"); `null` se nenhum. */
  includedIn: Plan | null
}

export interface MonthUsage {
  plan: Plan
  /** "AAAA-MM", o mês de São Paulo. */
  period: string
  /** Quando o mês renova (dia 1º do mês seguinte), "AAAA-MM-DD". */
  resetsOn: string
  meters: UsageMetric[]
  items: UsageItem[]
  /** Modo demonstração: só os áudios contam. */
  demo: boolean
  /** A lua do mês (a mesma de GET /usage/meter). */
  meter: UsageMeter
}

// ---------- empresa: ramo, primeiros passos e o que falta (F1.2: /company, /brain/gaps, /company/jobs) ----------

/** O ramo da empresa, que escolhe o roteiro da Luvela (o que perguntar, que rotinas propor). */
export type SegmentId = 'restaurante_delivery' | 'beleza' | 'servicos' | 'generico'

export interface SegmentOption {
  id: SegmentId
  label: string
  /** Exemplos para o dono se achar ("Salão, barbearia, esmalteria..."). */
  hint: string
}

/** Meu palpite enquanto você não escolhe: `question` já diz de onde ele veio ("Pelo seu site, ..."). */
export interface SegmentGuess {
  segment: SegmentId
  label: string
  basis: 'site' | 'brain' | 'name'
  question: string
}

export type FirstStepAction =
  /** Colar o link do site, ali mesmo no cartão. */
  | { type: 'site' }
  /** Me contar um lugar do cérebro (abre a pergunta no Cérebro). */
  | { type: 'teach'; place: string; layer: TeachableLayerId; question: string; label: string }
  /** Um pedido pronto para a caixa de mensagem (sem enviar sozinho). */
  | { type: 'ask'; text: string }

export interface FirstStep {
  id: string
  title: string
  detail: string
  done: boolean
  /** O passo da vez (o primeiro que falta). */
  active: boolean
  action: FirstStepAction
}

export interface FirstSteps {
  segment: SegmentId
  segmentLabel: string
  done: number
  total: number
  steps: FirstStep[]
}

export interface CompanyProfile {
  segment: SegmentId | null
  segmentLabel: string | null
  guess: SegmentGuess | null
  segments: SegmentOption[]
  firstSteps: FirstSteps
}

export type GapImportance = 'high' | 'medium' | 'low'

/** Uma peça que eu ainda não sei. `label` completa "Ainda não sei ..."; sem ele, vale a pergunta. */
export interface BrainGap {
  key: string
  layer: TeachableLayerId
  question: string
  label: string | null
  importance: GapImportance
  /** "playbook" (o roteiro do ramo pede) ou de onde veio a lacuna ("owner_chat": você me perguntou e eu não sabia). */
  reason: string
  occurrences: number
}

export interface GapReport {
  segment: SegmentId
  segmentLabel: string
  playbook: { name: string; version: string }
  /** Quanto do essencial do roteiro eu já sei. */
  known: number
  total: number
  percent: number
  /** Na ordem em que vale a pena perguntar. */
  gaps: BrainGap[]
}

export type RequirementStatus = 'ok' | 'missing' | 'soon'

export interface JobRequirement {
  kind: 'plan' | 'connector' | 'feature' | 'place' | 'site'
  id: string
  label: string
  status: RequirementStatus
  /** "pronto", "falta" ou "em breve". */
  statusLabel: string
  detail: string
  /** Onde resolver agora (só no que falta e dá para fazer). */
  href: string | null
}

export interface JobStatus {
  id: string
  title: string
  state: 'ready' | 'missing' | 'soon'
  summary: string
  notifyWhenReady: boolean
  requirements: JobRequirement[]
}

// ---------- voz do dono (o áudio vira texto e não é guardado) ----------

/** O que o servidor diz da voz (no `GET /me`). */
export interface VoiceSettings {
  enabled: boolean
  /** O máximo de um áudio, em segundos. */
  maxSeconds: number
  /** Quem transforma a fala em texto, para a tela Privacidade (`null` com a voz desligada). */
  provider: string | null
}

export type MessageVia = 'text' | 'voice'

/** O áudio que virou texto. `confident: false`: o texto volta para a caixa, para o dono conferir antes de enviar. */
export interface Transcription {
  text: string
  durationSeconds: number
  language: string
  confident: boolean
}

// ---------- lembretes e contas a pagar do dono (F1.4: /reminders) ----------

export type ReminderKind = 'reminder' | 'payable'
export type ReminderRepeat = 'none' | 'daily' | 'weekly' | 'monthly' | 'yearly'

/** Datas em ISO 8601 com fuso, pensadas em America/Sao_Paulo (as telas mostram a hora de Brasília). */
export interface Reminder {
  id: string
  /** "payable": conta a pagar (pode ter valor e para quem). */
  kind: ReminderKind
  title: string
  note: string | null
  /** O vencimento. Num lembrete que se repete, a vez de agora. */
  dueAt: string
  /** Quando eu aviso: o vencimento ou, adiado, o horário do adiamento. */
  remindAt: string
  repeat: ReminderRepeat
  /** Repetição mensal ou anual: o dia combinado (1 a 31). */
  repeatDay: number | null
  amountCents: number | null
  payee: string | null
  status: 'open' | 'done' | 'cancelled'
  snoozedUntil: string | null
  /** A ação da Luvela que criou o lembrete (no chat), quando foi ela. */
  sourceActionId: string | null
  createdAt: string
  completedAt: string | null
}
