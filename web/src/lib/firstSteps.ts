// O cartão "Primeiros passos" do Início (IN3) e o que muda em volta dele. Enquanto ele aparece, o Início fica só com a
// saudação, a caixa e o cartão (saem a pílula do topo, as sugestões e as abas), e os avisos que pedem o mesmo que o
// cartão (o site, o básico no Cérebro, o WhatsApp) saem da lista e do número da pílula "De olho".
//
// Se o cartão aparece é uma conta feita na hora, com o que já está guardado (o perfil da empresa, que a loja busca ao
// entrar, e o "Agora não" deste aparelho): o Início, a lista de avisos e a pílula decidem juntos já na primeira pintura,
// e nada aparece para sumir logo em seguida.
import { useSyncExternalStore } from 'react'
import { useLocation } from 'react-router-dom'
import { useSharedProfile } from './company'
import { screenFromPath } from './screens'
import { useStore } from './store'
import type { CompanyProfile, Notice } from './types'

/** Os avisos de primeiro uso: o cartão já pede a mesma coisa, com o passo a passo. */
export const FIRST_USE_NOTICES: ReadonlySet<string> = new Set(['welcome', 'brain_thin', 'whatsapp_missing'])

const DISMISS_KEY = 'mira-first-steps-dismissed'
const dismissKey = (email: string) => `${DISMISS_KEY}:${email}`

// "Agora não" desta visita (vale mesmo sem armazenamento local, numa aba privada) e quem precisa saber dele.
const dismissedNow = new Set<string>()
let dismissals = 0
const listeners = new Set<() => void>()

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

/** O dono já disse "Agora não" para o cartão, nesta conta e neste aparelho. */
export function firstStepsDismissed(email: string): boolean {
  if (dismissedNow.has(email)) return true
  try {
    return localStorage.getItem(dismissKey(email)) === '1'
  } catch {
    return false
  }
}

/** "Agora não": fica guardado no aparelho, por conta. Sem armazenamento (aba privada), vale até fechar o app. */
export function dismissFirstSteps(email: string): void {
  try {
    localStorage.setItem(dismissKey(email), '1')
  } catch {
    dismissedNow.add(email) // sem armazenamento local: o cartão some só nesta visita
  }
  dismissals += 1
  for (const listener of [...listeners]) listener()
}

/** Com este perfil, o cartão aparece: o ramo ainda não foi escolhido (o cartão pergunta) ou falta algum passo. */
export function cardShows(profile: CompanyProfile): boolean {
  return profile.segment === null || profile.firstSteps.done < profile.firstSteps.total
}

/**
 * O cartão "Primeiros passos" faz parte do Início desta conta agora. Enquanto o perfil não chegou (e a última busca não
 * falhou), conta como sim: os avisos de primeiro uso esperam a resposta, em vez de aparecer e sumir em seguida.
 */
export function useFirstStepsCard(): boolean {
  const { me } = useStore()
  const email = me?.user.email
  const { profile, failed } = useSharedProfile(email)
  useSyncExternalStore(subscribe, () => dismissals, () => 0)
  if (!email || firstStepsDismissed(email)) return false
  return profile ? cardShows(profile) : !failed
}

/** O cartão está na tela agora: só no Início (nas outras telas, a pílula conta todos os avisos). */
export function useFirstStepsOnScreen(): boolean {
  const { pathname } = useLocation()
  const card = useFirstStepsCard()
  return screenFromPath(pathname) === 'inicio' && card
}

/** Os avisos que a lista mostra (e a pílula conta): sem os de primeiro uso enquanto o cartão aparece. */
export function visibleNotices(notices: Notice[], firstSteps: boolean): Notice[] {
  return firstSteps ? notices.filter((n) => !FIRST_USE_NOTICES.has(n.kind)) : notices
}

/** Quantos avisos a pílula "De olho" conta, com a mesma regra da lista. */
export function useNoticeCount(notices: Notice[] | undefined): number | undefined {
  const firstSteps = useFirstStepsOnScreen()
  return notices ? visibleNotices(notices, firstSteps).length : undefined
}
