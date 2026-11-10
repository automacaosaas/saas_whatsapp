// A passagem entre o site de apresentação ("/" para quem ainda não entrou) e o app (docs/MIRA_SITE.md, seção 11 e
// anexo A.1.4):
// - entrar: o texto que a pessoa escreveu no chat do site espera no sessionStorage desta aba (site/handoff.ts); depois
//   do cadastro ou do login, o app lê uma vez, apaga antes de enviar e abre a conversa nova com ele;
// - sair: navegação inteira para "/", para o servidor entregar o site (sem o cookie de sessão).
import { takePendingPrompt } from '../site/handoff'
import { NEW_CHAT_PATH, newChatState } from './newChat'
import type { NewChatState } from './newChat'

/** As telas de entrar do app (os botões do site levam para cá). */
export const SIGN_IN_PATH = '/entrar'
export const SIGN_UP_PATH = '/criar-conta'
/** Onde o app instalado abre (o `start_url` do manifesto): vem do cache na hora. */
export const START_PATH = '/inicio'

export type AuthMode = 'signup' | 'login'

/** O modo da tela de entrar pelo endereço: /criar-conta cria a conta; /entrar e /inicio entram. */
export function authModeForPath(pathname: string): AuthMode | undefined {
  const path = pathname.replace(/\/+$/, '').toLowerCase()
  if (path === SIGN_UP_PATH) return 'signup'
  if (path === SIGN_IN_PATH || path === START_PATH) return 'login'
  return undefined
}

export const pathForAuthMode = (mode: AuthMode) => (mode === 'signup' ? SIGN_UP_PATH : SIGN_IN_PATH)

export interface SignedInTarget {
  to: string
  state?: NewChatState
}

/**
 * Para onde ir logo depois de entrar (ou ao abrir /entrar, /criar-conta ou /inicio já com a sessão): com um pedido
 * escrito no site, a conversa nova com ele (lido uma vez e apagado aqui, antes de qualquer envio); sem, o Início.
 */
export function signedInTarget(take: () => string | null = takePendingPrompt): SignedInTarget {
  const text = take()
  return text ? { to: NEW_CHAT_PATH, state: newChatState(text) } : { to: '/' }
}

/** Sair: navegação inteira para "/" (o servidor, sem o cookie, entrega o site). */
export function goToSite(location: Pick<Location, 'assign'> = window.location): void {
  location.assign('/')
}
