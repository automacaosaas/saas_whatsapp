import { defineConfig } from '@playwright/test'
import { BASE_URL, REPORTS_DIR, STORAGE_STATE, TMP_DIR } from './e2e/support/env.ts'
import type { SuiteOptions } from './e2e/support/fixtures.ts'

// Suíte e2e da Luvela (veja e2e/README.md). Alvo "de produção": o build numa pasta temporária, um banco SQLite novo e o
// backend do repositório na porta E2E_PORT (padrão 8150), subidos pelo globalSetup. Navegador: o Chrome instalado
// (channel "chrome"); a suíte nunca baixa navegador.
export default defineConfig<SuiteOptions>({
  testDir: './e2e',
  testMatch: /.*\.(e2e|setup)\.ts$/,
  outputDir: `${TMP_DIR}/test-results`,
  globalSetup: './e2e/global-setup.ts',
  // Uma conta só por execução (o cadastro é lento de propósito): os testes rodam em fila, na ordem dos projetos.
  workers: 1,
  fullyParallel: false,
  retries: 0,
  forbidOnly: Boolean(process.env.CI),
  timeout: 90_000,
  expect: { timeout: 15_000 },
  reporter: [
    ['list'],
    ['html', { open: 'never', outputFolder: `${REPORTS_DIR}/playwright-html` }],
    ['json', { outputFile: `${REPORTS_DIR}/playwright-results.json` }],
  ],
  use: {
    baseURL: BASE_URL,
    channel: 'chrome',
    headless: true,
    locale: 'pt-BR',
    timezoneId: 'America/Sao_Paulo',
    viewport: { width: 1280, height: 800 },
    actionTimeout: 15_000,
    navigationTimeout: 30_000,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'off',
  },
  projects: [
    // Cria a conta pela tela, confere os Primeiros passos e guarda a sessão para os outros projetos.
    { name: 'setup', testMatch: /auth\.setup\.ts$/ },
    // axe e layout em cada tela e folha, em 375, 768 e 1280 px (e o passeio de Tab em Início, Chat e Cérebro).
    // (Sem trace: as violações reprovam de leve e cada uma guardaria um trace; a captura de tela da falha fica.)
    { name: 'a11y', testMatch: /a11y\.e2e\.ts$/, dependencies: ['setup'], use: { storageState: STORAGE_STATE, trace: 'off' } },
    // Fluxos em modo demonstração: erro no console, aviso do React ou 5xx reprova.
    { name: 'flows', testMatch: /flows\.e2e\.ts$/, dependencies: ['setup'], use: { storageState: STORAGE_STATE, strictConsole: true } },
    // O site de apresentação, versão 2 (docs/MIRA_SITE.md): a história do herói, "A Luvela em ação", as seções, a
    // passagem para o cadastro, "/" com sessão, menos movimento, sem JavaScript e a vitrine (o build público). Erro no
    // console, aviso do React ou 5xx reprova. (A acessibilidade do site fica no projeto "a11y", nas três larguras.)
    { name: 'site', testMatch: /site\.e2e\.ts$/, dependencies: ['setup'], use: { strictConsole: true } },
  ],
})
