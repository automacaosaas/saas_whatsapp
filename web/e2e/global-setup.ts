// Antes de tudo: build do app, banco novo e backend no ar (support/backend.ts). A função devolvida é o teardown: para o
// backend e imprime os resumos (acessibilidade e console).
import fs from 'node:fs'
import { backendProblems, prepareTarget } from './support/backend.ts'
import { AUTH_DIR, BACKEND_LOG, REPORTS_DIR } from './support/env.ts'
import { clearRawReports, summarizeA11y, summarizeDiagnostics } from './support/report.ts'

export default async function globalSetup(): Promise<() => Promise<void>> {
  fs.rmSync(AUTH_DIR, { recursive: true, force: true })
  fs.mkdirSync(REPORTS_DIR, { recursive: true })
  clearRawReports()
  const backend = await prepareTarget()
  return async () => {
    await backend.stop()
    summarizeA11y()
    summarizeDiagnostics()
    const problems = backendProblems()
    if (problems.length) console.log(`Backend: ${problems.length} linhas de erro no log (${BACKEND_LOG}). Primeiras:\n${problems.slice(0, 10).join('\n')}`)
  }
}
