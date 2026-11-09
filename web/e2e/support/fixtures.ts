// O `test` da suíte: o do Playwright com o diagnóstico de cada teste (erros e avisos do console, erros da página e
// respostas 5xx do backend). Nos fluxos (`strictConsole`), qualquer erro, aviso do React ou 5xx reprova o teste; nas
// varreduras de acessibilidade, só fica registrado.
import { test as base, expect } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { DIAGNOSTICS_DIR, isProblem, slug } from './diagnostics.ts'
import type { Diagnostics } from './diagnostics.ts'

export interface SuiteOptions {
  /** Erros do console, avisos do React e respostas 5xx reprovam o teste. */
  strictConsole: boolean
}

export const test = base.extend<SuiteOptions & { diagnostics: Diagnostics }>({
  strictConsole: [false, { option: true }],
  diagnostics: [
    async ({ context, strictConsole }, use, testInfo) => {
      const diagnostics: Diagnostics = { console: [], pageErrors: [], serverErrors: [] }
      context.on('console', (message) => {
        const type = message.type()
        if (type !== 'error' && type !== 'warning') return
        diagnostics.console.push({ type, text: message.text().slice(0, 500), url: message.location().url })
      })
      context.on('weberror', (error) => diagnostics.pageErrors.push(String(error.error()).slice(0, 500)))
      context.on('response', (response) => {
        if (response.status() >= 500) diagnostics.serverErrors.push(`${response.status()} ${response.request().method()} ${response.url()}`)
      })

      await use(diagnostics)

      fs.mkdirSync(DIAGNOSTICS_DIR, { recursive: true })
      const name = testInfo.titlePath.slice(1).join(' ')
      fs.writeFileSync(
        path.join(DIAGNOSTICS_DIR, `${slug(testInfo.project.name)}--${slug(name)}.json`),
        JSON.stringify({ project: testInfo.project.name, test: testInfo.titlePath.slice(1).join(' › '), ...diagnostics }, null, 2),
      )
      if (strictConsole) {
        const problems = [
          ...diagnostics.pageErrors.map((e) => `erro da página: ${e}`),
          ...diagnostics.console.filter(isProblem).map((e) => `console.${e.type}: ${e.text}`),
          ...diagnostics.serverErrors.map((e) => `resposta ${e}`),
        ]
        expect.soft(problems, 'erros no console, avisos do React ou respostas 5xx durante o fluxo').toEqual([])
      }
    },
    { auto: true },
  ],
})

export { expect }
