// O resumo do fim da execução: junta as varreduras (e2e/reports/a11y-raw/) num JSON só, agrupando a mesma regra e o
// mesmo alvo entre larguras e telas, e imprime uma tabela curta. Faz o mesmo com o diagnóstico do console.
import fs from 'node:fs'
import path from 'node:path'
import { A11Y_RAW_DIR, A11Y_SUMMARY, FLOWS_REPORT } from './env.ts'
import type { ScanRecord } from './audit.ts'
import { DIAGNOSTICS_DIR, isProblem } from './diagnostics.ts'
import type { Diagnostics } from './diagnostics.ts'

const IMPACT_ORDER: Record<string, number> = { critical: 0, serious: 1, moderate: 2, minor: 3, unknown: 4 }

function readJsonDir<T>(dir: string): T[] {
  if (!fs.existsSync(dir)) return []
  return fs
    .readdirSync(dir)
    .filter((f) => f.endsWith('.json'))
    .sort()
    .map((f) => JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')) as T)
}

export function clearRawReports(): void {
  fs.rmSync(A11Y_RAW_DIR, { recursive: true, force: true })
  fs.rmSync(DIAGNOSTICS_DIR, { recursive: true, force: true })
}

const pad = (text: string, size: number) => (text.length > size ? `${text.slice(0, size - 1)}…` : text.padEnd(size))

/** Grava e2e/reports/a11y-summary.json e imprime a tabela. Sem varreduras nesta execução, não mexe no resumo antigo. */
export function summarizeA11y(): void {
  const records = readJsonDir<ScanRecord>(A11Y_RAW_DIR)
  if (!records.length) return

  // Uma linha por tela × largura × regra (route, viewport, rule, impact, targets, help).
  const rows = records.flatMap((r) =>
    r.violations.map((v) => ({
      route: r.state,
      path: r.route,
      viewport: r.viewport,
      rule: v.rule,
      impact: v.impact,
      targets: v.targets,
      help: v.help,
    })),
  )

  // A mesma regra no mesmo alvo, juntando larguras e telas.
  const byTarget = new Map<
    string,
    { rule: string; impact: string; help: string; helpUrl: string; target: string; html: string; summary: string; states: Set<string>; viewports: Set<string> }
  >()
  for (const r of records) {
    for (const v of r.violations) {
      v.targets.forEach((target, i) => {
        const key = `${v.rule}|${target}`
        const entry =
          byTarget.get(key) ??
          {
            rule: v.rule,
            impact: v.impact,
            help: v.help,
            helpUrl: v.helpUrl,
            target,
            html: v.html[i] ?? '',
            summary: v.summaries?.[i] ?? v.summary,
            states: new Set<string>(),
            viewports: new Set<string>(),
          }
        entry.states.add(r.state)
        entry.viewports.add(r.viewport)
        byTarget.set(key, entry)
      })
    }
  }
  const violations = [...byTarget.values()]
    .sort((a, b) => (IMPACT_ORDER[a.impact] ?? 9) - (IMPACT_ORDER[b.impact] ?? 9) || a.rule.localeCompare(b.rule))
    .map((e) => ({ ...e, states: [...e.states], viewports: [...e.viewports] }))

  const byLayout = new Map<string, { kind: string; target: string; details: Set<string>; states: Set<string>; viewports: Set<string> }>()
  for (const r of records) {
    for (const p of r.layout) {
      const key = `${p.kind}|${p.target}`
      const entry = byLayout.get(key) ?? { kind: p.kind, target: p.target, details: new Set<string>(), states: new Set<string>(), viewports: new Set<string>() }
      entry.details.add(`${r.viewport}: ${p.detail}`)
      entry.states.add(r.state)
      entry.viewports.add(r.viewport)
      byLayout.set(key, entry)
    }
  }
  const layout = [...byLayout.values()]
    .sort((a, b) => a.kind.localeCompare(b.kind) || a.target.localeCompare(b.target))
    .map((e) => ({ kind: e.kind, target: e.target, details: [...e.details], states: [...e.states], viewports: [...e.viewports] }))

  const incomplete = new Map<string, Set<string>>()
  for (const r of records) for (const i of r.incomplete) incomplete.set(i.rule, (incomplete.get(i.rule) ?? new Set()).add(r.state))

  fs.mkdirSync(path.dirname(A11Y_SUMMARY), { recursive: true })
  fs.writeFileSync(
    A11Y_SUMMARY,
    JSON.stringify(
      {
        generatedAt: new Date().toISOString(),
        scans: records.map((r) => ({ state: r.state, path: r.route, viewport: r.viewport, violations: r.violations.length, layout: r.layout.length, unstable: r.unstable })),
        rows,
        violations,
        layout,
        needsReview: [...incomplete.entries()].map(([rule, states]) => ({ rule, states: [...states] })),
      },
      null,
      2,
    ),
  )

  const lines = [
    '',
    `Acessibilidade: ${records.length} varreduras, ${rows.length} violações (${violations.length} pares regra × alvo), ${layout.length} problemas de layout.`,
    `${pad('regra', 26)} ${pad('impacto', 9)} ${pad('larguras', 26)} ${pad('telas', 40)} alvo`,
  ]
  for (const v of violations) {
    lines.push(`${pad(v.rule, 26)} ${pad(v.impact, 9)} ${pad(v.viewports.join(','), 26)} ${pad(v.states.join(','), 40)} ${v.target}`)
  }
  const kinds = new Map<string, number>()
  for (const p of layout) kinds.set(p.kind, (kinds.get(p.kind) ?? 0) + 1)
  lines.push(`Layout: ${[...kinds.entries()].map(([k, n]) => `${k} ${n}`).join(', ') || 'nada'}`)
  lines.push(`Resumo completo: ${A11Y_SUMMARY}`, '')
  console.log(lines.join('\n'))
}

/** Junta o diagnóstico do console de cada teste em e2e/reports/flows-console.json. */
export function summarizeDiagnostics(): void {
  const entries = readJsonDir<Diagnostics & { project: string; test: string }>(DIAGNOSTICS_DIR)
  if (!entries.length) return
  const problems = entries
    .map((e) => ({
      project: e.project,
      test: e.test,
      pageErrors: e.pageErrors,
      console: e.console.filter(isProblem),
      otherWarnings: e.console.filter((c) => !isProblem(c)),
      serverErrors: e.serverErrors,
    }))
    .filter((e) => e.pageErrors.length || e.console.length || e.otherWarnings.length || e.serverErrors.length)
  fs.mkdirSync(path.dirname(FLOWS_REPORT), { recursive: true })
  fs.writeFileSync(FLOWS_REPORT, JSON.stringify({ generatedAt: new Date().toISOString(), tests: entries.length, problems }, null, 2))
  const errors = problems.reduce((n, p) => n + p.pageErrors.length + p.console.length + p.serverErrors.length, 0)
  console.log(`Console: ${errors} erros/avisos do React/5xx em ${problems.length} de ${entries.length} testes (${FLOWS_REPORT}).`)
}
