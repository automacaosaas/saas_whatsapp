# web — interface da Mira

Painel do dono da empresa: cadastro e login, tela inicial com a Mira e os avisos ("A Mira está de olho"), chat com
propostas para aprovar, conexões com níveis de permissão, cérebro da empresa em camadas, rotinas, planos (Grátis, Pro e
Studio), Criar (carrosséis do Instagram, no Studio) e Privacidade e segurança (histórico, baixar os dados, trocar a
senha, sair de todos os aparelhos e apagar a conta). Instalável como aplicativo (PWA). A especificação do produto está
em `docs/MIRA_PRODUCT.md`.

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
| `npm run dev` | servidor de desenvolvimento (sem service worker) |
| `npm run build` | checa os tipos e gera `dist/` com manifesto e service worker |
| `npm run lint` | ESLint |
| `npm test` | testes (Vitest + Testing Library, ambiente jsdom) |
| `npm run test:watch` | testes no modo observação |
| `npm run e2e` | suíte e2e inteira (Playwright): cadastro, acessibilidade e layout, fluxos |
| `npm run e2e:a11y` | só o cadastro e a varredura de acessibilidade e layout (axe, alvos de 44 px, rolagem lateral, Tab) |
| `npm run e2e:flows` | só o cadastro e os fluxos em modo demonstração |
| `npm run e2e:typecheck` | confere os tipos da suíte e2e |
| `npm run lighthouse` | Lighthouse (celular e computador) em Entrar, Início, Chat e Cérebro |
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
boas práticas a partir de 95.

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
