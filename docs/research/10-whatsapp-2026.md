# 10 · Como a Luvela liga o WhatsApp de cada cliente (novembro de 2026)

> Pesquisa de 13/11/2026. Parte do que já está em `docs/research/04-whatsapp-business.md` (08/11), em
> `docs/INTEGRACOES_PLANO.md` (12/11) e em `docs/PRECOS_ESTUDO.md` (13/11), e não repete o que lá está certo: confere de
> novo nas páginas da Meta o que pesa para a decisão e acrescenta o que faltava (quem pode pagar a Meta pelos clientes,
> o Meta Business Agent, os intermediários de novo, as contas para 100, 400 e 1.500 clientes, a lista de passos e a
> arquitetura no nosso código). Nada foi alterado no código, nenhuma conta foi criada e nenhuma API foi chamada com
> credencial.
>
> **Como ler as marcas:** **[publicado]** é o que a página do fornecedor ou da lei diz, com link e data de leitura;
> **[medido]** é o que eu li no código deste repositório; **[premissa]** é suposição minha, para fazer conta;
> **nao confirmado** é o que não consegui conferir hoje numa fonte primária.
> Câmbio usado nas contas: **US$ 1 = R$ 5,49** (o mesmo de `PRECOS_ESTUDO.md`) e **€ 1 = R$ 6,31** (premissa: 1,15 ×
> 5,49, não conferido).

> **Nota de 13/11/2026 (tarde): decisão do Luiz, "Meta inclusa".** Depois desta pesquisa, o Luiz decidiu que a conta é
> uma só, da Luvela: a Luvela paga a Meta pelos clientes e o dono vê no preço a linha "Mensagens para clientes". Isso
> substitui a recomendação de produção da seção 7 ("Tech Provider direto, cada empresa paga a Meta com cartão no Billing
> Hub") e os itens 3 e 4 do resumo abaixo. O caminho de teste (Cloud API direto, número de teste da Meta) **não muda**.
> Em produção, a Luvela continua Tech Provider, mas numa **Multi-Partner Solution**, em que a linha de crédito do
> parceiro paga a Meta: **Gupshup** no lançamento, se uma conversa de vendas confirmar 4 pontos por escrito, e **Bird**
> de reserva. No Instagram a Meta não cobra por mensagem, e ele liga direto, sem parceiro. Os fatos sobre os parceiros
> (preços, carteiras, coexistência, limites) e o que ficou **nao confirmado** estão em
> `docs/research/14-meta-inclusa-parceiros.md`, lida em 13/11/2026; as consequências para a arquitetura, a ordem de
> construção e os riscos estão em `docs/LUVELA_PLANO_MESTRE.md` (seções 2.1, 2.2, 3.5, 4 e 6.1). O resto desta pesquisa
> continua valendo, inclusive as regras e os preços da Meta da seção 4; a tabela de intermediários da seção 1.3 foi
> completada pela pesquisa 14 (a Gupshup tem Multi-Partner Solution e linha de crédito documentadas).

---

## Resumo para o Luiz

1. Dá para começar hoje, sem CNPJ: com uma conta de desenvolvedor na Meta, a Luvela atende o seu celular num número
   de teste. Clientes reais só depois do CNPJ e de duas aprovações da Meta.
2. O "botão NuPay" do WhatsApp existe: o dono toca em "Conectar", entra na janela da Meta e aprova. Ele continua
   usando o WhatsApp Business no celular, no mesmo número.
3. Vamos falar com a Meta direto. Intermediários (Twilio, Bird, Gupshup, 360dialog) somam de R$ 6 a R$ 450 por mês.
4. Cada empresa paga a Meta com cartão na conta dela. Pagar por todos numa conta só é coisa de parceiro grande da Meta.
5. Conta da Meta por mês: 100 clientes atendidos, uns R$ 3,50; 400, uns R$ 49; 1.500, uns R$ 280 (1.000 respostas
   grátis por mês em cada número).
6. O robô da própria Meta custa uns R$ 0,25 por resposta e não atende clínicas; a Luvela custa uns R$ 0,01.
7. Conversas do WhatsApp não podem ensinar a Luvela de outras empresas. Cada empresa aprende com o próprio WhatsApp.

---

## 1. Os caminhos de entrada

### 1.1 Cloud API da Meta, direto (a Luvela como Tech Provider)

**Quem é quem** [publicado, Meta, *Solution providers overview*, lido em 13/11/2026,
https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/overview.md]:

| Tipo | O que é | Linha de crédito com a Meta | Quem paga a Meta |
|---|---|---|---|
| **Tech Provider** | Empresa de software que liga os clientes ao WhatsApp pelo próprio app da Meta | Não ("They do not have credit lines") | O cliente: "clients onboarded by Tech Providers must provide their own payment method after onboarding is complete" |
| **Tech Partner** | Tech Provider que é, ou pode virar, Meta Business Partner | Não | O cliente |
| **Solution Partner** | Meta Business Partner com serviço completo, inclusive cobrança | Sim, estende aos clientes | O parceiro, que recebe uma fatura agregada e cobra os clientes |
| **Multi-Partner Solution** | Um Tech Provider e um Solution Partner juntos sobre os mesmos clientes | Os clientes usam a linha do Solution Partner | O Solution Partner |

**Quem é dono da conta do WhatsApp:** o cliente. "Business customers onboarded via Embedded Signup own all of their
WhatsApp assets", com acesso total ao WhatsApp Manager, que o parceiro não pode restringir [publicado, Meta, *Embedded
Signup overview*, 13/11/2026,
https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/overview.md]. A Luvela recebe
só a permissão de operar a conta.

**Novidade de 2026 no modelo de contas** [publicado, mesma página]: a antiga WABA está sendo dividida, em beta, em uma
"WhatsApp account" (WAAC: números e identidade) e uma "Messaging account" (modelos, cobrança e webhooks). Os `waba_id`
existentes continuam valendo e passam a ser IDs de Messaging account. Para nós, nada muda na troca do código, mas o
nome dos campos do banco deve seguir a Messaging account.

**Como a conta chega a quem** [publicado]:

- **Tech Provider:** a Meta fatura cada empresa. Desde 01/07/2026, quem tem "Sold-To" Brasil pode ter Messaging
  account em reais, faturada pelo **Facebook Brasil**; todas as contas desses clientes precisam migrar para BRL até
  **30/06/2027**, ou a Meta para de entregar a partir de 01/07/2027 [Meta, *Pricing*, 13/11/2026,
  https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing.md].
- **Sem forma de pagamento**, a Meta entrega as mensagens de serviço só dentro das 1.000 grátis do mês; passou disso,
  para de entregar [mesma página].
- **Formas de pagamento aceitas na Messaging account em BRL** (cartão, Pix, boleto): **nao confirmado**. A página de
  mensagens sem modelo cita, para a conta do Meta Business Agent, linha de crédito para elegíveis desde 01/08/2026 e
  cartão Visa ou Mastercard (crédito ou débito) desde 08/09/2026.

**A plataforma pode pagar a Meta pelos clientes?** Só de três jeitos, nenhum ao nosso alcance hoje:

1. **Ser Solution Partner** e compartilhar a própria linha de crédito. Quem compartilha vira o "Bill To Party" e
   responde por todo o gasto: "You are liable for and will pay Meta for all WhatsApp Business Platform spend made by
   these businesses" [publicado, Meta, *Share and revoke credit lines*, 13/11/2026,
   https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/share-and-revoke-credit-lines.md].
   Exige ser Meta Business Partner aprovado, token de usuário do sistema com papel Admin ou Financial Editor e a API de
   crédito. A mesma página lista como moedas AUD, EUR, GBP, IDR, INR e USD, **sem BRL**; como fica o cliente brasileiro
   que precisa estar em BRL até 06/2027: **nao confirmado**.
2. **Multi-Partner Solution** com um Solution Partner: a Luvela continua Tech Provider, hospeda o próprio Embedded
   Signup com o `solutionID` e os clientes "share the credit line of the Solution Partner associated with the
   solution" [publicado, Meta, *Multi-Partner Solutions*, 13/11/2026,
   https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/multi-partner-solutions.md].
   Uma fatura só para nós, mas paga ao parceiro, com a taxa dele.
3. **On-behalf-of (OBO):** modelo antigo, em descontinuação (página *OBO model deprecation* listada no índice da Meta;
   datas **nao confirmado**). Não é caminho.

**Leitura dos Termos** [publicado, *Termos da Meta para a Plataforma WhatsApp Business*, atualizados em 23/09/2026,
lidos em 13/11/2026, https://www.facebook.com/legal/Meta-Terms-for-WhatsApp-Business-Platform]: seção 3.1 "Você concorda
em pagar à Meta", e a seção 2.3 diz que a empresa responde por tudo o que acontece nas contas dela. Nada nos Termos
autoriza um Tech Provider a pagar pelo cliente.

**Requisitos para virar Tech Provider** [publicado, Meta, *Get started for Tech Providers*, 13/11/2026,
https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers.md]:
app da Meta com o caso de uso WhatsApp e portfólio empresarial; **verificação da empresa** ("Your business must be
verified before you can start the app review process"); **App Review** com acesso avançado a
`whatsapp_business_messaging` e `whatsapp_business_management` e dois vídeos (uma mensagem criada no nosso app chegando
no WhatsApp; nosso app criando um modelo). O vídeo pode ser gravado com o número de teste.

**Limite de clientes novos** [publicado, *Embedded Signup overview*]: **10 por 7 dias móveis**; sobe sozinho para
**200** com verificação da empresa, App Review e Access Verification; acima disso, programa de parceiros. Conta só
cliente novo na plataforma.

### 1.2 Embedded Signup: o "botão NuPay" do WhatsApp

O que o dono vê [publicado, *Embedded Signup overview* e *implementation*, 13/11/2026]:

1. Toca em "Conectar WhatsApp" na Luvela. Abre uma janela da Meta.
2. Entra com Facebook ou credenciais do Meta Business, aceita os termos, dá acesso ao nosso app.
3. Escolhe ou cria o portfólio empresarial e a conta do WhatsApp.
4. Informa e verifica o número (o dele ou um novo) e o nome de exibição.
5. Ao terminar, a janela manda para a página o evento `WA_EMBEDDED_SIGNUP` (`FINISH` para número novo,
   `FINISH_WHATSAPP_BUSINESS_APP_ONBOARDING` para número do app, `CANCEL` com o passo onde ele desistiu, além de
   `FINISH_ONLY_WABA`, `FINISH_GRANT_ONLY_API_ACCESS` e `ERROR`) e um código que **vale 30 segundos**: "The exchangeable
   token code has a time-to-live of 30 seconds". O servidor troca o código pelo token da empresa na hora.

Versões: **v2 e v3 desligadas em 15/10/2026**; usar a **v4** [publicado]. A página de coexistência fala de uma **v5**,
em que a entrada pelo app vem ligada por padrão; a página de implementação não cita v5. Data e situação da v5: **nao
confirmado**. Testar o fluxo antes da verificação: "Anyone who you have added as an admin or developer on your app...
can also begin testing the flow, using their own Meta credentials" [publicado, *implementation*].

### 1.3 Intermediários (BSPs) que atendem o Brasil

Conferidos em 13/11/2026. Todos somam a tarifa da Meta ao que cobram.

| Provedor | Taxa dele | Mínimo ou mensalidade | Uma fatura para todos os nossos clientes? | Observação |
|---|---|---|---|---|
| **Bird** | US$ 0,005 por mensagem **enviada**, em toda categoria; recebida é grátis [publicado, https://bird.com/pricing/whatsapp/br, lida pela ferramenta pública de preços da Bird] | Sem plano: envio pela API limitado a **10 por minuto**. Startup US$ 15, Growth US$ 100, Scale US$ 500 ou US$ 2.500 por mês, que viram saldo; Scale dá 10% ou 20% de desconto na taxa da Bird | **Sim.** "Bird's credit line pays Meta for the messages you send through Bird" e o cliente não cadastra pagamento na Meta [publicado, https://bird.com/docs/knowledge-base/whatsapp/october-2026-pricing-changes] | **Mudou desde 08/11:** já existe API para ligar um número que o **nosso** Embedded Signup trouxe por uma Multi-Partner Solution (`POST /v1/organization/workspaces/{id}/whatsapp/numbers`), com opção de guardar as mensagens no Brasil (`data_localization_region: BR`) [publicado, https://bird.com/docs/api/reference/create-organization-workspace-whatsapp-number]. Tem coexistência |
| **Twilio** | US$ 0,005 por mensagem, **enviada ou recebida** ("inbound or outbound"), "Pricing current as of September 2026" [publicado, https://www.twilio.com/en-us/whatsapp/pricing] | Nenhum publicado | **Sim:** "Meta bills Twilio"; o ISV paga Twilio [publicado, https://www.twilio.com/docs/whatsapp/isv/tech-provider-program/faq]. Se tudo vem numa fatura só: **nao confirmado** | Programa de Tech Provider grátis; 200 clientes novos por 7 dias depois das verificações. Coexistência: **nao confirmado** |
| **360dialog** | **Sem acréscimo** sobre a Meta ("zero message markup") [publicado, https://360dialog.com/pricing, página de 11/11/2026] | Por número: €49, €99 ou €500 por mês. Plataforma de parceiro: Starter €250/mês (5 canais incluídos, €49 por canal), Growth €500 (10, €25), Premium €1.000 (20, €15). Mês a mês | Provável (saldo e "negative balance threshold" sujeito a análise de crédito). Detalhe de quem paga a Meta: **nao confirmado** | Custo fixo por número maior que o nosso plano |
| **Gupshup** | US$ 0,001 por mensagem: modelos enviados e mensagens de sessão **enviadas e recebidas**, "Charged on sent event from Meta" [publicado, https://www.gupshup.ai/channels/self-serve/whatsapp/pricing] | Nenhum publicado | A Meta é "billed at actuals"; se por carteira Gupshup: **nao confirmado** | Condições do programa ISV: **nao confirmado** |
| Zenvia, Blip | Sob consulta | Sob consulta | **nao confirmado** | Feitas para a empresa final; concorrem com a Luvela |

O que um intermediário acrescenta de verdade: **uma conta só** (ele paga a Meta e nos cobra), suporte, painel, às vezes
verificação da empresa do cliente mais rápida (só Solution Partners **Select ou Premier** podem verificar pelo cliente,
"in minutes instead of days", até três tentativas [publicado, Meta, *Partner-led business verification*,
https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/partner-led-business-verification.md]).
O que ele tira: margem, por mensagem, para sempre (ver as contas na seção 4).

### 1.4 Gateways não oficiais (QR do WhatsApp Web, bibliotecas)

Não são opção. Os Termos de Serviço do WhatsApp proíbem acessar o serviço por "meios automatizados" não autorizados e o
"bulk messaging, auto-messaging"; a consequência é suspender ou banir a conta, e o número banido seria o do **cliente**
[publicado, https://www.whatsapp.com/legal/terms-of-service, conferido em 12/11 no `INTEGRACOES_PLANO.md`; não reaberto
hoje]. Além disso, a Luvela promete nunca dizer que fez o que não fez: num canal que pode cair sem aviso, isso não se
sustenta.

---

## 2. O que precisa existir antes de funcionar

| Item | Regra | Fonte (lida em 13/11/2026, salvo indicação) |
|---|---|---|
| **Verificação da empresa** | Obrigatória para a Luvela virar Tech Provider. Para o cliente, dá limite maior, mais números e a conta oficial. Documentos aceitos no Brasil: Cartão CNPJ, Contrato Social, CCMEI para MEI, extrato bancário ou conta de consumo, com o nome igual ao do portfólio (fontes de terceiros; a página oficial da Meta só abriu o título). Pessoa física sem CNPJ: **nao confirmado**, tudo indica que não | Meta, *Tech Providers*; Wati, https://support.wati.io/pt-BR/articles/11463208-verificacao-de-negocios-da-meta-documentos-exigidos-por-pais; Nuvemshop, https://atendimento.nuvemshop.com.br/configure-seu-assistente/como-verificar-o-meu-negocio-na-meta-para-usar-o-nuvem-chat |
| **App Review** | Acesso avançado às duas permissões do WhatsApp, 2 vídeos, ícone, política de privacidade e categoria do app. Sem acesso avançado, chamadas em contas de outros dão erro 200 | Meta, *Get started for Tech Providers* |
| **Nome de exibição** | Revisado pelas diretrizes da Meta; 10 trocas por 30 dias; depois de aprovado, 14 dias para registrar de novo o número; o webhook `phone_number_name_update` avisa. Prazo de revisão e o que vale antes da aprovação: **nao confirmado** | https://developers.facebook.com/documentation/business-messaging/whatsapp/display-names.md |
| **Modelos de mensagem** | Três categorias: marketing, utilidade (sem promoção, específica do usuário) e autenticação. Modelo misturado vira marketing; a Meta recategoriza e avisa por `template_category_update` | Doc 04 (08/11); índice da Meta |
| **Opt-in** | Dizer com clareza que a pessoa aceita receber mensagens **daquela empresa**, com o nome dela; pode ser por site, SMS, telefone, papel; boa prática é um opt-in por categoria e instrução clara para sair | https://developers.facebook.com/documentation/business-messaging/whatsapp/getting-opt-in.md (texto de nov/2024) |
| **Limites de envio** | Pessoas diferentes alcançadas **fora da janela** em 24 h, **por portfólio**: 250, depois 2.000, 10.000, 100.000 e ilimitado. Para 2.000: verificar a empresa ou entregar 2.000 mensagens fora da janela em 30 dias com qualidade; depois, sobe um degrau em até 6 h se usou metade do limite nos últimos 7 dias | https://developers.facebook.com/documentation/business-messaging/whatsapp/messaging-limits.md |
| **Qualidade** | Exigida para subir de limite. Escala da nota não está nessa página; "qualidade baixa não reduz mais o limite" (doc 04): **nao confirmado** hoje | Mesma página |
| **Janela de 24 h** | "opens and resets with each user message"; dentro dela vale texto livre, que só pode **responder**, nunca iniciar. Fora dela, só modelo aprovado | https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/non-template-messages.md |
| **Entradas grátis** | Cliente que chega por anúncio de clique para o WhatsApp (só no app Android ou iOS): a resposta dentro da janela abre uma janela grátis de **até 7 dias** para marketing, utilidade, autenticação e serviço. Não cobre o Meta Business Agent. A janela vale para o par empresa e cliente em todas as contas do mesmo número. Botão da Página do Facebook como entrada grátis: **nao confirmado** (a doc atual só cita anúncios) | https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing.md |
| **Vazão** | 80 mensagens por segundo por número (até 1.000 com upgrade automático); **20 por segundo fixo na coexistência**; erro `130429` ao passar | https://developers.facebook.com/documentation/business-messaging/whatsapp/throughput.md |

### 2.1 Coexistência: o dono continua com o app no celular

[publicado, Meta, *Onboard Business app users*, 13/11/2026,
https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users.md]

- **Ele mantém o app** e continua conversando um a um; as mensagens ficam sincronizadas entre o app e a API. Exige app
  **2.24.17 ou mais novo**. Os aparelhos ligados (companheiros) são desligados na conexão e até quatro podem ser
  ligados de novo, menos WhatsApp para Windows e WearOS.
- **O que sincroniza:** todos os contatos com WhatsApp; o histórico dos **últimos 6 meses**, sem grupos; mídia só dos
  últimos 14 dias. Temos **24 horas** para pedir a sincronização, senão o dono precisa desconectar e refazer.
- **O que deixa de funcionar:** mensagens temporárias, visualização única, localização em tempo real; listas de
  transmissão ficam só leitura. Chamadas, catálogo e perfil seguem no app, mas não pela API.
- **Custo:** o que o dono manda **pelo app continua grátis**; só o que sai pela API segue a tabela. A janela de 24 h
  conta só para a API.
- **Webhooks:** `smb_message_echoes` (o que o dono mandou pelo app, que temos de mostrar na conversa), `history`,
  `smb_app_state_sync` (contatos) e `account_update` (inclusive `PARTNER_REMOVED`).
- **Desconexão:** celular principal parado uns **14 dias** (`PRIMARY_INACTIVITY`), aparelho companheiro uns 30 dias, ou
  o dono em *Configurações > Conta > Plataforma Business*.
- **No Embedded Signup:** `extras.featureType = "whatsapp_business_app_onboarding"`; não registrar o número de novo.
- **Brasil:** a página não lista países. **nao confirmado** até o primeiro número real.

---

## 3. A regra sobre assistentes de IA no WhatsApp

**O que os Termos dizem** [publicado, Termos de 23/09/2026, seção 4.7, lidos em 13/11/2026]:

- Provedores de IA (inclusive LLMs e assistentes de uso geral) **não podem** usar a plataforma quando a IA é a
  "funcionalidade principal (em vez de incidental ou auxiliar)", e quem decide é a Meta, a critério dela.
  **Correção de 13/11/2026 (revisão cética):** a mesma seção 4.7 abre uma exceção por país ("desde que, no entanto,
  essas tecnologias possam ser disponibilizadas para empresas em determinados países") e aponta para a página *AI
  Providers*, que lista o **Brasil (+55) desde 11/03/2026**: ali, provedores de IA podem usar a plataforma, mas cada
  mensagem de serviço entregue é cobrada por uma tabela própria (valor **nao confirmado**; a página não dá o número; se
  a franquia de 1.000 grátis vale para eles também é **nao confirmado**). Ou seja, no Brasil a regra não é "proibido",
  é "permitido, com cobrança especial" [publicado, Meta, Termos §4.7 e
  https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/ai-providers.md, lidos em
  13/11/2026].
- Uma empresa pode, sim, ter um provedor de IA como seu Provedor de Soluções.
- **Dados:** é proibido deixar que os dados da plataforma, "incluindo quaisquer formas ou dados anônimos, agregados ou
  derivados", sejam usados "para criar, desenvolver, treinar ou melhorar quaisquer sistemas, modelos ou tecnologias" de
  IA. Exceção: ajustar um modelo "que seja para seu uso exclusivo", sem usar os dados em "quaisquer outros Modelos de
  IA". A seção 4.1 proíbe compartilhar esses dados com terceiros, salvo o Provedor de Soluções.

**Onde a Luvela se encaixa.** A página de preços sem modelo diz que mensagens de serviço "can be powered by a person...
or by a 3rd-party AI solution" [publicado, *Non-template messages*, 13/11/2026]. A Luvela responde **em nome de uma
empresa, sobre aquela empresa**: a IA é auxiliar do atendimento, não o produto que o consumidor vem buscar. É o caso
permitido. A tarifa especial de "AI Providers" no Brasil (desde 11/03/2026, tabela atualizada em 15/10/2026) vale só
para provedores de assistentes de uso geral e "does NOT change how or what Meta charges all other businesses"
[publicado, https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/ai-providers.md]. O caso
do CADE (medida preventiva mantida por unanimidade em 04/03/2026, multa diária de R$ 250 mil) trata de assistentes
gerais e segue sem julgamento de mérito encontrado [terceiros: Tecnoblog,
https://tecnoblog.net/noticias/tribunal-do-cade-mantem-decisao-que-permite-ias-concorrentes-no-whatsapp/; TecMundo,
https://www.tecmundo.com.br/mercado/412590-whatsapp-continua-sujeito-a-multa-de-r-250-mil-por-descumprir-medida-do-cade.htm].

**O que isso exige de nós:**

1. O prompt `customer_reply` já recusa assunto de fora da empresa e já diz que é uma IA [medido,
   `app/prompts/customer_reply.md` v4]. Manter assim: é o que nos separa de "assistente de uso geral".
2. A conversa dono e Luvela fica **no app (PWA)**. Um número de WhatsApp da Luvela em que donos conversam com a IA sobre
   qualquer coisa pode ser lido como IA "funcionalidade principal". No Brasil isso não bloqueia o número, mas o põe na
   tabela de "AI Providers", com cada mensagem de serviço cobrada (valor **nao confirmado**). Esse número, se existir,
   só manda avisos por modelo de utilidade.
3. **A "bola de neve" tem duas camadas.** O Cérebro de cada empresa pode crescer com as conversas do WhatsApp **dela**
   (é guardar fatos para uso exclusivo dela, não treinar modelo; mesmo assim, pedir parecer jurídico). A **Rede** (o
   aprendizado entre empresas) **não pode** usar nada derivado do WhatsApp, nem contagem anônima de perguntas. Ela
   aprende com o que vem de fora: o que o dono diz no app, o que ele aprova nos cartões, o site, as notas. No código, o
   dado que veio do WhatsApp precisa nascer com uma marca de origem que a Rede (`app/services/business/rede.py`) recusa.
4. Repassar o texto à Anthropic para gerar a resposta: a Anthropic age como nossa suboperadora, sem treinar com os
   dados. Se isso cabe na exceção da seção 4.1 ("salvo o Provedor de Soluções"): **nao confirmado**, vai para o
   advogado.

### 3.1 O Meta Business Agent: concorrente, e às vezes vizinho

**O que é** [publicado, Meta, *Meta Business Agent overview* e *capabilities*, 13/11/2026,
https://developers.facebook.com/documentation/meta-business-agent/overview e
https://developers.facebook.com/documentation/meta-business-agent/capabilities]:

- Um agente de IA da própria Meta que "handles customer conversations 24/7 in your brand voice on WhatsApp", a partir de
  informações da empresa, perguntas frequentes, sites e arquivos.
- Faz ações chamando APIs da empresa ("Connectors"), lê pedidos de catálogo, manda componentes interativos, passa a
  conversa para uma pessoa ou para o app do parceiro (Thread Control).
- **Não faz:** não lê vídeo nem documentos (PDF, CSV, Office); só transcreve áudio se um representante da Meta ligar
  isso por número; documentos do cliente não viram conhecimento; "English has the strongest response quality".
- **Quem não pode usar:** categorias excluídas "Finance, Government, Health, Alcohol, Gambling", mais remédios sem
  receita e serviços matrimoniais; exige conta da plataforma empresarial, não o app de consumo; não pode haver outro
  agente de IA no número. A Bird afirma que **número em coexistência não se qualifica** e que, nos testes dela em
  outubro de 2026, a Meta não ofereceu os termos a contas com limite de 250 [publicado pela Bird,
  https://bird.com/docs/guides/whatsapp/meta-business-agent; regra não publicada pela Meta].
- **Preço:** US$ 2,00 por milhão de tokens (entrada e saída), "About 20,000-25,000 tokens per message", ou **4 a 5
  centavos de dólar por mensagem** (R$ 0,22 a R$ 0,27). Sem mensagens grátis e cobrado mesmo na janela de anúncio.
  Cobrança desde 01/08/2026, sempre da empresa dona do agente, inclusive quando ela usa um parceiro [publicado,
  *Pricing* e *Non-template messages*].
- **Meta One** (15/09/2026): planos de negócio a partir de R$ 59, R$ 199, R$ 599 e R$ 1.999 por mês com "mais acesso ao
  Meta Business Agent para responder aos clientes 24/7", selo de verificação e créditos de transmissão; disponibilidade
  "gradual" [publicado, https://about.fb.com/br/news/2026/09/apresentando-o-meta-one-um-servico-de-assinatura-com-mais-recursos-e-ia-para-criar-se-conectar-e-se-destacar/].
  Quantas respostas cada plano inclui e se funciona no app de celular sem API: **nao confirmado**.

**Concorrente ou vizinho?**

- **Concorrente**, no atendimento: é o mesmo trabalho, com a marca da Meta, a partir de R$ 59.
- **Mas** a Luvela ganha onde ele não entra: clínicas e saúde (categoria excluída), quem não larga o app no celular
  (coexistência), português como língua principal, leitura de PDF e notas, e o que vem depois do atendimento (agenda,
  Pix, cobrança, Cérebro, avisos ao dono). E custa cerca de **20 vezes menos por resposta** (seção 4).
- **Vizinho:** se o dono ligar o agente da Meta no mesmo número, a Meta faz dele o "primary responder" das conversas
  novas e o nosso app passa para **standby**, recebendo o tráfego no campo de webhook `standby` em vez de `messages`
  [publicado, *Prepare before enabling Meta Business Agent*,
  https://developers.facebook.com/documentation/business-messaging/whatsapp/conversation-routing/prepare-before-enabling-meta-business-agent.md].
  A Luvela precisa detectar isso, parar de responder, avisar o dono e continuar útil (agenda, cobrança, resumo).
- **Parceiro, mais tarde:** a Meta publica APIs de configuração (conhecimento, instruções, connectors, allowlist) e de
  execução (Thread Control, Agent Event). Em tese, a Luvela poderia virar o "connector" de agenda e Pix de um agente da
  Meta. Hoje não vale: tira de nós a conversa, cobra do dono 20 vezes mais e ainda não serve aos ramos de saúde.

---

## 4. Quanto custa: a mecânica de preço desde 01/10/2026 (Brasil)

### 4.1 As regras [publicado, Meta, *Pricing*, 13/11/2026]

- Cobra **por mensagem entregue**, da empresa para o cliente; o que o cliente manda é grátis. Cada mensagem tem no
  máximo uma cobrança.
- Cinco categorias: marketing, utilidade, autenticação (modelos); serviço e Meta Business Agent (sem modelo, na janela).
- Desde **01/10/2026**: mensagem de serviço voltou a ser cobrada; utilidade dentro da janela também (no webhook de
  status, o `type` passou de `free_customer_service` para `regular`).
- **1.000 mensagens de serviço entregues grátis por mês por número** ("per business phone number, not per WABA or
  portfolio"), sem acumular, zerando à meia-noite do fuso da conta; cobra a partir da 1.001ª.
- **Faixas de volume:** só utilidade e autenticação, somando o mês de **todas as contas do portfólio**, por faixa, sem
  contar mensagens da janela de anúncio. **Serviço não tem faixa**. Cada empresa tem o próprio portfólio, então nossos
  clientes pequenos **nunca chegam** à primeira faixa (250.001 utilidades por mês, doc 04).
- Mudanças de preço só em 01/01, 01/04, 01/07 ou 01/10, com um mês de aviso. A próxima possível: **01/01/2027**.

**Tabela do Brasil (+55)** [publicado]:

| Categoria | R$ por mensagem entregue | US$ |
|---|---|---|
| Serviço (depois das 1.000 grátis) | 0,0350 | 0,0068 |
| Utilidade | 0,0350 | 0,0068 |
| Autenticação | 0,0350 | 0,0068 |
| Marketing | 0,3217 | 0,0625 |
| Meta Business Agent | US$ 2,00 por milhão de tokens | idem |

Os valores em dólar foram conferidos hoje na tabela publicada pela Bird, que mostra a "Meta fee" separada
(https://bird.com/pricing/whatsapp/br). Os valores em reais vêm do PDF oficial da Meta lido em 08/11 (doc 04); o
arquivo em BRL **não foi reaberto hoje** (a página não dá o nome do arquivo). Na revisão cética de 13/11/2026 também
não foi possível abrir a planilha BRL (a página só traz os nomes "BRL list rates", sem endereço): os R$ 0,0350 e
R$ 0,3217 seguem **nao confirmado** hoje numa fonte primária; os US$ 0,0068 e US$ 0,0625 foram conferidos (Bird e a
própria página da Meta para os 0,68 centavo).

**O que conta como entregue:** a Meta registra a cobrança pelo recibo de entrega (`delivered`, ou `read` se o
`delivered` não chegar). Cada webhook de status traz um objeto `pricing` com `billable`, `category` e `type`.
**Conferência de 13/11/2026 (revisão cética):** a página *Pricing* da Meta mostra o exemplo de uma mensagem de serviço
dentro da franquia com `"billable": false`, `"type": "free_customer_service"` e `"category": "service"`; depois da
franquia, a mesma mensagem vem com `billable: true` e `type: "regular"` [publicado, Meta, *Pricing*, lido em 13/11/2026].
Mesmo assim a Luvela conta as mensagens de serviço do mês por número ela mesma, para avisar antes (aos 900) e para
conferir o que a Meta diz. O valor em dólar da utilidade no Brasil (0,68 centavo por mensagem) também aparece na própria
página da Meta, na comparação com o Meta Business Agent.

### 4.2 Três exemplos para uma pequena empresa

**Premissas [premissa]:** cada cliente atendido no mês = 1 atendimento com **5 mensagens do cliente e 5 respostas da
Luvela** (serviço, dentro da janela) + **1 modelo de utilidade** (lembrete ou confirmação). Sem marketing. Um número só.
Ninguém veio de anúncio. IA da Luvela: **US$ 0,0081 por atendimento** (projeção de `PRECOS_ESTUDO.md`: 6 respostas, 10%
sobem para o modelo maior, 25% com áudio; derivada de 59 chamadas de teste medidas, nunca medida em WhatsApp real).

| | 100 clientes | 400 clientes | 1.500 clientes |
|---|---|---|---|
| Mensagens de serviço | 500 (todas grátis) | 2.000 (1.000 grátis + 1.000 cobradas) | 7.500 (1.000 grátis + 6.500 cobradas) |
| Serviço cobrado | R$ 0,00 | R$ 35,00 | R$ 227,50 |
| Utilidade | 100 × R$ 0,035 = R$ 3,50 | 400 × R$ 0,035 = R$ 14,00 | 1.500 × R$ 0,035 = R$ 52,50 |
| **Conta da Meta (paga pela empresa)** | **R$ 3,50** | **R$ 49,00** | **R$ 280,00** |
| IA da Luvela (paga pela Luvela, no plano) | US$ 0,81 ≈ R$ 4,45 | US$ 3,24 ≈ R$ 17,79 | US$ 12,15 ≈ R$ 66,70 |
| Se fosse **Twilio** (11 mensagens por cliente × US$ 0,005) | + R$ 30,20 | + R$ 120,78 | + R$ 452,93 |
| Se fosse **Bird** (6 enviadas × US$ 0,005; sem plano, 10 envios/min) | + R$ 16,47 | + R$ 65,88 | + R$ 247,05 |
| Se fosse **Gupshup** (11 × US$ 0,001) | + R$ 6,04 | + R$ 24,16 | + R$ 90,59 |
| Se fosse **360dialog** (sem taxa por mensagem) | + €49 ≈ R$ 309 por número, ou a cota do plano de parceiro | idem | idem |
| Se as 5 respostas fossem do **Meta Business Agent** (US$ 0,04 a 0,05 cada) | + R$ 110 a R$ 137 | + R$ 439 a R$ 549 | + R$ 1.647 a R$ 2.059 |

**O que as contas mostram:**

- Até uns **200 clientes atendidos por mês** (com 5 respostas cada), a empresa praticamente não paga serviço à Meta: as
  1.000 grátis cobrem.
- Cada **balão a mais por atendimento** custa, a quem já passou das 1.000, R$ 0,035 × clientes. No caso de 1.500
  clientes, responder em 3 balões em vez de 5 baixa a conta da Meta de R$ 280,00 para **R$ 175,00**. "Uma resposta, um
  balão" é economia de verdade.
- Os atendimentos que chegam por **anúncio de clique para o WhatsApp** saem de graça por até 7 dias, inclusive os
  lembretes nesse período.
- As respostas que o dono manda **pelo app no celular** (coexistência) são grátis.
- O Meta Business Agent sozinho custa mais que o plano Pro inteiro a partir de uns 100 clientes atendidos.

### 4.3 A conta para a régua de planos (o "arrastar" que o Luiz pediu)

Com o número de clientes atendidos no mês (**n**) que o dono arrasta na tela de planos, a Luvela consegue mostrar duas
linhas separadas, com quem cobra cada uma:

- **Meta (paga direto pela empresa):** `max(0, n × r − 1.000 × números) × 0,035 + n × u × 0,035 + marketing × 0,3217`,
  em que `r` é o número de respostas por atendimento (comece com 5) e `u` os lembretes por cliente (comece com 1).
- **Luvela (dentro do plano):** `n × custo de IA por atendimento`, que hoje é projeção (US$ 0,0081) e deve virar medida
  no piloto. O plano é escolhido pelo balde de atendimentos (`customer_replies`: 400 no Pro e 800 no Studio no código
  [medido, `app/services/business/quota.py`]; `PRECOS_ESTUDO.md` sugere 300 e 750).

O site não deve prometer número de atendimentos antes da medida real (decisão de 12/11 mantida). Se um dia a Luvela
quiser vender "mensagens da Meta inclusas", a primeira linha entra no preço, e só é viável com um Solution Partner
pagando a Meta (seção 1.1), com o risco de crédito que a seção 4 de `PRECOS_ESTUDO.md` já mostrou.

---

## 5. O que dá para construir e testar hoje, sem empresa

**Dá hoje** [publicado, Meta, *Get started*, 13/11/2026,
https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started.md]:

- Criar o app com o caso de uso WhatsApp e ligar a uma Messaging account; escolher um número de envio de teste.
- Mandar o modelo `hello_world` com um token temporário, que "expires quickly and is not suitable for development
  purposes"; para desenvolver, um **token permanente de usuário do sistema** com `business_management`,
  `whatsapp_business_messaging` e `whatsapp_business_management`.
- Receber webhooks: responder na conversa consigo mesmo gera o payload, com `phone_number_id`.
- Testar o Embedded Signup com as próprias credenciais de administrador do app: **nao confirmado** sem verificação da
  empresa (revisão cética de 13/11/2026). A visão geral do Embedded Signup diz que dá para testar o fluxo "using your own
  Facebook account", mas a página de implementação lista como pré-requisito "You must already be a Solution Partner or
  Tech Provider", e virar Tech Provider começa pela verificação da empresa ("To become a tech provider you need to
  verify your business with Meta") [publicado, Meta, *Embedded Signup implementation* e *Get started for Tech
  Providers*, lidos em 13/11/2026]. Na prática: tentar no app de desenvolvimento; se a Meta não deixar, o teste do
  Embedded Signup espera o CNPJ (fatia H2.07 do plano mestre).
- Limites do número de teste: até **5 destinatários** verificados, mensagens grátis [terceiros e versão antiga da doc;
  **nao confirmado** na página atual da Meta, que não traz o número]. A Meta também cita "sandbox accounts" válidas por
  30 dias no Embedded Signup; como criar: **nao confirmado**.

**Não dá sem CNPJ:** virar Tech Provider (verificação da empresa), App Review, Access Verification, ligar o número de
qualquer cliente real.

### 5.1 Passo a passo do Luiz, na ordem

**Hoje, sem CNPJ (uma tarde):**

1. Entrar em developers.facebook.com com o seu Facebook, aceitar os termos de desenvolvedor e ligar a verificação em
   duas etapas.
2. Criar um app do tipo **Empresa** e adicionar o caso de uso **WhatsApp**. Deixar a Meta criar um portfólio
   empresarial com o nome provisório "Luvela" (ainda sem verificar).
3. Em **WhatsApp > Configuração da API**: anotar o número de teste e o "ID do número de telefone"; em "Para", adicionar
   o seu celular e digitar o código que chega no WhatsApp. Enviar o `hello_world` e ver chegar.
4. Em **Configurações do negócio > Usuários do sistema**: criar um usuário do sistema administrador, dar a ele o app e
   a conta do WhatsApp, e gerar um token com as três permissões acima. **Colar o token só no arquivo `.env` do
   servidor**, nunca no chat nem em e-mail. Anotar também a "Chave secreta do app" (App Secret), no mesmo lugar.
5. Me avisar. Eu ligo o webhook de teste: a Meta exige HTTPS com certificado válido ("Self-signed certificates are not
   supported"). O servidor da luvela.com.br está só com IPv6 hoje; se a Meta alcança endereço só IPv6: **nao
   confirmado**. Se não alcançar, usamos um túnel HTTPS só para o teste.
6. No painel do app, em **WhatsApp > Configuração > Webhook**, colar o endereço e o "token de verificação" que eu passar,
   e assinar o campo `messages`.
7. Mandar "oi" do seu celular para o número de teste e ver a conversa aparecer na tela Conversas da Luvela, com a
   etiqueta TESTE.

**No dia do CNPJ:**

8. Dar ao portfólio o nome jurídico da LUVELA TECNOLOGIA e pedir a **verificação da empresa** (Central de Segurança):
   Cartão CNPJ, Contrato Social, telefone e endereço iguais ao CNPJ, site luvela.com.br com o nome da empresa, e-mail
   no domínio. Dois administradores com duas etapas.
9. Publicar no site: Política de Privacidade, Termos de Uso e instruções de exclusão de dados (revisadas pelo advogado).

**Depois da verificação aprovada:**

10. Configurar o app para a revisão: ícone sem logo da Meta ou do WhatsApp, categoria, links de privacidade e termos.
11. Gravar os **2 vídeos** (eu escrevo o roteiro: a Luvela mandando uma mensagem que chega no WhatsApp; a Luvela criando
    um modelo) e pedir **acesso avançado** às duas permissões do WhatsApp.
12. Criar em **Facebook Login for Business** a configuração do Embedded Signup e me passar o `config_id`.
13. Comprar um chip só para a Luvela, conectar como primeiro número real e cadastrar o cartão da empresa no **Billing
    Hub** (sem isso, a Meta para de entregar depois das 1.000 respostas grátis).
14. Pedir a **Access Verification** de Tech Provider (sobe de 10 para 200 clientes novos por semana).
15. Ligar a sua loja como piloto zero (coexistência), depois 3 a 5 pilotos com autorização escrita, no máximo 10 por
    semana.

---

## 6. A arquitetura no nosso código

### 6.1 O que existe hoje [medido]

- `app/api/webhook.py`: `GET /webhook` (verificação) e `POST /webhook` com HMAC-SHA256 de `X-Hub-Signature-256`,
  comparação em tempo constante, obrigatória em produção; lê o `pricing` dos status. **Não lê
  `metadata.phone_number_id`** (não sabe de qual empresa é a mensagem) e **não trata o campo `standby`**.
- `app/services/whatsapp_service.py`: um token e um número globais; modo simulado por padrão; trava dupla de envio real;
  versão `v26.0` em `app/core/config.py`.
- Modelos prontos por empresa: `inbound_message`, `outbound_message` (com reenvio), `message_template`, `consent_log`,
  `opt_out_log`, `contact`, `channel_policy_rule`, e os guardas de consentimento, saída, modelo e capacidade do provedor.
- `app/services/business/assist.py` + `app/prompts/customer_reply.md` (v4): resposta curta, diz que é IA, recusa
  assunto de fora, devolve `reply` e `confident`; roteamento Haiku primeiro e Sonnet quando `confident` é falso, com
  cache de 1 h da foto da empresa (`ai_router.py`, `customer_reply: RouteSpec("reply", "fast", 2_000)`).
- `app/services/business/spend.py` e `quota.py`: categoria `customer` (balde de atendimentos) que não enche a lua;
  trilho `customer_replies` escondido.
- `app/services/voice/transcription.py`: transcrição (Deepgram) feita para o **dono** (`transcribe_for_owner`).

### 6.2 Entrada: webhooks

1. **Um endereço só** para todos os clientes (`/webhooks/whatsapp`, herdeiro de `/webhook`). A Meta permite
   sobrescrever o endereço por conta ou número, mas não precisamos.
2. **Verificação:** `hub.mode=subscribe`, comparar `hub.verify_token`, devolver `hub.challenge` com 200 [publicado,
   *Create a webhook endpoint*,
   https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint.md].
3. **Assinatura:** HMAC-SHA256 com o App Secret sobre o **corpo cru**, antes de qualquer `json.loads` (já é assim).
   Opcional: mTLS por app.
4. **Roteamento:** `entry[].changes[].value.metadata.phone_number_id` → `whatsapp_accounts` → `workspace_id`. Número
   desconhecido: grava, responde 200, não processa. A empresa nunca vem do texto.
5. **Responder 200 rápido e processar depois.** A Meta reenvia "with decreasing frequency... for up to 7 days", o que
   "can result in duplicate webhook notifications", e não há API de histórico: o que não guardamos, perdemos
   [publicado, *Webhooks overview*,
   https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview.md]. Payload de até 3 MB.
6. **Idempotência:** chave única por `messages[].id` (entrada) e por `statuses[].id` + `status` (status), na tabela
   `integration_events` desenhada em `INTEGRACOES_PLANO.md` 4.4. A ordem não é garantida: um `delivered` pode chegar
   antes do `sent`.
7. **Campos assinados:** `messages`, `standby`, `smb_message_echoes`, `smb_app_state_sync`, `history`, `account_update`,
   `message_template_status_update`, `template_category_update`, `phone_number_name_update`,
   `phone_number_quality_update`.

### 6.3 O laço da conversa

```
webhook (messages) → integration_events → trabalhador com trava
  → opt-out? ("SAIR", "PARAR", "CANCELAR") → opt_out_log + confirmação por modelo de utilidade ou texto na janela
  → eco do dono (smb_message_echoes)? → conversa em "você" por N horas, a Luvela fica quieta
  → standby (agente da Meta ligado)? → não responde, aviso whatsapp_agent_standby ao dono
  → texto do cliente entra em untrusted.py (dado, nunca ordem) + risk_flags
  → assist.suggest_reply (customer_reply, Haiku; Sonnet se confident=false), cobrado em category="customer"
  → mira_actions: message_send
       nível "Sugerir" / "Agir com aprovação" → cartão para o dono (N2)
       nível "Agir sozinha" → N3 só dentro da janela, resposta apoiada no Cérebro, confident=true
  → outbox_operations (chave de idempotência, modo ensaio/teste/de verdade, lista de destinos permitidos)
  → conferência na hora do envio (janela aberta? opt-out? horário permitido?) → Cloud API
  → status (sent/delivered/read/failed + pricing) → recibo real ao dono + whatsapp_usage_daily
```

- A Luvela se apresenta como IA na primeira mensagem de cada conversa e sempre oferece uma pessoa (regra do WhatsApp e
  da casa).
- **Ações sensíveis** (cobrar, marcar ou desmarcar horário, prometer preço fora do Cérebro, qualquer coisa com dinheiro
  ou dado pessoal) viram cartão para o dono, sempre. O cliente final nunca dispara ação sozinho: o texto dele é dado.
- O recibo ("respondi", "enviei") vem do status real da Meta, nunca do modelo.

### 6.4 Saída: envio, modelos e mídia

- **Envio:** `POST /<PHONE_NUMBER_ID>/messages` com o token da empresa, cifrado no cofre. `CloudApiClient(account)` por
  empresa no lugar do cliente global.
- **Modelos como dados:** o kit pt_BR de utilidade (lembrete de horário, confirmação, pagamento, retorno) fica em
  `message_templates` com categoria, situação e versão; é criado na conta **do cliente** ao conectar e atualizado pelos
  webhooks de situação e categoria. Se a Meta recategorizar para marketing, o modelo sai de uso e o dono é avisado (o
  custo sobe 9 vezes).
- **Áudio do cliente:** o webhook traz o ID da mídia; buscar a URL e baixar **em até 5 minutos** com o token ("Media URLs
  expire after 5 minutes"); o ID do webhook vale **7 dias**; áudio OGG/Opus mono até 16 MB; mídia recebida até 100 MB
  [publicado, *Media*,
  https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/media.md]. Transcrever
  com o mesmo serviço de `transcription.py`, numa função nova para cliente final, com limite de duração e custo na
  categoria `customer`. Guardar a transcrição, não o áudio (apagar o arquivo depois de transcrever).
- **Limites:** 80 mensagens por segundo por número, 20 na coexistência; tratar `130429` com espera e o limite por par
  (muitas mensagens ao mesmo cliente) com fila por contato. Uma resposta, um balão.

### 6.5 Armazenamento e LGPD

- A empresa é a **controladora** dos dados dos clientes dela; a Luvela, **operadora** (contrato de operador com cada
  cliente, `docs/research/09-lgpd-termos-e-seguranca.md`).
- Guardar o mínimo: texto, data, direção, IDs, transcrição. Prazo de retenção definido no contrato (proposta: 12 meses
  de conversa, 30 dias de mídia), exportação e exclusão em `app/api/account.py` cobrindo as tabelas novas.
- Tokens cifrados, fora de log e de exportação. Ao desconectar: cancelar `subscribed_apps` e apagar o token.
- Opção futura para clientes de saúde: armazenamento local da Cloud API no Brasil (a Bird expõe
  `data_localization_region: BR`; condições da Meta em
  https://developers.facebook.com/documentation/business-messaging/whatsapp/local-storage.md, **nao confirmado** hoje).
- Marca de origem `whatsapp` em todo fato do Cérebro que vier de conversa, para a Rede recusar (seção 3).

### 6.6 Manter o custo de cada conversa dentro da franquia

- **IA (custo da Luvela):** Haiku primeiro; Sonnet só quando `confident` é falso; foto da empresa em cache de 1 h;
  histórico cortado nas últimas N mensagens; teto de respostas automáticas por atendimento (proposta: 8) e por dia por
  empresa; quando o balde `customer` enche, modo econômico (Haiku sem segundo degrau) e aviso ao dono, nunca cliente sem
  resposta.
- **Meta (custo da empresa):** contador de mensagens de serviço por número no mês; avisos `whatsapp_free_tier_ending`
  (900 de 1.000) e `whatsapp_payment_missing`; estimativa "Meta este mês: cerca de R$ X" pelos status com `pricing`;
  tabela de preços com data de vigência em código, revista em 01/01, 01/04, 01/07 e 01/10.
- **Medir no piloto:** respostas por atendimento, custo de IA por atendimento, quantos clientes passam das 1.000 grátis,
  quanto vem de anúncio. Com isso a fórmula da seção 4.3 deixa de ser premissa.

---

## 7. Recomendação

| Quando | Caminho | Por quê |
|---|---|---|
| **Agora (teste, sem CNPJ)** | **Cloud API direto**, app da Luvela em modo de desenvolvimento, número de teste da Meta, seu celular como destinatário. Construir: webhook multiempresa com `standby`, `CloudApiClient` por empresa, laço da seção 6.3 em modo TESTE, Embedded Signup v4 testado com as suas credenciais | Grátis, sem contrato, e é exatamente o código que vai para produção. Nenhum intermediário oferece algo que falte aqui |
| **No lançamento (CNPJ, verificação, App Review)** | **Tech Provider direto**, Embedded Signup v4 com coexistência como padrão, **cada empresa paga a Meta** com cartão no Billing Hub, respostas começando em "Sugerir" e "Agir com aprovação", no máximo 10 empresas por semana até a Access Verification | Único caminho sem taxa por mensagem; o cliente é dono da conta e do número; a Luvela não carrega risco de crédito; é o normal do mercado cobrar a Meta à parte (`PRECOS_ESTUDO.md`) |
| **Depois (com escala ou se o cartão na Meta travar a adesão)** | Avaliar uma **Multi-Partner Solution** com um Solution Partner (a Bird já liga por API números do nosso Embedded Signup, a US$ 0,005 por enviada; a 360dialog não cobra por mensagem, mas tem custo por número) para vender "mensagens inclusas" numa conta só; pedir upgrade a **Tech Partner**; tratar o Meta Business Agent como concorrente e só estudar a integração por "connectors" se a Meta abrir saúde e coexistência | Uma fatura só tem preço: taxa por mensagem e risco de crédito. Só vale quando o piloto medir quanto os clientes usam e quanto a fricção do cartão custa em adesão |

**Nunca:** gateways não oficiais; número da Luvela para conversa livre com donos; Rede aprendendo com conversas do
WhatsApp.

---

## 8. Perguntas que ficam abertas

1. Formas de pagamento aceitas numa Messaging account em BRL (Pix? boleto? só cartão?).
2. Como as 1.000 mensagens grátis aparecem no objeto `pricing` do webhook.
3. Limite atual de destinatários do número de teste (5?) e como criar as "sandbox accounts" de 30 dias.
4. Coexistência no Brasil e a data da v5 do Embedded Signup.
5. Linha de crédito de Solution Partner em BRL (a página lista só AUD, EUR, GBP, IDR, INR e USD).
6. Se a Meta alcança webhook em servidor só IPv6.
7. Parecer jurídico: Cérebro por empresa com fatos do WhatsApp como "uso exclusivo"; repasse à Anthropic como
   suboperadora dentro da seção 4.1.
8. Quantas respostas do Meta Business Agent cada plano Meta One inclui, e se funciona no app de celular.
9. Documentos aceitos pela Meta na verificação (a página oficial não abriu além do título).

## 9. Fontes (todas lidas em 13/11/2026, salvo indicação)

**Meta e WhatsApp**
- Pricing: https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing.md
- Non-template messages: https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/non-template-messages.md
- AI Providers: https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/ai-providers.md
- Solution providers overview: https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/overview.md
- Get started for Tech Providers: https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers.md
- Share and revoke credit lines: https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/share-and-revoke-credit-lines.md
- Multi-Partner Solutions: https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/multi-partner-solutions.md
- Partner-led business verification: https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/partner-led-business-verification.md
- Embedded Signup overview: https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/overview.md
- Embedded Signup implementation: https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/implementation.md
- Onboard Business app users (coexistência): https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users.md
- Get started (número de teste): https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started.md
- Messaging limits: https://developers.facebook.com/documentation/business-messaging/whatsapp/messaging-limits.md
- Display names: https://developers.facebook.com/documentation/business-messaging/whatsapp/display-names.md
- Getting opt-in: https://developers.facebook.com/documentation/business-messaging/whatsapp/getting-opt-in.md
- Webhooks overview: https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview.md
- Create a webhook endpoint: https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint.md
- Media: https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/media.md
- Throughput: https://developers.facebook.com/documentation/business-messaging/whatsapp/throughput.md
- Prepare before enabling Meta Business Agent: https://developers.facebook.com/documentation/business-messaging/whatsapp/conversation-routing/prepare-before-enabling-meta-business-agent.md
- Meta Business Agent overview: https://developers.facebook.com/documentation/meta-business-agent/overview
- Meta Business Agent capabilities: https://developers.facebook.com/documentation/meta-business-agent/capabilities
- Índice da documentação: https://developers.facebook.com/documentation/business-messaging/whatsapp/llms.txt
- Termos da Meta para a Plataforma WhatsApp Business (23/09/2026): https://www.facebook.com/legal/Meta-Terms-for-WhatsApp-Business-Platform
- Termos de Serviço do WhatsApp (conferidos em 12/11): https://www.whatsapp.com/legal/terms-of-service
- Meta One (15/09/2026): https://about.fb.com/br/news/2026/09/apresentando-o-meta-one-um-servico-de-assinatura-com-mais-recursos-e-ia-para-criar-se-conectar-e-se-destacar/

**Provedores**
- Bird, preços Brasil: https://bird.com/pricing/whatsapp/br
- Bird, mudanças de outubro de 2026: https://bird.com/docs/knowledge-base/whatsapp/october-2026-pricing-changes
- Bird, ligar número de Multi-Partner Solution: https://bird.com/docs/api/reference/create-organization-workspace-whatsapp-number
- Bird, Meta Business Agent: https://bird.com/docs/guides/whatsapp/meta-business-agent
- Twilio, preços: https://www.twilio.com/en-us/whatsapp/pricing
- Twilio, Tech Provider Program FAQ: https://www.twilio.com/docs/whatsapp/isv/tech-provider-program/faq
- 360dialog, preços: https://360dialog.com/pricing
- Gupshup, preços: https://www.gupshup.ai/channels/self-serve/whatsapp/pricing

**Terceiros**
- Wati, documentos de verificação por país: https://support.wati.io/pt-BR/articles/11463208-verificacao-de-negocios-da-meta-documentos-exigidos-por-pais
- Nuvemshop, verificação na Meta: https://atendimento.nuvemshop.com.br/configure-seu-assistente/como-verificar-o-meu-negocio-na-meta-para-usar-o-nuvem-chat
- Tecnoblog, CADE (04/03/2026): https://tecnoblog.net/noticias/tribunal-do-cade-mantem-decisao-que-permite-ias-concorrentes-no-whatsapp/
- TecMundo, multa do CADE: https://www.tecmundo.com.br/mercado/412590-whatsapp-continua-sujeito-a-multa-de-r-250-mil-por-descumprir-medida-do-cade.htm
- Wati, número de teste e sandbox: https://www.wati.io/en/blog/test-whatsapp-message-sends-safely/

**Neste repositório**
- `docs/research/04-whatsapp-business.md`, `docs/INTEGRACOES_PLANO.md`, `docs/PRECOS_ESTUDO.md`
- `app/api/webhook.py`, `app/services/whatsapp_service.py`, `app/core/config.py`, `app/prompts/customer_reply.md`,
  `app/services/business/assist.py`, `ai_router.py`, `spend.py`, `quota.py`, `app/services/voice/transcription.py`
