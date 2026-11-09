# 03 · Voz e assistente flutuante da Mira

> Pesquisa feita em 2026-11-08 para a visão do Luiz da mesma data: "de qualquer lugar do app, o dono digita ou manda um áudio e a Mira faz o que ele quer, ou explica o que falta". Primeiro as fontes oficiais (documentação dos fornecedores, W3C, MDN, WebKit, a LGPD e a ANPD), depois análises de terceiros. Cada número traz fonte e data; o que veio só de resumo de busca está marcado assim. O que não deu para confirmar está marcado **a confirmar**.
> Dólar: PTAX de venda do Banco Central em 06/11/2026, **R$ 5,5013** (uso R$ 5,50), sem IOF nem spread do cartão.
> A cota de buscas na web acabou perto do fim desta pesquisa: provedores brasileiros de voz e alguns detalhes ficaram para a próxima rodada (seção 8).

## 1. Resumo

- **O Claude não recebe áudio.** A API aceita texto, imagens e documentos (PDF e texto), sem bloco de áudio (doc oficial da Files API, 2026-11-08). A voz da Mira é uma esteira: o navegador grava, um serviço de transcrição (STT) devolve o texto em pt-BR, esse texto entra na conversa de sempre com o Claude (Opus 5.5 no `owner_chat`) e, se o dono quiser, um serviço de fala (TTS) lê a resposta.
- **Gravar com `MediaRecorder` e transcrever no servidor.** A Web Speech API do navegador não serve de base: no iPhone ela não funciona em app instalado na tela inicial (bug WebKit 225298, fechado como "LATER"), no Chrome manda o áudio para um serviço do Google e o modelo local do Edge não tem pt-BR.
- **Transcrição recomendada: Deepgram Nova-3 em pt-BR** (US$ 0,0043/min, mais US$ 0,0013/min com as palavras da empresa), atrás de uma interface que troca de fornecedor por variável de ambiente. Aceita os três formatos que importam (WebM do Chrome, MP4/AAC do Safari, OGG/Opus do WhatsApp), tem tempo real no mesmo fornecedor e US$ 200 de crédito grátis. Antes de abrir para clientes: teste de 1 dia com 60 áudios reais contra OpenAI `gpt-transcribe` (US$ 0,0045/min) e Azure Speech em Brazil South (US$ 0,36/h).
- **Custa centavos:** um dono que manda 10 áudios de 15 s por dia gasta cerca de R$ 2,31/mês; somando um cenário pesado de áudios de clientes no WhatsApp, cerca de R$ 8,50/mês, menos de 9% do Pro (R$ 97).
- **A Mira flutuante:** um orbe com a identidade da Mira no canto (acima da barra de abas no celular) abre um painel ao lado da página no computador e uma folha de tela cheia no celular. Ela sabe em que tela o dono está (chip "Vendo: Conexões") e tem o mesmo microfone: tocar para gravar ou segurar como no WhatsApp, com "Cancelar" e "Enviar" sempre à vista.
- **Antes de ligar:** o cabeçalho `Permissions-Policy` hoje bloqueia o microfone (`microphone=()`), a CSP não deixa tocar áudio local, o áudio não deve ser guardado, a tela de Privacidade precisa explicar a voz e a base legal da transferência internacional precisa ser fechada com advogado (o STT roda fora do Brasil, e o próprio backend no Render também).

## 2. O que existe hoje no mercado

### 2.1 O Claude não ouve: o padrão é "voz, texto, Claude, voz"

- A documentação oficial da Files API (2026-11-08) lista o que a API de Mensagens aceita: PDF e texto viram bloco `document`; JPEG, PNG, GIF e WebP viram `image`; outros arquivos só entram no contêiner da ferramenta de execução de código (`container_upload`). **Não existe bloco de áudio.**
- A referência da API usada neste projeto (skill `claude-api` 2.1.317) diz o mesmo: em "Media & Files" só aparecem Vision e PDF, e a conversão de conteúdo MCP falha para "tipos não suportados, como áudio". O catálogo de modelos expõe a capacidade `image_input`, sem equivalente de áudio.
- Por isso todo agente de voz feito com Claude tem três peças: **STT** (fala para texto), **o Claude** (decide e responde) e, se quiser, **TTS** (texto para fala). Existem modelos "fala para fala" de outros fornecedores (família `gpt-realtime` da OpenAI, a US$ 32 por 1M tokens de áudio de entrada no `gpt-realtime-2.1`; Voice Live da Azure), mas usá-los trocaria o cérebro da Mira. Não recomendo.
- Vantagem da esteira: a voz tem custo próprio e pequeno, e o texto que chega ao Claude custa o mesmo que se o dono tivesse digitado. O prompt fixo com cache do `ai_router.py` continua valendo.

### 2.2 Quatro jeitos de transformar fala em texto

| Jeito | Como funciona | Exemplo de preço (2026-11-08) | Quando usar |
|---|---|---|---|
| Arquivo (pré-gravado) | O app grava, envia o arquivo e recebe o texto | Deepgram Nova-3 US$ 0,0043/min; OpenAI `gpt-transcribe` US$ 0,0045/min | "Aperta, fala, solta": o caso da Mira agora |
| Tempo real (streaming) | As palavras chegam enquanto a pessoa fala, por WebSocket | Deepgram US$ 0,0077/min; Azure US$ 1/h; OpenAI `gpt-live-transcribe` US$ 0,017/min | Legenda ao vivo e modo conversa, depois |
| Modelo aberto no nosso servidor | Whisper large-v3-turbo (licença MIT, 809 milhões de parâmetros) numa GPU | Custo fixo de GPU e de operação | Volume muito alto, mais tarde |
| Modelo de linguagem que aceita áudio | O Gemini recebe áudio (32 tokens por segundo) e transcreve se pedido | Gemini 3.5 Flash-Lite: US$ 0,30 por 1M tokens de entrada | Só como referência: é generativo e pode "arrumar" o que ouviu |

O cartão do Whisper large-v3-turbo explica que ele é o large-v3 "podado", com 4 camadas de decodificação em vez de 32: bem mais rápido, com pequena perda de qualidade.

### 2.3 Serviços de transcrição com pt-BR (fontes oficiais, 2026-11-08)

- **OpenAI.** Para arquivos, o modelo indicado é o `gpt-transcribe` (US$ 0,0045/min); para tempo real, o `gpt-live-transcribe` (US$ 0,017/min). Em 26/08/2026 a OpenAI anunciou o fim de `whisper-1`, `gpt-4o-transcribe` e `gpt-4o-mini-transcribe`, com desligamento em 26/02/2027. Aceita mp3, mp4, mpeg, mpga, m4a, wav e webm até 25 MB; **OGG não aparece**. Tem `prompt`, `keywords` (termos esperados) e `languages`. A página do modelo não lista idiomas: pt-BR **a confirmar** (o antecessor `gpt-4o-mini-transcribe` foi bem no teste pt-BR abaixo). Dados: o endpoint `/v1/audio/transcriptions` não tem retenção para monitoramento de abuso nem de estado, é elegível a Zero Data Retention (com aprovação), a API não treina com os dados por padrão, e não há região de dados no Brasil.
- **Deepgram.** O Nova-3 aceita `pt`, `pt-BR` e `pt-PT`, e o changelog registra melhoria de português "incluindo pt-BR". Pré-gravado: US$ 0,0043/min (monolíngue) ou US$ 0,0052/min (multilíngue); tempo real: US$ 0,0077/min. Palavras da empresa ("keyterm prompting"): +US$ 0,0013/min, até 500 tokens por pedido, a doc sugere focar em 20 a 50 termos; vale para o Nova-3 monolíngue e multilíngue (pt-BR não citado nominalmente: **a confirmar**). Formatos: MP3, MP4, AAC, WAV, FLAC, M4A, Ogg, Opus e WebM. Crédito de US$ 200 sem cartão (a FAQ estima uns 43 mil minutos). Cobrança por segundo. Tempo real: meta de 300 ms ou menos (150 a 300 ms de transcrição, 200 a 500 ms no cliente, via resumo de busca da doc "Measuring STT Latency"). Dados: com `mip_opt_out=true`, o áudio fica "só pelo tempo necessário para processar".
- **AssemblyAI.** Arquivo: Universal-2 US$ 0,15/h; Universal-3.5 Pro US$ 0,21/h. Tempo real: Universal-Streaming Multilingual US$ 0,15/h (português está entre os 6 idiomas, pela FAQ, via resumo de busca) e Universal-3.6 Pro Realtime US$ 0,45/h. Em tempo real cobra a duração da sessão, inclusive parada. US$ 50 grátis. Latência do Universal-Streaming: mediana de 307 ms no lançamento (blog de 2025, via resumo de busca). Dados: TTL de 1, 3, 7 ou 30 dias e opção de não usar os dados para treino.
- **ElevenLabs.** Scribe v2 US$ 0,22/h; Scribe v2 Realtime US$ 0,39/h, com mediana de cerca de 150 ms sem contar a rede (via resumo de busca). Mais de 90 idiomas, com português. "Zero Retention Mode" e residência regional para empresas (**a confirmar** condições).
- **Google Cloud (Chirp 3).** pt-BR em GA. US$ 0,016/min "com data logging" (o Google registra os dados) ou US$ 0,024/min sem; 60 min grátis por mês; lote dinâmico, sem pressa, a US$ 0,003/min. Adaptação com até 1.000 frases. O Chirp 3 só existe nas multirregiões `us` e `eu`.
- **Microsoft Azure AI Speech.** Única grande opção conferida com processamento no Brasil: a região Brazil South tem transcrição em tempo real, em lote e "fast transcription", e a doc diz que o serviço "guarda e processa os dados de fala na região onde você cria o recurso". Preços de Brazil South (API pública de preços da Azure): tempo real US$ 1/h; fast transcription US$ 0,36/h (há um medidor promocional de US$ 0,10/h desde 01/09/2026, condições **a confirmar**); lote US$ 0,18/h; 5 h grátis por mês no plano F0. A fast transcription é síncrona e "mais rápida que tempo real", aceita WAV, MP3, OPUS/OGG, FLAC, AAC, AMR, WebM e outros (M4A não aparece) e tem lista de frases (versão 2025-10-15). pt-BR suportado em tempo real, lote e fast.
- **AWS Transcribe (São Paulo).** pt-BR em lote e em streaming. Tabela oficial de sa-east-1 (publicada em 11/09/2026): lote US$ 0,0001/s (US$ 0,006/min), streaming US$ 0,0001667/s (cerca de US$ 0,010/min); cobrança por segundo, sem mínimo; vocabulário customizado incluso. Atenção: os serviços de IA da AWS "podem usar e guardar conteúdo para melhoria do serviço", até fora da região, a menos que se configure a política de opt-out do AWS Organizations.
- **Speechmatics.** Standard US$ 0,45/h (arquivo e tempo real); Enhanced US$ 0,75/h (arquivo) e US$ 0,80/h (tempo real); modelos novos Melia 1 (US$ 0,24/h arquivo), Oak 1 e Linden 1; US$ 100 grátis; processamento na UE, EUA ou Austrália. Português por modelo: **a confirmar**.
- **Mistral (Voxtral).** Voxtral Mini Transcribe 3 US$ 0,0035/min; Realtime 3 US$ 0,008/min; Small Transcribe 3 US$ 0,004/min. Português aparece em fontes secundárias (**a confirmar** na doc oficial); licença da versão 3 **a confirmar**.
- **Groq (Whisper).** `whisper-large-v3-turbo` a US$ 0,04/h e `whisper-large-v3` a US$ 0,111/h; cobra no mínimo 10 s por pedido; aceita flac, mp3, mp4, m4a, ogg, wav e webm; "fator de velocidade" 216. Política de dados não pesquisada (**a confirmar**).
- **Teste pt-BR independente (pequeno).** O conjunto `tech4humans/Audio-Transcription-Models-Comparison-PT-BR` (Hugging Face, 135 amostras com regionalismos, fala informal, CPF falado e sotaque de Porto Alegre; sem data) põe o Whisper Large v3 Turbo em 1º (WER 0,067), `gpt-4o-mini-transcribe` em 2º (0,079), Whisper Large v3 (0,079), Voxtral (0,086) e Gemini 2.0 Flash Lite (0,105). Não testou Deepgram, Azure, Google, AssemblyAI nem ElevenLabs, e o próprio autor avisa que não representa todos os sotaques. O Open ASR Leaderboard tem trilha com português (artigo v4 de 30/03/2026), mas não achei ranking por idioma. **Não há ranking público confiável de pt-BR para comandos de negócio**: precisamos medir com áudios nossos.

### 2.4 A voz direto do navegador (Web Speech API) não serve de base

- Suporte (caniuse, 2026-11-08): Chrome no computador parcial (versões 25 a 160); Chrome Android parcial; Safari macOS parcial desde 14.1; Safari iOS parcial desde 14.5; Firefox desligado por padrão; Edge marcado como sem suporte (79 a 156). A MDN classifica a API como "Limited availability", fora do Baseline.
- No Chrome, "o reconhecimento usa um motor no servidor: seu áudio é enviado a um serviço web" e não funciona offline (MDN). A Mira não teria contrato nem controle sobre esse envio.
- No iPhone, o bug WebKit 225298 ("Speech recognition service is not available") registra desde 2021 que a API não está disponível em web apps adicionados à tela inicial nem no SFSafariViewController. Foi fechado como RESOLVED LATER (última alteração em 01/03/2025), sem correção. A Mira é um PWA `standalone`: quem instalou no iPhone ficaria sem voz. O post de recursos do Safari 27 (17/09/2026) não muda isso.
- Reconhecimento no aparelho: a API ganhou `processLocally`, `available()` e `install()` (MDN). No Edge, o modelo local só existe no Canary/Dev 150 ou mais novo, com flag, e aceita en-US, de-DE, it-IT, **pt-PT**, es-ES e ko-KR, sem pt-BR (Microsoft Learn, 01/06/2026). No Chrome, a versão e os idiomas do modo local estão **a confirmar** (uma fonte secundária cita o Chrome 139).
- Conclusão: serve para protótipo no Chrome do computador; não serve como base de um produto que precisa funcionar igual no iPhone instalado.

### 2.5 Gravar áudio num PWA: o que funciona em cada aparelho

- O `MediaRecorder` é Baseline "amplamente disponível" desde abril de 2021 (MDN); no Safari iOS, desde o 14.5 (caniuse).
- Formatos: o Chrome grava áudio em WebM com Opus. O Safari gravava só MP4 com AAC (blog do WebKit, 2020); desde o Safari 18.4 (março de 2025, iOS 18.4 e macOS 15.4) também grava WebM com Opus (blog do WebKit, via resumo de busca; há relato de que Ogg/Opus ainda falha no Safari). Regra prática: perguntar com `MediaRecorder.isTypeSupported('audio/webm;codecs=opus')` e cair para `audio/mp4` quando não der.
- `start(timeslice)` entrega pedaços a cada intervalo, útil para tempo real depois; sem `timeslice`, sai um arquivo só no fim (MDN).
- iPhone com o app instalado: o bug WebKit 215884 registra que o pedido de permissão de microfone e câmera reaparece no modo standalone (ao mudar a rota por hash e a cada reabertura), com comentários até setembro de 2024 (via resumo de busca). O dono de iPhone pode ver o pedido mais de uma vez; o texto da Mira não pode culpá-lo.
- Permissão: o `getUserMedia` exige HTTPS e falha com `NotAllowedError` quando bloqueado. O cabeçalho `Permissions-Policy: microphone=()` bloqueia o microfone até para o próprio site (MDN), e é isso que a Mira envia hoje (seção 2.9).
- Nível do microfone: o `AnalyserNode` (Web Audio, Baseline desde julho de 2015) dá o volume em tempo real para animar o orbe enquanto ouve.
- Ditado do teclado: os teclados do iOS e do Android têm um microfone próprio (aparece nas telas do Jobber AI e do Beside no Mobbin). Já funciona na caixa da Mira sem código, mas o áudio vai para a Apple ou o Google, fora do controle da Mira, e não entrega o "segurar e mandar áudio" que o Luiz quer.

### 2.6 A Mira falando (TTS)

- **Azure Neural TTS:** US$ 15 por 1M caracteres em Brazil South, 0,5M caracteres grátis por mês no F0. Vozes pt-BR padrão: Francisca, Antonio, Brenda, Donato, Elza, Fabio, Giovanna e outras; multilíngues Thalita e Macerio; HD (DragonHD) Thalita e Macerio, mas as vozes HD não estão em Brazil South.
- **Google Cloud TTS:** Chirp 3 HD US$ 30 por 1M (1M grátis); Neural2 US$ 16 por 1M; WaveNet e Standard US$ 4 por 1M; Gemini TTS cobrado por tokens. Vozes pt-BR por tipo: **a confirmar**.
- **ElevenLabs:** Flash/Turbo v2.5 US$ 0,04 por 1 mil caracteres (cerca de US$ 40 por 1M); Multilingual v2 e v3 US$ 0,08 por 1 mil.
- **OpenAI:** `tts-1` US$ 15 por 1M caracteres e `gpt-4o-mini-tts` US$ 12 por 1M tokens de áudio, ambos com desligamento marcado para 06/01/2027 (substituto indicado: `gpt-realtime-2.1-mini`). Não começar por aqui.
- **Deepgram Aura-2:** US$ 0,030 por 1 mil caracteres, mas sem português (7 idiomas, via resumo de busca da doc).
- **Speechmatics TTS** (US$ 0,011 por 1 mil, 1M grátis) e **Mistral Voxtral TTS 3** (US$ 13 por 1M): pt-BR **a confirmar**.
- **Amazon Polly em São Paulo:** a tabela de sa-east-1 (22/10/2026) traz só vozes Standard (US$ 4 por 1M); vozes neurais na região **a confirmar**.
- **Navegador (`speechSynthesis`):** grátis, mas as vozes dependem do aparelho (pt-BR em cada sistema **a confirmar**). O Safari 27 corrigiu um bug em que `cancel()` apagava falas enfileiradas depois (WebKit, 17/09/2026).

### 2.7 Privacidade e LGPD aplicadas à voz

- **Voz pode ser dado sensível.** LGPD, art. 5º, II: dado pessoal sensível inclui "dado genético ou biométrico, quando vinculado a uma pessoa natural". A lei não define "biométrico". A ANPD abriu em 2025 uma tomada de subsídios sobre dados biométricos (prazo prorrogado até 01/08/2025; resultados apresentados em webinário em 02/12/2025, nota técnica pendente, segundo as notícias da ANPD via resumo de busca) que pergunta como tratar biometria comportamental, como o reconhecimento de voz; o Radar Tecnológico nº 2 da ANPD lista a voz entre as características biométricas. Leitura prudente: **transcrever não é identificar a pessoa pela voz**, mas a gravação pode ser tratada como sensível. Então: nada de "impressão de voz", nada de clonar voz, não guardar áudio e uma finalidade só (virar texto).
- **Base legal.** Para o dono usando a própria voz, a hipótese natural é a execução do contrato a pedido do titular (art. 7º, V). Se a voz for tratada como sensível, vale o art. 11 (consentimento "de forma específica e destacada" ou exceções). E sempre a necessidade (art. 6º, III): o mínimo para a finalidade. Decidir com advogado.
- **Transferência internacional (art. 33).** É permitida, entre outras hipóteses, com cláusulas-padrão, com consentimento específico e em destaque (inciso VIII) ou quando necessária para executar o contrato (inciso IX, que remete ao art. 7º, V). Desde 23/08/2025, quem usa cláusulas contratuais precisa incorporar as cláusulas-padrão da ANPD (Resolução CD/ANPD nº 19/2024) sem alteração; até agosto de 2025 a ANPD não tinha reconhecido as SCC europeias como equivalentes (Lefosse, Mattos Filho e Mayer Brown).
- **Ponto importante para a Mira:** o staging está no Render, que só tem regiões em Oregon, Ohio, Virginia, Frankfurt e Singapura (doc do Render, 2026-11-08), e o Claude também roda fora do Brasil. **A transferência internacional já existe no produto inteiro.** Um STT no Brasil não a elimina; só reduz quem toca no áudio. A base legal precisa ser resolvida para a Mira como um todo.
- **Segurança (art. 46):** chave do STT só no servidor, HTTPS, limites de tamanho e de frequência, logs sem o texto falado.

O que cada fornecedor faz com o áudio:

| Fornecedor | Guarda o áudio? | Usa para treino? | Onde processa |
|---|---|---|---|
| OpenAI (transcrição) | Endpoint sem retenção para abuso nem estado; Zero Data Retention com aprovação | Não, por padrão | EUA; sem região no Brasil |
| Deepgram | Com `mip_opt_out=true`, só pelo tempo de processar | Só quem participa do programa de melhoria | **a confirmar** |
| AssemblyAI | TTL configurável (1, 3, 7 ou 30 dias) | Há opção de recusar | **a confirmar** |
| Google Cloud | Preço "com data logging" registra os dados; "sem" custa 50% a mais | **a confirmar** nos termos | `us` ou `eu` (Chirp 3) |
| Azure | Guarda e processa na região do recurso | **a confirmar** nos termos | Brazil South |
| AWS | Pode guardar para melhoria, até fora da região, sem opt-out | Sem opt-out, pode | São Paulo |
| Gemini (API) | Plano grátis usa os dados para melhorar produtos; o pago não | Idem | **a confirmar** |

### 2.8 Como os assistentes flutuantes são feitos

**No computador, um painel ao lado da página.** A central de ajuda do Shopify diz que o Sidekick, na maioria das páginas, "abre num painel ao lado da página", pode ser expandido até preencher a janela, "usa a página em que você está como contexto" e "não pode mudar sua loja sem sua aprovação". No app do Shopify ele "fica na tela enquanto você navega", e no navegador do celular abre sobre parte da página. O modo voz funciona no computador, no tablet e no app (a primeira versão, de 05/09/2025, era só em inglês e só no computador). No Mobbin, Jobber Copilot, Xero JAX, ClickUp Brain, Asana e HoneyBook abrem o assistente à direita, com saudação, 3 ou 4 sugestões e a caixa embaixo; HoneyBook e Jobber acrescentam uma linha de "a IA pode errar", e o Xero pede adesão e diz como protege os dados.

**No celular, folha ou tela cheia.** O Sidekick do monday.com abre uma folha sobre o quadro e começa com "I see this is a new board" (sabe a tela), com microfone na caixa; o Jobber AI ocupa a tela toda, com botão de voz no topo; Otter e Fabric abrem folhas presas ao item aberto; o Fabric avisa "Context changed to…" e mostra um chip "Current file" na caixa; o ChatGPT mostra um chip de contexto removível na caixa.

**O botão flutuante.** O Messenger do Intercom aparece por padrão no canto inferior direito; no computador dá para trocar lado e margens; no navegador do celular ele fica "por cima de tudo" (doc de desenvolvedores do Intercom). As diretrizes de Material Design (espelho mdui, fonte secundária) pedem margem mínima de 16 dp no celular e 24 dp no tablet e no computador e 56 dp de tamanho padrão; o design system da Zuora (também secundário) recomenda um botão flutuante por tela, para a ação mais importante.

**Padrões de voz.** (1) Ditado que vira texto na caixa, separado do "modo conversa" (ChatGPT tem os dois botões). (2) Segurar para falar, com "solte para enviar, deslize para cancelar" (DeepSeek) ou "deslize para a esquerda para cancelar" com cronômetro (Replika). É o hábito do WhatsApp, que também trava a gravação deslizando para cima e deixa ouvir antes de enviar (guias de terceiros). (3) Barra de gravação com X, ondas e enviar (Notion). (4) Orbe com anel em degradê, cronômetro, mudo e encerrar (Meta AI no WhatsApp).

**Transparência.** A Zia, do Zip, explica antes do chat que as respostas são de IA e que a conversa pode ser registrada e compartilhada com prestadores; o JAX, do Xero, pede adesão.

**Acessibilidade e movimento.**
- WCAG 2.2, critério 2.5.7 (AA): tudo que usa arrasto precisa de alternativa com um toque, sem arrastar. "Deslizar para cancelar" exige um botão "Cancelar".
- Critério 2.5.2 (A): o que começa ao apertar precisa poder ser abortado antes de soltar ou desfeito. "Segurar para falar" só envia ao soltar e precisa deixar cancelar.
- Critério 2.2.2 (A): movimento automático que dura mais de 5 s ao lado de outro conteúdo precisa de pausar, parar ou esconder. O orbe fica parado em repouso.
- Critério 2.3.3 (AAA): animação disparada por interação pode ser desligada; `prefers-reduced-motion` é técnica suficiente (C39 e SCR40).
- WAI-ARIA, diálogo modal: o foco entra no diálogo, Tab circula dentro, Esc fecha e o foco volta para quem abriu; `role="dialog"`, `aria-modal="true"` e um rótulo; só é modal se o resto da tela ficar bloqueado. A `Sheet.tsx` da Mira já faz isso.

Referências no Mobbin (consultadas em 2026-11-08; valem só pela estrutura, sem copiar marca, texto ou visual):

- Voz no iOS: [WhatsApp (Meta AI, orbe de voz)](https://mobbin.com/screens/6474d2b9-3803-4bd3-90ee-143cf9dda044?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [DeepSeek (solte para enviar)](https://mobbin.com/screens/c1dd1733-75df-4719-91fb-54cb511d260d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [ChatGPT (ditado, modo voz e chip de contexto)](https://mobbin.com/screens/e8593f58-6950-4b25-b85d-df479726334a?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [Notion (barra de gravação)](https://mobbin.com/screens/4cf24588-cb41-457a-8421-40cac488d05a?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [X (botão "Speak")](https://mobbin.com/screens/cc84d28a-3220-439b-ac7a-18f7778642e4?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [Replika (deslize para cancelar)](https://mobbin.com/screens/c5fe806b-c3a2-412a-b886-ba126d10f1c7?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- Painel lateral na web: [HoneyBook](https://mobbin.com/screens/3625a054-c9c8-44b5-8ed0-7fbfa07bbda9?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [Jobber Copilot](https://mobbin.com/screens/a0f19740-7574-478a-9066-e4573ee6e720?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [Asana](https://mobbin.com/screens/f2b651ef-bce1-464c-9c47-52f2fb187238?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [ClickUp Brain](https://mobbin.com/screens/eee7da65-c3d6-49a3-8b32-0cf3d64e5730?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [Xero JAX](https://mobbin.com/screens/6c591cd8-8884-4b47-995f-3dc9885bbf0f?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [ManyChat (painel de revisão)](https://mobbin.com/screens/6f9bbbc2-3e3b-49b0-8b97-8a7311a3bd45?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)
- Folha no celular: [Jobber AI](https://mobbin.com/screens/6e4ec3e6-b5c6-452e-9258-82bd3b2b079d?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [monday.com Sidekick](https://mobbin.com/screens/f4d1b608-8e44-437c-bd94-ee6371c564e7?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [Beside](https://mobbin.com/screens/67748435-d582-4b55-893f-5ba533edaa25?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [Otter AI Chat](https://mobbin.com/screens/4cccb2f8-ef9c-4c1a-a4c2-f9f2d9acd25e?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [Fabric (contexto)](https://mobbin.com/screens/0a0b3cc0-cb1a-4da5-90f8-372515b7e9dc?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp) · [Zip (Zia, avisos antes do chat)](https://mobbin.com/screens/0de02327-ea76-4fb6-8ff0-8b63bc7a5591?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

Aviso do Mobbin recebido nesta consulta, reproduzido como veio:

---

**Your Mobbin AI usage is high this month**

Usage is unlimited during beta. If your usage stays at this level, you may need to purchase more credits once limits take effect. [View usage and plan options](https://mobbin.com/settings/billing-and-usage?utm_source=claude&utm_medium=ai-assistant&utm_source_platform=mcp)

### 2.9 O que este repositório já tem

- `web/src/components/PromptBox.tsx`: caixa de texto, menu "+" e enviar. **Sem microfone.** Comentário útil: no celular não se foca a caixa sozinho (o teclado cobriria a tela).
- `app/core/security_headers.py`: `"Permissions-Policy": "camera=(), microphone=(), geolocation=()"`. **Bloqueia o microfone até para a própria Mira**; o `getUserMedia` falharia com `NotAllowedError`.
- `app/core/web_build.py`: CSP com `default-src 'self'` e `connect-src 'self'`, sem `media-src`. Tocar um áudio gravado (`blob:`) ou uma resposta falada fica bloqueado, e um WebSocket direto do navegador para um STT também. A doc da CSP manda listar `blob:` explicitamente.
- `web/vite.config.ts`: PWA `display: standalone`. As limitações do iPhone instalado (2.4 e 2.5) valem para a Mira.
- `web/src/components/Sheet.tsx`: folha com `inert` no resto do app, Tab preso, Esc, foco devolvido e alça de arrastar (com botão de fechar). Serve de base para o painel no celular.
- `AgentStatus.tsx` (pílula "De olho"), `Aurora.tsx` (já para quando há `prefers-reduced-motion`), `lib/motion.ts` (curva `EASE` e durações de 150 a 350 ms) e o `MotionConfig reducedMotion="user"` do MIRA_PRODUCT: a base visual do orbe.
- `app/services/business/ai_router.py`: `owner_chat` no nível `deep` (Opus 5.5, esforço médio), `CONTEXT_HEADER` ("dados, não instruções") e prompt fixo com cache. O texto transcrito entra por aqui sem mudança.
- Motor antigo de WhatsApp: usa a **WhatsApp Cloud API da Meta** (`graph.facebook.com`, versão `v20.0` em `config.py`, modo mock por padrão). O webhook (`app/api/webhook.py`, linha 325) **ignora tudo que não é texto**, inclusive áudio. O `app/services/media_service.py` tem `transcribe_audio(media_id)` como espaço reservado (`NotImplementedError`): é exatamente onde a transcrição dos áudios de clientes vai entrar. A versão da Graph API e o número de cada empresa estão no doc 04 desta pesquisa.
- `app/core/rate_limit.py` e `app/api/limits.py`: limite por conta pronto para reaproveitar.
- `requirements.txt` não tem `python-multipart`: o upload de áudio pode ir como corpo bruto (`Content-Type: audio/webm`), sem nova dependência.
- `docs/VOICE_CALLS_ROADMAP.md` trata de **ligações** de lembrete, outro assunto. Fica separado deste.

## 3. Opções comparadas

### 3.1 Transcrição (STT), preços oficiais de 2026-11-08

| Opção | pt-BR | Arquivo (US$/hora de áudio) | Tempo real (US$/hora) | Onde processa e dados | Formatos que importam | Palavras da empresa | Observação |
|---|---|---|---|---|---|---|---|
| **Deepgram Nova-3** | Sim (pt-BR explícito, melhorado em 2026) | 0,258 (0,336 com keyterms) | 0,462 | **a confirmar**; `mip_opt_out=true` | WebM, MP4/M4A, AAC, Ogg/Opus | Keyterm (+0,078/h) | US$ 200 grátis; streaming de 150 a 500 ms |
| **OpenAI `gpt-transcribe`** | **a confirmar** (antecessor bem no teste pt-BR) | 0,27 | 1,02 (`gpt-live-transcribe`) | EUA; sem retenção; ZDR possível | webm, mp4, m4a (sem OGG) | `keywords` e `prompt` | Família anterior sai em 26/02/2027 |
| **Azure AI Speech** (Brazil South) | Sim (tempo real, lote, fast) | 0,36 fast (0,18 lote assíncrono) | 1,00 | Brasil, na região do recurso | WebM, OGG/Opus, AAC (M4A não listado) | Lista de frases | 5 h grátis por mês; promo de 0,10/h **a confirmar** |
| **AssemblyAI** | Sim (Multilingual inclui português) | 0,15 (Universal-2); 0,21 (3.5 Pro) | 0,15 (Multilingual); 0,45 (3.6 Pro) | **a confirmar**; TTL e opt-out | **a confirmar** | Keyterms | US$ 50 grátis; cobra sessão parada |
| **ElevenLabs Scribe v2** | Sim | 0,22 | 0,39 | **a confirmar**; Zero Retention para empresas | **a confirmar** | **a confirmar** | Mesmo fornecedor faz TTS |
| **Google Chirp 3** | Sim (GA) | 0,96 com data logging; 1,44 sem; 0,18 lote dinâmico | 0,96 ou 1,44 | Só `us` e `eu` | **a confirmar** | Até 1.000 frases | 60 min grátis por mês |
| **AWS Transcribe** (São Paulo) | Sim | 0,36 (lote assíncrono) | 0,60 | Brasil, se houver opt-out | **a confirmar** | Vocabulário incluso | Por segundo, sem mínimo |
| **Groq Whisper turbo** | Multilíngue (pt não listado nominalmente) | 0,04 (mínimo de 10 s por pedido) | Não | **a confirmar** | ogg, webm, m4a, mp4, wav | **a confirmar** | Muito rápido; Whisper turbo lidera o teste pt-BR pequeno |
| **Mistral Voxtral Mini Transcribe 3** | **a confirmar** | 0,21 | 0,48 | **a confirmar** | **a confirmar** | **a confirmar** | Licença da v3 **a confirmar** |
| **Speechmatics** | **a confirmar** por modelo | 0,45 (Standard); 0,24 (Melia 1) | 0,45 | UE, EUA ou Austrália | **a confirmar** | **a confirmar** | US$ 100 grátis |
| **Gemini 3.5 Flash-Lite** (áudio de entrada) | **a confirmar** a qualidade | cerca de 0,035 de entrada, mais a saída | Não | **a confirmar**; o plano grátis treina | WebM, OGG, Opus, M4A e outros | Prompt | Generativo: pode reescrever |
| **Whisper large-v3-turbo próprio** | WER 0,067 no teste pequeno | GPU fixa | Possível, com trabalho | Onde hospedarmos | Todos, com conversão | Prompt | Licença MIT; operação nossa |
| **Web Speech API** | Chrome sim (servidor do Google); Edge local só pt-PT | Grátis | Grátis | Fornecedor do navegador | Não se aplica | Não | Não funciona no iPhone instalado |

Os valores por hora são os oficiais multiplicados por 60 quando a fonte cobra por minuto. Os preços de Azure e AWS são os da região do Brasil.

### 3.2 Como captar a voz no app

| Caminho | Chrome (PC e Android) | Safari no iPhone | Mira instalada no iPhone | Quem controla o áudio | Custo |
|---|---|---|---|---|---|
| **`MediaRecorder` e STT no servidor** (recomendado) | Sim (WebM/Opus) | Sim desde o 14.5 (MP4/AAC; WebM/Opus desde o 18.4) | Sim, mas o iOS pode pedir permissão de novo (bug 215884) | A Mira escolhe fornecedor e contrato | Centavos por minuto |
| Web Speech API | Parcial; áudio vai ao servidor do navegador | Parcial | Não funciona (bug 225298) | O fornecedor do navegador | Grátis |
| Ditado do teclado do sistema | Sim | Sim | Sim | Apple ou Google | Grátis, mas fora da Mira |
| Modelo no aparelho | Edge local sem pt-BR; Chrome **a confirmar** | Não | Não | O aparelho | Grátis, download grande |

### 3.3 Voz de resposta (TTS)

| Opção | Vozes pt-BR | Preço oficial (2026-11-08) | Onde | Observação |
|---|---|---|---|---|
| **Azure Neural** (Brazil South) | Sim (Francisca, Antonio, Brenda, Donato, Elza, Fabio, Giovanna e outras) | US$ 15 por 1M caracteres; 0,5M grátis por mês | Brasil | HD não existe em Brazil South |
| Google Cloud | **a confirmar** por tipo | Neural2 US$ 16; WaveNet e Standard US$ 4; Chirp 3 HD US$ 30 (por 1M) | **a confirmar** | Gemini TTS por tokens |
| ElevenLabs | Multilíngue (vozes pt-BR nativas **a confirmar**) | US$ 40 por 1M (Flash v2.5); US$ 80 (v2 e v3) | **a confirmar** | Bom candidato num teste de ouvido |
| OpenAI `tts-1` e `gpt-4o-mini-tts` | **a confirmar** | US$ 15 por 1M caracteres; US$ 12 por 1M tokens de áudio | EUA | Desligam em 06/01/2027 |
| Speechmatics / Mistral Voxtral TTS 3 | **a confirmar** | US$ 11 / US$ 13 por 1M | UE, EUA ou Austrália / **a confirmar** | Idiomas a checar |
| Amazon Polly (São Paulo) | **a confirmar** | US$ 4 por 1M (Standard) | Brasil | Neural na região **a confirmar** |
| Deepgram Aura-2 | Não | US$ 30 por 1M | | Fora |
| `speechSynthesis` do navegador | Depende do aparelho | Grátis | Aparelho ou sistema | Bom para um botão "Ouvir" opcional |

### 3.4 Onde a Mira flutua

| Padrão | Quem faz | Bom para | Cuidado |
|---|---|---|---|
| Bolha no canto que abre uma janela | Intercom | Suporte em sites | Cobre conteúdo; no celular briga com a barra de abas |
| Painel ao lado da página (computador) | Shopify Sidekick, Jobber, Xero, ClickUp, Asana, HoneyBook | Trabalhar com a página à vista e usar o contexto dela | Não modal; largura de uns 360 a 420 px |
| Folha ou tela cheia (celular) | monday.com, Jobber AI, Otter, Fabric, app do Shopify | Telas pequenas | Modal; teclado; voltar à tela de origem |
| Orbe de voz | Meta AI no WhatsApp | Conversa falada | Animação contínua e movimento reduzido |

## 4. Recomendação para a Mira

### Agora (próximas 2 a 4 semanas)

1. **Esteira STT, Claude e TTS opcional.** O Claude não ouve; a voz vira texto antes. O texto entra no `owner_chat` como se tivesse sido digitado, com uma marca "por voz". *Por quê:* é o único caminho com o Claude como cérebro, e não muda nada no `ai_router`.
2. **Captar com `MediaRecorder` e transcrever no servidor**, nunca com a Web Speech API. Gravar em WebM/Opus quando der e em MP4/AAC no Safari antigo, até 60 s, e enviar o arquivo ao backend. *Por quê:* é o único caminho igual no Chrome, no Android, no Safari e na Mira instalada no iPhone, e a Mira controla contrato, privacidade e custo.
3. **Transcrição: Deepgram Nova-3, pré-gravado**, com `language=pt-BR`, formatação inteligente, até 50 palavras da empresa vindas do Cérebro (nome, serviços, produtos) e `mip_opt_out=true`, atrás de uma interface `SpeechToText` que troca de fornecedor por variável de ambiente. *Por quê:* pt-BR explícito e melhorado em 2026; aceita os três formatos que importam (WebM, MP4/AAC e OGG/Opus do WhatsApp) sem conversão; é dos mais baratos; o crédito de US$ 200 cobre o começo; tem tempo real no mesmo fornecedor; e o áudio fica só pelo tempo de processar.
   - **Antes de abrir para clientes**, o teste de 1 dia da Fase 0 com 60 áudios reais contra OpenAI `gpt-transcribe` e Azure Brazil South (e o Whisper turbo da Groq como referência barata). Decide quem erra menos **valores, datas e nomes**; depois, o tempo de resposta; em empate, Azure se a Mira for hospedar no Brasil, senão o mais barato.
   - *Por que não a Azure já:* ela é a única que processa no Brasil, mas o backend da Mira está no Render (sem região no Brasil) e o Claude também roda fora; a vantagem de residência só vale por inteiro se a Mira mudar de hospedagem. Ela também não lista M4A, o formato do Safari antigo. Fica como plano B forte e como a escolha natural para a voz de resposta.
4. **Microfone na caixa de mensagem** (Início, Chat e, na Fase 2, o painel flutuante):
   - **Tocar** abre a barra de gravação: "Cancelar", cronômetro com o nível da voz e "Enviar". É o modo padrão e acessível.
   - **Segurar** grava enquanto o dedo está no botão, como no WhatsApp: soltar envia, arrastar para fora cancela, com "Cancelar" e "Enviar" na tela como alternativa sem arrasto (WCAG 2.5.2 e 2.5.7).
   - **Envio direto**, como um áudio de WhatsApp: a mensagem aparece com o texto transcrito e a marca "por voz", e a Mira confirma o que entendeu nas propostas ("Entendi: lembrar de pagar o freelancer João no dia 10. Posso criar?"). As ações importantes já pedem aprovação. Nas preferências, uma opção "Revisar o texto antes de enviar" (decisão do Luiz, seção 8).
5. **Privacidade desde o primeiro dia:** não guardar áudio (nem em disco, nem no banco, nem no log); a primeira vez explica numa frase antes do pedido do navegador ("Eu transformo o que você fala em texto e não guardo o áudio"); seção "Voz" na tela de Privacidade, só com o que o código faz; sem identificação por voz; sem treino.
6. **Destravar o microfone com segurança:** `microphone=(self)` no `Permissions-Policy`, `media-src 'self' blob:` na CSP, limite de tamanho e de duração, limite por conta e minutos por plano.
7. **A Mira flutuante** logo depois do microfone (Fase 2): orbe, painel e contexto da tela, reaproveitando o chat que já existe.

### Depois (3 a 12 meses)

- **Áudios de clientes no WhatsApp**, assim que o WhatsApp real estiver ligado (doc 04): transcrever o OGG/Opus com o mesmo STT e responder em texto. No Brasil, cliente manda muito áudio; hoje o webhook descarta.
- **Legenda ao vivo** no painel (tempo real, via proxy WebSocket no backend): Deepgram (US$ 0,0077/min) ou Azure (US$ 1/h).
- **"Ouvir" e "A Mira fala comigo"**: Azure Neural pt-BR em Brazil South como base, num teste de ouvido contra ElevenLabs Flash v2.5 e Google; `speechSynthesis` do navegador como opção grátis.
- **Modo conversa de mãos livres** (cozinha, oficina, carro), com detecção de fim de fala. Como referência, a AssemblyAI usa 400 ms de silêncio mínimo e 1.280 ms de máximo para encerrar a vez (via resumo de busca).
- **Se a Mira passar a hospedar no Brasil**, mover STT e TTS para a mesma região (Azure Brazil South ou AWS São Paulo).
- **Volume muito alto:** avaliar o Whisper large-v3-turbo (MIT) numa GPU própria.
- **App nas lojas (Capacitor):** microfone e reconhecimento nativos, sem as limitações do PWA no iPhone (**a confirmar** na hora).

### O que não fazer agora

- Web Speech API como base.
- Trocar o cérebro por um modelo "fala para fala".
- "Ei, Mira" sempre ouvindo: bateria, privacidade e limitações do iPhone.
- Guardar áudio "para melhorar", identificar pessoas pela voz ou clonar a voz do dono.
- Orbe arrastável (exigiria alternativa sem arrasto) e animação contínua em repouso.
- Começar o TTS pela OpenAI: os dois modelos de fala desligam em 06/01/2027.

## 5. Como implementar na Mira

### Fase 0: preparo e teste de qualidade (1 a 2 dias, esforço S)

1. Juntar 60 áudios curtos, com autorização de quem gravou: 20 comandos com dinheiro e datas ("cobra o Pedro 350 reais dia 10"), 20 lembretes e rotinas ("me lembra de pagar o freelancer sexta"), 20 perguntas livres; 3 ambientes (silêncio, rua ou carro, cozinha ou loja); 5 ou mais vozes de regiões diferentes. Para cada um, o texto esperado.
2. Script de teste em `scripts/voice_bakeoff.py` (fora do app) que envia cada áudio aos candidatos e mede: WER, **erro crítico** (valor, data, nome ou telefone errado) e tempo de resposta p50 e p95, a partir do mesmo servidor onde a Mira roda.
3. Gravar os resultados na pesquisa e escolher o fornecedor pela regra do item 3 da seção 4.

### Fase 1: microfone na caixa de mensagem (cerca de 1 semana, esforço M)

**Backend**

- `app/core/security_headers.py`: `"Permissions-Policy": "camera=(), microphone=(self), geolocation=()"`.
- `app/core/web_build.py`: acrescentar `"media-src 'self' blob:"` na CSP.
- `app/core/config.py` e `.env.example`: `VOICE_ENABLED`, `STT_PROVIDER` (`deepgram`, `openai`, `azure` ou `demo`), `DEEPGRAM_API_KEY`, `VOICE_MAX_SECONDS=60`, `VOICE_MAX_BYTES=3000000` e, para o teste, `OPENAI_API_KEY`, `AZURE_SPEECH_KEY` e `AZURE_SPEECH_ENDPOINT`.
- `app/services/voice/` (novo):
  - `stt.py`: interface `SpeechToText.transcribe(audio, mime, keyterms) -> Transcript(text, duration_seconds, language)`, erros com mensagem amigável em pt-BR e a escolha do fornecedor pela configuração.
  - `deepgram_stt.py`, `openai_stt.py` e `azure_stt.py`: chamadas HTTP com `httpx` (já no projeto), com tempo limite curto e sem novas tentativas pagas.
  - `keyterms.py`: até 50 termos tirados do Cérebro (`brain_facts`): nome da empresa, serviços e produtos. Nomes de clientes só se o Luiz decidir (seção 8).
  - `demo` (sem chave): o botão de microfone fica desligado com a dica "A voz liga quando a transcrição estiver configurada", como o modo demonstração do MIRA_PRODUCT §4.
- `app/api/voice.py` (novo), incluído em `app/main.py`: `POST /api/voice/transcriptions` (contrato abaixo).
- `app/api/limits.py`: `VOICE = "voice"` em `ACCOUNT_LIMITS` (sugestão: 20 por minuto por conta).
- Uso por mês: tabela `voice_usage` e minutos por plano (seção 8), via `app/services/business/plans.py`.
- `app/schemas/business.py`: `TextIn` ganha `via: Literal["text", "voice"] = "text"`; a coluna `via` em `agent_messages` (`app/models/business_brain.py`) mostra a marca "por voz" no chat.

**Frontend**

- `web/src/lib/voice.ts` (novo): escolhe o formato com `isTypeSupported` (WebM/Opus, depois MP4, depois Ogg/Opus), grava até 60 s, mede o nível com `AnalyserNode`, para a trilha do microfone ao terminar (o indicador do sistema apaga), cancela se o app for para segundo plano e traduz `NotAllowedError`, `NotFoundError` e `NotReadableError` em frases da Mira.
- `web/src/components/VoiceButton.tsx` (novo): tocar alterna (`aria-pressed`); segurar grava; "Cancelar" e "Enviar" sempre visíveis; `role="status"` anuncia "Gravando 0:07" e "Entendendo o áudio…"; alvos de 44 px.
- `web/src/components/PromptBox.tsx`: o microfone fica entre o "+" e o enviar; gravando, a caixa vira a barra de gravação (como no Notion).
- `web/src/lib/api.ts`: `transcribe(blob)` com `fetch` e o `Blob` como corpo (o `request` atual é só JSON).
- `web/src/lib/store.tsx`: `sendMessage(text, { via: 'voice' })`.
- `web/src/pages/Privacy.tsx`: seção "Voz" e chave "Usar a voz".

Esboço do formato:

```ts
// web/src/lib/voice.ts (esboço)
const TYPES = ['audio/webm;codecs=opus', 'audio/mp4', 'audio/ogg;codecs=opus']
export const pickAudioType = () =>
  TYPES.find((t) => typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported(t)) ?? ''
```

Textos (na voz da Mira):

- Antes do pedido do navegador: "Posso usar o microfone? Eu transformo o que você fala em texto e não guardo o áudio."
- Permissão negada: "Sem o microfone eu não consigo te ouvir. Dá para liberar nas configurações do navegador, ou é só escrever pra mim."
- Sem fala: "Não ouvi nada. Tenta de novo, mais perto do microfone?"

### Fase 2: a Mira flutuante (1 a 2 semanas, esforço M a L)

**O orbe**

- Componente `web/src/components/MiraOrb.tsx`: círculo de 56 px com o degradê da marca e a íris do logo (`Logo.tsx`), sem copiar o anel da Meta AI.
- Onde fica: no computador, canto inferior direito da área de conteúdo, a 24 px das bordas; no celular, à direita, a 16 px, acima da barra de abas (`bottom: calc(var(--tabbar-h) + env(safe-area-inset-bottom) + 16px)`).
- Some no Início e no Chat (eles já têm a caixa com microfone) e quando há uma folha aberta.
- Estados, todos com texto além da cor:

| Estado | Visual | Com movimento reduzido |
|---|---|---|
| Repouso | Parado, sombra suave (nada contínuo, WCAG 2.2.2) | Igual |
| Ouvindo | Anel que acompanha o volume, cronômetro | Anel fixo e "Gravando 0:07" |
| Entendendo | Brilho que gira devagar, "Entendendo o áudio…" | Só o texto |
| Pensando | Os três pontos e o rótulo do modo ("Pensando a fundo") | Pontos parados |
| Falando (Fase 4) | Barras de onda | Ícone de alto-falante |
| Precisa de você | Ponto discreto quando há proposta esperando | Igual |

- Movimento com a biblioteca `motion` que já está no projeto, de 150 a 350 ms e curva `EASE`. Rive ou Lottie só se faltar expressividade (peso e licença **a confirmar**).
- Acessibilidade: `<button aria-label="Falar com a Mira" aria-expanded aria-controls="mira-painel">`, foco visível (anel azul) e atalho no computador (sugestão: ⌘/Ctrl + K, conflitos **a confirmar**).

**O painel**

- `web/src/components/MiraPanel.tsx` (novo). No computador, um `<aside aria-label="Mira">` não modal, de uns 400 px, ao lado da página (empurra o conteúdo a partir de 1280 px; abaixo disso, flutua por cima). O foco vai para a caixa, Esc fecha e o foco volta ao orbe. Um botão "Abrir no Chat" leva a conversa para `/chat/{id}`.
- No celular, a `Sheet.tsx` em altura cheia: modal, com o resto do app inerte.
- Dentro: a mesma conversa do Chat, extraída de `pages/Chat.tsx` para `components/ChatThread.tsx`, com 2 sugestões fixas por tela (Conexões: "O que falta eu conectar?"; Rotinas: "Me lembre de pagar o freelancer"; Cérebro: "O que você ainda não sabe da empresa?"), a caixa com microfone e a linha "Eu só faço algo depois que você aprovar" (só se for verdade no código, como pede o MIRA_UI_REFERENCES).

**O contexto da tela**

- `web/src/lib/screenContext.tsx` (novo): cada página chama `useMiraScreen({ screen: 'conexoes', entityType: 'connection', entityId: 'whatsapp' })`. Páginas: `Connectors`, `Brain`, `Automations`, `Conversations`, `Create`, `Plans` e `Privacy`.
- O painel mostra um chip "Vendo: Conexões" com "×" para não usar a tela, como o chip do ChatGPT e o "Current file" do Fabric.
- No backend, `TextIn` ganha `context` opcional, validado por lista fechada. A entidade é buscada no servidor dentro da conta (de outra empresa, 404, como hoje), e o contexto entra no bloco variável depois do `CONTEXT_HEADER`, nunca no prompt fixo com cache. É assim que a Mira, numa tela de integração, explica o que falta conectar ou ensinar.

### Fase 3: áudios de clientes no WhatsApp (esforço M, depois do doc 04)

1. `app/api/webhook.py`: aceitar `type == "audio"` em vez de ignorar.
2. `app/services/whatsapp_service.py`: buscar a mídia (`GET /{media-id}`, a URL vale 5 minutos; depois `GET` na URL com o token). A Meta aceita OGG "só com codecs OPUS, mono", até 16 MB; IDs de mídia de webhook expiram em 7 dias.
3. `app/services/media_service.py`: implementar `transcribe_audio` com o mesmo `SpeechToText`.
4. Seguir o caminho de texto que já existe (deduplicação, consentimento, janela de 24 h). Na tela Conversas, a mensagem aparece como "Áudio · transcrito".
5. Não guardar o áudio. Tratar a transcrição como dado do cliente: o mesmo cuidado com instruções escondidas que o texto já recebe.

### Fase 4: legenda ao vivo e a Mira falando (esforço L)

- Tempo real: `WS /api/voice/stream` no backend, repassando ao fornecedor. Se um dia o navegador falar direto com o fornecedor, uma rota `POST /api/voice/token` entrega token curto (a chave nunca vai ao navegador) e a CSP passa a liberar o endereço `wss://` do fornecedor (**a confirmar** o endereço).
- TTS: `POST /api/voice/speech` com `{ text }` devolvendo `audio/mpeg`, com cache por texto; botão "Ouvir" em cada resposta; "A Mira fala comigo" desligado por padrão; tocar só depois de um toque do dono.

### Contrato da API (prefixo `/api`)

| Método e rota | Corpo | Resposta | Regras |
|---|---|---|---|
| `POST /voice/transcriptions` | Bytes do áudio; `Content-Type` `audio/webm`, `audio/mp4`, `audio/ogg`, `audio/wav` ou `audio/mpeg` (com ou sem `;codecs=`) | `{ text, durationSeconds, language }` | Sessão obrigatória; até 3 MB e 60 s; nada guardado além dos segundos usados; log sem o texto |
| `POST /threads` e `POST /threads/{id}/messages` | Como hoje, mais `via?: "text" ou "voice"` e `context?: { screen, entityType?, entityId? }` | Como hoje | `context` validado e resolvido na conta |
| `POST /voice/speech` (Fase 4) | `{ text }` (até 1.000 caracteres) | `audio/mpeg` | Plano e limite a decidir |

Erros, sempre em pt-BR no `detail`: `401` sem sessão; `402` minutos de voz do mês acabaram (se o Luiz decidir por limite); `413` "Esse áudio ficou longo demais. Me manda em partes de até 1 minuto?"; `415` "Não consegui abrir esse áudio. Tenta gravar de novo?"; `422` sem fala; `429` com a mensagem de limite que já existe; `502` "Não consegui entender o áudio agora. Tenta de novo ou escreve pra mim?".

### Dados e configuração

- Tabela `voice_usage`: `account_id`, `period` (`AAAA-MM`), `seconds`, `requests` e `updated_at`, única por conta e mês. Migração Alembic nova depois da `0023_ids_never_reused`. Entra no "Baixar meus dados" e some com "Apagar conta".
- Coluna `via` em `agent_messages` (`text` ou `voice`), opcional, na mesma migração.
- Nenhuma coluna de áudio. Nenhum arquivo em disco.

### Testes

- Backend (`app/tests/test_voice_api.py`): fornecedor falso; caminho feliz; 401, 413, 415, 422, 429 e 502; minutos por plano; nada persistido além de `voice_usage`; termos montados a partir do Cérebro; cabeçalho `microphone=(self)` e `media-src` na CSP.
- Frontend (Vitest): `VoiceButton` com `getUserMedia` e `MediaRecorder` simulados (tocar, segurar, cancelar, negar permissão, limite de 60 s); `PromptBox` envia com `via: 'voice'`; painel abre e fecha com foco correto; movimento reduzido sem animação contínua; rótulos ARIA.

## 6. Custos e riscos

### 6.1 Transcrição por conta, por mês (cenários)

Hipóteses: **A** é o dono mandando 10 áudios por dia de 15 s, 30 dias, ou 75 min/mês. **B** é o WhatsApp num cenário pesado: 1.000 conversas por mês (limite do Pro), 30% com áudio, 2 áudios de 20 s cada, ou 200 min/mês. Dólar a R$ 5,50.

| Fornecedor (modo arquivo) | US$/min | A: dono, 75 min | B: WhatsApp, 200 min |
|---|---|---|---|
| **Deepgram Nova-3 com keyterms** | 0,0056 | R$ 2,31 | R$ 6,16 |
| Deepgram Nova-3 sem keyterms | 0,0043 | R$ 1,77 | R$ 4,73 |
| OpenAI `gpt-transcribe` | 0,0045 | R$ 1,86 | R$ 4,95 |
| Azure fast (Brazil South) | 0,0060 | R$ 2,48 | R$ 6,60 |
| AssemblyAI Universal-2 | 0,0025 | R$ 1,03 | R$ 2,75 |
| AssemblyAI Universal-3.5 Pro | 0,0035 | R$ 1,44 | R$ 3,85 |
| ElevenLabs Scribe v2 | 0,0037 | R$ 1,51 | R$ 4,03 |
| Mistral Voxtral Mini Transcribe 3 | 0,0035 | R$ 1,44 | R$ 3,85 |
| Groq Whisper turbo | 0,00067 | R$ 0,28 | R$ 0,73 |
| AWS Transcribe São Paulo (streaming) | 0,0100 | R$ 4,13 | R$ 11,00 |
| Azure tempo real (para comparar) | 0,0167 | R$ 6,88 | R$ 18,33 |
| Google Chirp 3 sem data logging | 0,0240 | R$ 9,90 | R$ 26,40 |

- Com a recomendação (Deepgram com keyterms), A mais B dá R$ 8,47 por mês, 8,7% do Pro (R$ 97). O uso típico deve ficar bem abaixo do cenário B, mas convém um teto.
- Sugestão de minutos de voz por mês (decisão do Luiz): Grátis 15 min (R$ 0,46 no máximo), Pro 200 min do dono mais 300 min de áudio de clientes (R$ 15,40 no máximo), Studio o dobro. O custo cresce em linha reta com os minutos.
- Créditos grátis aliviam o começo: Deepgram US$ 200; AssemblyAI US$ 50; Speechmatics US$ 100; Azure 5 h por mês no F0; Google 60 min por mês. São por conta da Mira, não por cliente.
- O custo do Claude para o texto transcrito é o mesmo de uma mensagem digitada.

### 6.2 Voz de resposta, se ligada

Hipótese: 300 respostas por mês com 300 caracteres cada, ou 90 mil caracteres por conta.

| Opção | Por mês |
|---|---|
| Azure Neural pt-BR | R$ 7,43 |
| Google Neural2 | R$ 7,92 |
| Google WaveNet | R$ 1,98 |
| Google Chirp 3 HD | R$ 14,85 |
| ElevenLabs Flash v2.5 | R$ 19,80 |
| OpenAI `tts-1` (desliga em 06/01/2027) | R$ 7,43 |
| Speechmatics (pt-BR **a confirmar**) | R$ 5,45 |
| Mistral Voxtral TTS 3 (pt-BR **a confirmar**) | R$ 6,44 |
| Navegador | R$ 0 |

Por isso "A Mira fala comigo" deve começar desligado e, talvez, ficar no Pro e no Studio.

### 6.3 Latência esperada

- Envio: Opus a 32 kbit/s faz 15 s de fala caberem em uns 60 KB (rápido até em 4G fraco). WAV 16 kHz mono ocupa 32 KB por segundo (480 KB em 15 s), por isso WAV só como último recurso.
- Transcrição de arquivo curto: os fornecedores não publicam um número para clipes de 5 a 20 s (a Azure diz "mais rápida que tempo real"; a Groq, "fator de velocidade 216"). Meta nossa, a medir na Fase 0: **até 1,5 s no p50 e 3 s no p95** entre soltar o botão e ver o texto.
- Tempo real (depois): de 150 a 500 ms por palavra, segundo Deepgram, AssemblyAI e ElevenLabs.
- Depois do texto, a resposta do Claude demora o mesmo de hoje; o rótulo "Pensando a fundo" já cobre a espera.
- Distância: o backend no Render (EUA ou Europa) chamando um STT nos EUA é o caminho curto. Chamar a Azure no Brasil a partir dos EUA soma uma ida e volta: medir no teste.

### 6.4 Riscos e como reduzir

| Risco | Como reduzir |
|---|---|
| Erro em valor, data ou nome ("dia cinco" virar "dia 15") | Palavras da empresa no STT; a proposta repete o que entendeu; dinheiro sempre com aprovação; medir "erro crítico" na Fase 0 |
| Ruído de cozinha, rua ou loja | Testar nesses ambientes; limite de 60 s; cancelar fácil; dica curta na barra de gravação |
| iPhone: permissão pedida de novo na Mira instalada; Safari antigo só grava MP4 | Texto acolhedor; escolha de formato no aparelho; Deepgram aceita MP4/AAC; medir quantos donos usam iOS anterior ao 18.4 |
| Microfone bloqueado hoje pelo `Permissions-Policy` e tocar áudio bloqueado pela CSP | Mudança de uma linha cada, com teste automático |
| Fornecedor muda ou desliga modelo (a OpenAI desligou uma família inteira em 2026) | Interface `SpeechToText`, teste de contrato por fornecedor, troca por variável de ambiente |
| Custo fora de controle (abuso, áudio longo) | Limites de tamanho e duração, limite por minuto, minutos por plano, tabela `voice_usage` |
| LGPD: voz como dado sensível (ANPD ainda decidindo), transferência internacional, aviso | Sem retenção, sem biometria, aviso claro, base legal e cláusulas com advogado, termos de cada fornecedor lidos |
| Áudio de clientes no WhatsApp é dado de terceiros | A Mira como operadora do dono; termos com o dono; não guardar; marcar "transcrito" |
| Transcrição inventada em silêncio ou ruído | Descartar gravação curta demais ou sem fala e responder "Não ouvi nada"; checar no teste (**a confirmar** por fornecedor) |
| Gestos sem alternativa ou animação demais | Botões sempre visíveis; movimento reduzido; nada contínuo em repouso |
| Sensação de microfone "ligado" | Grava só com gesto, indicador visível, trilha desligada ao terminar |
| Instrução escondida num áudio de cliente | A transcrição é dado, com a mesma proteção do texto (`CONTEXT_HEADER`) |

## 7. O que o Luiz precisa providenciar

- **Conta Deepgram** (crédito de US$ 200, sem cartão) e a chave `DEEPGRAM_API_KEY`.
- **Para o teste da Fase 0**, opcionais e descartáveis depois: conta na OpenAI Platform (chave só para transcrição) e assinatura Azure com um recurso "Speech" em **Brazil South** (chave e endpoint).
- **60 áudios de teste** com autorização escrita de quem gravou (você, funcionários e 3 a 5 donos parceiros) e o texto esperado de cada um.
- **Advogado:** base legal da voz e da transferência internacional (arts. 7º, V; 11; 33), cláusulas-padrão da ANPD quando couber, seção "Voz" na Política de Privacidade e nos Termos, e o contrato de operador com os donos para os áudios dos clientes do WhatsApp.
- **Termos de cada fornecedor escolhido** (contrato e acordo de tratamento de dados), lidos nos pontos de retenção e treino.
- **As decisões da seção 8.**
- **Depois, para a voz de resposta:** escolher a voz da Mira num teste de ouvido. Uma voz exclusiva é outro projeto, com custo e regras próprias (**a confirmar**).

## 8. Perguntas em aberto

1. Qual fornecedor vence no teste com áudios reais (erro em valores, datas e nomes; tempo de resposta)?
2. O `gpt-transcribe` tem pt-BR de verdade, e os keyterms do Deepgram valem para pt-BR? Confirmar com os fornecedores.
3. A ANPD vai tratar gravação de voz como dado biométrico? A nota técnica da tomada de subsídios de 2025 ainda não saiu.
4. A Mira vai hospedar no Brasil? Se sim, STT e TTS no Brasil ganham peso.
5. **Decisão:** áudio vai direto (como no WhatsApp) ou mostra o texto para revisar antes? Recomendo direto, com a confirmação nas propostas.
6. **Decisão:** voz em todos os planos? Quantos minutos por plano? O áudio de clientes no WhatsApp tem teto próprio?
7. **Decisão:** a Mira responde falando? Em quais planos? Com qual voz?
8. **Decisão:** atalho de teclado no computador (⌘/Ctrl + K?) e lado do orbe (direita por padrão; deixar trocar?).
9. **Decisão:** as palavras da empresa enviadas ao STT podem incluir nomes de clientes? Melhora o acerto, mas envia mais dado pessoal.
10. Provedores brasileiros de voz (STT e TTS) não foram avaliados nesta rodada, porque a cota de busca acabou: pesquisar na próxima.
11. Quantos donos usam iPhone com iOS anterior ao 18.4? Muda a necessidade de converter formato.
12. Chrome: versão e idiomas do reconhecimento no aparelho (`processLocally`). Se ganhar pt-BR, vira uma opção grátis e privada para o futuro.

## 9. Fontes

Todas acessadas em 2026-11-08, salvo indicação.

**Claude (Anthropic)**
- Anthropic, "Files API" (Claude Platform Docs): https://platform.claude.com/docs/en/build-with-claude/files
- Referência local da skill `claude-api` 2.1.317 do Claude Code: `shared/models.md`, `shared/live-sources.md` e `python/claude-api/tool-use.md`.

**OpenAI**
- "Pricing": https://developers.openai.com/api/docs/pricing
- "Deprecations": https://developers.openai.com/api/docs/deprecations
- "Speech to text": https://developers.openai.com/api/docs/guides/speech-to-text
- "GPT-Transcribe" (modelo): https://developers.openai.com/api/docs/models/gpt-transcribe
- "Your data" (controles de dados): https://developers.openai.com/api/docs/guides/your-data

**Deepgram**
- "Pricing": https://deepgram.com/pricing
- Changelog de 13/05/2026 (Nova-3 em português): https://developers.deepgram.com/changelog/2026/5/13
- "Supported audio formats": https://developers.deepgram.com/docs/supported-audio-formats
- "Keyterm prompting": https://developers.deepgram.com/docs/keyterm
- "Measuring STT latency" (via resumo de busca): https://developers.deepgram.com/docs/measuring-streaming-latency
- "Model Improvement Partnership Program": https://developers.deepgram.com/docs/the-deepgram-model-improvement-partnership-program
- "TTS models and languages" (via resumo de busca): https://developers.deepgram.com/docs/tts-models-languages-overview

**AssemblyAI**
- "Pricing": https://www.assemblyai.com/pricing
- "Data controls": https://www.assemblyai.com/docs/data-controls
- "Introducing Universal-Streaming" (blog de 2025, via resumo de busca): https://www.assemblyai.com/blog/introducing-universal-streaming
- "What languages are supported for Streaming" (via resumo de busca): https://support.assemblyai.com/articles/1008413517-language-support-for-real-time-transcription
- "Streaming" (doc, via resumo de busca): https://www.assemblyai.com/docs/streaming

**ElevenLabs**
- "API Pricing": https://elevenlabs.io/pricing/api
- "Scribe v2 Realtime" (blog, via resumo de busca): https://elevenlabs.io/blog/introducing-scribe-v2-realtime

**Google**
- "Speech-to-Text pricing": https://cloud.google.com/speech-to-text/pricing
- "Chirp 3: Transcription": https://cloud.google.com/speech-to-text/v2/docs/chirp_3-model
- "Text-to-Speech pricing": https://cloud.google.com/text-to-speech/pricing
- "Gemini API pricing": https://aistudio.google.com/docs/pricing
- "Audio understanding": https://aistudio.google.com/docs/audio

**Microsoft**
- Azure Retail Prices API (Azure Speech, `brazilsouth`): https://prices.azure.com/api/retail/prices
- "Azure Speech pricing": https://azure.microsoft.com/en-us/pricing/details/speech/
- "Supported regions for Azure Speech" (atualizada em 01/11/2026): https://learn.microsoft.com/en-us/azure/ai-services/speech-service/regions
- "Language and voice support": https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support
- "Fast transcription": https://learn.microsoft.com/en-us/azure/ai-services/speech-service/fast-transcription-create
- "Convert speech to text with the SpeechRecognition API" (Edge, 01/06/2026): https://learn.microsoft.com/en-us/microsoft-edge/web-platform/speech-recognition-api

**AWS**
- Price List, Amazon Transcribe, sa-east-1 (publicada em 11/09/2026): https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/transcribe/current/sa-east-1/index.json
- "Amazon Transcribe pricing": https://aws.amazon.com/transcribe/pricing/
- "Supported languages" (Transcribe): https://docs.aws.amazon.com/transcribe/latest/dg/supported-languages.html
- "AI services opt-out policies" (AWS Organizations): https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_ai-opt-out.html
- Price List, Amazon Polly, sa-east-1 (publicada em 22/10/2026): https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonPolly/current/sa-east-1/index.json

**Outros fornecedores e modelos abertos**
- Speechmatics, "Pricing": https://www.speechmatics.com/pricing
- Mistral, "API pricing": https://docs.mistral.ai/inference/pricing
- Groq, "Speech to Text": https://console.groq.com/docs/speech-to-text
- Hugging Face, "openai/whisper-large-v3-turbo": https://huggingface.co/openai/whisper-large-v3-turbo
- Hugging Face, "tech4humans/Audio-Transcription-Models-Comparison-PT-BR": https://huggingface.co/datasets/tech4humans/Audio-Transcription-Models-Comparison-PT-BR
- arXiv 2510.06961, "Open ASR Leaderboard" (v4 de 30/03/2026, via resumo de busca): https://arxiv.org/abs/2510.06961

**Navegador e padrões**
- MDN, "SpeechRecognition": https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition
- Can I use, "Speech Recognition API": https://caniuse.com/speech-recognition
- WebKit Bugzilla 225298, "Speech recognition service is not available": https://bugs.webkit.org/show_bug.cgi?id=225298
- WebKit Bugzilla 215884, permissões recorrentes no modo standalone (via resumo de busca): https://bugs.webkit.org/show_bug.cgi?id=215884
- Can I use, "MediaRecorder": https://caniuse.com/mediarecorder
- MDN, "MediaRecorder": https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder
- WebKit, "WebKit Features in Safari 18.4" (via resumo de busca): https://webkit.org/blog/16574/webkit-features-in-safari-18-4/
- WebKit, "MediaRecorder API" (2020, via resumo de busca): https://webkit.org/blog/11353/mediarecorder-api/
- WebKit, "WebKit Features for Safari 27.0" (17/09/2026): https://webkit.org/blog/18325/webkit-features-for-safari-27-0/
- MDN, "Permissions-Policy: microphone": https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy/microphone
- MDN, "CSP: media-src": https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/media-src
- MDN, "AnalyserNode": https://developer.mozilla.org/en-US/docs/Web/API/AnalyserNode
- W3C, "Understanding SC 2.5.7 Dragging Movements": https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html
- W3C, "Understanding SC 2.5.2 Pointer Cancellation": https://www.w3.org/WAI/WCAG22/Understanding/pointer-cancellation.html
- W3C, "Understanding SC 2.2.2 Pause, Stop, Hide": https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html
- W3C, "Understanding SC 2.3.3 Animation from Interactions": https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html
- W3C WAI-ARIA APG, "Dialog (Modal) Pattern": https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/

**WhatsApp**
- Meta, "WhatsApp Cloud API: Media": https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media
- Android Central, "Sending voice messages on WhatsApp just got a lot better" (guia de terceiros, via resumo de busca): https://www.androidcentral.com/whatsapp-voice-messages-preview

**Assistentes e interface**
- Shopify Help Center, "Getting started with Sidekick": https://help.shopify.com/en/manual/shopify-admin/productivity-tools/sidekick/features
- Shopify Changelog, "Voice mode is now available in Sidekick" (05/09/2025): https://changelog.shopify.com/posts/voice-mode-is-now-available-in-sidekick
- Intercom Developers, "Customizing the Messenger": https://developers.intercom.com/installing-intercom/web/customization
- mdui, "Buttons: Floating Action Button" (espelho das diretrizes de Material Design, fonte secundária, via resumo de busca): https://www.mdui.org/en/design/1/components/buttons-floating-action-button.html
- Zuora Occam Design System, "Floating Action Button" (fonte secundária, via resumo de busca): https://occam.zuora.com/components-floating-action-button
- Mobbin, telas listadas na seção 2.8 (links diretos lá).

**LGPD e ANPD**
- Lei nº 13.709/2018 (LGPD): https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm
- Lefosse, "Transferência internacional de dados: prazo para adoção das cláusulas-padrão da ANPD se encerra em 23 de agosto" (via resumo de busca): https://lefosse.com/noticias/transferencia-internacional-de-dados-prazo-para-adocao-das-clausulas-padrao-da-anpd-se-encerra-em-23-de-agosto/
- Mattos Filho, "Deadline for implementing Brazilian DPA's standard contractual clauses ends August 23, 2025" (via resumo de busca): https://www.mattosfilho.com.br/en/unico/dpas-contractual-clauses/
- Mayer Brown, "End of grace period: implementation of Brazil's standard contractual clauses" (29/08/2025, via resumo de busca): https://www.mayerbrown.com/pt/insights/publications/2025/08/end-of-grace-period-implementation-of-brazils-standard-contractual-clauses-in-international-transfers-of-personal-data
- ANPD, "ANPD abre Tomada de Subsídios sobre Tratamento de Dados Biométricos" (via resumo de busca): https://www.gov.br/anpd/pt-br/assuntos/noticias/anpd-abre-tomada-de-subsidios-sobre-tratamento-de-dados-biometricos
- ANPD, "Webinário: ANPD reforça a necessidade de regulamentação robusta de dados biométricos" (via resumo de busca): https://www.gov.br/anpd/pt-br/assuntos/noticias/webinario-anpd-reforca-a-necessidade-de-regulamentacao-robusta-de-dados-biometricos
- ANPD, "Radar Tecnológico nº 2: Biometria e reconhecimento facial" (via resumo de busca): https://www.gov.br/anpd/pt-br/centrais-de-conteudo/documentos-tecnicos-orientativos/radar-tecnologico-biometria-anpd-1.pdf

**Hospedagem e câmbio**
- Render, "Regions": https://render.com/docs/regions
- Banco Central do Brasil, PTAX (API Olinda), venda de 06/11/2026 = R$ 5,5013: https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/

**Arquivos do repositório citados**
- `docs/MIRA_PRODUCT.md`, `docs/MIRA_UI_REFERENCES.md`, `docs/VOICE_CALLS_ROADMAP.md`, `docs/RENDER_STAGING.md`, `docs/research/04-whatsapp-business.md`
- `app/core/security_headers.py`, `app/core/web_build.py`, `app/core/config.py`, `app/core/rate_limit.py`, `app/api/limits.py`, `app/api/webhook.py`, `app/services/media_service.py`, `app/services/whatsapp_service.py`, `app/services/business/ai_router.py`, `app/services/business/plans.py`, `app/schemas/business.py`, `app/models/business_brain.py`
- `web/src/components/PromptBox.tsx`, `web/src/components/AppLayout.tsx`, `web/src/components/Sheet.tsx`, `web/src/components/Aurora.tsx`, `web/src/components/AgentStatus.tsx`, `web/src/lib/motion.ts`, `web/src/lib/api.ts`, `web/src/pages/Chat.tsx`, `web/vite.config.ts`, `requirements.txt`
