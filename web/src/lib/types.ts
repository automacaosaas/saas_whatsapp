export type Plan = 'free' | 'pro'

/** Quanto o agente pode fazer em cada ferramenta conectada. */
export type PermissionLevel = 'read' | 'suggest' | 'approve' | 'auto'

export type ConnectorId = 'whatsapp' | 'google_maps' | 'gmail' | 'site' | 'payments' | 'instagram'

export interface Me {
  user: { name: string; email: string }
  company: { name: string; site: string }
  plan: Plan
  agentMode: 'ai' | 'demo'
  canSwitchPlan: boolean
}

export interface Connector {
  id: ConnectorId
  name: string
  description: string
  feeds: string
  connected: boolean
  permission: PermissionLevel
  proOnly: boolean
  comingSoon: boolean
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
}

export interface Automation {
  id: string
  title: string
  description: string
  schedule: string
  channel: string
  active: boolean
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
  status: 'pending' | 'accepted' | 'dismissed'
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
  proposal: Proposal | null
}

export interface Thread {
  id: string
  title: string
  messages: ChatMessage[]
}

export type LayerId = 'identity' | 'channels' | 'customers' | 'finance' | 'routines'

export interface BrainLayer {
  id: LayerId
  title: string
  description: string
  facts: string[]
}

export type AgentMode = 'auto' | 'suggest'
