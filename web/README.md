# web — interface da Luvela

Painel do dono da empresa: cadastro e login, tela inicial com a Luvela e os avisos ("A Luvela está de olho"), chat com
propostas para aprovar, conexões com níveis de permissão, cérebro da empresa em camadas, rotinas, planos (Grátis, Pro e
Studio), Criar (carrosséis do Instagram, no Studio) e Privacidade e segurança (histórico, baixar os dados, trocar a
senha, sair de todos os aparelhos e apagar a conta). Instalável como aplicativo (PWA). A especificação do produto está
em `docs/MIRA_PRODUCT.md`. O produto se chamava Mira: o nome antigo ficou só nos nomes internos (componentes como
`MiraOrb`, variáveis CSS `--mira-*`, chaves do navegador `mira-*`, arquivos `docs/MIRA_*.md`).

Aqui também mora o **site de apresentação**, a página em `/` para quem ainda não entrou (veja "Site de apresentação",
abaixo, e a especificação em `docs/MIRA_SITE.md`). O mesmo site também sai como uma pasta estática, a **vitrine**, para
`https://luvela.com.br` (veja "A vitrine").

## O que vem do backend (FastAPI, rotas `/api`)

- conta, login e sessão (cookie httpOnly);
- cérebro, conexões, rotinas e conversas com a Luvela, salvos no banco;
- avisos e histórico (a loja busca os avisos ao entrar e a cada minuto, só com a tela à vista);
- carrosséis do Criar (gerar exige o Studio; ver, editar e apagar valem em qualquer plano);
- a Luvela: com `ANTHROPIC_API_KEY` no `.env` ela usa o Claude; sem chave, responde em modo demonstração.

A tela **Conversas** (clientes no WhatsApp) ainda é demonstração local, até o WhatsApp oficial ser ligado. As respostas
da Luvela e a sugestão no modo manual vêm do servidor (`POST /api/assist/reply`); se ele falhar, as regras de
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
| `npm run build:vitrine` | checa os tipos e gera `dist-vitrine/`: só o site, como pasta estática para `https://luvela.com.br` (veja "A vitrine") |
| `npm run lint` | ESLint |
| `npm test` | testes (Vitest + Testing Library, ambiente jsdom) |
| `npm run test:watch` | testes no modo observação |
| `npm run e2e` | suíte e2e inteira (Playwright): cadastro, acessibilidade e layout, fluxos e o site |
| `npm run e2e:a11y` | só o cadastro e a varredura de acessibilidade e layout (axe, alvos de 44 px, rolagem lateral, Tab), com o site |
| `npm run e2e:flows` | só o cadastro e os fluxos em modo demonstração |
| `npm run e2e:site` | só o cadastro e o site (versão 2): `/` sem sessão (herói, âncoras, "A Luvela em ação", as seções, passagem para o cadastro), menos movimento, sem JavaScript, a vitrine e `/` com sessão |
| `npm run e2e:typecheck` | confere os tipos da suíte e2e |
| `npm run lighthouse` | Lighthouse (celular e computador) no site nos dois builds (`/` sem sessão e a vitrine), em Entrar, Início, Chat e Cérebro |

Os ícones do app vêm de `brand/icons/`, copiados para `public/` com os mesmos nomes (não há mais o comando
`npm run icons`).

## Testes de ponta a ponta (e2e) e Lighthouse

A suíte fica em `e2e/` (detalhes em `e2e/README.md`). Ela faz o build numa pasta temporária, cria um banco SQLite
novo, sobe o backend do repositório em modo demonstração e usa o Chrome instalado (nunca baixa navegador). Nunca toca no
`app.db`, no `.env` nem nas portas 8000 e 5173. Para o site, ela também builda a vitrine na pasta temporária e a serve
como arquivos em `127.0.0.1`, numa porta livre entre 8160 e 8199. Da raiz do projeto:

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

A página pública para quem ainda não entrou, na versão 2 ("Sua empresa em órbita. A Luvela no centro."): o herói com
o planeta e os cartões em órbita, "A Luvela em ação" (dois celulares que tocam uma situação e esperam o toque do
visitante), as bandejas com os objetos, o Cérebro, Confiança, Planos, Perguntas e o envelope de "Começar", que leva o
primeiro pedido para o cadastro. A especificação, com o texto, as medidas e o que ficou em aberto, está em
`docs/MIRA_SITE.md`. O nome do produto sai de uma constante só, `BRAND.name` em `src/site/brand.ts`.

**Dois builds do mesmo código.** O **build do app** (`npm run build`) faz a página em `/`, com "Entrar" e "Criar conta
grátis". A **vitrine** (`npm run build:vitrine`) faz uma pasta estática sem cadastro, com o botão "Abre em breve". O
modo chega ao código por `SITE_MODE` (`src/site/brand.ts`); o resto da página é igual.

**Como é construído.** O Vite builda `site.html`; no fim, o plugin `vite-plugin-site.ts` renderiza
`src/site/entry-server.tsx` em Node (React no servidor) e grava a página pronta, com o CSS do site embutido (Tailwind
próprio, `tailwind.site.config.js`), o preload das fontes e as cópias `.br` e `.gz`. O build falha se o render quebrar,
se um `id` se repetir ou se um script do site passar a pedir uma folha de estilo (o estilo já vai dentro da página; o
navegador não pede nenhum arquivo `.css`). No navegador, o site começa sem React: `src/site/main.ts` (cerca de 3 KB
comprimido) liga os realces sob demanda (herói, rolagem, revelar, inclinar, perguntas, e os clientes das seções em
`sections/<pasta>/<nome>Client.ts`); só "A Luvela em ação" é uma ilha React, hidratada quando chega à tela. O motor de
partículas (`src/site/particles/`, WebGL ou Canvas 2D) carrega depois do `load`, numa folga do navegador, toca a
história do herói uma vez e é desligado.

**Como é servido (build do app).** O backend (`app/core/web_build.py`) olha só o cookie de sessão em `/`: sem ele,
`site.html`; com ele, o app. As duas respostas levam `Vary: Cookie`, `no-cache` e a mesma CSP (sem CDN: fontes do
`@fontsource`, nenhum script solto). As rotas do app para entrar são `/entrar` e `/criar-conta` (os botões do site vão
para lá), e sair volta para `/` com a página inteira. O service worker do app não baixa nada do site e busca `/`
sempre na rede; o app instalado abre em `/inicio`. O texto escrito em "Começar" vai para o cadastro pelo
`sessionStorage` (nunca na URL, até 1000 caracteres; `src/site/handoff.ts`), e o app começa a conversa com ele depois
do cadastro ou do login, uma vez só. Nenhuma chamada de IA antes do cadastro.

**Como ver na sua máquina.**
- Desenvolvimento: `npm --prefix web run dev` e abra `http://localhost:5173/site.html` (a página renderizada na hora,
  com as animações; o `/` do servidor de desenvolvimento continua sendo o app).
- Como vai para o ar no app: `npm --prefix web run build`, suba o backend (`uvicorn` na porta 8000, como em "Rodar
  localmente") e abra `http://localhost:8000/` numa janela anônima (sem sessão). Na janela em que você já entrou, `/`
  mostra o app.
- A vitrine: veja a próxima seção.

**Como é testado.** `npm test -- src/site` roda os testes de unidade do site (706 em 13/11/2026): o texto dos dois
builds (nada de "em breve" fora do botão da vitrine, nada de "exemplo" ou "simulação", nenhum número inventado), a
geometria do herói, as partículas, os roteiros e os estados das cenas, o kit, as seções e a passagem para o cadastro.

A suíte de ponta a ponta do site (`npm run e2e:site`, arquivo `e2e/site.e2e.ts`) foi reescrita para a versão 2 e tem
40 testes: a história do herói e o ver de novo, as âncoras, "A Luvela em ação" (o ok, o "Agora não", as cinco
situações, o caminho só pelo teclado, o baralho no celular), o seletor da nota, o Cérebro, as perguntas, o envelope, a
passagem para o cadastro, menos movimento, a página sem JavaScript, `/` com sessão e a vitrine, que a suíte builda e
serve como arquivos (`e2e/support/vitrine.ts`): sem link de conta, "Abre em breve" exatamente duas vezes, nenhum
pedido para fora, nenhum pedido de `.css` e nada guardado no navegador. A acessibilidade do site fica na matriz de
`npm run e2e:a11y`. Em 13/11/2026 a suíte inteira passou: 138 testes, nenhuma falha e 0 violações do axe (detalhe em
`docs/MIRA_SITE.md`, anexo A.4).

O Lighthouse (`npm run lighthouse`) mede o site nos dois builds e já roda o Chrome com `--disable-gpu`: nesta
máquina, sem isso a nota de desempenho oscila por causa do arranque da placa de vídeo do Chrome sem tela, não por
causa da página (detalhe em `docs/MIRA_SITE.md` §13.2). Ele não foi rodado de novo depois das correções de 13/11/2026.

**Onde mexer no site.**
- Ordem e nomes das seções: `src/site/data/sections.ts`. Texto de cada seção: a pasta dela em `src/site/sections/`.
- Roteiros de "A Luvela em ação": `src/site/sections/acao/scenes.ts`. Nomes fictícios (empresas e pessoas das cenas):
  `src/site/data/cenario.ts`, um arquivo só.
- O botão principal e o estado "Abre em breve": `src/site/ui/MainCta.tsx`, o único lugar que sabe do lançamento.
- Preços: `src/site/data/plans.json`, gerado do servidor com
  `.venv/Scripts/python.exe scripts/site_metrics.py plans --write` (da raiz do projeto). O arquivo também traz os
  limites internos de uso justo; eles nunca aparecem na página (ela fala do "limite de uso por mês", sem contagem).
- Peças compartilhadas (celular, cartões, pílulas, objetos): `src/site/ui/`. Cores, fontes e o nome:
  `src/site/brand.ts`. O herói: `src/site/hero/` (geometria em `system.ts`, tempos em `config.ts`).
- O endereço público da vitrine: `VITRINE_URL` em `src/site/brand.ts`.

## A vitrine (`npm run build:vitrine`)

A vitrine é o site sozinho, pronto para ficar em `https://luvela.com.br` antes de o app abrir. Não tem cadastro, não
guarda nada no navegador, não usa cookie e não faz nenhum pedido de rede além dos próprios arquivos.

```bash
npm --prefix web run build:vitrine
```

O comando checa os tipos e grava `web/dist-vitrine/` (fora do git; é refeita a cada vez). Dentro dela:

| Arquivo | O que é |
|---|---|
| `index.html` | a página pronta, com o CSS embutido |
| `assets/` | os scripts do site e as fontes (nomes com hash: podem ficar em cache por um ano). O arquivo `.css` que aparece ali nunca é pedido pela página: o estilo vai dentro do `index.html` |
| `favicon.ico`, `favicon.svg`, `apple-touch-icon-180x180.png` | os ícones |
| `og-image.png` | a imagem que aparece quando alguém compartilha o endereço |
| `robots.txt`, `sitemap.xml` | para os buscadores, já com `https://luvela.com.br/` |
| `*.br`, `*.gz` | cópias comprimidas dos arquivos de texto, para o servidor entregar |

**Conferir a pasta na sua máquina.** Da raiz do projeto, suba um servidor de arquivos simples numa porta livre (nunca
8000 nem 5173) e abra o endereço numa janela anônima:

```bash
.venv/Scripts/python.exe -m http.server 8170 --bind 127.0.0.1 --directory web/dist-vitrine
```

Abra `http://127.0.0.1:8170/`. Para parar o servidor, Ctrl+C no terminal. O que olhar:

1. A página abre inteira, com o planeta e os cartões, e a história do herói toca uma vez.
2. O botão do alto diz **Abre em breve** e não é clicável; ao lado, **Ver a Luvela em ação** rola até os celulares. O
   mesmo par aparece no fim da página. "Abre em breve" aparece exatamente duas vezes.
3. Não existe "Entrar", "Criar conta" nem caixa de texto em lugar nenhum.
4. Em "A Luvela em ação", a cena toca até o cartão e espera; tocar em **Marcar** termina a cena.
5. No painel de rede do navegador (F12 → Rede), nenhum pedido falha e nenhum vai para outro endereço.
6. No console do navegador, depois de rolar a página inteira: `document.cookie` é vazio, e `sessionStorage.length` e
   `localStorage.length` são 0.
7. `http://127.0.0.1:8170/robots.txt` e `/sitemap.xml` respondem.

Esse servidor de teste não entrega as cópias `.br` nem os cabeçalhos de cache e de segurança: isso é trabalho do
servidor de verdade. O passo a passo para publicar está em `docs/PUBLICAR_VITRINE.md`. Uma exigência vale lembrar
aqui: a política de segurança (CSP) do servidor precisa permitir `img-src 'self' data:`, senão a poeira de dados do
herói não aparece.

## Onde mexer

- Nome, preços e conversas incluídas: `src/config.ts`.
- Cores, fontes e sombras: `tailwind.config.js` (cores da marca de `brand/tokens/colors.json`; viram variáveis CSS
  `--mira-*` e `--luvela-*`).
- Menus (barra lateral, abas do celular e "Mais"): `src/lib/nav.ts`.
- Regra dos planos (Studio inclui Pro): `src/lib/plans.ts`.
- Modelos das lâminas (capa, texto, lista, citação, chamada × Luar, Claro, Noite; o valor na API continua `style: "mira"`):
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
