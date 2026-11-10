/**
 * Os tempos dos sinais do nexo (docs/MIRA_SITE.md, seção 4.7), num módulo sem dependências: o realce do navegador
 * importa daqui sem trazer ícones nem marcas.
 */

/** Quantos ciclos os sinais correm quando o diagrama entra na tela (depois param). */
export const SIGNAL_CYCLES = 3
/** De quanto em quanto tempo começa um ciclo. */
export const SIGNAL_PERIOD_MS = 2400
/** Quanto um sinal leva do nó ao centro. */
export const SIGNAL_TRAVEL_MS = 900
/** O intervalo entre os nós de um mesmo ciclo (cascata). */
export const SIGNAL_STAGGER_MS = 140
/** A fração do diagrama à vista para os sinais começarem. */
export const SIGNAL_THRESHOLD = 0.35
