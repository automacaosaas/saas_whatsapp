import type { AiTier, Me, UsageMeter } from './types'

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
 * planos pagos, o nível de pensar a fundo, menos no modo econômico (o mês encheu), que vai pela resposta rápida.
 */
export function chatTier(me: Me | null | undefined, meter?: UsageMeter | null): AiTier {
  return me?.plan === 'free' || meter?.state === 'economy' ? 'reply' : 'deep'
}

/** "Pensando a fundo" ou "Resposta rápida": o rótulo da espera na conversa com a Luvela. */
export function chatLabel(me: Me | null | undefined, meter?: UsageMeter | null): string {
  return aiLabel(me, chatTier(me, meter))
}
