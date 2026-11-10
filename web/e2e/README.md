# Suíte e2e da Mira (acessibilidade, layout, fluxos e Lighthouse)

Roda contra um alvo "de produção": o build do Vite numa pasta temporária, um banco SQLite novo (`alembic upgrade head`)
e o backend do repositório servindo os dois, em modo demonstração (sem chave de IA nem de voz). Nunca usa o `app.db`,
o `.env` nem as portas 8000 e 5173: o backend roda com a pasta temporária como diretório atual, então o `.env` do
desenvolvedor não entra. O navegador é o Chrome instalado (`channel: "chrome"`); a suíte nunca baixa navegador.

## Como rodar (de `web/`)

| Comando | O que faz |
| --- | --- |
| `npm run e2e` | Tudo: cadastro (setup), acessibilidade e layout, fluxos e o site de apresentação |
| `npm run e2e:a11y` | Só o cadastro e a varredura de acessibilidade e layout (axe + checagens + passeio de Tab) |
| `npm run e2e:flows` | Só o cadastro e os fluxos |
| `npm run e2e:site` | Só o cadastro e o site de apresentação em `/` (herói, passagem do chat para o cadastro, `/` com sessão, menos movimento) |
| `npm run lighthouse` | Lighthouse (celular e computador) no site (`/` sem sessão), na tela de entrar, no Início, no Chat e no Cérebro |
| `npm run e2e:typecheck` | Confere os tipos da suíte (`tsconfig.e2e.json`; o `tsc -b` do build também confere) |

Variáveis: `E2E_PORT` (padrão 8150), `E2E_TMP` (padrão `<temp>/mira-e2e-<porta>`), `E2E_SKIP_BUILD=1` (reaproveita o
build da pasta temporária), `E2E_REACT_DEV=1` (build com o React de desenvolvimento, para os avisos do React aparecerem
nos fluxos), `E2E_PYTHON` (padrão `.venv` do repositório), `E2E_REPORTS` (pasta dos relatórios, padrão
`e2e/reports`; quem roda ao mesmo tempo que outra pessoa usa uma pasta própria, junto com `E2E_PORT` e `E2E_TMP`) e
`CHROME_PATH` (Chrome do Lighthouse).

## O que é conferido

Sem sessão, `/` é o site de apresentação (docs/MIRA_SITE.md); as telas de entrar do app abrem em `/criar-conta` e
`/entrar`, e o app instalado abre em `/inicio`.

- **axe** (`wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`, `best-practice`) em 375 × 812, 768 × 1024 e 1280 × 800:
  cadastro (passos 1 e 2), Entrar, "Como eu cuido dos seus dados", Início com os Primeiros passos e depois do "Agora não",
  Chat com a resposta e o recibo, Conversas, Criar, Rotinas, Cérebro (e a ficha da informação e o Ensinar), Conexões
  (e a folha de conectar), Planos, Privacidade, a Íris aberta no Cérebro e o balão de primeira vez, a folha de avisos
  ("De olho"), a folha "Mais" (celular), o menu da conta (tablet e computador) e a folha da nota depois do XML de uma
  NF-e sintética (`fixtures/nfe-sintetica.xml`). E o **site** em `/`: o topo como chega, a página inteira depois de
  rolar (as seções abaixo da dobra só se desenham perto da tela), o rosto do robô com uma frase, a versão parada (menos
  movimento) e o passeio de Tab (o primeiro foco é o "Pular para o conteúdo"; o foco não some sob as pílulas do topo).
- **Layout** nas mesmas telas (`support/probes.ts`): rolagem lateral da página, alvos de toque menores que 44 × 44 px
  (links e botões no meio de um texto ficam de fora), texto ou controle sob a barra de abas ou a Íris mesmo com a tela
  rolada até o fim, texto cortado em botões e títulos; e o passeio de Tab em Início, Chat e Cérebro (o foco aparece? fica
  coberto? o contorno é cortado?). Um corte de propósito só passa marcado: as prévias de uma linha da lista de Conversas
  (a última mensagem e o assunto) levam `data-truncate="preview"` e cortam com reticências (o texto inteiro continua no
  DOM e aparece na conversa aberta); qualquer outro corte conta.
- **Fluxos** (modo demonstração): cadastro e Primeiros passos, escolher o tipo de negócio, lembrete com Desfazer e em
  Rotinas, ensinar no Cérebro, a Íris no Cérebro com Esc devolvendo o foco (computador e celular), a tela de entrar sem
  erro no console, `prefers-reduced-motion: reduce` sem animação ou transição CSS acima de 0,01 s, manifesto e service
  worker. Erro no console, aviso do React ou resposta 5xx reprova o fluxo.
- **Site** (`site.e2e.ts`, projeto "site"): `/` sem sessão com CSP, `no-cache` e `Vary: Cookie`; o herói até o rosto
  (`data-engine` WebGL ou Canvas 2D, Pausar, Ver de novo, a rolagem que pula para o rosto, as frases do rosto); as
  âncoras da navegação; a página inteira sem rolagem lateral, sem arquivo faltando e com "em breve" no que ainda não
  funciona; a passagem (escrever no chat do site, "Criar conta grátis", nenhuma requisição e nada na URL, cadastro, a
  conversa começa com o texto uma vez só, recarregar não manda de novo, sair volta ao site); o chat vazio e as
  sugestões; a versão parada (sem canvas, nada animando); e `/` com sessão abrindo o app. Erro no console, aviso do
  React ou resposta 5xx reprova.

## Relatórios (fora do git)

- `e2e/reports/a11y-summary.json`: cada varredura, as violações (tela, largura, regra, impacto, alvos, ajuda) e o mesmo
  agrupado por regra e alvo; a tabela curta sai no fim da execução.
- `e2e/reports/flows-console.json`, `e2e/reports/reduced-motion.json`, `e2e/reports/playwright-results.json` e o
  relatório HTML do Playwright em `e2e/reports/playwright-html/`.
- `e2e/reports/lighthouse/`: JSON e HTML de cada tela e predefinição, e `summary.json` com as notas e as auditorias que
  não passaram.
- Capturas das falhas e traces dos fluxos ficam em `<E2E_TMP>/test-results/`; o log do backend em `<E2E_TMP>/backend.log`.
