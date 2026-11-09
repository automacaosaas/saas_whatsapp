import type { AiTier, Me } from './types'

// Mesmos rótulos do backend (GET /me → ai). Valem enquanto um servidor antigo ainda não manda o campo.
const fallback: Record<AiTier, string> = {
  deep: 'Pensando a fundo',
  reply: 'Resposta rápida',
  fast: 'Vigia',
  creative: 'Criação',
}

/** Nome amigável do modo de trabalho da IA, para o dono perceber a adaptatividade sem jargão de modelo. */
export function aiLabel(me: Me | null | undefined, tier: AiTier): string {
  return me?.ai?.[tier] ?? fallback[tier]
}

/**
 * O modo da conversa com o dono, como o servidor escolhe (ai_router: owner_chat): no Grátis, a resposta rápida; nos
 * planos pagos, o nível de pensar a fundo.
 */
export function chatTier(me: Me | null | undefined): AiTier {
  return me?.plan === 'free' ? 'reply' : 'deep'
}

/** "Pensando a fundo" ou "Resposta rápida": o rótulo da espera na conversa com a Mira. */
export function chatLabel(me: Me | null | undefined): string {
  return aiLabel(me, chatTier(me))
}
