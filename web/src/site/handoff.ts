/**
 * A passagem do texto do chat do site para o cadastro (docs/MIRA_SITE.md, seção 11). O site grava; o app lê depois do
 * cadastro ou do login, uma vez só, e começa uma conversa com o texto.
 *
 * Regras: nenhuma chamada de IA nem requisição no site; o texto nunca vai na URL; fica só no `sessionStorage` desta
 * aba (mesma origem); no máximo 1000 caracteres; vale 30 minutos; quem lê apaga antes de usar (recarregar não manda de
 * novo). Qualquer falha do armazenamento (modo privado, bloqueio) vira "não tem texto": o fluxo segue igual.
 */

export const HANDOFF_KEY = 'site:prompt'
export const HANDOFF_VERSION = 1
export const HANDOFF_MAX_CHARS = 1000
export const HANDOFF_TTL_MS = 30 * 60 * 1000

/** O que fica guardado: `{ "v": 1, "text": "…", "at": "<ISO>" }`. */
export interface PendingPrompt {
  v: typeof HANDOFF_VERSION
  text: string
  at: string
}

/** O pedaço do `Storage` que a passagem usa (o `sessionStorage` no navegador; um mapa nos testes). */
export type StorageLike = Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>

/** O `sessionStorage` desta aba, quando dá para usar (no build/SSR, ou bloqueado: nulo). */
function sessionStore(): StorageLike | null {
  try {
    return typeof window === 'undefined' ? null : window.sessionStorage
  } catch {
    return null
  }
}

/** Caracteres de controle e invisíveis que saem do texto (menos a tabulação e a quebra de linha). */
function unwanted(cp: number): boolean {
  if (cp === 0x09 || cp === 0x0a) return false
  return (
    cp < 0x20 ||
    (cp >= 0x7f && cp <= 0x9f) ||
    cp === 0xad ||
    (cp >= 0x200b && cp <= 0x200f) ||
    (cp >= 0x202a && cp <= 0x202e) ||
    (cp >= 0x2060 && cp <= 0x2069) ||
    cp === 0xfeff
  )
}

/**
 * O texto limpo: quebras de linha normalizadas, sem caracteres de controle ou invisíveis, sem espaço sobrando no fim
 * das linhas, no máximo duas quebras seguidas, sem espaços nas pontas e com no máximo 1000 caracteres (contando
 * caracteres de verdade, não metades de emoji).
 */
export function cleanPrompt(raw: string): string {
  let kept = ''
  for (const ch of raw.replace(/\r\n?/g, '\n')) {
    const cp = ch.codePointAt(0) ?? 0
    // Os separadores de linha e de parágrafo do Unicode viram uma quebra de linha comum.
    if (cp === 0x2028 || cp === 0x2029) kept += '\n'
    else if (!unwanted(cp)) kept += ch
  }
  const tidy = kept
    .replace(/[ \t]+\n/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim()
  return Array.from(tidy).slice(0, HANDOFF_MAX_CHARS).join('').trimEnd()
}

/** Grava o texto para o app. Devolve `false` quando não há o que gravar ou o armazenamento falhou. */
export function savePendingPrompt(
  text: string,
  storage: StorageLike | null = sessionStore(),
  now: Date = new Date(),
): boolean {
  const clean = cleanPrompt(text)
  if (!clean || !storage) return false
  const data: PendingPrompt = { v: HANDOFF_VERSION, text: clean, at: now.toISOString() }
  try {
    storage.setItem(HANDOFF_KEY, JSON.stringify(data))
    return true
  } catch {
    return false
  }
}

function isPendingPrompt(value: unknown): value is PendingPrompt {
  if (typeof value !== 'object' || value === null) return false
  const v = value as Record<string, unknown>
  return v.v === HANDOFF_VERSION && typeof v.text === 'string' && typeof v.at === 'string'
}

function readValid(storage: StorageLike, now: Date): string | null {
  let raw: string | null
  try {
    raw = storage.getItem(HANDOFF_KEY)
  } catch {
    return null
  }
  if (!raw) return null
  let data: unknown
  try {
    data = JSON.parse(raw)
  } catch {
    return null
  }
  if (!isPendingPrompt(data)) return null
  const age = now.getTime() - Date.parse(data.at)
  // Gravado no futuro (mais de 1 min) ou há mais de 30 min: não vale.
  if (!Number.isFinite(age) || age < -60_000 || age > HANDOFF_TTL_MS) return null
  return cleanPrompt(data.text) || null
}

/**
 * Para o app, depois do cadastro ou do login: o texto (ou nulo) — lido uma vez e apagado na hora, antes de qualquer
 * envio. Apaga também o que estava vencido ou estragado.
 */
export function takePendingPrompt(storage: StorageLike | null = sessionStore(), now: Date = new Date()): string | null {
  if (!storage) return null
  const text = readValid(storage, now)
  try {
    storage.removeItem(HANDOFF_KEY)
  } catch {
    // Sem como apagar: o texto continua lá, mas também não será lido de novo nesta tela.
  }
  return text
}

/** Só olha, sem apagar (a tela de cadastro mostra "Seu pedido: …"). */
export function peekPendingPrompt(storage: StorageLike | null = sessionStore(), now: Date = new Date()): string | null {
  return storage ? readValid(storage, now) : null
}
