// O ramo da empresa, os primeiros passos e o que falta saber (F1.2). Quem calcula tudo é o servidor, a partir do que
// está guardado (o link do site, o Cérebro, as conexões, os lembretes); aqui só buscamos de novo quando isso muda.
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { api, ApiError, OFFLINE_MESSAGE } from './api'
import type { BrainLayer, CompanyProfile, Connector, GapReport, Me, SegmentId } from './types'

const asApiError = (err: unknown) => (err instanceof ApiError ? err : new ApiError(0, OFFLINE_MESSAGE))

// ---------- o perfil da empresa, um só para o app inteiro ----------
//
// O cartão "Primeiros passos" do Início, a etiqueta "Tipo de negócio" do Cérebro e o número da pílula "De olho" leem o
// mesmo perfil, guardado aqui (por e-mail, para nunca passar de uma conta para outra). A loja começa a buscar o perfil
// ao entrar, junto com o resto da empresa, e espera por ele só um pouco (ele é o pedido mais lento do servidor): o
// Início costuma abrir já com o cartão certo. Enquanto ele não chega, o Início segura os avisos de primeiro uso: nada
// aparece para sumir logo depois.

/** O perfil da empresa desta conta, e se a última busca dele falhou. */
export interface SharedProfile {
  email: string
  profile: CompanyProfile | null
  failed: boolean
}

const NO_PROFILE: SharedProfile = { email: '', profile: null, failed: false }
let shared: SharedProfile = NO_PROFILE
// Só a busca (ou gravação) mais recente vale: uma resposta atrasada nunca passa por cima de uma mais nova.
let profileRun = 0
// Muda quando algo de fora mudou o ramo ou os passos (o "Sim, acertou" numa conversa): quem mostra o perfil busca de novo.
let changes = 0
const profileListeners = new Set<() => void>()

function publish(next: SharedProfile) {
  shared = next
  for (const listener of [...profileListeners]) listener()
}

function subscribeProfile(listener: () => void) {
  profileListeners.add(listener)
  return () => {
    profileListeners.delete(listener)
  }
}

/** Guarda o perfil que acabou de chegar do servidor: todas as telas passam a mostrar este. */
export function rememberCompanyProfile(email: string, profile: CompanyProfile): void {
  profileRun += 1
  publish({ email, profile, failed: false })
}

/**
 * A busca do perfil desta conta falhou: o Início para de esperar por ele (o cartão tenta de novo na próxima mudança).
 * Um perfil que já estava aqui continua valendo.
 */
export function companyProfileFailed(email: string): void {
  publish({ email, profile: shared.email === email ? shared.profile : null, failed: true })
}

// A busca que está a caminho (a da entrada no app, por exemplo): quem monta logo depois aproveita a mesma.
let inflight: { email: string; promise: Promise<CompanyProfile> } | null = null

/** Busca o perfil e guarda para todas as telas. Com `reuse`, aproveita uma busca desta conta que já está a caminho. */
function loadProfile(email: string, reuse: boolean): Promise<CompanyProfile> {
  if (reuse && inflight?.email === email) return inflight.promise
  const at = ++profileRun
  const promise = api.company().then(
    (next) => {
      if (at === profileRun) publish({ email, profile: next, failed: false })
      return next
    },
    (err: unknown) => {
      if (at === profileRun) companyProfileFailed(email)
      throw err
    },
  )
  inflight = { email, promise }
  promise
    .finally(() => {
      if (inflight?.promise === promise) inflight = null
    })
    .catch(() => undefined)
  return promise
}

/**
 * A loja começa a buscar o perfil ao entrar: o cartão do Início aproveita a mesma busca. A promessa devolvida nunca
 * falha (o erro fica guardado como `failed`), para quem quiser esperar por ela sem tratar erro.
 */
export function primeCompanyProfile(email: string): Promise<void> {
  return loadProfile(email, true).then(
    () => undefined,
    () => undefined,
  )
}

/** Saiu da conta: o perfil dela não fica para quem entrar depois. */
export function forgetCompanyProfile(): void {
  profileRun += 1
  publish(NO_PROFILE)
}

/** O ramo ou os passos mudaram por fora das telas que mostram o perfil: elas buscam de novo. */
export function companyChanged(): void {
  changes += 1
  for (const listener of [...profileListeners]) listener()
}

/** O perfil desta conta como está agora (`profile: null` enquanto não chegou). */
export function useSharedProfile(email: string | undefined): SharedProfile {
  const state = useSyncExternalStore(subscribeProfile, () => shared, () => NO_PROFILE)
  return email && state.email === email ? state : NO_PROFILE
}

/**
 * Um valor do servidor que acompanha o app: busca ao montar e de novo sempre que `version` muda. Só a busca mais
 * recente vale: uma resposta atrasada nunca passa por cima de uma mais nova.
 */
function useServerValue<T>(load: () => Promise<T>, version: string) {
  const [value, setValue] = useState<T | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const run = useRef(0)

  const reload = useCallback(async () => {
    const at = ++run.current
    try {
      const next = await load()
      if (at === run.current) {
        setValue(next)
        setError(null)
      }
    } catch (err) {
      if (at === run.current) setError(asApiError(err))
    }
  }, [load])

  useEffect(() => {
    void reload()
  }, [reload, version])

  return { value, error, reload }
}

/** O que, no app, muda os primeiros passos ou o que falta: o site, o Cérebro, as conexões, as rotinas e os chats. */
export function workspaceVersion(parts: {
  me: Me | null
  brain: BrainLayer[]
  connectors?: Connector[]
  automations?: { id: string }[]
  threads?: { id: string }[]
  extra?: string | number | boolean
}): string {
  const facts = parts.brain.flatMap((layer) => [
    ...(layer.items ?? layer.facts.map((text) => ({ id: text }))).map((item) => item.id),
    ...(layer.proposals ?? []).map((item) => `p${item.id}`),
  ])
  const connected = (parts.connectors ?? []).filter((c) => c.connected).map((c) => c.id)
  return [
    parts.me?.user.email ?? '',
    parts.me?.company.site ?? '',
    parts.me?.plan ?? '',
    facts.join(','),
    connected.join(','),
    (parts.automations ?? []).length,
    (parts.threads ?? []).map((t) => t.id).join(','),
    String(parts.extra ?? ''),
  ].join('|')
}

/**
 * O ramo (ou meu palpite), a lista de ramos e os primeiros passos desta conta (`email`). Busca ao montar, quando
 * `version` muda e quando alguém avisa com `companyChanged()`; enquanto isso, mostra o último perfil que chegou (de
 * qualquer tela). `setSegment` grava e já devolve os passos novos, para todas as telas.
 */
export function useCompanyProfile(version: string, email: string | undefined) {
  const { profile } = useSharedProfile(email)
  const changed = useSyncExternalStore(subscribeProfile, () => changes, () => 0)
  const [error, setError] = useState<ApiError | null>(null)
  const mounted = useRef(false)

  const reload = useCallback(
    async (reuse = false) => {
      if (!email) return
      try {
        await loadProfile(email, reuse)
        setError(null)
      } catch (err) {
        setError(asApiError(err))
      }
    },
    [email],
  )

  // Ao montar, aproveita a busca que já está a caminho (a da entrada no app); depois de uma mudança, busca de novo.
  useEffect(() => {
    void reload(!mounted.current)
    mounted.current = true
  }, [reload, version, changed])

  const setSegment = useCallback(
    async (segment: SegmentId, source: 'owner' | 'mira' = 'owner') => {
      const next = await api.setSegment(segment, source)
      if (email) rememberCompanyProfile(email, next)
      return next
    },
    [email],
  )
  return { profile, error, reload, setSegment }
}

/** O que eu ainda não sei da empresa, na ordem em que vale perguntar, e quanto do essencial já sei. */
export function useBrainGaps(version: string) {
  // O ramo muda as perguntas: quando ele muda por fora (`companyChanged()`), o que falta é buscado de novo também.
  const changed = useSyncExternalStore(subscribeProfile, () => changes, () => 0)
  const { value, error, reload } = useServerValue<GapReport>(api.brainGaps, `${version}|${changed}`)
  return { report: value, error, reload }
}

const lowerFirst = (text: string) => text.charAt(0).toLowerCase() + text.slice(1)
// Uma pergunta de verdade (do roteiro ou do dono), mesmo quando termina com um pedido ("… com os preços.").
const isQuestion = (text: string) => text.includes('?')

/**
 * A linha do que falta: "Ainda não sei seus horários." pelo rótulo do roteiro; sem rótulo, a pergunta como veio
 * ("Vocês abrem no domingo?") ou, quando a lacuna é só um assunto ("Taxa de entrega por bairro"), "Ainda não sei: …".
 */
export function gapLine(gap: { label: string | null; question: string }): string {
  if (gap.label) return `Ainda não sei ${gap.label}.`
  return isQuestion(gap.question) ? gap.question : `Ainda não sei: ${lowerFirst(gap.question.trim())}.`
}

/** O rótulo do campo da resposta: a pergunta, ou "Me conte: …" quando a lacuna é só um assunto. */
export function gapQuestion(gap: { question: string }): string {
  const question = gap.question.trim()
  return isQuestion(question) ? question : `Me conte: ${lowerFirst(question)}`
}
