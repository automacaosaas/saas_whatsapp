# Suíte e2e da Luvela (acessibilidade, layout, fluxos, site e Lighthouse)

Roda contra um alvo "de produção": o build do Vite numa pasta temporária, um banco SQLite novo (`alembic upgrade head`)
e o backend do repositório servindo os dois, em modo demonstração (sem chave de IA nem de voz). Nunca usa o `app.db`,
o `.env` nem as portas 8000 e 5173: o backend roda com a pasta temporária como diretório atual, então o `.env` do
desenvolvedor não entra. O navegador é o Chrome instalado (`channel: "chrome"`); a suíte nunca baixa navegador.

O site tem um segundo alvo: a **vitrine**, o build público (`vite build --mode vitrine`), que a suíte builda em
`<E2E_TMP>/dist-vitrine` e serve como arquivos em `127.0.0.1`, na primeira porta livre entre 8160 e 8199,
menos a 8170, que é de um servidor de quem desenvolve (`support/vitrine.ts`). O servidor sobe no começo dos testes da vitrine e para no fim; nada é escrito em `web/dist` nem
em `web/dist-vitrine`, e nada sai da máquina.

## Como rodar (de `web/`)

| Comando | O que faz |
| --- | --- |
| `npm run e2e` | Tudo: cadastro (setup), acessibilidade e layout, fluxos e o site de apresentação |
| `npm run e2e:a11y` | Só o cadastro e a varredura de acessibilidade e layout (axe + checagens + passeio de Tab) |
| `npm run e2e:flows` | Só o cadastro e os fluxos |
| `npm run e2e:site` | Só o cadastro e o site de apresentação: `/` sem sessão (herói, âncoras, "A Luvela em ação", nota, Cérebro, perguntas, envelope, passagem para o cadastro), menos movimento, a vitrine e `/` com sessão |
| `npm run lighthouse` | Lighthouse (celular e computador) no site nos dois builds (`/` sem sessão e a vitrine), na tela de entrar, no Início, no Chat e no Cérebro |
| `npm run e2e:typecheck` | Confere os tipos da suíte (`tsconfig.e2e.json`; o `tsc -b` do build também confere) |

Variáveis: `E2E_PORT` (padrão 8150), `E2E_TMP` (padrão `<temp>/mira-e2e-<porta>`), `E2E_SKIP_BUILD=1` (reaproveita o
build da pasta temporária, e também o da vitrine), `E2E_REACT_DEV=1` (build com o React de desenvolvimento, para os avisos do React aparecerem
nos fluxos), `E2E_PYTHON` (padrão `.venv` do repositório), `E2E_REPORTS` (pasta dos relatórios, padrão
`e2e/reports`; quem roda ao mesmo tempo que outra pessoa usa uma pasta própria, junto com `E2E_PORT` e `E2E_TMP`) e
`CHROME_PATH` (Chrome do Lighthouse).

## O que é conferido

Sem sessão, `/` é o site de apresentação (docs/MIRA_SITE.md); as telas de entrar do app abrem em `/criar-conta` e
`/entrar`, e o app instalado abre em `/inicio`.

- **axe** (`wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`, `best-practice`) em 375 × 812, 768 × 1024 e 1280 × 800:
  cadastro (passos 1 e 2), Entrar, "Como eu cuido dos seus dados", Início com os Primeiros passos e depois do "Agora não",
  Chat com a resposta e o recibo, Conversas, Criar, Rotinas, Cérebro (e a ficha da informação e o Ensinar), Conexões
  (e a folha de conectar), Planos, Privacidade, o painel da Luvela aberto no Cérebro e o balão de primeira vez, a folha de avisos
  ("De olho"), a folha "Mais" (celular), o menu da conta (tablet e computador) e a folha da nota depois do XML de uma
  NF-e sintética (`fixtures/nfe-sintetica.xml`). E o **site** em `/`: o topo como chega, a página inteira depois de
  rolar (as seções abaixo da dobra só se desenham perto da tela), a cena de "A Luvela em ação" à espera do ok e
  terminada, a nota lida, o Cérebro depois do "Me contar", a órbita pausada, a vitrine na terceira tarefa, a versão
  parada (menos movimento) e o passeio de Tab (o
  primeiro foco é o "Pular para o conteúdo"; o foco não some sob as pílulas do topo).
- **Layout** nas mesmas telas (`support/probes.ts`): rolagem lateral da página, alvos de toque menores que 44 × 44 px
  (links e botões no meio de um texto ficam de fora), texto ou controle sob a barra de abas ou o botão flutuante da
  Luvela mesmo com a tela
  rolada até o fim, texto cortado em botões e títulos; e o passeio de Tab em Início, Chat e Cérebro (o foco aparece? fica
  coberto? o contorno é cortado?). Um corte de propósito só passa marcado: as prévias de uma linha da lista de Conversas
  (a última mensagem e o assunto) levam `data-truncate="preview"` e cortam com reticências (o texto inteiro continua no
  DOM e aparece na conversa aberta); qualquer outro corte conta. O botão flutuante é achado pelo nome ("Falar com a
  Luvela…"): nas telas em que ele flutua, a suíte confere que as checagens o enxergam (`expectFloatingButtonProbed`),
  para o seletor nunca ficar para trás sem ninguém notar.
- **Nome antigo** (`oldNameProbe`, em toda varredura): "Mira" ou "Íris" (palavra inteira, com maiúscula) no título da
  aba, no texto da página ou num nome acessível (aria-label, alt, title, placeholder…) reprova, com o achado
  `old-name`. As telas principais também conferem o título da aba ("Início · Luvela", "Cérebro · Luvela", e o do site).
- **Fluxos** (modo demonstração): cadastro e Primeiros passos, escolher o tipo de negócio, lembrete com Desfazer e em
  Rotinas, ensinar no Cérebro, o painel da Luvela no Cérebro com Esc devolvendo o foco (computador e celular), a tela
  de entrar sem erro no console, `prefers-reduced-motion: reduce` sem animação ou transição CSS acima de 0,01 s,
  manifesto e service worker. Erro no console, aviso do React ou resposta 5xx reprova o fluxo.
- **A lua do uso do mês** (no fim de `flows.e2e.ts`, com a API simulada, a 1440 px e a 390 px): 23% quieta e sem
  rótulo; 82% com o rótulo; Enter abre o detalhe (popover no computador, folha no celular) e Esc fecha com o foco de
  volta na lua; modo econômico; pausado com o aviso no lugar do campo; axe e layout com o detalhe aberto; e nenhuma
  rolagem lateral de 320 a 414 px. Cada resposta da API que traz a lua (`meter`) sai com a lua do teste no lugar.
- **Site** (`site.e2e.ts`, projeto "site"; spec v2, seção 7.3). No build do app (`/` sem sessão): CSP, `no-cache` e
  `Vary: Cookie`, as nove seções na ordem e o H1 de duas linhas; o herói termina sozinho em até 3,7 s do começo
  (`data-started-at` → `data-done-at`), com os cartões dentro do palco, sem botão de pausar, o ícone de ver de novo e
  a rolagem que pula para o fim; depois disso nada anima e a página não chama `requestAnimationFrame` por 3 s; cada
  âncora (navegação a 1280 px, rodapé a 390 px), cinco vezes, para a até 2 px de `scroll-padding-top` +
  `scroll-margin-top`; "A Luvela em ação": a primeira cena toca até o cartão em menos de 5 s e espera, o toque em
  Marcar termina (recibo, foco no recibo), "Agora não" não faz nada, as cinco situações a 390 e a 1280 px (a IA se
  apresenta, toda mensagem cabe no celular), o caminho só pelo teclado com o registro na ordem e o baralho no celular;
  a escolha e a conversa numa tela só (depois de uma escolha, as situações, os celulares até o rótulo e a legenda à
  vista juntos em 1366 × 768 e 1440 × 900; as situações, o celular da frente inteiro e o seletor em 390 × 844; as
  situações presas no alto com o cartão à vista em 360 × 640; as situações em até duas linhas, com o nome curto no
  celular); a vitrine de "Tudo o que ela faz" (uma tarefa no centro; planetas, setas, teclado, arrasto e um toque numa
  vizinha andam; troca sozinha a cada 5 s, segura com o mouse em cima, o pausar para e retoma, o primeiro gesto para
  de vez; o interruptor da nota na tarefa 04); a órbita (as onze na lista uma vez só, a entrada uma por vez na ordem,
  o giro só com o palco na tela, o mouse e o botão pausam, a mesma altura parada e girando, as onze em fileiras a
  390 px); nada animando nem `requestAnimationFrame` nas três seções fora da tela; o Cérebro (as frases se resolvem de 0s e 1s sem mudar o que o leitor de tela lê, e o "Me
  contar"); as perguntas e o `#instalar`; o envelope (`--p` de 0 a 1); a passagem do primeiro pedido para o cadastro
  (nenhuma requisição antes, nada na URL); uma luz por seção; a página inteira a 390, 768 e 1280 px (sem rolagem
  lateral, sem pedido falho, sem pedido para fora, sem folha de estilo à parte, o texto proibido, a poeira de dados);
  e a versão parada (a vitrine não troca sozinha, a órbita não gira); sem JavaScript, a vitrine rola para o lado com
  as seis alcançáveis e sem controle morto, e a órbita parada mostra as onze (também a 390 px). Na **vitrine**: a pasta sem `/entrar` nem `/criar-conta` (HTML e scripts), `robots.txt`,
  `sitemap.xml`, canonical e `og:url` em `https://luvela.com.br/`; "Abre em breve" exatamente duas vezes, nunca link
  nem botão; nenhuma caixa de texto; "Ver a Luvela em ação" leva à cena; as cenas tocam igual; e, depois do passeio
  inteiro, zero pedidos para fora da origem, zero falhas, nenhum `Set-Cookie`, nenhuma escrita em `localStorage`,
  `sessionStorage` ou `document.cookie` e nenhuma violação da CSP do app. Por fim, `/` com sessão abre o app. Erro no
  console, aviso do React ou resposta 5xx reprova.

## Relatórios (fora do git)

- `e2e/reports/a11y-summary.json`: cada varredura, as violações (tela, largura, regra, impacto, alvos, ajuda) e o mesmo
  agrupado por regra e alvo; a tabela curta sai no fim da execução.
- `e2e/reports/flows-console.json`, `e2e/reports/reduced-motion.json`, `e2e/reports/playwright-results.json` e o
  relatório HTML do Playwright em `e2e/reports/playwright-html/`.
- `e2e/reports/lighthouse/`: JSON e HTML de cada tela e predefinição, e `summary.json` com as notas e as auditorias que
  não passaram.
- Capturas das falhas e traces dos fluxos ficam em `<E2E_TMP>/test-results/`; o log do backend em `<E2E_TMP>/backend.log`.
