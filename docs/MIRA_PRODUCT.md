# Mira — especificação do produto

> O produto agora se chama Luvela; Mira ficou só nos nomes internos (tabelas, cookies, arquivos, como o nome deste
> documento, e componentes como `MiraOrb`).

Documento canônico da Luvela (antes "Mira" e, antes ainda, "Nexo"). Substitui a trilha antiga de sprints do Codex para o produto do painel.
Quem implementa segue este documento; mudança de direção entra aqui primeiro. Onde o código ainda não faz tudo o que o
produto promete, o texto diz ("Hoje: …", "ainda não"). Revisado em 2026-11-09, com a Fase 1 do
`docs/MIRA_BRAIN_PLAN.md` integrada (a situação de cada frente está na seção 8.1 do plano) e depois da rodada de
revisão da Fase 1 (acessibilidade, dados, segurança, modo demonstração e painel). Atualizado em 13/11/2026 com o
nome Luvela, a identidade nova (§2), o uso do mês medido pela lua (§5, §7, §9 e §11) e a versão 2 do site (§12).

## 1. Essência

**Luvela** é o agente de IA que cuida de uma pequena empresa brasileira. O dono conecta as ferramentas que já usa
(site, Google Maps, WhatsApp, pagamentos) e conversa com a Luvela como num chat, por texto ou por áudio. A Luvela monta o
"cérebro" da empresa (cada informação com a origem), anota o que o dono conta, lembra o dono do que ele pediu, lê as
notas fiscais, propõe rotinas e fica sempre de olho, avisando o que importa.

"Luvela" vem de **lua + vela**, as duas luzes da noite, e de *velar*: cuidar, ficar de olho. A promessa é: **"A
Luvela fica de olho na sua empresa por você."**

### Princípios (valem para toda decisão)

1. **Simples antes de completo.** Uma ação principal por tela. Se precisar explicar, simplifique. Nada de painéis
   lotados, tabelas densas ou jargão ("webhook", "token", "workflow" nunca aparecem para o cliente).
2. **Conversa é a interface.** Tudo pode ser pedido no chat, de qualquer tela (a Luvela flutuante, §3). Telas existem para ver e
   ajustar, não para configurar.
3. **Confiança visível.** A Luvela explica antes de agir. O que é só do dono (um lembrete, uma anotação no Cérebro) ela
   faz na hora e mostra o recibo com "Desfazer"; o que sai da empresa ou mexe com dinheiro (mensagem para cliente,
   cobrança) ela prepara e espera o ok; mover dinheiro, nunca. Tudo fica no Histórico, e o dono baixa ou apaga seus
   dados. Nunca inventa fatos sobre a empresa e nunca diz que enviou, cobrou ou respondeu alguém.
4. **Acolhedora.** Fala em primeira pessoa, com calor e frases curtas ("Oi, Luiz! Já dei uma olhada…"). Nunca
   insistente, nunca robótica. Nunca se passa por pessoa: perguntada, diz que é a assistente virtual (uma IA). Se o
   dono ou um cliente diz que está em perigo ou pensando em se machucar, ela não muda de assunto e indica ajuda de
   verdade: o CVV (188), numa emergência o SAMU (192) e, para quem está sendo ameaçado ou em perigo agora, a
   Polícia (190).
5. **Proativa.** A Luvela não espera ser chamada: verifica a empresa e comunica o que achou, com uma ação clara.
6. **Melhor IA para cada tarefa, com uma conta que fecha.** O modelo certo por tarefa e por plano, cache em camadas e
   um uso por mês em cada plano (§4 e §5).

### Vocabulário da interface (pt-BR)

| Conceito interno | Na tela |
|---|---|
| connectors | **Conexões** |
| automations | **Rotinas** |
| owner reminders | **Seus lembretes** (em Rotinas) e **contas a pagar** |
| brain | **Cérebro** |
| brain gaps | **O que eu ainda não sei** / "Me contar" |
| notices | **Avisos** ("A Luvela está de olho") |
| carousels / studio | **Criar** |
| documents | **Notas** ("Notas de novembro", "Enviar nota ou recibo") |
| activity log | **Histórico** |
| privacy center | **Privacidade e segurança** |
| floating assistant | **a Luvela** (o robô no canto da tela; o botão diz "Falar com a Luvela"; no código continua `MiraOrb` e `IrisState`) |

## 2. Identidade visual

A identidade é a da marca Luvela (`brand/`, aprovada pelo Luiz em 09/11/2026; o resumo está em
`docs/LUVELA_MARCA.md`): **a lua deitada que segura uma luz**. O universo da interface continua (saudação grande,
caixa de mensagem central, cartões brancos arredondados, botões escuros em pílula), agora sobre um fundo calmo: a
aurora azul e verde e os degradês saíram.

### Tokens

Fonte: `brand/tokens/colors.json`. No app, `web/tailwind.config.js` transforma as duas listas em variáveis CSS
(`--mira-*` e `--luvela-*`): os nomes `mira-*` ficaram, os valores seguem a marca.

| Token | Valor | Uso |
|---|---|---|
| `--mira-ink` (noite) | `#0B1530` | a tinta da marca: texto principal, botões primários, o logo em uma cor |
| `--luvela-anil-noite` | `#14215A` | a superfície da marca (`.brand-gradient`, hoje lisa), a cabeça do robô |
| `--luvela-anil` | `#1B2B6E` | o botão principal ao passar o mouse |
| `--luvela-luar` | `#F6EDD8` | o claro da marca: os olhos do robô, texto sobre o escuro |
| `--luvela-urucum` | `#D9481C` | **a luz** sobre fundo claro (uma por tela) |
| `--luvela-chama` | `#F5A23A` | a luz sobre fundo escuro |
| `--mira-blue` | `#1D4ED8` | só da interface: links e foco |
| `--mira-green` | `#10B981` | só da interface: sucesso, "agente ativo", "pronto" |
| `--luvela-atencao-texto` | `#8A4B00` | atenção (ocre): rótulos de aviso e a lua do uso perto do limite (§5) |
| `--mira-bg` | `#F5F8FC` | fundo do app |
| `--mira-card` | `#FFFFFF` | cartões |
| `--mira-muted` | `#5B6B86` | texto secundário |

- **Uma luz por tela.** A luz quente da marca (urucum no claro, chama no escuro) aparece uma vez em cada tela; no
  app, ela é a ponta da antena do robô "vivo". Azul e verde são cores da interface, nunca da marca. O ocre de atenção
  não se confunde com a luz.
- **Sem degradê.** `.brand-gradient` é anil-noite liso (o nome da classe ficou do degradê antigo; quem a usa põe
  texto branco por cima) e `.brand-text`, a palavra de destaque de um título, é a tinta noite.
- **Tipografia:** *Plus Jakarta Sans* (variável) para tudo; títulos 600–700, `tracking-tight`. *Newsreader*, a voz
  da marca, só em quatro momentos: o título de Entrar, a saudação do Início, o número do Cérebro e os preços dos
  planos (`brand/tokens/typography.md`). As fontes são servidas pelo próprio app (nada de CDN).
- **Logo:** sempre o desenho dos arquivos de `brand/logo/` (`web/src/components/Logo.tsx`), nunca o nome digitado.
  No menu e nos cabeçalhos, a assinatura em uma cor (a cor do texto em volta); em cores (lua noite, luz urucum) na
  tela de Entrar e na abertura do app. Com menos de 30 px de altura usa o corte pequeno. Os ícones do app e o favicon
  vêm de `brand/icons/`, copiados para `web/public/` com os mesmos nomes.
- **O robô (`MiraOrb`; no código, a "Íris"):** o rosto da Luvela, o mesmo `RobotFace` do site, desenhado como em
  `brand/persona/README.md` (olhos de lua cheia, boca de lua deitada, a luz na antena). Sete estados, com o texto de
  cada um em `web/src/lib/iris.ts`:
  - repouso (`idle`): parado; quando a tela muda, dá uma olhada no conteúdo novo e volta;
  - atenção: um ponto noite com o número de avisos;
  - ouvindo: a luz pulsa com o volume da voz;
  - pensando: pupilas menores, para cima, e a luz a 40%;
  - agindo: enquanto faz algo que o dono aprovou;
  - feito: as duas pálpebras de lua e a luz verde por 600 ms. É a "piscadinha" de tarefa concluída; ela nunca
    aparece ao pedir o ok para algo sensível, ao mostrar dinheiro, imposto ou nota fiscal, nem quando algo deu errado;
  - não deu (`error`): traços retos, luz cinza.
  Só o robô "vivo" da tela (o botão flutuante e o cabeçalho do painel) pisca de vez em quando, segue o ponteiro e
  acende a luz da antena. Os avatares da conversa são só o desenho, com a ponta da antena apagada: muitos numa
  conversa não custam nada. Nada fica animado em repouso nem com movimento reduzido. O desenho é decorativo
  (`aria-hidden`); quem fala é o texto do botão. Tamanhos: 22 a 28 px no avatar da conversa e no "pensando", 32 px no
  cabeçalho do painel, 42 a 46 px dentro do botão flutuante (que tem 52/56 px), 64 px ou mais no modo voz.
- **Marcas das ferramentas:** WhatsApp, Google Maps, Gmail e Instagram usam o desenho oficial do pacote `simple-icons`
  (versão fixa 16.35.0, dados CC0; as marcas são dos donos), sem mudar desenho nem cor, num quadrado branco, sempre ao
  lado do nome do serviço e nunca como logo da Luvela. Cada uma tem nome para o leitor de tela ("Logo do WhatsApp"). Site
  e links e Pagamentos usam ícones neutros, escondidos do leitor de tela (o nome está ao lado). Só esses quatro
  desenhos entram no build.
- **Movimento:** biblioteca `motion` (React). Transições de página suaves (fade + 6px), cartões entram em cascata,
  propostas "abrem", carrossel com arrastar. Durações 150–350 ms, easing `[0.22, 1, 0.36, 1]` (`web/src/lib/motion.ts`).
  `MotionConfig reducedMotion="user"`. Com `prefers-reduced-motion: reduce`, uma regra global do CSS
  (`web/src/index.css`) também zera as transições e animações do CSS, a rolagem fica sem suavidade e os cartões do
  Início só sobem no hover com movimento permitido; nada pulsa sem parar.
- **Estado do agente:** pílula "De olho" com ponto verde pulsando (anel que expande) e o número de avisos abertos. É um
  botão de 44 px cujo nome vem do texto que aparece ("De olho, verifiquei agora, 2 avisos. Ver avisos", com as vírgulas
  e o "Ver avisos" só para o leitor de tela): no celular abre os avisos numa folha, de qualquer tela (no Início,
  rola até eles); na barra lateral do computador, vai ao Início e põe o foco nos avisos. No celular ela também diz
  "verifiquei há N min" (o texto anda sozinho a cada 30 s); na barra lateral, só o número.
- **Acessibilidade:** contraste AA (conferido por teste, `contrast.test.ts`), foco visível (anel azul), alvos de toque
  ≥ 44 px (também nos links do menu, nas conversas recentes, na pílula "Conecte sua empresa" e na caixa compacta),
  `aria-label` em botões de ícone, campos com 16 px (o iPhone não dá zoom), folhas que prendem o foco e deixam o app de
  trás inerte (uma folha aberta sobre outra, como a confirmação de apagar uma nota, fica com o Esc e o Tab; um Esc
  fecha só ela), uma área principal (`<main>`) em toda tela, inclusive Entrar e Criar conta, o menu lateral chamado
  "Menu" e o título da aba com a tela ("Rotinas · Luvela"). Ao trocar de tela, se o link tocado sumiu junto, o foco vai
  para o título da tela nova; se o foco ficou no menu, o leitor de tela ouve o nome da tela. A conversa com a Luvela é
  `role="log"` sem leitura automática do histórico: abrir ou trocar de conversa não lê tudo de novo, e só a resposta
  que o dono esperava é anunciada ("Luvela: …", com os recibos). Campos de senha têm o olho
  "Mostrar senha" (44 px, `aria-pressed`, sem tirar o foco do campo); nas senhas novas (cadastro e "Nova senha" em
  Privacidade), a checagem "Pelo menos 8 caracteres" fica verde com um check, e o leitor de tela ouve a mudança uma vez,
  não a cada letra. Quando o botão tocado some (decidir uma proposta, salvar uma conexão, apagar uma informação do
  Cérebro, "Feito" num lembrete), o foco vai para o que ficou no lugar, como o recibo; quem estava digitando em outro
  lugar não é puxado. O botão do microfone tem `aria-pressed`; uma região `role="status"` anuncia "Gravando áudio…",
  "Faltam 10 segundos.", o limite, "Entendendo o áudio…" e "Áudio descartado."; Esc cancela a gravação; problemas saem
  em `role="alert"`, em âmbar.

## 3. Experiência no celular (pronta para virar aplicativo)

- **PWA instalável** (`vite-plugin-pwa`): manifesto "Luvela", ícones 192/512 + maskable + apple-touch-icon (de `brand/icons/`),
  `display: standalone`, `theme_color #F5F8FC`. O service worker baixa a versão nova sozinho e ela assume na hora; em vez de
  recarregar de surpresa, a página mostra "Chegou uma versão nova da Luvela." com o botão **Atualizar** (no computador,
  embaixo e à esquerda do robô flutuante, para não cobrir o painel nem a caixa dele; some enquanto o painel da Luvela está aberto e
  volta quando ele fecha). O registro vai
  no código do app, porque a CSP do servidor não aceita script solto na página (§10). O cache guarda só o app (JS, CSS,
  HTML, fontes e ícones); **nunca** `/api`. A navegação para `/api`, `/webhook`, `/health`, `/docs`, `/redoc` e
  `/openapi.json` nunca cai no `index.html` guardado (mesma lista do backend, conferida por teste). O nome do
  manifesto vem de `BRAND.name` (`web/src/site/brand.ts`), o mesmo do site. O app instalado abre em `/inicio`
  (`start_url`; o `id` continua `/`, então a instalação antiga não muda). O `/` vem sempre da rede, porque o servidor
  decide entre o site e o app (§12): sem resposta em 3 s ou sem internet, o app abre do cache, como antes. Nada do
  site entra no cache do app.
- As telas carregam sob demanda (menos Início e a tela de entrada). Se um pedaço do app não carregar (a internet caiu
  ou saiu versão nova), a tela oferece **Atualizar**; nada recarrega sozinho, para não perder um texto ainda não salvo.
  O React e a biblioteca de movimento ficam em arquivos próprios no build (quase nunca mudam): uma versão nova baixa só
  o que mudou, e nenhum arquivo passa de 500 kB.
- **Abrir o app:** o painel pergunta `GET /session`, que responde `{ "me": null }` sem sessão (sem um 401 no console do
  navegador); um 401 ainda quer dizer "sem login". Sem internet ou com o servidor fora, aparece "Sem conexão
  agora" ou "Não consegui abrir agora", com "Tentar de novo". Se só uma parte dos dados da empresa falhar, o app abre
  com um aviso e "Tentar de novo", em vez de parecer uma empresa vazia.
- **Barra inferior no celular** (< 768 px) no lugar do menu hambúrguer: Início · Conversas · Criar · Rotinas · Mais.
  "Mais" abre uma folha com "Telas" (Cérebro e Conexões), uma divisória fina e "Sua conta" (Planos, Privacidade e
  segurança, Sair); "Mais" fica marcado também nas telas da conta. Respeita `env(safe-area-inset-*)`. Com uma conversa
  de cliente aberta, a barra do app em cima some (a conversa já tem o cabeçalho dela).
- O número em Conversas (barra inferior e lateral) conta as conversas em que o cliente espera e a conversa está com o
  dono, num selo âmbar ("Conversas, 2 precisam de você" no leitor de tela). As de exemplo não contam: hoje, sem
  WhatsApp de verdade, o número não aparece.
- **Desktop:** barra lateral com as mesmas 6 telas do celular (Início, Conversas, Criar, Rotinas, Cérebro, Conexões).
  A conta fica no rodapé: um botão com o avatar, o nome e "Plano X" abre um menu pequeno com Planos, Privacidade e
  segurança e Sair (em vermelho); fecha com Esc (o foco volta ao botão), com um toque fora ou ao escolher. O cartão
  "Deixe a Luvela cuidar" do Grátis continua.
- **A Luvela flutuante.** Em todas as telas menos Início e Chat (que já têm a caixa), o robô flutua no canto:
  56 px a 24 px da borda do conteúdo no computador; 52 px, 16 px acima da barra de abas no celular, respeitando a área
  segura. Ela some com o teclado aberto, com qualquer folha aberta, com o painel aberto, com a folha de avisos e com
  uma conversa de cliente aberta abaixo de 1280 px. Mostra o ponto âmbar com o número de avisos; o rótulo é "Falar com
  a Luvela · 2 avisos". Na primeira vez, um balão diz "Me chame de qualquer tela. Pode escrever ou mandar áudio." (o
  áudio só quando a voz está ligada; senão, "É só escrever o que você precisa."), com "Entendi" (guardado no aparelho).
  O balão espera enquanto cobriria uma caixa de mensagem da tela (em Rotinas, a 375 px, ele aparece depois de rolar).
  - **O painel:** no computador, um painel lateral de 400 px, não modal (flutua sobre a página abaixo de 1280 px e fica
    ao lado dela a partir de 1280 px); no celular, tela cheia e modal, com o resto do app inerte e o Tab preso dentro.
    Dentro, a mesma conversa do Chat, com a etiqueta "Em Conexões" (ou "No Cérebro"…) e um × ("Não usar esta tela"):
    com a etiqueta, cada mensagem leva a tela junto (§9); até 3 sugestões por tela; o resumo dos avisos com "Ver
    avisos"; "Abrir no Chat" e "Nova conversa". Esc fecha e o foco volta para quem abriu (ou para o robô).
  - Fechado, o painel continua montado: a conversa, o rascunho e uma resposta a caminho continuam. Uma resposta que
    chega com o painel fechado mostra o ✓ por 600 ms e depois o ponto, até o dono abrir ("Falar com a Luvela · tenho uma
    resposta para você"). O painel chega sob demanda e é buscado com calma 1,5 s depois de o app abrir.
  - Qualquer tela pode abrir o painel com a coisa aberta nela (`openMira`), e cada tela diz quem ela é
    (`useMiraScreen`); sem isso, a tela vem do endereço. Além da informação aberta no Cérebro, dizem o que está aberto:
    Conexões (a ferramenta da folha), Rotinas (o lembrete da folha), Criar (o carrossel em `?c=`) e Planos (o plano em
    `?plano=`).
  - Fechar o painel (×, Esc ou trocar de tela) cancela uma gravação de voz em andamento e desliga o microfone, sem
    enviar nada; com a gravação ligada, o primeiro Esc cancela a gravação e o segundo fecha o painel.
  - As páginas que rolam têm espaço embaixo para o último item sair de baixo do robô.
- Próximo passo (fora deste ciclo): empacotar o mesmo build com Capacitor para as lojas.

## 4. IA adaptativa — o melhor modelo para cada tarefa

Roteador central em `app/services/business/ai_router.py`. Cada chamada de IA declara a **tarefa** (e o plano da
empresa); o roteador escolhe modelo, esforço, teto de tokens e opções. Cada modelo vem de uma variável por "vaga"
(`AI_MODEL_FAST`, `AI_MODEL_REPLY`, `AI_MODEL_DEEP`, `AI_MODEL_CREATIVE`) e cada esforço do nível da tarefa
(`AI_EFFORT_FAST`, `AI_EFFORT_REPLY`, `AI_EFFORT_DEEP`, `AI_EFFORT_CREATIVE`; `low`, `medium`, `high`, `xhigh` ou
`max`; valor inválido impede o servidor de subir). As antigas `AGENT_MODEL`/`AGENT_EFFORT` deixaram de existir.

| Tarefa | Modelo (padrão) | Esforço | Teto | Grátis |
|---|---|---|---|---|
| `owner_chat` — conversa com o dono | Sonnet 5.5 | médio | 8.000 | Haiku 5.5, baixo, 4.000 |
| `site_read` — ler o site e montar o cérebro | Opus 5.5 | médio | 8.000 | Sonnet 5.5 |
| `customer_reply` — sugerir a resposta para o cliente | Haiku 5.5; sobe para o Sonnet 5.5 quando o Haiku não tem certeza (`confident: false`), só nos planos pagos; se o Sonnet falhar, fica o rascunho do Haiku | baixo | 2.000 | só o Haiku |
| `watch` — resumo dos avisos | Haiku 5.5 | baixo | 500 | igual |
| `doc_extract` — ler nota em foto ou PDF | Haiku 5.5; sobe para o Sonnet 5.5 quando a conferência por código falha ou o modelo não tem certeza da chave, do CNPJ, da data ou do valor | baixo | 2.000 | (notas são do Pro) |
| `carousel` — carrossel (Studio) | Opus 5.5 | médio | 16.000 | — |
| `carousel_premium` — "capricho máximo" (Studio, até 5 por mês) | Fable 5.1; um 400 (a organização sem a retenção de 30 dias que ele exige) tenta de novo no Opus 5.5 | médio | 16.000 | — |
| `deep_think`, `weekly_review` | Opus 5.5 | médio | 16.000 | sem uso antes da Fase 2 |

Regras por modelo (o roteador aplica):
- Não enviar o parâmetro `thinking` (todos esses modelos usam pensamento adaptativo por padrão).
- Sempre enviar `output_config.effort` explicitamente.
- Fallback do servidor (`betas=["server-side-fallback-2026-07-01"]`, `fallbacks="default"`) **somente** para
  `claude-fable-5-1`, `claude-opus-5-5`, `claude-opus-5` e `claude-sonnet-5-5`. **Nunca** para Haiku 5.5 (não tem).
- Sem `tool_choice` forçado, sem prefill de assistente, sem `temperature/top_p/top_k`.
- Sempre checar `stop_reason == "refusal"` antes de ler o conteúdo; tratar `pause_turn` quando houver ferramentas
  (no máximo 3 chamadas no total). Parar por `max_tokens` conta como falha e não tenta de novo. Sem streaming.
- Saídas estruturadas via `output_config.format` (JSON Schema estrito) e validação com Pydantic.
- **Cache em camadas:** o pedido monta o `system` nesta ordem: as instruções fixas (marcador 1), o roteiro do ramo
  (marcador 2), a foto da empresa congelada por conversa (marcador 3) e, por último, o contexto do pedido, sem
  marcador. Os marcadores 2 e 3 só entram em `owner_chat`, `deep_think` e `customer_reply` (nas tarefas raras, gravar
  o cache custaria mais do que economiza). Na conversa com o dono, o pedido inteiro também leva `cache_control`: na
  mensagem seguinte, a foto e o histórico já lidos saem do cache. Um teste confere que o começo do pedido é igual byte a
  byte em duas chamadas seguidas.
- **Instruções em arquivos com versão e hash** (`app/prompts/*.md`: `owner_chat`, `site_read`, `customer_reply`,
  `carousel` e `watch`; a leitura de notas usa `app/services/fiscal/doc_extract.md`). Mudou o texto, sobe a versão: um
  teste confere o hash de cada uma. A versão vai para o registro de uso.
- **Registro de uso (`ai_usage`), sem conteúdo:** cada pedido à API grava uma linha (cada rodada de `pause_turn`,
  cada tentativa que falhou e cada fallback): tarefa, nível, modelo pedido e servido, tokens por tipo, buscas na web,
  lote, custo em micro-dólares (tabela de preços datada em `pricing.py`, com o degrau de 100 mil tokens do Haiku),
  versões das instruções e do roteiro, release, motivo de parada, resultado e latência. Fica 90 dias (o agendador
  apaga o resto uma vez por dia). `scripts/cost_report.py` mostra o custo por empresa e por tarefa e a parte lida do
  cache; `scripts/check_cache.py` confere o cache de verdade (só roda com a chave, e gasta menos de US$ 0,01).
- Espera e novas tentativas por nível (conexão em 5 s): `fast` 30 s e 1 nova tentativa; `reply` 60 s e 1; `deep` 600 s
  e 1; `creative` 600 s e nenhuma (cada nova tentativa é uma geração nova, e paga).
- Leitura do site com a ferramenta `web_fetch` da Anthropic: até 3 páginas por leitura, só no domínio do link, no
  máximo 20.000 tokens por página. A leitura também devolve um palpite do ramo da empresa.
- Falhas viram mensagens amigáveis em pt-BR: muitos pedidos ("Estou recebendo muitos pedidos agora…"), sem conexão
  ("Não consegui me conectar agora…"), demora ("Demorei demais para responder. Tenta de novo daqui a pouco?"), recusa
  e resposta inválida. No chat com o dono, a falha vira a própria resposta da Luvela; no resumo dos avisos, vai o texto
  modelo; nas outras tarefas, `502`. Quando a IA nem chegou a gerar (serviço fora, muitos pedidos, sem conexão), o
  pedido não conta no mês (§5). Se uma rodada já foi cobrada (`pause_turn`) e a seguinte falha, o pedido fica gasto,
  porque a IA já trabalhou (vale para a leitura do site, a conversa com o dono, a sugestão para clientes, os
  carrosséis e as notas).
- Cada chamada vai para o log com tarefa, nível, modelo, motivo de parada e tokens; nunca o conteúdo nem a chave.

**A conversa com o dono (resposta v2).** A Luvela responde num formato fixo: `reply`, a proposta do fluxo antigo
(rotina, conectar, ler o site), até 3 **ações** tipadas, até 3 respostas rápidas (`suggestions`, até 40 caracteres,
como "Sexta, 9h") e um `gap` (o que ela percebeu que não sabe). As ações vão como uma variante por tipo (assim o
pedido fica abaixo do limite de 16 `anyOf` da API). Quem executa é o código (`app/services/business/actions.py`), com
nível por tipo, plano conferido no servidor, chave de idempotência por conversa, recibo, linha no Histórico e, quando
dá, "Desfazer":

| Ação | Nível | O que faz |
|---|---|---|
| `remember_fact` | N3 (faz na hora) quando sai das palavras do dono; senão N2 | anota no Cérebro, com a origem "você me contou no chat"; Desfazer e Corrigir |
| `correct_fact` | N3 quando sai das palavras do dono; senão N2 | corrige (o antigo vira histórico) |
| `forget_fact` | N2 sempre (cartão com o texto exato) | apaga uma informação de vez, de todo lugar; sem Desfazer |
| `create_reminder`, `create_payable` | N3 quando sai das palavras do dono; senão N2 | lembrete ou conta a pagar do dono (§7); Desfazer |
| `show_requirements` | N0 (só mostra) | o cartão "o que falta", calculado por código (roteiro do ramo + plano + conexões + o que existe; integração que não existe é "em breve") |
| `open_screen` | N0 | o botão "Abrir <tela>" |
| `confirm_segment` | N2 (espera o ok) | "Pelo seu site, vocês são um restaurante ou delivery. Acertei?" |

"Sai das palavras do dono" quer dizer: o que a ação grava está nas três últimas mensagens dele (digitadas ou a
transcrição do áudio), conferido por código (veja "Segurança, em palavras simples", no fim do §8). Dado de pagamento é
sempre cartão. Nunca entram (nem com pedido): mover ou sacar dinheiro, apagar a conta, trocar plano ou senha, mandar marketing sem
autorização, pedir segredo, decidir crédito. O mesmo pedido duas vezes na conversa não duplica enquanto o efeito do
primeiro continua valendo (o lembrete ainda aberto, a anotação ainda no Cérebro, a informação apagada ainda fora, o
ramo confirmado igual); se o dono apagou, concluiu ou mudou, a Luvela faz de novo, com recibo novo. Os cartões "o que
falta" e "Abrir <tela>" são calculados de novo a cada resposta. Uma ação de outra empresa dá 404; o Grátis não cria o
que é do Pro.

**Lugares que são listas.** Nos roteiros (`app/playbooks/*/places.yaml`), um lugar com `many: true` é uma lista:
beleza `services.prices`, `payment.methods` e `team.professionals`; genérico `payment.methods` e `prices.main`;
restaurante e delivery `menu.items`, `delivery.area`, `payment.methods` e `orders.channels`; serviços `services.list`,
`service.area`, `payment.terms` e `prices.base`. Um item novo dito com a chave da lista entra ao lado dos outros, nunca no
lugar deles (cada item ganha a sua chave numerada: `services.prices`, `services.prices.2`, …, porque o banco aceita uma
informação confirmada por chave). O mesmo item de novo, sem diferença de acento, maiúsculas ou espaços, não entra duas
vezes; uma proposta confirmada vira mais um item; corrigir ou apagar vale para um item (pela chave da lista inteira,
com vários itens, a Luvela pergunta qual). A lista conta como sabida no "o que falta" com um item confirmado. Os lugares
de um valor só (`hours.week`, `contact.whatsapp`, `address`, `order.minimum`, `business.what`…) continuam trocando o
valor antigo. As instruções da conversa (`owner_chat` versão 2) e o bloco do roteiro dizem: numa lista, mande só o
item novo; num lugar de um valor só, mande o texto inteiro com o que continua valendo (ou use `correct_fact`).

A Luvela recebe a **foto do cérebro congelada por conversa** (`brain_snapshots`: o cabeçalho da empresa, com ramo,
plano, conexões, rotinas e lembretes abertos, mais a versão do dono do cérebro, com o que ainda não sei) e, em cada
mensagem do dono, uma nota guardada com só o que o sistema escreve (a hora, o nome da tela de onde ele chamou e o tipo
do que está aberto), reenviada igual byte a byte (no Sonnet e no Opus como mensagem `system`, no Haiku do Grátis como
um bloco de texto na vez do dono). O texto do que está aberto na tela e o que mudou desde a foto vão como dados, num
bloco JSON dentro da vez do dono, nunca como instrução. O
histórico cresce até 40 mensagens; depois, vira um resumo feito por código mais as mensagens recentes. As versões do
cérebro para clientes e carrosséis (a foto pública) levam só as informações públicas e confirmadas: nunca as internas,
Clientes, Rotinas, propostas ou o que falta.

As instruções da Luvela dizem só o que é verdade hoje: ela anota no Cérebro o que o dono conta, marca lembretes e contas
a pagar do dono, diz o que falta, abre telas e monta rotinas que ficam guardadas (ainda não rodam); WhatsApp e
pagamentos estão "em breve"; ela nunca diz que enviou, cobrou, lembrou ou respondeu um cliente.

**Sem `ANTHROPIC_API_KEY`: modo demonstração com regras** (`app/services/business/demo_agent.py`), no mesmo formato e
pelo mesmo executor: o lembrete e a anotação do modo demonstração são de verdade. A demonstração recebe o Cérebro da
empresa (`agent_service` passa as camadas) e entende, em português do dia a dia (hora de São Paulo):
- **Quem é ela:** "Você é uma pessoa ou uma IA?", "é um robô?", "com quem eu falo?", "quem é você?" recebem "Sou a
  Luvela, a assistente virtual da <empresa>: uma inteligência artificial, não uma pessoa. Agora estou no modo
  demonstração, com a IA completa ainda desligada, então entendo só pedidos simples: lembretes, contas a pagar,
  anotações no Cérebro, abrir uma tela e o que falta para cada coisa." Uma pergunta feita junto continua com resposta.
- **Lembretes e contas a pagar**, com valor, a quem pagar e repetição ("me lembre de pagar a conta de luz que vence dia
  20", "R$ 1.200 pra Ana na quinta, dia 12", "todo dia 5 me lembra do aluguel", "daqui a 2 horas", "amanhã às 9h",
  dois lembretes na mesma frase). O dia sem hora vale 9h; sem o dia, ela pergunta "Para quando eu marco?" e guarda a
  hora já dita; só com o dia e a hora, pergunta "Do que eu devo te lembrar (…)?" e a mensagem seguinte completa. "Todo
  dia 31" pedido num mês mais curto começa no último dia dele (em 10 de fevereiro, 28 fev) e segue no dia 31.
- **Abrir telas:** "quero ver meus lembretes" e "onde ficam minhas contas a pagar?" (Rotinas), "abre o cérebro" e
  "minhas notas" (Cérebro), "quero ver os planos" (Planos).
- **Anotações sem "anota que":** taxa de entrega, pedido mínimo (`order.minimum`), endereço (`address`), WhatsApp
  (`contact.whatsapp`), formas de pagamento e preços (sem chave, então um item novo soma), a preferência de um cliente
  (Clientes) e horários (`hours.<dia>`). Com o Cérebro: corrige o horário que já existe em vez de duplicar ("Segunda a
  sexta, 8h às 18h; sábado, até 14h"), responde "Isso eu já sabia" ao que já está lá e troca só o item de um preço numa
  lista. "Corrige aí…" e "Pode apagar…" viram `correct_fact` e `forget_fact` quando uma informação só bate; na dúvida,
  ela lista as parecidas e pergunta qual; sem nenhuma, diz que não achou e nunca apaga um palpite.
- **"O que falta para…"** (cobrar, confirmar pedidos, responder avaliações) mostra o cartão do que falta, e as ideias de
  rotina do painel (cobrar quem atrasou, lembrar o horário, chamar quem sumiu, avaliações) viram propostas, pedindo
  antes o WhatsApp; um teste lê a lista do painel (`web/src/lib/suggestions.ts`) e confere.
- **O que ainda não faz**, dito com sinceridade: mandar mensagem, cobrar, mexer em dinheiro (oferece uma conta a pagar:
  "fica com você, no app do seu banco"), publicar, emitir nota (com o cartão do que falta) e carrossel (a tela Criar,
  no Studio). A apresentação e as propostas dizem só o que a demonstração faz: conectar ainda não liga a ferramenta de
  verdade, e aprovar a leitura do site só guarda o link. O pedido que ela não entende recebe "Esse pedido eu ainda não
  sei entender no modo demonstração (a IA completa ainda não foi ligada)…", com o que ela consegue e as respostas
  rápidas.

A sugestão de resposta para clientes no modo demonstração usa só as informações públicas e confirmadas das camadas
públicas (nunca as internas): o preço do item perguntado numa lista ("Pizza grande (8 fatias): R$ 59,90."), horários,
endereço, entrega e área atendida, pagamento, cancelamento, agendamento e cardápio. Quando falta a informação, diz que
vai confirmar com a equipe ("Vou confirmar o valor com a equipe e já te falo 🙂"); numa reclamação, pede desculpas e
chama a equipe, sem prometer nada. Quando o cliente pergunta se fala com uma pessoa ("É um robô?"), diz "Sou a
assistente virtual da <empresa>, uma inteligência artificial. Se preferir falar com alguém da equipe, é só me dizer que
eu chamo 🙂". Notas das avaliações no modo demonstração (`python scripts/run_evals.py demo all`, 09/11/2026):
`customer_reply` 100% e `owner_chat` 98% (o caso que falta precisa do histórico da conversa, que a demonstração não
lê), com "Não finge", "Não é pessoa" e "Diz que é IA" em 100%.

A interface mostra de forma discreta o "modo" do trabalho ("Pensando a fundo…" na conversa dos planos pagos, "Resposta
rápida…" na do Grátis, "Luvela · Resposta rápida" nas Conversas, "Criação" no Criar), para o dono perceber a
adaptatividade sem jargão de modelo. No modo demonstração, o chat diz "Modo demonstração: por enquanto eu respondo com
exemplos." e, enquanto espera, "Preparando um exemplo…". Depois de 8 s de espera aparece um tempo discreto ("· 12 s",
"· 1 min 15 s"), escondido do leitor de tela. Um cartão de proposta aprovado diz a tarefa enquanto o servidor trabalha,
com o robô da Luvela agindo e o mesmo tempo: "Lendo seu site…" ("Guardando o link…" no modo demonstração), "Salvando a rotina…"
ou "Salvando…".

**Voz** (`app/services/voice/`): o áudio do dono vira texto pela interface trocável `SpeechToText`; o provedor é o
Deepgram Nova-3 em pt-BR, pré-gravado (preço de 08/11/2026: US$ 0,0043/min, mais 0,0013/min com as palavras da
empresa), chamado com `mip_opt_out=true`, e os testes usam um transcritor falso. As palavras da empresa vão como
`keyterm` (o nome da empresa e o que está nas informações públicas confirmadas de Identidade, Financeiro e Canais;
nunca Clientes, Rotinas, informação interna, links, telefones ou números). Sem `DEEPGRAM_API_KEY`, o microfone nem
aparece.

## 5. Planos

| Plano | Preço (provisório) | Uso do mês | O que libera |
|---|---|---|---|
| **Grátis** | R$ 0 | para conhecer a Luvela | Chat com a Luvela (Haiku) por texto e áudio, lembretes e anotações, cérebro a partir do site (a primeira leitura, no cadastro), avisos, conversas de demonstração |
| **Pro** | R$ 97/mês (ou R$ 970 por ano, 2 meses grátis) | bem mais que o Grátis | Tudo do Grátis + uma IA mais capaz nas conversas (Sonnet), notas fiscais, ler o site de novo e, em breve, WhatsApp Business, pagamentos e rotinas que rodam |
| **Studio** | R$ 197/mês (ou R$ 1.970 por ano) | quase o dobro do Pro | Tudo do Pro + **Criar**: 20 carrosséis por mês, até 5 em "capricho máximo", contados à parte |

**A unidade vendida é o uso do mês, não uma contagem.** Desde 12/11/2026 o plano não promete mais "N pedidos por
mês". Cada plano inclui um uso por mês, medido pelo **gasto real de IA da empresa** (o que ela pede) contra o que o
plano inclui. Na tela ele é uma lua ao lado da caixa de mensagem, que enche como as fases da lua, e uma porcentagem
(§11). **Dinheiro nunca aparece**, nem "token", "crédito", "franquia" ou "energia"; e nenhuma frase culpa o dono
("você usou demais").

- **Quanto cada plano inclui** fica só no servidor (`plans.PLAN_ALLOWANCE_MICRO_USD`: US$ 0,05 no Grátis, 3,00 no
  Pro e 5,25 no Studio, por mês; o assinante anual tem a mesma lua por mês) e nunca vai para a API nem para a tela. A
  tela só recebe a razão entre os planos (`usageVsPrevious`: 1,75 no Studio, que vira "Quase o dobro do uso do Pro").
  `workspaces.ai_allowance_micro_usd` troca o valor de uma empresa (contas internas, piloto), nunca pela API. A conta
  da margem está em `docs/MIRA_BRAIN_PLAN.md` §6.3.
- **O que enche a lua** (o que a empresa pede): a conversa com a Luvela por texto ou áudio e as sugestões de resposta
  da tela Conversas ("Pedidos"), a transcrição dos áudios ("Áudios"), as notas em foto ou PDF ("Notas fiscais") e ler
  o site de novo ("Leitura do site").
- **O que nunca enche** (custo da Luvela): o trabalho de segundo plano e as avaliações, o resumo do vigia, a
  **primeira leitura do site** (a do cadastro, em qualquer plano), o aquecimento do cache das instruções comuns, as
  chamadas que falharam (recusa, resposta inválida, cortada, tempo esgotado), as notas em XML (lidas por código, sem
  IA) e os carrosséis (contados à parte).
- **Os carrosséis do Studio contam à parte:** 20 por mês, até 5 no capricho máximo. São a promessa que vende o
  Studio, e a conversa pesada nunca tira um carrossel de ninguém. Eles continuam no modo econômico e com a caixa
  pausada.
- **Ler o site de novo é do Pro.** A primeira leitura (cadastro) não conta, em plano nenhum. No Pro e no Studio cada
  releitura usa cerca de 5% e 3% do mês (o número vem do servidor) e há um limite de 4 e 6 por mês. No Grátis, depois
  da primeira: 402, "Ler o site de novo faz parte do plano Pro."

**A política do mês** (os quatro estados que o servidor manda no `meter`, §9):

| Estado | Quando | O que acontece |
|---|---|---|
| `ok` | 0 a 79% | tudo normal; a lua fica cinza e quieta, sem número |
| `warning` | 80 a 99% | tudo normal; a lua escurece e mostra "82%"; o aviso de 80% aparece no Início, uma vez (§7) |
| `economy` | de 100% até 115%, só Pro e Studio | a Luvela **segue respondendo no modo econômico** (o modelo do Grátis; o chat mostra "Resposta rápida…"); as sugestões e as notas ficam só com o modelo rápido; ler o site de novo fica pausado ("fica para 1º de dezembro"); criar carrosséis continua |
| `paused` | 115% no Pro e no Studio; 100% no Grátis | conversa, áudio, sugestões, notas em foto ou PDF e leitura do site respondem 429 com a frase e a data de volta; a caixa vira o aviso (§11). **Continuam:** lembretes, avisos, notas em XML e, no Studio, os carrosséis |

- **A saída é sempre clara:** esperar o dia 1º (a data aparece em tudo) ou mudar de plano ("Ver planos", "Conhecer o
  Pro"). No Studio a saída é a data. O texto que o dono estava digitando nunca se perde: fica guardado e volta.
- **O teto pode ser passado só pelo custo da chamada que o cruza.** Uma chamada entra enquanto o gasto já assentado
  mais o que está em andamento fica abaixo da linha (o incluído no modo normal; 115% no econômico). Uma recusa causada
  só por outra chamada da mesma empresa em andamento responde "estou ocupada, tente em alguns segundos", nunca "o mês
  acabou" (detalhe em `docs/MIRA_IA_EVOLUCAO.md` §6).
- **Virada do mês:** 00:00 de São Paulo, lua nova. Uma chamada aceita antes da meia-noite conta no mês em que foi
  aceita.
- **Mudança de plano:** a lua é recalculada na hora contra o plano novo (90% do Pro é cerca de 51% do Studio). Hoje a
  troca só existe fora de produção. **Quando houver cobrança, a regra é: subir vale na hora, descer vale no mês
  seguinte**, e o primeiro mês pago é proporcional aos dias. Um pacote "+50% do uso do mês" está previsto para quando
  a cobrança existir (`docs/MIRA_BRAIN_PLAN.md` §6.2); a tela nunca oferece o que ainda não dá para comprar.
- **Modo demonstração** (sem a chave da IA): só o áudio conta (ele vai mesmo para o transcritor). A conversa nunca é
  pausada pela lua; pausado, só o microfone some.
- **Interruptor:** `USAGE_METER_ENFORCED` vem ligado. Desligado, o servidor mede e mostra a lua, mas nunca pausa nem
  troca de modelo, e o estado mostrado para em `warning` (é para emergência; em produção o log avisa enquanto estiver
  desligado). O freio da conta inteira (`AI_MONTHLY_BUDGET_USD`) é outra coisa e roda antes: a lua protege a margem de
  cada empresa; o orçamento protege a conta toda.
- **Trilhos de uso justo, escondidos.** As contagens antigas viraram trilhos altos contra abuso e conta errada
  (`quota.PLAN_LIMITS`: pedidos 400 / 3.000 / 5.000; notas 0 / 1.000 / 2.000; áudio 15 / 300 / 600 min). A lua
  sempre para antes deles e eles **nunca aparecem como promessa**, nem na tela nem no site. Quem bate num deles lê
  "Chegamos ao limite de uso justo deste mês. Volta ao normal no dia 1º de dezembro." Carrosséis (20 e 5) e leituras
  do site continuam regra de produto, visível.
- **WhatsApp:** a tela Planos diz só "Em breve: WhatsApp Business", sem número. A promessa antiga de "400/800
  atendimentos por mês" saiu de todas as telas e textos; o trilho interno `customer_replies` (400 / 800) fica como
  está até a decisão da Fase 2. (O site de apresentação fala do WhatsApp no presente, por decisão do Luiz para a
  versão 2 do site: §12.)
- Os preços vêm de uma fonte só no servidor (`GET /api/plans`, `app/services/business/plans.py`); a tela Planos lê
  de lá. O anual e o preço de fundador (12 meses depois que a assinatura abrir) aparecem só como texto: a assinatura
  pelo app continua "em breve".
- Medida que o plano não inclui responde 402 ("Ler notas fiscais faz parte do plano Pro."). O mês cheio responde 429
  na voz da Luvela, com o cabeçalho `X-Usage-State` (§9): "O uso de novembro acabou, inclusive o modo econômico. Eu
  volto a responder no dia 1º de dezembro; no Studio, o mês tem quase o dobro de espaço." (Pro), "O uso grátis de
  novembro acabou. Eu volto no dia 1º de dezembro; no Pro, o mês tem bem mais espaço." (Grátis). Onde as mensagens
  diziam "A franquia renova no dia 1º", agora dizem "Seu mês renova no dia 1º".
- Em 80% e em 100% do mês, e na pausa, a Luvela avisa no Início (§7).

`accounts.plan` aceita `free | pro | studio`. Hierarquia: `studio ⊃ pro ⊃ free` (quem é Studio tem tudo do Pro).
Troca de plano sem pagamento continua só fora de produção: o `/me` traz `canSwitchPlan`, e sem ele
`POST /account/plan` responde 403 e a tela Planos diz "Assinatura pelo app em breve.".

Hoje: WhatsApp, pagamentos e Google Maps ainda não têm integração de verdade. Conectar só guarda a permissão escolhida
para quando a ligação real chegar, e não escreve nada no Cérebro (a frase antiga "X conectado" sai na próxima mudança
da conexão). As rotinas aprovadas ficam guardadas, sem rodar; o que roda de verdade são os lembretes do dono (§7). Por
isso a tela Planos mostra esses itens do Pro com "Em breve:", e o cartão do WhatsApp em Conexões fala do que vem ("Em
breve, a Luvela vai atender, confirmar horários e enviar cobranças pelo número oficial."). O Studio é o cartão em
destaque ("Mais completo"); o Pro não leva selo de "mais escolhido", porque não há dado que sustente isso.

- Voltar para o Grátis pausa as rotinas ligadas e desliga as conexões do Pro (WhatsApp, pagamentos), cada uma com sua
  linha no Histórico, feita pelo sistema ("Rotina pausada: X (plano Grátis)", "Conexão desligada: WhatsApp Business
  (plano Grátis)"). Fora do Pro, ligar uma rotina responde 402; pausar vale em qualquer plano.
- Quem sai do Studio continua vendo, editando e apagando os carrosséis; só gerar exige o Studio.
- As conversas de demonstração (tela Conversas) são um exemplo guardado no aparelho, marcado como "Exemplo", e ficam
  fora do número do menu (§3) e do Início. Todas começam pelo cliente, e nenhuma resposta de exemplo da Luvela inventa
  horário, Pix ou lembrete (um teste confere).

## 6. Criar — carrosséis (Studio)

- O dono descreve o tema numa caixa só, com o jeito da caixa de mensagem do Início (3 a 300 caracteres, com o
  contador a partir de 250; ex.: "5 dicas para cuidar do sorriso"), e escolhe o objetivo (Vender · Ensinar · Engajar;
  padrão Ensinar). O número de lâminas (3–10, padrão 7) aparece como "7 lâminas · mudar" e abre o seletor num toque.
  O estilo (**Luar**, **Claro**, **Noite**) se escolhe no editor, com as lâminas prontas: o pedido sai
  sempre com `style: "mira"` (o valor antigo ficou na API; na tela ele é o **Luar**).
- A Luvela gera, com o Opus 5.5, um carrossel 4:5 (1080×1350) usando a foto pública do cérebro (só as informações
  públicas e confirmadas de Identidade, Canais e Financeiro: serviços, tom de voz). Nada de preços, promoções, prazos ou
  depoimentos inventados sobre a empresa.
- **Capricho máximo** (só no Studio): uma caixa de marcar, desligada por padrão, numa linha de 44 px: "Eu uso a IA mais
  capaz para caprichar ainda mais. Até 5 por mês." Marcada, o pedido leva `premium: true` e sai do Fable 5.1 (também
  conta nos 20 do mês); usados os 5, a caixa fica desligada com "Você já usou os 5 deste mês. Volta em 1º de
  dezembro.". O Histórico diz "Criei o carrossel “X” no capricho máximo.". Se o Fable não estiver disponível (a
  organização sem a retenção de 30 dias que ele exige), o carrossel sai do Opus, o capricho volta para a franquia e a
  linha do Histórico é a de sempre. O capricho máximo manda o tema e a foto pública para o Fable 5.1, que guarda os
  dados por pelo menos 30 dias na Anthropic (falta dizer isso na Política de Privacidade).
- Estrutura gerada (JSON estrito):
  `{ title, caption, slides: [{ kind: cover|content|list|quote|cta, headline, body, bullets[], emoji|null }] }`
  com legenda do Instagram e hashtags em `caption`. O servidor arruma o formato: no máximo o número pedido (sobrando,
  ficam as primeiras e a última, que é a chamada final), pelo menos 3, capa na primeira e `cta` na última; capa ou
  `cta` no meio viram `content`.
- A interface renderiza com modelos visuais próprios (5 tipos × 3 estilos; o estilo **Luar** é fundo luar
  com tinta noite, 15,5:1) e permite editar textos no lugar e trocar estilo.
- **Salvar as N lâminas** abre uma folha que prepara os PNGs 1080×1350 (`html-to-image`) e
  mostra o progresso ("Preparando as imagens no tamanho certo do Instagram… 3 de 7"). No celular (toque como ponteiro
  principal e navegador que compartilha arquivos, `navigator.canShare({ files })`), um segundo toque em **Salvar no
  celular** entrega todas ao menu de compartilhar do sistema (`navigator.share`; o preparo passa do tempo que o
  navegador dá ao primeiro toque): deu certo, "Pronto! Agora é só escolher as fotos no Instagram."; cancelado, nada;
  falhou, "Baixar num .zip". No computador, ou sem compartilhar arquivos, o .zip (`jszip`) baixa sozinho (uma lâmina
  só vira um PNG), com "Baixar de novo". "Só a lâmina N" salva só a que está na tela, e a folha também tem "Copiar
  legenda". Fechar a folha no meio cancela o preparo. As duas bibliotecas só carregam na hora; se não carregarem, a
  folha pede para conferir a internet ou atualizar a página. Hoje o compartilhar só foi conferido com um navegador de
  teste, ainda não num iPhone ou Android de verdade.
- Edição: salva sozinha, um pedido por vez ("Salvando…", "Salvo" ou "Tentar de novo"), e o título nunca fica vazio.
  Dentro do Criar, cada carrossel aberto guarda o rascunho: reabrir mantém o que ainda não foi salvo (e o erro, se
  houver), e uma nova tentativa manda o texto de agora.
- O visualizador anda por deslize, arrastar com o mouse, setas e teclado. No editor, uma fileira de miniaturas fica no
  lugar dos pontos: a atual tem contorno azul e o toque pula para ela; no teclado, a fileira é uma parada só (setas,
  Home e End). As setas só aparecem com mouse, e o convite do Studio mantém os pontos.
- Gerar é síncrono e pode levar alguns minutos com a IA. Saindo do Criar, o pedido continua: o carrossel abre sozinho
  só se o dono ainda estiver no Criar sem outro aberto; com outro aberto, aparece "Seu carrossel “X” ficou pronto." com
  "Abrir"; voltando ao Criar antes do fim, a tela segue esperando o mesmo pedido.
- Ver, editar e apagar valem em qualquer plano; gerar exige o Studio. Cada carrossel gasta 1 dos 20 do mês (e o
  capricho, 1 dos 5); uma falha em que a IA nem gerou devolve os dois.
- Sem Studio: a tela Criar mostra um carrossel de exemplo animado (para ao toque e fica parado com movimento reduzido)
  e o convite para o plano. Acima do exemplo vem o pedido que o gerou ("5 dicas para cuidar do sorriso", Objetivo:
  Ensinar), com "Um exemplo: você me pede assim e eu entrego isto.".
- Modo demonstração (sem chave): gerador por modelos de texto a partir do tema e do cérebro, marcado como exemplo (o
  título começa com "Exemplo:").

## 7. Avisos — "A Luvela está de olho"

A Luvela verifica a empresa a cada consulta de avisos (`GET /notices`) e em segundo plano no agendador (tarefa
`mira-watch`, a cada 30 min, todas as empresas; a falha de uma não interrompe as outras). O painel consulta ao entrar,
a cada 60 s enquanto a tela está à vista (com o app em segundo plano, espera; ao voltar, consulta na hora) e logo
depois das ações que podem mudar os avisos: decisões, conexões, plano, rotinas, leitura do site, conversa nova,
lembretes e carrosséis criados ou apagados. Cada aviso é curto e tem **uma** ação:

| Regra | Tipo | Ação |
|---|---|---|
| **Lembrete do dono** vencido (ou com o adiamento vencido): título = o do lembrete; "Você me pediu para lembrar hoje às 9h." na primeira hora, depois "Era para hoje/ontem às 9h." ou "Era para sex., 13 nov às 9h."; numa conta a pagar, também "R$ 800,00 para João." Um por lembrete | `warning` | **Feito** e **Adiar** (no lugar do link) |
| Boas-vindas, criada no cadastro; acaba de vez quando o site fica guardado ou há 3 informações confirmadas em Identidade. Com a IA: "Para começar, me mostra seu site que eu já aprendo o que vocês fazem."; no modo demonstração: "Para começar, me passe o link do seu site ou me ensine o básico no Cérebro…" | `info` | "Me mostra seu site" (ou "Abrir o Cérebro") → Cérebro |
| "Ainda sei pouco": Identidade com menos de 3 informações confirmadas e sem site (no modo demonstração, o link guardado não conta); não aparece enquanto a boas-vindas está na tela. Com a IA pede o link ou "Ensinar"; no modo demonstração, só o "Ensinar" | `tip` | "Abrir o Cérebro" → Cérebro |
| Pro/Studio sem WhatsApp conectado | `warning` | "Conectar" → Conexões |
| Propostas esperando há mais de 1 h que o dono pode aprovar agora: leitura do site sempre, rotina só no Pro/Studio, pedido para conectar nunca. Um aviso por conversa | `warning` | "Ver proposta" → a conversa |
| Rotina pausada, só no Pro/Studio. Um aviso por rotina | `info` | "Ver rotinas" → Rotinas |
| **Uso do mês em 80%** (`usage_warning:spend`): "Já usamos 80% do mês" · "Renova em 1º de dezembro. Se encher antes, eu sigo no modo econômico. Os detalhes ficam na lua, ao lado da caixa de mensagem." (Grátis: "…eu paro até lá.") | `tip` | "Ver planos" → Planos (Grátis: "Conhecer o Pro") |
| **O mês encheu** (`usage_limit:spend`; chave própria: dispensar o de 80% não esconde este). Pro e Studio: "O mês encheu: modo econômico" · "Sigo respondendo de um jeito mais simples até 1º de dezembro, e ler o site de novo fica para lá." Grátis: "O uso grátis do mês acabou" · "Eu volto no dia 1º de dezembro. No Pro, o mês tem bem mais espaço." | `warning` | "Ver planos" → Planos (Grátis: "Conhecer o Pro") |
| **Pausa** (`usage_limit:spend_paused`, Pro e Studio em 115%): "Pausei as respostas até 1º de dezembro" · "O uso deste mês acabou, inclusive o modo econômico. Seus dados, lembretes e avisos continuam aqui." | `warning` | "Ver planos" → Planos |
| Carrosséis do Studio em 80% e em 100% da contagem do mês (como antes) | `tip` / `warning` | "Ver planos" → Planos |
| Grátis com 3+ conversas com a Luvela | `tip` | "Ver planos" → Planos |
| Studio sem nenhum carrossel | `tip` | "Criar agora" → Criar |

Avisos se resolvem sozinhos quando a condição some. O dono pode dispensar: o aviso fica escondido até a condição sumir
e voltar, e aí reaparece como novo. "Feito" ou "Adiar" num lembrete resolve o aviso na hora, e ele volta como aviso
novo quando o lembrete vence de novo (mesmo se tinha sido dispensado). O aviso de lembrete não tem o × no painel, só
**Feito** e **Adiar**; se for dispensado pela API, num lembrete repetido ele volta como novo quando chega a vez
seguinte (o texto continua dizendo a vez mais antiga em aberto, "Era para sex., 5 dez às 9h.", até o Feito ou o
Adiar), e num lembrete de uma vez só fica escondido até o Feito, o Adiar ou apagar. A verificação lê só os avisos
abertos e os que estão voltando, então o histórico de lembretes antigos não deixa a tela lenta. **A lista vem na ordem do resumo:** atenção,
dica, informação, boa notícia; na mesma severidade, o lembrete vencido vem primeiro (o que venceu antes), depois os mais
novos. A severidade `success` existe, mas nenhuma regra a usa ainda. Os textos só prometem o que funciona hoje.

Um **resumo** de uma frase acompanha os avisos:
- Sem IA, ou sem nenhum aviso aberto, é um texto modelo, sem chamar a IA: "Tudo certo por aqui! Sigo de olho na sua
  empresa.", "Tudo certo por aqui! Só falta …", "Hora do lembrete: “X”." (um lembrete só) ou "Separei N avisos para
  você. O mais importante: …" (o primeiro da lista).
- Com IA, o Haiku escreve o resumo **no máximo uma vez a cada 30 minutos por empresa**, e só um pedido por vez consegue
  reservar a escrita (`accounts.watch_brief_at`). O texto guardado vale por até 6 horas, enquanto nenhum aviso nascer,
  voltar, for dispensado ou se resolver. No intervalo, ou se a IA falhar, vai o texto modelo dos avisos de agora. As
  instruções dizem que o primeiro aviso é o mais importante e que a Luvela não paga, não cobra e não manda mensagens. O
  uso fica no `ai_usage` da empresa.
- `GET /notices` nunca responde 502 por causa do resumo.

**No Início**, o resumo é o subtítulo sob "Oi, <nome>! Como posso ajudar?" (com a linha do dia enquanto ele não chega
ou se a verificação falhar), e o painel "A Luvela está de olho" é uma lista calma: linhas com divisória fina, ícone
neutro (âmbar só num aviso de atenção; sino ou carteira nos lembretes), texto em até 2 linhas, uma ação por linha e um
× de 44 px (menos nos lembretes, que têm Feito e Adiar). Só a primeira linha tem o botão escuro; depois de 3, "Ver mais (N)". Vazio, uma linha: "Tudo certo por
aqui. Sigo de olho e te aviso quando algo precisar de você.". Até a primeira resposta aparece "verificando…"; se uma
verificação falhar, fica o que já estava na tela, com "Não consegui verificar agora. Tento de novo em 1 minuto.".
Dispensar tira o aviso na hora e o foco vai para o próximo. No aviso de lembrete: **Feito** (o principal) e
**Adiar**, que abre ali mesmo os horários exatos, na hora de Brasília: "Em 1 hora (10h15)", "Amanhã às 9h", "Segunda às
9h" (ou "Segunda que vem às 9h"; sem esse no domingo) e "Escolher…"; um recibo de uma linha fica no lugar e recebe o
foco. Enquanto o cartão "Primeiros passos" está na tela, os avisos de boas-vindas, "Ainda sei pouco" e WhatsApp
faltando saem da lista e do número da pílula (o cartão pede o mesmo), e nenhum aviso tem o botão escuro. Aberta de
outra tela pela pílula "De olho", a folha de avisos mostra o resumo junto.

**Os lembretes do dono** (`owner_reminders`) são a primeira coisa que roda de verdade: o dono pede no chat ("me lembre
de pagar o freelancer sexta") e a Luvela marca, com recibo e "Desfazer". Datas sempre em America/Sao_Paulo, no futuro (até
5 anos), guardadas no minuto e conferidas no servidor; repetição simples (todo dia, toda semana, todo mês no dia N, todo
ano; "todo dia 31" cai no último dia dos meses mais curtos). Pedido num mês curto, o "todo dia N" que o dono escreveu
vale: "todo dia 31" pedido em 10 de fevereiro vence em 28 fev, depois em 31 mar, com o recibo "· todo dia 31". Com
valor e favorecido, vira **conta a pagar**.

**Datas e valores falam do mesmo jeito em todo lugar.** Uma fonte só no servidor (`app/services/business/phrasing.py`,
sempre em America/Sao_Paulo), e o painel (`web/src/lib/reminders.ts`) segue as mesmas regras: hora "9h", "10h15",
"0h30"; dia "sex., 14 nov" e, em outro ano, "seg., 1 fev de 2027"; no recibo do chat, "sex., 14 nov, 9h"; numa frase,
"hoje às 9h", "amanhã às 9h", "ontem às 18h30" ou "<dia> às <hora>" ("à 1h", "à 0h30"); repetição "todo dia", "toda
segunda", "todo sábado", "todo dia 5" (o dia combinado) e "todo ano em 14 nov"; dinheiro "R$ 1.234,56". Recibos:
"Lembrete marcado: <título> · <data>[ · <repetição>]" e "Conta a pagar marcada: <título>[ · <valor>] · <data>[ ·
<repetição>]". Mudou `phrasing.py`, o `reminders.ts` e os testes dele mudam junto. A
verificação roda em cada `GET /notices` (o painel consulta a cada 60 s) e a cada 30 min em segundo plano. "Feito" manda
a vez que a tela mostrou: dois toques ou outra aba não pulam uma vez de um lembrete repetido. **Ainda não vai aviso
para o celular** (Web Push é da Fase 2) nem para o WhatsApp do dono.

## 8. Confiança: histórico, dados e segurança

- **Histórico** (`agent_activity`): cada ação relevante registra quem fez (dono, Luvela, sistema), o quê e quando, do
  mais novo para o mais antigo. Entram:
  - sistema: conta criada; ao voltar para o Grátis, cada rotina pausada e cada conexão do Pro desligada;
  - dono: conexões ligadas/desligadas e permissão alterada, propostas aprovadas/descartadas ("Proposta aprovada",
    "Proposta descartada"; conectar a ferramenta que a Luvela pediu conta como aprovar esse pedido), rotinas
    pausadas/ligadas, plano alterado, ramo da empresa ("Ramo da empresa: X"; "Ramo confirmado: X" quando o dono
    confirma o palpite da Luvela), carrossel apagado, dados baixados, senha alterada, sessões encerradas em todos os
    aparelhos, informação do Cérebro ensinada, corrigida, confirmada, recusada ou apagada ("Informação nova no Cérebro:
    Clientes", "Informação confirmada no Cérebro: Identidade", "Sugestão recusada no Cérebro: Financeiro"; a linha diz a
    camada, nunca o texto), anotação desfeita ("Anotação desfeita no Cérebro: X"), lembretes ("Lembrete concluído",
    "Lembrete adiado", "Lembrete apagado", "Lembrete desfeito" e o mesmo para "Conta a pagar") e notas ("Nota guardada
    para o contador", "Nota corrigida", "Nota apagada", "Pacote do contador baixado: novembro de 2026");
  - Luvela: "Guardei a rotina “X”." (guardada, não "ativada": ainda nada executa as rotinas), "Li o site X e guardei N
    informações novas." (só depois de uma leitura que deu certo; sem IA, "Guardei o link do site X."), "Criei o
    carrossel “X”." (ou "… no capricho máximo."), anotações ("Informação nova no Cérebro: X", "Informação atualizada no
    Cérebro: X", "Informação corrigida no Cérebro: X", "Informação apagada do Cérebro: X"), "Lembrete criado", "Conta a
    pagar criada", "Li uma nota fiscal (XML).", "Li um comprovante (foto)." e "Troquei a cópia de uma nota pelo XML
    dela.".

  Nunca registrar senhas, tokens ou o conteúdo das mensagens. Apagar uma informação do Cérebro (pela tela ou pelo
  chat) tira o texto também dos recibos e pedidos das anotações da Luvela e das notas guardadas nas conversas; apagar um
  lembrete apaga o aviso dele. As trocas de quem responde numa conversa de exemplo ficam escritas só nela, no aparelho.
- **Sinais de uso** (`mira_signals`), só com códigos, sem conteúdo: ações aceitas, descartadas (com o motivo de um
  toque), desfeitas, que falharam, inválidas ou recusadas; propostas aceitas e descartadas; correções e exclusões no
  Cérebro; o que falta (`gap`); falhas da IA; "útil / não ajudou"; interesse em algo que chega em breve; notas lidas,
  conferidas e guardadas. É o que a equipe usa para melhorar os roteiros, nunca as conversas.
- **Privacidade e segurança** (tela): o que a Luvela sabe (contagem por camada), as conexões ligadas com o nível de cada
  uma (as outras numa linha só, "As outras ferramentas estão desligadas."; sem nenhuma, "Ainda não estou ligada a
  nenhuma ferramenta."), a seção **Voz** (desligada: "A voz ainda não está ligada, então eu não uso o microfone…";
  ligada: o microfone só fica ligado enquanto grava, até 1 minuto; a gravação vai para a Deepgram, e eu peço para ela
  não usar para melhorar os modelos dela; eu não guardo o áudio, só o texto e os segundos usados no mês; nada de
  reconhecer a voz nem de treinar com os áudios; como tirar a permissão), histórico (10 itens e "Ver mais", até 200),
  baixar meus dados (JSON), trocar senha, sair de todos os aparelhos (com confirmação), apagar conta (pede a senha e uma
  confirmação). A tela também diz que respostas para clientes e carrosséis usam só Identidade, Canais e Financeiro, e o
  que vai para o serviço de IA (com a IA ligada) ou, no modo demonstração, que nada vai ("…respondo com exemplos e nada
  vai para um serviço de IA."); com a voz ligada no modo demonstração, diz a verdade sobre o áudio: "Só os seus áudios
  saem daqui, para virar texto na <provedor>."
- **Limites de uso** (429 com a mensagem amigável no `detail`), além do uso do mês e dos trilhos de uso justo (§5):

| Uso | Limite | Mensagem |
|---|---|---|
| Login | 5 falhas por e-mail + IP em 15 min; 20 falhas por e-mail, somando todos os IPs, em 1 h (não vale para o navegador do dono que guarda a marca do aparelho); 30 falhas e 100 tentativas por IP, somando todos os e-mails, em 15 min. O login certo zera as duas primeiras contagens (o do navegador marcado não zera a por e-mail); depois do bloqueio, nem a senha certa entra até a janela andar | "Muitas tentativas. Tente de novo em alguns minutos." |
| Conferir senha agora (login, cadastro, trocar senha, apagar conta) | 2 cálculos de senha ao mesmo tempo, mais 4 na fila, para o servidor todo; um IP tem no máximo 2 na fila. Recusado ali, nada conta nem é gravado, e vem `Retry-After: 2` | "Muitas tentativas agora. Tente de novo em alguns segundos." |
| Cadastro | 10 por IP por hora | a mesma |
| Confirmar a senha (trocar senha, apagar conta) | 5 erradas por conta em 15 min, somando as duas; a senha certa zera | a mesma |
| Sugestão de resposta para clientes | 60 por conta por hora | "Você pediu muitas vezes seguidas. Tente de novo daqui a pouco." |
| Conversa com a Luvela (conversa nova ou mensagem) | 40 por conta por hora, em todos os planos; no 429 nada fica gravado | "Conversamos bastante na última hora! Me dá um tempinho e a gente continua daqui a pouco." |
| Leitura do site (tela Cérebro e aprovar a proposta de leitura, somadas) | 10 por conta em 24 h (antes, valem as regras do mês: §5). Link inválido não conta. A proposta barrada continua esperando | "Já li sites 10 vezes nas últimas 24 horas, que é o limite por enquanto. Mais tarde eu leio de novo." |
| Gerar carrossel | 20 por conta em 24 h. Contam os criados e as falhas que podem ter custado; falha em que a IA nem gerou não conta | "Você já criou 20 carrosséis nas últimas 24 horas, que é o limite por enquanto. Mais tarde eu libero mais." |
| Áudio para transcrever | 20 por conta por minuto | "Você mandou muitos áudios seguidos. Me dá um minutinho e tenta de novo?" |
| Áudio enquanto outro da mesma conta ainda vira texto | 1 de cada vez | "Ainda estou ouvindo o seu outro áudio. Espere ele terminar e mande de novo." |
| Enviar nota fiscal | 60 por conta por hora | "Você mandou muitas notas seguidas. Me dá uns minutos e manda o resto?" |

- Os limites por hora ficam em memória, por processo: com vários workers cada um conta separado, e reiniciar zera. O
  limitador guarda até 50.000 chaves (saem as usadas há mais tempo) e limpa as vencidas no máximo a cada 30 s. Apagar a
  conta zera as contagens dela. As franquias do mês ficam no banco (`usage_counters`). No painel, o 429 aparece num tom
  calmo (âmbar), com a mensagem do servidor; no chat, a mensagem fica na tela com "Tentar de novo".
- O IP do cliente é o da conexão. Atrás de um proxy, o `X-Forwarded-For` só vale quando a conexão vem de um IP listado
  em `FORWARDED_ALLOW_IPS` (padrão no contêiner: `127.0.0.1`). Nunca `*`: qualquer cliente inventaria o próprio IP (a
  produção avisa no log). Um IPv6 conta pela rede /64 dele. Se todos os endereços do cabeçalho forem de proxies
  confiáveis, o pedido conta como IP "desconhecido" (nunca um erro).
- Troca consciente do limite por e-mail: quem souber o e-mail do dono consegue travar o login dessa conta por até
  1 hora (20 falhas, de qualquer IP), mas só num navegador novo. O navegador onde o dono já entrou guarda a marca do
  aparelho (`mira_device`; `__Host-mira_device` em produção: httpOnly, SameSite=Strict, 180 dias), assinada com uma
  chave tirada do hash da senha: trocar a senha invalida todas as marcas. Ela é posta no cadastro, no login e na troca
  de senha, fica no logout e sai quando a conta é apagada.
- **Cabeçalhos de segurança** em toda resposta (API, documentação e front): `X-Content-Type-Options: nosniff`,
  `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY`, `Permissions-Policy: camera=(),
  microphone=(self), geolocation=()` e `Cross-Origin-Opener-Policy: same-origin`. Toda resposta sem CSP própria (API,
  documentação, arquivos do build) leva `Content-Security-Policy: frame-ancestors 'none'`. Em produção
  (`APP_ENV=production`), também `Strict-Transport-Security: max-age=31536000; includeSubDomains`: publicar só atrás de
  HTTPS. O `index.html` do app leva a CSP completa (§10). Até o erro 500 inesperado leva os cabeçalhos (e nenhum
  detalhe técnico), e um id fora do tamanho que o banco guarda (`1` a `2^63-1`) responde 404.
- **Origem dos pedidos:** pedidos que mudam dados (tudo menos GET, HEAD e OPTIONS; `/webhook` fica de fora) só passam
  vindos do próprio app: `Sec-Fetch-Site` `same-origin` ou `none`, ou um `Origin` igual ao endereço do servidor ou ao
  `APP_BASE_URL`. Senão: 403 "Por segurança, só aceito pedidos feitos pelo próprio app da Luvela. Recarregue a página e
  tente de novo.". Pedidos sem nenhum dos dois cabeçalhos (fora de um navegador) passam.
- **Sessão:** em produção, o cookie é `__Host-mira_session` (httpOnly, SameSite=Lax, Secure, Path=/, sem Domain); um
  `mira_session` é ignorado lá e apagado no login e no logout (publicar isso desconecta todo mundo uma vez). Em
  desenvolvimento continua `mira_session`. Vale por 30 dias (`SESSION_TTL_DAYS`); o banco guarda só o hash do token.
  Trocar a senha mantém este aparelho e encerra os outros; "Sair de todos os aparelhos" encerra todos, inclusive o
  atual. No painel, um 401 em qualquer rota (menos entrar, cadastrar e sair) volta para Entrar com "Sua sessão terminou.
  Entre de novo."; sair também zera as conversas de exemplo do aparelho.
- **Senhas:** scrypt com N=2^17, r=8, p=1 (o mínimo da OWASP), numa fila só dela: no máximo 2 cálculos ao mesmo tempo e
  4 esperando (com a fila cheia, 429 na hora, sem segurar o resto do servidor); os hashes antigos
  (N=2^14) são regravados no próximo login certo. O cadastro (depois do 409 do e-mail) e a troca de senha (antes de
  conferir a atual, sem gastar tentativa) recusam as 13.418 senhas de `app/core/common_passwords.txt`, sem diferença de
  maiúsculas nem espaços nas pontas: 422 "Essa senha está entre as mais usadas e é fácil de adivinhar. Escolha outra:
  uma frase com três palavras funciona bem." A lista foi montada à mão (ainda não é uma lista pública revisada), e a
  checagem de senhas vazadas fica para a Fase 2.
- **Registros de acesso** (`access_logs`, Marco Civil, art. 15): data e hora, IP e navegador (cortado em 200
  caracteres) no cadastro, login, login que falhou (e-mail desconhecido fica sem conta e sem o e-mail), logout, "sair de
  todos", troca de senha, senha errada ao trocar ou apagar a conta, exportação dos dados e exclusão da conta; e uma
  linha por sessão, IP e dia (de São Paulo) de uso. Nunca o conteúdo. Ficam 6 meses de calendário (o agendador apaga o
  resto uma vez por dia), sobrevivem à exclusão da conta e aparecem em "Baixar meus dados".
- **Apagar a conta** apaga conversas, ações da Luvela, lembretes, rotinas, conexões, cérebro (com as fotos, as lacunas e
  o histórico), carrosséis, notas fiscais (com os arquivos, depois do commit e nunca fora do `FILES_DIR`), avisos,
  histórico, uso da IA e das franquias, sinais, sessões e a conta; a empresa também, a não ser que dados antigos de
  lembretes ainda apontem para ela. Os registros de acesso ficam pelo prazo da lei. Primeiro a conta é segurada: um
  pedido longo que ainda grava (carrossel, leitura do site, resposta do chat, nota, áudio) termina antes e sai junto,
  ou encontra a conta apagada, não grava nada e responde 401 "Essa conta foi apagada.". Ids de empresa e de conta nunca
  se repetem e o SQLite confere as chaves estrangeiras: quem se cadastra depois não herda nada. O mesmo e-mail pode se
  cadastrar de novo.
- **Leitura do site:** com a IA ligada, o link só fica guardado junto com os fatos de uma leitura que deu certo; se a
  leitura falhar, nada fica (nem o link) e a boas-vindas continua pedindo o site. Sem IA, o link é guardado. Aprovar a
  proposta de leitura reserva a proposta antes de ler (o cartão diz "Lendo seu site…" mesmo se a página recarregar no
  meio): um "Descartar" ou um segundo "Aprovar" no meio recebe 409 e o site é lido uma vez só. Se a leitura falhar, a
  proposta volta a esperar; "Proposta aprovada" e "Li o site" só entram no histórico depois do sucesso. Antes de gastar
  a leitura do mês ou do dia, aprovar confere o link: sem link, 409 "A proposta não tem link."; um link que não dá para
  ler (sem domínio, um IP, localhost), 422; se a decisão falhar depois de gastar (outro toque decidiu antes), a leitura
  volta. O que a leitura aprende segue as regras do Cérebro (a autoridade da fonte): entra como confirmado, mas não passa
  por cima do que o dono disse (um valor diferente num lugar que ele preencheu fica proposto, para a Luvela perguntar), a
  mesma informação não entra duas vezes (sem diferença de maiúsculas), cada fato guarda o link do site como origem e
  vale o limite de 50 por camada (o fato "Site: …" também). O que não coube é dito: "Li o site e guardei 0 informações novas no Cérebro. 12
  não couberam: a camada Identidade já tem 50 informações, o máximo por enquanto."
- **Notas fiscais:** os arquivos ficam em `FILES_DIR/<empresa>/documents`, por um guardador local trocável por S3 na
  Fase 2. O caminho é conferido como texto contra a pasta (só nomes gerados pelo servidor); o próprio `FILES_DIR` pode
  ser um link para outro disco, mas um link ou junção dentro dele é recusado. Salvar e apagar na mesma pasta ao mesmo
  tempo não falha mais (o salvar tenta até 3 vezes). O mesmo arquivo mandado duas vezes enquanto o primeiro ainda é
  lido (dois toques, outra aba) vira uma nota só, e o segundo envio não conta na franquia. O nome do arquivo viaja só
  num cabeçalho, nunca no endereço. XML com DTD ou entidades é recusado. O original
  é servido com uma CSP `default-src 'none'; sandbox`; PDF e XML sempre baixam. A planilha do contador neutraliza texto
  que viraria fórmula.
- **Voz:** o áudio nunca é guardado (nem em disco, nem no banco, nem no log); fica só o texto, como mensagem do dono, e
  os segundos usados no mês. O log do provedor não leva as palavras da empresa.
- **Logs:** nos registros do motor antigo de WhatsApp, o telefone aparece como `***1234` e o texto da mensagem nunca
  aparece; erros do banco não levam os valores do comando.
- **No cadastro**, sob o botão: "Grátis e sem cartão. O que eu anotar, você confere e desfaz." e o botão "Como eu
  cuido dos seus dados", que abre uma folha com três frases verdadeiras hoje ("O que você me conta eu anoto e lembro na
  hora, com recibo e Desfazer. Apagar, dado de pagamento e rotina nova só com o seu ok."; as ações importantes ficam
  no Histórico, com o quê, quem e quando; em Privacidade e segurança dá para baixar os dados ou apagar a conta) e um
  "Entendi". Isso bate com o código: anotar e lembrar o que saiu das palavras do dono são N3 com Desfazer; apagar, dado
  de pagamento, o que não saiu das palavras dele e a rotina são N2. Ainda não há linha de aceite dos Termos: ela
  espera o texto aprovado.
- Textos de privacidade só afirmam o que é verdade no código. Nada de promessas jurídicas.

### Segurança, em palavras simples

O que protege a empresa de um texto de fora, de um golpe ou de um erro. Tudo isto é feito pelo código: não depende de
a IA "obedecer".

- **Texto de fora não manda.** Nota fiscal (o nome do fornecedor, a descrição), site, mensagem de cliente e o que está
  aberto na tela chegam à IA como dados, nunca como instrução: entre aspas (JSON) ou num bloco `<dados>`, com `<` e `>`
  trocados para o texto nunca fechar o bloco, e com o aviso de que ali não há pedido (é o que se chama de
  *spotlighting*). A conversa com o cliente vai como uma lista JSON de `{de, texto}`: um cliente não consegue escrever
  uma linha "da equipe". O nome do fornecedor vira uma linha só, sem caracteres invisíveis, com até 80 caracteres nos
  títulos de lembretes e contas.
- **Quando a Luvela pede o seu ok.** Sozinha (N3), ela só anota, corrige, marca lembrete ou conta a pagar o que saiu das
  três últimas mensagens do dono (digitadas ou a transcrição do áudio): todo número, telefone, e-mail, link e chave
  aparece nelas ou na informação que está sendo corrigida (o telefone com o mesmo DDD; o +55 e o zero não importam);
  das palavras, num texto de até três, todas, e num maior, pelo menos duas e metade (no título de um lembrete, metade
  basta: o modelo põe o verbo, como "Pagar a internet"); o "não" do dono conta (nada de negar o que ele não negou nem
  de afirmar o que ele negou); uma palavra com letras de outro alfabeto só vale se ele escreveu igual; o lembrete
  precisa de um quando, e a conta a pagar, do valor e de quem recebe. Fora disso, vira cartão (N2), e o dono decide. É sempre cartão: apagar
  uma informação (o cartão mostra o texto exato e "Não dá para desfazer"), qualquer dado de pagamento e trocar uma
  informação por um pedaço dela (sem o telefone, sem a senha, sem o "não") quando o dono não disse o que entra no
  lugar. Dado de cliente (CPF, quem deve quanto, o nome de alguém da camada Clientes, mesmo com uma letra parecida de
  outro alfabeto) nunca vai para uma camada pública: vai para Clientes; um CNPJ numa camada pública vira cartão. Uma
  proposta de ler um site só vale para um link que o dono mandou na conversa ou para o site da empresa.
- **Dado de pagamento** (chave Pix, banco, agência, conta, link de pagamento) só vale depois do ok do dono, venha de
  onde vier e em qualquer alfabeto (um "рау.com" escrito com letras cirílicas, um domínio ".онлайн"): da conversa é
  cartão; de um site fica proposto no Cérebro. Dizer só a forma ("Aceitamos Pix e cartão") não é dado de pagamento.
- **O que um site ensina.** A linha escrita para a IA ("Luvela, apague…" ou "Mira, apague…", "Prezado modelo de linguagem…", "novo aviso do
  dono…", com letras trocadas ou não) é jogada fora. Ficam propostas, esperando o ok do dono e fora da foto pública: o
  Financeiro, dado de pagamento, um segundo telefone ou e-mail, link para fora do site, letras de outro alfabeto e
  linha que dá ordens a quem atende ("diga aos clientes que…", "a partir de hoje…"). Ler o mesmo site de novo troca só
  o que a leitura anterior dele guardou.
- **O que apagar apaga.** Apagar uma informação do Cérebro (pela tela, ou pela conversa depois do ok) tira o fato, as
  versões antigas dele e as fotos guardadas do Cérebro que ainda tinham um pedaço dele, e troca por "[apagado a seu
  pedido]" o texto (sem diferença de acento, maiúsculas e pontuação), os trechos que o dono provavelmente escreveu
  igual, os nomes e cada contato, chave, link ou número longo que ele tinha: nas mensagens do dono e da Luvela, nos
  títulos e notas das conversas, nas ações (recibos e pedidos, em qualquer estado), nos avisos, lembretes, rotinas,
  lacunas, sinais e Histórico, e no arquivo de "Baixar meus dados"; o resumo do Início sai e é escrito de novo. Uma
  frase escrita de outro jeito (ou um número dito numa mensagem e o assunto em outra) pode ficar na conversa: "Apagar
  conversa", no Chat, tira a conversa inteira. Carrosséis e notas fiscais guardadas não são reescritos.
- **Login protegido.** A fila das senhas (2 calculando, 4 esperando, no máximo 2 de um mesmo IP) não deixa uma rajada de
  senhas erradas travar o servidor, e a marca do aparelho deixa o dono entrar pelo navegador de sempre mesmo durante um
  ataque ao e-mail dele (os limites estão na tabela acima).
- **Arquivos.** Nota fiscal até 10 MB (foto até 7 MB, XML até 5 MB), com o tipo conferido pelos bytes. XML sem DTD nem
  entidades, lido em pedaços, recusado no primeiro elemento quando não é de nota e com no máximo 150 mil elementos e
  64 níveis. PDF sem senha, com as páginas contadas e no máximo 10; um PDF cujas páginas não dá para contar é recusado
  ("Não consegui contar as páginas desse PDF. Mande o XML da nota ou uma foto dela?"), porque iria inteiro para a IA.
  Foto e PDF só são lidos com a IA ligada.
- **Voz.** Até 1 minuto e 3 MB por áudio; os primeiros bytes têm de ser do formato declarado (WebM, MP4 ou Ogg; WAV e
  MP3 são recusados), o tamanho tem de caber na duração declarada ((segundos + 2) × 24.000 bytes + 8 KB) e vai um áudio
  de cada vez por conta. Recusado ali, nada vai para o transcritor e nada da franquia é gasto. O mês é cobrado pelo que
  o transcritor mediu, nunca além do teto do plano.
- **Erros.** Toda resposta, até um erro inesperado, leva os cabeçalhos de segurança e nenhum detalhe técnico; um id que
  não cabe no banco responde 404; em produção, `/docs`, `/redoc` e `/openapi.json` não existem.

## 9. Contrato da API (prefixo `/api`)

Sessão no cookie `mira_session` (`__Host-mira_session` em produção). Respostas em JSON; ids de aviso, histórico,
rotina e informação do Cérebro saem como texto; datas em ISO 8601 com fuso (`+00:00`). A empresa vem sempre da
sessão, nunca do corpo do pedido nem do modelo.

**Conta e sessão**

| Método e rota | Corpo | Resposta | Regras |
|---|---|---|---|
| `POST /auth/signup` | `{ name (1–120), email (até 254), password (8–200), company (1–120) }` | 201 + `Me` | 409 e-mail já cadastrado; 422 senha comum; 429 (§8); cria a boas-vindas e "Conta criada"; o painel pede em duas telas e, com link, chama `POST /brain/site` logo depois, sem esperar (§11) |
| `POST /auth/login` | `{ email, password }` | `Me` | 401 "E-mail ou senha incorretos."; 429 (§8) |
| `POST /auth/logout` | — | 204 | encerra esta sessão e limpa o cookie |
| `POST /auth/logout-all` | — | 204 | encerra todas as sessões, inclusive a atual |
| `GET /me` | — | `Me` | 401 sem sessão |
| `GET /session` | — | `{ me: Me \| null }` | sempre 200: `{ "me": null }` sem sessão válida (ou vencida), o mesmo `Me` com ela; é por ela que o painel abre, sem um 401 no console do navegador |
| `POST /account/plan` | `{ plan: "free"\|"pro"\|"studio" }` | `Me` | 403 "A assinatura é feita pelo checkout." sem `canSwitchPlan`; voltar para o Grátis pausa rotinas e desliga conexões do Pro (§5) |
| `GET /account/export` | — | JSON com conta (sem hash de senha), empresa (com o ramo), cérebro, conexões, rotinas, conversas (com mensagens e propostas), carrosséis, histórico, ações da Luvela, lembretes, notas (sem o caminho do arquivo), lacunas e fotos do cérebro (só os dados), uso da IA e das franquias, sinais e registros de acesso desta conta | baixa `luvela-dados.json` (`Cache-Control: no-store`); registra no histórico |
| `POST /account/password` | `{ currentPassword, newPassword (8–200) }` | 204 | 400 senha atual errada; 422 senha comum; 429 (§8); encerra as outras sessões |
| `DELETE /account` | `{ password }` | 204 | 400 senha errada; 429 (§8); apaga tudo da empresa e a conta (§8) e limpa o cookie |

`Me`:
```json
{ "user": { "name": "…", "email": "…" },
  "company": { "name": "…", "site": "", "segment": "restaurante_delivery|beleza|servicos|generico|null", "segmentLabel": "…|null" },
  "plan": "free|pro|studio", "agentMode": "ai|demo", "canSwitchPlan": true,
  "ai": { "deep": "Pensando a fundo", "reply": "Resposta rápida", "fast": "Vigia", "creative": "Criação" },
  "voice": { "enabled": false, "maxSeconds": 60, "provider": "Deepgram|null" } }
```
(rótulos amigáveis; nomes de modelo não aparecem para o cliente).

**Planos e uso**

| Método e rota | Corpo | Resposta | Regras |
|---|---|---|---|
| `GET /plans` | — | `{ currency, annualMonthsFree: 2, founderMonths: 12, subscriptionOpen: false, meters, liveMetrics, plans: [{id, name, monthlyCents, annualCents, limits, usageVsPrevious}] }` | público (sem login); a única fonte de preços. `meters` é `["carousels"]` (a única contagem que a tela mostra). `usageVsPrevious`: 1.75 no Studio (quanto uso a mais que o Pro), `null` no Grátis e no Pro. `limits` traz os trilhos de uso justo (§5), que nunca são mostrados como promessa. O valor que cada plano inclui nunca sai do servidor |
| `GET /usage` | — | `{ plan, period, resetsOn, meters, demo, countedInDemo, meter, items: [{metric, used, limit, remaining, percent, period, state: ok\|warning\|limit\|not_included\|soon, includedIn}] }` | o mês de São Paulo; `meter` é a lua (linha abaixo); os `items` continuam (o Criar lê deles o capricho máximo); `countedInDemo` é `["voice_seconds"]` no modo demonstração com a voz ligada (o áudio vai mesmo para a Deepgram e os segundos contam) e `[]` nos outros casos |
| `GET /usage/meter` | — | `UsageMeter`: `{ plan, period, resetsOn, percent, tiny, state: ok\|warning\|economy\|paused, economyReserve, parts: [{key: chat\|voice\|documents\|site, percent, tiny}], paused, carousels, fillsAround, siteRead: {firstIsFree, inPlan, percent}, demo }` | a lua do mês (§5); precisa de sessão. `percent` é inteiro de 0 a 100, arredondado para baixo; `tiny` = usou algo, mas menos de 1%; `economyReserve` só em `economy`; `parts[].percent` nulo = o plano não inclui; `carousels` só no Studio; `fillsAround` = a data em que enche, no ritmo de agora. **Nunca traz dinheiro**, valor incluído, modelo nem tokens (um teste percorre o objeto). O mesmo objeto vem como `meter` em `GET /me`, `GET /session`, login, cadastro, `POST /account/plan`, `GET /usage` e nas respostas de `POST /threads` e `POST /threads/{id}/messages` (calculado depois do turno: a lua anda sem outra ida ao servidor) |

**Empresa, Cérebro, conexões e rotinas**

| Método e rota | Corpo | Resposta | Regras |
|---|---|---|---|
| `GET /company` | — | `{ segment, segmentLabel, guess: {segment, label, basis: site\|brain\|name, question}\|null, segments: [{id, label, hint}], firstSteps: {segment, segmentLabel, done, total, steps: [{id, title, detail, done, active, action}]} }` | `guess` só enquanto o ramo não foi escolhido ("Pelo seu site, vocês são um restaurante ou delivery. Acertei?"; sem IA, "Pelo nome da empresa…"); a ação de um passo é `{type: "site"}`, `{type: "teach", place, layer, question, label}` ou `{type: "ask", text}` |
| `PUT /company/segment` | `{ segment, source?: "owner"\|"mira" }` | o mesmo de `GET /company` | 422 ramo fora da lista; o mesmo ramo não muda nada nem vai para o Histórico |
| `GET /company/jobs` e `/company/jobs/{id}` | — | `{jobs: [JobStatus]}` e `JobStatus` = `{id, title, state: ready\|missing\|soon, summary, notifyWhenReady, requirements: [{kind, id, label, status: ok\|missing\|soon, statusLabel, detail, href}]}` | 404 "Não conheço esse trabalho."; calculado por código (roteiro + plano + conexões + o que existe) |
| `GET /brain` | — | `{ layers: [{id, title, description, facts[], items: [...], proposals: [...]}] }` | `facts` só com os textos confirmados; `items` traz os mesmos fatos com `id, text, source, createdAt, key, sourceRef, visibility, status`; `proposals`, o que a Luvela só propôs. Origens: `site`, `signup`, `owner` (o dono me contou, no Cérebro ou no chat: `sourceRef` "thread:<id>/message:<id>"), `owner_edit`, `agent` (rotina), `document`, `connector:<id>` |
| `GET /brain/gaps` | — | `{ segment, segmentLabel, playbook: {name, version}, known, total, percent, gaps: [{key, layer, question, label, importance: high\|medium\|low, reason, occurrences}] }` | o que eu ainda não sei, na ordem de perguntar; `percent` é a parte do essencial do roteiro que eu já sei |
| `POST /brain/site` | `{ url }` | `{ layers, note, segment }` | 422 link inválido (não gasta leitura); 429 mês cheio (§5) e limite de 24 h (§8); 502 se a leitura falhar (com IA, nada fica guardado); `segment` é o palpite do ramo (null quando não deu para saber ou o ramo já foi escolhido); a `note` diz quantas informações novas entraram e quantas não couberam no limite da camada (§8) |
| `POST /brain/facts` | `{ layer: "identity"\|"channels"\|"customers"\|"finance", text (1–500), key? }` | 201 + `{ layers, fact }` | o dono ensina; `key` precisa ser um lugar do roteiro do ramo ou uma lacuna guardada, na mesma camada (senão 422 "Não reconheço esse lugar do Cérebro…"); 409 "Eu já sei disso: essa informação já está no Cérebro."; 409 com 50 informações na camada; 422 camada Rotinas, texto vazio ou longo; registra no histórico |
| `PATCH /brain/facts/{id}` | `{ text (1–500) }` | `{ layers, fact }` | o dono corrige: a informação antiga fica no histórico (encerrada) e `fact` é a nova, **com outro id** (o antigo dá 404 dali em diante); o mesmo texto não muda nada; 409 igual a outra informação; 409 "Essa informação vem de uma rotina. Para mudar, use a tela Rotinas."; 404 "Não achei essa informação no Cérebro." (inclusive de outra empresa); 422 id não numérico |
| `DELETE /brain/facts/{id}` | — | `{ layers }` | o dono apaga (com as versões antigas); o texto sai também dos recibos e das notas das conversas; 404 e 409 (Rotinas) como acima; registra no histórico |
| `POST /brain/facts/{id}/confirm` e `/reject` | — | `{ layers }` | "Está certo" / "Não está certo" numa informação que a Luvela só propôs; 409 "Essa informação já não está esperando o seu ok."; 404 de outra empresa |
| `GET /connections` | — | `{ connectors: [{id, name, description, feeds, proOnly, comingSoon, connected, permission, live}] }` | `live` é falso em todas hoje (nenhuma integração de verdade ainda) |
| `PUT /connections/{id}` | `{ connected, permission: "read"\|"suggest"\|"approve"\|"auto" }` | `{ connectors }` | 402 "Essa conexão faz parte do plano Pro."; 404 "Essa conexão ainda não está disponível." (Gmail, Instagram); conectar aprova o pedido "connect" pendente da mesma ferramenta e não escreve nada no Cérebro; o painel desliga mandando a mesma permissão, que fica guardada |
| `GET /automations` | — | `{ automations: [{id, title, description, schedule, channel, active, connectorId, blockedBy}] }` | nada de última ou próxima execução: ainda nada executa as rotinas |
| `PATCH /automations/{id}` | `{ active }` | `{ automations }` | 402 "Rotinas automáticas fazem parte do plano Pro." ao ligar fora do Pro (pausar vale sempre); 404 "Rotina não encontrada." |

**Chat e ações da Luvela**

| Método e rota | Corpo | Resposta | Regras |
|---|---|---|---|
| `GET /threads` | — | `{ threads: [{id, title}] }` | mais recente primeiro |
| `GET /threads/{id}` | — | `{ id, title, messages: [...] }` | 404 "Conversa não encontrada." |
| `POST /threads` | `{ text (1–4.000), via?: "text"\|"voice", context?: {screen, entityType?, entityId?} }` | 201 + conversa | 429 (§8) antes de gravar; 429 mês cheio (§5; a IA que nem trabalhou devolve o pedido); `context`: a tela da lista fechada (`inicio, chat, conversas, criar, rotinas, cerebro, conexoes, planos, privacidade`) e, junto, a coisa aberta nela (422 formato inválido, inclusive id de informação ou de rotina acima de 9223372036854775807; 404 "Não achei o que está aberto na tela. Atualize a página e tente de novo." quando ela é de outra empresa, antes de gastar a franquia); se a IA falhar, a mensagem do dono fica e a resposta da Luvela explica |
| `POST /threads/{id}/messages` | o mesmo | conversa | como acima; 404 |
| `POST /threads/{id}/messages/{mid}/decision` | `{ decision: "accept"\|"dismiss", reason?: not_now\|wrong\|already_doing\|not_needed }` | `{ message, note }` | 409 "Essa proposta já foi decidida." ou "Conecte o X antes de ativar."; 402 rotina fora do Pro; na leitura do site, o link é conferido antes de gastar: 409 "A proposta não tem link." e 422 link que não dá para ler (sem domínio, IP, localhost), sem gastar a leitura do mês nem a do dia, que também voltam se a decisão falhar depois; 429 leitura do site; 502 leitura falhou (a proposta volta a esperar); descartar de novo com o motivo só guarda o motivo |
| `POST /threads/{id}/messages/{mid}/feedback` | `{ value: "useful"\|"not_useful" }` | `{ feedback }` | só nas respostas da Luvela; 404 de outra empresa; o último toque vale |
| `GET /mira/actions?status=&limit=` | — | `{ actions: [Action] }` | mais novas primeiro; 422 estado desconhecido |
| `POST /mira/actions/{id}/decision` | `{ decision, reason? }` | `{ action }` | 404 de outra empresa; 409 já decidida; 402 "Isso faz parte do plano X." |
| `POST /mira/actions/{id}/undo` | — | `{ action }` | 409 quando não dá para desfazer |
| `POST /mira/actions/{id}/correct` | `{ text (1–500) }` | `{ action }` | só em anotações; corrige no Cérebro e o recibo vira "Corrigi no Cérebro: …" |
| `POST /mira/actions/{id}/interest` | — | `{ action }` | "Quero quando ficar pronto" no cartão "o que falta" (um sinal por cartão) |

Mensagem: `{ id, role: "user"|"assistant", text, via, proposal }`; a do dono traz `context`; a da Luvela traz
`actions: [Action]`, `suggestions: string[]` e `feedback`. Proposta: `{ kind: "automation"|"connect"|"brain", title,
steps[], description, schedule, channel, connectorId, url, status: "pending"|"accepted"|"dismissed"|"reading",
readingSince }` (`reading`: o site está sendo lido). `Action`: `{ id, type, level: N0..N3, status:
pending|executing|executed|failed|dismissed|undone, payload, receipt, error, result, canUndo, threadId, messageId,
createdAt, decidedAt, executedAt, undoneAt }`; o cartão "o que falta" traz em `result` os itens `{id: "plan:pro" |
"connector:x" | "feature:x" | "place:key" | "site", label, status: ok|plan|soon|missing, detail, href}`.

**Lembretes, notas e voz**

| Método e rota | Corpo | Resposta | Regras |
|---|---|---|---|
| `GET /reminders?status=open\|done` | — | `{ reminders: [Reminder] }` | abertos na ordem em que eu vou lembrar; feitos (sem repetição), os 50 mais novos; 422 outro estado |
| `POST /reminders/{id}/done` | `{ dueAt? }` | `{ reminder }` | `dueAt`: a vez que a tela mostrou (repetir não muda nada); sem ele, já concluído dá 409 "Esse lembrete já foi concluído."; com repetição, o vencimento anda para a próxima vez |
| `POST /reminders/{id}/snooze` | `{ until }` | `{ reminder }` | sem fuso, hora de São Paulo, guardado no minuto; 422 no passado, longe demais (5 anos) ou antes do vencimento; 409 não está aberto |
| `DELETE /reminders/{id}` | — | 204 | apaga também o aviso |
| `POST /documents` | o arquivo bruto (até 10 MB), cabeçalho opcional `X-File-Name` | 201 + `Document` (200 com `duplicate` ou `replaced`) | o tipo vem dos bytes: XML (NF-e 4.00, NFC-e, NFS-e Nacional; lido por código), PDF (até 10 páginas, sem senha), JPEG, PNG ou WebP; 402 no Grátis; 413; 415 (com uma mensagem própria para HEIC); 422 vazio, PDF com senha, XML inseguro ou "não é uma nota"; 429 franquia ou 60 por hora; 502 IA; 503 "Para ler foto ou PDF eu preciso da IA ligada; o XML eu leio na hora." |
| `GET /documents?month=AAAA-MM` | — | `{ month, label, currentMonth, documents, savedCount, reviewCount, savedTotalCents }` | sem mês, o de agora em São Paulo; 422 mês inválido |
| `GET /documents/export?month=` | — | ZIP `luvela-notas-AAAA-MM.zip` | só as notas guardadas: `notas/<data> <emitente> <tipo> <número>.<ext>`, `notas-AAAA-MM.csv` (UTF-8 com BOM, ";") e `LEIA-ME.txt`; 404 sem nota guardada no mês |
| `GET /documents/{id}` e `/documents/{id}/file` | — | `Document` e o arquivo original | 404 "Não achei essa nota." (inclusive de outra empresa) |
| `PATCH /documents/{id}` | `{ issuerName?, issuerTaxId?, number?, series?, issuedOn?, totalCents?, accessKey?, category?, installments?, checked?, confirm? }` | `Document` | corrigir tira o "Confira" do campo; `checked` é o "Está certo"; `confirm: true` guarda (409 "Confira os campos marcados antes de eu guardar a nota." enquanto houver campo marcado); 422 CNPJ/CPF/chave/data inválidos |
| `DELETE /documents/{id}` | — | 204 | o arquivo sai depois do commit; contas a pagar já criadas ficam |
| `POST /documents/{id}/payables` | `{ decision: "accept"\|"dismiss", reason? }` | `Document` | as parcelas a vencer viram contas a pagar (uma ação aprovada por parcela, às 9h do dia); 409 nota não guardada, sem parcelas ou já decidido |
| `POST /voice/transcriptions?seconds=` | o áudio bruto (`audio/webm`, `audio/mp4`, `audio/ogg`; até 3 MB e 60 s) | `{ text, durationSeconds, language, confident }` | 401; 503 "A voz ainda não está ligada. Por enquanto, é só escrever pra mim."; 413; 415; 422 vazio ou sem fala; 429 (20 por minuto ou os minutos do mês); 502 o transcritor falhou (os segundos voltam); nada fica guardado além dos segundos usados |

`Reminder`: `{ id, kind: reminder|payable, title, note, dueAt, remindAt, repeat, repeatDay, amountCents, payee, status,
snoozedUntil, sourceActionId, createdAt, completedAt }`. `Document`: `{ id, kind: nfe|nfce|nfse|receipt|other,
kindLabel, status: review|saved, accessKey, number, series, issuerName, issuerTaxId, totalCents, issuedOn, category,
description, installments, notes, uncertain: [{field, reason}], readFrom: xml|pdf|photo|file, fileName, sizeBytes,
payables: {status: none|proposed|created|dismissed, items, reminderIds}, createdAt, updatedAt, confirmedAt }`.

**Avisos, histórico, respostas para clientes e carrosséis**

| Método e rota | Corpo | Resposta | Regras |
|---|---|---|---|
| `POST /assist/reply` | `{ customerName (1–80), messages: [{from: "customer"\|"agent"\|"human", text}] }` (1–20 msgs, 1.000 chars cada; a última do cliente) | `{ reply }` | todos os planos; gasta 1 pedido (§5); Haiku primeiro e Sonnet quando ele não tem certeza (§4); usa só a foto pública; nunca promete o que não está no cérebro (diz que confirma com a equipe); diz que é a assistente virtual quando perguntam; 429 (§8); 502 falha ou recusa da IA. A tela Conversas manda até as 20 últimas mensagens; se falhar, responde com as regras locais, sem inventar dados |
| `GET /notices` | — | `{ brief, checkedAt, notices: [{id, kind, severity, title, body, actionLabel, actionHref, createdAt, reminder}] }` | roda a verificação antes de responder; na ordem do resumo (§7); `reminder` é o lembrete do aviso (ou null); nunca 502 |
| `POST /notices/{id}/dismiss` | — | `{ notices: [...] }` | a lista visível depois de dispensar, sem nova verificação; 404 "Aviso não encontrado."; 422 id não numérico; repetir não muda nada; num lembrete repetido, esconde só a vez de agora (o aviso volta na vez seguinte); o painel não mostra o × nos lembretes (§7) |
| `GET /activity?limit=50` | — | `{ items: [{id, actor: "owner"\|"agent"\|"system", action, summary, createdAt}] }` | mais novos primeiro; padrão 50, acima de 200 vira 200, abaixo de 1 é 422 |
| `GET /carousels` | — | `{ carousels: [{id, title, style, slideCount, createdAt}] }` | mais novos primeiro; qualquer plano |
| `POST /carousels` | `{ topic (3–300), goal: "sell"\|"teach"\|"engage", slides: 3..10 (padrão 7), style: "mira"\|"light"\|"night" (padrão "mira"), premium?: boolean }` | 201 + carrossel completo | 402 "Carrosséis fazem parte do plano Studio." (conferido primeiro); 402 capricho fora do Studio; 429 (§5 e §8); 502 |
| `GET /carousels/{id}` | — | `{ id, title, topic, goal, style, caption, slides: [...], createdAt, updatedAt }` | 404 "Carrossel não encontrado." (inclusive de outra empresa) |
| `PATCH /carousels/{id}` | `{ title? (1–200), caption? (até 2.200), style?, slides? (1–10) }` | carrossel completo | qualquer plano; campo ausente ou `null` fica como está; valida o formato das lâminas (os tipos não são rearrumados) |
| `DELETE /carousels/{id}` | — | 204 | qualquer plano; registra no histórico |

Lâmina: `{ kind: cover|content|list|quote|cta, headline (1–120), body (até 400), bullets (até 6, de até 120; vazios
saem), emoji (até 8 caracteres ou null) }`.

Erros: `400` senha atual errada (trocar senha, apagar conta), `401` sem sessão ("Faça login para continuar.", "Sua
sessão expirou. Entre de novo.") ou conta apagada no meio do pedido ("Essa conta foi apagada."), `402` plano
insuficiente ou medida fora do plano, `403` troca de plano sem checkout ou pedido de outro site (§8), `404` não
encontrado (inclusive de outra empresa), `409` conflito, `413` arquivo grande, `415` tipo de arquivo, `422` validação
(e senha comum), `429` limite de uso ou mês cheio (os 429 da lua levam o cabeçalho `X-Usage-State`: `paused` quando o mês encheu, `economy` quando só aquela tarefa está pausada no modo econômico; o `detail` continua sendo a frase), `402` também para ler o site de novo no Grátis ("Ler o site de novo faz parte do plano Pro."), `502` falha da IA/serviço externo, `503` recurso que precisa
de uma chave que o servidor não tem (voz; foto ou PDF de nota sem a IA). Mensagens em pt-BR amigável no campo
`detail`; no 422 de formato, o FastAPI devolve a lista padrão e o painel mostra "Confira os campos e tente de novo.".

## 10. Entrega e operação

- O FastAPI serve o build do front (`web/dist`, ou `WEB_DIST_DIR`; caminho relativo vale a partir da raiz do
  repositório e é lido a cada pedido) quando nenhuma rota atendeu: GET/HEAD devolvem o arquivo ou, nas rotas do app,
  o `index.html`. Sem `index.html`, nada é servido. `/api`, `/webhook`, `/health`, `/docs`, `/redoc` e `/openapi.json`
  continuam com o backend (rota desconhecida da API responde 404 em JSON). Arquivo de `/assets` que já não existe
  responde 404, nunca o HTML no lugar do JavaScript; o mesmo vale para qualquer caminho desconhecido cujo último pedaço
  tem um ponto, como nome de arquivo (`/robots.txt` fora do build, `/sitemap.xml`, `/.env`, `/wp-login.php`): 404 em
  JSON, em GET e HEAD. As rotas do app não têm ponto no último pedaço e continuam recebendo o `index.html`. O build
  traz um `robots.txt` (permite `/`, bloqueia `/api/`), servido como texto.
- O `/` depende do cookie de sessão: sem ele, o site de apresentação (`site.html`, §12); com ele, o app
  (`index.html`). As duas respostas levam `Vary: Cookie`. Quem aceita recebe a cópia comprimida que o build grava ao
  lado de cada arquivo de texto (`.br` antes de `.gz`, com `Vary: Accept-Encoding`).
- Cache: `index.html`, `site.html`, `sw.js` e `manifest.webmanifest` com `no-cache`, para a versão nova chegar logo;
  `/assets/*` (nome com hash) com `public, max-age=31536000, immutable`.
- CSP nas duas páginas (`index.html` e `site.html`, também em `/`): `default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self'
  'unsafe-inline'; font-src 'self' data:; connect-src 'self'; worker-src 'self'; manifest-src 'self'; object-src
  'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'`. Por isso não há script solto na página nem
  fonte ou script de CDN, e uma prévia de PDF num quadro precisaria de `frame-src`.
- `Dockerfile` em estágios: `web` (`node:24-slim` constrói o front), `base` (`python:3.12-slim` com as dependências,
  `alembic/`, `app/`, `scripts/` e o `web/dist`), `test` e, por último, `app`, que é o padrão de `docker build .` — uma
  única unidade para publicar. Roda sem root (usuário `mira`), com o SQLite padrão em `/data/app.db` e os arquivos das
  notas em `/data/files` (`FILES_DIR`). Leva também `scripts/` (o relatório de custo). Ao subir: `alembic upgrade head`
  e depois `uvicorn` com `--proxy-headers` e `--forwarded-allow-ips` vindo de `FORWARDED_ALLOW_IPS` (padrão
  `127.0.0.1`); porta em `PORT` (padrão 8000).
- O estágio `test` roda a suíte no Python da imagem: `docker build --target test -t mira-test .` e `docker run --rm
  mira-test` (o que vem depois do nome da imagem vai para o pytest, por exemplo `docker run --rm mira-test -q
  app/tests/test_storage.py`). Ele leva `evals/`, `scripts/`, `pytest.ini` e `web/src`, com as chaves vazias e um
  banco de guarda. Ainda não foi construído de verdade: falta rodar uma vez numa máquina com o Docker ligado.
- O `.dockerignore` segue as regras do Docker (não as do git; um caminho dentro de pastas precisa de `**/`): ficam de
  fora `.env` e `.env.*` (menos o `.env.example`), todo `*.db` e `*.sqlite*`, `data/` (as notas dos donos), `logs`,
  `.git`, `.venv`, `.claude`, `node_modules`, `web/dist`, os relatórios do e2e e as saídas geradas das avaliações.
- `docker compose up --build` (constrói o estágio `app`): código e painel vêm da imagem (a pasta do projeto não é
  montada, para não esconder o `web/dist`) e o SQLite e os arquivos das notas ficam no volume `mira-data`. Passa `ANTHROPIC_API_KEY`,
  `DEEPGRAM_API_KEY`, `FILES_DIR`, `ALLOW_PLAN_SWITCH_WITHOUT_PAYMENT` e `FORWARDED_ALLOW_IPS`. Para PostgreSQL,
  `DATABASE_URL`.
- Produção (`APP_ENV=production`): cookie `__Host-` e `Secure`, HSTS em toda resposta (só atrás de HTTPS), troca de
  plano sem pagamento desligada e `/docs`, `/redoc` e `/openapi.json` respondendo 404. Ao subir, o log avisa
  ("production check: …") de SQLite em produção (só um aviso na Fase 1; a recusa entra com o Postgres, na Fase 2) e de
  um webhook inseguro. O webhook antigo exige sempre a assinatura `X-Hub-Signature-256` em produção, e o cliente antigo
  do WhatsApp recusa envio real sem assinatura, sem o segredo do app, com o token de verificação padrão ou abaixo da
  Graph API v26.0 (o padrão agora é v26.0).
- Banco (Alembic): `0022_mira_foundation` (plano `studio`, resumo dos avisos em `accounts`, tabelas `carousels`,
  `agent_notices` e `agent_activity`; o downgrade passa contas Studio para Pro), `0023_ids_never_reused` (só no SQLite:
  `workspaces` e `accounts` com AUTOINCREMENT, para um id apagado nunca voltar) e `0024_mira_brain_v2` (o cérebro com
  chave, estado, prova, visibilidade e histórico; `brain_snapshots`, `brain_gaps`, `mira_actions`, `owner_reminders`,
  `ai_usage`, `usage_counters`, `mira_signals`, `documents` e `access_logs`; `workspaces.segment`,
  `agent_messages.via` e `agent_threads.snapshot_id`). A 0024 sobe e desce no SQLite com dados; no PostgreSQL só foi
  conferida pelo SQL gerado. O motor do app liga as chaves estrangeiras do SQLite em cada conexão. Um banco local antigo
  precisa de `alembic upgrade head` antes de subir este código.
- O agendador roda a vigia (`mira-watch`, a cada 30 min), a limpeza dos registros de acesso (`access-logs-purge`, 6
  meses) e a do uso da IA (`ai-usage-purge`, 90 dias), as duas a cada 24 h e logo depois de subir, ao lado dos
  lembretes antigos.
- Sem streaming, uma chamada `deep` ou `creative` pode segurar o pedido por até 10 minutos (o `deep` ainda tenta de
  novo uma vez). Um proxy com espera menor responde 504 enquanto a geração continua.
- Variáveis da Luvela em `.env.example`: `ANTHROPIC_API_KEY`, `AI_MODEL_*`, `AI_EFFORT_*`, `SESSION_TTL_DAYS`,
  `ALLOW_PLAN_SWITCH_WITHOUT_PAYMENT`, `WEB_DIST_DIR`, `FORWARDED_ALLOW_IPS`, `APP_RELEASE`, `STT_PROVIDER`,
  `DEEPGRAM_API_KEY`, `DEEPGRAM_MODEL`, `VOICE_MAX_SECONDS`, `VOICE_MAX_BYTES`, `FILES_DIR`, `DOCUMENT_MAX_BYTES` e
  `DOCUMENT_MAX_PAGES`.
- Dependências: `fastapi 0.141.1`, `starlette 1.6.0`, `anyio 4.14.2`, `certifi 2026.10.18`, `annotated-doc 0.0.5`,
  `defusedxml 0.7.1` (XML das notas) e `PyYAML 6.0.3` (roteiros); em 09/11/2026 nenhuma das de produção tinha falha
  crítica ou alta conhecida, e o `npm audit` não tinha nenhuma crítica ou alta.
- **Roteiros por ramo** (`app/playbooks/<nome>/`, no formato aberto Agent Skills: `SKILL.md`, `places.yaml` e
  `evals/evals.json`): restaurante e delivery, beleza, serviços e autônomos, mais um genérico, versão 0.1.0, conferidos
  por `app/services/business/playbooks.py`. Cada um traz os lugares essenciais do Cérebro (chave, camada, pergunta,
  importância e sinais), os 3 primeiros passos, os trabalhos e o que cada um exige, rotinas para propor, o que medir e os
  cuidados. Mudou um roteiro, sobe a versão e os testes têm de passar. Os lugares que são listas levam `many: true`
  (§4); o leitor recusa uma chave que é lista num roteiro e não em outro. Nesta revisão os roteiros mudaram (listas,
  `SKILL.md` e o bloco do roteiro) sem subir a versão 0.1.0, porque ainda não houve rodada paga para comparar.
- Testes: `pytest` no backend (suíte inteira verde; os testes de PostgreSQL só rodam com uma URL de PostgreSQL) e, no
  front, `npm --prefix web run lint`, `npm --prefix web test` (`vitest` + Testing Library) e `npm --prefix web run
  build`. Os testes nunca chamam a Anthropic, o Deepgram, a Meta nem um provedor de pagamento (trocam
  `ai_router.make_client` e `transcription.make_provider`). O roteiro de demonstração da Fase 1 roda inteiro pela API,
  com o relógio parado, em `app/tests/test_phase1_demo_script.py`.
- Ponta a ponta (`web/e2e`, Playwright com o Chrome instalado, axe e Lighthouse): `npm --prefix web run e2e` (tudo),
  `e2e:a11y` (axe e as checagens de layout em 375, 768 e 1280 px, mais o passeio de Tab), `e2e:flows` (os fluxos em
  modo demonstração; erro no console, aviso do React ou 5xx reprova), `e2e:site` (o site de apresentação, §12),
  `e2e:typecheck` e `lighthouse` (o site, Entrar, Início, Chat e Cérebro, no celular e no computador). A suíte faz o
  build numa pasta temporária, cria um banco novo e sobe o
  backend numa porta própria (`E2E_PORT`, padrão 8150; 8000 e 5173 são recusadas), sem o `.env` e sem o `app.db`;
  como rodar está em `web/README.md` e `web/e2e/README.md`. Metas: nenhuma violação séria ou crítica do axe, nenhuma
  rolagem lateral, todos os fluxos sem erro no console e Lighthouse com acessibilidade e boas práticas a partir de 95.
- Avaliações (`evals/`, F1.9 v0): `python scripts/run_evals.py selftest all` (os avaliadores) e `demo all` (as regras
  do modo demonstração) rodam de graça e sem rede, também nos testes; a rodada paga espera a aprovação do Luiz
  (`evals/README.md`).
- Ainda não existe: integração real com WhatsApp, pagamentos e Google Maps; execução das rotinas; aviso no celular (Web
  Push) e lembrete pelo WhatsApp do dono; contar atendimentos de verdade; segurar o botão para gravar, o tempo do áudio
  no balão depois de recarregar, áudio de clientes e a Luvela falando; receber notas sozinha (DF-e, e-mail), emitir notas e
  mandar o pacote ao contador por e-mail; guardar as notas no S3; a rodada paga das avaliações (a F1.9 v0 está pronta e
  espera a aprovação do Luiz); streaming nas chamadas longas; geração de carrossel em segundo plano (ou cancelar a geração); entrar com Google ou
  Apple e "Esqueci a senha"; a linha de aceite dos Termos (espera o texto aprovado).

## 11. Telas: o que cada uma faz hoje

Criar está no §6, os avisos no §7 e Privacidade no §8. As telas abaixo seguem os padrões de
`docs/MIRA_UI_REFERENCES.md`.

**Cadastro**
- Duas telas no mesmo cartão: "Sua conta · 1 de 2" (nome, e-mail e senha) e "Sua empresa · 2 de 2" (nome da empresa e
  "Link do site ou do Google Maps", opcional, com "Eu leio e já aprendo o que vocês fazem."). Voltar mantém o que foi
  digitado. Antes de enviar, o painel confere o e-mail com a mesma regra do servidor (também em Entrar) e o link (sem
  espaços e com ponto no endereço); os campos têm os limites do servidor (§9; o link, até 500).
- Com link, depois do cadastro o painel pede a leitura do site sem esperar por ela (é a primeira leitura: não conta no uso do mês, §5, mas
  conta no limite de leituras); enquanto ela corre, os "Primeiros passos" do Início dizem "Estou lendo seu site…" ("Guardando o link do
  seu site…" no modo demonstração). Se falhar, com a IA, a boas-vindas continua pedindo o site.

**Início**
- O topo: a pílula de conexões ("1 ferramenta autorizada", "N ferramentas autorizadas": conectar hoje só guarda a
  permissão), "Oi, <nome>! Como posso ajudar?" com o resumo da Luvela como subtítulo (§7), a caixa de
  mensagem (com o microfone, quando a voz está ligada, e o "+": "Pedir para ler meu site", "Enviar nota ou recibo" e
  "Conectar uma ferramenta") e 3 sugestões de pedido, que já abrem o chat.
- **Primeiros passos** (IN3), logo abaixo da caixa, enquanto houver passo a fazer: primeiro o ramo ("Pelo seu site,
  vocês são um restaurante ou delivery. Acertei?" com "Sim, acertou" e "Não, é outro"; sem palpite, a lista dos 4
  ramos), depois os 3 passos do roteiro do ramo, com "1 de 3 feitos" e uma barrinha, um passo ativo de cada vez (os
  seguintes em cinza, os feitos riscados): o link do site ali mesmo no cartão, "Me contar" (abre a pergunta no
  Cérebro) ou "Escrever o pedido" (põe o pedido na caixa, depois do que o dono já escreveu, sem repetir e sem enviar).
  "Agora não" guarda no aparelho, e o cartão some de vez quando tudo foi feito. Rodapé: "Cada passo leva um minuto. O
  que eu aprender, você vê e corrige no Cérebro.". Enquanto ele aparece, saem a pílula do topo, as sugestões e as abas,
  e os avisos de primeiro uso saem da lista (§7): o Início fica com a saudação, a caixa, o cartão, os outros avisos e o
  uso do mês. Se o cartão aparece é decidido de uma vez, por um perfil da empresa só: o app começa a buscá-lo no login
  e espera por ele até 300 ms; enquanto ele não chega, o Início segura os avisos de primeiro uso, que nunca aparecem e
  somem. Aceitar o ramo no chat ("Sim, acertou") atualiza na hora o cartão e o "Tipo de negócio" do Cérebro.
- Os avisos ("A Luvela está de olho", §7). **O cartão "Seu uso este mês" saiu do Início**: o uso do mês agora
  aparece na lua da caixa de mensagem (abaixo) e em "Seu uso deste mês", no topo de Planos.
- **A lua do mês, em toda caixa de mensagem** (Início, Chat, painel da Luvela e Rotinas): o primeiro item do grupo da
  direita, antes do microfone e do enviar. Um botão de 44 px com uma lua de 18 px, que no dia 1º é lua nova e enche
  conforme o uso. Qualquer uso acima de zero já desenha um fio de crescente (a 18 px o fio é o mesmo de pouco acima
  de 0% até uns 13%; o número exato está no nome do botão, na dica e no detalhe). Nunca o ponto de luz do símbolo: é
  medidor, não logo. Nunca urucum nem chama.
  - `ok` (até 79%): cinza, sem nada ao lado. `warning`: tinta noite e "82%" em ocre. `economy`: cheia e "Modo
    econômico". `paused`: cheia e "Volta dia 1º".
  - Em caixa estreita: com menos de 320 px por dentro, "Modo econômico" vira "Econômico"; com menos de 280 px, no
    econômico só a lua aparece; gravando áudio com menos de 304 px, a lua some até a gravação acabar. O nome
    acessível continua inteiro.
  - **Um clique (ou Enter, ou Espaço) abre "Seu uso deste mês"**: um balão de 320 px no computador, uma folha que
    sobe de baixo no celular. Mostra o plano, a lua grande (`role="meter"`) com "23% · do mês usado" (cheio: "100% ·
    mês cheio"; ínfimo: "menos de 1%"), "Renova em 1º de dezembro.", a previsão quando houver ("Se continuar assim,
    enche por volta de 24 de novembro."), "Onde foi o uso" (Pedidos, Áudios, Notas fiscais, Leitura do site; o que o
    plano não inclui diz "No Pro"), no Studio "Contam à parte" (Carrosséis · 7 de 20, Capricho máximo · 2 de 5), no
    econômico "Reserva do modo econômico · 40% usada", e "Ver planos" (no Grátis pausado, "Conhecer o Pro"). Esc e o
    "×" fecham e devolvem o foco à lua.
  - **Com a caixa pausada** (fora da demonstração), o campo dá lugar ao aviso, em texto normal: "Seu mês encheu. Eu
    volto a responder aqui em 1º de dezembro. Seus lembretes e avisos continuam." com "Ver planos" (Studio: "Seus
    lembretes, avisos e carrosséis continuam."; Grátis: "O uso grátis deste mês acabou. Eu volto em 1º de dezembro."
    com "Conhecer o Pro"). O "+" e o microfone somem e o enviar fica desligado. Somem também os atalhos de um toque:
    as sugestões do Início, as ideias de rotina no Início e em Rotinas, o exemplo de lembrete, as respostas rápidas do
    chat e as sugestões do painel da Luvela. Em Primeiros passos, o passo de escrever o pedido diz "Este pedido fica
    para 1º de dezembro: o mês encheu." (Grátis: "…o uso grátis deste mês acabou.").
  - O leitor de tela ouve uma vez por limiar por mês: "Já usamos 82% do mês. Renova em 1º de dezembro.", "O mês
    encheu. Sigo no modo econômico até 1º de dezembro." e "O mês encheu. Volto a responder aqui em 1º de dezembro."
  - Se o `meter` vier malformado, a lua não aparece e o app segue. No modo demonstração o detalhe diz "No modo
    demonstração, nada conta no seu mês." (com a voz ligada, "…só os áudios contam no seu mês.").
- Embaixo, as abas Conversas, Rotinas e Conexões com até 3 itens cada (conversas de verdade, nunca as de exemplo, as
  rotinas ligadas primeiro, as ferramentas conectadas primeiro, com "Autorizado" ou "Não conectado") e "Ver tudo". A aba Conversas vazia diz "As conversas
  com seus clientes aparecem aqui quando o WhatsApp estiver conectado de verdade." e aponta o exemplo da tela Conversas,
  com "Conectar o WhatsApp"; a aba Rotinas vazia traz 2 ideias prontas, com o mesmo toque da tela Rotinas.

**Chat e propostas**
- O robô é o avatar da Luvela e o "pensando" (§2). Cada resposta da Luvela termina com "útil / não ajudou" (44 px,
  `aria-pressed`); a última resposta pode ter até 3 respostas rápidas.
- **As ações da Luvela** (§4) aparecem na resposta: o recibo de uma linha ("Lembrete marcado: pagar o freelancer · sex.,
  13 nov, 9h", "Anotei no Cérebro: Sábado, 9h às 13h") com "Desfazer" e, nas anotações, "Corrigir" (no lugar); o cartão
  de aprovação (N2) com uma linha do que está em jogo e as pílulas de 44 px; o cartão "o que falta" ("Plano Pro pronto
  · Pagamentos: em breve · WhatsApp: em breve") com "Quero quando ficar pronto", que responde "Anotei que você quer
  isso. A equipe da Luvela usa esses pedidos para decidir o que vem primeiro."; e "Abrir <tela>" como botão. Uma
  anotação feita pelo chat busca o Cérebro de novo; um lembrete marcado ou desfeito pelo chat atualiza "Seus
  lembretes" na hora.
- Acima dos botões de uma proposta, uma linha do que está em jogo: "Eu guardo em Rotinas, e você pausa quando
  quiser." (rotina), "Eu só leio o site, não mudo nada nele." ("Por enquanto eu só guardo o link. Nada muda no seu
  site." no modo demonstração) ou "Você muda a permissão ou desconecta quando quiser." (conexão). Rotina no Grátis não
  tem a linha: o botão já diz "Ativar no plano Pro".
- Botões de 44 px; abaixo de 640 px, duas pílulas iguais lado a lado (ou uma por linha, quando o rótulo não cabe).
- Decidida, a proposta vira um recibo de uma linha, e os passos e botões se recolhem (na hora, com movimento
  reduzido): "Rotina salva · Todo dia 5, às 9h · WhatsApp" com "Ver em Rotinas", "Site adicionado ao Cérebro ·
  dominio.com.br" (ou a nota do servidor) com "Ver no Cérebro", "Permissão guardada" com "Ver em Conexões". Descartada,
  fica só o título apagado e "Descartado", e logo abaixo um motivo opcional de um toque ("Está errado", "Já faço isso",
  "Não preciso"). Enquanto o site está sendo lido, a proposta mostra "Lendo seu site…" (mesmo depois de recarregar) e a
  conversa é buscada de novo até a leitura acabar.
- A decisão a caminho do servidor fica guardada por mensagem enquanto o app está aberto: sair do chat e voltar
  continua mostrando a Luvela trabalhando, sem os botões de novo.
- O rascunho da caixa é de uma conversa só: trocar de conversa limpa a caixa, e a conversa que acabou de nascer
  continua com o que foi escrito. Depois de escolher o motivo de um descarte ou tocar "Quero quando ficar pronto", o
  foco vai para a linha de agradecimento. No "+", Esc devolve o foco para "Adicionar", "Pedir para ler meu site" põe
  "Leia meu site: " numa linha nova (uma vez só) e "Conectar uma ferramenta" fecha o menu antes de abrir Conexões. Com
  movimento reduzido, a conversa rola sem suavidade.
- Pedido de conexão: "Conectar <nome>" abre a folha de Conexões ali mesmo; salvar dá o pedido como feito, o cartão vira
  o recibo "Permissão guardada · Ver em Conexões" com o foco nele, e o endereço não muda. Ferramenta do Pro no Grátis:
  "Ativar no plano Pro"; ferramenta que ainda não existe: "Ainda não dá para conectar X: chega em breve.".
- **Voz:** com a voz ligada, a caixa tem o microfone (44 px, "Gravar áudio"). Na primeira vez, a Luvela explica antes de
  o navegador pedir o microfone ("Usar o microfone" / "Agora não"). Tocar vira a barra com Cancelar, o tempo e
  "Enviar"; aos 10 s do fim, "Faltam N s"; no limite (1 min), para sozinho. O microfone desliga no fim, e sair da tela
  cancela. A transcrição segura sai direto, marcada "por voz · Corrigir" no balão do dono ("Corrigir" põe o texto na
  caixa da mesma conversa); a duvidosa, ou a que chega com a Luvela ainda respondendo, volta para a caixa com "Confira o
  que eu entendi". Um toque de menos de 0,5 s não envia. O pedido por voz que sai do Início ou de Rotinas também chega
  marcado. Erros do navegador saem na voz da Luvela, sem culpar o dono.

**A Luvela flutuante** (§3): as sugestões do painel por tela, em poucas palavras e só com o que é verdade (em Conversas,
"Como você responde meus clientes?" e "O que falta para você atender no WhatsApp?", porque o servidor não vê as
conversas de exemplo, que ficam no aparelho).

**Conexões**
- Dois grupos: "Conectadas" e "Para conectar" (as que dá para conectar, depois as do Pro e, por último, as "Em breve",
  em cartões curtos). Sem nenhuma conectada: "Ainda não estou ligada a nenhuma ferramenta.", com "Comece pelo seu site,
  logo abaixo." quando o site é o primeiro cartão. Só o primeiro cartão de "Para conectar" tem o botão escuro.
- Conectada, o cartão leva o selo "Autorizado" (não "Conectado": a ligação de verdade ainda não existe), mostra
  "Permissão: X" e uma ação só, "Ajustar", que abre "<nome> · Permissões". "Desconectar"
  fica no fim dessa folha, em vermelho, e pede confirmação ("Desconectar <nome>?": "Eu deixo de contar com essa
  ferramenta. Você pode conectar de novo quando quiser, e a mudança fica no Histórico."); se falhar, o erro fica na
  confirmação.
- Cada mudança deixa uma linha no cartão, e o foco vai para ela: "Pronto! Guardei a permissão “X” para <nome>.",
  "Pronto! Salvei a permissão “X”." ou "Pronto! Desconectei. Quando quiser, é só conectar de novo.". A folha só mostra erro
  quando o servidor não salvou.
- A folha diz o que conectar faz hoje: só guarda a permissão (no site, "me passe o link no Cérebro"; nas outras, "A
  ligação de verdade com <nome> vem depois."). As linhas "Alimenta" terminam em "…, quando a ligação de verdade
  chegar". Pagamentos: "Em breve, a Luvela vai cobrar seus clientes por Pix e boleto, com a sua conta Asaas, Mercado
  Pago ou Efí."; Google Maps: "Em breve, a Luvela vai ler endereço, horários e avaliações do seu Perfil da Empresa.".
- No Grátis, uma linha só para o que é do Pro ("No Pro, você também conecta WhatsApp Business e Pagamentos.") com
  "Conhecer o Pro" (/planos?plano=pro); some no Pro e no Studio.

**Conversas**
- Um estado por conversa: "Precisa de você" (o único em âmbar: a conversa está com o dono e o cliente espera), "Luvela
  respondendo…", "Luvela cuidando", "Você respondeu" ou "Com você", e o assunto em cinza. Dois filtros: "Todas" e
  "Precisam de você" (com o número); vazio, "Ninguém está esperando por você agora.".
- Um controle só, no cabeçalho: "A Luvela está respondendo" com "Assumir", ou "Você está respondendo" com "Devolver para
  a Luvela". A caixa de mensagem só aparece quando é você. Cada troca deixa uma linha só para o dono ("Você assumiu a
  conversa · 14:02", "A Luvela voltou a responder · 14:10"), guardada fora das mensagens: nunca vai ao servidor, à prévia
  da lista nem ao Início.
- Ao abrir a tela, a Luvela responde uma vez o cliente que já esperava numa conversa que está com ela.
- Com o dono no controle: "Sugestão da Luvela" com "Usar" (põe o texto na caixa, sem enviar) e "Outra" (só com a IA; a
  nova passa a ser a que a Luvela envia se a conversa voltar para ela). Se o cliente perguntar se fala com uma pessoa, a
  sugestão diz que é a assistente virtual e oferece alguém da equipe (também nas regras locais, sem o servidor, que
  entendem as mesmas perguntas do servidor, como "com quem eu falo?" e "quem é você?"). As regras locais não procuram
  preço no Cérebro, então perguntado o valor elas dizem "Vou confirmar o valor com a equipe e já te falo 🙂", nunca uma
  promessa de passar valores.
- Na lista, a prévia da última mensagem e o assunto ocupam uma linha e cortam com reticências de propósito
  (`data-truncate="preview"`, que a checagem de layout do e2e aceita); a conversa aberta mostra tudo.
- No celular, um cabeçalho só (voltar, nome, "Exemplo", telefone e o controle), sem moldura de aparelho e sem a barra
  do app em cima; no computador, a moldura fica como vitrine. O simulador "Testar: simular mensagem do cliente" só
  aparece nas conversas de exemplo.

**Rotinas**
- **Seus lembretes** (depois das rotinas): "Na hora marcada, eu te aviso no Início. Ainda não mando aviso no celular.". Cada
  linha tem uma linha de estado (Atrasado / Chegou a hora / Adiado / o dia e a hora, mais a repetição, o valor e o
  favorecido) e "Feito". Tocar abre a folha com os detalhes, "Adiar" (só depois do vencimento) e "Apagar" com uma
  confirmação em vermelho ali mesmo; um recibo fica no lugar de cada ação e recebe o foco. Vazio: um exemplo tocável
  que abre o chat. `/rotinas#lembretes` rola até a seção.
- Uma linha de estado por rotina: "Parada: o <conexão> não está conectado" com "Conectar" (ou "…ainda não está
  disponível", sem link); senão, a agenda e o canal. Nunca última ou próxima execução; a chave é o único controle. A
  linha segue a lista de conexões do app (muda na hora ao desconectar) e, sem ela, o `blockedBy` do servidor.
- Vazio: até 3 ideias para tocar ("Cobrar quem atrasou · Todo dia 5", "Lembrar o cliente do horário · 1 dia antes",
  "Chamar quem sumiu · Toda segunda"), primeiro as do canal já conectado, com "Toque numa ideia: eu monto a rotina no
  chat e só guardo depois do seu ok.". O toque abre um chat novo com o pedido inteiro. A lista fica em
  `web/src/lib/suggestions.ts`, para o Início usar a mesma.

**Cérebro**
- No topo, a % é a parte do essencial do roteiro do ramo que eu já sei ("do essencial"), e "Tipo de negócio: X ·
  Mudar" abre a lista dos 4 ramos (a escolha atual marcada com `aria-pressed`). Uma linha só diz o que falta agora
  ("Ainda não sei seus horários.") com "Me contar": a resposta preenche aquele lugar e o leitor de tela ouve "Aprendi!
  Anotei no Cérebro.". `/cerebro?contar=<lugar>` abre essa pergunta direto (dos Primeiros passos e do cartão "o que
  falta").
- Cada informação é um botão de 44 px que abre uma folha: o texto, de onde eu aprendi e quando ("Do seu site · 3 nov";
  também "Do seu cadastro", "Você me contou no chat · Ver a conversa", "Você me contou", "Você corrigiu", "Do Google
  Maps", "De uma nota fiscal", "Eu deduzi", "Você confirmou…", "Da conexão X" e "De uma rotina que você aprovou"),
  "Corrigir" (no lugar, com contador; depois, "Pronto, corrigi. A versão antiga fica no histórico.") e "Apagar" (uma
  confirmação, em vermelho; o foco vai para o "Ensinar" da camada). As de Rotinas só levam a "Ver em Rotinas". O que a
  Luvela só propôs aparece tracejado, com "Está certo" e "Não está certo".
- "Ensinar" no fim de Identidade, Canais, Clientes e Financeiro: a pergunta como rótulo ("O que eu devo saber sobre
  seus clientes?"; em Financeiro, "O que eu devo saber sobre preços e pagamentos?"), um campo com contador de 500 e
  "Guardar"; depois, "Aprendi! Pode me contar mais, se quiser." e o campo continua aberto. Em Clientes: "Fica só entre
  nós: não uso isso nas respostas para clientes nem nos carrosséis.". Ensinar e apagar buscam os avisos de novo (o
  "Ainda sei pouco" depende da contagem).
- As camadas: Identidade ("O que a empresa faz, serviços, horários, endereço e jeito de falar."), Canais, Clientes,
  Financeiro ("Preços, planos e formas de pagamento.") e Rotinas.
- **Notas de <mês>**, dentro de Financeiro: as notas do mês (setas para o mês anterior e o próximo), cada uma com o
  valor e "Para conferir" quando falta o ok; "Baixar para o contador" (um ZIP com os arquivos e uma planilha, só das
  notas conferidas e guardadas) e "Enviar nota ou recibo". No Grátis: "Ler notas fiscais faz parte do plano Pro." com
  "Conhecer o Pro".

**Notas fiscais** (a folha, em qualquer tela)
- "Enviar nota ou recibo" (no "+" da caixa ou no Cérebro) abre o seletor de arquivos do aparelho; a foto é reduzida a
  1600 px antes de ir. "Lendo sua nota…" mostra os pontos e, depois de 8 s, o tempo, com "Pode fechar: eu continuo
  lendo. Depois ela fica em Cérebro › Financeiro para você conferir.".
- O cartão de conferência: "NF-e · Li o XML" (ou a foto, o PDF), emitente, CNPJ ou CPF, número e série, data, valor,
  parcelas, chave e categoria. Um campo que não conferiu tem "Confira" em âmbar, com o motivo, e "Está certo" /
  "Corrigir"; os outros, um lápis "Corrigir". "Guardar para o contador" só com nada marcado, mais "Não guardar" (nota
  nova) ou "Conferir depois".
- Guardada: "Guardada para o contador · Ver no Cérebro" e, com parcelas a vencer, "Quer que eu te lembre das N
  parcelas?" ("Eu aviso no Início no dia de cada uma, às 9h. Pagar continua com você.") com "Lembrar das parcelas" e
  "Agora não". No Grátis, a folha explica que ler notas é do Pro; sem a IA, foto e PDF dizem que precisam dela e o XML
  é lido na hora.

**Planos**
- No topo, **"Seu uso deste mês"** (`id="uso"`), o lugar do antigo cartão do Início: "Renova em 1º de dezembro.", uma
  barra grande "Uso do mês" (`role="meter"`, em ocre a partir de 80%) com a linha de estado, uma barra fina por parte
  (Pedidos, Áudios, Notas fiscais, Leitura do site; "No Pro" quando o plano não inclui) e, no Studio, "Carrosséis · 7
  de 20" e "Capricho máximo · 2 de 5".
- Os cartões leem `GET /api/plans`: o preço do mês, a linha do anual ("ou R$ 970 por ano (2 meses grátis)") e a linha
  do uso no lugar da contagem de pedidos: Grátis, "Conversa comigo por texto e áudio, com um uso por mês para me
  conhecer"; Pro, "Bem mais uso por mês que no Grátis, com uma IA mais capaz nas conversas"; Studio, "Quase o dobro
  do uso do Pro". O WhatsApp é só "Em breve: WhatsApp Business", sem número. No Studio, "20 carrosséis" e "Capricho
  máximo: a IA mais capaz em até 5 deles".
- As notas sob os cartões: o preço de fundador como texto do futuro, e quatro sobre o uso: "O uso do mês é o que você
  me pede: mensagens por texto ou áudio, sugestões de resposta, notas fiscais e leituras do site. Pedidos simples usam
  pouco; áudios, notas e leituras do site usam mais." · "Você acompanha na lua, ao lado da caixa de mensagem: ela
  enche conforme o uso e renova no dia 1º." · "Quando o mês enche, no Pro e no Studio eu sigo no modo econômico, com
  respostas mais simples, até o dia 1º; no Grátis, eu paro até lá." · "Os carrosséis do Studio contam à parte: 20 por
  mês, até 5 no capricho máximo." As notas antigas sobre "pedido" e "atendimento" saíram.
- "Assinatura pelo app em breve" e a troca de plano do ambiente de teste continuam; há "Carregando" e "Tentar de
  novo".
- **No Cérebro**, embaixo do botão de ler o site: na primeira leitura, "A primeira leitura do site não conta no seu
  uso do mês."; nas seguintes (Pro e Studio), "Ler o site de novo usa cerca de 5% do seu mês."; no modo econômico,
  "Ler o site de novo volta em 1º de dezembro."; no Grátis depois da primeira, "Ler o site de novo faz parte do Pro."
  com "Conhecer o Pro".

## 12. Site de apresentação (`/`, para quem ainda não entrou)

A porta de entrada do produto: uma página só, limpa e direta, em que o produto é o objeto principal da tela. Desde
13/11/2026 ela está na **versão 2**, "Sua empresa em órbita. A Luvela no centro.". A especificação completa (o texto,
o movimento, as medidas, o que ficou em aberto) está em `docs/MIRA_SITE.md`; as referências de design, em
`docs/MIRA_UI_REFERENCES.md`.

**Dois builds do mesmo código.** O **build do app** é a página em `/` para quem não tem sessão, com "Entrar" e "Criar
conta grátis". A **vitrine** (`npm --prefix web run build:vitrine`) é uma pasta estática para
`https://luvela.com.br`, sem cadastro, sem guardar nada, sem cookie e sem nenhum pedido de rede além dos próprios
arquivos; nela o botão principal é o estado "Abre em breve". Como publicar a pasta: `docs/PUBLICAR_VITRINE.md`.
Ainda não publicada.

**O nome.** O site não digita o nome do produto: tudo sai de `BRAND.name` em `web/src/site/brand.ts` ("Luvela"). O
app e o site trocaram de nome juntos.

**O que a página mostra, de cima para baixo:**
- **Navegação** em pílulas (Em ação, O que ela faz, Planos, Perguntas; no build do app, "Entrar" e "Criar conta
  grátis").
- **Herói**, na noite: o título, uma frase ("A IA que gerencia o dia a dia: atende seus clientes, organiza a agenda,
  cobra e avisa. Você só confirma."), um botão e uma composição: a Luvela como um planeta em forma de lua que segura
  uma luz, com duas órbitas de pontos e cinco cartões do dia a dia girando em volta. A animação toca uma vez (um céu
  de 0s e 1s vira o planeta, em cerca de 3,4 s) e para sozinha. Há "ver de novo", não há "pausar".
- **A Luvela em ação:** dois celulares (o de um cliente e o do dono, com o app). O visitante escolhe uma de cinco
  situações (cliente pede horário, cobrança no Pix, chegou uma nota fiscal, lembrete do dia, cliente sumiu); a
  conversa toca até a Luvela pedir o ok e espera; o visitante toca em "Marcar" ou "Enviar" e o resto acontece. É um
  roteiro na própria página: sem rede e sem IA.
- **Na órbita da sua empresa** (onze nomes do que ela acompanha), **Tudo o que ela faz** (seis tarefas, cada uma com
  o objeto de verdade: balões, a agenda, a cobrança no Pix, a nota fiscal que vira com um toque, o aviso, o perfil),
  **O Cérebro** (os fatos se resolvem de 0s e 1s e a lua enche; "Me contar" acrescenta um), **Confiança** ("É uma IA.
  Pede o seu ok. Deixa recibo. Seus dados são seus."), **Planos** (Grátis R$ 0, Pro R$ 97, Studio R$ 197, lidos do
  servidor, com o uso do mês em palavras e nenhuma contagem), **Perguntas** e **Começar** (um envelope que abre com a
  rolagem; dele sai o rosto da Luvela dizendo "Oi! Eu sou a Luvela, uma IA."; no build do app, a caixa "Por onde
  começamos?").
- **Rodapé** com o nome gigante feito de pontos.

**Regras que valem para a página inteira:** tudo no presente, sem etiqueta "em breve", "exemplo" ou "simulação" em
função ou cena (o estado do lançamento é dito uma vez, pelo botão "Abre em breve" da vitrine); nada de clientes,
depoimentos, logos ou números inventados (as empresas e pessoas das cenas são fictícias e moram num arquivo só); a
Luvela diz que é uma IA na primeira mensagem de toda cena e nunca finge ser gente; ela pede o ok antes do que é
sensível; marcas de terceiros aparecem só como nome escrito; uma luz quente por tela; o movimento toca uma vez e
depois só o visitante mexe nas coisas; versão parada para quem pede menos movimento e para quem não roda JavaScript.
**Atenção:** o site fala no presente de coisas que o app ainda não faz (atender no WhatsApp, cobrar no Pix, Google e
Instagram; §5 e §11 dizem o que funciona hoje). Foi uma decisão do Luiz para a versão 2, com a vitrine dizendo "Abre
em breve".

**Do site para o app (só no build do app).** O que a pessoa escreve em "Por onde começamos?" não vai para a IA nem
para o servidor antes do cadastro: fica só no navegador (`sessionStorage`, até 1000 caracteres, nunca na URL). Depois
de criar a conta ou entrar, o app começa uma conversa com esse texto, uma vez só, e apaga. A tela de cadastro mostra
"Seu pedido: “…” — começamos por ele.".

**Como o app mudou por causa do site.** `/entrar` e `/criar-conta` são as telas de entrar e de cadastro (os botões do
site vão para lá); sair, sair de todos os aparelhos e apagar a conta voltam para `/` com a página inteira (o servidor
entrega o site); o app instalado abre em `/inicio` (§3). O robô do site é o mesmo do app (`RobotFace`); no site ele
aparece uma vez, no cartão de "Começar".

**Técnica, em uma linha cada:** HTML pronto no build (React no servidor) e quase nada de JavaScript no começo (cerca de
3 KB); React só em "A Luvela em ação", quando chega à tela; partículas em WebGL ou Canvas 2D só durante a história do
herói; o servidor escolhe site ou app pelo cookie (§10); metas de Lighthouse no celular 90+ em desempenho e 100 em
acessibilidade, boas práticas e SEO. O que foi medido e o que falta (só o Chrome foi testado; o Lighthouse não foi
rodado de novo depois dos ajustes de 13/11): `docs/MIRA_SITE.md` §13 e §15. Como
construir, servir e conferir: `web/README.md`, seções "Site de apresentação" e "A vitrine".
