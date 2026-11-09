// O que conta como problema no console (sem importar o Playwright: o resumo do fim da execução usa daqui).
import path from 'node:path'
import { REPORTS_DIR } from './env.ts'

export const DIAGNOSTICS_DIR = path.join(REPORTS_DIR, 'diagnostics-raw')

export interface ConsoleEntry {
  type: string
  text: string
  url: string
}

export interface Diagnostics {
  console: ConsoleEntry[]
  pageErrors: string[]
  serverErrors: string[]
}

// Avisos do React (só aparecem no build de desenvolvimento, E2E_REACT_DEV=1). Outros avisos (como o do motion sobre o
// movimento reduzido do aparelho, só no build de desenvolvimento) ficam registrados sem reprovar.
const REACT_WARNING =
  /react|warning:|key" prop|act\(|hydrat|findDOMNode|forwardRef|defaultProps|flushSync|cannot update a component|maximum update depth/i

/** Erro do console, ou aviso que vem do React: os dois reprovam um fluxo. */
export function isProblem(entry: ConsoleEntry): boolean {
  return entry.type === 'error' || (entry.type === 'warning' && REACT_WARNING.test(entry.text))
}

export const slug = (text: string): string =>
  text
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^a-zA-Z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
    .toLowerCase()
    .slice(0, 120)
