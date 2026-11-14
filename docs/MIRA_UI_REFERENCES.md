# Mira — referências de interface

> O produto agora se chama Luvela; Mira ficou só nos nomes internos (tabelas, cookies, arquivos). Este documento fica como foi escrito: onde o texto diz "a Mira", leia "a Luvela". A identidade agora é a da Luvela (`brand/`): onde este guia fala em aurora, em azul e verde ou em "cores da Mira", vale a marca nova, e o azul e o verde ficam só na interface (links, foco, sucesso).

> Pesquisa no Mobbin de 2026-11-08 para a rodada de refinamento das telas. Segue o `docs/MIRA_PRODUCT.md`; quando uma mudança mexe em algo descrito lá, o guia avisa.

## 1. Para que serve este guia

O Mobbin é uma biblioteca de telas de apps reais. Em 2026-11-08 escolhemos ali as referências de cada tela da Mira e tiramos delas padrões, que adaptamos à identidade da Mira, sem nunca copiar marca ou texto. Com pouco tempo, leia a seção 4; as seções de tela trazem o detalhe para quem vai implementar.

## 2. O que aprendemos em todas as telas

Só entram aqui padrões que apareceram em mais de uma tela e em 2 ou mais produtos.

1. **Uma ação forte por tela.** Um botão escuro principal; o resto fica discreto (contorno ou link). Numa lista, a cor forte vai só para o item urgente.
   Onde vimos: Início (QuickBooks, Wix, Jobber, Asana) · Chat (ChatGPT, Me+, Descript) · Planos (ElevenLabs, ChatGPT, Superhuman Mail, Fabric; descer de plano é discreto em Chatbase, Jasper e Peec AI).
2. **O primeiro uso é uma lista curta de passos.** Mostra o progresso ("1 de 3"), deixa um passo ativo por vez, risca o que foi feito e some quando termina.
   Onde vimos: Início (Perplexity, Dropbox Dash, monday.com, Shopify, Wix, Square) · Cadastro (ManyChat, HoneyBook, Jobber).
3. **Pedir onde a pessoa já está.** Conectar ou completar algo aparece junto da caixa de mensagem, dentro da conversa ou numa folha sobre a tela, e sempre pode ficar para depois.
   Onde vimos: Início (Notion, Midday, Perplexity) · Chat (ChatGPT, Grok Bot, Unify) · Cadastro (Emergent, Manus, Dropbox Dash).
4. **Explicar antes de agir, numa frase verdadeira.** Na hora do pedido: o que vai ser lido ou feito, o que dá para desfazer e que a pessoa continua no controle.
   Onde vimos: Chat (Fidelity, ChatGPT, Unify) · Cadastro (Jobber, Microsoft Copilot, Dropbox Dash, ManyChat, Claude, Ferndesk) · Conexões (Microsoft Copilot, Motion, How We Feel).
5. **Depois de agir, um recibo curto.** Diz o que foi feito, repete o detalhe principal (horário, conta) e leva até o resultado.
   Onde vimos: Chat (Manus, Bevel, ClickUp, Zapier, Fidelity) · Conexões (Rox, Bevel).
6. **Um estado por item, em palavras.** Uma linha diz o que importa agora: precisa de você, próxima execução, último resultado, conta ligada.
   Onde vimos: Conversas (Ro, Bolt Food, Plain, Quo) · Rotinas (Unify, Emergent, Manus, Grok, Mintlify) · Conexões (Rox, Apollo, Fabric, Mesh).
7. **Listas curtas e vazios honestos.** De 1 a 3 itens com "ver tudo". O espaço vazio diz o que vai aparecer ali, sem dados de exemplo. "Tudo em dia" avisa que a IA segue olhando.
   Onde vimos: Início (Notion, Lovi, monday.com, Asana, Jobber, QuickBooks, Wix) · Cadastro (Emergent, Jobber).
8. **Sugestões para tocar, não para redigitar.** Ideias prontas começam o trabalho com um toque.
   Onde vimos: Início (ChatGPT, Lovi, Dropbox Dash) · Rotinas (Unify, Grok, Google Gemini, Contractbook) · Criar (Linktree, Grab, Assembly, GoDaddy).
9. **A IA ajuda no lugar do trabalho, e a pessoa decide.** A sugestão fica junto do campo, com verbos claros; quem envia é a pessoa; uma linha curta pede revisão.
   Onde vimos: Conversas (Intercom, Quo, GoDaddy, Bolt) · Criar (Instagram, Buffer, Grab, Later, Eventbrite, Semrush).
10. **Apagar e desligar ficam num segundo nível.** Vêm por último, em vermelho, com a consequência em uma linha e a confirmação num passo só.
    Onde vimos: Conexões (Fabric, Claude, Mesh) · Privacidade (Pi, Grok, Microsoft Copilot, Hume AI, Sora, Vestiaire Collective, Grok Bot).
11. **Barreira de plano explicada uma vez, com um botão.** Diz por que apareceu, junta o que está bloqueado ou mostra um exemplo real do que o plano faz.
    Onde vimos: Conexões (Qatalog, Mural) · Planos (Visual Electric, Rox, Grok Bot) · Criar (Google AI Studio, Midjourney, Canva, CapCut Pro, VSCO, Cursor, Obvious, Plain).
12. **De onde veio e quando.** O que a IA sabe e o que está conectado mostram a origem e a data, ou a conta ligada.
    Onde vimos: Cérebro (Perplexity, Oura, Plain, Chatbase, Klaviyo) · Conexões (Rox, Apollo, Fabric, Mesh).
13. **No celular, folhas e tela cheia.** Detalhes, conexões e confirmações abrem numa folha sobre a tela, sem trocar de página; a conversa ocupa a tela toda sob um cabeçalho só. A Mira já tem a folha (`web/src/components/Sheet.tsx`).
    Onde vimos: Chat (Grok Bot) · Rotinas (Perplexity) · Criar (Unfold) · Privacidade (Vestiaire Collective) · Conversas (Bolt, Airalo).

## 3. Tela por tela

Cada tela traz o trabalho dela, como está hoje, as referências (com link para o Mobbin), os padrões (com os produtos), até 5 mudanças e o que evitar. Cada mudança tem um código (por exemplo, IN3), usado na seção 4. Esforço: S pequeno, M médio, L grande.

### 3.1 Cadastro e primeiro uso

Arquivos: `web/src/pages/Auth.tsx` e a primeira visita ao Início (`web/src/pages/Home.tsx`, onde `web/src/components/NoticeFeed.tsx` mostra o aviso de boas-vindas).

#### O trabalho da tela

Levar o dono de curioso a dentro da conta em menos de um minuto, no celular, digitando pouco e sem dúvida sobre o que acontece com os dados. Depois, levá-lo a UM primeiro passo que coloca a Mira para aprender a empresa (link do site ou do Google Maps), para que a primeira coisa que ele veja seja a Mira trabalhando por ele. E deixar claro desde o começo que a Mira só age depois que o dono aprova.

#### Como a Mira está hoje

- Um cartão branco sobre a aurora: logo, "Oi! Eu sou a Mira.", uma frase de apresentação e a troca "Criar conta / Entrar".
- O cadastro pede 4 campos de uma vez: Seu nome, Nome da empresa, E-mail e Senha, com a dica fixa "Mínimo de 8 caracteres". O servidor exige nome e empresa (`SignupIn`); a empresa dá nome ao espaço e vira o fato "Nome: ...".
- "Criar conta grátis" fica desligado até o formulário estar válido, e não diz por quê.
- "Sem cartão de crédito no plano grátis." aparece em letra pequena cinza-clara (cerca de 2,6:1 sobre o branco), abaixo do contraste AA pedido no MIRA_PRODUCT §2.
- Não há botão de mostrar a senha, link de Termos ou Privacidade, entrada com Google, nem "esqueci a senha" em parte alguma de `web/src`.
- Depois do cadastro, o dono cai no mesmo Início de quem já usa: pílula "Conecte sua empresa", saudação, caixa de mensagem, 4 sugestões, avisos e as abas Conversas, Rotinas e Conexões com "Ver tudo".
- O aviso de boas-vindas repete o título do cadastro ("Oi! Eu sou a Mira"), e o botão dele leva para o Cérebro.
- A aba Conversas do Início mostra conversas de demonstração (`web/src/lib/seed.ts`) mesmo sem WhatsApp conectado.
- Já existe e ajuda: o store tem `readSite(url)`, e o Cérebro já aceita link de site ou do Google Maps.

#### Referências

- **Sana** (web): cadastro com Google ou só o e-mail, e código por e-mail; aceite de Termos e Privacidade sob o formulário; depois, um passo curto ao lado de uma prévia em que o futuro assistente explica o que pode acessar. [Ver no Mobbin](https://mobbin.com/flows/25b7b891-4e05-48de-8f71-5ef8fdc6b737?tab=screens&utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Claude** (iOS): Google, Apple ou um campo de e-mail com código, e opção de trocar o endereço; o assistente cumprimenta em primeira pessoa e pede só o nome; a primeira conversa tem só saudação e caixa de mensagem. O iOS faz as vezes do celular. [Ver no Mobbin](https://mobbin.com/flows/b2b69e75-9b22-4e3e-8373-0efbffe8fedf?tab=screens&utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Microsoft Copilot** (iOS): boas-vindas em primeira pessoa sobre um degradê azul-claro e verde, com links de Privacidade e Termos; o passo de dados explica por que pede e que os dados são criptografados; uma pergunta por tela; termina com saudação pelo nome e três sugestões. [Ver no Mobbin](https://mobbin.com/flows/b83a3666-782d-4077-a2ad-8fee91eae1cd?tab=screens&utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Emergent** (web): o agente se apresenta com calor e faz uma pergunta só; um aviso dispensável na caixa de mensagem oferece conversar pelo WhatsApp; a aba de tarefas vazia explica o que vai aparecer e dá exemplos de pedidos. [Ver no Mobbin](https://mobbin.com/flows/5066c4bd-eac8-49fb-a558-abf6163c87e1?tab=screens&utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **HoneyBook** (web): CRM de pequena empresa. Cadastro com "1 de 2", nota de sem cartão e senha com olho e regras que ganham check; o passo 2 pede dados da empresa, com um campo de site opcional que explica por que ajuda; termina numa lista de 7 tarefas (longa demais). [Ver no Mobbin](https://mobbin.com/flows/218c72bd-19b5-405f-875a-56e29a20ed04?tab=screens&utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Jobber** (web): começa só com o e-mail e uma nota de sem cartão; o passo da empresa (nome, ramo, site) explica cada pergunta e promete usar os dados só para personalizar; a agenda vazia explica o que vai aparecer ali. [Ver no Mobbin](https://mobbin.com/flows/0cd2821f-1f51-42e7-ba8d-10d0d359ed90?tab=screens&utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Jobber (Jobber AI)** (iOS): primeira tela de um assistente para pequena empresa: olá em primeira pessoa, uma frase do que ele faz, três sugestões e a caixa de mensagem, sem nada competindo. [Ver no Mobbin](https://mobbin.com/screens/c6b6d75c-2fc4-480d-899d-4572a3321295?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **ManyChat** (web): IA para mensagens do Instagram. Cartão de 3 passos com barra e "1 de 3"; o feito fica riscado, o ativo tem seta e o próximo fica cinza com cadeado; uma linha diz que o dono continua no controle. [Ver no Mobbin](https://mobbin.com/screens/1d26ec3a-1315-45e9-b02d-75e76f8a4454?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Dropbox Dash** (web): passo de conexão com só duas opções grandes e uma prévia do que o assistente faz com elas; uma linha com cadeado diz quem vê o conteúdo; indicador de 3 passos e opção de conectar depois. [Ver no Mobbin](https://mobbin.com/screens/4176aee4-0cb4-43f0-ad43-5c17b9c515e1?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Ferndesk** (web): antes de pedir conexões, o agente diz o que vai entregar e lista três coisas que fará, entre elas ler o site para aprender o produto; um botão só. [Ver no Mobbin](https://mobbin.com/screens/d07525e4-7d4a-4a8c-a886-3f833a0f1dc7?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Manus** (web): uma pergunta grande, a caixa de mensagem, uma faixa dispensável para conectar ferramentas logo abaixo dela e uma fileira de sugestões. [Ver no Mobbin](https://mobbin.com/screens/957e5b49-2519-43dc-aa02-a8cc43899e59?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Notion** (web): cadastro com um campo de e-mail e continuar; opções sociais embaixo, link para quem já tem conta e uma linha de Termos e Privacidade. [Ver no Mobbin](https://mobbin.com/screens/76afe9db-3899-4fb6-80e2-f06b007d37b6?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **ElevenLabs** (web): Google, e-mail e senha com olho; o botão fica desligado até tudo estar válido; link para entrar e Termos e Privacidade no rodapé. [Ver no Mobbin](https://mobbin.com/screens/b42c181b-7baa-4fc4-8fd5-9a52181a83a3?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **PayPal** (iOS): só pela estrutura e como contraexemplo. Senha com olho e regras que viram check verde, seguida de longos passos de empresa e identidade antes de a conta funcionar. [Ver no Mobbin](https://mobbin.com/flows/fa29ae90-59f0-4491-8640-26ac950eaf2f?tab=screens&utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

#### Padrões

- **A etapa da conta pede só o que a conta precisa**, muitas vezes só o e-mail; os dados da empresa vêm depois. *Sana (web), Claude (iOS), Notion (web), ElevenLabs (web), Jobber (web), HoneyBook (web).* Na Mira: tela 1 com nome, e-mail e senha; tela 2 com a empresa e o link opcional (CA1).
- **Os dados da empresa têm um passo próprio, e cada pergunta diz por que é feita.** O site, em especial, aparece como o que deixa o produto sob medida. *HoneyBook (web), Jobber (web), Ferndesk (web).* Na Mira: pedir o link no passo 2, aceitar Google Maps como o Cérebro já aceita e dizer numa linha o que a Mira fará com ele.
- **Uma linha de aceite com Termos e Privacidade logo abaixo do botão principal**, com a nota de "sem cartão" ao lado. *Sana (web), Claude (iOS), Notion (web), ElevenLabs (web), HoneyBook (web), Jobber (web).* Na Mira: a nota existe mas quase não se lê, e não há linha de aceite (CA2).
- **Uma frase simples sobre como os dados são usados ou protegidos, no momento em que são pedidos.** *Jobber (web), Microsoft Copilot (iOS), Dropbox Dash (web).* Na Mira: usar as promessas reais (só age depois da aprovação, registra tudo no Histórico, "Baixar meus dados" e "Apagar conta") no resumo do cadastro e nos passos do link e do WhatsApp.
- **Senha com mostrar/ocultar e regra conferida enquanto se digita.** *HoneyBook (web), ElevenLabs (web), PayPal (iOS, só estrutura).* Na Mira: não tem nenhum dos dois, e a dica falha no contraste (CA3).
- **Entrar com Google ou Apple num toque, ao lado do e-mail.** *Sana (web), Claude (iOS), Microsoft Copilot (iOS), Notion (web), ElevenLabs (web), HoneyBook (web).* Na Mira: é o atalho mais comum deste conjunto, mas é um L: precisa de login com Google no servidor, e trocar a senha e apagar a conta em Privacidade precisariam de um caminho sem senha. Não entra agora; fica para depois.
- **Logo depois do cadastro, o assistente fala primeiro, em primeira pessoa:** quem é e o que faz, e então uma pergunta ou três sugestões. *Jobber (Jobber AI) (iOS), Claude (iOS), Microsoft Copilot (iOS), Emergent (web), Sana (web).* Na Mira: a voz já existe; o problema são as cerca de dez outras ações em volta (IN3).
- **Progresso curto de configuração, com um passo ativo por vez.** *ManyChat (web), HoneyBook (web), Jobber (web).* Na Mira: no máximo 3 passos, um visível por vez, montados com avisos que já existem; a lista de sete itens do HoneyBook é o tamanho a evitar.
- **O pedido para conectar fica onde a pessoa já está** (caixa de mensagem, primeira mensagem ou passo de configuração) e pode ser dispensado ou ficar para depois. *Emergent (web), Manus (web), Dropbox Dash (web).* Na Mira: "conectar" está espalhado pela pílula, pelos avisos e pela aba Conexões; juntar num lugar só (o cartão "Primeiros passos") com "Agora não".
- **O agente diz seus limites e o controle do dono antes de tocar em qualquer dado.** *ManyChat (web), Claude (iOS), Ferndesk (web), Dropbox Dash (web).* Na Mira: uma linha no cartão de primeiro uso dizendo que ela só age depois da aprovação e que tudo vai para o Histórico.
- **Espaços vazios explicam o que vai aparecer ali, em vez de mostrar dados de exemplo.** *Emergent (web), Jobber (web).* Na Mira: o Início mostra conversas de demonstração para quem não tem WhatsApp (IN5).

#### Mudanças propostas

**CA1 · Cadastro em 2 telas curtas, com o link do site** · esforço M
- **Problema:** o cartão pede 4 campos de uma vez. O site, que gera o primeiro valor da Mira, só é pedido depois do cadastro, num aviso que tira o dono do Início e o leva ao Cérebro (cadastro, Início, aviso, Cérebro, colar o link).
- **Mudança:** dividir em 2 telas no mesmo cartão, com um "1 de 2" discreto. Tela 1: Seu nome, E-mail, Senha. Tela 2, "Sua empresa": Nome da empresa (`autoComplete organization`) e um campo opcional "Link do site ou do Google Maps" (`inputMode url`), com uma linha na voz da Mira: "Eu leio e já aprendo o que vocês fazem". Ao enviar, chamar `signUp` e, se houver link, `readSite`, para a Mira chegar ao Início já lendo a empresa. Sem link, tudo funciona como hoje. O contrato do servidor (`SignupIn` com nome e empresa) não muda.
- **Já fazem assim:** HoneyBook (web) e Jobber (web), com o passo da empresa depois da conta e o site explicado; Sana (web), Claude (iOS), Notion (web) e ElevenLabs (web), com a etapa da conta sem dados da empresa.
- **Arquivos:** `web/src/pages/Auth.tsx`, `web/src/pages/Auth.test.tsx`, `web/src/lib/store.tsx`.

**CA2 · Uma linha de confiança que dá para ler** · esforço S
- **Problema:** o único sinal de confiança é "Sem cartão de crédito no plano grátis." em cinza-claro pequeno, que falha o AA do MIRA_PRODUCT §2. Nada fala de Termos ou Privacidade antes de o dono entregar e-mail e senha. E /privacidade não abre sem login (o `App.tsx` manda todo endereço para a tela de entrada), então "Baixar meus dados" e "Apagar conta" ficam invisíveis justo quando o dono decide se confia na Mira (princípio 3).
- **Mudança:** trocar o rodapé fraco por uma linha legível sob o botão (`mira-muted`, contraste AA): "Grátis e sem cartão. Ao criar a conta, você aceita os Termos e a Privacidade." As palavras Termos e Privacidade abrem a folha que já existe (`Sheet`), com um resumo curto em pt-BR que termina na promessa real: a Mira só age com a aprovação do dono, registra tudo no Histórico, e o dono pode baixar ou apagar seus dados quando quiser. Sem selos nem fileira de logos.
- **Atenção:** o texto jurídico precisa vir de você (Luiz) ou ser aprovado por você, e o resumo só pode afirmar o que o código faz, sem promessas jurídicas (MIRA_PRODUCT §8). Enquanto o texto dos Termos não existir, dá para entregar a linha legível e o resumo verdadeiro, e deixar a frase de aceite para quando o texto estiver aprovado. A frase "só age com a aprovação" tem o mesmo cuidado de IN3.
- **Já fazem assim:** Sana (web), Claude (iOS), Notion (web), ElevenLabs (web) e HoneyBook (web), com o aceite logo abaixo do botão; HoneyBook (web) e Jobber (web), com a nota de sem cartão junto do botão; Jobber (web), Microsoft Copilot (iOS) e Dropbox Dash (web), com uma frase simples sobre os dados.
- **Arquivos:** `web/src/pages/Auth.tsx`, `web/src/pages/Auth.test.tsx`.

**CA3 · Senha com mostrar/ocultar e checagem ao vivo** · esforço S
- **Problema:** no celular, o dono digita 8 caracteres ou mais escondidos, sem como conferir. A dica "Mínimo de 8 caracteres" nunca muda e falha no contraste, e "Criar conta grátis" só fica desligado, sem dizer por quê. O `PasswordField` de Privacidade também não tem o olho.
- **Mudança:** botão de olho no campo de senha (alvo de 44 px, `aria-label` "Mostrar senha"). Trocar a dica fixa por uma checagem dos 8 caracteres que fica verde, com check, quando atingida, para o botão desligado ter um motivo visível. Fazer isso no `PasswordField` compartilhado (Privacidade ganha junto) e usá-lo no cadastro no lugar do campo simples.
- **Já fazem assim:** HoneyBook (web), ElevenLabs (web), PayPal (iOS, só estrutura).
- **Arquivos:** `web/src/components/privacy/PasswordField.tsx`, `web/src/pages/Auth.tsx`, `web/src/pages/Auth.test.tsx`.

**CA4 · Um foco só na primeira visita ao Início** · esforço M (feita junto com IN3)
- **Problema:** logo depois do cadastro, o Início é igual ao de quem já usa: pílula, caixa de mensagem, 4 sugestões, aviso de boas-vindas e o painel de 3 abas, umas dez ações disputando atenção (contra o princípio 1, "Uma ação principal por tela"). O botão das boas-vindas sai do Início para o Cérebro, o título repete o do cadastro, e os pedidos seguintes chegam como avisos soltos, sem noção de quanto falta.
- **Mudança:** é o mesmo cartão "Primeiros passos" de IN3, que junta esta proposta com a do Início. Do cadastro vêm: o link dado na tela 2 (CA1) vira o passo 1 já em andamento, com a Mira lendo; um título que não repete o do cadastro (por exemplo, "Vamos começar, Luiz"); o "Agora não"; e a linha "Eu só faço algo depois que você aprovar.".
- **Já fazem assim:** Jobber (Jobber AI) (iOS), Claude (iOS), Microsoft Copilot (iOS), Emergent (web), ManyChat (web), Ferndesk (web), Manus (web), Dropbox Dash (web). A lista completa está em IN3.
- **Arquivos:** os de IN3. A pesquisa do cadastro também cita `app/services/business/watch.py` e `app/tests/test_watch.py`, caso a regra do aviso de boas-vindas mude no servidor.

**CA5 · Nada de conversas de exemplo como se fossem reais** · esforço S (feita junto com IN5)
- **Problema:** a aba Conversas do Início mostra clientes inventados (`seedConversations`, de `seed.ts`, guardados no navegador) para uma conta nova sem WhatsApp. Isso parece atividade real e vai contra o princípio 3 ("Nunca inventa fatos sobre a empresa"). A aba Rotinas vazia manda digitar no campo de cima, sem um ponto de partida.
- **Mudança:** é a mesma de IN5: vazio honesto com "Conectar o WhatsApp" na aba Conversas e 2 rotinas prontas para tocar na aba Rotinas. A tela Conversas em si fica com o grupo 3.5.
- **Já fazem assim:** Emergent (web), Jobber (web).
- **Arquivos:** `web/src/pages/Home.tsx`, `web/src/lib/store.tsx`, `web/src/lib/seed.ts`.

#### O que evitar

- Perguntas de empresa, telefone, faturamento ou impostos antes de o dono ver a Mira trabalhar. O PayPal (iOS) pede endereço e número fiscal ao abrir uma conta de empresa, e o HoneyBook pede o faturamento anual logo depois do cadastro. A Mira aprende pelo link e pela conversa.
- Listas longas de configuração mostradas de uma vez (o HoneyBook lista sete tarefas). A Mira fica com 3 passos, um de cada vez.
- Juntar e-mails de marketing na linha de aceite, como o HoneyBook faz. O aceite da Mira cobre só Termos e Privacidade; qualquer boletim por e-mail é separado e começa desmarcado.
- Estatísticas de crescimento ou de faturamento que não dá para provar (o painel lateral do Jobber). A Mira nunca diz números que não pode sustentar.
- Um catálogo inteiro de integrações na primeira sessão (a janela de integrações do Emergent). A Mira pede uma conexão de cada vez.
- Dizer a mesma apresentação duas vezes. Hoje o título do cadastro e o do aviso de boas-vindas são iguais; o segundo momento precisa levar adiante.
- Mostrar a uma conta nova conversas de clientes de exemplo como se fossem reais.
- Texto de confiança, regra de senha ou dica em cinza-claro sobre branco (abaixo do AA do MIRA_PRODUCT §2).
- Botão principal desligado sem motivo visível.
- Slides de apresentação, fileiras de selos de conformidade ou paredes de logos antes ou durante o cadastro. Uma linha em linguagem simples resolve e deixa a Mira mais simples que os concorrentes.

### 3.2 Início e avisos

Arquivos: `web/src/pages/Home.tsx`, `web/src/components/NoticeFeed.tsx` ("A Mira está de olho") e `web/src/components/AgentStatus.tsx` (a pílula "De olho", montada em `web/src/components/AppLayout.tsx` no celular e em `web/src/components/Sidebar.tsx` no computador).

#### O trabalho da tela

É a porta de entrada. Em poucos segundos, responde a duas perguntas: minha empresa está bem? Tem algo esperando por mim? E deixa o dono passar uma tarefa para a Mira num passo só. Isso pede uma ação principal (a caixa de mensagem) e um estado para ler de relance: o resumo de uma frase da Mira e poucos avisos, cada um com uma ação. Na primeira visita, também um caminho claro para dar à Mira o que ela precisa: o site, o WhatsApp e uma primeira rotina. A pílula "De olho" leva esse estado para as outras telas.

#### Como a Mira está hoje

- Empilhados sobre a aurora: uma pílula acima da saudação ("N conexões ativas" ou "Conecte sua empresa", com 3 ícones, levando a Conexões); "Oi, {nome}! Como posso ajudar?" com um subtítulo fixo; a caixa de mensagem (2 linhas, 4 exemplos "Me peça para..." que se alternam, menu +, modo "Mira cuida / Só sugerir" e enviar); 4 sugestões fixas em frase longa, que já enviam para um chat novo; os avisos; e, embaixo, as abas Conversas, Rotinas e Conexões com "Ver tudo".
- O bloco de baixo mostra todas as conversas e conexões, sem limite. Só Rotinas tem estado vazio; a aba Conversas vazia não mostra nada.
- Avisos: um painel branco com "A Mira está de olho", "verifiquei há..." e o resumo (só quando há avisos). Cada aviso é um cartão colorido próprio (âmbar, teal, céu ou esmeralda) com ícone, título, texto, um botão escuro e um X de 44 px. Sem avisos, aparece "Tudo certo por aqui".
- A API manda os avisos do mais novo para o mais antigo (`watch.visible`), mas o resumo fala do mais grave (`SEVERITY_RANK`). O resumo e o primeiro cartão podem falar de coisas diferentes.
- Os tipos de aviso são boas-vindas, cérebro fraco, WhatsApp faltando, proposta esperando, rotina pausada, subir de plano e primeiro carrossel (`welcome`, `brain_thin`, `whatsapp_missing`, `proposal_waiting`, `routine_paused`, `plan_upgrade`, `first_carousel`).
- A pílula "De olho" é só um texto: ponto verde pulsando, "verifiquei há..." opcional e um número azul. Tocar nela não faz nada. Aparece no cabeçalho do celular e na barra lateral do computador (sem o horário).

#### Referências

- **Perplexity** (web): a marca no centro e uma caixa de mensagem; o único extra é uma lista pequena de configuração no canto, com 3 passos (dois riscados) e o último para conectar apps. [Ver no Mobbin](https://mobbin.com/screens/e2f12dd6-645c-4903-86f8-f92d428acfc4?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Dropbox Dash** (web): saudação curta, caixa com um exemplo e uma fileira de cinco sugestões de uma palavra; abaixo, um só cartão de primeiros passos "1 de 5", com o passo feito riscado. [Ver no Mobbin](https://mobbin.com/screens/824a3c3d-e26f-4916-9df1-963eb0eca8f5?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Notion** (web): saudação e caixa de mensagem, com uma faixa dispensável para conectar apps presa logo abaixo; depois, duas colunas curtas: conversas recentes (com uma linha de vazio) e três sugestões. [Ver no Mobbin](https://mobbin.com/screens/9a9b1268-e0d5-4873-900b-aa75e9a81177?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Midday** (web): assistente financeiro de pequena empresa. Depois do bom-dia, uma frase com um dado (faturas em aberto); a caixa tem um link discreto para conectar apps; depois vêm sugestões e seis blocos de números. [Ver no Mobbin](https://mobbin.com/screens/ab2ed752-e53c-418e-9ff1-8891022b1b76?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Shopify** (web): saudação e caixa compacta, com duas sugestões de trabalho pendente com contagem logo abaixo (pedidos para enviar, pagamentos para receber) e cartões de configuração "1 de 2". Também tem uma faixa de números e um cartão promocional. [Ver no Mobbin](https://mobbin.com/screens/a14400bb-6617-4890-af09-01c012c69998?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **QuickBooks** (web): lista de novidades com um cartão de análise escrito em primeira pessoa pelo assistente e um botão de contorno; cada cartão pode ser dispensado ou adiado; termina num estado de "tudo em dia" com uma ação rápida. [Ver no Mobbin](https://mobbin.com/screens/ce052817-4d61-48b8-b67a-30d5261166c2?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Wix** (web): agente de marketing de pequena empresa. Área de aprovação com estado de "tudo em dia" e ações recomendadas em linhas com um botão pequeno; ao lado, uma coluna de quatro cartões amarelos de ações obrigatórias, que é a bagunça a evitar. [Ver no Mobbin](https://mobbin.com/screens/87fe23e3-9fa4-4d82-aebb-80ae70330c59?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Square** (web): o assistente entrega uma análise como conversa curta (vendas de hoje contra a semana passada) com três sugestões; um painel flutuante mostra o que precisa de atenção; a lateral mostra a configuração em 67%. [Ver no Mobbin](https://mobbin.com/screens/974a9911-98b9-4d05-9bc1-8767ca3541cc?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Fireflies** (web): início denso, com degradê, números e cartões; o sino abre um painel de notificações com abas, filtro de não lidas e grupos por dia. Também citado como o que evitar. [Ver no Mobbin](https://mobbin.com/screens/cb1796cb-0cb7-4abb-a56d-0e5937a344a7?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **ChatGPT** (iOS): início quase vazio: dois cartões de sugestão numa fileira que rola para o lado, logo acima da caixa de mensagem, e nada mais. [Ver no Mobbin](https://mobbin.com/screens/4552398b-b95b-4992-990e-94cf11765879?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **monday.com** (iOS): só pela estrutura (gestão de equipes). Saudação junto de "termine a configuração", um anel de 33% e três passos, o feito riscado; abaixo, um item recente. [Ver no Mobbin](https://mobbin.com/screens/17658b1b-2a5e-4f8e-a4e9-dfcf1523cd7f?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Asana** (iOS): só pela estrutura (gestão de equipes). Data e bom-dia, um cartão de prioridade dispensável com um único botão cheio; o resto é uma lista calma de três tarefas. [Ver no Mobbin](https://mobbin.com/screens/53b9bc89-e6fe-4844-8476-93e1ad99d0c5?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Jobber** (iOS): pequena empresa de serviços. Próximos passos em linhas simples com divisória (título, subtítulo, seta), sem cartões coloridos; um bloco curto de "saúde do negócio" que mostra zeros numa conta nova. [Ver no Mobbin](https://mobbin.com/screens/7c26cbf3-c152-4731-b827-e411bcbd5cc7?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Lovi** (iOS): só pela estrutura (assistente de cuidados com a pele). Sugestões para começar uma conversa rolam para o lado, com "ver todas"; o histórico mostra uma conversa recente. [Ver no Mobbin](https://mobbin.com/screens/88727b10-5bb3-47f7-85c8-b770ca3716c9?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

#### Padrões

- **O topo tem só saudação, uma caixa de mensagem e uma fileira curta de sugestões**; o resto é um bloco compacto abaixo da caixa ou num canto. *Perplexity (web), Dropbox Dash (web), Notion (web), ChatGPT (iOS), Lovi (iOS).* Na Mira: cinco camadas vêm antes dos avisos (pílula, saudação, subtítulo fixo, caixa, 4 frases). Enxugar para saudação, resumo, caixa e uma fileira de sugestões mantém o jeito Lovable e sobe "A Mira está de olho".
- **No celular, as sugestões ficam numa fileira que rola para o lado, junto da caixa**, como etiquetas curtas ou cartões de duas linhas. *ChatGPT (iOS), Lovi (iOS), Dropbox Dash (web).* Na Mira: as 4 frases longas viram umas 4 linhas numa tela de 375 px.
- **O item pendente mais importante aparece no topo**: numa frase sob a saudação, em contagens sob a caixa ou num cartão dispensável. *Midday (web), Shopify (web), Asana (iOS).* Na Mira: o resumo já existe (`watch.brief`: primeira pessoa, até 160 caracteres, puxando o aviso mais grave), mas só aparece no painel de baixo, e o topo mostra um subtítulo fixo.
- **Avisos são linhas dentro de um recipiente neutro**, cada uma com uma ação pequena e seu próprio dispensar; cor forte ou botão cheio no máximo uma vez, para o item urgente. *QuickBooks (web), Wix (web), Jobber (iOS), Asana (iOS).* Na Mira: cada aviso tem cartão colorido e botão escuro próprios.
- **Um estado explícito de "tudo em dia" diz que o assistente continua olhando.** *QuickBooks (web), Wix (web).* Na Mira: "Tudo certo por aqui / Sigo de olho e te aviso..." já está certo; manter em uma linha.
- **O primeiro uso é uma lista curta com contagem** ("1 de 5", "33%", "2/5"); passos feitos ganham check ou risco, e a lista some quando termina. *Perplexity (web), Dropbox Dash (web), monday.com (iOS), Shopify (web), Wix (web), Square (web).* Na Mira: os mesmos pedidos (site, WhatsApp) estão espalhados por uma pílula, uma sugestão, dois avisos e uma aba, sem noção de progresso.
- **O convite para conectar ferramentas fica preso à caixa de mensagem**, como uma linha discreta ou um passo da lista, e não num elemento acima da saudação. *Notion (web), Midday (web), Perplexity (web).* Na Mira: a pílula "Conecte sua empresa" fica acima da saudação, além dos outros pedidos de primeiro uso.
- **O que precisa de atenção abre sobre a tela atual, a partir da moldura do app, com contagem.** *Fireflies (web), Square (web).* Na Mira: a pílula mostra um número azul, mas tocar nela não faz nada.
- **Listas secundárias mostram de 1 a 3 itens com "ver tudo", e uma seção vazia diz o que vai aparecer ali.** *Notion (web), Lovi (iOS), monday.com (iOS), Asana (iOS), Jobber (iOS).* Na Mira: o bloco de baixo mostra tudo, sem limite, e a aba Conversas vazia não mostra nada.

#### Mudanças propostas

**IN1 · Avisos numa lista calma** · esforço S
- **Problema:** cada aviso é um cartão colorido com seu próprio botão escuro. Com 3 avisos abertos, o Início mostra 3 botões escuros mais o enviar, contra "uma ação principal por tela", e uma dica comum grita tanto quanto um alerta. A lista vem do mais novo para o mais antigo, mas o resumo fala do mais grave, então a frase e o primeiro cartão podem apontar para coisas diferentes.
- **Mudança:** dentro do painel branco que já existe, cada aviso vira uma linha com divisória fina: ícone neutro (âmbar só no ícone de um alerta), título, texto em até 2 linhas, uma ação discreta (pílula secundária ou link como "Conectar >", com 44 px de altura) e o X. Ordenar pela mesma regra do resumo (alerta, dica, informação, sucesso), para a primeira linha ser a de que o resumo fala; só ela pode manter o botão escuro. Mostrar 3 linhas e depois "Ver mais (N)". Manter "Tudo certo por aqui" como estado vazio de uma linha.
- **Já fazem assim:** QuickBooks (web), Wix (web), Jobber (iOS), Asana (iOS).
- **Arquivos:** `web/src/components/NoticeFeed.tsx`, `web/src/components/NoticeFeed.test.tsx`.

**IN2 · O resumo no topo e a pílula "De olho" que abre os avisos** · esforço M
- **Problema:** o resumo só aparece no painel de baixo, e só quando há avisos, enquanto o topo mostra um subtítulo fixo. Pelas classes do `Home.tsx` (estimativa, não medido), o painel começa a uns 650 a 700 px do topo; num celular de 375×812, com cabeçalho e barra inferior, os avisos ficam fora da primeira tela. A pílula mostra um número, mas tocar nela não faz nada, e de Conversas, Rotinas ou Criar não há como chegar aos avisos sem voltar ao Início e rolar.
- **Mudança:** (a) mostrar o resumo (`watch.brief`) como subtítulo sob "Oi, {nome}!", com a linha do dia enquanto o resumo carrega, e tirá-lo do painel. (b) Transformar a pílula num botão ("De olho · 2", com `aria-label` "De olho: 2 avisos. Ver avisos"). No celular, ele abre os avisos na folha que já existe, de qualquer tela; no Início, e pela barra lateral do computador, vai ao Início e rola até o painel.
- **Já fazem assim:** Midday (web), Shopify (web) e Asana (iOS), com o pendente no topo; Fireflies (web) e Square (web), com o que precisa de atenção aberto pela moldura do app.
- **Arquivos:** `web/src/pages/Home.tsx`, `web/src/components/NoticeFeed.tsx`, `web/src/components/AgentStatus.tsx`, `web/src/components/AgentStatus.test.tsx`, `web/src/components/AppLayout.tsx`, `web/src/components/Sidebar.tsx`.

**IN3 · Cartão "Primeiros passos" no primeiro uso** · esforço M (junta IN3 do Início e CA4 do Cadastro)
- **Problema:** no primeiro uso, os mesmos pedidos aparecem em até cinco lugares, sem noção de progresso: a pílula "Conecte sua empresa", a sugestão "Leia meu site e monte o cérebro da empresa", o aviso de boas-vindas "Me mostra seu site", o alerta de WhatsApp faltando (Pro e Studio) e a aba Conexões, que lista tudo como "Não conectado". Somando o resto do Início, são umas dez ações disputando atenção, e o aviso de boas-vindas repete o título do cadastro.
- **Mudança:** um cartão "Primeiros passos" no lugar da pílula de cima, com "1 de 3" e até três linhas:
  1. "Me mostrar seu site": feito quando `me.company.site` existe. Se o link veio no cadastro (CA1), a linha mostra a Mira lendo e depois a nota que `readSite` já devolve; se não veio, o campo do link fica no próprio cartão, sem ir ao Cérebro.
  2. "Conectar o WhatsApp": só aparece com `hasPlan(me.plan, 'pro')`, a mesma regra do aviso `whatsapp_missing`; feito quando o WhatsApp está conectado; abre Conexões. Sem WhatsApp no plano, este passo vira "horários e preços" (o aviso `brain_thin`).
  3. "Criar sua primeira rotina": feito quando existe ao menos uma rotina; o toque preenche a caixa de mensagem (pela propriedade `initial` da `PromptBox`), sem enviar.
- **Como o cartão se comporta:** o passo atual fica ativo, os seguintes em cinza e os feitos com check e risco. O cartão tem "Agora não" e some de vez quando tudo termina. O título não repete o do cadastro (por exemplo, "Vamos começar, Luiz"), e uma linha diz: "Eu só faço algo depois que você aprovar." Enquanto o cartão aparece, os avisos de boas-vindas, cérebro fraco e WhatsApp faltando ficam escondidos (o número da pílula usa a mesma lista filtrada), e o Início mostra só a saudação, a caixa de mensagem e o cartão: saem a pílula de cima, as 4 sugestões e as abas. Tudo vem do que o store já carrega (`me`, conexões, rotinas), sem mudar a API.
- **Atenção:** a linha "Eu só faço algo depois que você aprovar." precisa ser verdadeira (MIRA_PRODUCT §8). Hoje a caixa de mensagem tem o modo "Mira cuida", com a dica "Eu executo e você acompanha", e nas Conversas a Mira responde clientes sozinha quando está no controle. Acerte o texto antes de publicar. O passo 3 no Grátis é uma decisão sua (seção 4).
- **Já fazem assim:** Perplexity (web), Dropbox Dash (web), monday.com (iOS), Shopify (web), Wix (web) e Square (web), com a lista curta e a contagem; ManyChat (web), com um passo ativo e o próximo em cinza; Jobber (Jobber AI) (iOS), Claude (iOS), Microsoft Copilot (iOS) e Emergent (web), com o assistente falando primeiro e nada competindo; Ferndesk (web), que avisa antes que vai ler o site; Emergent (web), Manus (web) e Dropbox Dash (web), com o pedido de conexão onde a pessoa já está e a opção de deixar para depois.
- **Arquivos:** `web/src/pages/Home.tsx`, `web/src/components/FirstSteps.tsx` (novo), `web/src/components/FirstSteps.test.tsx` (novo), `web/src/components/NoticeFeed.tsx`, `web/src/components/NoticeFeed.test.tsx`, `web/src/lib/store.tsx`. Se a regra do aviso de boas-vindas mudar no servidor: `app/services/business/watch.py` e `app/tests/test_watch.py`.

**IN4 · No celular, sugestões numa fileira que rola** · esforço S
- **Problema:** as 4 sugestões são frases longas (até uns 42 caracteres) que ocupam uma linha cada numa tela de 375 px, uns 150 px no total, e empurram os avisos para baixo. Elas repetem os 4 exemplos que se alternam na caixa de mensagem, e "Leia meu site..." continua aparecendo depois que o site já é conhecido.
- **Mudança:** no celular (abaixo de 640 px), uma fileira de sugestões curtas que rola para o lado, logo abaixo da caixa, por exemplo "Cobrar atrasados", "Lembrar horários", "Responder avaliações". O toque continua enviando a frase completa. Esconder a sugestão do site quando `me.company.site` existe e enquanto "Primeiros passos" está pedindo o site. No computador, pode ficar a fileira atual.
- **Já fazem assim:** ChatGPT (iOS), Lovi (iOS), Dropbox Dash (web).
- **Arquivos:** `web/src/pages/Home.tsx`.

**IN5 · Início curto e honesto** · esforço S (junta IN5 do Início e CA5 do Cadastro)
- **Problema:** o bloco de baixo mostra todas as conversas e conexões, sem limite; quando o WhatsApp trouxer clientes, o Início vira uma grade longa. A aba Conversas vazia não mostra nada, e um dono novo fica olhando para uma caixa em branco. Sem WhatsApp, a aba mostra conversas inventadas (`seedConversations`) como se fossem clientes reais, contra o princípio 3. E a aba Rotinas vazia manda digitar no campo de cima, sem um ponto de partida.
- **Mudança:** no máximo 3 itens por aba (as conversas mais recentes, as rotinas ativas primeiro, as ferramentas conectadas primeiro), mantendo "Ver tudo". Sem WhatsApp conectado, a aba Conversas não mostra as de exemplo: mostra uma linha ("As conversas com seus clientes aparecem aqui quando o WhatsApp estiver conectado.") e um botão "Conectar o WhatsApp". A aba Rotinas vazia mostra 2 das sugestões que o Início já tem (por exemplo, "Cobre quem está atrasado todo dia 5" e "Lembre os clientes 1 dia antes do horário") como botões que abrem o chat, com o mesmo toque de RC2. As conversas de demonstração continuam na tela Conversas, com o aviso de exemplo: elas fazem parte do Grátis (MIRA_PRODUCT §5).
- **Já fazem assim:** Notion (web), Lovi (iOS), monday.com (iOS), Asana (iOS) e Jobber (iOS), com listas de 1 a 3 itens e "ver tudo"; Emergent (web) e Jobber (web), com vazio que explica em vez de dados de exemplo.
- **Arquivos:** `web/src/pages/Home.tsx`, `web/src/lib/store.tsx`, `web/src/lib/seed.ts`.

#### O que evitar

- Blocos de números, gráficos ou "saúde do negócio" no Início (os seis blocos do Midday, a faixa de números do Shopify, os do Fireflies). É o visual de painel denso de que a Mira quer se diferenciar, e no primeiro uso só mostra zeros (como no Jobber).
- Uma pilha de cartões coloridos de alerta (a coluna de quatro cartões amarelos do Wix). Use uma lista neutra e ponha cor só no ícone de um alerta de verdade.
- Mais de um botão escuro no Início. O enviar da caixa é a ação principal; no máximo o primeiro aviso ganha um botão forte.
- Maquinário de central de notificações: abas, filtro de não lidas e grupos por dia (Fireflies), ou filtros, área de adiados e menus por cartão com adiar e "não mostrar mais" (QuickBooks). Os avisos da Mira são poucos, seguem regras e somem sozinhos quando a condição passa; o X basta.
- Seletores de modelo ao lado da caixa de mensagem (como no Perplexity e no Notion). A Mira escolhe o modelo por tarefa; ficam só o menu + e o modo "Mira cuida / Só sugerir".
- Faixas de teste grátis ou cartões promocionais no Início (Fireflies, Shopify). O convite para subir de plano já mora no aviso de plano e em Planos.
- Texto que troca sozinho (os indicadores de página sob o resumo do Midday). No celular, a frase mudaria enquanto o dono lê; mostre uma frase fixa.
- Caixa de mensagem presa no rodapé do Início (ChatGPT). Com a barra de 5 abas e um Início que rola, seriam duas barras sobre os avisos; mantenha a caixa no topo e encurte o que está em volta.
- Vocabulário ou controles de administração de agente na pílula (rótulos de "ativo", chaves por agente). Fica "De olho", com a contagem e um toque até os avisos.
- Copiar marca, texto, ilustração ou mascote das referências. Elas valem só pela estrutura; use a aurora da Mira, a Plus Jakarta Sans, os tons azul e verde e a voz em primeira pessoa em pt-BR.

### 3.3 Chat e propostas

Arquivos: `web/src/pages/Chat.tsx`, no web e no app instalado no celular.

#### O trabalho da tela

O dono pergunta qualquer coisa em português simples. Quando a Mira quer agir, ela anexa uma proposta, e o dono decide com um toque. Depois, ele precisa ver o que a Mira fez, onde o resultado ficou e como desfazer. Enquanto a Mira trabalha, precisa ver que ela está trabalhando e em quê. Cada cartão tem uma decisão só, sem jargão, com a confiança à vista.

#### Como a Mira está hoje

- Cabeçalho: o título da conversa e uma pílula âmbar "Modo demonstração". A explicação dela só existe numa dica que aparece ao passar o mouse (`title`), que quem usa o dedo nunca vê.
- As mensagens do dono ficam à direita, em balões cinza; as respostas da Mira são texto ao lado do avatar.
- Cartão de proposta: uma faixa com borda azul tem o título e "agenda · canal" (rotinas) ou o endereço (cérebro); depois, passos numerados; no rodapé, "Pode fazer" ou "Aprovar e ativar" e um "Agora não" discreto. Os botões têm uns 36 px de altura. Ocupado, o botão diz "Fazendo…".
- Depois da decisão, o cartão continua do mesmo tamanho. O rodapé vira um check verde ("Rotina ativada", "Adicionado ao cérebro", "Feito" ou a nota do servidor, guardada só na memória da tela) ou um "Descartado" cinza. Nada leva a Rotinas, Cérebro ou Histórico. Descartar é definitivo: a API recusa uma segunda decisão.
- Propostas de conexão só oferecem "Ir para Conexões", que sai do chat e não tem recusa, embora Conexões já tenha o formulário de conexão (`ConnectForm`) dentro de uma folha. Propostas de rotina abaixo do Pro mostram "Ativar no plano Pro". Os erros 402 e 409 levam a Planos ou Conexões.
- Espera: avatar, três pontinhos e "Pensando a fundo…" (a conversa com o dono sempre usa o nível profundo), ou "Preparando um exemplo…" na demonstração. Fica igual a espera inteira. Aceitar uma proposta de cérebro roda a leitura completa do site dentro do pedido, com "Fazendo…" como único sinal.
- Caixa de mensagem compacta, com menu +, o modo "Mira cuida / Só sugerir" e enviar.

#### Referências

- **ChatGPT** (iOS), aprovação: tarefa de agente com o tempo correndo; antes do passo que apaga, ele avisa que vai pedir licença. O cartão fica preso acima da caixa: uma pergunta simples, a ação exata num quadro cinza, aprovar em largura total, "sempre aprovar" de contorno e negar ao lado do campo. [Ver no Mobbin](https://mobbin.com/screens/760a26c6-bcae-480a-8757-7e58d975ea7b?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **ChatGPT** (iOS), conexão: pedido de conexão dentro da conversa, com o ícone do serviço, um título, uma linha do porquê e duas pílulas iguais, "agora não" e "conectar". [Ver no Mobbin](https://mobbin.com/screens/89c700a4-de94-4d66-ab17-b51caa041b78?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Grok Bot** (iOS): o assistente diz numa frase por que precisa da agenda do Google, e a conexão abre numa folha sobre a conversa, com o botão passando a "verificando". O texto da folha usa jargão técnico; vale só a estrutura. [Ver no Mobbin](https://mobbin.com/screens/d5592fdd-04cf-4fb1-9d41-9c2f7d72a5a6?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Me+** (iOS): assistente pessoal. O plano chega num cartão (data e hora, título, itens, linha de repetição semanal), seguido de pílulas grandes empilhadas: adicionar à agenda, ajudar a editar, descartar. [Ver no Mobbin](https://mobbin.com/screens/e3d6a34a-b9a7-40c2-bee2-04ae1790d8d9?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Fidelity** (iOS): assistente financeiro. A pergunta diz que a ação pode ser desfeita antes de rodar; a escolha tocada aparece como mensagem do próprio usuário; a confirmação diz o que mudou e quando vai aparecer. [Ver no Mobbin](https://mobbin.com/screens/57ee741f-5360-496b-b97a-de78070f98e7?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Structured** (iOS): planejador de dia com IA. Uma mudança recusada se recolhe numa linha de "1 mudança descartada", e o cartão mantém a etiqueta de descartado e um botão de desfazer em largura total. [Ver no Mobbin](https://mobbin.com/screens/03f22cd7-b6f1-42ec-b472-e04e40dc28b2?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Bevel** (iOS): IA de um app de bem-estar. O pensamento se recolhe em "pensou por 9 segundos"; a rotina criada aparece como cartão tocável (título, nota, todo dia às 14h), seguida de uma frase de confirmação. [Ver no Mobbin](https://mobbin.com/screens/917eb5ec-cbe1-4074-82bd-3a8ff7a64055?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Notion** (iOS): enquanto a IA trabalha, o único estado sob o pedido é um rótulo curto da ação com ícone ("criando página"); o enviar vira parar. [Ver no Mobbin](https://mobbin.com/screens/0f491d11-af8f-428d-815e-78977c2a4402?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Manus** (web): pedido de agendamento. O cartão da tarefa termina com "aceito"; o item criado aparece como etiqueta de tarefa agendada, o último passo repete o horário, e uma linha de progresso 2/2 fica acima da caixa. [Ver no Mobbin](https://mobbin.com/screens/65f21438-4b6f-4089-8d7c-aa9076d7f235?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **ClickUp** (web): depois de a IA mudar uma tarefa, uma frase confirma a mudança e liga a tarefa como etiqueta dentro do texto; vêm depois três sugestões de continuação. [Ver no Mobbin](https://mobbin.com/screens/bcdfbb23-91e1-4191-94d5-8f1c887b0069?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Zapier** (web): a ação concluída vira uma linha de recibo recolhida e expansível (ícone do app, nome da ação, check azul), seguida de uma frase dizendo onde revisar o resultado. [Ver no Mobbin](https://mobbin.com/screens/cb65c41e-e7b6-4bd9-af40-cd92d768e90d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Gumloop** (web): um resumo "pensou por alguns segundos" acima de uma linha viva ("montando o plano…") com um ícone girando; a caixa diz "respondendo…" e mostra parar. [Ver no Mobbin](https://mobbin.com/screens/4bac37a2-a798-42af-951f-ce08425ff5ad?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Descript** (web): o plano da IA é uma lista curta com pontos em negrito e uma observação, terminando numa pergunta; o botão de aprovar fica na barra da caixa, e um link de reverter, sob a resposta, desfaz o que foi aplicado. [Ver no Mobbin](https://mobbin.com/screens/58151c1c-fa16-45ec-92a3-f778e57c5080?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Unify** (web): agente de vendas. Linhas de estado ("esperando sua resposta 10 s") explicam o que falta; um cartão de pergunta acima da caixa diz que precisa de uma conexão com o sistema de clientes, marca uma opção como recomendada e oferece ajuda para conectar. [Ver no Mobbin](https://mobbin.com/screens/eb0a7d62-597b-44ef-a6cc-4807476300ea?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

#### Padrões

- **A aprovação é pedida na hora da ação:** uma pergunta simples, um botão dominante e uma recusa mais discreta, sempre presente. *ChatGPT (iOS), Me+ (iOS), Descript (web).* Na Mira: "Pode fazer" com "Agora não" já existe; falta a recusa nas propostas de conexão.
- **No celular, os botões de decisão são pílulas grandes**, em largura total ou em duas metades iguais. *ChatGPT (iOS), Me+ (iOS), Structured (iOS).* Na Mira: uns 36 px, abaixo dos 44 px do MIRA_PRODUCT §2.
- **Antes de agir, uma linha diz o que está em jogo:** se dá para desfazer, se é destrutivo ou o que falta antes. *Fidelity (iOS), ChatGPT (iOS), Unify (web).* Na Mira: o cartão lista os passos, mas nunca diz o que dá para desfazer. Uma linha fixa e verdadeira por tipo de proposta resolve e segue o princípio "Confiança visível".
- **Uma conexão que falta é pedida na conversa e feita ali mesmo**, num cartão ou numa folha sobre o chat. *ChatGPT (iOS), Grok Bot (iOS), Unify (web).* Na Mira: o dono é mandado para /conexoes; o formulário e a folha de Conexões podem abrir sobre o chat.
- **Depois de agir, um recibo compacto** diz o que foi criado, repete o detalhe principal (horário ou agenda) e leva até ele. *Manus (web), Bevel (iOS), ClickUp (web), Zapier (web), Fidelity (iOS).* Na Mira: só um rótulo verde, todos os passos continuam grandes e nada leva a Rotinas, Cérebro ou Histórico.
- **Mudanças recusadas ou aplicadas continuam reversíveis na conversa.** *Structured (iOS), Descript (web).* Na Mira: "Agora não" é definitivo, porque a API recusa uma segunda decisão.
- **O indicador de trabalho diz a tarefa em poucas palavras**, não um estado genérico. *Notion (iOS), Gumloop (web).* Na Mira: o chat já diz "Pensando a fundo…", mas o cartão só diz "Fazendo…" durante toda a leitura do site.
- **O tempo passando aparece enquanto o agente trabalha** e fica como um resumo curto depois. *ChatGPT (iOS), Bevel (iOS), Gumloop (web), Unify (web).* Na Mira: os pontinhos são iguais aos 2 s e aos 40 s. Um contador discreto, depois de alguns segundos, mostra que ela não travou, sem inventar etapas.
- **Um plano que se repete é um cartão, com o horário e a repetição em palavras simples.** *Me+ (iOS), Bevel (iOS), Manus (web).* Na Mira: "agenda · canal" já aparece nas propostas de rotina; manter e repetir a mesma linha no recibo.
- **Enquanto espera a decisão, a pergunta fica presa acima da caixa de mensagem.** *ChatGPT (iOS), Unify (web).* Na Mira: não precisa agora. A proposta já costuma ser o último item, logo acima da caixa, e uma cópia presa duplicaria o cartão.

#### Mudanças propostas

**CH1 · Proposta decidida vira um recibo de uma linha** · esforço S
- **Problema:** depois de "Pode fazer", o cartão mantém a faixa do título e todos os passos numerados; só o rodapé muda para um pequeno "Rotina ativada", "Adicionado ao cérebro" ou "Feito". A nota do servidor fica só na memória da tela e some ao recarregar. Nada diz onde está a nova rotina ou o que entrou no Cérebro. Os cartões descartados também ficam grandes, e uma conversa longa se enche de cartões mortos.
- **Mudança:** quando a proposta deixa de estar pendente, os passos se recolhem com animação (`EASE`, respeitando quem pede menos movimento) e o rodapé vira uma linha: check, o resultado e o detalhe tirado da própria proposta ("agenda · canal" nas rotinas, o domínio do site no cérebro). Mais um link de texto: "Ver em Rotinas" (/rotinas) ou "Ver no Cérebro" (/cerebro). Um cartão descartado fica só com o título apagado e "Descartado". Sem novas chaves nem botões.
- **Já fazem assim:** Manus (web), Bevel (iOS), ClickUp (web), Zapier (web), Structured (iOS).
- **Arquivos:** `web/src/pages/Chat.tsx`, `web/src/pages/Chat.test.tsx`.

**CH2 · Dizer a tarefa e mostrar o tempo passando** · esforço S
- **Problema:** a conversa com o dono sempre usa o nível profundo, então a espera pode ser longa, mas o indicador é igual do primeiro ao último segundo. Aceitar uma proposta de cérebro roda a leitura inteira do site dentro do pedido, com o texto "Fazendo…" como único sinal: o dono não sabe se a Mira está trabalhando ou travou.
- **Mudança:** manter os pontinhos e "Pensando a fundo…". Depois de uns 8 s, somar um contador discreto ("· 12 s") num trecho escondido dos leitores de tela (`aria-hidden`), para a região de status não ser anunciada a cada segundo. No cartão ocupado, trocar "Fazendo…" pela tarefa nas palavras da Mira, com os mesmos pontinhos e contador: "Lendo seu site…" no cérebro, "Ativando a rotina…" na rotina. Nunca mostrar etapas que o servidor não informa.
- **Já fazem assim:** Notion (iOS), Gumloop (web), ChatGPT (iOS), Bevel (iOS), Unify (web).
- **Arquivos:** `web/src/pages/Chat.tsx`, `web/src/pages/Chat.test.tsx`.

**CH3 · Conectar sem sair da conversa** · esforço M
- **Problema:** "Ir para Conexões" é a única ação das propostas de conexão. Ela leva o dono para outra tela (ele perde a conversa), não deixa recusar, e o cartão continua dizendo "Ir para Conexões" depois de conectado.
- **Mudança:** tirar o formulário de conexão (`ConnectForm`) de `Connectors.tsx` para um componente próprio. Nas propostas de conexão, mostrar "Conectar {nome}", que abre a folha que já existe com esse formulário para a ferramenta da proposta, e "Agora não". Ao conectar, chamar a decisão de aceitar (o servidor já aceita propostas de conexão sem efeito extra). O cartão vira o recibo "✓ {nome} conectado", e o dono continua no chat.
- **Ordem:** fazer antes de CO2 e CO3, que mudam esse mesmo formulário; assim as melhorias valem no chat e em Conexões.
- **Já fazem assim:** ChatGPT (iOS), Grok Bot (iOS), Unify (web).
- **Arquivos:** `web/src/pages/Chat.tsx`, `web/src/pages/Connectors.tsx`, `web/src/components/ConnectForm.tsx` (novo, tirado de `Connectors.tsx`), `web/src/components/Sheet.tsx` (reaproveitado sem mudança), `web/src/pages/Chat.test.tsx`.

**CH4 · Decisão do tamanho do dedo, com uma linha do que está em jogo** · esforço S
- **Problema:** "Pode fazer", "Aprovar e ativar" e "Agora não" têm uns 36 px de altura, abaixo dos 44 px do MIRA_PRODUCT §2, num app feito para o celular. O cartão nunca diz se a ação pode ser desfeita, e o princípio de confiança pede que a Mira explique antes de agir.
- **Mudança:** abaixo de 640 px, o botão principal e "Agora não" viram duas pílulas iguais lado a lado (44 px de altura); no computador fica o par compacto atual. Acima dos botões, uma linha discreta por tipo de proposta, verdadeira hoje. Rotina: "Você pode pausar quando quiser em Rotinas." (Rotinas já tem a chave de pausa.) Cérebro: "Eu só leio o site, não mudo nada nele." Conexão: a mesma frase de Conexões sobre mudar as permissões ou desconectar quando quiser (a do bloco de CO3). Nenhum terceiro botão.
- **Já fazem assim:** ChatGPT (iOS) e Me+ (iOS), com pílulas grandes; Fidelity (iOS), que diz antes que dá para desfazer; ChatGPT (iOS), que avisa antes do passo que apaga.
- **Arquivos:** `web/src/pages/Chat.tsx`, `web/src/index.css`.

**CH5 · Desfazer o "Agora não"** · esforço M
- **Problema:** um toque em "Agora não" é definitivo: a API responde "Essa proposta já foi decidida." a qualquer segunda decisão. No celular, um toque errado perde a proposta, e o dono precisa pedir tudo de novo.
- **Mudança:** na linha do cartão descartado (CH1), um link de texto "Desfazer" reabre a proposta. O servidor aceita uma nova decisão, reabrir (`reopen`), só quando o estado atual é descartado; ela volta a pendente e fica registrada no Histórico. Rotinas aceitas não precisam de desfazer: elas são pausadas em Rotinas, pelo link de CH1.
- **Contrato:** a rota de decisão continua a mesma, com um valor novo; anotar no MIRA_PRODUCT §8 (Histórico) e §9 (API).
- **Já fazem assim:** Structured (iOS), Descript (web).
- **Arquivos:** `app/schemas/business.py`, `app/services/business/agent_service.py`, `app/api/business.py`, `app/tests/test_business_api.py`, `app/tests/test_activity_api.py`, `web/src/lib/api.ts`, `web/src/lib/store.tsx`, `web/src/pages/Chat.tsx`.

#### O que evitar

- Janelas de sucesso ou confete depois de uma ação (a janela de "enviado" do Dialpad, o "publicado" do Ferndesk com minutos poupados). Confirme dentro da conversa e nunca diga que poupou tempo sem poder provar.
- Nomes crus de ferramenta, comando ou integração na conversa (o comando técnico no cartão de aprovação do ChatGPT, o nome da ação no recibo do Zapier, o "servidor" técnico na folha do Grok Bot). O vocabulário da Mira proíbe esse jargão: descreva o efeito em português simples.
- Registros de pensamento passo a passo ou etapas inventadas (a lista de seis linhas do Bevel). O servidor não informa etapas; mostre no máximo uma linha verdadeira e o tempo.
- Um terceiro botão "sempre aprovar" em cada cartão (ChatGPT). A delegação já mora no modo "Mira cuida / Só sugerir"; fica uma decisão com dois botões.
- Assistentes de várias perguntas presos sobre a caixa, com "pergunta 1 de 4", anterior, pular e próxima, e selos de recomendado (Unify, Emergent, AirOps, Cofounder). A proposta da Mira é um sim ou não.
- Nomes ou seletores de modelo no chat (o menu de modelos do Unify, o nome de modelo no Plane). Ficam só os rótulos amigáveis do MIRA_PRODUCT §4.
- Painéis ao lado do chat com a lista do plano ou a "tela do computador" do agente (WRITER, Manus). Pesado demais para o dono no celular; tudo numa conversa só.
- Uma segunda cópia da proposta presa acima da caixa (ChatGPT, Unify). O cartão da Mira já fica logo acima da caixa, e a cópia só bagunçaria.
- Copiar visual ou texto de qualquer referência. Use os botões em pílula da Mira, os tons azul e verde, a Plus Jakarta Sans e a voz em primeira pessoa em pt-BR.

### 3.4 Conexões

Arquivos: `web/src/pages/Connectors.tsx` (com a folha de permissões) e o bloco "Conexões e permissões" de `web/src/pages/Privacy.tsx`.

#### O trabalho da tela

Mostrar de relance a quais ferramentas a Mira está ligada e o que ela pode fazer em cada uma. Deixar conectar a próxima ferramenta útil num passo calmo, que diz em palavras simples o que a Mira vai ler e fazer ali. E deixar mudar ou desligar essa permissão sem medo de quebrar nada.

#### Como a Mira está hoje

- Uma grade de seis cartões (uma coluna no celular, duas em telas um pouco maiores) na ordem do catálogo de `app/services/business/catalog.py`: Site e links, Google Maps, WhatsApp Business, Pagamentos, Gmail, Instagram.
- Cada cartão tem ícone colorido, nome, uma pílula verde "Conectado" quando ligado, descrição e um rodapé com "Alimenta: <camada>" ou o nível atual, mais um controle. O controle é um destes: "Conectar" (pílula escura); "Permissões" ao lado de um "Desconectar" vermelho, que desconecta na hora, sem confirmar e sem retorno; uma pílula "Pro" com cadeado que leva a /planos (WhatsApp e Pagamentos no Grátis); ou "Em breve" (Gmail, Instagram). No Grátis, só 2 dos 6 cartões têm ação. Uma nota de confiança fica no fim da página.
- "Conectar" e "Permissões" abrem uma folha (no celular, ela sobe de baixo) sempre com o título "Conectar <nome>", mesmo para uma ferramenta já conectada. Ela pergunta "O que eu posso fazer aqui?" e mostra as mesmas quatro opções para toda ferramenta (Só ler, Sugerir, Agir com aprovação, Agir sozinha), com dicas genéricas de `web/src/lib/permissions.ts` e o padrão do catálogo já marcado.
- O botão diz "Autorizar <nome>" ou "Salvar permissões", e uma nota diz que a autorização de verdade vem depois: hoje só guarda o nível. O servidor aceita qualquer nível para qualquer ferramenta.
- Em Privacidade, "Conexões e permissões" lista todas menos as "Em breve": o nível em verde ou "Não conectado" em cinza, e um link "Mudar em Conexões".

#### Referências

- **Notion** (web): janela para ligar o Slack à IA do Notion com só duas opções (ler e postar, marcada como recomendada; ou só ler), cada uma com uma frase concreta do que a IA pode fazer, e um botão de conectar. [Ver no Mobbin](https://mobbin.com/screens/e91c0e04-d5b9-474b-90f7-ecab1caf8200?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **ChatGPT** (iOS): janelinha acima da caixa perguntando como aprovar as ações: três níveis, cada um com uma linha de consequência; o mais amplo marcado como risco maior; a escolha atual com check. [Ver no Mobbin](https://mobbin.com/screens/ed8c87c3-8090-4fd2-8e63-9082d9531466?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Brex** (iOS): folha de ajustes do assistente. A linha da agenda do Google tem um benefício em uma linha e um botão de conectar; abaixo, uma chave de piloto automático descrita pelas ações concretas que o assistente faria. [Ver no Mobbin](https://mobbin.com/screens/52a1517b-59cc-4009-aa25-839ac2e54ef7?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Microsoft Copilot** (web): janela antes de ir para o Google Drive: três linhas com ícone dizem o que você ganha, que qualquer conta serve e que você continua no controle e pode desconectar quando quiser; o botão escuro nomeia o Google Drive, com ícone de link externo, e há um cancelar. [Ver no Mobbin](https://mobbin.com/screens/6941c359-9884-41c1-8d9e-526bb57cd3c1?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Motion** (web): página antes do pedido de permissão: lista agenda, e-mail e contatos, cada um com uma frase do que o app fará com o acesso, e um botão de continuar. [Ver no Mobbin](https://mobbin.com/screens/0c8f5852-5996-4614-ad84-59b20aed9fcf?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Rox** (web): integrações separadas em conectadas e não conectadas. Os cartões conectados têm selo verde, ajustes e uma linha com itens processados e a última sincronização; um aviso rápido confirma que o Gmail foi conectado. [Ver no Mobbin](https://mobbin.com/screens/2820d9c1-11bc-4134-9274-87035d73da60?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Apollo** (web): uma seção de integrações conectadas, com contagem, no topo; cada linha diz qual conta da empresa está ligada e tem desconectar; abaixo, as disponíveis, com sua contagem e botões de conectar. [Ver no Mobbin](https://mobbin.com/screens/e4e07047-5579-43e7-87f4-b61a25df1e46?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Mesh** (iOS): integrações conectadas no topo, cada linha com o e-mail da conta ligada e só um botão de menu; abaixo, todas as integrações, com ícones de adicionar. [Ver no Mobbin](https://mobbin.com/screens/04a6d577-ecc9-464e-a459-2d25e3c79f4a?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Fabric** (iOS): tela de conexões com uma linha explicando o que as fontes conectadas fazem; a linha do Google Drive mostra selo verde de ativo, a conta, abrir e um menu. Desconectar só aparece numa folha de ações, nunca na própria linha. [Ver no Mobbin](https://mobbin.com/screens/643743f6-b8d1-4b1f-bd3c-f83f4481ae76?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Claude** (iOS): folha de conectores; a linha do Microsoft 365 conectado se destaca, e o menu dela tem um único item vermelho de desconectar. [Ver no Mobbin](https://mobbin.com/screens/2ccb0028-620f-4977-a307-2e4b676f332e?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Bevel** (iOS): folha de ajustes da IA com um aviso rápido confirmando que a agenda foi desconectada; as agendas não conectadas aparecem como linhas tracejadas de adicionar, uma por provedor. [Ver no Mobbin](https://mobbin.com/screens/196816c7-c1ba-4acf-9c2d-c696b4599080?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Qatalog** (web): janela de conectores. Os disponíveis têm chaves; depois, uma única linha diz que um plano maior libera os de baixo, com um botão; os bloqueados vêm com as chaves desligadas e sem cadeado em cada linha. [Ver no Mobbin](https://mobbin.com/screens/2bfc91d8-e90f-401c-b6d6-4e4bc23765f9?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Mural** (web): as duas ferramentas bloqueadas ficam juntas numa caixa, sob um título de benefício, com um botão de subir de plano (que também se repete em cada cartão); as gratuitas vêm depois. [Ver no Mobbin](https://mobbin.com/screens/5f3230ad-e9ce-44af-8887-8c60b1bed978?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **How We Feel** (iOS): aceite de recursos de IA em frases curtas com título: a IA é opcional, quem processa os dados, o que é e o que não é compartilhado. Dois botões de largura total, ativar e recusar, com destaque parecido. [Ver no Mobbin](https://mobbin.com/screens/3ade9445-f0c7-4564-ab5f-f747468cf326?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

#### Padrões

- **As ferramentas conectadas aparecem primeiro, num grupo próprio**, separadas das que faltam conectar. *Rox (web), Apollo (web), Mesh (iOS).* Na Mira: dividir em "Conectadas" e "Para conectar", com as bloqueadas pelo Pro e as "Em breve" no fim. No Grátis, o dono vê na hora o que está ligado e o que fazer primeiro, e Privacidade pode usar a mesma divisão.
- **Uma ferramenta conectada mostra uma marca verde pequena e uma linha sobre a própria conexão** (qual conta ou espaço, ou quando sincronizou), não a descrição do produto de novo. *Rox (web), Apollo (web), Fabric (iOS), Mesh (iOS).* Na Mira: manter a pílula verde "Conectado". Quando houver autorização de verdade, usar essa linha para nomear o que está ligado (o número do WhatsApp, o endereço do site, o perfil no Maps). Só mostrar atualização que o servidor de fato registra. (Desde 2026-11-09 a pílula diz "Autorizado": conectar ainda só guarda a permissão, e "Conectado" volta quando a ligação for de verdade.)
- **Desconectar fica numa superfície secundária** (menu da linha, menu de contexto ou folha de ações), e não como segundo botão ao lado da ação principal. *Fabric (iOS), Claude (iOS), Mesh (iOS).* Na Mira: o "Desconectar" vermelho fica ao lado de "Permissões" e age na hora. Levar para dentro da folha, atrás da confirmação que já existe. A busca no iOS por confirmações de desconexão só trouxe telas de apagar conta (não citadas), então o passo de confirmar segue o `Confirm` que a Mira já usa em Privacidade.
- **Logo depois de conectar ou desconectar, uma confirmação curta diz o que aconteceu.** *Rox (web), Bevel (iOS).* Na Mira: hoje o único retorno é o selo aparecer ou sumir. Reaproveitar a linha de status que Privacidade já usa depois de exportar, por exemplo "WhatsApp desconectado. Não atendo mais por lá."
- **Antes de ir para o outro serviço, uma explicação curta diz o que o assistente vai usar ou fazer com cada acesso** e que a pessoa continua no controle; o botão principal nomeia para onde ela vai. *Microsoft Copilot (web), Motion (web).* Na Mira: a folha pergunta "O que eu posso fazer aqui?" e vai direto às opções. Pôr 2 a 3 linhas no topo: o que eu leio, o que eu faço, e que você muda ou desliga quando quiser. Com a autorização de verdade, o botão nomeia o destino e leva o ícone de link externo.
- **O acesso do assistente é escolhido por ferramenta, numa lista curta** em que cada opção é uma frase concreta sobre aquela ferramenta, e a mais ampla traz uma nota de risco. *Notion (web), ChatGPT (iOS), Brex (iOS).* Na Mira: trocar os quatro níveis genéricos pelos que fazem sentido em cada ferramenta, escritos como o que vai acontecer ali (no WhatsApp: a quem eu respondo e o que espera o seu ok), e dar a "Agir sozinha" uma linha calma de risco. O selo de "recomendado" no padrão só aparece num produto (Notion): é exemplo, não precedente.
- **Ferramentas bloqueadas por plano são explicadas uma vez, em grupo, com uma ação de subir de plano**, em vez de um cadeado em cada cartão. *Qatalog (web), Mural (web).* Na Mira: no Grátis, WhatsApp e Pagamentos mostram cada um sua pílula "Pro". Juntar sob uma linha que diz o que o Pro soma nesta tela, com um botão só para /planos; a linha some no Pro e no Studio.
- **O aceite de IA e de dados é escrito em poucas frases curtas com título** (o que é usado, para onde vai, que é opcional), com cancelar ou recusar tão visível quanto aceitar. *How We Feel (iOS), Microsoft Copilot (web).* Na Mira: trazer uma frase de "você no controle" para a folha, reaproveitar a frase correta de Privacidade sobre o que vai para o serviço de IA e manter "Cancelar" visível. Nunca afirmar o que o código não faz (MIRA_PRODUCT §8).

#### Mudanças propostas

**CO1 · Agrupar por estado: "Conectadas" e "Para conectar"** · esforço S
- **Problema:** os seis cartões dividem uma grade, na ordem do catálogo. No Grátis, só Site e links e Google Maps podem ser conectados, mas os outros quatro (dois com cadeado e dois "Em breve") têm o mesmo peso visual. A página não responde de relance "a que a Mira está ligada?" nem mostra um primeiro passo. Privacidade mistura níveis em verde com linhas cinza de "Não conectado".
- **Mudança:** um grupo "Conectadas" no topo, com um estado vazio que oferece um primeiro passo (por exemplo, "Comece pelo seu site"). Abaixo, "Para conectar", com as ferramentas que o dono pode ligar; as bloqueadas pelo Pro e as "Em breve" por último. Em Privacidade, listar só as conectadas, com o nível, e uma linha para o resto (por exemplo, "As outras ferramentas estão desligadas").
- **Já fazem assim:** Rox (web), Apollo (web), Mesh (iOS).
- **Arquivos:** `web/src/pages/Connectors.tsx`, `web/src/pages/Privacy.tsx`, `web/src/pages/Privacy.test.tsx`.

**CO2 · Uma folha de permissões feita para cada ferramenta** · esforço M
- **Problema:** o formulário mostra os quatro níveis para toda ferramenta, com as mesmas dicas abstratas. Site e links e Google Maps oferecem "Agir sozinha", e as opções do WhatsApp nunca dizem o que acontece com os clientes ou com as cobranças. O dono precisa deduzir sozinho a consequência de cada nível, e o servidor aceita qualquer nível para qualquer ferramenta.
- **Mudança:** Site e links e Google Maps ficam sem opções, só com uma frase de leitura ("Eu só leio daqui; nada muda no seu site ou perfil") e o botão de conectar. WhatsApp e Pagamentos mostram só os níveis que se aplicam, cada um escrito como o que acontece ali (por exemplo, WhatsApp, Agir com aprovação: a quem eu respondo e o que espera o seu ok). "Agir sozinha" ganha uma linha calma: "Eu envio sem esperar; tudo fica no Histórico". O catálogo informa os níveis permitidos, e o servidor recusa qualquer outro. O texto precisa bater com o que o agente faz de verdade.
- **Já fazem assim:** Notion (web), ChatGPT (iOS), Brex (iOS).
- **Arquivos:** `web/src/lib/permissions.ts`, `web/src/lib/types.ts`, `web/src/pages/Connectors.tsx`, `app/services/business/catalog.py`, `app/services/business/workspace_state.py`, `app/tests/test_business_api.py`.

**CO3 · A folha começa explicando, na voz da Mira** · esforço M
- **Problema:** a folha começa com "O que eu posso fazer aqui?" e vai direto às opções. O que a Mira vai ler naquela ferramenta, e a tranquilidade, só aparecem no texto do cartão e no fim da página, não na hora de autorizar. Quando a autorização de verdade chegar, o dono seria levado ao Google ou à Meta sem aviso.
- **Mudança:** abrir a folha com no máximo três linhas na voz da Mira: o que eu leio aqui (por exemplo, no Google Maps: endereço, horários, fotos e avaliações), o que faço com isso (qual camada do Cérebro alimenta) e "Você muda ou desliga quando quiser; tudo fica no Histórico". Esse bloco substitui a pergunta do topo e a nota de confiança do fim da página. Quando houver autorização de verdade, o botão principal nomeia o destino (por exemplo, "Continuar no Google", com ícone de link externo) e "Cancelar" continua visível.
- **Já fazem assim:** Microsoft Copilot (web), Motion (web), How We Feel (iOS).
- **Arquivos:** `web/src/pages/Connectors.tsx`, `web/src/lib/types.ts`, `app/services/business/catalog.py`, `app/services/business/workspace_state.py`.

**CO4 · Uma ação por cartão conectado; desconectar só com confirmação** · esforço S
- **Problema:** cada cartão conectado mostra "Permissões" e um "Desconectar" vermelho lado a lado. "Desconectar" age na hora, sem confirmação e sem retorno além de o selo sumir: é fácil tocar sem querer no celular, e quebra a regra de uma ação principal por tela. A folha ainda diz "Conectar <nome>" para uma ferramenta já conectada.
- **Mudança:** cada cartão conectado ganha uma ação só ("Ajustar", ou tocar no cartão), que abre a folha com o título "<nome> · Permissões". "Desconectar" vira um texto vermelho discreto no fim da folha, atrás do `web/src/components/Confirm.tsx` (reaproveitado sem mudança), por exemplo: "Desconectar o WhatsApp? Eu paro de atender por lá." Todo conectar, mudar ou desconectar termina com uma linha de status no cartão (`role=status`), como a confirmação de exportar em Privacidade.
- **Já fazem assim:** Fabric (iOS), Claude (iOS) e Mesh (iOS), com o desconectar fora da linha; Rox (web) e Bevel (iOS), com a confirmação curta depois.
- **Arquivos:** `web/src/pages/Connectors.tsx`.

**CO5 · Um convite só para o Pro, em vez de dois cadeados** · esforço S
- **Problema:** no Grátis, WhatsApp e Pagamentos mostram cada um uma pílula "Pro" com cadeado que pula para /planos, e esta tela nunca diz o que o Pro libera. As duas ferramentas mais valiosas parecem becos sem saída, duas vezes.
- **Mudança:** trocar as duas pílulas por uma linha discreta acima das bloqueadas, por exemplo "No Pro, eu também atendo no WhatsApp e cuido das cobranças", e um único botão "Conhecer o Pro" para /planos (com PN2, o link vira /planos?plano=pro). Os cartões bloqueados mantêm a descrição e perdem o botão próprio. A linha some no Pro e no Studio.
- **Já fazem assim:** Qatalog (web), Mural (web).
- **Arquivos:** `web/src/pages/Connectors.tsx`.

#### O que evitar

- Listas de permissões com caixinhas por operação para o dono marcar (criar, ler, atualizar e apagar no Base44, ou a longa lista de acessos da tela de aceite do próprio Google, vista no Rox, no Perplexity, no Mistral AI e no SchoolAI). A Mira oferece uma escolha por ferramenta, escrita em frases.
- Busca, filtros de categoria, abas e contadores feitos para centenas de integrações (Vanta, Oyster). Com seis ferramentas, dois grupos por estado bastam.
- Um "Desconectar" vermelho no próprio cartão, ou qualquer desconexão sem confirmar e sem dizer o que para.
- Botões de conectar apagados sem motivo (Cursor, Rox) e um cadeado repetido em cada cartão bloqueado.
- Reconstruir dentro da Mira a tela de aceite do provedor. Ela é do Google ou da Meta; a folha da Mira só prepara o dono, na voz e no visual da Mira.
- Telas de desenvolvedor para o dono: tabelas de ferramentas com nomes técnicos (Remote), limites, listas de permitidos e chaves de API (ElevenLabs, Cursor, StackAI), e palavras como token, webhook, OAuth ou escopo (o MIRA_PRODUCT §1 proíbe jargão).
- Promessas de confiança que o código não sustenta (tempo de guarda dos dados, criptografia, "nunca guardamos") e paredes de letra miúda. Só diga o que é verdade no código (MIRA_PRODUCT §8).
- Mais de uma opção marcada como "Recomendado", "Agir sozinha" como padrão em qualquer lugar, ou alertas assustadores. Uma linha calma de risco basta.
- Copiar texto, estilo de selo, ilustração ou layout de qualquer app. Adaptar os padrões à voz da Mira em primeira pessoa, aos tons azul e verde e à Plus Jakarta Sans.

### 3.5 Conversas

Arquivos: `web/src/pages/Conversations.tsx` (a lista de conversas com clientes e a vista que imita o WhatsApp, com o controle Mira/Você, a sugestão e o botão "Simular mensagem do cliente").

#### O trabalho da tela

Mostrar de relance que os clientes estão sendo atendidos. Apontar as poucas conversas que precisam do dono. Deixar o dono entrar com uma sugestão pronta e devolver a conversa para a Mira, sempre sabendo quem está falando com o cliente agora.

#### Como a Mira está hoje

- Lista: o título "Conversas" com "Eu atendo. Você assume quando quiser." e um aviso de demonstração com link para Conexões enquanto o WhatsApp está desligado. Cada linha tem avatar, nome, hora, a última mensagem, um contador verde de não lidas, uma etiqueta de controle ("Mira" verde ou "Você" âmbar) e uma de assunto (Agendamento, Cobrança, Dúvida). Não há filtro nem estado "precisa de você".
- Detalhe: uma moldura de celular de 380 px que imita o WhatsApp. O cabeçalho verde tem uma seta de voltar e ícones de vídeo e ligação que não fazem nada. Os balões enviados dizem "Mira" ou "Você", e os pontinhos de digitação dizem "Mira · <modelo>".
- Quem responde é controlado em três lugares, com três palavras: uma chave "Mira | Manual" acima do celular; "Eu estou respondendo esta conversa." com o botão "Assumir conversa" embaixo, enquanto a Mira responde; e um link "Devolver para a Mira" sob a caixa, no modo manual. Trocar não deixa rastro na conversa.
- No modo manual, quando o cliente espera, a Mira busca uma sugestão guardada. Ela aparece como um cartão inteiro clicável, "Minha sugestão: …". O toque copia o texto para o campo, mas o cartão fica, e não há como pedir outra.
- "Simular mensagem do cliente" aparece sob toda conversa, mesmo com o WhatsApp conectado. Com a Mira no controle, ele dispara uma resposta automática.
- No celular, lista e detalhe se alternam, e a moldura (altura mínima de 520 px) aparece dentro do celular de verdade, sob a barra do app e uma linha com voltar e a chave.
- Os contadores da barra inferior e da lateral somam as mensagens não lidas, inclusive as que a Mira já respondeu. Todo o estado das conversas vive no navegador (`web/src/lib/store.tsx`).

#### Referências

- **Pipedrive** (web): chat do lado do atendente. Primeiro o robô, que avisa que uma pessoa de vendas vai entrar; depois uma linha cinza centralizada diz que o atendente entrou, com a hora; as respostas humanas vêm com outro avatar, e linhas depois registram o contato criado e a conversa encerrada. O cabeçalho tem encerrar e o responsável, marcado como você. [Ver no Mobbin](https://mobbin.com/screens/dfbf7d0d-7d10-4dc1-a4e9-b97073166914?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **ManyChat** (web): caixa de entrada de automação. O cabeçalho da conversa tem um único controle de pausar a automação; a linha do tempo tem linhas centralizadas de eventos; a lista tem filtros curtos e uma faixa convidando a revisar como a IA está respondendo. [Ver no Mobbin](https://mobbin.com/screens/aa0a634a-ace6-4167-9886-cae3b11d1f76?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **GoDaddy** (web): conversas de pequena empresa, com filtros de estado, etiquetas e canais, um único botão de resolver no cabeçalho e um controle de "me ajude a responder" com IA dentro da caixa, ao lado de enviar. [Ver no Mobbin](https://mobbin.com/screens/81efa27a-ce72-44da-a2db-8c0e36d71ce2?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Intercom** (web): uma resposta escrita pela IA dentro da caixa, destacada, com aceitar, desfazer e tentar de novo numa barra acima. A navegação agrupa as conversas do agente de IA por resultado, e há uma faixa de teste no topo. [Ver no Mobbin](https://mobbin.com/screens/263e8cd0-fe59-4845-b7db-b0b6e957d292?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Quo** (web): caixa de mensagens de empresa com filtros de abertas, não lidas e sem resposta; as prévias trazem "nova" e "rascunho"; logo acima da caixa, um painel de IA lista três respostas para escolher. Tem também um painel do contato e um convite para subir de plano. [Ver no Mobbin](https://mobbin.com/screens/10ebeeef-e73b-448b-93af-23d0338d2653?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Plain** (web): caixa de suporte. As conversas ficam agrupadas sob "precisa de primeira resposta", com contagem; a resposta do agente de IA tem uma etiqueta de agente de IA ao lado do nome e avisa o cliente que a equipe vai acompanhar. [Ver no Mobbin](https://mobbin.com/screens/db1a5cad-1e3d-428f-ab61-35ca043e0dbc?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Zendesk** (web): uma página separada para simular um visitante e testar o robô fora da caixa real; nela, o robô avisa que vai passar para uma pessoa. [Ver no Mobbin](https://mobbin.com/screens/da27ab97-e2c3-4543-999b-dd09496e552b?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Zapier** (web): construtor de robô de conversa. O chat de teste roda numa prévia com recomeçar, separado da aba de conversas. [Ver no Mobbin](https://mobbin.com/screens/e69d3b22-c8c7-4f62-8e31-820182a1cc52?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Ro** (iOS): só pela estrutura (mensagens do lado do paciente). O cartão de cada conversa tem uma etiqueta de estado em linguagem simples dizendo que nenhuma ação é necessária. [Ver no Mobbin](https://mobbin.com/screens/56bddd42-9d5e-4e2f-99f1-d0b08849ec3c?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Bolt Food** (iOS): só pela estrutura (suporte do lado do cliente). Abas de abertas e encerradas, e cada conversa com uma única etiqueta de "em andamento". [Ver no Mobbin](https://mobbin.com/screens/b320f8b5-88bb-4904-b71b-824c76380f20?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **WhatsApp** (iOS): só pela estrutura (lista de conversas pessoais). Uma fileira de filtros, alguns com contagem, acima da lista, com contadores verdes por linha e na aba. [Ver no Mobbin](https://mobbin.com/screens/dbb6d845-264e-41ff-a08f-354730434791?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **MyDyson** (iOS): só pela estrutura (suporte do lado do cliente). Uma linha centralizada diz que o assistente entrou, com a hora; ele avisa que passa para um especialista se não conseguir ajudar. [Ver no Mobbin](https://mobbin.com/screens/86b95432-246b-46e8-ae7a-cb206cf1fc45?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Bolt** (iOS): só pela estrutura (conversa entre passageiro e motorista). O chat ocupa a tela sob um cabeçalho só (fechar, avatar, nome, subtítulo curto, ligar); uma fileira de respostas sugeridas, com rótulo, fica logo acima da caixa. [Ver no Mobbin](https://mobbin.com/screens/371ce83e-ec3b-4268-92f2-2fb17a3afcf2?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Airalo** (iOS): suporte com IA do lado do cliente, em tela cheia sob um cabeçalho com fechar; as mensagens da IA mostram o nome do agente acima do balão e um rodapé de "gerado por IA" dentro dele. [Ver no Mobbin](https://mobbin.com/screens/5f5c8b19-31f7-42c8-ae16-5b3239f7a9be?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

#### Padrões

- **Mudanças de estado ficam escritas na conversa**, como uma linha centralizada e apagada, com a hora (alguém entrou, a conversa foi encerrada, uma automação rodou). *Pipedrive (web), ManyChat (web), MyDyson (iOS).* Na Mira: ao trocar o controle, uma linha só para o dono, no estilo da pílula "Hoje": "Você assumiu a conversa · 14:02" / "A Mira voltou a responder · 14:10". Isso torna visível, na hora, a promessa do Histórico.
- **O controle de quem cuida aparece uma vez, no cabeçalho da conversa**, ao lado do nome do contato: um estado e uma ação. *ManyChat (web), Pipedrive (web), GoDaddy (web).* Na Mira: trocar os três controles por um no cabeçalho, com as mesmas palavras da lista.
- **Cada conversa tem um estado curto, pensado em torno de alguém precisar agir.** *Ro (iOS), Bolt Food (iOS), Plain (web), Quo (web).* Na Mira: um estado por linha ("Precisa de você", "Mira cuidando", "Você respondeu") em vez de duas etiquetas; o assunto vira texto apagado.
- **Uma única fileira fina de filtros, alguns com contagem, acima da lista.** *WhatsApp (iOS), Quo (web), ManyChat (web).* Na Mira: só dois, "Todas" e "Precisam de você (n)". Sem pastas, ordenação ou filtro de canal.
- **A ajuda da IA para responder fica na caixa de mensagem, e quem aperta enviar é a pessoa.** *Intercom (web), Quo (web), GoDaddy (web), Bolt (iOS).* Na Mira: manter uma sugestão logo acima da caixa, mas com verbos claros ("Usar", "Outra"), recolhida depois do uso, e nunca enviar sozinha.
- **Mensagens escritas pela IA têm um pequeno rótulo de remetente no balão.** *Plain (web), Airalo (iOS).* Na Mira: os balões já dizem "Mira" ou "Você", o que esses produtos confirmam. Manter, e usar exatamente as mesmas duas palavras na lista e no cabeçalho (sai "Manual").
- **O robô avisa o cliente quando uma pessoa vai assumir.** *Pipedrive (web), Zendesk (web), Plain (web), MyDyson (iOS).* Na Mira: é comportamento, não tela nova. Quando uma conversa passa a "Precisa de você", a última mensagem da Mira deve avisar o cliente que o dono vai responder, para o estado da lista bater com o que o cliente ouviu.
- **O teste do robô acontece numa prévia ou página separada, não na caixa real.** *Zendesk (web), Zapier (web).* Na Mira: "Simular mensagem do cliente" só no modo demonstração, com rótulo de teste.
- **No celular, a conversa ocupa a tela sob um único cabeçalho** (voltar ou fechar, avatar, nome, subtítulo curto). *Bolt (iOS), Airalo (iOS).* Na Mira: no app, tirar a moldura de celular de dentro do celular; o subtítulo pode dizer "Mira respondendo" / "Você respondendo".

#### Mudanças propostas

**CV1 · "Precisa de você" é o único estado que chama atenção** · esforço M
- **Problema:** cada linha empilha duas etiquetas e um contador, mas nada marca o caso que importa: o dono assumiu e o cliente ainda espera. O contador da barra soma toda mensagem de cliente não lida, inclusive as que a Mira já respondeu. O dono é chamado por trabalho já resolvido e pode perder quem espera por ele, contra a promessa de calma e simplicidade.
- **Mudança:** trocar as duas etiquetas por uma linha de estado por conversa, com dados que já existem: "Precisa de você" (ponto âmbar) quando o controle é do dono e há mensagem do cliente esperando (controle `human` e `waitingMessage(c)`); "Mira respondendo…" enquanto ela responde (`replying[c.id]`); "Mira cuidando" quando o controle é dela (`agent`); senão, "Você respondeu". O assunto vira texto apagado depois do estado (· Cobrança). Acima da lista, só dois filtros: "Todas" e "Precisam de você (n)". Os contadores da barra inferior e da lateral passam a contar as conversas que precisam do dono, não as mensagens não lidas.
- **Já fazem assim:** Ro (iOS, estrutura), Bolt Food (iOS, estrutura), Plain (web), Quo (web), WhatsApp (iOS, estrutura).
- **Arquivos:** `web/src/pages/Conversations.tsx`, `web/src/lib/assist.ts`, `web/src/components/BottomNav.tsx`, `web/src/components/Sidebar.tsx`, `web/src/components/BottomNav.test.tsx`.

**CV2 · Um só controle de quem responde, no cabeçalho** · esforço M
- **Problema:** um único liga/desliga tem três controles e três nomes: a chave "Mira | Manual" acima do celular, "Assumir conversa" embaixo e "Devolver para a Mira" sob a caixa, enquanto a lista diz "Você". Trocar não deixa rastro na conversa, embora a Mira prometa registrar tudo (princípio 3, "Confiança visível").
- **Mudança:** no cabeçalho, "A Mira está respondendo" com o botão "Assumir", ou "Você está respondendo" com o botão "Devolver para a Mira". Apagar a chave "Mira | Manual" e o botão e o link de baixo. A caixa de mensagem só aparece quando é "Você" quem responde. No store, `setControl` acrescenta uma mensagem de evento só para o dono (um tipo novo de `PhoneMessage` em `types.ts`), centralizada como a pílula "Hoje": "Você assumiu a conversa · 14:02" / "A Mira voltou a responder · 14:10".
- **Já fazem assim:** ManyChat (web), Pipedrive (web), GoDaddy (web), MyDyson (iOS, estrutura).
- **Arquivos:** `web/src/pages/Conversations.tsx`, `web/src/lib/types.ts`, `web/src/lib/store.tsx`.

**CV3 · A sugestão diz o que faz** · esforço S
- **Problema:** no modo manual, a sugestão é um cartão inteiro clicável, sem verbo ("Minha sugestão: …"). O toque copia o texto para o campo, mas o cartão fica, e o mesmo texto aparece duas vezes. Fica guardada uma resposta por mensagem do cliente (`replyFor`), então o dono não pode pedir outra nem dispensar.
- **Mudança:** rótulo "Sugestão da Mira", o texto completo e dois botões de texto. "Usar" põe o texto na caixa, foca com o cursor no fim e esconde o cartão. "Outra" pede de novo e substitui a resposta guardada em `replyFor`, para que um "Devolver para a Mira" depois envie a versão que o dono viu por último. Nunca enviar no toque; quem aperta Enviar é o dono.
- **Já fazem assim:** Intercom (web), Quo (web), GoDaddy (web), Bolt (iOS, estrutura).
- **Arquivos:** `web/src/pages/Conversations.tsx`, `web/src/lib/store.tsx`.

**CV4 · No celular, a conversa em tela cheia** · esforço M
- **Problema:** abaixo de 768 px, o detalhe desenha uma moldura de celular de 380 px, com entalhe, dentro do celular do dono. A barra do app, a linha de voltar com a chave e o cabeçalho falso do WhatsApp empilham três cabeçalhos antes da primeira mensagem. A segunda seta de voltar e os ícones de vídeo e ligação parecem tocáveis e não fazem nada. A altura mínima de 520 px empurra a caixa e o simulador para fora da tela em celulares pequenos.
- **Mudança:** abaixo de 768 px, um cabeçalho fixo nas cores da Mira: voltar, avatar, nome, um subtítulo ("Mira respondendo" / "Você respondendo") e a ação única de CV2. Depois a conversa, e a caixa presa acima da barra inferior, respeitando a área segura da tela. A moldura fica só de 768 px para cima, como vitrine de "como o cliente vê". Tirar também ali a seta decorativa e os ícones de vídeo e ligação.
- **Já fazem assim:** Bolt (iOS, estrutura), Airalo (iOS).
- **Arquivos:** `web/src/pages/Conversations.tsx`, `web/src/components/AppLayout.tsx`, `web/src/index.css`.

**CV5 · Simulador só no modo demonstração** · esforço S
- **Problema:** o simulador aparece sob toda conversa, mesmo com o WhatsApp conectado. Na conversa de um cliente real, ele injetaria uma mensagem falsa do cliente e, com a Mira no controle, `receiveFromCustomer` dispararia uma resposta automática. Uma ferramenta de demonstração vai parar na caixa de verdade.
- **Mudança:** mostrar "Simular mensagem do cliente" só enquanto o WhatsApp não está conectado (a mesma condição do aviso "Exemplo de demonstração"), com rótulo de teste, por exemplo "Testar: simular mensagem de cliente". Passar `whatsappOn` para `PhoneView`.
- **Já fazem assim:** Zendesk (web), Zapier (web).
- **Arquivos:** `web/src/pages/Conversations.tsx`.

#### O que evitar

- Árvores de pastas de central de atendimento e listas longas de estados (as etapas de resposta na navegação do Plain; as pastas por resultado, as caixas de equipe e as visões do Intercom). A Mira tem uma caixa e no máximo dois filtros.
- Painéis ao lado do chat com dados do contato, sistema de clientes, chamados ou um "copiloto" (Intercom, Quo, Pipedrive). A conversa continua sendo a única coluna.
- Vários rascunhos de IA de uma vez ou menus de reescrever o tom (o Quo mostra três opções; o Intercom oferece reescritas de tom). Uma sugestão mais "Outra" basta.
- Registrar cada passo de automação no chat (o ManyChat registra palavras-chave e automações disparadas). Registre só as passagens de controle que importam ao dono.
- Faixas de teste e de venda acima da caixa (Intercom, Quo, Pipedrive). O convite de plano fica em Planos.
- Nomes diferentes para o mesmo estado ("Manual", "Você", "Assumir") ou o controle em mais de um lugar.
- Ícones decorativos que parecem tocáveis, como a seta falsa e os ícones de vídeo e ligação na moldura.
- Contadores que somam mensagens que a Mira já respondeu.
- Jargão de atendimento na tela, em inglês ou traduzido: roteado, abandonado, não atribuído, SLA, copiloto, resposta pronta.
- Enviar uma sugestão com um toque só. O dono sempre aperta Enviar.
- Copiar cores, rótulos ou textos dos produtos citados. Adaptar só a estrutura, nas cores e na voz em primeira pessoa da Mira.

### 3.6 Rotinas e Cérebro

Arquivos: `web/src/pages/Automations.tsx` (Rotinas) e `web/src/pages/Brain.tsx` (Cérebro).

#### O trabalho da tela

Rotinas: mostrar de relance quais rotinas estão funcionando, quando cada uma roda e se alguma travou; deixar pausar, e começar uma nova pedindo no chat. Cérebro: mostrar o que a Mira sabe da empresa, de onde aprendeu e o que ainda falta; deixar o dono corrigir ou tirar um fato errado num toque, sem nada para configurar.

#### Como a Mira está hoje

- Rotinas: cabeçalho, um cartão de convite ao Pro para quem não é Pro, uma caixa de mensagem compacta que abre um chat novo com o texto digitado e as linhas de rotina. Cada linha tem um ícone de raio (verde ou cinza), título, descrição, uma linha com relógio, agenda em texto livre, canal e a palavra "Ativa" ou "Pausada" (que repete o que a chave já mostra), e a chave.
- Vazio: um cartão tracejado "Nenhuma rotina ainda" com dois exemplos entre aspas, que o dono precisa redigitar.
- No servidor, `GET /automations` devolve só id, título, descrição, agenda, canal e ativa. Não há histórico de execuções, nem última ou próxima execução, e não há como apagar uma rotina (só ligar e desligar).
- **Importante:** hoje nada no servidor executa as rotinas (o agendador não tem código de rotina). E o canal só é conferido quando a proposta é aceita (`agent_service.py`), então uma rotina continua "Ativa" depois que o WhatsApp dela foi desligado. Uma rotina pausada gera um aviso de informação.
- Cérebro: título com o nome da empresa e "% completo" no cabeçalho (cada camada conta até 5 fatos, com meta fixa de 5). Abaixo, uma caixa de link já preenchida com o site e o botão "Ler e aprender", com mensagem de sucesso ou erro. Depois, 5 cartões numerados de camada, cada um com ícone, título, contagem, descrição, barra de progresso e os fatos como etiquetas fixas, ou o texto genérico "Ainda vazio. Conecte uma ferramenta ou converse comigo."
- O banco já guarda a origem de cada fato (site, agente, conexão) e a data, mas `GET /brain` devolve só textos. Não há rota para editar ou apagar um fato.

#### Referências

- **Unify** (web): lista de pedidos agendados à IA. Cada cartão tem título, descrição de 2 linhas, uma etiqueta verde de agenda e o texto da próxima execução ("daqui a 11 horas"), mais rodar agora, chave e menu. Abaixo, modelos prontos, cada um com a agenda e um botão de adicionar. [Ver no Mobbin](https://mobbin.com/screens/58146126-0360-4bd4-8bb1-9a9f09734456?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Emergent** (web): aba de tarefas de um agente, com uma linha "a seguir" (título, propósito em uma linha, etiquetas do próximo horário e da repetição, chave). Ao abrir, um painel com o total de execuções e o histórico: sucesso, horário e a mensagem que foi enviada de verdade. [Ver no Mobbin](https://mobbin.com/screens/8ff17900-8340-41a4-a90d-3510fe14bc94?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Grok** (web): o cartão da tarefa mostra a agenda com ícone de repetição, um resumo de uma linha do último resultado e o tempo relativo ("há 16 horas"); modelos prontos embaixo, e um aviso rápido confirma o arquivamento. [Ver no Mobbin](https://mobbin.com/screens/83c6a6f4-9a04-43d8-a2af-f1eae69e9eee?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Google Gemini** (web): ações agendadas. Modelos prontos com ícone, descrição curta e "+" acima das ações da pessoa; cada ação tem a agenda acima do título, o pedido cortado, chave e menu, com um botão de nova ação. [Ver no Mobbin](https://mobbin.com/screens/f13a48f5-294f-4c84-8c65-ed3468e8c145?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Manus** (iOS): folha de tarefas agendadas no celular, com troca entre agendadas e concluídas. Cada cartão tem o título com a chave à direita, descrição de 2 linhas e, depois de uma divisória, a data e a hora da próxima execução. [Ver no Mobbin](https://mobbin.com/screens/bd788ad2-c92e-4c41-9003-ae2f69a5cf62?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Perplexity** (iOS), tarefas: uma tarefa recorrente mostra o pedido e a agenda com ícone de repetição (semanal, terça às 13h). O toque abre uma folha com só três ações: editar, pausar e apagar. [Ver no Mobbin](https://mobbin.com/screens/0db3407a-0a1c-4d29-8759-712859b7132d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Mintlify** (web): lista de automações de um produto de documentação, citada pela estrutura: o nome tem "rodou agora" embaixo e uma etiqueta âmbar de "rodando" na linha. [Ver no Mobbin](https://mobbin.com/screens/919845de-7cb0-447b-a10d-18ba6a933ee4?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Contractbook** (web): automações de um sistema para empresas, com cartões recomendados escritos como "quando X, então Y" e um único botão de usar. Ao abrir uma automação, um painel lateral de atividade lista as execuções com sucesso e o horário. [Ver no Mobbin](https://mobbin.com/screens/dd770353-58d5-4aaa-9272-97469108166c?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Perplexity** (iOS), memórias: cada memória é uma frase simples sob um rótulo pequeno com categoria e data; o menu de cada uma abre apagar. [Ver no Mobbin](https://mobbin.com/screens/9da0306d-58e7-4c44-aa67-1537d44b2e7e?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Oura** (iOS): memórias de um conselheiro de IA num app de saúde (fora do ramo da Mira, citado pela estrutura): uma frase por memória, com data e lixeira, e um botão de apagar tudo com explicação no fim. [Ver no Mobbin](https://mobbin.com/screens/f5728230-f84a-40ac-aa8e-48b9238e1ae5?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Klaviyo** (web): conteúdo de um agente de IA para clientes: uma tabela de fontes com o estado em palavras, o tipo e a data de atualização. Abrir um trecho mostra um painel com o conteúdo num campo editável, o estado e as datas. [Ver no Mobbin](https://mobbin.com/screens/458a708b-4eb8-4be6-af78-340ddd077bf1?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Plain** (web), fluxo de adicionar conhecimento: a página do agente diz que o conhecimento dele é limitado e lista cada área que falta, cada uma com um botão. Depois de adicionar um site, cada fonte mostra um check verde, quem adicionou e quando foi lida pela última vez. [Ver no Mobbin](https://mobbin.com/flows/e56551ff-9b62-4741-9bc7-1d598d3f03c2?tab=screens&utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Gorgias** (web): visão geral de um agente de suporte com um bloco de configuração que diz quantas tarefas faltam e mostra cartões com cada próximo passo, marcados como básico ou recomendado. Os números do topo não interessam à Mira. [Ver no Mobbin](https://mobbin.com/screens/b4ea2550-c45e-4185-a4e5-f1bc6434f367?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Chatbase** (web): a fonte "site" de um agente: um campo de endereço que busca os links; cada link mostra a última leitura e quantos links tem, com selo de novo. Um painel lateral mostra uma cota de tamanho e um passo de "retreinar o agente", que a Mira deve evitar. [Ver no Mobbin](https://mobbin.com/screens/fec11484-4a78-4816-937e-abb0e35c7027?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

#### Padrões

- **A agenda em palavras na linha, com a chave liga/desliga na ponta como único controle.** *Google Gemini (web), Unify (web), Emergent (web), Manus (iOS).* Na Mira: já é assim (relógio, agenda e chave). Manter, sem somar colunas ou filtros. A palavra "Ativa"/"Pausada" só repete a chave, então esse espaço pode levar um estado útil.
- **A próxima execução como horário concreto, não como palavra de estado.** *Unify (web), Emergent (web), Manus (iOS).* Na Mira: quando as agendas forem estruturadas, a linha pode dizer "Próxima: dia 5, às 9h". Até lá, manter o texto da agenda e nunca inventar uma próxima execução.
- **O último resultado resumido na linha, com tempo relativo.** *Grok (web), Mintlify (web).* Na Mira: quando as rotinas registrarem execuções, a linha diz o que aconteceu por último ("Ontem, 9h · lembrei 3 clientes"). Hoje não dá para mostrar nada, porque nada roda ainda.
- **Tocar num item agendado abre o histórico dele e poucas ações.** *Emergent (web), Contractbook (web), Perplexity (iOS).* Na Mira: reaproveitar a folha (`Sheet.tsx`; no celular ela sobe de baixo, no computador é um cartão) para "O que eu fiz", um link para a conversa em que a rotina foi combinada, e Pausar e Apagar.
- **Rotinas prontas em cartões que mostram a agenda e começam com um toque.** *Unify (web), Grok (web), Google Gemini (web), Contractbook (web).* Na Mira: trocar os exemplos entre aspas do vazio por até 3 cartões que abrem o chat já com o pedido, para a Mira propor e o dono aprovar.
- **Cada coisa que a IA sabe é uma frase simples, com sua própria ação de tirar ou corrigir.** *Perplexity (iOS), Oura (iOS), Klaviyo (web).* Na Mira: as etiquetas de fato ficam tocáveis e abrem uma folha com Corrigir e Apagar; a etiqueta em si não muda.
- **De onde e quando veio o conhecimento aparece junto dele.** *Perplexity (iOS), Oura (iOS), Plain (web), Chatbase (web), Klaviyo (web).* Na Mira: origem e data dentro da folha do fato ("Do seu site · 3 nov", "Você me contou no chat"), não em cada etiqueta. Depois de uma leitura, "Li seu site em …" no lugar da caixa de link.
- **A prontidão é dita como as próximas peças que faltam, cada uma com exatamente um botão.** *Plain (web), Gorgias (web).* Na Mira: sob o %, uma linha com a camada mais vazia e a ação dela. O texto genérico de cada camada vazia vira a ação daquela camada (ler o site, conectar o WhatsApp, conectar pagamentos, me contar, criar rotina).
- **Um campo de link é o jeito principal de alimentar a IA, e cada fonte depois mostra um estado curto em palavras.** *Chatbase (web), Plain (web), Klaviyo (web).* Na Mira: manter "Ler e aprender" como a entrada única; depois de lido, recolher para uma linha de estado com "Ler de novo".

#### Mudanças propostas

**RC1 · Rotinas: uma linha de estado honesta** · esforço M
- **Problema:** a linha mostra um "Ativa" verde mesmo quando o canal da rotina foi desligado depois da aprovação. O canal só é conferido quando a proposta é aceita (`agent_service.py`), e `GET /automations` não tem dados de execução, porque nada executa as rotinas. O dono não consegue saber se uma rotina funciona, e a palavra só repete a chave.
- **Mudança:** trocar "Ativa"/"Pausada" por UMA linha de estado por rotina, escolhida por prioridade. (1) Parada: "Parada: o WhatsApp está desligado", com um link "Ligar" para /conexoes e o ícone em cinza. (2) Quando as execuções forem registradas, o último resultado: "Ontem, 9h · lembrei 3 clientes". (3) Senão, a agenda, como hoje. Nunca duas ao mesmo tempo; a chave continua sendo o único controle.
- **Já fazem assim:** Mintlify (web) e Grok (web), com o último resultado na linha; Unify (web) e Emergent (web), com a próxima execução na linha; Plain (web), com o que falta dito em palavras e um botão.
- **Arquivos:** `web/src/pages/Automations.tsx`, `web/src/lib/types.ts`, `app/services/business/workspace_state.py` (em `automations()`, somar `blockedBy` usando `required_connector_for_channel` e `connected_ids`). Só na fase do último resultado: `app/models/business_brain.py` e uma nova migração em `alembic/versions` (`last_run_at`, `last_result`).

**RC2 · Rotinas: vazio com rotinas prontas para tocar** · esforço S
- **Problema:** o vazio manda o dono digitar os exemplos na caixa de cima. No celular, isso é redigitar um texto que já está na tela, e os exemplos são os mesmos, seja qual for o canal conectado.
- **Mudança:** trocar os dois exemplos por até 3 cartões tocáveis, com título e agenda em palavras, por exemplo "Cobrar quem atrasou · todo dia 5" e "Lembrar o cliente 1 dia antes". O toque faz o que a caixa já faz (`navigate('/chat/novo', { state: { text } })`): a Mira propõe e o dono aprova. Escolher os 3 pelos canais conectados e mostrá-los só enquanto a lista está vazia. A aba Rotinas vazia do Início usa o mesmo toque (IN5).
- **Já fazem assim:** Unify (web), Grok (web), Google Gemini (web), Contractbook (web).
- **Arquivos:** `web/src/pages/Automations.tsx`, `web/src/lib/seed.ts` (lugar opcional para a lista de sugestões).

**RC3 · Rotinas: tocar na linha mostra o que ela fez** · esforço L
- **Problema:** as linhas são becos sem saída. Não há onde ver o que a rotina fez ou onde foi combinada, nem como removê-la (a API só tem ligar e desligar, não tem apagar). Isso quebra a promessa de que tudo fica registrado e visível.
- **Mudança:** tocar na linha (não na chave) abre a folha que já existe, com quatro partes: uma frase de descrição; "O que eu fiz", com as últimas 5 execuções em frases com horário; "Ver a conversa em que combinamos" (o campo `source_message_id` já existe); e duas ações, "Pausar" e "Apagar" (com confirmação). Entregar primeiro o link da conversa com Pausar e Apagar, e somar "O que eu fiz" quando as execuções forem registradas.
- **Contrato:** rotas novas no MIRA_PRODUCT §9; "rotina apagada" entra na lista do Histórico do §8.
- **Já fazem assim:** Emergent (web), Contractbook (web), Perplexity (iOS).
- **Arquivos:** `web/src/pages/Automations.tsx`, `web/src/components/Sheet.tsx` (reaproveitado como está), `web/src/components/Confirm.tsx` (reaproveitado), `web/src/lib/api.ts`, `web/src/lib/types.ts`, `web/src/lib/store.tsx`, `app/api/business.py` (`DELETE /automations/{id}`, `GET /automations/{id}/runs`), `app/services/business/workspace_state.py`, `app/models/business_brain.py` e uma nova migração em `alembic/versions` (tabela de execuções), `docs/MIRA_PRODUCT.md` (§9, contrato da API).

**RC4 · Cérebro: cada fato com origem, Corrigir e Apagar** · esforço M
- **Problema:** os fatos são etiquetas só de leitura. Se a Mira leu um preço velho ou um horário errado no site, o dono não consegue corrigir no Cérebro, o que vai contra "Confiança visível" e "Nunca inventa fatos". O banco já guarda origem e data, mas `GET /brain` devolve só textos, e não há rota para editar ou apagar um fato.
- **Mudança:** cada etiqueta de fato fica tocável e abre uma folha pequena com: a frase; onde e quando a Mira aprendeu ("Do seu site · 3 nov", "Você me contou no chat", "Do Google Maps", a partir da origem e da data guardadas); e duas ações, "Corrigir" (edição ali mesmo, salva na hora e registrada no Histórico) e "Apagar" (com confirmação). As etiquetas continuam iguais; os detalhes ficam só na folha.
- **Contrato:** rotas novas no MIRA_PRODUCT §9; fato corrigido ou apagado entra no Histórico (§8).
- **Já fazem assim:** Perplexity (iOS), Oura (iOS), Klaviyo (web).
- **Arquivos:** `web/src/pages/Brain.tsx`, `web/src/components/Sheet.tsx`, `web/src/components/Confirm.tsx`, `web/src/lib/types.ts`, `web/src/lib/api.ts`, `web/src/lib/store.tsx`, `app/services/business/workspace_state.py` (em `brain_layers`, somar uma lista paralela de itens com id, texto, origem e data, e manter `facts` como lista de textos, para `agent.ts`, `Privacy.tsx`, `brain_lines`, carrosséis e sugestões de resposta continuarem funcionando), `app/api/business.py` (`PATCH` e `DELETE /brain/facts/{id}`), `app/schemas/business.py`, `app/services/business/activity.py`, `docs/MIRA_PRODUCT.md` (§9, contrato da API).

**RC5 · Cérebro: dizer o que falta, em vez de cinco barras** · esforço S
- **Problema:** "62% completo" e cinco barras, com uma meta fixa de 5 fatos por camada, dizem quanto, mas não o que fazer. Uma camada com 5 fatos triviais aparece cheia. A caixa de link continua aberta e preenchida com o mesmo site depois da leitura, então o dono não percebe que a Mira já leu.
- **Mudança:** tirar as cinco barras de progresso das camadas. Manter o % no cabeçalho e somar UMA linha abaixo dele com a camada mais vazia e sua ação única: "Ainda não sei seus horários · Me contar" abre o chat já preenchido; "Financeiro vazio · Conectar pagamentos" abre /conexoes. O "Ainda vazio…" genérico de cada camada vazia vira a ação daquela camada. Depois da leitura, a caixa de link recolhe para "Li seu site em 3 nov · Ler de novo".
- **Já fazem assim:** Plain (web), Gorgias (web), Chatbase (web).
- **Arquivos:** `web/src/pages/Brain.tsx`, `web/src/lib/store.tsx` (as conexões já são carregadas), `web/src/lib/types.ts`, `app/services/business/workspace_state.py` (`siteReadAt` = o fato mais novo com origem "site"), `app/api/business.py`.

#### O que evitar

- Painéis de execução com números, identificadores, tempo de resposta, créditos ou taxa de falha (n8n, Attio e StackAI): jargão e densidade, contra o princípio 1.
- Tabelas densas de rotinas, com colunas que ordenam, responsável, pastas, apps e "última alteração" (Zapier, Copy.ai). Uma pequena empresa tem poucas rotinas, e os cartões atuais bastam.
- Sintaxe de regra como rótulo principal (as frases em estilo de código do Trello). Mantenha título simples e agenda em pt-BR.
- Barras de filtro (categoria, agenda, criado por, execuções) numa lista curta (Fireflies).
- Janelas de importar site que mostram profundidade de leitura, tipo de raspagem ou alcance de subpáginas (Relevance AI e WRITER). Fica o campo de link único.
- Um passo de "retreinar o agente", cotas em KB ou MB, ou palavras como "processando" e "sincronizando" (Chatbase, Relevance AI). Uma correção vale na hora e é dita na voz da Mira ("Aprendi").
- Etiquetas, visibilidade e colunas de "adicionado por" no conhecimento (Jasper). Há um dono só.
- Um botão de "apagar todas as memórias" no Cérebro (Oura, Booking.com). Apagar dados já mora em Privacidade e segurança.
- Agenda, próxima execução, última execução e etiqueta de estado na mesma linha. Mostre uma linha de estado só.
- Valores de "última" ou "próxima execução" de mentira antes de as rotinas rodarem de verdade: isso quebraria o "Nunca inventa fatos".
- Um botão de "rodar agora" em cada linha (Unify). Se for mesmo necessário, ele fica dentro da folha de detalhe.
- Rótulos de categoria ou datas em cada etiqueta de fato. Etiquetas limpas; os detalhes só na folha do fato.

### 3.7 Criar

Arquivos: `web/src/pages/Create.tsx` e `web/src/components/carousel/*` (a tela de carrosséis do Studio).

#### O trabalho da tela

Levar um dono ocupado de uma ideia de uma linha a um carrossel pronto para o Instagram (lâminas 4:5 e uma legenda com hashtags) que soe como a empresa dele. Deixar conferir e ajustar em segundos e levar tudo para o celular para postar. Para quem não tem o Studio, mostrar o que o Studio faria por ele e dar um caminho claro para ter.

#### Como a Mira está hoje

- No Studio: o cabeçalho "Criar" e um cartão de formulário com cinco partes: (1) o tema, em 3 linhas, com o mesmo exemplo para toda empresa ("Ex.: 5 dicas para cuidar do sorriso"), a dica "Eu uso o que já sei da sua empresa" e um contador 0/300; (2) Objetivo: Vender, Ensinar ou Engajar (padrão Ensinar); (3) Lâminas, de 3 a 10 (padrão 7); (4) Estilo: Mira, Claro ou Noite; (5) o botão "Criar carrossel".
- Gerando: o formulário trava e aparecem embaixo 3 cartões 4:5 pulsando, a pílula do modo de IA e "Pode levar um minutinho".
- O resultado abre no editor (/criar?c=id): "Novo carrossel", o estado do salvamento automático, o título e um visualizador 4:5 (deslizar, arrastar, teclado, setas, pontinhos e n/total) com o texto das lâminas editável no toque. Uma coluna ao lado (embaixo, no celular) tem os estilos de novo, "Baixar PNG" (só a lâmina atual, como ação principal) e "Baixar tudo (.zip)". A exportação usa `html-to-image` e `jszip` e depois um download simples, sem o compartilhar do celular. Por fim, a legenda editável, com Copiar e um contador 0/2200.
- "Seus carrosséis" lista os anteriores: amostra do estilo, título, "N lâminas · há X tempo" e apagar com confirmação.
- Sem Studio: um convite com selo, título, um exemplo animado de clínica odontológica ("Clínica Sorriso"), "Veja nos três estilos", "Conhecer o Studio" (vai a /planos) e a linha de preço.

#### Referências

- **Hootsuite** (web): gerador de legenda reduzido a uma pergunta (sobre o que você quer escrever?), com um exemplo no campo, um seletor de tom e um botão de criar. Um contador de créditos fica no topo. [Ver no Mobbin](https://mobbin.com/screens/e2c085bc-9180-4abc-8760-2c77e87d2e55?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Linktree** (web): ideias de post: uma fileira de pontos de partida (em alta, sempre atual, ganchos de vídeo, me surpreenda, texto livre) acima de uma caixa só; embaixo, um seletor de interesse e um rodapé "passo 1 de 3" com o botão principal. [Ver no Mobbin](https://mobbin.com/screens/2cbf8356-27b1-4cc3-bd6d-ecb75308430e?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Grab** (iOS): composição de post das avaliações de comida de um app de entregas, citada pela estrutura. Tem "me inspire" dentro do campo, temas sugeridos e uma linha de tema marcada como opcional; uma folha de reescrever oferece ajustes de um toque (revisar, trocadilhos, emojis, encurtar, engraçado, jeito local). [Ver no Mobbin](https://mobbin.com/screens/f66de67e-e0ea-4b48-9d17-ac91c2b25389?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Buffer** (web): painel de assistente: uma pergunta, depois um cartão de resultado com o texto, tentar de novo e inserir; seguem ajustes (reformular, encurtar, expandir, mais leve, mais formal) e um rodapé lembrando de revisar o texto da IA antes de publicar. [Ver no Mobbin](https://mobbin.com/screens/ff1e037e-1a9f-4bd3-8264-45189fe6ec0e?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Instagram** (iOS): tela de legenda com uma folha de escrever com a IA da Meta: três legendas alternativas, um controle de atualizar e uma fileira de tons. [Ver no Mobbin](https://mobbin.com/screens/fdcddfb0-a056-4a3a-9b64-050526878ddf?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Later** (web): editor de post com a prévia da mídia e uma fileira de miniaturas embaixo (a selecionada com contorno); o escritor de legenda tem só três ações: mudar o tom, reformular e gerar novas legendas. Também mostra um contador de créditos. [Ver no Mobbin](https://mobbin.com/screens/e30bb160-aa9a-47cc-8754-8cd33fdd18a8?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Canva** (web): editor de várias páginas com uma fileira de miniaturas numeradas embaixo, um botão de adicionar e o indicador de página 1/5. [Ver no Mobbin](https://mobbin.com/screens/a4ca5e82-e6d0-4a42-a861-138e216d27b8?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Gamma** (web): editor de apresentações com IA, com um pequeno painel flutuante de miniaturas numeradas à esquerda; o visual muda por um botão de tema na barra do editor, não no pedido inicial. [Ver no Mobbin](https://mobbin.com/screens/ddf68377-321d-40e0-b409-f359d8a5bcea?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **YouTube** (iOS): edição de um post de várias imagens: prévia grande, três ferramentas (texto, filtros, adesivos) e uma fileira de miniaturas com um ponto sob a selecionada. [Ver no Mobbin](https://mobbin.com/screens/590cca4b-229e-4db0-a96d-6d71eb677661?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Unfold** (iOS): folha de exportar que separa o alcance (esta página ou todas, com todas marcada) do destino (no aparelho, link no story, PDF, outros apps), com as páginas em prévia acima. [Ver no Mobbin](https://mobbin.com/screens/1012b2be-7105-41ea-a5ba-78b58330b320?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Any Distance** (iOS): tela de compartilhar de um app de atividade física, citada pela estrutura: prévia do design com pontinhos, botões de apps de redes e mensagens e um botão de salvar nas Fotos em largura total; ao salvar, um alerta confirma e oferece abrir as Fotos. [Ver no Mobbin](https://mobbin.com/screens/57f3e4e3-06f4-46ca-acdd-e2181f7cd1bc?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Google AI Studio** (web): estado de modelo bloqueado numa ferramenta de desenvolvedor, citado pela estrutura: três exemplos de resultado, cada um com o pedido que o gerou; uma frase diz o que libera, um botão libera, e a caixa de pedido continua visível. [Ver no Mobbin](https://mobbin.com/screens/bfcfde14-f273-4ec6-94cf-d24b1d132f25?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Midjourney** (web): janela de assinar para continuar, que mostra o editor bloqueado trabalhando num exemplo, com o pedido visível, ao lado de uma lista curta de requisitos e um botão de assinatura. [Ver no Mobbin](https://mobbin.com/screens/04635b50-47da-4e70-b54f-9d113388d8d8?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Canva** (iOS): tela de assinatura que começa com designs de exemplo para deslizar e uma troca de formato (post do Instagram), depois um título curto e um único botão de teste grátis. [Ver no Mobbin](https://mobbin.com/screens/46d573df-3057-49ed-a6d7-824235780925?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

Telas extras citadas nos padrões abaixo (links exatamente como vieram na pesquisa):

- Pedido simples e ajuda para o campo em branco: **GoDaddy** (web) [Ver no Mobbin](https://mobbin.com/screens/1da05d26-7c8f-42d3-ad12-2c3f60d31bd1), **Luma** (iOS) [Ver no Mobbin](https://mobbin.com/screens/899a87ce-43b6-4b19-bded-b875524110f2), **Assembly** (web) [Ver no Mobbin](https://mobbin.com/screens/b32eff07-7747-40b4-af22-0b9e9f7862c4).
- Criar a partir de uma caixa de pedido: **CapCut** (iOS) [Ver no Mobbin](https://mobbin.com/screens/b20bbf5a-8736-47ab-a13b-223078b7f8c8), **Brave Browser / Leo AI** (iOS) [Ver no Mobbin](https://mobbin.com/screens/ef660501-a240-4f76-85db-6f70ab8d8b84).
- Visual trocado dentro do editor: **Pitch** (web) [Ver no Mobbin](https://mobbin.com/screens/7aeaca6c-aadb-4726-ab9e-dd9885ed8d3a).
- Ajustes de IA no texto e lembrete de revisão: **Eventbrite** (web) [Ver no Mobbin](https://mobbin.com/screens/5d369bf2-e44a-40ce-bde2-e90a3e56be38), **Semrush** (web) [Ver no Mobbin](https://mobbin.com/screens/91fca1f0-8210-4eff-b011-5a1e0d08798c).
- Fileira de miniaturas: **TikTok** (iOS) [Ver no Mobbin](https://mobbin.com/screens/6be73acd-d1d0-4471-be7c-562286982c4f), **How We Feel** (iOS) [Ver no Mobbin](https://mobbin.com/screens/9700cb30-3b19-43f7-abe2-005f310702a8), **Adobe Express** (web) [Ver no Mobbin](https://mobbin.com/screens/ec0bf028-b7cd-436b-a997-aae6cd6b2502).
- Folha de exportar e compartilhar: **Lovi** (iOS) [Ver no Mobbin](https://mobbin.com/screens/47b36f7b-b406-4afe-b2f0-6eedb21cac71), **yope** (iOS) [Ver no Mobbin](https://mobbin.com/screens/d5649fdc-a9cd-46a7-9dff-598cf5ca7c0b), **CapCut** (iOS) [Ver no Mobbin](https://mobbin.com/screens/7d6cb273-ead0-49e6-b32c-a5687b36dd30).
- Recurso bloqueado mostrado com exemplos: **CapCut Pro** (iOS) [Ver no Mobbin](https://mobbin.com/screens/14ea3cdf-76fe-4361-84dd-8849a73656e1), **VSCO** (iOS) [Ver no Mobbin](https://mobbin.com/screens/0d44f043-d456-48d6-8300-87113090fbad).
- Bloqueio em uma frase e um botão: **Cursor** (web) [Ver no Mobbin](https://mobbin.com/screens/5bea222a-76ec-4082-b1e3-80969aa387fb), **Obvious** (web) [Ver no Mobbin](https://mobbin.com/screens/0da8f79f-8cf4-42c2-b87c-cb4001dad0f4), **Plain** (web) [Ver no Mobbin](https://mobbin.com/screens/112eee74-7c35-45ad-8886-a71c0af5ffe2).

#### Padrões

- **O pedido é uma pergunta simples com um exemplo no campo**, e no máximo uma escolha compacta; o resto fica marcado como opcional. *Hootsuite (web), Buffer (web), GoDaddy (web), Luma (iOS), Assembly (web).* Na Mira: o formulário mostra quatro decisões de cara (tema, Objetivo, Lâminas, Estilo). Manter o tema e o Objetivo visíveis e dar padrão ao resto.
- **Ajuda para o campo em branco:** ideias para tocar, ou uma ação de "me inspire" ou "tente um exemplo" ao lado do pedido. *Linktree (web), Grab (iOS), Assembly (web), GoDaddy (web).* Na Mira: ela já conhece a empresa pelo Cérebro, então pode oferecer 3 temas tirados dali, em vez do mesmo exemplo de dentista para todo mundo.
- **Criar começa numa única caixa de pedido**, com o tipo de resultado escolhido por etiquetas ou menu presos a ela. *CapCut (iOS), Brave Browser / Leo AI (iOS).* Na Mira: combina com o jeito de conversa da Mira; o pedido do Criar pode ter a mesma cara da caixa do Início, com o Objetivo em 3 etiquetas.
- **O visual (tema ou estilo) muda dentro do editor**, quando o conteúdo já existe, e não no pedido inicial. *Gamma (web), Pitch (web).* Na Mira: o editor já troca o Estilo na hora, sem custo, então perguntar no formulário é uma decisão repetida.
- **Ajustes de IA de um toque no texto gerado** (mais curto, mudar o tom, outra versão), muitas vezes com alternativas ou tentar de novo. *Instagram (iOS), Buffer (web), Grab (iOS), Later (web), Eventbrite (web), Semrush (web).* Na Mira: hoje a legenda só pode ser copiada ou editada à mão. Três botões cobririam os ajustes comuns sem gerar o carrossel de novo.
- **Um lembrete curto de revisão fica junto do texto escrito pela IA.** *Buffer (web), Eventbrite (web).* Na Mira: combina com "Confiança visível": uma linha discreta, "Revise antes de postar", na voz da Mira, sem nome de modelo ou fornecedor.
- **Uma fileira de miniaturas das lâminas sob ou ao lado da prévia**, para revisar a sequência e pular para qualquer uma. *Later (web), Canva (web), Gamma (web), YouTube (iOS), TikTok (iOS), How We Feel (iOS), Adobe Express (web).* Na Mira: o visualizador só tem pontinhos e n/total. Mini lâminas mostrariam a história inteira de relance e deixariam óbvio "qual lâmina" na hora de editar ou salvar.
- **Exportar é uma folha que separa o alcance** (esta página ou todas, com todas como padrão) **do destino** (salvar no aparelho, Instagram, outros apps) e confirma ao salvar. *Unfold (iOS), Any Distance (iOS), Lovi (iOS), yope (iOS), CapCut (iOS).* Na Mira: no celular, entregar todas as PNGs ao compartilhar do sistema (salvar nas Fotos) em vez de um .zip, com todas como padrão.
- **Recursos de IA bloqueados aparecem com exemplos reais de resultado**, às vezes com o pedido que gerou cada um. *Google AI Studio (web), Midjourney (web), Canva (iOS), CapCut Pro (iOS), VSCO (iOS).* Na Mira: o convite do Studio já começa com um exemplo animado; mostrar o pedido de uma linha que o gerou deixa a promessa explícita (uma frase entra, lâminas e legenda saem).
- **Um bloqueio dentro do produto é uma frase e um botão de assinar**, às vezes com comparar planos, e não uma lista de recursos. *Cursor (web), Obvious (web), Plain (web).* Na Mira: o convite já tem um botão só ("Conhecer o Studio") e a linha de preço. Manter assim, sem lista de benefícios.

#### Mudanças propostas

**CR1 · O pedido vira uma caixa só, com ideias da própria empresa** · esforço M
- **Problema:** todo dono vê um formulário com 4 decisões (tema, Objetivo, Lâminas de 3 a 10, Estilo). A única ajuda é o mesmo exemplo de dentista ("Ex.: 5 dicas para cuidar do sorriso") para toda empresa, embora a Mira já conheça a empresa. O Estilo é perguntado de novo no editor. No celular, o cartão alto empurra o "criando" para fora da tela.
- **Mudança:** o campo do tema ganha a cara da caixa de mensagem do Início (sem mudar aquele componente). Abaixo dele, 3 ideias de tema tocáveis, tiradas do Cérebro, e o exemplo do campo passa a usar um serviço da própria empresa; as ideias seguem o Objetivo escolhido, e o toque preenche o campo, que continua editável. O Objetivo é a única escolha visível, em 3 etiquetas. O Estilo sai do formulário (ele já troca na hora no editor, e o padrão continua "Mira"). Lâminas vira um link discreto "7 lâminas · mudar", que abre o seletor atual. O contador 0/300 só aparece perto do limite. As ideias vêm de uma rota pequena que roda o modelo rápido sobre as camadas do Cérebro, com ideias de modelo pronto no modo demonstração. Com um cartão mais curto, o "criando" também fica visível no celular.
- **Contrato:** as quatro escolhas do MIRA_PRODUCT §6 continuam (o Estilo passa para o editor, onde o §6 já prevê "trocar estilo"). A tarefa nova da IA entra no §4 e a rota nova no §9.
- **Já fazem assim:** Linktree (web), Grab (iOS), Hootsuite (web), Buffer (web), Assembly (web), Gamma (web), Pitch (web), CapCut (iOS).
- **Arquivos:** `web/src/components/carousel/CarouselForm.tsx`, `web/src/pages/Create.tsx`, `web/src/lib/carousel.ts`, `web/src/lib/api.ts`, `app/api/carousels.py`, `app/services/business/carousel_writer.py`, `app/services/business/ai_router.py`.

**CR2 · Salvar todas as lâminas no celular, num toque** · esforço M
- **Problema:** no editor, o botão principal exporta só a lâmina atual. "Baixar tudo (.zip)" usa um download simples (`saveFile` em `web/src/lib/download.ts`, sem o compartilhar do sistema). No iPhone e no Android, o .zip cai em Arquivos, que o seletor de fotos do Instagram não lê. Assim, o trabalho principal no celular (pôr todas as lâminas na galeria para postar) é o caminho mais longo, e no celular o bloco de exportar fica abaixo do Estilo, fora da tela.
- **Mudança:** trocar "Baixar PNG" e "Baixar tudo (.zip)" por um botão principal, "Salvar as 7 lâminas", logo abaixo do visualizador no celular (acima de Legenda e Estilo). O toque abre uma folha pequena que prepara as PNGs ("Preparando as imagens…") e depois oferece "Salvar no celular" e "Copiar legenda". "Salvar no celular" chama `navigator.share` com os arquivos quando `navigator.canShare({files})` é verdadeiro; o menu do sistema salva nas Fotos ou manda para outros apps. O compartilhar roda nesse segundo toque porque preparar 7 a 10 PNGs pode passar do tempo que o navegador dá depois do primeiro toque. Quando o compartilhar termina, a Mira diz "Pronto! Agora é só escolher as fotos no Instagram."; se o dono cancelar, nada aparece. No computador, e nos navegadores sem compartilhar arquivos, fica o .zip. "Só esta lâmina" vira um link de texto pequeno. O texto diz "no tamanho certo do Instagram" em vez de números de pixels.
- **Já fazem assim:** Unfold (iOS), Any Distance (iOS, estrutura), Lovi (iOS), yope (iOS), CapCut (iOS).
- **Arquivos:** `web/src/components/carousel/CarouselEditor.tsx`, `web/src/lib/download.ts`, `web/src/components/carousel/exportSlides.ts`.

**CR3 · Uma fileira de miniaturas no lugar dos pontinhos** · esforço M
- **Problema:** com 7 a 10 lâminas, o dono só confere a história deslizando uma por uma. Os pontinhos não mostram qual lâmina é a chamada final nem onde está um erro, e "Baixar PNG" exporta "a lâmina N", que o dono primeiro precisa achar.
- **Mudança:** no editor, trocar os pontinhos por uma fileira horizontal de mini lâminas, reaproveitando `SlideFrame` e `SlideCanvas` só para leitura, em tamanho pequeno. A atual fica com contorno no azul da Mira, o toque pula para ela, e "3/7" continua. A fileira rola quando 8 a 10 não cabem, e cada miniatura mantém uma área de toque de 44 px. No celular, a fileira também substitui as duas setas (deslizar na lâmina grande continua funcionando), para a linha não crescer. No computador ficam as setas, e o convite do Studio mantém os pontinhos.
- **Já fazem assim:** Later (web), Canva (web), YouTube (iOS), Gamma (web), TikTok (iOS), How We Feel (iOS).
- **Arquivos:** `web/src/components/carousel/CarouselViewer.tsx`, `web/src/components/carousel/SlideFrame.tsx`, `web/src/components/carousel/CarouselEditor.tsx`.

**CR4 · Três ajustes rápidos na legenda** · esforço L
- **Problema:** a legenda só pode ser copiada ou editada à mão, num campo de 2.200 caracteres, o que é difícil no celular. Se o tom não ficou bom, a única opção de IA é criar um carrossel inteiro de novo, que começa do zero (as edições das lâminas ficam no antigo) e roda de novo o modelo criativo.
- **Mudança:** sob "Legenda", no máximo três botões: "Mais curta", "Mais animada" e "Outra versão". Cada um pede à Mira para reescrever só a legenda, mantendo o tom de voz do Cérebro. O texto novo substitui o antigo, com um link "Desfazer", e salva sozinho pelo caminho que já existe. Uma linha discreta, na voz da Mira, diz "Revise antes de postar". "Copiar" continua sendo a ação principal, e nenhum outro controle de IA entra nesta tela. No servidor, uma rota de reescrever legenda, ligada a uma tarefa mais leve do roteador de IA, com uma versão por regras no modo demonstração.
- **Contrato:** a tarefa nova entra no MIRA_PRODUCT §4 e a rota no §9.
- **Já fazem assim:** Instagram (iOS), Buffer (web), Grab (iOS), Later (web), Eventbrite (web).
- **Arquivos:** `web/src/components/carousel/CarouselEditor.tsx`, `web/src/lib/api.ts`, `web/src/lib/types.ts`, `app/schemas/business.py`, `app/api/carousels.py`, `app/services/business/carousel_writer.py`, `app/services/business/ai_router.py`.

**CR5 · O convite mostra o pedido que gerou o exemplo** · esforço S
- **Problema:** o convite mostra um bom exemplo, mas nunca mostra o que o dono digitaria para ter aquilo. O tema do exemplo só existe no `aria-label` do visualizador, então o motivo para assinar (uma frase entra, 7 lâminas e uma legenda saem) fica implícito para um dono não técnico.
- **Mudança:** no convite do Studio, trocar o rótulo "Exemplo" pelo pedido que gerou a amostra, num balão pequeno acima do carrossel animado: "“5 dicas para cuidar do sorriso” · Ensinar". Uma linha leve faz a ligação, como "Você pede assim, a Mira entrega isto". Manter um botão só e a linha de preço, sem lista de benefícios. Guardar o tema e o objetivo da amostra junto das lâminas em `web/src/lib/carousel.ts`.
- **Já fazem assim:** Google AI Studio (web, estrutura), Midjourney (web), Canva (iOS).
- **Arquivos:** `web/src/pages/Create.tsx`, `web/src/lib/carousel.ts`.

#### O que evitar

- Contadores de créditos ao lado do botão de criar (o do topo do Hootsuite; o do Later, com "1 crédito" em cada geração). Criar faz parte do Studio; fale de limite só quando ele for de fato atingido, na voz da Mira.
- Janelas de exportar com formato, escala, resolução, quadros por segundo ou intervalo de páginas (Arcade, Coda, Sketch, o campo de intervalo do Gamma). A Mira exporta só PNG 4:5 pronta para o Instagram.
- Um .zip como exportação principal no celular. Ele fica só como alternativa no computador.
- Paredes de ações de IA, como o painel do Semrush, cheio de blocos de criação e de edição. No máximo três botões na legenda, e nada mais.
- Travar e gerar de novo campo por campo (o "escrever com IA" do Nextdoor). É técnico demais para o dono; agir sobre a legenda inteira.
- Assistentes de vários passos para o pedido (a barra "passo 1 de 3" do Linktree). Um passo basta.
- Telas de assinatura longas, com lista de benefícios e troca de planos, no convite do Criar (Brave Leo Premium, Grok, Character AI, stoic.). Manter o convite de um recurso só, que começa pelo exemplo.
- Janelas que interrompem com "recurso bloqueado" depois de um clique dentro da ferramenta (Synthesia). Mostre o exemplo no lugar, sem bloquear.
- Citar o fornecedor ou o modelo de IA em notas, como faz a nota de legenda do Eventbrite. A Mira fala por si ("Revise antes de postar").
- Uma segunda prévia com moldura de Instagram (Buffer, Eventbrite). As lâminas 4:5 já são a prévia, e uma moldura falsa só bagunçaria.
- Barras de editor de computador, como coluna de lâminas, barra de ferramentas no topo e barras flutuantes de estilo (Pitch, Figma, Gamma). Um visualizador, uma fileira de miniaturas e uma coluna ao lado.
- Reaproveitar rótulos, ícones, ilustrações ou cores de qualquer referência. Adaptar cada padrão à voz da Mira em pt-BR, à aurora azul e verde e à Plus Jakarta Sans.

### 3.8 Planos, Privacidade e navegação

Arquivos: `web/src/pages/Plans.tsx`; `web/src/pages/Privacy.tsx` e `web/src/components/privacy/*`; a navegação do celular em `web/src/components/BottomNav.tsx` e `web/src/components/Sheet.tsx`; a do computador em `web/src/components/Sidebar.tsx`; os menus em `web/src/lib/nav.ts`.

#### O trabalho da tela

Planos: mostrar de relance em que plano o dono está e o que o próximo plano soma, e deixar trocar com uma ação clara, sem pressão nem letra miúda. Privacidade e segurança: tornar real a "confiança visível", mostrando em palavras simples o que a Mira sabe, o que pode fazer e o que fez, com controle direto (baixar, senha, sair de todos os aparelhos, apagar), sem parecer um painel de configuração. Navegação: um toque leva aos quatro lugares do dia a dia (Início, Conversas, Criar, Rotinas) e dois toques levam ao resto (Cérebro, Conexões, Planos, Privacidade, Sair), com os mesmos itens no celular e no computador.

#### Como a Mira está hoje

- Planos: cabeçalho e três cartões iguais (Grátis R$ 0, Pro R$ 97/mês, Studio R$ 197/mês), empilhados numa coluna abaixo de 1024 px. O Studio é sempre o cartão escuro "Mais completo". O plano atual só ganha um selo "Seu plano" (e um anel azul nos cartões claros) e um botão desligado "Seu plano atual". Os outros cartões têm um botão de largura total ("Assinar o…", "Mudar para o…", "Voltar para o Grátis") e sua própria nota de teste ou de pagamento.
- Toda barreira de plano (Criar com "Conhecer o Studio", a faixa de Rotinas, o cadeado "Pro" em Conexões, "Ativar no plano Pro" no Chat e "Ver planos" no erro 402) leva a um /planos genérico. Os limites de conversas existem só como constantes em `web/src/config.ts`; nada conta o uso.
- Privacidade: seis cartões empilhados. (1) Contagem por camada do Cérebro e uma explicação simples do uso de IA. (2) Conexões com o nível de permissão. (3) O Histórico no meio da página (10 itens, depois "Ver mais"). (4) "Baixar meus dados" (JSON). (5) Um formulário de senha de três campos sempre aberto e "Sair de todos os aparelhos" atrás de uma confirmação. (6) Um cartão vermelho "Apagar conta", com o campo de senha sempre visível e depois uma segunda confirmação.
- Navegação: abaixo de 768 px, a barra inferior tem Início, Conversas (com contador), Criar, Rotinas e Mais. "Mais" abre uma folha com "nome · Plano X", Cérebro, Conexões, Planos, Privacidade e segurança e uma linha vermelha Sair. A barra lateral do computador tem de Início a Conexões, as conversas recentes, um link de Privacidade, um cartão "Deixe a Mira cuidar" (só no Grátis) e um rodapé fixo (avatar, nome, "Plano X") com um ícone de sair separado.
- **No computador, quem é Pro ou Studio não tem como chegar a Planos.** O MIRA_PRODUCT §3 pede os mesmos itens no celular e no computador.

#### Referências

- **Chatbase** (web): página de planos dentro dos ajustes. Primeiro um cartão do plano atual (nome com etiqueta, preço mensal, recursos que abrem e fecham, e cancelar como botão secundário simples); embaixo, três planos com botão de subir, e cada lista começa com "tudo do plano anterior, mais". [Ver no Mobbin](https://mobbin.com/screens/462e1bba-7b20-4216-9430-df2259d882dc?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **ElevenLabs** (web): página de assinatura. Uma barra de uso e um cartão "você está no plano grátis", com gerenciar, ficam acima dos planos; o botão do plano atual fica desligado, e só um plano tem selo de popular e o único botão escuro. [Ver no Mobbin](https://mobbin.com/screens/a4910578-1ce3-4aa9-846a-fdd9b8a3a170?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Jasper** (web): página de planos. Os detalhes do plano atual e blocos de limites vêm primeiro, depois "suba seu plano"; o cartão atual tem contorno e etiqueta, e o plano menor só ganha um botão pequeno de descer. [Ver no Mobbin](https://mobbin.com/screens/bfd8e944-973b-4452-8552-7ffe9dfffc82?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Visual Electric** (web): janela de subir de plano aberta de dentro do gerador; uma faixa no topo explica por que ela apareceu (a cota grátis do mês acabou), e os planos vêm depois. [Ver no Mobbin](https://mobbin.com/screens/e13355d7-ccc9-4996-8cc5-ea7b97d84cd3?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Rox** (web): cobrança e uso de um agente. Uma faixa diz que as ações acabaram e leva a subir de plano; uma linha resume plano, custo, renovação e uso. A janela de subir nomeia o plano, o que ele inclui e quando a cobrança muda, com cancelar e confirmar. [Ver no Mobbin](https://mobbin.com/screens/969b438c-3312-4bc2-bbaa-90a5a8c1e2d2?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Grok** (web): página "seus dados" da conta: três linhas, cada uma com título, uma linha simples e um botão à direita (gerenciar, baixar, apagar em vermelho). Baixar fica logo acima de apagar conta, e a linha de apagar diz o que acontece depois. [Ver no Mobbin](https://mobbin.com/screens/f8336774-2fae-41e1-a33f-3d952433b1fc?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Claude** (web): ajustes da conta. "Sair de todos os aparelhos" é uma linha com um botão; o rodapé da barra lateral mostra o nome com o plano embaixo e uma seta (a entrada da conta). A página também tem uma tabela de sessões e aparelhos, técnica demais para a Mira. [Ver no Mobbin](https://mobbin.com/screens/d25e68ff-d225-4841-9377-d2b81bad9927?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Hume AI** (web): gerenciar conta. A segurança oferece trocar a senha como botão, não como formulário aberto; o último cartão é apagar a conta, com um botão vermelho e uma linha dizendo que é imediato e não tem volta. [Ver no Mobbin](https://mobbin.com/screens/20873bb0-0db4-4063-8576-9715e1b32aa3?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Microsoft Copilot** (iOS): tela de privacidade com poucas chaves e o histórico atrás de uma linha (ver, exportar ou apagar o histórico); no fim, um botão discreto de apagar a conta com uma linha de consequência. [Ver no Mobbin](https://mobbin.com/screens/373caae8-42d0-45f5-b69d-431649c7b41c?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Pi** (iOS): conta de um assistente. Baixar o histórico (com uma linha de estado enquanto o arquivo é preparado) fica logo acima de apagar a conta, que tem uma linha de consequência e um botão vermelho de contorno. [Ver no Mobbin](https://mobbin.com/screens/58a2ae6c-fcc3-437c-9af7-2d623f1d2a55?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Vestiaire Collective** (iOS), fluxo de apagar a conta: um botão de texto no fim dos dados pessoais abre uma folha com as consequências, uma caixa de "confirmo", o botão vermelho e cancelar; depois o app volta à tela inicial. App de compras, citado pela estrutura. [Ver no Mobbin](https://mobbin.com/flows/1d82d598-a76f-4b01-af48-ae0af8101148?tab=screens&utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Dropbox Dash** (web): início de assistente com o menu da conta aberto a partir do item de conta no fim da barra lateral: um menu curto com nome e e-mail, ajustes, ajuda e sair. [Ver no Mobbin](https://mobbin.com/screens/c71d9bb7-035a-4f72-b229-5bfc561f2470?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Linktree** (iOS): aba "Mais" com o perfil no topo e grupos curtos com título; as ferramentas do produto (cada uma com subtítulo) ficam separadas de um grupo de conta (meus dados, cobrança, trocar senha, privacidade). [Ver no Mobbin](https://mobbin.com/screens/f6622e60-0158-41f5-ac26-02d9b5d39c82?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Squarespace** (iOS): aba "Mais" de um criador de sites para pequena empresa. Primeiro as seções do produto, depois um grupo de conta (site atual, a pessoa, apagar conta), e sair em texto vermelho pequeno bem no fim. [Ver no Mobbin](https://mobbin.com/screens/29843e9e-27b2-4a02-9087-af483142ec0b?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

#### Padrões

- **O plano atual é resumido acima dos cartões** (nome, preço, às vezes renovação ou uso), e não só como um selo dentro de um cartão. *Chatbase (web), ElevenLabs (web), Jasper (web), Rox (web), Peec AI (web), Superhuman Mail (web), Higgsfield (web).* Na Mira: só um selo pequeno dentro de um dos três cartões; no celular, o dono procura entre até três cartões empilhados.
- **Descer de plano é um controle mais discreto do que subir:** um botão secundário ou um link, muitas vezes dentro do bloco do plano atual. *Chatbase (web), Jasper (web), Peec AI (web).* Na Mira: "Voltar para o Grátis" é um botão tão pesado quanto "Assinar o Pro" e, no celular, é o primeiro que um dono Pro ou Studio vê.
- **Um plano leva o destaque e o único botão forte**, e o botão do plano atual fica desligado e escrito como atual. *ElevenLabs (web), ChatGPT (web), Superhuman Mail (web), Fabric (iOS).* Na Mira: o "Seu plano atual" desligado já existe. Mas o destaque é sempre o Studio, mesmo para quem já é Studio, ou para quem é Grátis, quando o próprio subtítulo da página diz que o próximo passo é o Pro.
- **A tela de subir de plano diz por que apareceu e nomeia o plano que libera o que foi bloqueado.** *Visual Electric (web), Rox (web), Grok Bot (iOS).* Na Mira: cinco barreiras (Criar, Rotinas, Conexões, propostas do Chat, erros 402) abrem um /planos genérico, sem motivo e sem plano escolhido.
- **Telas de assinatura no celular terminam num único botão principal embaixo**, com os benefícios como resultados curtos (ícone, título, uma linha). *Raycast (iOS), Brave Browser (iOS), Grok (iOS), Beside (iOS), Bevel (iOS, app de saúde: só estrutura).* Na Mira: no celular, três cartões completos com três botões, e o princípio 1 pede uma ação principal por tela. Os itens em pt-BR da Mira já falam em resultados; manter.
- **Páginas de privacidade e dados são linhas curtas:** título, uma linha simples e um botão à direita. Os formulários (senha, apagar) só abrem depois do toque. *Grok (web), Claude (web), Sora (web), Hume AI (web), Replika (iOS), Pinterest (web, só estrutura).* Na Mira: seis cartões grandes, com os formulários de senha e de apagar sempre abertos.
- **O histórico fica atrás de uma linha que o abre**, e não no meio da página. *Microsoft Copilot (iOS), Pi (web).* Na Mira: a linha do tempo inteira fica no meio e empurra para baixo os controles de dados e de conta.
- **"Baixar meus dados" fica junto de apagar; as ações destrutivas vêm por último, em vermelho**, cada uma com a consequência em uma linha. *Pi (iOS), Grok (web), Microsoft Copilot (iOS), Hume AI (web), Grok (iOS), Sora (web).* Na Mira: "Apagar conta" já vem por último e com a consequência clara, mas o texto manda baixar os dados antes enquanto o botão de baixar está dois cartões acima.
- **Confirmar a exclusão é um passo só, focado:** repete as consequências, pede uma confirmação explícita e oferece cancelar. *Vestiaire Collective (iOS, fluxo, só estrutura), Grok Bot (iOS, fluxo de apagar um agente, só estrutura).* Na Mira: pede a senha na página e depois mostra uma segunda confirmação; a folha que já existe comporta as duas coisas num passo.
- **No computador, a entrada da conta fica no fim da barra lateral** (nome, plano ou organização, seta) e abre um menu curto com ajustes e sair. *Claude (web), Dropbox Dash (web), WRITER (web), Rox (web), PlayAI (web).* Na Mira: o rodapé mostra nome e "Plano X" como texto fixo ao lado de um ícone de sair separado, e a lateral não tem Planos para quem é Pro ou Studio.
- **Os menus "Mais" são curtos e agrupados:** itens do produto primeiro, depois os da conta (com a pessoa no topo ou dentro do grupo da conta). *Linktree (iOS), Squarespace (iOS), Jobber (iOS), Air NZ (iOS, só estrutura), Turo (iOS, só estrutura).* Na Mira: a folha "Mais" é curta, o que é bom, mas plana: Cérebro e Conexões emendam direto em Planos, Privacidade e Sair.

#### Mudanças propostas

**PN1 · Planos começa por "Seu plano"** · esforço M
- **Problema:** abaixo de 1024 px, os cartões empilham Grátis, Pro e Studio, então um dono Pro ou Studio encontra primeiro o cartão do Grátis e um "Voltar para o Grátis" de largura total. O plano atual é só um selo pequeno dentro de um cartão. O Studio é sempre o cartão escuro, mesmo para quem já é Studio, ou para quem é Grátis, quando o subtítulo da página diz que o próximo passo é o Pro. A nota de ambiente de teste ou de pagamento se repete em cada cartão.
- **Mudança:** abrir Planos com um cartão compacto "Seu plano" (nome, preço e uma linha do que ele cobre). Abaixo, só os planos acima do atual, com o único botão escuro no próximo (do Grátis para o Pro, do Pro para o Studio); quem é Studio vê só o resumo. Descer de plano ("Voltar para o Grátis" / "Mudar para o Pro") vira um link de texto discreto dentro de "Seu plano". A nota de teste ou de pagamento aparece uma vez, no fim.
- **Já fazem assim:** Chatbase (web), ElevenLabs (web), Jasper (web).
- **Arquivos:** `web/src/pages/Plans.tsx`, `web/src/pages/Plans.test.tsx`.

**PN2 · Cada barreira de plano diz por que o dono chegou a Planos** · esforço M
- **Problema:** "Conhecer o Studio" no Criar, a faixa de Rotinas, o cadeado "Pro" em Conexões, "Ativar no plano Pro" no Chat e o "Ver planos" do erro 402 abrem a mesma página genérica. No celular, o Studio é o terceiro cartão da pilha, e nada liga a página ao que o dono acabou de tocar.
- **Mudança:** os links passam a levar o plano necessário: o Criar vai para /planos?plano=studio; Rotinas, o convite de Conexões (CO5) e o "Ativar no plano Pro" do Chat vão para ?plano=pro. Planos mostra então uma linha no topo, na voz da Mira (por exemplo, "Para criar carrosséis, é o Studio."), e põe esse plano primeiro, com o botão principal. O "Ver planos" do 402 continua genérico, a menos que o servidor diga qual plano falta.
- **Já fazem assim:** Visual Electric (web), Rox (web).
- **Arquivos:** `web/src/pages/Plans.tsx`, `web/src/pages/Create.tsx`, `web/src/pages/Automations.tsx`, `web/src/pages/Connectors.tsx`, `web/src/pages/Chat.tsx`, `web/src/components/ui.tsx`, `web/src/pages/Plans.test.tsx`, `web/src/pages/Create.test.tsx`, `web/src/App.test.tsx`.

**PN3 · Privacidade em linhas curtas** · esforço M
- **Problema:** no celular, a página tem várias telas de altura. A linha do tempo de 10 itens e um formulário de senha de três campos sempre aberto ficam entre o dono e "Baixar meus dados" e "Apagar conta". A página parece um painel de configuração, contra "uma ação principal por tela" e contra a promessa de uma confiança fácil de ler.
- **Mudança:** cada bloco vira uma linha curta: título, uma linha simples e uma ação à direita. "O que a Mira sabe" mantém as contagens. "Conexões e permissões" mantém a lista e o link. "Histórico" mostra os 3 últimos eventos, e "Ver tudo" abre a linha do tempo completa na folha que já existe. "Trocar senha" vira um botão que abre o formulário na folha. "Sair de todos os aparelhos" vira uma linha com a confirmação atual. Nada sai, só se dobra: tudo o que o MIRA_PRODUCT §8 lista continua na tela.
- **Já fazem assim:** Grok (web), Claude (web), Hume AI (web), Microsoft Copilot (iOS).
- **Arquivos:** `web/src/pages/Privacy.tsx`, `web/src/components/privacy/ActivityTimeline.tsx`, `web/src/components/privacy/PasswordForm.tsx`, `web/src/pages/Privacy.test.tsx`.

**PN4 · Baixar logo acima de apagar, e apagar num passo só** · esforço S
- **Problema:** o cartão de apagar mostra sempre um campo de senha, e o texto diz "baixe seus dados antes" enquanto o botão de baixar está dois cartões acima, com o cartão alto de Segurança no meio. Depois de digitar a senha, o dono ainda passa por uma segunda janela.
- **Mudança:** "Baixar meus dados" logo acima de "Apagar conta", e "Apagar conta" vira um botão vermelho que abre a folha. Nela ficam uma linha do que será apagado, um botão "Baixar meus dados antes", o campo de senha e "Apagar minha conta". A folha já é a confirmação, então a janela extra sai; o servidor continua exigindo a senha.
- **Já fazem assim:** Pi (iOS) e Grok (web), com baixar logo acima de apagar; Microsoft Copilot (iOS) e Hume AI (web), com um botão e a consequência numa linha; Vestiaire Collective (iOS, estrutura), com a folha de confirmação.
- **Arquivos:** `web/src/components/privacy/DeleteAccount.tsx`, `web/src/pages/Privacy.tsx`, `web/src/pages/Privacy.test.tsx`.

**PN5 · Os itens da conta num lugar só, no celular e no computador** · esforço M
- **Problema:** no computador, quem é Pro ou Studio não chega a Planos pela lateral: o menu lateral não tem Planos, e o cartão de subir só aparece no Grátis. "Plano X" no rodapé é texto fixo. Os menus do celular e do computador têm itens diferentes, embora o MIRA_PRODUCT §3 peça os mesmos.
- **Mudança:** uma lista única de conta em `web/src/lib/nav.ts` (Planos, Privacidade e segurança, depois Sair). No computador, o rodapé da lateral (avatar, nome, "Plano X") vira um botão que abre um menu pequeno com esses itens, no lugar do link de Privacidade e do ícone de sair separados; o cartão "Deixe a Mira cuidar" do Grátis fica. No celular, a folha "Mais" mantém o topo e lista Cérebro e Conexões, uma divisória fina e os mesmos itens de conta.
- **Ordem:** IN2 e CV1 mexem nos mesmos arquivos (`Sidebar.tsx`, `BottomNav.tsx`); fazer em sequência.
- **Já fazem assim:** Dropbox Dash (web), Claude (web), Linktree (iOS), Squarespace (iOS).
- **Arquivos:** `web/src/lib/nav.ts`, `web/src/components/Sidebar.tsx`, `web/src/components/BottomNav.tsx`, `web/src/components/BottomNav.test.tsx`.

#### O que evitar

- Tabelas de comparação, preço por modelo ou por crédito e muitos níveis de plano (as seções de preço da Lovart, do ClickUp e do Webflow; as tabelas de API da OpenAI e da Mistral). É o excesso de informação que a Mira quer vencer.
- Troca mensal/anual, preços riscados, selos de desconto e contagem regressiva de teste (Jasper, ElevenLabs, Beside, Grok no iOS, WRITER). A Mira vende só mensal: não invente desconto nem urgência.
- Uma barra de uso como "X de 1.000 conversas este mês" (ElevenLabs, Otter AI, Raycast) antes de o servidor contar conversas de verdade. Hoje 1.000 e 3.000 existem só como constantes em `web/src/config.ts`, então qualquer número mostrado seria inventado.
- Frases de tranquilidade como "cancele quando quiser" ou "sem fidelidade" (Beside, Replika, Dot) antes de existirem pagamento e cancelamento de verdade. Os textos de plano e de privacidade só afirmam o que o código faz.
- Pesquisas de saída ou telas de culpa antes de apagar a conta (a pergunta de por que você está apagando, do Replika). Elas atrapalham justo a ação que prova que o dono está no controle.
- Copiar chaves de treino de IA ou de personalização e parágrafos jurídicos longos de apps de IA (Grok, Claude, Canva, Cohere, Adobe). A Mira não tem esse ajuste, e uma chave que não faz nada quebra a confiança.
- Tabelas de aparelhos e sessões, com lugar e data (a página de conta do Claude). Técnico demais; "Sair de todos os aparelhos" continua uma ação só.
- Cartões promocionais ou pílulas de desconto na navegação (o convite para ser anfitrião no "Mais" do Turo, o desconto de 30% no menu do Higgsfield, o botão amarelo de subir do Apollo). Fica só o cartão do Grátis, e nada promocional na folha "Mais".
- Telas "Mais" longas (Premier League, Fly Delta) ou transformar "Mais" numa aba completa. O MIRA_PRODUCT §3 pede uma folha com uns cinco itens.

## 4. Prioridade para a rodada de refinamento

As 18 mudanças com mais retorno, juntando as repetidas entre telas. A ordem segue o impacto em simplicidade, confiança e primeiro uso; dentro do mesmo impacto, o menor esforço vem antes, porque sai mais rápido. Esforço como a pesquisa estimou: S pequeno, M médio, L grande. A coluna Situação diz onde cada uma está depois da rodada das telas (2026-11-08).

| # | Mudança | Tela | Impacto | Esforço | Situação |
|---|---|---|---|---|---|
| 1 | **IN5** Início curto e honesto: até 3 itens por aba e nada de clientes de exemplo como se fossem reais | Início + Cadastro | Muito alto: confiança e primeiro uso | S | Feito na Fase 1 |
| 2 | **IN3** Cartão "Primeiros passos" no lugar dos pedidos espalhados | Início + Cadastro | Muito alto: primeiro uso e simplicidade | M | Feito na Fase 1, com os passos do roteiro do ramo (o "Agora não" fica no aparelho) |
| 3 | **IN1** Avisos numa lista calma, na ordem do resumo, com um só botão forte | Início | Alto: simplicidade | S | Feito na Fase 1 |
| 4 | **CA2** Linha de confiança legível no cadastro, com o resumo do que é verdade | Cadastro | Alto: confiança e primeiro uso | S | Feito nesta rodada, sem a frase de aceite (espera o texto dos Termos) |
| 5 | **CH4** Botões de 44 px e uma linha do que está em jogo | Chat | Alto: confiança | S | Feito nesta rodada |
| 6 | **CH1** Proposta decidida vira um recibo de uma linha, com link | Chat | Alto: confiança e simplicidade | S | Feito nesta rodada |
| 7 | **CO4** Uma ação por cartão; desconectar só dentro da folha, com confirmação | Conexões | Alto: confiança | S | Feito nesta rodada |
| 8 | **CV5** Simulador de cliente só no modo demonstração | Conversas | Alto: confiança | S | Feito nesta rodada |
| 9 | **IN2** Resumo da Mira no topo e pílula "De olho" que abre os avisos | Início | Alto: simplicidade e confiança | M | Feito na Fase 1 |
| 10 | **CA1** Cadastro em 2 telas curtas, com o link do site | Cadastro | Alto: primeiro uso | M | Feito nesta rodada |
| 11 | **RC4** Cada fato do Cérebro com origem, Corrigir e Apagar | Cérebro | Alto: confiança | M | Feito nesta rodada, com "Ensinar" em cada camada |
| 12 | **CV2** Um só controle de quem responde, registrado na conversa | Conversas | Alto: simplicidade e confiança | M | Feito nesta rodada |
| 13 | **CA3** Senha com mostrar/ocultar e checagem ao vivo | Cadastro | Médio: primeiro uso | S | Feito nesta rodada |
| 14 | **CO1** Conexões em "Conectadas" e "Para conectar" | Conexões | Médio: simplicidade e primeiro uso | S | Feito nesta rodada |
| 15 | **RC1** Rotina com uma linha de estado honesta (parada quando o canal cai) | Rotinas | Médio: confiança | M | Feito nesta rodada |
| 16 | **CV1** "Precisa de você" em destaque e nos contadores | Conversas | Médio: simplicidade | M | Feito nesta rodada |
| 17 | **PN5** Itens da conta num lugar só, com Planos também no computador | Navegação | Médio: simplicidade | M | Feito na Fase 1 (a conta no rodapé da lateral e na folha "Mais") |
| 18 | **CR2** Salvar todas as lâminas no celular num toque | Criar | Médio: simplicidade | M | Feito nesta rodada (falta conferir num iPhone e num Android de verdade) |

**Situação das mudanças fora da tabela (2026-11-08):**
- Feito nesta rodada: CH2, CR3, CR5, CV3 e RC2. Em parte: CR1 (o Estilo foi para o editor; faltam as ideias da própria empresa, que pedem uma rota nova no servidor), CV4 (tudo dentro de `Conversations.tsx`; falta esconder a barra do app no celular, em `AppLayout.tsx`) e CH3 (a folha `web/src/components/ConnectForm.tsx` já existe; o chat ainda leva para Conexões).
- Fase 1 com a Mira flutuante: IN4, CA4 (com IN3), CA5 (com IN5) e a parte de CV4 em `AppLayout.tsx`.
- Depois: CH5 (desfazer o "Agora não" pede uma decisão nova no servidor), CO2 (níveis por ferramenta no catálogo e no servidor), CO3 (as frases "o que eu leio aqui" seriam falsas sem as integrações), RC5, PN1 a PN4 (Planos e Privacidade ficaram fora desta rodada), além de RC3 e CR4.
- Onde o código ficou diferente do guia: a lista única de sugestões de rotina mora em `web/src/lib/suggestions.ts` (IN4 e IN5 devem usar `pickRoutineSuggestions`); as trocas de quem responde ficam em `Conversation.events`, fora das mensagens; em CR3, o "3/7" ao lado das miniaturas saiu de propósito, para 7 caberem no celular; e duas frases de exemplo da seção 3.4 viraram "Pronto! Desconectei. Quando quiser, é só conectar de novo." e "No Pro, você também conecta WhatsApp Business e Pagamentos.", porque as originais prometiam o que ainda não existe.
- Situação depois da Fase 1 (2026-11-09): feitas IN1, IN2, IN3 (com CA4), IN5 (com CA5), PN5, o resto de CV4 (a barra do app some com uma conversa aberta no celular) e o lado do chat de CH3 (a folha de conectar abre na conversa). Continua para depois: IN4. Enquanto o cartão "Primeiros passos" aparece, os avisos de boas-vindas, "Ainda sei pouco" e WhatsApp faltando saem da lista e do número da pílula, como IN3 pede.
- Situação depois da revisão da Fase 1 (2026-11-09), só o que ela completou: as frases de confiança do cadastro (CA2) e
  da seção 3.4 passaram a dizer só o que o código faz ("Grátis e sem cartão. O que eu anotar, você confere e desfaz.";
  na folha, "Anotar e lembrar eu faço na hora, com recibo e Desfazer. Rotina nova só entra com o seu ok."; em Conexões,
  o selo "Autorizado" e o recibo "Pronto! Guardei a permissão “X” para <ferramenta>.", e no chat "Permissão guardada");
  o aviso de lembrete na lista calma (IN1) ficou com uma ação forte e uma discreta, Feito e Adiar, sem o ×; os alvos de
  toque de 44 px chegaram aos links do menu, às conversas recentes, à pílula "Conecte sua empresa" e à caixa compacta;
  o movimento reduzido vale também para as transições do CSS; e o painel da Mira flutuante sabe o que está aberto em
  Conexões, Rotinas, Criar e Planos, além do Cérebro. A varredura de acessibilidade (axe, 375, 768 e 1280 px) terminou
  sem nenhuma violação.
- "Como a Mira está hoje", na seção 3, descreve as telas antes desta rodada.

**Ordem de trabalho (o que depende do quê):**
- IN1 antes de IN3: as duas mexem em `web/src/components/NoticeFeed.tsx`.
- CA1 alimenta o passo 1 de IN3, mas IN3 funciona sem ela.
- IN2, CV1 e PN5 mexem em `web/src/components/Sidebar.tsx` (CV1 e PN5 também em `web/src/components/BottomNav.tsx`): fazer uma depois da outra.
- CH3 (fora da tabela) tira o formulário de conexão de `Connectors.tsx`; fazer antes de CO2 e CO3.
- IN4, IN5 e RC2 usam as mesmas sugestões de rotina; vale uma lista só (por exemplo, em `web/src/lib/seed.ts`) com o rótulo curto, a agenda e a frase completa.
- CO5 e PN2: o botão "Conhecer o Pro" já nasce levando a /planos?plano=pro.

**Fica para depois (esforço L):** RC3 (histórico e apagar rotina) e CR4 (ajustes rápidos da legenda).

**Decisões que dependem de você, Luiz:**
1. O texto dos Termos e da Privacidade (CA2): precisa vir de você ou ser aprovado por você, e só pode afirmar o que o código faz (MIRA_PRODUCT §8).
2. O passo 3 de IN3 no Grátis: rotina é do Pro (MIRA_PRODUCT §5), então no Grátis a proposta mostra "Ativar no plano Pro" e o passo nunca fica feito; o cartão só sairia com "Agora não". Mostrar o passo assim mesmo, ou só no Pro e no Studio?
3. A promessa "Eu só faço algo depois que você aprovar" (IN3 e CA2) precisa combinar com o modo "Mira cuida" da caixa de mensagem, cuja dica hoje é "Eu executo e você acompanha". Qual das duas vale?

Situação das decisões (2026-11-08): a 1 e a 2 continuam com você. A 3 ficou mais simples: o seletor "Mira cuida / Só sugerir" saiu da caixa de mensagem na revisão anterior, e o cadastro diz "Na primeira vez, eu sempre peço seu ok."; vale rever quando as conversas do WhatsApp forem de verdade, porque nelas a Mira responde sozinha quando está no controle.

Situação (2026-11-09): a frase do cadastro mudou para combinar com o que a Mira faz sozinha hoje (anotar e lembrar, com recibo e Desfazer): "Grátis e sem cartão. O que eu anotar, você confere e desfaz.", e a folha diz "Rotina nova só entra com o seu ok.". A decisão 3 continua valendo para quando o WhatsApp for de verdade.

**Achado importante, fora das telas:** hoje nada no servidor executa as rotinas (o agendador não tem código de rotina), mas a tela Rotinas mostra "Ativa". Nenhuma mudança deste guia resolve isso, porque é trabalho de servidor. Até lá, nenhuma tela pode mostrar "última" ou "próxima execução": seria inventar (MIRA_PRODUCT §1, princípio 3).

Situação (2026-11-08): as rotinas continuam sem rodar; a tela Rotinas já não diz "Ativa" e mostra uma linha de estado só, sem execução nenhuma (RC1).

## 5. Como usamos o Mobbin

- **O que é.** Uma biblioteca de telas e fluxos (sequências de telas) de apps reais, com busca por assunto.
- **Quando.** As referências foram escolhidas em 2026-11-08.
- **Plataformas.** Web e iOS. O iOS faz as vezes do celular, já que a Mira é um app instalável no celular. Uma busca foi em seções de sites (páginas de preço).
- **Buscas.** 63 no total: 53 de telas, 9 de fluxos e 1 de seções de site; 33 no web, 29 no iOS e 1 em sites. Foram 8 grupos de telas, com 7 ou 8 buscas cada.
- **O que ficou.** 14 referências por grupo, 112 no total (alguns produtos aparecem em mais de um grupo), mais 19 telas extras citadas nos padrões do Criar.
- **Regra de evidência.** Um padrão só entra se aparece em 2 ou mais produtos. O que aparece num produto só fica, no máximo, como exemplo (como o selo de "recomendado" do Notion, em Conexões). Apps de outros ramos estão marcados como "só pela estrutura".
- **Sem cópia.** Olhamos estrutura: a ordem das coisas, quantas ações há e onde fica cada uma. Não copiamos marca, texto, ilustração, cor ou ícone; tudo é refeito com a identidade da Mira (aurora azul e verde, Plus Jakarta Sans, botões em pílula e a voz em primeira pessoa em pt-BR).
- **Filtro final.** Cada mudança foi conferida contra o `docs/MIRA_PRODUCT.md` e contra a bagunça visual. Nenhuma precisou sair inteira; quatro foram ajustadas para ficar de acordo: CA2 (o aceite dos Termos espera o texto aprovado), IN3 (a frase de expectativa precisa ser verdadeira), IN5 (as conversas de demonstração continuam na tela Conversas, porque fazem parte do Grátis) e CR1 (o Estilo continua escolhível, só passa para o editor). Duas foram juntadas a outras (CA4 em IN3 e CA5 em IN5). O que a pesquisa já tinha descartado está em "O que evitar". Quando uma mudança mexe em algo descrito no MIRA_PRODUCT.md (contrato da API, tarefas de IA, Histórico), ela avisa para atualizar o documento antes, como ele mesmo pede.
- **Links.** Cada referência abre a tela no Mobbin, com o link exatamente como a pesquisa devolveu. Não guardamos imagens, porque os links de imagem expiram.

## 6. Site de apresentação (2026-11-09)

O site público em `/` (quem ainda não entrou) tem a especificação em `docs/MIRA_SITE.md` e o resumo em `docs/MIRA_PRODUCT.md` §12. As referências vieram de seções de sites no Mobbin (web), em 09/11/2026, com as mesmas regras da seção 5: olhamos estrutura, ordem e ritmo; não copiamos marca, texto, ilustração ou cor. Ponto de partida: o site do Antimetal que o Luiz mandou ([prévia no Mobbin](https://mobbin.com/sites/antimetal-f9a882a5-b0a4-45d4-ac6e-214517fbbc46/bb3212f5-06b2-424f-8248-9aba13867ad6/preview)).

| Referência | O que veio para o site | Onde está |
|---|---|---|
| **Antimetal**, o topo atual ([Ver no Mobbin](https://mobbin.com/sites/sections/906d4763-6d2d-43b9-a329-6349b2df4817?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)) | Tela cinza quente; navegação em três pílulas, com "Entrar" e o botão escuro "Criar conta grátis" no lugar de "Sign in" e "Book a demo"; controles redondos embaixo à direita | Navegação e herói |
| **Antimetal**, as perguntas ([Ver no Mobbin](https://mobbin.com/sites/sections/684e540b-3f86-4526-8bec-fdfb48d4f5a4?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)) | Rótulo mono "05 · FAQ", título serifado à esquerda e o sub à direita, acordeão com "+" e linhas finas | O cabeçalho de todas as seções ("01 · POR QUÊ") e o 08 · Perguntas |
| **Antimetal**, a versão antiga ([Ver no Mobbin](https://mobbin.com/sites/sections/c3f0f630-4b78-4b48-b208-c150877760f5?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)) | Pontos que formam uma figura e ramos que descem pela página | As partículas do herói (pontos → loja → nexo → rosto do robô) e o fio do nexo |
| **OpenAI · ChatGPT** ([a pergunta com a caixa](https://mobbin.com/sites/sections/480ba2cf-3cf2-4682-aaca-8f79f61c8ea4?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [as sugestões](https://mobbin.com/sites/sections/e343d6c7-fc0f-4122-a438-73927bbe573a?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)) | Uma pergunta grande, uma caixa no centro e sugestões que só preenchem a caixa | 09 · Começar ("Por onde começamos?") |
| **Zaro** ([Ver no Mobbin](https://mobbin.com/sites/sections/b755156e-f4ad-413f-b9f9-c55421abe6a0?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)) | A bandeja em volta da caixa, a linha de confiança em mono e as linhas de margem (a "planta" da página) | 09 · Começar, a linha de confiança do herói e as linhas laterais a partir de 1024 px |
| **Runner** ([Ver no Mobbin](https://mobbin.com/sites/sections/2a7bf924-dcef-490b-ae4d-f9ed8bbec018?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)) | Passos numerados com um status em cada ("Waiting" virou "Esperando") e "revisar antes de sair" | 06 · Confiança: os quatro passos ao lado da cena do cartão de aprovação |
| **Giga** ([Ver no Mobbin](https://mobbin.com/sites/sections/4b7ca144-327d-4a66-b75a-647cdd01171d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)) | Números com rótulo mono e um minigráfico por cartão | 04 · Números (com data, plano e quantidade de medições em cada nota, que o Giga não mostra) |
| **Mistral** ([Ver no Mobbin](https://mobbin.com/sites/sections/eb964e84-c2e3-4b92-8f4c-992c756757bc?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)) | A marca no centro, ligada aos nós em volta | 05 · Conexões (o robô no centro do nexo) |
| **Intercom** ([Ver no Mobbin](https://mobbin.com/sites/sections/a118ea56-a475-4f01-ac0d-0220be1b8d51?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)) | Um destaque quente só, cantoneiras e uma conversa curta como prova | O laranja "urucum" (uma vez por tela) e as cantoneiras do manifesto do 01 |
| **Town** ([Ver no Mobbin](https://mobbin.com/sites/sections/a6486bf8-a881-4bf5-a61b-13dd87b89e95?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)) | A janela do app como prova, em vez de ilustração | As molduras das cenas do 03 e do 06 |
| **Aqua** ([Ver no Mobbin](https://mobbin.com/sites/sections/17989b49-8a47-44a9-a375-68df56ceff10?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)) | A pílula de gravação por cima do app | A cena 2/5 · Voz |
| **Claude**, os planos ([Ver no Mobbin](https://mobbin.com/sites/sections/2a178ff0-87fe-469a-9537-cc349c817aeb?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)) | Planos calmos, sem cartão em destaque, e "Tudo do Grátis" no começo da lista | 07 · Planos |

Também olhados na fase de conceito, sem link guardado: Front e Voiceflow (números com rótulo), Serus (o "em breve" honesto), SpaceXAI e Jasper (planos), Framer e Slack (a lista de passos ao lado da janela, como os capítulos do 03), Notion (pessoas desenhadas ao lado de um agente) e Squarespace (pontos formando uma figura calma).

**O que ficou de fora de propósito:** a aurora azul em fundo branco (é o Antimetal antigo e o próprio app; o site usa o cinza quente), logos e depoimentos de clientes, estatísticas de marketing ("40% do tempo", "5x mais rápido"), fotos de pessoas e qualquer número que não saiu de um teste nosso. Os nomes de produtos de terceiros só aparecem nas pílulas "em breve" do 05 · Conexões (WhatsApp, Pix e boleto, Google Maps); se os símbolos deles ficam ou saem é decisão do Luiz (`docs/MIRA_SITE.md` §15).

## 7. Site v2 e a biblioteca React Bits (2026-11-12)

**Referências novas do Luiz para o site (gravações de tela do Mobbin):**

| Site | O que tiramos |
|---|---|
| **Popcorn** | Título de cinco palavras em duas linhas, uma frase, um botão só. Dois celulares de verdade, inclinados, subindo sobre uma aura suave. Três cartões pastel, cada um com um pequeno objeto "físico". Mapa feito de pontos com pílulas espalhadas. |
| **X Money** | Página quase vazia. A caixa preta que se abre com a rolagem e revela o cartão: o produto como objeto físico. Títulos em dois tons (uma linha escura, uma cinza). Um número grande com cartões flutuando em profundidades diferentes. Grade numerada de 01 a 06 com pequenos objetos. |

Regras do Luiz para o site: universo da Luvela (o planeta no centro, a empresa em órbita), título direto, o produto como
objeto físico (celulares e cartões), cenas com o nome **"A Luvela em ação"** (nunca "exemplo"), tudo no presente.

**React Bits (reactbits.dev):** biblioteca aberta de componentes animados para React, de David Haz. Cerca de 215 peças
grátis: 33 animações de texto, 38 animações, 48 componentes e 65 fundos. Índice: https://reactbits.dev/llms.txt. O
código de cada peça fica em `https://reactbits.dev/r/<Nome>-TS-TW.json`.

- **Licença: MIT + Commons Clause.** Pode usar no nosso site e no produto, inclusive comercialmente. Não pode vender nem
  redistribuir os componentes em si. Cada arquivo copiado mantém o aviso de autoria e a licença.
- **O que conferimos no código (12/11):** as peças abaixo não dependem de nenhuma biblioteca pesada, respeitam "menos
  movimento" e param fora da tela.

| Peça | Para quê na Luvela | Cuidado |
|---|---|---|
| **Letter Glitch** (fundo de letras) | O céu de "poeira de dados": 0 e 1 bem fracos, nas cores da marca, que se acalmam e só reagem ao mouse | `characters="01"`; `speed={0}` depois da entrada; nunca verde sobre preto |
| **Decrypted Text** (texto que se decifra) | No Cérebro, os fatos surgem de 0 e 1 até virar a frase de verdade, uma vez | usa `motion`, que já temos; o texto real fica para leitor de tela |
| **Tilted Card** (cartão que inclina) | Cartões físicos que inclinam com o mouse, com reflexo e verso | `gyroscope={false}` (senão pede permissão no iPhone) |
| **Glare Hover** (reflexo) | O brilho do vidro dos celulares e do acabamento dos cartões | só no toque ou no mouse |
| **Star Border** (estrela na borda) | Uma luz fria que percorre a borda do botão principal | cor luar; a luz quente da tela continua sendo uma só |
| **Galaxy**, **Faulty Terminal**, **Scroll Stack**, **Orbit Images**, **Folder** | Ideias de reserva | o Scroll Stack sequestra a rolagem se `smoothScroll` ficar ligado; o Folder tem 2.000 linhas |

- **Fica de fora:** tudo que usa three.js (Lanyard, Fluid Glass, Model Viewer, Hyperspeed), cursores animados, o cartão
  que pede a câmera, esteiras de logos, peças que pedem pacotes de ícones e qualquer animação que não pare sozinha.
- **Como entra no projeto:** em `web/src/site/ui/bits/<Nome>/`, na versão TS + Tailwind, com as cores trocadas pelos
  nossos tokens, só as variações que usamos e o aviso de licença no topo do arquivo.

## 8. Movimento: como os melhores sites animam, e o que vale para a Luvela

Pesquisa de 13/11/2026. O Luiz mandou um vídeo sobre motion graphics feitos com IA e pediu para a gente estudar cada
vez mais, porque isso é muito bom para sites profissionais e a Apple usa muito. Esta seção junta o que o vídeo mostra,
como a Apple liga as seções, as técnicas que os navegadores têm hoje e as regras de ofício, e termina numa proposta: o
kit de movimento da Luvela. Nenhum código mudou. O que vale para a página continua em `docs/MIRA_SITE.md` (seções 4, 5,
9 e 13); nada daqui entra lá antes de o Luiz e a direção de design aprovarem.

**De onde partimos.** O site já tem a base certa: uma língua só para a rolagem (`--p` de 0 a 1 em `[data-scrub]`,
escrito por `enhance/scrub.ts`), três curvas (`--ease-ui`, `--ease-morph` e `--ease-pop`, em `site.css`), entradas de
uma vez (`[data-reveal]`), a história do herói que toca uma vez em 3,4 s, a órbita girando em CSS puro com botão de
pausa, e tudo parado com menos movimento, economia de dados ou sem JavaScript. O passeio inteiro pesa cerca de 220 KB e
o H1 é o LCP em 0,7 s no celular. O que falta para a página parecer **um sistema só** é ligação entre as seções, não
mais efeitos.

### 8.1 O que o vídeo ensina

O vídeo: [10 GitHub Repos to 10x Your AI Motion Graphics](https://www.youtube.com/watch?v=aD9X6Lc3dVk&list=PLGfhIOAte75s&index=2).
É do canal Matt Penny | Applied AI e tem cerca de 13 minutos. Foi lido pela transcrição e pela descrição (13/11/2026); as
imagens dele não foram vistas. A lista dos dez repositórios é a da descrição, e cada um foi conferido na página do GitHub.

- **A tese:** um agente de IA (o Claude Code, por exemplo), com os repositórios certos, faz motion graphics de nível
  profissional escrevendo código que desenha quadro a quadro e vira vídeo. Os repositórios dão ao agente estilos,
  regras de direção, 3D, física, efeitos e análise de música. Os exemplos que ele narra: explicações em estilo isométrico e de papel recortado, gráficos em 3D com voo de câmera, um produto aberto em peças no Blender, um mascote com emoções para vídeos explicativos, brilho e profundidade de campo no acabamento, e cortes no tempo da música em vídeos de lançamento.
- **O que mais vale para nós são os guias escritos, não o código:** `ANIMATION_GUIDE.md` (Claude Animation Base),
  `DIRECTOR.md` (Lemo Opuscar), `aesthetic-rules.md` e `music-beat-sync.md` (Video ShotCraft). Eles ensinam tempo,
  tempo de leitura, contenção, luz e "atuação" de personagem: as mesmas regras que fazem uma página da Apple parecer
  cara (seção 8.4).
- **A nota honesta:** essas ferramentas fazem **vídeo**. Nove das dez rodam fora do navegador: geram um MP4, mexem no
  Blender ou analisam áudio. A única que rodaria dentro da página é o three.js, e ele sozinho pesa 181 KB (gzip), quase
  o passeio inteiro do nosso site, que evita three.js de propósito. Elas servem para um filme de lançamento ou para
  imagens prontas. O movimento da página continua sendo CSS e o nosso motor pequeno.

| # | Repositório | O que é | Licença | Serve para nós? |
|---|---|---|---|---|
| 1 | [Lemo Opuscar](https://github.com/lemomo-ai/lemo-opuscar) | Kit para o Claude Code fazer filmes curtos só com código (canvas, WebGL, voz, música, ffmpeg), com 99 estilos e o `DIRECTOR.md` | Código MIT; textos e estilos CC BY-NC 4.0 (uso comercial pede licença à parte) | O `DIRECTOR.md` já; o resto, só num filme de lançamento e sem os estilos |
| 2 | [three.js](https://github.com/mrdoob/three.js) | Biblioteca 3D (WebGL e WebGPU) | MIT | Não no site; só para renderizar um planeta fora dele |
| 3 | [pixelfx](https://github.com/patch-gg/pixelfx) | 244 efeitos em pixel art, cada um num canvas | MIT (a fonte Patch Pixel fica de fora) | Não: o estilo é de outro universo; vale só a ideia de preparar, segurar e voltar |
| 4 | [Blender MCP](https://github.com/ahujasid/mcp-for-blender) | Liga um assistente de IA ao Blender | MIT, projeto da comunidade | Talvez, fora do site, para um planeta 3D; roda Python sem trava e tem telemetria ligada por padrão |
| 5 | [awesome-opus5-5-videos](https://github.com/yihui-dev/awesome-opus5-5-videos) e [opus-video-prompts](https://github.com/joeseesun/opus-video-prompts) | Listas de vídeos feitos com IA e os pedidos por trás deles | A primeira lista é MIT; os pedidos são dos autores, e a segunda não tem licença | Só para estudar o vocabulário; nada se copia |
| 6 | [Claude Animation Base](https://github.com/JohnHeibel/ClaudeAnimationBase) | Kit de desenho animado 2D (p5.js) com guia de animação e receita de emoções | MIT | Sim, como método para o robô e a lua; o código não |
| 7 | [React Rapier](https://github.com/pmndrs/react-three-rapier) | Física (Rapier, WASM) para cenas three.js em React | MIT | Não no site |
| 8 | [React Postprocessing](https://github.com/pmndrs/react-postprocessing) | Brilho, profundidade de campo e grão para cenas three.js | MIT | Não no site; só no acabamento de um vídeo renderizado |
| 9 | [librosa](https://github.com/librosa/librosa) | Análise de áudio em Python (batidas, ritmo) | ISC | Só para cortar um filme no tempo da música |
| 10 | [Video ShotCraft](https://github.com/Vincentwei1021/video-shotcraft) | Monta vídeos de produto com Remotion a partir de prints e textos nossos; 124 receitas | Apache-2.0 (o Remotion tem licença própria, não conferida) | O mais útil para um filme de lançamento; as regras de qualidade valem para o site |

Estrelas, versões e contagens estão como as páginas mostravam em 13/11/2026. Nada foi instalado, clonado ou rodado.

### 8.2 Como a Apple conecta as seções

Não abrimos uma página de produto da Apple de 2026. Os padrões abaixo são os conhecidos dessas páginas, e o detalhe
técnico (a sequência de imagens dos AirPods Pro) vem de um estudo do CSS-Tricks de 2020. A ideia geral: a rolagem do
visitante é a linha do tempo do filme, e um objeto só atravessa a página.

| Padrão | Como funciona | Na Luvela |
|---|---|---|
| **Momento preso** | Uma seção bem alta (3 a 5 telas) segura um palco do tamanho da janela (`position: sticky`). Enquanto ele fica preso, a distância rolada vira o progresso da animação lá dentro. A rolagem é a do navegador, nunca sequestrada. | No máximo um ou dois. Cada momento preso alonga a página, e no celular isso cansa. |
| **Um objeto que viaja** | O mesmo objeto passa de seção em seção e muda de papel: grande no topo, de lado na seção seguinte, pequeno num detalhe. O olho segue o objeto, e a página parece uma coisa só. | O planeta. Hoje o símbolo aparece no herói, na órbita, no Cérebro (a lua) e no cartão de aprovação, mas cada um é um desenho separado: o planeta ainda não viaja. |
| **Troca de cor entre seções** | O fundo inteiro, e o texto junto, passa de escuro para claro (ou o contrário) enquanto uma seção dá lugar à outra, em vez de uma borda dura. | O ritmo noite → papel → noite (o painel de Confiança) → papel → noite (o envelope de Começar). Hoje as passagens são bordas; só a folha de Em ação sobe 40 px sobre o herói. |
| **Frase entre momentos** | Depois de cada momento animado vem uma parte parada, com uma frase grande e muito espaço. O descanso é o que faz o momento seguinte valer. | Os títulos em dois tons já fazem esse papel; falta a regra do ritmo (seção 8.4). |
| **Filme esfregado pela rolagem** | Quadros prontos desenhados num canvas, um por posição de rolagem. Nos AirPods Pro eram 148 imagens, o canvas preso na tela e a página com cerca de 5 telas de altura. Em tela pequena ou conexão lenta, a Apple mostra uma imagem parada. | Só se um dia houver um planeta renderizado (seção 8.5). O planeta desenhado por código pesa quase nada e fica nítido em qualquer tamanho. |

**O que isso quer dizer para nós:** a sensação de sistema conectado vem de três coisas baratas, nenhuma pede
biblioteca: o planeta como objeto que viaja, a troca de céu entre as seções e o ritmo momento, frase, momento.

### 8.3 As técnicas, em uma tabela

Suporte conferido em 13/11/2026 (MDN, caniuse, blogs do WebKit e do Chrome); as porcentagens são do uso no mundo. "Peso"
é o que a técnica acrescenta à página. "Sem suporte" é o que vê quem tem um navegador que não conhece a técnica.

| Técnica | O que dá | Suporte hoje | Peso | Sem suporte | Onde no nosso site |
|---|---|---|---|---|---|
| **Animação ligada à rolagem** (`animation-timeline` com `scroll()` e `view()`, `animation-range`) | O mesmo `@keyframes` de sempre, com o progresso vindo da rolagem, quase sem trabalho na linha principal do navegador | Chrome e Edge 115+, Firefox 159+, Safari e iOS 26+; cerca de 89%. Baseline desde 27/10/2026 | 0 KB de JS | O estado de descanso de hoje, ou o `--p` atual | Herói (o sistema que sobe), Em ação (os celulares que sobem), Começar (o envelope), a troca de céu, o planeta que viaja |
| **Momento preso** (`position: sticky` + `view-timeline-name` + `timeline-scope`) | O "momento" da Apple, com subpassos por faixa (`contain 20% contain 40%`) | Igual à de cima (`timeline-scope`: Chrome 116+) | 0 KB de JS | O palco mostra o estado final, ou vira painéis empilhados | Um só, a escolher: Confiança (os quatro cartões chegam um por vez em volta da frase) ou a passagem do herói para Em ação. Nunca dentro da ilha de Em ação, que já tem a cena dela |
| **Gatilho de rolagem** (`animation-trigger`, `timeline-trigger`) | Uma animação no tempo que começa quando o elemento cruza um ponto e volta quando ele sai | Só Chrome e Edge 146+; cerca de 70%; sem Safari e sem Firefox | 0 KB | O `reveal.ts` de hoje (IntersectionObserver) | Não vale trocar agora: o `[data-reveal]` já faz isso em todos os navegadores |
| **Transição de vista na mesma página** (View Transitions) | Um elemento se transforma entre dois estados depois de um toque | Chrome 111+, Firefox 144+, Safari 18+; cerca de 93% | 0 KB de biblioteca | A troca acontece na hora | Trocar de situação em Em ação, o seletor Papel / Lida da nota, o baralho no celular |
| **Transição de vista entre páginas** (`@view-transition`) | O planeta passa de uma página para a outra sem corte | Chrome e Edge 126+, Safari 18.2+; Firefox não | 0 KB | Navegação normal | A passagem do site para o cadastro (seção 11 do MIRA_SITE), só no build do app |
| **Propriedade registrada** (`@property`) | Animar um ângulo, uma cor ou uma porcentagem dentro de gradientes e máscaras | Chrome 85+, Firefox 128+, Safari 16.4+; cerca de 96% | 0 KB | O valor final | Já usamos no brilho do botão e na órbita; serve também para a cor do céu |
| **Curva de mola** (`linear()` com muitos pontos) | Molas e pequenos quiques em CSS puro | Chrome 113+, Firefox 112+, Safari 17.2+; cerca de 94% | Alguns bytes de CSS | `--ease-pop` | Só em "Confirmar" e no robô; nunca no que é ligado à rolagem |
| **Órbita em CSS** (`sin()`, `cos()`, `offset-path`) | Órbitas de verdade, com metade da frente e metade de trás | `sin()` cerca de 95% (Safari 15.4+); `offset-path` cerca de 97% | 0 KB | A órbita parada | **Já usamos** em "Na órbita". Serve também para os cartões do herói depois da história |
| **Recorte e máscara** (`clip-path`, `mask-image`) | Revelar em vez de deslizar: a folha de cantos redondos, o "eclipse" | Máscaras cerca de 97% (Safari 15.4+); `clip-path` com formas simples em todos | 0 KB, mas pode redesenhar a cada quadro (medir) | O conteúdo aparece inteiro | A folha de Em ação subindo sobre o herói; a lua do Cérebro |
| **Troca de céu** (uma camada noite que entra e sai por opacidade) | A passagem escuro e claro da Apple, com o contraste certo em todo quadro | Igual à primeira linha | 0 KB; opacidade é barata | A borda reta de hoje | Herói → Em ação, Cérebro → Confiança, Confiança → Planos, Perguntas → Começar |
| **Texto por palavra** (`@starting-style`, `sibling-index()`) | Títulos que sobem linha a linha ou palavra a palavra | `@starting-style` cerca de 93%; `sibling-index()` cerca de 86%, com reserva (`--i` escrito pelo servidor) | 0 KB; o corte em palavras é feito no servidor | O título parado | A segunda linha dos H2. **Nunca o H1** (é o LCP) e nunca o texto corrido |
| **Paralaxe em camadas** | Profundidade: poeira, planeta e cartões em velocidades diferentes | Igual à primeira linha | 0 KB | Camadas paradas | Só no herói, de leve; desliga por inteiro com menos movimento |
| **Sequência de imagens ou vídeo esfregado** (canvas, `requestVideoFrameCallback`, WebCodecs) | Um filme renderizado controlado pela rolagem | `requestVideoFrameCallback`: Baseline 2024; WebCodecs cerca de 96% (Safari 26+) | **Alto**: 1,5 a 2,5 MB por momento, no mínimo | Uma imagem parada | Só se o Luiz quiser um planeta renderizado, e nunca acima da dobra (seção 8.5) |
| **`content-visibility: auto`** | Pula o desenho das seções fora da tela | Chrome 85+, Firefox 125+, Safari 18+; cerca de 95% | 0 KB | Desenha tudo | **Já usamos** (com a classe `cv-full` dos pulos de âncora). Falta testar junto com `view()` e com palco preso: não achamos fonte sobre isso |

**Regras para escrever com essas técnicas:**
- `animation-timeline` vem sempre **depois** do atalho `animation`, porque o atalho zera ela (guia do WebKit).
- Tudo dentro de `@supports (animation-timeline: view())` e de `@media (prefers-reduced-motion: no-preference)`.
- Só `transform` e `opacity`; `filter` e `clip-path` de vez em quando, medindo. Nenhuma fonte primária diz o que cada
  navegador anima fora da linha principal além desses dois.
- A animação ligada à rolagem virou Baseline há duas semanas: o `scrub.ts` de hoje fica como reserva por um tempo.

### 8.4 Regras de ofício

**Tempo** (IBM Carbon, Material pela documentação do Flutter, web.dev e o guia de interface da Apple). Quatro faixas:

| Faixa | Duração | Para quê | Hoje no site |
|---|---|---|---|
| Toque | até 150 ms | Passar o mouse, apertar, ligar e desligar | 150 ms nos botões |
| Curta | 200 a 300 ms | Cartões, pílulas, troca de texto | 200 a 300 ms |
| Média | 400 a 500 ms | Painéis e movimentos grandes | 400 a 450 ms |
| Longa | 700 a 1.000 ms | Só o momento principal de cada seção | 700 e 900 ms (herói, brilho do botão, órbita) |

- O que é ligado à rolagem não tem duração: segue o dedo.
- A saída é mais curta que a entrada, cerca de 75% dela (síntese nossa, não regra de uma fonte).
- Nada bloqueia o toque enquanto anima: ninguém espera uma animação (Apple).

**Curvas: uma por papel.**
- `--ease-ui` (0.22, 1, 0.36, 1): tudo que **chega**. Sai rápido e pousa macio, perto da entrada expressiva do Carbon e
  da "emphasized decelerate" do Material.
- `--ease-morph` (0.65, 0, 0.35, 1): o que **fica na tela e muda** de forma ou de lugar (o planeta que acopla, a troca
  de situação).
- `--ease-pop` (0.2, 1.35, 0.35, 1): passa do ponto e volta. Só nas reações do robô e em uma confirmação por tela;
  nunca em texto ou layout.
- Falta uma: a de **saída**, que acelera, perto de `cubic-bezier(0.4, 0, 1, 1)`.
- `linear` só no que é ligado à rolagem e nos giros contínuos (a órbita). Fora disso, velocidade constante parece barata.

**Um foco por vez.** Cada momento tem uma frase e um sujeito que se mexe; o resto espera ele assentar. Primeiro a causa,
depois a reação, nunca as duas juntas. Tempo de leitura: cerca de (letras ÷ 15 + 1,5) s antes da próxima mudança. É a
regra do `DIRECTOR.md` para o inglês; usamos para o português como ponto de partida. Num momento preso, esse tempo vira
altura: a faixa de rolagem de cada frase precisa caber a leitura numa rolagem normal. Para ir mais rápido, menos
palavras, nunca cortar antes de a pessoa ler.

**Escalonar.** 40 a 60 ms entre itens, o grupo inteiro em até 300 a 400 ms, com o intervalo encolhendo um pouco nos
últimos (o grupo acelera, como cartas sendo dadas). Depois, uma parada. O principal mexe primeiro; rótulo e sombra vêm
60 a 100 ms depois. Hoje as onze pílulas da órbita saem a cada 120 ms (`orb-in`): a última começa em 1,2 s e o grupo
termina em 1,9 s, acima do teto.

**Continuidade.** Toda entrada de seção continua a anterior: nada abre do nada nem para de repente. O que voa pousa num
lugar de verdade do layout, sem flutuar por cima do conteúdo. Um gesto característico por página (para nós, o céu de
dados virando o planeta), e a página termina ecoando o começo: o envelope noite de Começar já faz isso.

**Ritmo.** Momento (animado) → Frase (parada, título grande, espaço) → Momento. No máximo 3 ou 4 momentos animados por
página.

**Luz.** Uma fonte só: a luz do planeta (já é regra, uma luz quente por tela). Grão, se um dia entrar, fica parado, de
2 a 4% e só em fundo escuro, nunca animado sobre texto (ideia nossa, não conferida em fonte).

**O que não animar.** Texto corrido, preços, campos de formulário, navegação, o H1, as respostas das perguntas e tudo
que se toca muitas vezes. Nada de paralaxe em texto, gradiente em laço ou tremida. A informação nunca está só no
movimento.

**Velocidade e acessibilidade (não se negocia):**
- **Menos movimento.** Todo movimento que não é essencial fica dentro de `@media (prefers-reduced-motion:
  no-preference)`, então o padrão é calmo. No canvas, `matchMedia`. Trocar movimento por esmaecer, não por nada. Já é
  assim no site (seção 5.4 do MIRA_SITE e `enhance/prefs.ts`).
- **A regra da pausa (WCAG 2.2.2, nível A).** O que começa sozinho (inclusive quando a pessoa rola até ele), dura mais
  de 5 s e fica ao lado de outro conteúdo precisa de um jeito de pausar, parar ou esconder. Hoje estamos dentro: a
  história do herói dura 3,4 s, a cena de Em ação para em `waiting` com cerca de 4,5 s (o teste exige menos de 5.000
  ms) e a órbita, que gira sem fim, tem o botão "Pausar a órbita". **Tudo o que for novo e tocar sozinho fica abaixo de
  5 s ou ganha um botão de pausa visível.** O que é ligado à rolagem para quando a pessoa para de rolar: é a pausa
  natural.
- **Paralaxe e movimento decorativo da rolagem (WCAG 2.3.3).** Dá para desligar, com menos movimento.
- **Economia de dados.** Só o Chromium avisa (o cabeçalho `Save-Data` e `navigator.connection.saveData`, cerca de
  79%); `prefers-reduced-data` não funciona em navegador nenhum. Como a página é feita no servidor, ele pode ler o
  cabeçalho e nem mandar vídeo ou sequência (com `Vary: Save-Data`). Safari e Firefox não avisam, então o que for pesado
  fica abaixo da dobra e opcional de qualquer jeito.
- **Orçamentos.** Os do Google, no percentil 75: LCP até 2,5 s, INP até 200 ms, CLS até 0,1. Os nossos (seção 13.2 do
  MIRA_SITE) são mais duros e continuam valendo: JavaScript inicial de 6 KB, motor do herói de 10 KB, CLS até 0,05 (o
  medido é 0) e o H1 como LCP. Movimento novo só entra se não mexe em nenhum deles.
- **Só `transform` e `opacity`.** No exemplo do web.dev, animar `top` e `left` perdeu 50% dos quadros e `transform`,
  nenhum. `will-change` só logo antes de animar, e sai depois. Todo canvas, vídeo e cartaz com o espaço reservado
  (`aspect-ratio`).
- **Nunca sequestrar a rolagem**, e nunca carregar tarde (`loading="lazy"`) o maior elemento da primeira tela.

### 8.5 Imagens e vídeo gerados

**Quando vale.** Só quando o que se quer mostrar não dá para desenhar com código leve: um planeta com material e luz de
verdade (renderizado no Blender, ou com three.js fora do site), um filme de lançamento para as redes, uma foto de
produto. No site, o padrão continua o planeta desenhado por código; filmagem é um extra.

**Três jeitos de mostrar o que foi feito fora:**
1. **Laço curto:** `<video autoplay muted loop playsinline>`, WebM primeiro e MP4 depois, nunca GIF (no web.dev, um GIF
   de 3,7 MB virou um MP4 de 551 KB e um WebM de 341 KB). Se passar de 5 s ao lado de texto, ganha pausa (8.4).
2. **Sequência de imagens num canvas** (o jeito dos AirPods): quadros numerados, um por posição de rolagem.
3. **Vídeo com transparência:** a "alfa empilhada" (a cor em cima, a transparência embaixo, juntadas por um pequeno
   shader WebGL) deu 460 kB em AV1, contra 1,1 MB em VP9 e 3,4 MB em HEVC (Jake Archibald, 2024).

**Formatos e tamanhos.** Os tamanhos-alvo são estimativa nossa, não de uma fonte.

| Peça | Formato | Alvo no celular | No computador |
|---|---|---|---|
| Imagem parada (o cartaz) | AVIF → WebP → JPEG num `<picture>`, com `srcset` e no máximo 2x de densidade | 60 a 150 KB em AVIF, cerca de 1.080 px | Uma largura a mais no `srcset`, no tamanho em que aparece |
| Laço ambiente | WebM (VP9 ou AV1) primeiro, MP4 H.264 depois, sem áudio, com `faststart` | 300 KB a 1 MB, 4 a 6 s em 720p | 1080p só se aparecer nesse tamanho |
| Sequência esfregada | 60 a 90 quadros em AVIF ou WebP, de 720 a 960 px | 15 a 30 KB por quadro, 1,5 a 2,5 MB no total | Não mostrar no celular fraco: imagem parada |

AVIF funciona em cerca de 97% (Safari 16.4+). AV1 em vídeo no Safari é só parcial (17+), por isso o MP4 H.264 fica
sempre como reserva. Nunca codificar maior do que o tamanho em que a peça aparece.

**Esfregar sem engasgar.** Um vídeo comum tem um quadro-chave a cada alguns segundos, e pular para um ponto qualquer
engasga. Para esfregar, todo quadro precisa ser chave (`-g 1`), o que deixa o arquivo 5 a 10 vezes maior: cerca de 8 MB
em MP4 a 1.280 px e 30 quadros por segundo, contra 1 a 2 MB do normal. Exemplo (ferramenta de build, roda fora do site):

```
ffmpeg -i in.mov -vf scale=1280:-2 -r 30 -movflags faststart -vcodec libx264 -crf 23 -g 1 -pix_fmt yuv420p -an out.mp4
```

- `-g 2` a `-g 6` é um meio-termo entre tamanho e suavidade.
- Em clipe curto (menos de 90 quadros), com transparência, ou no iPhone (onde o pulo no vídeo é o menos previsível), a
  sequência de imagens costuma ganhar.
- Os quadros são decodificados antes (`img.decode()` ou `ImageBitmap`) e desenhados num `requestAnimationFrame`, sem
  trocar o `src` dentro do laço de desenho.

**Carregar.**
- O cartaz vem primeiro. Se ele for o maior elemento da tela, vira o LCP: `fetchpriority="high"` e nunca
  `loading="lazy"`. No nosso caso o H1 continua sendo o LCP, então nenhuma filmagem fica acima da dobra.
- Abaixo da dobra: `preload="none"`, o cartaz, e um IntersectionObserver que põe o `src` quando a peça chega perto (o
  `loading="lazy"` em vídeo só existe no Chrome e no Edge 150+).
- Sequências e motores carregam depois do `load`, numa folga do navegador, como o motor do herói.
- Com menos movimento, economia de dados, tela pequena ou aparelho fraco: só a imagem parada, como a Apple faz.
- Toda peça passa por um script de build (sharp ou ffmpeg), nunca exportada à mão.

**Checklist antes de qualquer imagem ou clipe gerado entrar no site:**
- [ ] Combina com a marca: noite, papel, luar e uma luz quente só; nada de verde sobre preto, nada de estilo de outro
  universo (pixel art, aquarela, desenho animado).
- [ ] Não inventa produto: mostra só o que a Luvela faz hoje (MIRA_PRODUCT, princípio 3). Nada de tela falsa, número
  de marketing ou integração que ainda não existe.
- [ ] Sem logo, rosto ou marca de terceiros, e sem pessoas reais.
- [ ] Licença clara de tudo que entrou (modelo, estilo, música, peça 3D). Estilo CC BY-NC não entra.
- [ ] Comprimido dentro do alvo da tabela, no tamanho em que aparece, com AVIF ou WebP e a reserva.
- [ ] Tem a imagem parada para menos movimento, economia de dados e sem JavaScript, e o espaço reservado (CLS 0).
- [ ] Fica abaixo da dobra e carrega depois da primeira tela; o H1 continua sendo o LCP.
- [ ] Decorativo: `aria-hidden` ou texto alternativo vazio. Se carrega informação, ela também está em texto.
- [ ] Se toca sozinho por mais de 5 s, tem pausa.
- [ ] Medido de novo no perfil de celular da seção 13.2 do MIRA_SITE antes de subir.

### 8.6 O kit de movimento da Luvela (proposta)

Oito movimentos com nome, que o site e o app podem dividir, para tudo se mexer do mesmo jeito. Os números vêm das faixas
da seção 8.4 e do que o site já usa. São proposta até o Luiz e a direção de design aprovarem. Junto das três curvas,
entrariam no `site.css` (e no app) quatro durações, `--dur-1` 120 ms, `--dur-2` 240 ms, `--dur-3` 400 ms e `--dur-4`
700 ms, e a curva de saída `--ease-exit` (`cubic-bezier(0.4, 0, 1, 1)`).

| Movimento | O que é | Duração | Curva | Com menos movimento | Onde |
|---|---|---|---|---|---|
| **Pousar** | Um cartão, bandeja ou rótulo chega: opacidade e 8 px para cima | 350 ms (o `[data-reveal]` de hoje); em grupo, 50 ms entre itens e o grupo inteiro em até 350 ms | `--ease-ui` | Aparece já no lugar | Todas as seções; no app, cartões e avisos novos |
| **Grudar** | A pílula-adesivo chega com um leve giro e assenta | 300 ms, escalonado como o Pousar | `--ease-pop` | Já no lugar | As pílulas da órbita; no app, as etiquetas |
| **Trocar o céu** | Uma camada noite entra ou sai por opacidade quando uma seção dá lugar à outra. O texto troca de cor de uma vez, no meio, sem passar por cinza | Ligado à rolagem: o primeiro terço da entrada da seção | `linear` | A borda reta de hoje | Herói → Em ação, Cérebro → Confiança, Confiança → Planos, Perguntas → Começar |
| **Acoplar** | O planeta deixa o herói e pousa no lugar dele na seção seguinte, menor e de lado. Um objeto só, que muda de papel | Ligado à rolagem dentro da página; 400 a 700 ms quando vem de um toque (âncora, troca de página) | `linear` na rolagem; `--ease-morph` no toque | Cada seção mostra o símbolo parado, como hoje | Herói → Órbita → Cérebro (a lua) → Começar; no app, a passagem do site para o cadastro e a "u vira a lua" |
| **Girar a órbita** | Pílulas e cartões andam na órbita, com metade da frente e metade de trás | Como hoje: uma volta em 90 s (72 s na órbita de dentro), com o botão de pausa. Opção: ligar à rolagem (até 30° por altura de janela), que dispensa o botão | `linear` | Órbita parada (em fileiras no celular) | A órbita; os cartões do herói depois da história |
| **Resolver** | 0s e 1s viram o texto, da esquerda para a direita, uma vez | 350 ms (rótulos), 600 ms (fatos do Cérebro), 900 ms ("Me contar"), como hoje | A do `decode` | O texto final | Rótulos mono e Cérebro; no app, um fato novo no Cérebro |
| **Confirmar** | O ok: uma pequena preparação (escala 0,98), um pop até 1,03 que assenta, e a cor muda | 100 ms + 300 ms; a cor em 300 ms | `--ease-ui` na preparação, `--ease-pop` no pop | Só a cor muda | O cartão de aprovação em Em ação; no app, o recibo depois do ok |
| **Piscar e olhar** | O robô pisca uma vez quando chega e segue o ponteiro com os olhos | O tempo do próprio robô (`createRobotController`; o site não edita o robô) | A do robô | Sem piscar e sem seguir | Começar; no app, onde o rosto aparece |

Regra de **saída** para todos: `--ease-exit`, em cerca de 75% da duração da entrada.

**A lua como personagem, sem virar desenho infantil** (receita do `ANIMATION_GUIDE.md`, em escala pequena). Cinco
estados: descanso, ouvindo (inclina de leve para a caixa e a luz aumenta), pensando (pontos andando na órbita ou uma
varredura lenta de luz), pronto (um pop pequeno com `--ease-pop`, que assenta) e atenção (a cor muda rápido, sem
tremer). Toda troca segue a mesma ordem: preparação de 80 a 120 ms, a troca, um assentar de 200 a 300 ms que passa um
pouco do ponto, e a cor em 300 a 400 ms. Nada troca de estalo, nada de balão de texto. No site, nenhum estado fica em
laço (regra que já vale). No app, se o descanso "respirar", a amplitude é de 1% e a respiração para sozinha: a Apple
pede cuidado com oscilação longa perto de um ciclo de 5 s (0,2 Hz). Com menos movimento, os estados mudam só pela cor.

**Para decidir (Luiz e direção de design):**
1. O planeta vira um objeto que viaja pela página (Acoplar), ou continua um símbolo separado em cada seção?
2. Qual parte ganha o único momento preso: Confiança, a passagem do herói para Em ação, ou nenhuma?
3. A órbita continua girando no tempo, com o botão de pausa, ou passa a girar com a rolagem?
4. Filmagem renderizada no site: sim ou não? Se sim, quem faz (o Blender MCP pede uma máquina separada e cuidado,
   seção 8.1) e com que orçamento de bytes.
5. Filme de lançamento com o Video ShotCraft: conferir antes a licença do Remotion.
6. As quatro durações e a curva de saída entram no `site.css` e no app?
7. As pílulas da órbita passam de 120 ms para cerca de 50 ms entre uma e outra?

### Fontes (todas lidas em 13/11/2026)

**O vídeo e os repositórios**
- Vídeo: https://www.youtube.com/watch?v=aD9X6Lc3dVk&list=PLGfhIOAte75s&index=2 (só o título veio)
- Lemo Opuscar: https://github.com/lemomo-ai/lemo-opuscar · https://github.com/lemomo-ai/lemo-opuscar/blob/main/DIRECTOR.md
- three.js: https://github.com/mrdoob/three.js · https://github.com/mrdoob/three.js/releases · tamanho em
  https://bundlephobia.com/package/three
- pixelfx: https://github.com/patch-gg/pixelfx
- Blender MCP: https://github.com/ahujasid/mcp-for-blender
- https://github.com/yihui-dev/awesome-opus5-5-videos · https://github.com/joeseesun/opus-video-prompts
- Claude Animation Base: https://github.com/JohnHeibel/ClaudeAnimationBase ·
  https://github.com/JohnHeibel/ClaudeAnimationBase/blob/main/ANIMATION_GUIDE.md
- React Rapier: https://github.com/pmndrs/react-three-rapier · React Postprocessing: https://github.com/pmndrs/react-postprocessing
- librosa: https://github.com/librosa/librosa · https://pypi.org/project/librosa/
- Video ShotCraft: https://github.com/Vincentwei1021/video-shotcraft ·
  https://github.com/Vincentwei1021/video-shotcraft/blob/main/references/aesthetic-rules.md ·
  https://github.com/Vincentwei1021/video-shotcraft/blob/main/references/music-beat-sync.md

**Rolagem, transições e CSS**
- https://developer.mozilla.org/en-US/docs/Web/CSS/animation-timeline · https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_scroll-driven_animations
- https://caniuse.com/mdn-css_properties_animation-timeline · https://caniuse.com/mdn-css_properties_timeline-scope
- https://web-platform-dx.github.io/web-features-explorer/features/scroll-driven-animations
- https://webkit.org/blog/17101/a-guide-to-scroll-driven-animations-with-just-css/ (WebKit, 20/06/2025)
- https://developer.chrome.com/blog/scroll-animation-performance-case-study
- https://developer.chrome.com/blog/scroll-triggered-animations (12/12/2025) · https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Animation_triggers · https://caniuse.com/mdn-css_properties_animation-trigger
- https://developer.chrome.com/blog/new-in-web-ui-io26 (01/07/2026)
- https://developer.mozilla.org/en-US/docs/Web/API/View_Transition_API · https://caniuse.com/view-transitions ·
  https://caniuse.com/cross-document-view-transitions ·
  https://web-platform-dx.github.io/web-features-explorer/features/cross-document-view-transitions
- https://web.dev/blog/same-document-view-transitions-are-now-baseline-newly-available (visto só no resultado da busca)
- https://caniuse.com/css-motion-paths · https://caniuse.com/mdn-css_types_sin · https://caniuse.com/mdn-css_at-rules_property
- https://caniuse.com/mdn-css_types_easing-function_linear-function · https://developer.mozilla.org/en-US/docs/Web/CSS/easing-function/linear ·
  https://developer.chrome.com/docs/css-ui/css-linear-easing-function · https://developer.mozilla.org/en-US/blog/custom-easing-in-css-with-linear/
- https://caniuse.com/css-masks · https://caniuse.com/mdn-css_at-rules_starting-style · https://caniuse.com/mdn-css_types_sibling-index
- https://caniuse.com/css-content-visibility · https://web.dev/articles/variable-fonts

**Imagens, vídeo e carregamento**
- https://css-tricks.com/lets-make-one-of-those-fancy-scrolling-animations-used-on-apple-product-pages/ (22/05/2020)
- https://www.hontran.dev/blog/scroll-scrubbed-video-stutters-fix (09/07/2026)
- https://gist.github.com/jamespantalones/7e19ed338874458e868de8659ed3e823 e https://engineered.at/articles/scrubbing-videos-using-javascript (só o resumo da busca)
- https://developer.mozilla.org/en-US/docs/Web/API/HTMLVideoElement/requestVideoFrameCallback · https://caniuse.com/webcodecs ·
  https://caniuse.com/mdn-api_imagedecoder · https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement/decode
- https://web.dev/articles/replace-gifs-with-videos · https://jakearchibald.com/2024/video-with-transparency/
- https://web.dev/articles/compress-images-avif · https://web.dev/learn/images/avif · https://web.dev/articles/serve-responsive-images
- https://ffmpeg.org/ffmpeg-codecs.html · https://caniuse.com/avif · https://caniuse.com/av1 · https://caniuse.com/webm
- https://web.dev/articles/optimize-lcp · https://web.dev/articles/lcp · https://web.dev/articles/lazy-loading-video ·
  https://caniuse.com/mdn-html_elements_video_loading · https://caniuse.com/mdn-html_elements_img_fetchpriority

**Ofício, desempenho e acessibilidade**
- https://carbondesignsystem.com/elements/motion/overview/
- https://api.flutter.dev/flutter/material/Durations-class.html · https://api.flutter.dev/flutter/material/Easing/emphasizedDecelerate-constant.html ·
  https://api.flutter.dev/flutter/material/Easing/standard-constant.html
- https://web.dev/articles/choosing-the-right-easing · https://web.dev/articles/animations-guide · https://web.dev/articles/vitals
- https://developer.apple.com/tutorials/data/design/human-interface-guidelines/motion.json (o guia de movimento da Apple)
- https://ixdf.org/literature/article/ui-animation-how-to-apply-disney-s-12-principles-of-animation-to-ui-design
- https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html · https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html
- https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion · https://web.dev/articles/prefers-reduced-motion
- https://web.dev/articles/optimizing-content-efficiency-save-data · https://caniuse.com/mdn-api_networkinformation_savedata ·
  https://caniuse.com/mdn-css_at-rules_media_prefers-reduced-data

**O que ficou sem conferir:** o vídeo em si; uma página da Apple de 2026; o que cada navegador anima fora da linha
principal além de `transform` e `opacity`; `content-visibility` junto com `view()` e palco preso; a licença do
Remotion; a data exata do Firefox 159 (deduzida do selo Baseline do MDN); e os tamanhos-alvo da seção 8.5, que são
estimativa nossa.
