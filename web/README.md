# web — interface da Mira

Painel do dono da empresa: cadastro e login, tela inicial com a Mira e os avisos ("A Mira está de olho"), chat com
propostas para aprovar, conexões com níveis de permissão, cérebro da empresa em camadas, rotinas, planos (Grátis, Pro e
Studio), Criar (carrosséis do Instagram, no Studio) e Privacidade e segurança (histórico, baixar os dados, trocar a
senha, sair de todos os aparelhos e apagar a conta). Instalável como aplicativo (PWA). A especificação do produto está
em `docs/MIRA_PRODUCT.md`.

Aqui também mora o **site de apresentação**, a página em `/` para quem ainda não entrou (veja "Site de apresentação",
abaixo, e a especificação em `docs/MIRA_SITE.md`).

## O que vem do backend (FastAPI, rotas `/api`)

- conta, login e sessão (cookie httpOnly);
- cérebro, conexões, rotinas e conversas com a Mira, salvos no banco;
- avisos e histórico (a loja busca os avisos ao entrar e a cada minuto, só com a tela à vista);
- carrosséis do Criar (gerar exige o Studio; ver, editar e apagar valem em qualquer plano);
- a Mira: com `ANTHROPIC_API_KEY` no `.env` ela usa o Claude; sem chave, responde em modo demonstração.

A tela **Conversas** (clientes no WhatsApp) ainda é demonstração local, até o WhatsApp oficial ser ligado. As respostas
da Mira e a sugestão no modo manual vêm do servidor (`POST /api/assist/reply`); se ele falhar, as regras de
`src/lib/agent.ts` respondem, sem inventar dados que não estão no cérebro.

## Rodar localmente

Na raiz do projeto:

```bash
.venv/Scripts/python.exe -m alembic upgrade head
```

```bash
.venv/Scripts/python.exe -m uvicorn app.main:app --port 8000
```

Em outro terminal:

```bash
npm --prefix web run dev
```

Abra `http://localhost:5173`. O Vite repassa `/api` para o backend na porta 8000.

## Comandos

| Comando | O que faz |
|---|---|
| `npm run dev` | servidor de desenvolvimento (sem service worker); o site fica em `/site.html` |
| `npm run build` | checa os tipos e gera `dist/` com o app, o site pré-renderizado (`dist/site.html`), manifesto e service worker |
| `npm run lint` | ESLint |
| `npm test` | testes (Vitest + Testing Library, ambiente jsdom) |
| `npm run test:watch` | testes no modo observação |
| `npm run e2e` | suíte e2e inteira (Playwright): cadastro, acessibilidade e layout, fluxos e o site |
| `npm run e2e:a11y` | só o cadastro e a varredura de acessibilidade e layout (axe, alvos de 44 px, rolagem lateral, Tab), com o site |
| `npm run e2e:flows` | só o cadastro e os fluxos em modo demonstração |
| `npm run e2e:site` | só o cadastro e o site em `/` (herói, passagem do chat para o cadastro, `/` com sessão, versão parada) |
| `npm run e2e:typecheck` | confere os tipos da suíte e2e |
| `npm run lighthouse` | Lighthouse (celular e computador) no site (`/` sem sessão), em Entrar, Início, Chat e Cérebro |
| `npm run icons` | regera os ícones do PWA a partir de `public/logo.svg` |

## Testes de ponta a ponta (e2e) e Lighthouse

A suíte fica em `e2e/` (detalhes em `e2e/README.md`). Ela faz o build numa pasta temporária, cria um banco SQLite
novo, sobe o backend do repositório em modo demonstração e usa o Chrome instalado (nunca baixa navegador). Nunca toca no
`app.db`, no `.env` nem nas portas 8000 e 5173. Da raiz do projeto:

```bash
E2E_PORT=8150 npm --prefix web run e2e          # tudo (cerca de 10 min)
E2E_PORT=8150 npm --prefix web run e2e:a11y     # acessibilidade e layout
E2E_PORT=8150 npm --prefix web run lighthouse   # notas do Lighthouse (cerca de 5 min)
```

No PowerShell, defina antes `$env:E2E_PORT = "8150"`. Outras variáveis: `E2E_TMP` (pasta temporária), `E2E_REPORTS`
(pasta dos relatórios, padrão `e2e/reports`, fora do git), `E2E_SKIP_BUILD=1` (reaproveita o build) e `CHROME_PATH`.
Não rode a suíte e o Lighthouse ao mesmo tempo na mesma porta. Metas: nenhuma violação séria ou crítica do axe em 375,
768 e 1280 px, nenhuma rolagem lateral, todos os fluxos passando sem erro no console, e Lighthouse com acessibilidade e
boas práticas a partir de 95. No site (`/`), a meta é mais alta: 0 violações do axe, Lighthouse no celular com
desempenho a partir de 90 e 100 em acessibilidade, boas práticas e SEO.

## Site de apresentação (`/`)

A página pública para quem ainda não entrou: o herói com as partículas (pontos → uma loja → o nexo → o rosto do
robô), as seções 01 a 09 com o app em ação e o chat "Por onde começamos?", que leva o pedido para o cadastro. A
especificação, com todo o texto, está em `docs/MIRA_SITE.md`. O nome do produto sai de uma constante só,
`BRAND.name` em `src/site/brand.ts`; todo texto do site passa por `fill()` (`{nome}`, `{a nome}`, `{ela}`…).

**Como é construído.** O mesmo `npm run build` faz o app e o site. O Vite builda as duas entradas (`index.html` e
`site.html`); no fim, o plugin `vite-plugin-site.ts` renderiza `src/site/entry-server.tsx` em Node (React no servidor)
e grava `dist/site.html` pronto, com o CSS do site embutido (Tailwind próprio, `tailwind.site.config.js`), o preload
das duas fontes e as cópias `.br` e `.gz`. O build falha se o render quebrar ou se um `id` se repetir. No navegador, o
site começa sem React: `src/site/main.ts` (menos de 3 KB comprimido) liga os realces sob demanda (herói, fio do
nexo, revelar, nexo, chat, perguntas); só as cenas do 03 e do 06 são ilhas React, hidratadas quando chegam perto da
tela. O motor de partículas (`src/site/particles/`, WebGL ou Canvas 2D) carrega depois do `load`, numa folga do navegador.

**Como é servido.** O backend (`app/core/web_build.py`) olha só o cookie de sessão em `/`: sem ele, `site.html`; com
ele, o app. As duas respostas levam `Vary: Cookie`, `no-cache` e a mesma CSP (sem CDN: fontes do `@fontsource`,
nenhum script solto). As rotas do app para entrar são `/entrar` e `/criar-conta` (os botões do site vão para lá), e
sair volta para `/` com a página inteira. O service worker do app não baixa nada do site e busca `/` sempre na rede
(sem resposta em 3 s ou sem internet, abre o app do cache); o app instalado abre em `/inicio`. O texto escrito no chat
do site vai para o cadastro pelo `sessionStorage` (nunca na URL, até 1000 caracteres; `src/site/handoff.ts`), e o app
começa a conversa com ele depois do cadastro ou do login, uma vez só. Nenhuma chamada de IA antes do cadastro.

**Como ver na sua máquina.**
- Desenvolvimento: `npm --prefix web run dev` e abra `http://localhost:5173/site.html` (a página renderizada na hora,
  com as animações; o `/` do servidor de desenvolvimento continua sendo o app).
- Como vai para o ar: `npm --prefix web run build`, suba o backend (`uvicorn` na porta 8000, como em "Rodar
  localmente") e abra `http://localhost:8000/` numa janela anônima (sem sessão). Na janela em que você já entrou, `/`
  mostra o app.

**Como é testado.** `npm test` inclui os testes do site (textos, números, honestidade do "em breve", partículas,
cenas, robô e a passagem para o cadastro); `npm run e2e:site` roda o site de verdade no Chrome (herói até o rosto,
passagem do chat para o cadastro, `/` com sessão, versão parada); `npm run e2e:a11y` passa o axe no site em 375, 768
e 1280 px; `npm run lighthouse` mede o `/` sem sessão ao lado das telas do app.

**Onde mexer no site.**
- Textos: cada seção em `src/site/sections/` (com a sua pasta de dados: `porque/`, `paraquem/`, `comecar/`…) e as
  cenas do app em `src/site/mock/` (um teste confere as frases das cenas contra o app e o servidor).
- Números: `src/site/data/metrics.json` (só medições nossas, com data, plano e quantidade; regras em
  `data/metrics.ts`). Preços: `src/site/data/plans.json`, gerado do servidor com
  `python scripts/site_metrics.py plans --write`.
- O que ainda não funciona aparece como "em breve"; as frases do aprendizado da IA esperam as chaves de
  `src/site/data/features.ts`.
- Cores, fontes e o nome: `src/site/brand.ts`. Se uma cena passar a usar outro componente do app, ele entra no
  `content` de `tailwind.site.config.js`.

## Onde mexer

- Nome, preços e conversas incluídas: `src/config.ts`.
- Cores, fonte e sombras: `tailwind.config.js` (as cores viram também variáveis CSS `--mira-*`).
- Menus (barra lateral, abas do celular e "Mais"): `src/lib/nav.ts`.
- Regra dos planos (Studio inclui Pro): `src/lib/plans.ts`.
- Modelos das lâminas (capa, texto, lista, citação, chamada × Mira, Claro, Noite):
  `src/components/carousel/SlideCanvas.tsx`. A exportação (PNG 1080×1350 com `html-to-image` e .zip com `jszip`)
  fica em `src/components/carousel/exportSlides.ts` e só carrega quando alguém baixa.
- Telas: Início e a tela de entrar vêm junto com o app; as outras carregam sob demanda (`React.lazy` em `src/App.tsx`).
- Atualização do app: `src/lib/pwa.ts` registra o service worker; quando uma versão nova assume, aparece o aviso
  "Atualizar" (`src/components/UpdateBanner.tsx`). Os caminhos do backend que o service worker nunca troca pelo app
  ficam em `src/lib/backendPaths.ts`, iguais aos de `app/core/web_build.py` (um teste confere).
- Sessão: o app abre pelo `GET /api/session`, que responde `{ me: null }` sem sessão (sem um 401 no console do
  navegador). Depois de entrar, qualquer 401 fora do login (senha trocada em outro aparelho, "sair de todos") volta
  para Entrar (`setUnauthorizedHandler` em `src/lib/api.ts`).
- Nos testes, `src/test/api.ts` (`mockApi`) simula o servidor por rota, e `src/test/fixtures.ts` tem os dados de
  exemplo.
