/**
 * Os estados do robô da Luvela (no código, a "Íris") e o que cada um diz em palavras. O desenho é decoração
 * (`MiraOrb`, sempre `aria-hidden`); o estado sempre existe em texto, no rótulo de um botão ou numa região
 * `role="status"` de quem usa. Os textos são os do plano (docs/MIRA_BRAIN_PLAN.md, seção 3.2).
 */

/**
 * - `idle` (repouso): nada acontecendo; nada se move sozinho.
 * - `attention` (tem algo para você): aviso, lembrete vencendo, proposta esperando ou uma resposta nova.
 * - `listening` (ouvindo): gravando um áudio; o tamanho segue o volume da voz.
 * - `thinking` (pensando): esperando a resposta da Luvela.
 * - `acting` (agindo): fazendo algo que o dono aprovou.
 * - `done` (feito): concluiu uma tarefa (anotou, corrigiu, marcou um lembrete); fica 600 ms e volta.
 * - `error` (não deu): erro ou sem internet.
 */
export type IrisState = 'idle' | 'attention' | 'listening' | 'thinking' | 'acting' | 'done' | 'error'

/** Quanto tempo o "Feito" fica na tela antes de voltar ao repouso. */
export const IRIS_DONE_MS = 600

/** Antes disso a espera é normal, e um número correndo só distrairia. */
export const SHOW_TIME_AFTER_S = 8

/** "12 s", "1 min 5 s". */
export function elapsedText(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  if (s < 60) return `${s} s`
  const rest = s % 60
  return `${Math.floor(s / 60)} min${rest ? ` ${rest} s` : ''}`
}

/** "0:07", "1:00": o tempo de um áudio. */
export function clockText(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

export interface IrisInfo {
  /** Avisos abertos (o mesmo número da pílula "De olho"). */
  count?: number
  /** Segundos gravando (ouvindo) ou esperando (pensando). */
  seconds?: number
  /** O modo de trabalho da IA, como o servidor chama ("Pensando a fundo"); no modo demonstração, o do exemplo. */
  mode?: string
  /** A tarefa em poucas palavras (agindo), por exemplo "Guardando a nota…". */
  task?: string
  /** O que ficou pronto (feito), por exemplo "lembrete marcado para sexta, 9h". */
  result?: string
}

/** O estado da Íris em palavras, em primeira pessoa e em pt-BR. */
export function irisText(state: IrisState, info: IrisInfo = {}): string {
  switch (state) {
    case 'idle':
      return 'Falar com a Luvela'
    case 'attention': {
      const count = info.count ?? 0
      return count > 0 ? `Falar com a Luvela · ${noticeCount(count)}` : 'Falar com a Luvela'
    }
    case 'listening':
      return `Gravando áudio · ${clockText(info.seconds ?? 0)}`
    case 'thinking': {
      const base = `${info.mode ?? 'Pensando a fundo'}…`
      const seconds = info.seconds ?? 0
      return seconds >= SHOW_TIME_AFTER_S ? `${base} · ${elapsedText(seconds)}` : base
    }
    case 'acting':
      return info.task ?? 'Fazendo o que você aprovou…'
    case 'done':
      return info.result ? `Pronto: ${info.result}` : 'Pronto'
    case 'error':
      return 'Não consegui agora. Tento de novo?'
  }
}

/** "1 aviso", "3 avisos". */
export function noticeCount(count: number): string {
  return `${count} ${count === 1 ? 'aviso' : 'avisos'}`
}
