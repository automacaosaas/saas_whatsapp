# 07 · UX: a Mira que flutua e ouve, a marca da empresa, lembretes, notas e cobranças

> Pesquisa de 2026-11-08 no Mobbin (o Luiz assina o Pro) e em fontes oficiais da web. Complementa o `docs/MIRA_UI_REFERENCES.md`, que já cobriu as telas de hoje, com o que a visão nova pede: a Mira flutuando em todas as telas e recebendo áudio, a marca de cada empresa nas configurações, lembretes, notas fiscais, cobranças com dia de vencimento por cliente, primeiro uso por tipo de negócio e sugestões a partir dos dados. Também propõe a identidade visual da Mira como assistente, a **Íris**.
> Nada aqui muda código. Cada número traz fonte e data. O que não deu para confirmar está marcado **a confirmar**.
> Os valores em R$ usam a mesma taxa do documento 04 desta pesquisa: **R$ 5,147 por US$**. Essa taxa sai da tabela da Meta de 1/10/2026 e não é cotação de mercado.

## Resumo

- **Assistente:** um botão em todas as telas abre um **painel ao lado** (computador) ou uma **folha por cima** (celular). Na Mira, o botão é a **Íris**, o olho do logo, que mostra se ela está ouvindo, pensando, agindo ou terminou.
- **Áudio:** microfone na caixa; gravando, a caixa vira uma barra com **cancelar, tempo e enviar**, e o texto fica na conversa. A transcrição precisa de um serviço de voz.
- **Marca:** o dono cola o site, a Mira sugere **logo, cores e jeito de falar**, e o dono confirma. Isso vira um estilo **"Sua marca"** no Criar.
- **Lembretes, notas e cobranças:** cartões com uma decisão; lembrete com **Feito e Adiar**, nota **conferida antes de guardar**, cobrança com **"vence em 3 dias"**.
- **Primeiro uso:** a Mira deduz o tipo de negócio pelo site e pede só uma **confirmação com um toque**.
- **Sugestões:** uma por semana, com número, período, origem e um botão.
- **Fase 1:** Íris, painel flutuante, áudio, lembretes no app e marca a partir do site.

## 1. O que existe hoje no mercado

Como pesquisamos: 20 buscas de telas e 1 de fluxos no Mobbin, em 2026-11-08, no web e no iOS (o iOS faz as vezes do celular, porque a Mira é um app instalável). A regra é a mesma do guia anterior: um **padrão** só entra se aparece em 2 ou mais produtos. O que aparece num produto só fica como exemplo. Olhamos estrutura (ordem, quantidade de ações, lugar de cada coisa). Não copiamos marca, texto, cor ou ícone. Apps de outros ramos estão marcados como "só estrutura".

### 1.1 Assistente que flutua e abre ao lado

Referências:

- **Jobber** (web): painel "Copilot" do lado direito, por cima do painel de controle de uma empresa de serviços. Apresenta-se em primeira pessoa ("assistente e consultor de negócios"), dá 3 sugestões em pílulas ("receber mais rápido" e outras), tem a caixa embaixo e uma linha avisando que pode errar. [Ver no Mobbin](https://mobbin.com/screens/a0f19740-7574-478a-9066-e4573ee6e720?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Asana** (web): janela flutuante no canto superior direito com "Oi, como posso ajudar?" e grupos curtos: para você, *insights* (por exemplo, achar tarefas atrasadas) e mais. Tem histórico, expandir e fechar. [Ver no Mobbin](https://mobbin.com/screens/f2b651ef-bce1-464c-9c47-52f2fb187238?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Wix** (web): painel do assistente ao lado do painel da loja. Depois de agir, lista o que criou ("criei um serviço com estes dados") e oferece mudar qualquer campo. A caixa tem **microfone**. [Ver no Mobbin](https://mobbin.com/screens/670ec4cd-6949-4266-89b6-4a1c288f16dc?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Causal** (web): janela do Copilot presa no canto inferior direito, com minimizar e fechar. Depois da resposta, 2 perguntas de continuação e polegar para cima ou para baixo. [Ver no Mobbin](https://mobbin.com/screens/86c4a7d6-c70e-4eba-8688-453870b957db?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Fabric** (web): painel escuro à direita, que escurece a página. A entrada é uma barra flutuante embaixo, com o rosto do assistente. Mostra um seletor de modelo, que a Mira não deve ter. [Ver no Mobbin](https://mobbin.com/screens/584d470e-5926-4b98-9f8c-693e030fea85?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Dovetail** (web): pílula flutuante no centro de baixo que diz o escopo: conversar com os dados "deste projeto". [Ver no Mobbin](https://mobbin.com/screens/85baa899-36a4-4b06-8695-ab0b29d6792f?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Craft** (web): botão "Assistant" fixo no canto inferior direito, mesmo com o painel de notificações aberto. [Ver no Mobbin](https://mobbin.com/screens/e561d971-2223-4782-9010-b1852bae42f2?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Podia** (web), só estrutura (robô de suporte): botão redondo no canto inferior direito que abre uma janela de conversa com minimizar e fechar. [Ver no Mobbin](https://mobbin.com/screens/c878c6c2-cc22-41c9-a366-f81d57a8abd3?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Zalando** (iOS), só estrutura (loja): aba do assistente presa na borda esquerda da tela, com um balão de primeira vez ("Experimente o novo assistente") e os botões conversar e "talvez depois". [Ver no Mobbin](https://mobbin.com/screens/bf100858-9818-4390-9ab5-2e7fbd69a39d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **TikTok** (iOS): o assistente Tako se apresenta com nome e um ícone próprio no cabeçalho ("posso ajudar a achar, criar ou planejar") e dá cartões de ponto de partida. [Ver no Mobbin](https://mobbin.com/screens/61fac4be-f726-4e67-902b-a7a7882a811c?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Structured** (iOS): o assistente é uma aba (brilho) no meio da barra inferior. A caixa tem microfone. [Ver no Mobbin](https://mobbin.com/screens/a19d78d9-2e27-413f-bc9c-d104af0946fe?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Shopify** (iOS): o Sidekick abre numa folha por cima da loja, com fechar no topo e a caixa embaixo. [Ver no Mobbin](https://mobbin.com/screens/35165828-f5df-478b-8b2e-73cf8025107b?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Linktree** (iOS): o assistente abre numa folha com o título da pergunta e fechar. [Ver no Mobbin](https://mobbin.com/screens/edd2228e-e0cc-475c-b8c7-69c812572ed5?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **monday.com** (iOS): o Sidekick abre numa folha por cima do quadro, com microfone na caixa. [Ver no Mobbin](https://mobbin.com/screens/10216883-2047-4b25-8e46-ae8a0ffe70ad?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Binance** (iOS), só estrutura (corretora): o assistente abre numa folha, mostra "dados de binance.com" como origem e tem microfone na caixa. [Ver no Mobbin](https://mobbin.com/screens/fc295cc9-ada7-4e6d-a0b5-9304097fac4f?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

Padrões:

- **Uma porta de entrada fixa, presente em todas as telas** (botão redondo, pílula ou aba na borda). *Craft, Causal, Dovetail, Fabric (web); Podia (web, só estrutura); Zalando (iOS, só estrutura).* Na Mira: hoje o chat só existe na tela /chat e na caixa do Início.
- **No computador, o assistente abre num painel à direita, e a página continua à vista.** *Jobber, Asana, Wix, Causal, Fabric (web).* Na Mira: hoje pedir algo leva para /chat, e o dono perde a tela em que estava.
- **No celular, abre numa folha por cima da tela atual, com fechar no topo.** *Shopify, Linktree, monday.com, Binance (iOS).* Na Mira: a folha já existe (`web/src/components/Sheet.tsx`).
- **O painel abre com uma saudação curta e 2 ou 3 sugestões ligadas a onde a pessoa está.** *Jobber, Asana, Causal (web); TikTok (iOS).*
- **A entrada diz o escopo atual:** "os dados deste projeto", *insights* desta tela, perguntas presas a cada cartão. *Dovetail, Asana (web); Linktree (web e iOS).* Na Mira: dizer "Em Conexões", "No Cérebro".
- **Na primeira vez, um balão curto aponta a porta de entrada e pode ser dispensado.** *Zalando (iOS), Grok (iOS, seção 1.2).*

### 1.2 Mensagem de voz

Referências:

- **WhatsApp** (iOS): gravação segurando o botão verde, com onda, tempo (1:26) e "deslize para cancelar". [Ver no Mobbin](https://mobbin.com/screens/5609cf9c-a6e5-4785-ae58-f0d8b9118851?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Urban Company** (iOS): chat de um app de serviços em casa. A barra diz "gravando um áudio" e tem **X para cancelar**, a onda, o tempo e um **✓ para confirmar**. Basta tocar, sem precisar segurar. [Ver no Mobbin](https://mobbin.com/screens/1d99e2bf-7786-4ab4-bf93-72c128a2b665?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Notion** (iOS): na conversa com a IA, a barra de gravação tem X, a onda e a seta de enviar. [Ver no Mobbin](https://mobbin.com/screens/4cf24588-cb41-457a-8421-40cac488d05a?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Claude** (iOS): ditado com X, onda e ✓ azul; o texto reconhecido aparece acima da barra. [Ver no Mobbin](https://mobbin.com/screens/5cdaa55a-c9d5-424b-9f21-195b3c6e4bd9?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **DeepSeek** (iOS): segurar para falar, com "solte para enviar, deslize para cima para cancelar" e uma onda azul na largura toda. [Ver no Mobbin](https://mobbin.com/screens/c1dd1733-75df-4719-91fb-54cb511d260d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) Na caixa, o texto de exemplo explica o gesto ("mensagem ou segure para falar"). [Ver no Mobbin](https://mobbin.com/screens/e3475dad-7faf-4758-9479-decc757d1a78?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Yubo** (iOS): "deslize para cancelar", tempo em vermelho e um cadeado acima do microfone para continuar gravando sem segurar. [Ver no Mobbin](https://mobbin.com/screens/e5357631-f7a6-4189-9a02-8d8a06254082?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Discord** (iOS): lixeira, ponto vermelho com o tempo, onda e enviar; cadeado acima e "solte para enviar". [Ver no Mobbin](https://mobbin.com/screens/97e66f5e-203e-418e-bdab-fffec03b7eef?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **LinkedIn** (iOS): "segure para gravar, deslize para cancelar", com um microfone grande. [Ver no Mobbin](https://mobbin.com/screens/9b75830c-2e5d-4767-8aec-8a8fe480d65c?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Replika** (iOS), só estrutura: lixeira, tempo, onda e "deslize para a esquerda para cancelar". [Ver no Mobbin](https://mobbin.com/screens/c5fe806b-c3a2-412a-b886-ba126d10f1c7?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Perplexity** (iOS): a caixa tem um microfone (ditar) e, separado, um botão de onda para conversar por voz. [Ver no Mobbin](https://mobbin.com/screens/da313939-54cd-49bc-ad52-48e946d726f3?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) O microfone continua ao lado de enviar quando há texto. [Ver no Mobbin](https://mobbin.com/screens/181b0438-4252-4c71-a36c-acb69bcda63d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Grok** (iOS): microfone e uma pílula preta "falar" na caixa. [Ver no Mobbin](https://mobbin.com/screens/0b9051c2-3928-44ad-8fea-76a5c5b92d03?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) Na primeira vez, um balão aponta a pílula: "toque aqui para falar". [Ver no Mobbin](https://mobbin.com/screens/dd50d33e-83d5-436f-9953-bbfc1ccb268d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **X** (iOS): o mesmo par, parar e "falar", no assistente do X. [Ver no Mobbin](https://mobbin.com/screens/cc84d28a-3220-439b-ac7a-18f7778642e4?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Meta AI** (iOS): texto na caixa, editável antes de enviar, com o microfone ao lado do enviar. [Ver no Mobbin](https://mobbin.com/screens/689f27d1-f469-4105-854a-1fec0490e7a4?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Google** (iOS): na caixa, um PDF anexado, o microfone e a câmera lado a lado. [Ver no Mobbin](https://mobbin.com/screens/34ec4cfb-0a70-4c73-b333-94abed3a98cd?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Shopify** (iOS): depois de uma conversa por voz com o Sidekick, a conversa guarda um cartão "chamada de voz 0:45" com a resposta escrita e espaço para avaliar. [Ver no Mobbin](https://mobbin.com/screens/59ed9c88-d83a-4744-b452-be190c35be12?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Dot** (iOS), só estrutura: ícone de onda dentro da caixa. [Ver no Mobbin](https://mobbin.com/screens/b91563b5-da35-4522-bfaf-7095affa1a10?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

Padrões:

- **O microfone mora dentro da caixa, ao lado de enviar** (às vezes junto da câmera ou do anexo). *Perplexity, Grok, Meta AI, Google, DeepSeek (iOS); Wix (web).*
- **Gravando, a caixa vira uma barra: cancelar à esquerda, onda e tempo no meio, enviar ou ✓ à direita.** *Urban Company, Notion, Claude, Discord, Replika, WhatsApp (iOS).*
- **Tocar para gravar, com X e ✓ explícitos**, sem gesto escondido. *Urban Company, Notion, Claude (iOS).* É o jeito mais fácil para quem usa mouse, leitor de tela ou tem pouca firmeza na mão.
- **Segurar para gravar, deslizar para cancelar e um cadeado para áudio longo** (o jeito do WhatsApp). *WhatsApp, Yubo, Discord, LinkedIn, DeepSeek (iOS).*
- **O gesto vem escrito na tela** ("deslize para cancelar", "solte para enviar"). *WhatsApp, Replika, DeepSeek, Yubo, LinkedIn, Discord (iOS).*
- **O que foi dito vira texto que fica na conversa** (transcrição ou legenda). *Shopify, Claude (iOS); Google e Pi (iOS, seção 1.3, com botões de transcrição e legenda).*
- **Ditar é diferente de conversar por voz:** um microfone vira texto, outro botão abre o modo voz. *Perplexity, Grok, X (iOS).*

### 1.3 Identidade do assistente: avatar, orb e estados

Referências:

- **WhatsApp** (iOS), Meta AI por voz: um **anel em degradê** azul e roxo no centro de uma tela branca, o nome com o tempo da chamada em cima e, embaixo, mudo e encerrar. [Ver no Mobbin](https://mobbin.com/screens/6474d2b9-3803-4bd3-90ee-143cf9dda044?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Spotify** (iOS), DJ com IA: **anel verde sobre fundo azul**, "ouvindo…", cancelar e uma linha sobre como os dados são usados e para não dizer dados sensíveis. **Fica perto da paleta da Mira; é o visual a evitar.** [Ver no Mobbin](https://mobbin.com/screens/5a62608d-754f-4449-94e5-49e8e1ca215c?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Google** (iOS), Search Live: "ouvindo… fale agora para continuar", um **brilho que nasce da borda de baixo**, a linha "é IA e pode errar" e três botões redondos com nome: mudo, vídeo e **transcrição**. [Ver no Mobbin](https://mobbin.com/screens/b1ede01b-db3f-432e-8df6-2c659f1e96eb?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Pi** (iOS): "Pi está ouvindo..", colinas verdes em camadas embaixo e os botões mais, **legenda**, microfone e fechar. [Ver no Mobbin](https://mobbin.com/screens/7f86354d-c06a-4c2f-8396-616c1ac2995c?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Claude** (iOS): tela escura, "comece a falar", brilho azulado embaixo e os botões ajustes, microfone e fechar. [Ver no Mobbin](https://mobbin.com/screens/1052f36b-9be7-458e-a041-ad086ef59602?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Shop** (iOS), só estrutura (compras): "Sol", uma nuvem lilás com olhos, a fala do assistente em letra grande, brilho lilás embaixo e o microfone. [Ver no Mobbin](https://mobbin.com/screens/bd4e0dd6-38e7-4f8d-b551-1b6197e2acb0?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Perplexity** (iOS): no modo voz, uma **esfera de partículas** entre fechar e o microfone. Um lembrete criado pela voz aparece num cartão no topo da tela. [Ver no Mobbin](https://mobbin.com/screens/72d3ce90-119b-4234-bcb6-ca7a966cbe1a?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Grok** (iOS): uma **barra compacta de voz** no topo ("ouvindo…", microfone, alto-falante, fechar) que fica por cima de outras telas. [Ver no Mobbin](https://mobbin.com/screens/61145e30-2d3f-4722-bd57-031946bcac2e?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Opera** (iOS): janela "diga algo…" com o microfone roxo dentro de anéis de halo, e os botões tentar de novo e cancelar. [Ver no Mobbin](https://mobbin.com/screens/052126a5-fc61-44b8-86a2-1203588a116a?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Notion** (iOS): o assistente tem um **rosto próprio** no topo, com o nome, e os passos de trabalho ficam recolhidos ("2 passos >"). [Ver no Mobbin](https://mobbin.com/screens/bae7276b-6b3b-4d4a-8c64-9ec09637db15?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Fabric** (iOS): o rosto pequeno do assistente com a palavra do estado, "considerando…". [Ver no Mobbin](https://mobbin.com/screens/fd2f2f20-1a6c-4f26-9cd8-4ec39bdd3b8a?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Bevel** (iOS), só estrutura (saúde): um mascote que brilha no topo e "pensando…" sob o pedido. A caixa tem microfone e parar. [Ver no Mobbin](https://mobbin.com/screens/f1b90bf8-8e88-40eb-8801-6619af1768cc?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **TikTok** (iOS): numa tarefa longa, o assistente avisa que pode levar alguns minutos, deixa continuar usando e promete avisar quando terminar. Um cartão mostra o progresso e quanto falta. [Ver no Mobbin](https://mobbin.com/screens/a8071f22-df16-4c2f-88e3-4f372b430105?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Fable** (iOS), só estrutura (livros): o mascote "Scout", um pássaro, diz com franqueza que é um agente de IA em teste. [Ver no Mobbin](https://mobbin.com/screens/de7a0c24-1cb0-43fc-b261-c5d679640e68?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **v0** (iOS): lista os passos do agente ("leu a página", "pensou por 3 s"). Fica como contraexemplo, porque a Mira não mostra passos que o servidor não informa. [Ver no Mobbin](https://mobbin.com/screens/8dbadddc-769c-4b68-952e-959cb94a8a40?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

Padrões:

- **O modo voz é uma tela calma com uma só forma animada** (no centro ou como brilho na borda de baixo), a palavra do estado e 2 ou 3 botões redondos. *WhatsApp (Meta AI), Google, Pi, Claude, Spotify, Shop, Perplexity (iOS).*
- **O estado vem escrito:** "ouvindo…", "comece a falar", "diga algo". *Google, Pi, Grok, Spotify, Claude, Opera (iOS).*
- **O brilho nasce da borda de baixo,** como um horizonte. *Google, Pi, Claude, Shop (iOS).* Combina com a aurora da Mira.
- **A voz sempre tem uma versão escrita** (transcrição ou legenda). *Google, Pi (iOS).*
- **O assistente tem um avatar pequeno e fixo, que aparece junto da palavra do estado.** *Notion, Fabric, Bevel, TikTok (iOS).*
- **Tarefa demorada: avisa, deixa seguir e mostra o andamento.** *TikTok (iOS); Arcade (web, seção 1.4: "pode levar alguns minutos", com "demorando? continue").*
- **Rostos, olhos e mascotes aparecem em vários apps, quase todos de consumo** (TikTok, Shop, Fable, Bevel; o Notion também usa um rosto). Os assistentes de voz das grandes plataformas usam formas abstratas (anel, esfera, brilho). A Mira é uma ferramenta de trabalho e já tem um olho abstrato no logo, então fica no abstrato.

### 1.4 A marca da empresa nas configurações

Referências:

- **Canva** (web): Kit de marca com Logos ("adicione ou arraste"), Cores e Fontes. No menu também há **voz da marca**, fotos e gráficos. [Ver no Mobbin](https://mobbin.com/screens/886a741b-5211-4dc3-9b41-b33f3c6418dc?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Canva** (iOS): a voz da marca é um texto ("uma padaria simples, apaixonada por…") com o botão **"gerar nesta voz"**, dentro da aba Marca do editor. [Ver no Mobbin](https://mobbin.com/screens/134ab3a2-56fb-48ca-a661-6fdaaa6af22f?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **GoDaddy** (web): o Kit de marca (logos, cores e fontes de título, subtítulo e texto) é um **painel dentro do editor de posts**. [Ver no Mobbin](https://mobbin.com/screens/f5fc9dd5-718e-42b4-83f2-af176b2ad73a?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Okta** (web), só estrutura: logo com regras em texto simples (até 1 MB, PNG, fundo transparente), cor principal e secundária em hexadecimal com amostra, favicon e uma **prévia ao vivo** da página de entrada. [Ver no Mobbin](https://mobbin.com/screens/8737c147-e992-4323-9a11-bfd5cf02bd41?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Flodesk** (web): "seu logo vai aparecer automaticamente nos seus e-mails e páginas", com a recomendação de PNG transparente, e 10 espaços de cor que entram na paleta do editor. [Ver no Mobbin](https://mobbin.com/screens/e3214de4-03a2-4601-8ee3-9cee9af14838?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Bonsai** (web): logo, imagem de cabeçalho, fonte e cor da marca, com uma **prévia de uma fatura** do lado. [Ver no Mobbin](https://mobbin.com/screens/5b0ded3b-6d7e-491f-a1b4-04f78f4f830e?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Typeform** (web): kit com Logos, Fontes, Cores e Mídia, cada um com uma linha de propósito e um "+". [Ver no Mobbin](https://mobbin.com/screens/2f83c505-c4c5-4f92-84e1-07701a020fa6?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Wrangle** (web): logo com remover, cores, uma prévia e o aviso rápido "logo enviado". [Ver no Mobbin](https://mobbin.com/screens/b47c86a7-7467-4639-9730-496e1354060a?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Zoom** (web): "o logo aparece em todas as suas páginas de agendamento", com cores prontas e uma cor própria. [Ver no Mobbin](https://mobbin.com/screens/014be9cf-a730-47c7-953c-1a903cdc3729?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Shopify** (iOS): Marca no celular. Cada campo diz onde aparece ("as cores da marca aparecem na loja, nas redes sociais e mais"), a capa traz formatos e tamanho e há um campo de slogan. [Ver no Mobbin](https://mobbin.com/screens/8297d99b-626a-4e41-8f59-dd003a39941d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Photoroom** (iOS): "informações da marca: ajuste a IA à sua marca", com logos, paleta e fontes "para usar em qualquer lugar do app". [Ver no Mobbin](https://mobbin.com/screens/0c6e3ca8-20ca-4bc8-9f04-21d327a0f52c?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Substack** (iOS): marca nominativa, cor de destaque e cor de fundo, numa folha com "pronto". [Ver no Mobbin](https://mobbin.com/screens/36d5f148-26a1-496d-a949-1f5c98023a53?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Unfold** (iOS): kit com cores, logos e fontes; os vazios dizem "nenhum logo ainda. Toque para adicionar". [Ver no Mobbin](https://mobbin.com/screens/7222b71d-5d2b-40e9-b59e-1232a00aa959?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Mailchimp** (web): **"importe sua marca"** pelo endereço do site (logo, imagens, cores e fontes). Tem pular, uma linha de que a pessoa tem direito de usar o conteúdo do site e uma prévia em blocos do que vai ser trazido. [Ver no Mobbin](https://mobbin.com/screens/b5221e14-3b07-43db-a914-265191a1a680?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Typeform** (web): "compartilhe seu site para dar a sua marca aos formulários: vamos tentar buscar seu logo e suas cores. Revise antes de publicar e mude quando quiser". Tem "não tenho site". [Ver no Mobbin](https://mobbin.com/screens/1567d0ec-24cb-4cc9-9be2-b8ea008d063f?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Profound** (web): "gerar o kit de marca a partir do endereço". A ferramenta analisa o conteúdo público do site para tirar voz, estilo e mensagens, e avisa que tudo pode ser revisado e editado depois. [Ver no Mobbin](https://mobbin.com/screens/b32f26a7-ecf0-49c2-9913-5c34cd9e3b59?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Arcade** (web): "entendendo sua marca… pode levar alguns minutos", com "demorando? continue", uma prévia em esqueleto ("analisando seu site") e um aviso rápido de que a geração começou. [Ver no Mobbin](https://mobbin.com/screens/b217a5b4-7c31-4a53-a589-2ed736116acd?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Bloom** (web): "cole um site ou um perfil do Instagram, e a gente configura a partir daí", com um campo só. [Ver no Mobbin](https://mobbin.com/screens/47728f74-f8e3-4892-b5e4-d3030d5eef26?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **QuickBooks** (web): "use seu e-mail e seu site para preencher seus dados automaticamente", com uma linha de consentimento, a política de privacidade e "pular este passo". [Ver no Mobbin](https://mobbin.com/screens/6834e034-6de0-494e-b0cc-da97e41f3344?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Dub** (web): logo quadrado ("usado em várias partes"), marca nominativa, cor por paleta e "gerar sua página a partir do seu site", com prévia ao vivo. [Ver no Mobbin](https://mobbin.com/screens/f9430ab8-c4f1-4daa-bc5b-f5e18b0274b1?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

Padrões:

- **Três blocos: logo, cores e letras.** *Canva, GoDaddy, Typeform, Bonsai (web); Photoroom, Unfold (iOS).* Okta, Flodesk e Substack ficam em logo e cores.
- **Cada bloco diz onde a marca vai aparecer.** *Flodesk, Zoom, Typeform (web); Shopify, Photoroom (iOS).*
- **Uma prévia ao vivo do resultado com a marca ao lado.** *Okta, Bonsai, Wrangle, Dub (web).*
- **Regras do arquivo em linguagem simples** (formato, fundo transparente, tamanho). *Okta, Flodesk, Wrangle (web); Shopify (iOS).*
- **O "jeito de falar" da marca alimenta a IA.** *Canva (web e iOS), Photoroom (iOS), Profound (web).* Na Mira: o tom já é um fato da camada Identidade do Cérebro.
- **Marca a partir do site:** a pessoa cola o endereço, a IA traz logo, cores, fontes e voz, e a pessoa revisa. *Mailchimp, Typeform, Profound, Arcade, Bloom, Dub, QuickBooks (web).*
- **Uma linha de direitos ou consentimento e sempre um jeito de pular** ("não tenho site"). *Mailchimp, QuickBooks, Typeform, Arcade (web).*
- **A marca fica à mão dentro do editor.** *GoDaddy (web), Canva (iOS).* Na Mira: um estilo "Sua marca" no Criar.

### 1.5 Lembretes, central de avisos e permissão de notificação

Referências:

- **TikTok** (iOS): "um lembrete foi marcado para sábado, 12 de setembro, às 10h… **você vai receber uma notificação** na hora". Vem um cartão "tarefa agendada" com título e data e perguntas de continuação ("e se eu perder a hora?"). [Ver no Mobbin](https://mobbin.com/screens/0682a6c3-4c22-47a3-a82f-ee71fa386d29?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Saturn Calendar** (iOS): "pronto! Marquei o clube toda quarta ao meio-dia", num cartão com a repetição em palavras e um menu. O assistente oferece mais um lembrete com duas respostas prontas. Ele tem nome e avatar, e a caixa tem uma borda em degradê que brilha. [Ver no Mobbin](https://mobbin.com/screens/a615b79e-db8e-4de6-ab6c-96cb75fc9e56?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Structured** (iOS): o cartão "criado" mostra data e horário e tem **editar, desfazer e mostrar**. [Ver no Mobbin](https://mobbin.com/screens/b9d89e7d-49f0-47bd-bcb1-2b8fe9007e0a?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Bevel** (iOS): cartão "todo dia às 14h" e a frase de confirmação. [Ver no Mobbin](https://mobbin.com/screens/917eb5ec-cbe1-4074-82bd-3a8ff7a64055?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Me+** (iOS): "sua agenda está pronta", num cartão com data, título, itens e "repete toda semana em…". [Ver no Mobbin](https://mobbin.com/screens/a7140369-d870-40e8-9469-d81db5cd2e9c?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Tiimo** (iOS): cartão de tarefa com duração e um botão "falar" na caixa. [Ver no Mobbin](https://mobbin.com/screens/e0a60bfe-a3b8-4f24-91b9-7a498e53b5f5?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Grok Bot** (iOS): uma linha de evento na conversa, "nova rotina…". [Ver no Mobbin](https://mobbin.com/screens/128592f4-f26f-4b0a-96fc-abadb8806019?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Craft** (web): painel de notificações com as abas Atividade e **Lembretes**, atrasados em vermelho com o horário ("atrasado desde hoje, 9h30") e um menu por item: **resolver, remarcar, remover**. [Ver no Mobbin](https://mobbin.com/screens/e561d971-2223-4782-9010-b1852bae42f2?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) No celular, as mesmas três ações numa folha. [Ver no Mobbin](https://mobbin.com/screens/6724ed7d-c631-4b7e-a26f-a44f83b6bc12?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Finch** (iOS), só estrutura: lembrete "beber água, 9h, diário" com **pular, concluir e adiar**. [Ver no Mobbin](https://mobbin.com/screens/d1f1a30d-6d33-4701-a2e4-4a09bfbd4bfc?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **YouTube** (iOS): lembrete de dormir com **dispensar e adiar** e "ajuste ou desligue em Ajustes". [Ver no Mobbin](https://mobbin.com/screens/8212f3db-fa8b-45b1-892b-9e17adb8426d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Joi** (iOS): tarefa com concluir, editar e remover, mais a confirmação de apagar. [Ver no Mobbin](https://mobbin.com/screens/232e633c-a229-47bd-9e95-53acc546fa99?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Linear** (iOS): adiar com opções prontas e **o horário exato** de cada uma ("em 1 hora, 11h31", "amanhã, 14 mar às 9h"). [Ver no Mobbin](https://mobbin.com/screens/71e64165-edeb-4ae5-a51c-f7776c8e5629?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Mesh** (iOS): lembrar "amanhã", "semana que vem, seg. 8h", "em um mês", cada um com a data. [Ver no Mobbin](https://mobbin.com/screens/6bd1848f-4f4d-4f43-b22e-4832c55ab307?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **X** (iOS): aviso rápido "pronto, você vai receber uma notificação quando começar" e o botão já como "lembrete marcado". [Ver no Mobbin](https://mobbin.com/screens/66754f54-2525-4944-925b-674f510d9cd9?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Wix** (web): notificações vazias com "é aqui que você vai ver os avisos do site, dos apps e mais", e uma divisória "ação necessária" no feed. [Ver no Mobbin](https://mobbin.com/screens/f7508923-1b12-4467-9479-214e01eee990?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Deel** (web): "pagamento do depósito vence…", com título, texto e hora, mais filtros e resumo por e-mail. [Ver no Mobbin](https://mobbin.com/screens/4a777245-2419-4d29-8266-5f4ca4739675?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Causal** (web): a notificação traz a ação dentro dela ("a exportação está pronta" com "baixar"). [Ver no Mobbin](https://mobbin.com/screens/2982bc73-13c8-429e-89ab-52cf2b15720b?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Meetup** (web), **Air** (web) e **Fireflies** (web): centrais com grupos por dia, abas, "marcar tudo como lido" e preferências. Ficam como o que evitar. [Meetup](https://mobbin.com/screens/f73ef774-f449-42d0-a86b-519cfc981700?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [Air](https://mobbin.com/screens/b3e74362-1af4-4022-bdf2-a56b09d786f3?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [Fireflies](https://mobbin.com/screens/cb1796cb-0cb7-4abb-a56d-0e5937a344a7?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- Pedido de permissão de notificação, todos de outros ramos, só estrutura:
  - **Chick-fil-A** (iOS): uma frase com o benefício concreto e as opções "não, obrigado" e "permitir". [Ver no Mobbin](https://mobbin.com/screens/6bff2339-b553-4737-aa73-bf717675a956?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
  - **Badoo** (iOS): uma frase do porquê e continuar. [Ver no Mobbin](https://mobbin.com/screens/5e261bab-de17-4a5a-a641-79dd69d2ac74?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
  - **Vocabulary** (iOS): **prévia da notificação** e horários. [Ver no Mobbin](https://mobbin.com/screens/e992e0e3-bea7-4f37-b9bc-5dd096236d7d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
  - **5 Minute Journal** (iOS): prévia, ativar e "talvez depois". [Ver no Mobbin](https://mobbin.com/screens/b94c8034-63e4-47ba-b030-975df4167c79?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
  - **Wysa** (iOS): "antes de começar" e "agora não". [Ver no Mobbin](https://mobbin.com/screens/ff59c484-845f-4eb0-a383-8be9c465b5fc?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
  - **Noom** (iOS): prévia, "marcar um lembrete" e "talvez depois". [Ver no Mobbin](https://mobbin.com/screens/525233d0-eabe-423d-94e0-ed37b4e21b53?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

Padrões:

- **Um pedido em frase vira um cartão com título, dia e hora, e a repetição em palavras.** *TikTok, Saturn Calendar, Structured, Bevel, Me+, Tiimo (iOS).* Na Mira: é o mesmo formato das propostas de rotina.
- **O assistente diz como e quando vai avisar** ("você vai receber uma notificação"). *TikTok, X (iOS).*
- **O cartão criado pode ser mudado ou desfeito ali mesmo.** *Structured, Saturn Calendar (iOS).*
- **Na hora do lembrete, ações de um toque para concluir, adiar ou tirar da frente** (apagar, dispensar, pular). *Craft (web e iOS), Finch, YouTube, Joi (iOS).*
- **Adiar oferece opções prontas, cada uma com o horário exato.** *Linear, Mesh (iOS).*
- **Atrasado é dito em palavras e com o horário.** *Craft (web); Xero (web, seção 1.7, "atrasado há 149 dias").*
- **A ação mora dentro do aviso.** *Causal, Craft (web).*
- **Antes do pedido de permissão do sistema, uma frase diz o benefício,** às vezes com uma prévia da notificação, e sempre há "agora não". *Chick-fil-A, Badoo, Vocabulary, 5 Minute Journal, Wysa, Noom (iOS).*

### 1.6 Nota fiscal e recibo: enviar, extrair e conferir

Referências:

- **Airwallex** (web): "revisar conta". O documento fica à esquerda (zoom, baixar, apagar) e os campos à direita (descrição, fornecedor, datas de emissão e vencimento, número, itens, com "(obrigatório)"). Fecha com recusar e aprovar e registra quem criou e quando. [Ver no Mobbin](https://mobbin.com/screens/d6fa70dc-46b6-41e0-9771-d61e758980a3?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **QuickBooks** (web): "recibo enviado" com **"revise os detalhes: confira e complete o que faltar"**. Traz o tipo de documento, quem recebeu, data, total, categoria, campos opcionais recolhidos e as ações cancelar, apagar e salvar e próximo. [Ver no Mobbin](https://mobbin.com/screens/13555932-4086-4811-a214-0deccbce373d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Acctual** (web): uma faixa "lendo sua fatura para preencher os detalhes", com girador e campos travados enquanto lê. [Ver no Mobbin](https://mobbin.com/screens/b812e034-b340-4c0d-b7ee-41d556ea1f07?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Revolut Business** (web): **marcas de IA ao lado das seções preenchidas**, "revisão necessária" no destinatário e "campo obrigatório" em vermelho. O documento fica do lado. [Ver no Mobbin](https://mobbin.com/screens/ba58e58f-980b-490e-b766-691a9583af82?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Mercury** (web): reembolso "aguardando revisão", com o documento ao lado, aprovar e recusar e uma linha do que o aprovar autoriza. [Ver no Mobbin](https://mobbin.com/screens/8156ac94-1476-4ca2-801e-89444dd78545?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Shopify** (web): "revise os dados da conta: **esta conta foi importada do seu e-mail**", com os campos e o arquivo ao lado, mais salvar e pagar depois. [Ver no Mobbin](https://mobbin.com/screens/da5e592d-9e0a-4217-9e9e-e6c3556f780f?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Expensify** (iOS), fluxo "criando uma despesa": uma caixa de entrada em forma de conversa. Escolhe-se entre **manual, foto** e distância. Antes da câmera, a frase "precisamos da câmera para fotografar recibos". Depois vêm "confirmar detalhes" e um cartão na conversa com **"revisão necessária"**. [Ver no Mobbin](https://mobbin.com/flows/96eca170-e2c5-41da-be39-bc51510e7837?tab=screens&utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) Há um fluxo irmão, "despesa por foto", visto só pelas prévias. [Ver no Mobbin](https://mobbin.com/flows/49a113d4-5959-4b6e-ae99-a4a0a0e917c3?tab=screens&utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Splitwise** (iOS), fluxo "importando um recibo": "enviando…" e depois os campos **já preenchidos** (nome do lugar e valor). [Ver no Mobbin](https://mobbin.com/flows/973eb780-6f72-4489-8bf5-da466a4c4bf3?tab=screens&utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Mistral AI** (web): o documento ao lado do texto extraído em formato técnico. Fica como contraexemplo: o dono vê campos, nunca texto cru. [Ver no Mobbin](https://mobbin.com/screens/9d1334ff-fc93-4b2a-99b3-f16e2deedd10?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

Padrões:

- **O documento de um lado e os campos lidos do outro.** *Airwallex, QuickBooks, Acctual, Revolut Business, Mercury, Shopify (web).*
- **Chama-se "revisar": confira e complete.** *QuickBooks, Shopify, Airwallex, Mercury (web); Expensify (iOS).*
- **A leitura em andamento aparece no lugar,** com os campos travados ou um "enviando". *Acctual (web); Splitwise (iOS).*
- **O que a IA preencheu fica marcado, e o que falta aparece em vermelho.** *Revolut Business, Airwallex (web).*
- **Uma ação principal no fim** (aprovar ou salvar). *Airwallex, QuickBooks, Mercury, Revolut Business, Shopify (web).*
- **A origem do documento aparece** (veio do e-mail, quem enviou e quando). *Shopify, Airwallex, QuickBooks (web).*
- **No celular, o documento vira um cartão na conversa ou nos campos, já preenchido, à espera de revisão.** *Expensify, Splitwise (iOS).*

### 1.7 Clientes e vencimentos

Referências:

- **Deel** (web): vencimento com a data e **"vence em 51 dias"**, com a pílula "pendente". [Ver no Mobbin](https://mobbin.com/screens/b2b2cb25-f852-42f9-a35a-9f227b120fa8?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Xero** (web): faturas aguardando pagamento com **"atrasada há 149 dias"** em vermelho, uma aba de recorrentes e um único botão "lembretes de fatura: ligados". [Ver no Mobbin](https://mobbin.com/screens/88893bac-d4d0-4a9c-b30b-515377ef78bb?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **QuickBooks** (web): uma faixa de totais (vencidas, em aberto, pagas há pouco) acima da lista de clientes, com **a próxima ação em cada linha** ("criar fatura", "receber pagamento"). [Ver no Mobbin](https://mobbin.com/screens/6f60714f-f92b-4270-a236-115c4e1e6703?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Midday** (web): página de um cliente com total, pago e em aberto, e as faturas com vencimento e situação. [Ver no Mobbin](https://mobbin.com/screens/20fd3ced-eedb-4938-b800-22fc391dde5d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Melio** (web): clientes com o total pago e o total a receber. [Ver no Mobbin](https://mobbin.com/screens/acb6c27a-fe1f-4f5e-9223-85caf80d49bf?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Airwallex** (web): faturas com vencimento e a pílula "não paga". [Ver no Mobbin](https://mobbin.com/screens/0e329fb4-02c5-4d4d-b123-a7d3b3a8ef22?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Mercury** (web): faturas com vencimento, situação (aberta ou paga) e quanto falta. [Ver no Mobbin](https://mobbin.com/screens/36f606b5-2ee5-4b26-ba14-0204c5295576?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Revolut Business** (iOS): faturas agrupadas em rascunhos, **hoje** e por data. Cada linha diz o cliente e **"vence em 2 dias"**, e há um botão próprio para as recorrentes. [Ver no Mobbin](https://mobbin.com/screens/32f812e0-1a47-461b-abfb-93889b7471d9?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **CRED** (iOS), só estrutura: **"vence em 4 abr"** em laranja com "pagar agora", e "pago" em verde. [Ver no Mobbin](https://mobbin.com/screens/4e40750a-0846-432e-978d-5840d9f59c8c?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Up** (iOS), só estrutura (banco pessoal): os próximos pagamentos numa **linha do tempo por dia**, com o total do mês. [Ver no Mobbin](https://mobbin.com/screens/f74de08d-881e-46b4-bb44-1715b802d238?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Remote** (iOS): o andamento da fatura mais recente em 3 passos e a lista agrupada por data com a situação em palavras. No fim, "essas são todas as suas faturas". [Ver no Mobbin](https://mobbin.com/screens/25e88a97-d4aa-4f3b-a432-d922c419aa4f?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Wise** (iOS): pedidos de pagamento divididos em **não pagos e pagos**, ordenados por "mais perto de vencer". [Ver no Mobbin](https://mobbin.com/screens/da0c60b4-8280-4cff-8c8a-40accb15fe2b?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Jobber** (iOS): busca de faturas com etiquetas de situação (aguardando pagamento, pagas, perdidas). [Ver no Mobbin](https://mobbin.com/screens/95dcfccc-de94-43a2-a033-fb76472803ce?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Forest** (iOS), só estrutura: lista mínima com a pílula "pago". [Ver no Mobbin](https://mobbin.com/screens/ae31c48e-42f6-4d57-af29-68cc29678360?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Stripe** (web): tabela densa de clientes com muitas colunas e filtros. Fica como contraexemplo para o celular. [Ver no Mobbin](https://mobbin.com/screens/cffea421-b951-4ba7-8ddd-571a990d3ed1?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

Padrões:

- **O vencimento vem com uma frase relativa:** "vence em 2 dias", "vence em 4 abr", "atrasada há 149 dias". *Deel, Xero (web); Revolut Business, CRED (iOS).*
- **A situação é uma palavra numa pílula** (paga, em aberto, pendente). *Airwallex, Deel, Mercury, Midday (web); Forest (iOS).*
- **Poucos totais acima da lista** (em aberto, vencidas, pagas). *QuickBooks, Midday, Melio (web).*
- **Pagas e não pagas ficam separadas, ou a lista é agrupada por data.** *Wise, Jobber, Revolut Business, Remote, Up (iOS).*
- **As cobranças recorrentes têm um lugar próprio.** *Revolut Business (iOS), Xero (web).*

### 1.8 Primeiro uso pelo tipo de negócio

Referências:

- **Faire** (web): "qual destas descreve melhor a sua loja? Usamos isso para ajustar as recomendações". Traz blocos grandes ("café ou restaurante", "academia ou estúdio", "salão ou spa"…) e **"outro"**. [Ver no Mobbin](https://mobbin.com/screens/3c74cafc-322f-436b-98ec-e5710962fdfe?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Stripe** (web): "escolha o ramo que mais combina com o seu negócio", em cartões com ícone e **exemplos de empresas conhecidas** em cada um. [Ver no Mobbin](https://mobbin.com/screens/fb3c6732-cbe9-48ba-95bd-0a607445f953?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Jasper** (web): o assistente pergunta na própria conversa ("vou fazer algumas perguntas rápidas para personalizar") e dá o ramo em pílulas, com "outro" e "passo 0 de 5". [Ver no Mobbin](https://mobbin.com/screens/873bf947-bbab-4b64-b0cf-40bcd3dcfe64?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Wix** (web): "que tipo de negócio você tem? Isso dá opções mais personalizadas", com busca que sugere enquanto digita, avançar e **pular**. [Ver no Mobbin](https://mobbin.com/screens/4727f8a4-c71b-44ab-8066-38bd05fa2c1f?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Bonsai** (web): "conte sobre seu negócio para ajustarmos o produto", com uma lista para digitar ou escolher. [Ver no Mobbin](https://mobbin.com/screens/885acd32-99c1-4efd-9fa2-96420aee051c?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Square** (web): "que tipo de negócio você é?", com o link "me ajude a descobrir" e o botão **terminar depois**. [Ver no Mobbin](https://mobbin.com/screens/f3641878-2bb0-4f0e-8a47-8c67707244e9?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Docusign** (web): "usamos isso para personalizar sua experiência", com o ramo e pular. [Ver no Mobbin](https://mobbin.com/screens/d0b62e5f-12f4-4238-8dd6-4186822b4197?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **QuickBooks** (web): "isso ajuda a fazer sugestões melhores para o seu negócio", com o ramo **opcional**. [Ver no Mobbin](https://mobbin.com/screens/0bcafc75-066f-45a4-9d90-38205c0fa0f2?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Shopify** (iOS): "prepare-se para vender: use este guia", uma lista de passos com o feito marcado. [Ver no Mobbin](https://mobbin.com/screens/32ac5921-43be-435c-88cc-9e29bd8eb23e?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Nextdoor** (iOS): página de um negócio local, "prepare-se para o sucesso", com progresso em segmentos. O primeiro passo é **"enviar um logo ou foto"**. [Ver no Mobbin](https://mobbin.com/screens/a1a199f9-9429-41f0-bc64-ff228b62f44e?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Instagram** (iOS): conta profissional, "1 de 7 passos". Cada linha diz por que aquilo ajuda. [Ver no Mobbin](https://mobbin.com/screens/4b3858f7-f4f2-4e0e-941a-85ea66a48270?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Deel** (iOS): próximos passos com "feito" ou "não começado" em cada linha. [Ver no Mobbin](https://mobbin.com/screens/9111bcbb-ed06-4eb8-ad6e-b174f77ae9fb?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Turo** (iOS): "mais um passo: termine os passos abaixo para os hóspedes reservarem", em grupos com contagem. [Ver no Mobbin](https://mobbin.com/screens/c9aac5fd-b8fb-4676-94db-9b3c0896b09e?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Lex** (iOS) e **Cleo AI** (iOS), só estrutura: os passos que faltam primeiro e os feitos apagados com check. [Lex](https://mobbin.com/screens/fec5309b-bbd1-4b8d-ae01-e4aba0d80d8d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [Cleo AI](https://mobbin.com/screens/c80a9ae9-9e0f-40d9-827d-578b33a0fb1f?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Podia** (web): "como começar", com "revise os ajustes: **adicione um logo**". [Ver no Mobbin](https://mobbin.com/screens/c878c6c2-cc22-41c9-a366-f81d57a8abd3?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

Padrões:

- **Uma pergunta por tela, com o porquê** ("para personalizar", "para sugerir melhor"). *Wix, Bonsai, Square, Docusign, QuickBooks, Faire, Jasper (web).*
- **Opções em blocos grandes ou pílulas, sempre com "outro";** busca quando a lista é longa. *Faire, Stripe, Jasper (blocos); Wix, Bonsai (busca) (web).*
- **Sempre dá para pular ou terminar depois.** *Wix, Square, Docusign, QuickBooks (web).*
- **A configuração do negócio é uma lista curta com contagem, e cada passo diz por que importa.** *Shopify, Nextdoor, Instagram, Deel, Turo (iOS).*
- **"Enviar o logo" é um passo do primeiro uso.** *Nextdoor (iOS), Podia (web).*
- **O que não vimos:** numa tela só, não dá para ver a lista de passos **mudar** conforme o tipo escolhido. A ligação entre tipo e passos é **proposta nossa**, apoiada no "isso ajuda a personalizar" que todos esses produtos dizem.

### 1.9 Sugestões da IA a partir dos dados da empresa

Referências:

- **GoDaddy** (web): **"sua próxima melhor ação · recomendado: com base nos seus objetivos"**, num cartão só, com um botão e um X. A lista de marketing vem abaixo. [Ver no Mobbin](https://mobbin.com/screens/e561870b-6813-4476-ab14-60062479206e?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Semrush** (web): **"recomendações semanais com IA: os temas foram escolhidos com base no seu site e na descrição do seu negócio"**, com polegares e "gerar mais ideias". [Ver no Mobbin](https://mobbin.com/screens/88ba02df-5128-43af-bb13-8a2850712a6b?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Google Ads** (web): a recomendação principal com **"recomendado porque…"** e o impacto estimado. É densa, por isso só a estrutura interessa. [Ver no Mobbin](https://mobbin.com/screens/d9531eb3-ef5f-403d-af27-b2265e78f457?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Rox** (web): "seu foco de hoje". Ao abrir, aparecem o achado, a **"ação recomendada"**, "1 fonte", uma linha de que pode errar, "perguntar outra coisa" e um botão de ação. [Ver no Mobbin](https://mobbin.com/screens/3f692f59-31ca-4254-8d47-1112661613a1?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Peec AI** (web): cartões de ação com prioridade e **feito, recusar e para fazer**. [Ver no Mobbin](https://mobbin.com/screens/bf1f0dfc-94de-4d62-af35-653fbcd49dc3?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Linktree** (web): cada cartão de números tem uma **pergunta pronta** ("como consigo mais visitas?") que abre o assistente ao lado. A resposta usa os dados da pessoa ("só o Instagram está recebendo cliques"). [Ver no Mobbin](https://mobbin.com/screens/ef283191-28bb-4ecc-86eb-9750fbc67d62?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) No celular, ela começa com "deixa eu ver sua configuração e seus números" e cita "nos últimos 7 dias, 11 visitas e 39 cliques". [Ver no Mobbin](https://mobbin.com/screens/edd2228e-e0cc-475c-b8c7-69c812572ed5?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Shopify** (iOS): **"vou olhar suas vendas recentes, os canais de visita e a configuração da loja"**, um resumo recolhido de passos e, depois, o total vendido nos últimos 30 dias, em 2 pedidos. [Ver no Mobbin](https://mobbin.com/screens/35165828-f5df-478b-8b2e-73cf8025107b?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Origin** (iOS), só estrutura (finanças pessoais): **"pergunta do dia: estou com o caixa positivo?"** com "perguntar ao assistente", e cartões "para você" com um número e uma ação. [Ver no Mobbin](https://mobbin.com/screens/5f9407fb-dfbe-45cb-b013-c0eddc1a8da8?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Cash App** (iOS), só estrutura: a resposta é um gráfico com o período escrito e a linha "pode errar, confira". [Ver no Mobbin](https://mobbin.com/screens/2d543e0f-4c65-44d5-8828-a35df58ba902?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **monday.com** (iOS): o resumo termina com "quer sugestões para melhorar seu quadro?" e a linha "a IA pode errar, revise". [Ver no Mobbin](https://mobbin.com/screens/10216883-2047-4b25-8e46-ae8a0ffe70ad?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Cleo** (iOS), só estrutura: os números aparecem na conversa e são seguidos de respostas prontas, entre elas **"deixar a Cleo mais esperta"**. [Ver no Mobbin](https://mobbin.com/screens/c9fc6adc-37a7-435b-baff-5ca70c720ea4?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Basedash** (web): pergunta sobre dados, resposta com tabela, "pensou por 9 segundos" e polegares. [Ver no Mobbin](https://mobbin.com/screens/6a5e9363-d6bd-4528-aad8-20fb2638a990?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- **Monarch** (web): conselhos com categoria, título, texto curto e "não começado · 8 tarefas". [Ver no Mobbin](https://mobbin.com/screens/53631102-dc15-414f-92b8-e6802620d214?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

Padrões:

- **Cada sugestão diz por que veio e de onde** ("com base no seu site", "recomendado porque", "1 fonte", "dados de…"). *GoDaddy, Semrush, Google Ads, Rox, Linktree (web); Binance (iOS).*
- **Uma sugestão tem uma ação principal e um jeito de dispensar.** *GoDaddy, Peec AI, Rox (web).*
- **A sugestão pode ser avaliada** (polegar para cima ou para baixo). *Semrush, Causal, Basedash (web).* Na Mira: é a matéria-prima da "rede Mira" que aprende.
- **Perguntas prontas presas aos números abrem o assistente já com o contexto.** *Linktree (web); Origin (iOS); Asana (web, seção 1.1).*
- **Antes de responder, o assistente diz o que vai olhar. Depois, cita números e o período.** *Shopify, Linktree (iOS).*
- **Têm um ritmo:** "da semana", "foco de hoje". *Semrush, Rox (web).*

## 2. Opções comparadas

**A. Onde a Mira "flutua" (porta de entrada)**

| Opção | Como é | A favor | Contra | Onde vimos |
|---|---|---|---|---|
| **1. Íris flutuante no canto** (direita; no celular, logo acima da barra de abas) | botão redondo de 52–56 px | sempre à mão; é a "Mira que flutua" pedida na visão; não mexe na barra de abas do MIRA_PRODUCT §3 | pode cobrir conteúdo; precisa sumir no chat, com o teclado aberto e com folhas abertas | Craft, Causal, Podia (web); Zalando (iOS, na borda) |
| 2. Pílula no centro de baixo com o escopo ("Pedir à Mira sobre Conexões") | pílula larga | diz o contexto | no celular, disputa espaço com a barra de abas | Dovetail, Fabric (web) |
| 3. Item na barra de abas | ícone entre as abas | não cobre nada | muda a barra definida no MIRA_PRODUCT §3 e parece "mais uma tela", não uma ajudante | Structured (iOS) |
| 4. Botão no cabeçalho, junto de "De olho" | ícone no topo | não cobre nada | longe do polegar; o cabeçalho já tem a pílula | não vimos em 2 produtos (**a confirmar**) |

**B. Como o assistente abre**

| Opção | A favor | Contra | Onde vimos |
|---|---|---|---|
| **Painel à direita, por cima da página** (computador, uns 420 px) | o dono não perde a tela; a Mira "vê" o mesmo que ele | ocupa uma faixa da tela larga | Jobber, Asana, Wix, Causal, Fabric (web) |
| **Folha por cima** (celular, quase a tela toda) | reaproveita `Sheet.tsx`; fecha com um toque | cobre a tela de baixo | Shopify, Linktree, monday.com, Binance (iOS) |
| Ir para /chat (é o que acontece hoje) | nada novo | perde o lugar e o contexto | — |

**C. Como captar a voz**

| Opção | Como funciona | Privacidade | iPhone e Android | Custo |
|---|---|---|---|---|
| **1. Gravar no navegador e transcrever no servidor** (`MediaRecorder` + serviço de voz) | um arquivo curto vai ao servidor da Mira, que manda ao serviço de voz e apaga | nós decidimos para onde vai e quando apaga | o Safari grava em MP4/AAC (o WebKit ligou a gravação por padrão no beta do iOS 14.3, em 23/11/2020) e em WebM/Opus desde o Safari 18.4 (WebKit, 31/3/2025); o servidor precisa aceitar os dois | por minuto do serviço de voz (**a confirmar**, ver o documento de voz desta pesquisa) |
| 2. Reconhecimento do próprio navegador (Web Speech API) | o navegador transcreve | por padrão, o áudio vai a um serviço de reconhecimento e não funciona sem internet; existe a opção de processar no aparelho, que exige baixar o pacote do idioma (MDN, consultado em 2026-11-08) | o suporte varia por navegador (**a confirmar** por aparelho) | zero para nós |
| 3. Ditado do teclado do celular | a pessoa toca no microfone do próprio teclado | fica a cargo do sistema do celular | já funciona hoje, sem nada novo | zero |

**D. O gesto de gravar**

| Opção | A favor | Contra | Onde vimos |
|---|---|---|---|
| **Tocar para gravar, com X e ✓** | funciona com mouse e leitor de tela, e para quem tem pouca firmeza na mão; dá tempo de pensar | dois toques | Urban Company, Notion, Claude (iOS) |
| Segurar para gravar, deslizar para cancelar, cadeado | é o gesto do WhatsApp, que o dono brasileiro já conhece | difícil no computador e para acessibilidade; o gesto fica escondido | WhatsApp, Yubo, Discord, LinkedIn, DeepSeek (iOS) |

**E. Tecnologia para desenhar e animar a Íris**

| Opção | A favor | Contra | Fonte |
|---|---|---|---|
| **CSS + SVG + `motion`** | zero biblioteca nova (o `motion` já está no `web/package.json`); reaproveita as manchas de `web/src/components/Aurora.tsx`; o movimento reduzido já vale em `App.tsx` (`MotionConfig reducedMotion="user"`) | menos "orgânico" que um personagem desenhado por um animador | código do repositório (2026-11-08) |
| Rive (máquina de estados) | estados ligados por transições desenhadas: "conecta animações e define a lógica das transições" | precisa de um designer de movimento e de um runtime novo (peso **a confirmar**) | docs do Rive (sem data) |
| Lottie | animações exportadas de ferramentas de motion | troca de estado menos natural; peso **a confirmar** | não pesquisado a fundo (**a confirmar**) |
| WebGL ou shader | brilho muito fluido | gasta bateria e placa de vídeo, é difícil de acessibilizar e é exagero para 28 px | — |

**F. Como o lembrete chega ao dono**

| Canal | Situação hoje | Condição | Custo |
|---|---|---|---|
| **Aviso dentro da Mira** | existe (`agent_notices`, verificação a cada 30 min em `scheduler_service.py`) | só aparece com o app aberto | zero |
| **Notificação no celular** (Web Push) | não existe | no iPhone, só com a Mira **na tela de início** e iOS/iPadOS 16.4 ou mais, e o pedido de permissão tem de vir de um toque (WebKit, 16/2/2023) | sem cobrança por mensagem conhecida (**a confirmar**) |
| WhatsApp do próprio dono | o motor antigo já manda lembretes por WhatsApp (`process_due_reminders` a cada 60 s, `whatsapp_service.py`), com template fora da janela de 24 h | número conectado; o doc 04 aponta que o motor usa a versão v20.0 da API, que expirou em 24/9/2026 | mensagem de utilidade: R$ 0,0350 no Brasil (doc 04, tabela da Meta de 1/10/2026) |
| E-mail | não existe envio de e-mail | — | — |

**G. Como a nota fiscal chega**

| Entrada | A favor | Contra | Fase |
|---|---|---|---|
| **Foto ou PDF pelo "+" da caixa** (ou arrastar, no computador) | simples; não depende de conexão nenhuma | o dono precisa lembrar de mandar | 1 |
| Encaminhar a nota pelo WhatsApp para o número da Mira | é onde a nota já chega para muita gente | depende do WhatsApp conectado (doc 04) | 2 |
| Um e-mail próprio de notas | pega o que chega por e-mail (Shopify importa contas do e-mail) | exige caixa de entrada própria | 3 |
| Buscar a nota direto na prefeitura ou na SEFAZ | automático | assunto do documento fiscal (**a confirmar**) | — |

## 3. Recomendação para a Mira (com o porquê)

### 3.1 A Íris: a identidade da Mira como assistente

**A ideia.** "Mira" vem de *mirar* e a promessa é "a Mira fica de olho na sua empresa" (MIRA_PRODUCT §1). O logo já é uma íris branca com a pupila deslocada sobre o degradê azul→verde (`web/src/components/Logo.tsx`). A Íris é esse olho **ganhando vida**: um círculo com a aurora da Mira dentro (céu, azul, teal e verde, com um brilho lima pequeno), o anel branco da íris e a pupila. A pupila "olha" para o que importa: o cartão que mudou, o aviso que chegou, o dono quando ele fala. É abstrata, sem rosto nem mascote, como os assistentes de voz das grandes plataformas (seção 1.3), e é inconfundível porque é o logo.

**Por que não um anel ou um mascote.** Anel colorido sobre fundo liso é o visual da Meta AI no WhatsApp (azul e roxo) e do DJ do Spotify (verde sobre azul, a paleta mais parecida com a da Mira). Rostos e mascotes (Notion, TikTok, Shop, Fable) puxam para o lazer. A Íris fica longe dos dois.

**Os estados.** Valem para os três tamanhos: 28 px (avatar no chat, no lugar do `Logo`), 52–56 px (botão flutuante) e 96–120 px (gravação em tela cheia, fase 3).

| Estado | Quando | Como a Íris fica | Movimento | O que fica escrito (região `role="status"`) | Com "menos movimento" |
|---|---|---|---|---|---|
| **Repouso** | nada acontecendo | aurora parada, anel branco e pupila um pouco para cima e para a direita, como no logo | **nenhum contínuo**; ao trocar de tela, a pupila "olha" para o conteúdo novo (300 ms) e volta | rótulo do botão: "Falar com a Mira" | parada |
| **Tem algo para você** | aviso novo, lembrete vencendo, proposta esperando | igual, com um ponto âmbar e o número na borda (o mesmo número da pílula "De olho") | um anel se abre **uma vez** quando chega (até 1,2 s), como o ponto de "De olho" já faz | "Falar com a Mira · 2 avisos" | só o ponto |
| **Ouvindo** | gravando um áudio | íris maior, pupila no centro e mais aberta | o tamanho (100 a 110%) e a aurora seguem o volume da voz, lido com o `AnalyserNode` (MDN) | "Gravando áudio · 0:07" | tamanho fixo; só o tempo corre |
| **Pensando** | esperando a resposta | pupila menor | a pupila dá voltas lentas (uma a cada 2,4 s) e a aurora gira devagar; depois de 8 s entra o contador da CH2 | "Pensando a fundo… · 12 s" (o rótulo que já vem de `GET /me`) | parada; só texto e contador |
| **Agindo** | fazendo algo aprovado (criar lembrete, guardar nota, ler o site) | um anel fino de progresso em volta da íris | o anel corre, e o cartão que está mudando ganha uma borda com a aurora | a tarefa em palavras: "Guardando a nota…" | anel parado e texto |
| **Feito** | terminou | o anel fecha e vira um ✓ verde (`--mira-green`) | 600 ms, depois volta ao repouso | "Pronto: lembrete marcado para sexta, 9h" | troca direta |
| **Não deu** | erro ou sem internet | íris acinzentada | nenhum | "Não consegui agora. Tento de novo?" | igual |

**Regras de movimento e acessibilidade**

- **Nada se move sozinho por muito tempo no repouso.** A WCAG 2.2, critério 2.2.2 (nível A), pede um jeito de pausar, parar ou esconder tudo o que se move sozinho por mais de 5 s ao lado de outro conteúdo, a não ser que o movimento seja essencial (W3C, consultado em 2026-11-08). Por isso, os laços contínuos (ouvindo, pensando, agindo) só rodam **enquanto a Mira trabalha** e sempre têm parada à mão: cancelar a gravação ou "Parar" no lugar de enviar.
- **Menos movimento:** quando o aparelho pede movimento reduzido, a Íris fica parada e só o texto muda. Animações que aumentam ou deslocam objetos grandes podem incomodar quem tem distúrbios vestibulares (MDN, `prefers-reduced-motion`, atualizado em 10/6/2026). O app já respeita isso em `App.tsx`.
- **Curvas e tempos da casa:** transições de 150 a 350 ms com `EASE = [0.22, 1, 0.36, 1]` (`web/src/lib/motion.ts`).
- **Uma Íris por tela:** quando o painel abre, o botão flutuante some e a Íris passa para o cabeçalho do painel.
- **O desenho é decoração** (`aria-hidden`); o estado sempre existe em texto. O botão tem 44 px ou mais de área de toque e `aria-label`.
- **Cores:** só os tokens da Mira (`--mira-sky`, `--mira-blue`, `--mira-teal`, `--mira-green`, com no máximo um brilho de `--mira-lime`). Nada de roxo ou rosa. Contorno branco de 1 px sobre fundos escuros, como o estilo Noite do Criar.

### 3.2 Recomendações

Cada uma tem um código, o esforço (S pequeno, M médio, L grande), o porquê e quem já faz assim.

**ID1 · A Íris no chat e no "pensando"** · S
- Trocar o `MiraAvatar` (hoje é o `Logo`) e os três pontinhos do `Typing` em `Chat.tsx` pela Íris nos estados repouso e pensando, mantendo o rótulo "Pensando a fundo…".
- Por quê: dá identidade própria à Mira sem nada novo para o dono aprender.
- Já fazem: Notion, Fabric, Bevel, TikTok (iOS), com um avatar pequeno ao lado da palavra do estado.

**AS1 · A Íris flutuando em todas as telas** · M
- No computador, um botão de 56 px no canto inferior direito. No celular, 52 px à direita, 16 px acima da barra de abas, respeitando a área segura.
- Some no /chat (lá já existe a caixa), com o teclado aberto, com uma folha ou o painel abertos, na tela de entrada e durante a exportação do carrossel.
- Mostra o ponto âmbar com o número quando há avisos.
- Na primeira vez, um balão: "Me chame de qualquer tela. Pode escrever ou mandar áudio." com "Entendi".
- Por quê: a visão pede a Mira flutuando, esperando para ajudar.
- Já fazem: Craft, Causal, Dovetail, Fabric (web); Zalando e Grok (iOS), com o balão de primeira vez.

**AS2 · O painel da Mira abre onde o dono está, com o contexto da tela** · M
- No computador, um painel à direita (uns 420 px) por cima da página. No celular, a folha que já existe, quase em tela cheia.
- O cabeçalho tem a Íris, "Mira", uma etiqueta do lugar ("Em Conexões"), "abrir em tela cheia" (leva à mesma conversa em /chat) e fechar.
- Dentro fica **a mesma conversa** do /chat, com as mesmas propostas e recibos, mais a caixa com microfone.
- O painel abre com uma frase e até 3 sugestões daquela tela:

  | Tela | Sugestões (exemplos) |
  |---|---|
  | Início | "O que tenho para hoje?" · "Quem está me devendo?" |
  | Conexões | "O que falta conectar?" · "Conectar o WhatsApp" |
  | Cérebro | "O que você ainda não sabe da empresa?" |
  | Rotinas | "Cobrar quem atrasou todo dia 5" |
  | Conversas | "Quem está esperando resposta?" |
  | Criar | "Ideias de post para esta semana" |

- O lugar da tela vai junto da mensagem (`context.screen`). No servidor, entra no bloco variável do prompt, depois do prompt fixo com cache (MIRA_PRODUCT §4). Assim a Mira explica o que falta conectar ou ensinar, como a visão pede.
- Por quê: o princípio "Conversa é a interface" (MIRA_PRODUCT §1) fica valendo em toda tela.
- Já fazem: Jobber, Asana, Wix, Causal, Fabric (web), com o painel ao lado; Shopify, Linktree, monday.com, Binance (iOS), com a folha; Dovetail e Asana (web), com o escopo dito.

**VZ1 · Microfone na caixa: tocar, gravar e mandar** · M (depende de um serviço de voz)
- Na `PromptBox`, um botão de microfone (44 px) ao lado de enviar.
- Gravando, a caixa vira uma barra: **X** (cancelar) | a Íris pequena reagindo à voz e o tempo "0:07" | **✓ Enviar**. Limite de 2 min, com aviso aos 1:45. A região de estado diz "Gravando áudio, 7 segundos".
- **O primeiro toque** pede o microfone ao navegador, com uma linha da Mira antes: "Vou usar o microfone só enquanto você grava."
- **Ao enviar,** o balão do dono mostra "🎤 0:12" e o texto transcrito, com "Corrigir" (o texto volta para a caixa). Se a transcrição vier vazia ou duvidosa, o texto volta para a caixa com "Confira o que eu entendi" e não é enviado.
- Como as ações da Mira já passam por proposta e aprovação, enviar direto, como no WhatsApp, é seguro. Um erro de transcrição aparece no cartão antes de qualquer ação.
- **O áudio é apagado** do servidor depois de transcrito. No navegador ele só existe enquanto é enviado (decisão do Luiz, seção 7).
- "Segurar para gravar", no jeito do WhatsApp, entra depois, como atalho, se os donos pedirem nos testes.
- Por quê: a visão pede mandar áudio de qualquer lugar; tocar com X e ✓ é o jeito mais acessível.
- Já fazem: Perplexity, Grok, Meta AI, Google, DeepSeek (iOS) e Wix (web), com o microfone na caixa; Urban Company, Notion, Claude (iOS), com tocar, X e ✓; Shopify e Claude (iOS), com o texto que fica na conversa.

**VZ2 · Conversa por voz em tela cheia** · L (fase 3)
- A Íris grande, "Estou ouvindo…", e os botões Mudo, Texto (a transcrição) e Encerrar. O brilho nasce da borda de baixo como a aurora. Precisa de voz sintetizada, do documento de voz.
- Fica fora da fase 1: a visão pede mandar áudio, não uma ligação.
- Já fazem: WhatsApp (Meta AI), Google, Pi, Claude, Spotify, Shop (iOS).

**MC1 · "Sua marca": a Mira tira logo, cores e jeito de falar do site** · M
- Uma tela "Sua marca" (sugestão: /marca, na folha "Mais" e na barra lateral) com três blocos: **Logo**, **Cores** e **Jeito de falar**.
- O jeito de falar vem do tom que o Cérebro já guarda na camada Identidade. Se o dono mudar ali, o Cérebro muda junto.
- **Com site:** a mesma leitura do site (`read_site`, que já usa a ferramenta `web_fetch` da Anthropic) passa a devolver também até 3 candidatos de logo (ícone, ícone da tela de início, imagem de compartilhamento) e a cor do tema. A Mira mostra "Achei isto no seu site", com o logo, 2 ou 3 cores e o jeito de falar, mais **"Usar na minha marca"** e "Trocar".
- **Sem site:** enviar o logo (PNG, JPG ou WebP até 2 MB; **sem SVG**, por segurança). As cores saem do próprio logo, com amostras prontas e uma cor própria.
- Cada bloco diz onde aparece: "Aparece nos seus carrosséis". Só cite outros lugares (cobranças, link de pagamento) quando for verdade.
- Ao lado (ou embaixo, no celular), uma **prévia ao vivo**: a capa de um carrossel com o logo e as cores.
- Uma linha: "Use só logo e imagens que são da sua empresa."
- **No Criar:** um estilo novo, "Sua marca", primeiro da lista quando existe um kit. O logo vai na capa e na lâmina final. Se uma cor não der contraste AA com o texto, a Mira troca o texto para branco ou `mira-ink` sozinha; já existe um teste de contraste em `web/src/lib/contrast.test.ts`.
- **Primeiros passos:** no Studio, "Enviar seu logo" pode ser um dos 3 passos.
- Por quê: a visão pede carrosséis únicos por empresa, com o logo e a marca definidos nas configurações.
- Já fazem: Mailchimp, Typeform, Profound, Arcade, Bloom, Dub, QuickBooks (web), com a marca a partir do site; Okta, Bonsai, Wrangle, Dub (web), com a prévia ao vivo; Canva, Photoroom e Profound, com a voz da marca; GoDaddy (web) e Canva (iOS), com a marca dentro do editor.

**LB1 · "Me lembre de…" vira um cartão com uma decisão** · M
- "Contratei um freelancer hoje, me lembre de pagar ele."
- Se faltar o quando, a Mira pergunta só isso, com respostas prontas ("Sexta, 9h", "Dia 10, 9h", "Outro dia").
- Depois, a proposta: **"Lembrete · Pagar o freelancer · sexta, 14 nov, 9h · Te aviso aqui na Mira"**, com "Pode lembrar" e "Agora não".
- Aceita, vira o recibo de uma linha da CH1: "✓ Lembrete marcado para sex., 14 nov, 9h · Ver lembretes".
- Lembretes repetidos ("todo dia 5") seguem a mesma frase em palavras.
- Por quê: é o mesmo modelo de proposta e recibo que a Mira já tem.
- Já fazem: TikTok, Saturn Calendar, Structured, Bevel, Me+, Tiimo (iOS).

**LB2 · Na hora, o lembrete vira aviso com Feito, Adiar e Apagar** · M
- Um aviso do tipo `reminder` aparece na lista calma de avisos (IN1 do guia anterior), na ordem do vencimento. Exemplo: título "Pagar o freelancer", texto "Você me pediu para lembrar hoje às 9h."
- Ações: **"Feito"** (principal) e **"Adiar"**, que abre a folha com "Em 1 hora (10h15)", "Amanhã às 9h", "Segunda às 9h" e "Escolher…". "Apagar" fica no menu do aviso.
- Atrasado vem escrito: "Era para hoje às 9h".
- No fim da folha de avisos, "Próximos lembretes" (até 3) e "Ver todos".
- Por quê: lembrete que não se resolve com um toque vira barulho.
- Já fazem: Craft (web e iOS), Finch, YouTube, Joi (iOS), com as três ações; Linear e Mesh (iOS), com o adiar mostrando o horário.

**LB3 · Avisar no celular, pedindo na hora certa** · M
- Logo depois do primeiro lembrete aprovado, o recibo ganha a linha **"Quer que eu te avise no celular também?"**, com uma prévia de como o aviso vai aparecer e "Ativar avisos" ou "Agora não".
- No iPhone sem a Mira na tela de início, uma folha explica como instalar. O pedido do sistema só aparece depois do toque, como o iOS exige (WebKit, 16/2/2023).
- Horário de silêncio padrão: 22h às 7h (decisão do Luiz).
- Por quê: pedir permissão sem contexto queima a chance.
- Já fazem: Chick-fil-A, Badoo, Vocabulary, 5 Minute Journal, Wysa, Noom (iOS).

**NF1 · Nota ou recibo pela caixa, com conferência antes de guardar** · L
- No "+" da caixa, "Enviar nota ou recibo" (câmera, foto ou PDF).
- Na conversa aparece um cartão "Lendo sua nota…" com a Íris agindo. Depois vem o cartão de conferência:
  - a miniatura do documento (toque para ampliar);
  - os campos: quem emitiu (nome e CNPJ), tipo (NF-e, NFS-e, NFC-e ou recibo), número, data, valor total e categoria sugerida;
  - os campos incertos com um "Confira" âmbar, e o que não deu para ler com "Não consegui ler";
  - **"Guardar para o contador"** como ação principal e "Corrigir".
- No computador, "Corrigir" abre a conferência maior, com o documento à esquerda e os campos à direita. No celular, o documento fica em cima, recolhível, e os campos embaixo.
- Depois vem o recibo: "✓ Guardei a nota de R$ 1.250,00 (Fornecedor X) em Notas de novembro · 3 notas · Ver". As notas ficam no Cérebro, camada Financeiro, agrupadas por mês, com "Baixar para o contador". O formato do arquivo é **a confirmar** com o contador.
- A Mira nunca inventa um campo. Se não leu, diz.
- Quais campos usar para cada tipo de nota brasileira (chave de acesso, código de verificação etc.) é **a confirmar**, alinhado com o documento fiscal desta pesquisa.
- Por quê: ler notas e guardar para o contador está na visão. Uma nota mal lida guardada sem conferência é pior que nenhuma.
- Já fazem: Airwallex, QuickBooks, Acctual, Revolut Business, Mercury, Shopify (web); Expensify, Splitwise (iOS).

**CB1 · Cobranças: uma lista curta com o dia de cada cliente** · L (depende do documento de pagamentos)
- A lista é agrupada em **Atrasadas** (no topo, ícone âmbar), **Vencem esta semana**, **Próximas** e **Pagas este mês** (recolhido).
- Cada linha tem o nome, o dia ("todo dia 5"), o valor e a situação em palavras: "Vence em 3 dias", "Atrasada há 4 dias", "Paga em 3 nov".
- Acima, uma linha só: "Este mês: 12 cobranças · 9 pagas · 2 vencem esta semana · 1 atrasada".
- O toque abre a folha do cliente, com o histórico, a próxima cobrança, "Mudar o dia" e "Enviar agora" (com aprovação).
- Para criar, basta pedir no chat: "O João paga todo dia 10, R$ 200" vira uma proposta.
- O envio automático ("eu mando o Pix 2 dias antes e no dia") é uma rotina, sem chave nova nesta tela.
- Por quê: a visão pede vencimentos diferentes por cliente (dia 5, 10 ou 30) sem confusão.
- Já fazem: Deel, Xero (web), Revolut Business, CRED (iOS), com a frase relativa; Airwallex, Deel, Mercury, Midday (web), com a pílula; QuickBooks, Midday, Melio (web), com poucos totais; Wise, Revolut Business, Remote, Up (iOS), com o agrupamento.

**PU1 · O tipo de negócio vem do site e é confirmado com um toque** · M
- Depois da leitura do site (CA1 e IN3 do guia anterior), a Mira diz: "Pelo seu site, vocês são uma **pizzaria com delivery**. Acertei?", com **Sim** e **Não, é outro**.
- "Não" abre blocos grandes com "Outro" e "Pular". Uma lista inicial, **a confirmar**: Restaurante e delivery · Beleza e estética · Saúde e clínicas · Educação e cursos · Academia e esportes · Loja e varejo · Serviços e autônomos · Outro.
- Sem site, a mesma pergunta vem direto, nos blocos.
- O tipo vira um fato do Cérebro ("Tipo: Restaurante e delivery") e escolhe os 3 passos de "Primeiros passos" (IN3):

  | Tipo | 1 | 2 | 3 |
  |---|---|---|---|
  | Restaurante e delivery | Me mostrar o cardápio (link ou foto) | Conectar o WhatsApp | Receber pedidos e anotar no seu sistema |
  | Beleza, saúde, academia | Serviços, preços e horários | Conectar o WhatsApp | Lembrar o cliente 1 dia antes |
  | Educação, assinaturas | Alunos e dia de vencimento | Conectar pagamentos | Cobrar no dia de cada um |
  | Loja e varejo | Catálogo (link) | Conectar o WhatsApp | Responder preço e estoque |
  | Serviços e autônomos | Seus serviços | Conectar pagamentos | Lembrar cobranças e pagamentos |

- Por quê: uma pergunta só, e a Mira já sabe a resposta na maioria das vezes.
- Já fazem: Faire, Stripe, Jasper, Wix, Bonsai, Square, Docusign, QuickBooks (web), com a pergunta, os blocos e o pular; Shopify, Nextdoor, Instagram, Deel, Turo (iOS), com a lista curta.

**SG1 · Uma sugestão por semana, com número, período, origem e um botão** · M (precisa de dados reais)
- No Início, logo abaixo do resumo, um cartão "Sugestão da semana", **só quando há dados de verdade**. Exemplo:
  - o achado: "Nos últimos 30 dias, 4 dos 12 clientes pagaram depois do dia 10";
  - a origem: "Dos seus pagamentos";
  - os botões **"Lembrar 2 dias antes"** e "Agora não";
  - 👍 e 👎.
- Sob números (Cérebro e Cobranças), perguntas prontas abrem o painel com o contexto ("Por que atrasou?").
- No chat, a Mira primeiro diz o que vai olhar ("Vou olhar seus pagamentos dos últimos 30 dias") e depois cita números e período.
- As avaliações viram a base da "rede Mira" que aprende: só dados agregados e sem conteúdo dos clientes (pergunta 9 da seção 7).
- Por quê: a visão pede sugestões a partir de como cada empresa está, e o princípio "nunca inventa fatos" pede origem e número.
- Já fazem: GoDaddy, Semrush, Google Ads, Rox, Linktree (web) e Binance (iOS), com a origem; GoDaddy, Peec AI, Rox (web), com uma ação; Semrush, Causal, Basedash (web), com a avaliação; Shopify e Linktree (iOS), com "vou olhar…" e números.

**O que evitar**

- Rostos, olhos de desenho, mascotes e personagens (Notion, TikTok, Shop, Fable). Anel grosso colorido sobre fundo liso (Meta AI no WhatsApp, Spotify DJ).
- Animação contínua no repouso (WCAG 2.2.2). Mais de uma Íris animada ao mesmo tempo.
- Passos de pensamento inventados (v0). O guia anterior já diz: só uma linha verdadeira e o tempo (CH2).
- Seletor de modelo no painel (Fabric). A Mira escolhe o modelo por tarefa (MIRA_PRODUCT §4).
- Central de notificações com abas, filtros e "marcar tudo como lido" (Fireflies, Air, Meetup, Deel). Os avisos da Mira continuam uma lista calma.
- Tabela densa de clientes (Stripe). Texto cru extraído de documento (Mistral AI).
- Pedir permissão de notificação ou de microfone ao abrir o app, sem contexto.
- Mandar áudio sem dizer o que acontece com ele. Guardar áudio "por garantia".
- Uma linha genérica de "a IA pode errar" em toda tela. Na Mira, a frase de cuidado vai onde decide algo ("Confira antes de guardar"), na voz dela.

## 4. Como implementar na Mira

Cada etapa entrega algo que funciona sozinho. A ordem vai do que não precisa de conta nova ao que depende de outros documentos.

**Etapa 1 · Íris e painel (só front, sem custo novo):** ID1, AS1, AS2
- `web/src/components/MiraOrb.tsx` (novo) e `MiraOrb.test.tsx`:
  - `props`: `state: 'idle' | 'attention' | 'listening' | 'thinking' | 'acting' | 'done' | 'error'`, `size`, `level?` (0 a 1, volume da voz), `count?` e `label`.
  - SVG 64×64 com `clipPath` circular. Dentro, as manchas da aurora, com as mesmas cores de `index.css`, o anel branco e a pupila.
  - O movimento por estado vem de variantes do `motion`. O volume entra numa variável CSS atualizada por `requestAnimationFrame`, como a `Aurora` já faz.
  - Os testes conferem o texto de estado e a ausência de animação com movimento reduzido.
- `web/src/components/AssistantLauncher.tsx` (novo): o botão flutuante, as regras de sumir (rota `/chat/*`, `visualViewport` menor com o teclado aberto, folha aberta) e o ponto de avisos (o mesmo `watch.notices.length` da `AgentStatus`).
- `web/src/components/AssistantPanel.tsx` (novo): o painel do computador e a `Sheet` no celular. Usa um `ChatThread` tirado de `web/src/pages/Chat.tsx`, para não duplicar mensagens, propostas e recibos. Tem a etiqueta do contexto e as sugestões por tela.
- `web/src/components/AppLayout.tsx`: monta o botão e o painel.
- `web/src/lib/store.tsx`: `assistantOpen`, `assistantThreadId` e `openAssistant(screen)`.
- `web/src/pages/Chat.tsx`: o `MiraAvatar` e o `Typing` passam a usar a `MiraOrb`.
- API: `POST /threads` e `POST /threads/{id}/messages` aceitam `context?: { screen: string }`, opcional e sem quebrar nada. Arquivos: `app/schemas/business.py` e `app/services/business/agent_service.py`, que põe o contexto no bloco variável do prompt.

**Etapa 2 · Áudio:** VZ1
- `web/src/components/VoiceRecorder.tsx` (novo):
  - `getUserMedia({ audio: true })` e `MediaRecorder`. O tipo vem de `MediaRecorder.isTypeSupported`: `audio/webm;codecs=opus` onde houver; senão `audio/mp4`, o caso dos iPhones antes do Safari 18.4 (WebKit, 2020 e 2025).
  - Um `AnalyserNode` (`getByteTimeDomainData`) calcula o volume e alimenta a `MiraOrb`.
  - Limite de 2 min. O X cancela; o ✓ envia.
- `web/src/components/PromptBox.tsx`: o botão de microfone. Ele só aparece quando `me.voice === true`, do mesmo jeito que a Mira já passa para o modo demonstração quando falta a chave da IA.
- `app/api/voice.py` (novo): `POST /api/voice/transcribe`.
  - Recebe multipart com `audio` (até 2 min e 5 MB; `audio/webm`, `audio/mp4`, `audio/ogg`) e devolve `{ text, durationMs }`. Apaga o arquivo no fim, em `finally`.
  - Erros: 413 se o arquivo for grande, 415 se o tipo for inválido, 502 se o serviço falhar (mensagem em pt-BR) e 429 pelo `app/core/rate_limit.py`.
- `app/services/media_service.py`: `transcribe_audio` hoje é um `NotImplementedError` e é o lugar natural para ligar o serviço de voz, que vem do documento de voz (**a confirmar**).
- `app/core/config.py`: `VOICE_PROVIDER` e a chave do serviço. `GET /me` ganha `voice: boolean`.
- O Histórico (`agent_activity`) registra "áudio transcrito" **sem** o conteúdo, só a duração.

**Etapa 3 · Lembretes no app:** LB1, LB2
- Tabela nova `owner_reminders` (migração `alembic/versions/0024_owner_reminders.py`; a numeração das migrações aqui é só indicativa, porque outros documentos também propõem tabelas) com:
  - `id`, `workspace_id`, `title`, `due_at`, `recurrence` (texto simples: `monthly:5`, `weekly:mon`), `status` (`open`, `done`, `deleted`), `snoozed_until`;
  - `source_message_id` (a conversa em que foi combinado), `created_at`, `done_at`.
  - Modelo em `app/models/owner_reminder.py`.
- `app/services/business/agent_service.py`: um tipo novo de proposta, `reminder`, que ao ser aceita cria o lembrete e o recibo.
- `app/services/business/reminders.py` (novo):
  - acha os lembretes vencidos e cria ou atualiza um `AgentNotice` (`kind='reminder'`, `dedupe_key='reminder:{id}'`, `severity='warning'`);
  - "Feito" fecha o lembrete e também o aviso; "Adiar" muda o `snoozed_until`.
  - Entra como um job a cada 60 s em `app/services/scheduler_service.py`, ao lado do `process_due_reminders`, que já roda nesse ritmo.
- Rotas em `app/api/reminders.py`:
  - `GET /api/reminders?status=open`
  - `POST /api/reminders/{id}/done`
  - `POST /api/reminders/{id}/snooze` com `{ until }`
  - `DELETE /api/reminders/{id}`
- `web/src/components/NoticeFeed.tsx`: as ações Feito e Adiar no aviso `reminder`, mais os "Próximos lembretes".
- Reaproveitar do motor antigo:
  - o entendedor de datas em pt-BR de `app/services/parser_service.py` ("amanhã às 9", "dia 10"), útil no modo demonstração e para conferir a data que a IA propôs;
  - o envio por WhatsApp com template (`reminder_service.plan_outbound_delivery`), para o canal opcional do dono, depois de atualizar a versão da API como o doc 04 pede.
  - A tabela antiga `reminders` é ligada a `users` (o número de WhatsApp), não à empresa da Mira. Reaproveite a lógica, não a tabela.

**Etapa 4 · Sua marca:** MC1
- Tabela nova `brand_kits` (migração 0025) com `workspace_id` (único), `logo_key`, `colors` (JSON com até 3 cores hexadecimais), `source` (`site` ou `owner`) e `updated_at`. O jeito de falar continua no Cérebro.
- `app/services/business/claude_agent.py`: o esquema de saída de `read_site` ganha `logoCandidates[]` e `themeColor`, sem chamada extra de IA.
- `app/services/business/brand.py`:
  - baixa o logo escolhido só quando o dono confirma, com as mesmas regras de endereço da leitura do site (`normalize_site_url` em `agent_service.py` já recusa IP, localhost, domínios internos e portas fora de 80 e 443). Como hoje o site é lido pela infraestrutura da Anthropic e o logo passaria a ser baixado pelo nosso servidor, conferir também o IP resolvido, para não buscar um endereço interno;
  - limita o tamanho a 2 MB, aceita só tipos de imagem e recodifica para PNG (Pillow, **a confirmar** a dependência);
  - tira 2 ou 3 cores do logo.
- Rotas em `app/api/brand.py`:
  - `GET /api/brand`
  - `POST /api/brand/suggest`: lê o que o site já deu e não salva
  - `PUT /api/brand` com `{ colors?, logoFrom? }`
  - `POST /api/brand/logo` (multipart)
  - `DELETE /api/brand/logo`
- Front:
  - `web/src/pages/Brand.tsx` (nova) e a rota `/marca` em `web/src/App.tsx`;
  - um item em `web/src/lib/nav.ts`;
  - o estilo `brand` em `web/src/components/carousel/SlideCanvas.tsx` e `web/src/lib/carousel.ts` (cores por variáveis CSS e logo na capa e no fim).
- O Histórico ganha "marca atualizada". A exportação e o apagar conta passam a incluir o logo.

**Etapa 5 · Avisos no celular:** LB3
- `web/vite.config.ts`: trocar para `strategies: 'injectManifest'` com um `web/src/sw.ts` próprio, que trata `push` e `notificationclick` e abre o aviso certo. Outra opção é `workbox.importScripts`. Continua valendo **nunca cachear /api**.
- Tabela `push_subscriptions` com `account_id`, `endpoint`, `p256dh`, `auth`, `created_at` e `user_agent`. Rotas `POST` e `DELETE /api/push/subscriptions`.
- O envio usa chaves VAPID nas variáveis `WEB_PUSH_VAPID_PUBLIC_KEY`, `WEB_PUSH_VAPID_PRIVATE_KEY` e `WEB_PUSH_SUBJECT`, com uma biblioteca de Web Push para Python (**a confirmar** qual e a versão).
- O job da Etapa 3 manda o push junto do aviso.
- No iPhone, conferir antes se a Mira está instalada (modo `standalone`) e só então mostrar "Ativar avisos".

**Etapa 6 · Notas e recibos:** NF1
- Tabela `documents` (migração) com:
  - `workspace_id`, `kind` (`nfe`, `nfse`, `nfce`, `recibo`, `outro`), `storage_key`, `mime`, `size`;
  - `status` (`reading`, `needs_review`, `saved`, `failed`), `fields` (JSON), `uncertain` (lista de campos);
  - `source` (`chat` ou `whatsapp`), `created_at` e `confirmed_at`.
- Rotas em `app/api/documents.py`:
  - `POST /api/documents`: multipart com JPG, PNG, WebP ou PDF até 10 MB; responde `{ id, status: "reading" }`
  - `GET /api/documents/{id}`
  - `PATCH /api/documents/{id}` com `{ fields, confirm: true }`
  - `GET /api/documents?month=AAAA-MM`
  - `GET /api/documents/export?month=` fica para depois do formato do contador.
- `app/services/business/ai_router.py`: uma tarefa nova, `doc_extract`, no nível `fast` (Haiku 5.5).
  - Imagem ou PDF na entrada; o PDF entra como bloco `document`, como na referência da API.
  - Saída em JSON estrito via `output_config.format`, validada com Pydantic, como pede o MIRA_PRODUCT §4.
  - Reduzir a imagem antes de enviar, porque o custo cresce com a resolução (seção 5).
  - Se muitos campos vierem incertos, tentar de novo no nível `reply`.
- Front: `web/src/components/DocumentReview.tsx` (o cartão e a folha de conferência), o "+" da `PromptBox` (entrada de arquivo com `accept="image/*,application/pdf"` e câmera no celular) e a lista de notas em `web/src/pages/Brain.tsx` (camada Financeiro).
- Plano: a definir (decisão do Luiz).

**Etapa 7 · Tipo de negócio, sugestões e cobranças:** PU1, SG1, CB1
- PU1:
  - o esquema de `read_site` ganha `businessType` (um dos tipos da lista);
  - a proposta de confirmação é um tipo novo, `business_type`;
  - os roteiros ficam numa lista fixa no servidor (`app/services/business/playbooks.py`, novo), lida pelo cartão "Primeiros passos".
- SG1:
  - um job semanal por empresa, com a tarefa `weekly_suggestion` no nível `reply`, guardado como aviso `kind='suggestion'`;
  - `POST /api/feedback` com `{ target, id, rating }` e a tabela `agent_feedback`.
  - Só roda quando há dados (pagamentos ou conversas) suficientes.
- CB1: depende do modelo de cobranças do documento de pagamentos. Esta pesquisa entrega só a forma da tela (seção 3.2).

**Testes:**
- `vitest`: `MiraOrb` (estados e movimento reduzido), `VoiceRecorder` (com `MediaRecorder` falso), ações de lembrete no `NoticeFeed`, `Brand`, `DocumentReview`.
- `pytest`: cada rota nova com 401, 404 de outra empresa, 413, 415 e 422, mais o job de lembretes (com relógio fixo).

**Documentos que mudam antes do código** (como o MIRA_PRODUCT pede):
- §2: a Íris e os estados;
- §4: as tarefas `doc_extract` e `weekly_suggestion`, e a voz como serviço externo;
- §7: os avisos de lembrete e de sugestão;
- §8: o Histórico ganha marca, lembrete, nota e áudio (sem conteúdo);
- §9: as rotas novas.

## 5. Custos e riscos

**Custos (estimativas; medir no uso real)**

| Item | Custo | Base e data |
|---|---|---|
| Íris (CSS, SVG e `motion`) | R$ 0 em bibliotecas | `web/package.json` do repositório (2026-11-08) |
| Ler uma nota com Haiku 5.5 | uns **US$ 0,0005 ≈ R$ 0,003** por nota: uns 3.500 tokens de entrada (imagem e instruções) a US$ 0,10/MTok, mais uns 300 de saída a US$ 0,50/MTok, sem contar o raciocínio adaptativo | preços e "1 token por quadrado de 28×28 px; 1280×720 dá perto de 1.200 tokens" na referência da API Claude do projeto (`shared/models.md` e `shared/cost-optimization.md`, 2026-11-08; a fórmula de imagem deve ser conferida na página de Vision) |
| A mesma nota com Sonnet 5.5 (repetição, se precisar) | uns **US$ 0,010 ≈ R$ 0,05** por nota (US$ 2 e US$ 10/MTok) | idem |
| 100 notas por mês | uns US$ 0,05 com Haiku 5.5, ou US$ 1,00 se todas fossem para o Sonnet 5.5 | conta acima |
| Sugestão da semana com Sonnet 5.5 (uns 5.000 tokens de entrada e 400 de saída) | uns **US$ 0,014 ≈ R$ 0,07** por empresa por semana | idem |
| Marca a partir do site | quase zero: sai da leitura do site que já existe (só mais alguns tokens de saída) | `claude_agent.read_site` |
| Transcrição de voz | por minuto do serviço escolhido (**a confirmar** no documento de voz) | a API Claude, pela referência do projeto, não lista entrada de áudio |
| Avisos no celular (Web Push) | sem cobrança por mensagem conhecida (**a confirmar**) | — |
| Lembrete pelo WhatsApp do dono | R$ 0,0350 por mensagem de utilidade | doc 04 (tabela da Meta de 1/10/2026) |
| Guardar logos e notas | depende de onde ficam os arquivos (**a confirmar**) | — |

**Riscos**

- **iPhone.** Avisos no celular só funcionam com a Mira instalada na tela de início (iOS/iPadOS 16.4 ou mais), e a permissão só pode ser pedida a partir de um toque (WebKit, 16/2/2023). Quem não instala não recebe, e a tela precisa ensinar a instalar.
- **Formato do áudio.** O iPhone grava em MP4/AAC (WebKit, 2020) e só faz WebM/Opus a partir do Safari 18.4 (WebKit, 31/3/2025). Se o servidor aceitar um formato só, perde parte dos aparelhos.
- **Microfone no app instalado no iPhone.** Ainda não verificamos como o pedido de permissão se comporta no app instalado (por exemplo, se ele pergunta de novo a cada abertura): **a confirmar em aparelho**.
- **Reconhecimento do navegador.** Por padrão, o áudio vai para um serviço de fora (MDN). Usar sem avisar o dono quebraria o princípio de confiança.
- **LGPD.**
  - O áudio do dono e as notas, com CPF ou CNPJ de terceiros, são dados pessoais (Lei 13.709/2018, art. 5º, I). Dado biométrico ligado a uma pessoa é dado sensível (art. 5º, II); a Mira **não** identifica ninguém pela voz e não deve começar a fazer isso.
  - Vale a necessidade: tratar só o mínimo (art. 6º, III). Por isso, apagar o áudio depois de transcrever.
  - As notas entram em "Baixar meus dados" e "Apagar conta" (art. 18).
- **Erro de leitura da nota.** Valor ou CNPJ errados guardados para o contador geram retrabalho e perda de confiança. A conferência é obrigatória, e um campo incerto nunca vai direto.
- **Imagens de terceiros.** Um logo tirado do site pode não ser da empresa (por exemplo, o de um parceiro). Por isso o dono confirma, e fica a linha "use só imagens da sua empresa". Também há o risco de SVG malicioso: aceitar só imagens bitmap e recodificar.
- **Botão cobrindo conteúdo** no celular, ou em cima do botão principal de uma tela. É preciso testar cada tela a 375 px e manter as regras de sumir.
- **Acessibilidade.** Movimento contínuo sem parada falha a WCAG 2.2.2 (nível A), e animação grande incomoda quem tem distúrbio vestibular (MDN). O repouso é parado.
- **Parecer outra marca.** Anel verde sobre azul lembra o DJ do Spotify; anel azul e roxo lembra a Meta AI. Validar a Íris com um designer antes de publicar.
- **Barulho.** Lembretes e sugestões demais viram o painel de notificações que a Mira quer evitar. Uma sugestão por semana, horário de silêncio e Feito ou Adiar com um toque.

## 6. O que o Luiz precisa providenciar

1. **Aprovar o conceito da Íris** (o olho do logo como avatar animado). Se quiser uma versão mais rica, desenhada por um designer de movimento (Rive), isso é opcional e pode vir depois.
2. **Conta e chave do serviço de transcrição** escolhido no documento de voz (**a confirmar**). Sem ela, o microfone não aparece.
3. **Lugar para guardar arquivos** (logos, notas e áudio temporário). Pode ser um *bucket* compatível com S3 ou um volume no servidor; escolher com o documento de infraestrutura (**a confirmar**).
4. **Domínio com HTTPS**, que o PWA já exige. As chaves VAPID do Web Push nós mesmos geramos, sem conta externa.
5. **Aparelhos de teste:** um iPhone com iOS 16.4 ou mais, para os avisos, de preferência também com Safari 18.4 ou mais, para o áudio em WebM, e um Android.
6. **Texto de privacidade revisado** cobrindo áudio (o que é feito e quando é apagado), notas fiscais (o que fica guardado e por quanto tempo) e o serviço de voz usado. Os textos só podem afirmar o que o código faz (MIRA_PRODUCT §8).
7. **Conversa com o seu contador:** em que formato ele quer receber as notas do mês (PDF, XML, planilha) e com quais campos.
8. **Se quiser lembretes pelo WhatsApp do dono:** o template de utilidade aprovado na Meta e a atualização do motor antigo para uma versão da API em vigor (doc 04).

## 7. Perguntas em aberto

1. **Áudio:** enviar direto, como no WhatsApp (recomendado, porque as ações já pedem aprovação), ou sempre mostrar o texto para conferir antes?
2. **Guardar o áudio original?** A recomendação é apagar logo depois de transcrever; guardar só se houver um motivo claro e escrito.
3. **Onde fica "Sua marca":** página própria em "Mais" e na barra lateral (recomendado, porque o Criar também usa) ou dentro do Cérebro, na camada Identidade?
4. **A Íris aparece em todas as telas,** ou some também em Criar e Conversas, onde há botões importantes no canto?
5. **Horário de silêncio dos avisos no celular** (sugestão: 22h às 7h) e se o dono pode mudar.
6. **Lembretes também pelo WhatsApp do próprio dono?** Custa R$ 0,0350 por mensagem (doc 04) e depende do template aprovado.
7. **Quais tipos de negócio** ganham roteiro primeiro? A lista de 8 tipos da seção 3.2 é um ponto de partida, **a confirmar**.
8. **Notas fiscais:** em que plano entram (Pro? Studio?) e por quanto tempo ficam guardadas?
9. **"Rede Mira":** quais avaliações e números agregados podem ser usados para melhorar a Mira para todos, com qual consentimento e sem conteúdo dos clientes?
10. **Conversa por voz em tela cheia** (VZ2, com a Mira falando de volta): vale o custo de voz sintetizada, ou o áudio escrito já basta?
11. **A frase de cuidado:** "Confira antes de guardar" nas notas e "Eu só faço algo depois que você aprovar" no painel precisam bater com o modo de delegação (pergunta 3 do guia anterior).

## 8. Fontes

Todas consultadas em **2026-11-08**.

**Web e documentação**

- WebKit, "Web Push for Web Apps on iOS and iPadOS" (publicado em 16/2/2023): https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/
- WebKit, "WebKit Features in Safari 18.4" (publicado em 31/3/2025; MediaRecorder com WebM/Opus e Declarative Web Push para apps na tela de início): https://webkit.org/blog/16574/webkit-features-in-safari-18-4/
- WebKit, "MediaRecorder API" (publicado em 23/11/2020; MP4 com H.264 e AAC; ligado por padrão no iOS 14.3 beta): https://webkit.org/blog/11353/mediarecorder-api/
- Apple Developer, "Sending web push notifications in web apps and browsers". Só o título foi lido, porque a página carrega o texto por script; os requisitos vêm do WebKit: https://developer.apple.com/documentation/usernotifications/sending-web-push-notifications-in-web-apps-and-browsers
- MDN, "Using the Web Speech API" (reconhecimento por serviço de servidor por padrão; opção de processar no aparelho): https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API/Using_the_Web_Speech_API
- MDN, "prefers-reduced-motion" (atualizado em 10/6/2026): https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion
- MDN, "AnalyserNode" (atualizado em 22/8/2026): https://developer.mozilla.org/en-US/docs/Web/API/AnalyserNode
- W3C, "Understanding Success Criterion 2.2.2: Pause, Stop, Hide" (WCAG 2.2): https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html
- Planalto, Lei nº 13.709/2018 (LGPD), arts. 5º, 6º e 18: https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm
- Rive, "State Machine Overview" (sem data): https://rive.app/docs/editor/state-machine/state-machine
- Referência da API Claude que acompanha o Claude Code 2.1.317 (preços e capacidades dos modelos; custo de imagem; PDF como bloco `document`): arquivos locais `claude-api/shared/models.md`, `claude-api/shared/cost-optimization.md` e `claude-api/python/claude-api/files-api.md`.
- Documento 04 desta pesquisa, `docs/research/04-whatsapp-business.md` (preços do WhatsApp no Brasil a partir de 1/10/2026, taxa de câmbio implícita, versão da API do motor antigo).
- Código do repositório lido em 2026-11-08: `docs/MIRA_PRODUCT.md`, `docs/MIRA_UI_REFERENCES.md`, `web/src/components/{Aurora,Logo,AgentStatus,PromptBox,AppLayout}.tsx`, `web/src/pages/Chat.tsx`, `web/src/lib/{nav,motion,types,api}.ts`, `web/vite.config.ts`, `web/package.json`, `app/services/business/{catalog,claude_agent,agent_service,watch}.py`, `app/services/{scheduler_service,reminder_service,parser_service,whatsapp_service,media_service}.py`, `app/models/{agent_notice,account,reminder}.py`.

**Mobbin**

- Todas as telas citadas foram vistas em 2026-11-08. O link de cada uma está na seção 1, exatamente como a busca devolveu, com o app, a plataforma e o que a tela mostra. Não guardamos imagens, porque os links de imagem expiram.
- Foram 20 buscas de telas (8 no web e 12 no iOS) e 1 de fluxos (iOS).
- Durante a pesquisa, o Mobbin devolveu este aviso de uso, reproduzido como veio:

---

**Your Mobbin AI usage is high this month**

Usage is unlimited during beta. If your usage stays at this level, you may need to purchase more credits once limits take effect. [View usage and plan options](https://mobbin.com/settings/billing-and-usage?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

---

**Limites desta pesquisa**

- A cota de buscas na web desta rodada acabou no meio do trabalho. Por isso, alguns pontos ficaram **a confirmar** em vez de checados em duas fontes:
  - o comportamento do microfone no app instalado no iPhone;
  - o peso dos runtimes do Rive e do Lottie;
  - o custo do Web Push;
  - os campos oficiais da NF-e e da NFS-e.
- O resto foi checado direto nas páginas oficiais listadas acima.
