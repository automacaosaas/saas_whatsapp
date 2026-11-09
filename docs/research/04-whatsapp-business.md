# 04 · WhatsApp Business para a Mira (SaaS multiempresa no Brasil)

> Pesquisa feita em 2026-11-08. Primeiro as fontes oficiais (documentação da Meta, políticas do WhatsApp, leis), depois análises de terceiros.
> Cada número traz fonte e data. O que não deu para confirmar está marcado **a confirmar**. Conversões de US$ para R$ usam a taxa implícita
> na própria tabela da Meta de 1/10/2026 (R$ 0,3217 ÷ US$ 0,0625 ≈ **R$ 5,147 por US$**). Não é cotação de mercado.

## 1. Resumo

- A Mira deve usar só o canal **oficial**, a **WhatsApp Cloud API** da Meta. A Mira se registra como **Tech Provider**, e cada empresa conecta o **próprio número** pelo **Embedded Signup v4**, de preferência em **coexistência**: o dono continua usando o app WhatsApp Business no celular.
- Desde **1/10/2026** a Meta cobra toda mensagem entregue, inclusive as respostas de atendimento. No Brasil custa **R$ 0,0350** por mensagem de serviço, utilidade ou autenticação e **R$ 0,3217** por mensagem de marketing. Cada número tem **1.000 mensagens de serviço grátis por mês**.
- Como Tech Provider, a Mira faz **cada cliente pagar a Meta direto**: ele cadastra uma forma de pagamento na conta dele e recebe a fatura em BRL quando o "Sold-To" é Brasil. A Mira não carrega custo nem risco de mensagem. Twilio, Bird, Gupshup e 360dialog cobram taxas extras que, no plano de R$ 97, comem a margem.
- O motor antigo deste repositório já fala com a Cloud API: webhook com assinatura, janela de 24 h, templates e outbox. Mas atende **um número só** e usa a versão **v20.0, que expirou em 24/9/2026**.
- Algumas regras mudam o produto: opt-in e opt-out, template aprovado fora da janela de 24 h, sempre um caminho para falar com uma pessoa, e a **proibição contratual de usar dados do WhatsApp para treinar ou melhorar IA**. Essa última limita a "rede Mira".

## 2. O que existe hoje no mercado

### 2.1 O canal oficial

- **App WhatsApp Business** (grátis, no celular): é o que a maioria das pequenas empresas brasileiras usa hoje. Não tem API.
- **WhatsApp Business Platform / Cloud API**: API hospedada pela Meta, versionada junto com a Graph API. Versões em 2026-11-08: **v26.0** saiu em 29/7/2026 (sem data de fim), **v25.0** vai até 29/7/2028 e **v20.0** só funcionou **até 24/9/2026** (fonte: changelog da Graph API).
- **Meta Business Agent**: agente de IA da própria Meta para empresas no WhatsApp, cobrado por token a **US$ 2,00 por 1 milhão de tokens**. A Meta estima **4 a 5 centavos de dólar por mensagem**. A categoria apareceu em 1/7/2026, e a cobrança por token vale desde 1/8/2026, segundo a página de mensagens sem modelo. É um **concorrente direto** da resposta automática da Mira.

### 2.2 Como um software (ISV) entra: tipos de parceiro

| Tipo | O que é | Linha de crédito com a Meta | Observações |
|---|---|---|---|
| **Tech Provider** | Empresa de software que conecta os clientes ao próprio app da Meta | **Não.** "Tech Providers do not have credit lines". O cliente cadastra a própria forma de pagamento | Exige verificação da empresa, App Review (2 vídeos) e acesso avançado a `whatsapp_business_messaging` e `whatsapp_business_management` |
| **Tech Partner** | Tech Provider que é, ou pode ser, Meta Business Partner | Não | Entra no programa de aceleração |
| **Solution Partner (BSP)** | Meta Business Partner com serviço completo | **Sim**, estende crédito aos clientes e fatura o uso | Só Select/Premier fazem a verificação do cliente e deixam o site opcional no Embedded Signup |
| **Multi-Partner Solution** | Tech Provider e Solution Partner gerenciando juntos os ativos do cliente | Os clientes **compartilham a linha de crédito do Solution Partner** | Criada no App Dashboard, em *WhatsApp > Partner Solutions*; o parceiro precisa aceitar |

Fontes: Meta, *Solution providers overview*, *Get started for Tech Providers* e *Multi-Partner Solutions* (acesso em 2026-11-08).

### 2.3 Embedded Signup: cada cliente conecta o próprio número

- **Como funciona:** um botão na Mira abre um popup da Meta (Facebook Login for Business + JS SDK). Nele, o cliente entra com a conta da Meta, aceita os termos, escolhe ou cria o portfólio empresarial e a conta do WhatsApp e verifica o número. A Meta devolve `waba_id`, `phone_number_id` e um **código** que vira o token da empresa.
- **O código vale 30 segundos.** O servidor da Mira precisa trocá-lo na hora (doc de implementação).
- **Passos do Tech Provider depois do popup** (doc *Onboarding customers as a Tech Provider*):
  1. `GET https://graph.facebook.com/<versão>/oauth/access_token?client_id=<APP_ID>&client_secret=<APP_SECRET>&code=<CODE>` devolve o **business token**. Tech Providers usam só business tokens.
  2. `POST /<WABA_ID>/subscribed_apps` com o business token assina os webhooks da conta do cliente.
  3. `POST /<PHONE_NUMBER_ID>/register` com `{"messaging_product":"whatsapp","pin":"<6 dígitos>"}` registra o número. Só vale para número novo; na coexistência não se faz isso.
  4. **Pagamento:** não há chamada de API. O cliente toca em "Add payment method" no WhatsApp Manager.
- **Mensagem do popup:** `type: "WA_EMBEDDED_SIGNUP"`, com evento `FINISH` (número novo) ou `FINISH_WHATSAPP_BUSINESS_APP_ONBOARDING` (coexistência). É preciso conferir `event.origin` (termina em `facebook.com`).
- **Versão:** o **Embedded Signup v2 e o v3 foram descontinuados em 15/10/2026**. Use o **v4**.
- **Limite de clientes novos:** **10 por janela móvel de 7 dias**. Sobe para **200 por 7 dias** depois que a Mira conclui verificação da empresa, App Review e Access Verification. A FAQ da Twilio confirma os mesmos 200 por 7 dias.
- **Hosted Embedded Signup:** link hospedado pela Meta, sem JavaScript no site da Mira. O parceiro recebe `account_update` com `PARTNER_ADDED` e o `waba_id`. Não dá para personalizar o fluxo. Serve como plano B.
- **Site do cliente:** no fluxo padrão, o cliente informa um site ou uma página de perfil. A caixa "não tenho site" só aparece para Solution Partners Select/Premier que fazem a verificação do cliente. Se o link do Instagram ou do Google Maps serve: **a confirmar**.

### 2.4 Coexistência com o app WhatsApp Business

Fonte: Meta, *Onboarding WhatsApp Business app users*.

- O dono continua usando o app no celular para conversar, e a Mira manda e recebe pela API no **mesmo número**. Exige app **2.24.17 ou mais novo**, Embedded Signup com *session logging* e webhooks funcionando.
- **Sincronização:** todos os contatos e o histórico dos **últimos 6 meses (até 180 dias)**, sem grupos. Mídia só dos últimos 14 dias. O cliente precisa aceitar o compartilhamento, e a Mira tem **24 h** para sincronizar; se passar disso, é preciso refazer.
- **Limites:** **20 mensagens por segundo**. Não funcionam grupos, mensagens temporárias, visualização única, localização em tempo real, chamadas e as "ferramentas de negócio". As **listas de transmissão ficam desativadas** (as existentes viram só leitura).
- **Custo:** mensagens enviadas **pelo app continuam grátis**. As enviadas pela API seguem a tabela da Cloud API.
- **Desconexão:** acontece se o celular principal ficar uns **14 dias** inativo (`PRIMARY_INACTIVITY`). O dono desconecta pelo app, em *Configurações > Conta > Plataforma Business*, e a Mira recebe `account_update` com `PARTNER_REMOVED`.
- **Webhooks extras:** `smb_message_echoes` (o que o dono mandou pelo app), `smb_app_state_sync` (contatos), `history` e `account_update`.
- **Brasil:** está entre os países do beta inicial, segundo terceiros (Chakra). A doc da Meta não lista países. **A confirmar com um número real.**

### 2.5 Preços: o modelo por mensagem e os valores do Brasil

**Linha do tempo** (Meta, *Pricing on the WhatsApp Business Platform*):

| Data | Mudança |
|---|---|
| 1/11/2024 | Mensagens de serviço ficam grátis |
| 1/7/2025 | Fim do preço por conversa e início da **cobrança por mensagem entregue**. Utilidade dentro da janela aberta fica grátis |
| 7/10/2025 | Limites de envio passam a valer por **portfólio**, não mais por número |
| 11/3/2026 | Brasil: tarifa própria para "AI Providers" (assistentes de IA de uso geral) |
| 1/7/2026 | **Faturamento em BRL** para quem tem "Sold-To" Brasil (implantação completa até 16/7/2026). Nova categoria Meta Business Agent |
| 30/9/2026 | Prazo para ter forma de pagamento cadastrada. Sem ela, a Meta **para de entregar mensagens de serviço** quando elas passam a ser cobradas |
| **1/10/2026** | **Mensagens de serviço passam a ser cobradas.** **1.000 grátis por número por mês**, que não acumulam. **Utilidade dentro da janela também passa a ser cobrada** |
| 30/6/2027 | Prazo para migrar todas as contas de quem tem "Sold-To" Brasil para BRL. Depois disso, a Meta para de entregar (a partir de 1/7/2027) |

**Tabela da Meta para o Brasil (+55), em vigor desde 1/10/2026** (PDFs oficiais em BRL e USD, seção *Rate cards*):

| Categoria | R$ por mensagem entregue | US$ por mensagem entregue |
|---|---|---|
| Marketing | **0,3217** | 0,0625 |
| Utilidade | **0,0350** | 0,0068 |
| Autenticação | **0,0350** | 0,0068 |
| Autenticação internacional | não se aplica | não se aplica |
| Serviço (depois das 1.000 grátis do mês) | **0,0350** | 0,0068 |
| Meta Business Agent | US$ 2,00 por 1 M tokens | US$ 2,00 por 1 M tokens |

- **Conferência:** VecTalk e CRMiner publicam os mesmos R$ 0,3217 e R$ 0,0350. Zenvia, YCloud e AiSensy confirmam as 1.000 mensagens de serviço grátis por mês e a cobrança de utilidade dentro da janela.
- **Descontos por volume** (só utilidade e autenticação; contam as mensagens do **portfólio** no mês; funciona por faixas, como imposto). Utilidade no Brasil: até 250.000 paga R$ 0,0350; de 250.001 a 2 milhões, R$ 0,0333 (−5%); de 2 milhões a 17 milhões, R$ 0,0315 (−10%), e assim até −25%. Autenticação: até 500.000 paga a tarifa cheia; de 500.001 a 3 milhões, R$ 0,0333. **Atenção:** cada cliente da Mira tem o próprio portfólio, então pequenas empresas **nunca chegam aos descontos**.
- **Janela grátis de anúncio (free entry point):** quando o cliente final chega por um anúncio de clique para o WhatsApp (só Android e iOS), tudo fica grátis dentro da janela, menos o Meta Business Agent. A doc de desenvolvedor diz **"até 7 dias"**, mas a página comercial em pt-BR ainda diz **72 h**. **Divergência entre fontes**: vale a doc de desenvolvedor, mais nova.
- **A página comercial em pt-BR está desatualizada:** ainda diz que serviço e utilidade em resposta "não são cobrados". As duas páginas técnicas da Meta e os PDFs de 1/10/2026 dizem o contrário. Fique com a documentação técnica.
- **Ajustes de preço** só acontecem em 1/1, 1/4, 1/7 ou 1/10, com 1 mês de aviso para mudança de tabela. O próximo ajuste possível é em **1/1/2027**.

### 2.6 Janela de 24 h, templates, opt-in e limites

- **Janela de atendimento (24 h):** abre quando o cliente final manda mensagem ou liga, e recomeça a cada nova mensagem dele. Dentro dela vale texto livre, mídia e mensagens interativas. **Fora dela, só template aprovado** (WhatsApp Business Policy).
- **Categorias de template** (Meta, *Template categorization*):
  - **Utilidade:** não pode ser promocional e tem que ser específica do usuário. Exemplos: pedido confirmado, lembrete de pagamento.
  - **Marketing:** tudo o que for promocional. Template misturado (pedido + promoção) ou vago (só variáveis) **vira marketing**.
  - **Autenticação:** só código de uso único.
- **Recategorização automática:** existe desde jul/2024. Desde 9/4/2025, utilidade que a Meta considera marketing é aprovada direto como marketing. Há prazo de **60 dias para recorrer**. Uso indevido gera, em escala: limite de envio de utilidade (7 dias), restrição (7 ou 30 dias) e restrição do portfólio inteiro (30 dias).
- **Limite de marketing por pessoa:** o WhatsApp limita quantos templates de marketing cada pessoa recebe, somando todas as empresas. O envio bloqueado volta com **erro 131049**; espere 24 h antes de tentar de novo. Hoje o WhatsApp não entrega marketing para números dos **EUA**.
- **Opt-in e opt-out** (WhatsApp Business Policy, atualizada em **23/9/2026**): só pode contatar quem deu o número **e** autorizou receber mensagens. A empresa responde pelo método de opt-in e pela lei aplicável. A boa prática é um opt-in **por categoria** (pedidos, promoções…) e instruções claras para sair. Todo pedido para parar deve ser **respeitado**, venha de dentro ou de fora do WhatsApp.
- **Automação:** pode, desde que haja **caminho rápido e claro para um humano** (transferir, telefone, e-mail, loja…).
- **Dados sensíveis:** nunca peça nem divulgue número completo de cartão, número de conta financeira ou número de documento de identidade nacional. Restrições de saúde seguem a lei local.
- **Limite de envio** (Meta, *Messaging limits*): conta quantas **pessoas diferentes** recebem mensagens **fora da janela** em 24 h, **por portfólio**.
  - Começa em **250**, sobe para 2.000, 10.000, 100.000 e depois ilimitado.
  - Para chegar a 2.000: verificar a empresa **ou** entregar 2.000 mensagens fora da janela em 30 dias, com qualidade.
  - A subida automática acontece em até 6 h, se a empresa usou metade do limite nos últimos 7 dias.
  - Desde 7/10/2025, a qualidade baixa não reduz mais o limite.

### 2.7 Políticas e termos que afetam a Mira

- **WhatsApp Business Policy** (pt-BR, atualizada em 23/9/2026): proíbe bens e serviços ilegais e restringe setores regulados (armas, álcool, tabaco, alguns produtos médicos, jogos de azar, marketing multinível). Partidos, candidatos, campanhas e órgãos policiais ou militares não podem usar a plataforma. O endereço antigo da **Commerce Policy** agora redireciona para essa política unificada (2026-11-08).
- **Termos da Meta para a Plataforma WhatsApp Business** (atualizados em 23/9/2026), **seção 4.7**:
  - *Provedores de IA:* fornecedores de IA, incluindo LLMs e assistentes de uso geral, ficam **proibidos de usar a plataforma quando a IA é a "funcionalidade principal (em vez de incidental ou auxiliar)"**. Uma IA que atende os clientes **de uma empresa**, sobre aquela empresa, é **auxiliar**. É o caso da Mira.
  - *Dados:* a empresa **não pode permitir que os "Dados da Plataforma do WhatsApp Business" sejam usados para criar, desenvolver, treinar ou melhorar** sistemas ou modelos de IA, **nem de forma anonimizada, agregada ou derivada**. A única exceção é ajustar (fine-tune) um modelo **para uso exclusivo** dela.
  - **Consequência para a Mira:** a "rede Mira que aprende com todos os clientes" **não pode usar conversas do WhatsApp**. O cérebro de cada empresa é de uso exclusivo dela, então tende a ser permitido, mas isso precisa de **revisão jurídica**.
- **Tarifa de "AI Providers" no Brasil:** desde **11/3/2026**, vale para mensagens de serviço enviadas por provedores de assistentes de uso geral, com tabela própria atualizada em 15/10/2026. Os outros negócios não são afetados ("does NOT change how or what Meta charges all other businesses").
- **Caso CADE:**
  - A Luzia e a Zapia pediram medida preventiva contra a regra da Meta.
  - A Superintendência-Geral concedeu em **jan/2026**, e o Tribunal do CADE manteve **por unanimidade em mar/2026** (notícias de 4/3/2026).
  - A multa diária de **R$ 250 mil** por descumprimento foi mantida em **abr/2026**. O inquérito continua (fontes: Mercado & Consumo, MacMagazine).
  - Isso pesa se a Mira oferecer um "assistente geral" no WhatsApp. Para atendimento da empresa, não.
- **APIs não oficiais**, que automatizam o WhatsApp comum ou o WhatsApp Web: os **Termos de Serviço do WhatsApp** proíbem acessar o serviço por "meios automatizados" ou não autorizados e enviar "bulk messaging, auto-messaging". O número do cliente pode ser **banido**. Não servem para a Mira.

### 2.8 Intermediários (BSPs) e plataformas

| Provedor | O que a pesquisa mostrou (2026-11-08) |
|---|---|
| **Bird** | Cobra **US$ 0,005 por mensagem enviada, em toda categoria**, mais a tarifa da Meta. Para o Brasil, isso dá US$ 0,0118 em serviço e utilidade e US$ 0,0675 em marketing. Planos com depósito mensal: sem plano (API de envio limitada a 10/min), Startup US$ 15, Growth US$ 100, Scale US$ 500 ou US$ 2.500 (10% ou 20% de desconto na taxa da Bird). Tem coexistência. **Conectar, renomear ou desconectar número só pelo painel ou pela CLI, não pela API pública**, então não serve para cadastro self-serve de muitos clientes dentro da Mira. Fonte: `bird.com/pricing/whatsapp/br` e docs da Bird |
| **Twilio** | Cobra **US$ 0,005 por mensagem, enviada ou recebida** (preços de set/2026), mais a Meta. Tem o **Tech Provider Program para ISVs**: o app Meta da Mira é ligado à Twilio como Partner Solution, cada cliente vira uma subconta e o número é cadastrado pela Senders API. "Meta bills Twilio": o cliente não paga a Meta direto. Limite de 200 clientes novos por 7 dias. Coexistência: **a confirmar** |
| **360dialog** | **Não cobra acréscimo sobre a Meta.** Por número: Regular €49/mês, Premium €99, Scale €500. *Partner Platform* para ISVs: Starter €250/mês + €49 por canal, Growth €500 + €25 por canal, Premium €1.000 + €15 por canal (página de 29/10/2026) |
| **Gupshup** | Cobra **US$ 0,001 por mensagem** (template ou sessão), "cobrado no evento de envio", sem mensalidade publicada. Tem página de preços para ISVs, cujos detalhes estão **a confirmar** |
| **Zenvia** | Plataforma brasileira de comunicação. Confirma a franquia de 1.000 mensagens de serviço por mês e a cobrança de utilidade dentro da janela a partir de 1/10/2026. **Preço de API não é público** (sob consulta) |
| **Blip (Take Blip)** | Plataforma brasileira de atendimento. **Preço não é público** (sob consulta). Como a Zenvia, é feita para a empresa final usar e concorre com a Mira. O uso por ISV está **a confirmar** |
| **Outros** (Infobip, Sinch, Wati, YCloud…) | Não avaliados em detalhe nesta rodada (**a confirmar**) |

### 2.9 Pagamentos dentro do WhatsApp (Brasil)

A Meta tem uma **API de pagamentos para o Brasil**. Ela usa a mensagem interativa `order_details` (com `reference_id` único) e oferece:

- **Pix dinâmico (offsite)**
- **link de pagamento**
- **boleto**
- **cartão em um clique (offsite)**
- **template "Order details"**
- **templates com botão de cobrança**

"O WhatsApp não faz conciliação": quem concilia é a empresa, junto ao seu PSP (Asaas, Mercado Pago…), pelo `reference_id`. Requisitos e taxas: **a confirmar** (não aparecem na visão geral).

### 2.10 Marca e links

- **Logo e nome:**
  - Use só os arquivos oficiais da página de marca do WhatsApp, **sem mudar cores**. Pode mudar o tamanho, mas o logo não pode virar o elemento mais destacado da peça.
  - **Não combine com outro logo** e não sugira parceria ou endosso.
  - Escreva sempre "WhatsApp" (W e A maiúsculos), sem abreviar ("Zap"), e **nunca como parte do nome de outro produto**.
  - Não use "WhatsApp" como verbo. O texto em pt-BR diz "acompanhado de um verbo"; se isso também vale para chamadas como "Fale com a gente no WhatsApp" está **a confirmar**.
  - Fonte: Meta, *Diretrizes da marca WhatsApp* (pt-BR).
- **Link de conversa:**
  - Formato: `https://wa.me/<número>`, com o número completo no formato internacional, sem `+`, zeros, parênteses ou traços. Exemplo: `https://wa.me/5511999999999`.
  - Para mensagem pronta: `?text=<texto codificado em URL>`.
  - A Cloud API também cria **QR codes e links curtos** que escondem o número e deixam editar a mensagem pronta depois (*QR Codes and Short Links*).

### 2.11 O que este repositório já tem

- **Envio:** `app/services/whatsapp_service.py` chama a **Cloud API direto** (`https://graph.facebook.com/{versão}/{phone_number_id}/messages`).
  - Envia texto e template.
  - Usa **um token e um número globais** (`WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`).
  - Tem modo mock e a trava `WHATSAPP_REAL_SEND_ENABLED`.
- **Webhook:** `app/api/webhook.py`.
  - `GET /webhook` faz a verificação da Meta.
  - `POST /webhook` valida `X-Hub-Signature-256` (HMAC-SHA256 com `WHATSAPP_APP_SECRET`) e trata `statuses[]` (inclusive o objeto `pricing`), com idempotência.
  - O fluxo é o do antigo assistente de lembretes, ligado à tabela legada de usuários. **Ele não lê `metadata.phone_number_id`**, então não sabe de qual empresa é a mensagem.
- **Configuração:** em `app/core/config.py` e `.env.example`, `WHATSAPP_API_VERSION=v20.0` (**expirada**). Também há `WHATSAPP_CUSTOMER_SERVICE_WINDOW_HOURS=24`, `WHATSAPP_TEMPLATE_REMINDER_NAME` e `WHATSAPP_ALLOW_FREEFORM_OUTSIDE_WINDOW`. A janela de 24 h é calculada pela última mensagem recebida (`docs/WHATSAPP_REAL_SETUP.md`).
- **Domínio pronto por empresa (reaproveitável):**
  - `app/models/message_template.py`: categorias utility/marketing/authentication, status do provedor e `provider` meta/twilio.
  - `consent_log.py`, `opt_out_log.py`, `channel_policy_rule.py` e `contact.py` (único por `workspace_id` + `phone`).
  - `inbound_message.py`: tem `workspace_id`, `provider`, `provider_account_reference` e `provider_message_id`.
  - Guards: `consent_guard.py`, `opt_out_guard.py`, `template_guard.py` e `provider_capability_guard.py` (catálogo `meta-whatsapp-template-v1`).
  - Outbox com retry: `outbound_message_service.py`.
- **Lado Mira:**
  - O conector `whatsapp` em `app/services/business/catalog.py` existe ("WhatsApp Business", só no Pro).
  - `workspace_state.set_connection` só **liga e desliga um registro**; não há integração real.
  - `POST /api/assist/reply` já gera uma resposta com o modelo `reply`.
  - `watch.py` tem o aviso `whatsapp_missing`.
  - A tela `web/src/pages/Conversations.tsx` usa conversas de demonstração.

## 3. Opções comparadas

| Opção | Como a empresa conecta | Quem paga a Meta | Custo extra além da Meta | Cadastro self-serve de muitas empresas | Coexistência | Principal contra |
|---|---|---|---|---|---|---|
| **A. Cloud API direto, Mira como Tech Provider** | Embedded Signup v4 dentro da Mira (ou Hosted ES) | **O cliente**, com a forma de pagamento dele; fatura em BRL se "Sold-To" Brasil | **Nenhum por mensagem**, só a infraestrutura da Mira | Sim: 10 por 7 dias, depois 200 por 7 dias com verificações | Sim | Verificações e App Review para a Mira; o cliente precisa cadastrar pagamento na Meta |
| **B. Tech Provider + Solution Partner (Multi-Partner Solution)** | Igual à A | O Solution Partner (crédito compartilhado); a Mira repassa | Pelo contrato do parceiro (**a confirmar**) | Sim | Sim | Mais um contrato e fornecedor; a Mira assume risco de crédito |
| **C. Twilio (Tech Provider Program)** | Embedded Signup do app da Mira ligado à Twilio, uma subconta por cliente | Twilio, que a Mira paga | US$ 0,005 por mensagem **enviada ou recebida** (≈ R$ 0,026) | Sim | a confirmar | A taxa dos dois lados quase dobra o custo de atender |
| **D. Bird** | Painel ou CLI da Bird | Bird (saldo da organização) | US$ 0,005 por mensagem enviada (≈ R$ 0,026) + plano de US$ 0 a 2.500/mês | **Fraco**: conectar número não está na API pública | Sim | Não serve para onboarding dentro da Mira |
| **E. 360dialog Partner Platform** | Onboarding pelo parceiro | 360dialog, sem acréscimo | €250 a 1.000/mês + €15 a 49 por número/mês | Sim | a confirmar | Custo fixo por número alto para um plano de R$ 97 |
| **F. Gupshup** | Programa ISV (**a confirmar**) | Gupshup | US$ 0,001 por mensagem enviada (≈ R$ 0,005) | provável (**a confirmar**) | a confirmar | Condições de ISV e suporte no Brasil a confirmar |
| **G. Zenvia / Blip** | Plataforma completa da empresa | Plataforma | sob consulta | Feitas para a empresa final, não para embutir (**a confirmar**) | a confirmar | Concorrem com a Mira; preço não é público |
| **H. APIs não oficiais** | Escanear o QR do WhatsApp Web | Não há | baixo | não se aplica | não se aplica | **Proibidas pelos Termos**; risco de banir o número do cliente. **Descartar** |

## 4. Recomendação para a Mira

### MVP, de 0 a 3 meses: opção A + coexistência

1. **A Mira vira Tech Provider e usa a Cloud API direto** (confiança alta).
   - **Por quê:** é o único caminho sem taxa por mensagem.
   - O código atual já fala a Cloud API, então reaproveita webhook, assinatura, janela de 24 h, outbox e templates.
   - Não prende a Mira a nenhum intermediário, e a Meta já fatura em BRL no Brasil desde jul/2026.
2. **Conexão pelo Embedded Signup v4 dentro da tela Conexões**, com duas escolhas em linguagem simples:
   - **"Usar o número que já está no meu WhatsApp Business"** (coexistência, a opção padrão);
   - **"Usar um número novo só para atendimento"**.
   - **Por quê:** a pequena empresa brasileira não larga o app. Na coexistência, o dono continua respondendo pelo celular e a Mira vê essas respostas (`smb_message_echoes`) e sai da frente.
3. **O cliente paga a Meta direto.** A Mira explica e acompanha o custo (confiança média; testar a fricção com clientes).
   - A Mira mostra "a Meta deve cobrar ~R$ X este mês", usando o `pricing` dos webhooks de status.
   - Quando falta forma de pagamento, a Mira avisa com um botão que leva ao WhatsApp Manager.
   - **Por quê:** a Mira não financia mensagem nem cobra por algo que não controla. O plano de R$ 97 cobre a IA e a plataforma.
4. **Nada de taxa por mensagem de intermediário no preço atual** (confiança média-alta). Em um restaurante com 7.500 respostas por mês, Twilio ou Bird somariam ≈ R$ 230 a 425/mês (seção 6). A opção B fica como plano B, caso a Mira queira vender "mensagens inclusas".
5. **Escreva para gastar pouco** (confiança média):
   - **uma resposta, um balão**, porque a Meta cobra cada mensagem;
   - utilidade sem nenhum tom promocional, para não virar marketing;
   - marketing só com opt-in e com o custo mostrado antes;
   - sugerir **anúncios de clique para o WhatsApp**, que abrem até 7 dias de janela grátis.
6. **Corrigir já:** `WHATSAPP_API_VERSION` de v20.0 (expirada) para v26.0, e assinatura do webhook **obrigatória** em produção (confiança alta).
7. **Conformidade como produto** (confiança alta):
   - registrar opt-in;
   - entender "SAIR" ou "PARAR" e respeitar;
   - deixar um caminho para humano sempre visível;
   - só templates de utilidade em pt_BR no início;
   - **nenhum aprendizado entre clientes a partir de conversas do WhatsApp**;
   - a conversa dono↔Mira continua **no app (PWA)**, não num número de WhatsApp da Mira, para não parecer "assistente de IA de uso geral".

### Escala, de 3 a 12 meses

- Concluir **Access Verification**, que libera 200 clientes por 7 dias, e pedir o upgrade para **Tech Partner**.
- Ligar a **API de pagamentos Brasil** (`order_details` com Pix e boleto) aos gateways que a Mira vai integrar. Essa integração é assunto de outro documento.
- Avaliar a **Marketing Messages API**, para campanhas com teto de preço por mensagem.
- Avaliar o **armazenamento local "BR"** da Cloud API para clientes de saúde ou regulados.
- Considerar a **Calling API**, para voz, mais tarde.
- Reavaliar a opção B só se a Mira quiser cobrar tudo numa conta só. Negociar então um parceiro sem taxa por mensagem, como a 360dialog (por número) ou a Gupshup (US$ 0,001).

## 5. Como implementar na Mira

### Fase 0: preparo (sem tela nova)

1. Em `app/core/config.py` e `.env.example`: trocar o padrão `whatsapp_api_version` para `v26.0` e adicionar:
   - `META_APP_ID`;
   - `META_ES_CONFIG_ID` (configuração do Facebook Login for Business);
   - `WHATSAPP_TOKEN_KEY` (chave para cifrar os tokens).
   Reaproveitar `WHATSAPP_APP_SECRET` como segredo do app e `WHATSAPP_VERIFY_TOKEN`. Em produção, forçar `WHATSAPP_REQUIRE_SIGNATURE=true`.
2. Em `requirements.txt`: adicionar `cryptography` (Fernet) para cifrar o business token guardado no banco. Nunca registrar tokens no log; `_sanitize_for_log` já ajuda.
3. Atualizar `docs/WHATSAPP_REAL_SETUP.md` (de um número só para multiempresa) e `docs/MIRA_PRODUCT.md` §9, com os novos endpoints.

### Fase 1: conectar o número de cada empresa

**Dados.** Nova tabela `whatsapp_accounts`, criada em `app/models/whatsapp_account.py` com a migração `alembic/versions/0024_whatsapp_accounts.py`:

| Campo | Observação |
|---|---|
| `id` | |
| `workspace_id` | FK, único no MVP (um número por empresa) |
| `waba_id` | |
| `phone_number_id` | único |
| `display_phone_number` | |
| `verified_name` | |
| `business_portfolio_id` | |
| `mode` | `coexistence` ou `cloud_only` |
| `status` | `connecting`, `connected`, `restricted`, `disconnected` ou `error` |
| `token_ciphertext` | token cifrado |
| `quality_rating` | |
| `messaging_limit` | |
| `payment_ok` | nulo, verdadeiro ou falso |
| `last_webhook_at` | |
| `connected_at` / `disconnected_at` | |
| `created_at` / `updated_at` | |

**Serviços.**

- `app/services/whatsapp_service.py` vira um cliente **por conta**, `CloudApiClient(account)`. Mantém mock e trava de envio real e ganha:
  - `send_text`, `send_template`, `send_interactive`;
  - `mark_read`;
  - `get_media` (áudio, foto e PDF que o cliente final manda);
  - `create_template`, `list_templates`;
  - `phone_info`;
  - `subscribe_app`, `register`.
- Novo `app/services/business/whatsapp_connect.py`, função `complete_signup(account, code, waba_id, phone_number_id, mode)`:
  1. troca o código na hora (o código vale 30 s);
  2. cifra e salva o token;
  3. lê os dados do número;
  4. assina os webhooks (`subscribed_apps`);
  5. registra o número só se `cloud_only`;
  6. na coexistência, dispara a sincronização de contatos e histórico (endpoint exato **a confirmar** na doc de coexistência);
  7. marca o `Connection` "whatsapp" como conectado, registra o fato do cérebro (`CONNECT_FACTS` já existe) e grava no histórico.
- `app/services/business/workspace_state.py` muda: `PUT /connections/whatsapp` passa a só ajustar a **permissão** (Só ler / Sugerir / Agir com aprovação / Agir sozinha). Ligar de verdade só pelo fluxo da Meta.

**Endpoints novos** em `app/api/whatsapp.py`, com prefixo `/api` e mensagens de erro em pt-BR:

| Método e rota | Corpo | Resposta | Regras |
|---|---|---|---|
| `GET /whatsapp/signup-config` | Nenhum | `{ appId, configId, graphVersion }` | Nenhum segredo |
| `POST /whatsapp/connect` | `{ code, wabaId, phoneNumberId, mode }` | `{ status, number, name, mode }` | 402 sem Pro; 409 se já conectado; 502 se a Meta falhar |
| `GET /whatsapp/status` | Nenhum | `{ connected, number, name, mode, quality, messagingLimit, paymentOk, lastWebhookAt }` | |
| `POST /whatsapp/disconnect` | Nenhum | 204 | Cancela a assinatura. Na coexistência, explica como desconectar pelo app |
| `GET /whatsapp/usage?month=AAAA-MM` | Nenhum | `{ byCategory: [{category, delivered, billable, estimatedBrl}], freeServiceLeft }` | Usa a tabela da Meta com data de vigência |
| `GET /whatsapp/link` | Nenhum | `{ waMe, qrUrl }` | Link `wa.me` e QR (`message_qrdls`) para site e cardápio |

**Front.**

- Em `web/src/pages/Connectors.tsx`, o cartão do WhatsApp abre a folha (`Sheet`) com as duas opções, uma frase do que a Mira fará e outra dizendo que "a Meta cobra por mensagem, e eu te mostro quanto".
- O botão "Conectar com a Meta":
  1. carrega o JS SDK (`connect.facebook.net`);
  2. chama `FB.login({ config_id, response_type: 'code', override_default_response_type: true, extras: { setup: {} } })`. Os `extras` específicos de coexistência estão **a confirmar** na doc do v4;
  3. ouve o evento `WA_EMBEDDED_SIGNUP`;
  4. envia tudo para `POST /api/whatsapp/connect`.
- Depois de conectar, aparece uma linha de estado: "Conectado: +55 11 9xxxx-xxxx · Nome verificado".
- Também mexer em `web/src/lib/api.ts`, `web/src/lib/types.ts`, `web/src/lib/store.tsx` e nos testes `Connectors.test.tsx`.
- Logo oficial sem alteração em `web/public/brands/whatsapp.svg`, nunca junto do logo da Mira.

### Fase 2: conversas reais e resposta da Mira

1. **Webhook multiempresa** em `app/api/webhook.py`:
   - ler `entry[].changes[].value.metadata.phone_number_id`, achar a `whatsapp_accounts` e daí o `workspace_id`; número desconhecido gera log e resposta 200;
   - responder 200 rápido e processar fora da requisição. O padrão de claim e lease já desenhado está em `docs/INBOUND_PROCESSING_CLAIM_DESIGN.md`;
   - manter o fluxo antigo de lembretes atrás de uma flag.
2. **Campos assinados no app da Meta:** `messages` (que inclui `statuses` com `pricing`), `smb_message_echoes`, `smb_app_state_sync`, `history`, `account_update`, `message_template_status_update`, `template_category_update`, `message_template_quality_update` e `phone_number_name_update`.
3. **Persistência:** `inbound_messages` (já é por empresa e evita duplicata por `provider_message_id`), mais `contacts`. Uma tabela nova, `customer_threads`, guarda por conversa:
   - `workspace_id`, `contact_id`;
   - `control` (`mira` ou `human`) e `human_until`;
   - `last_inbound_at`, que dá a janela de 24 h;
   - `unread`.
4. **Resposta:** um novo `app/services/business/customer_agent.py` reaproveita o prompt de `assist.py`.
   - Antes de tudo, palavras de saída ("SAIR", "PARAR", "CANCELAR") vão para `opt_out_log` e geram confirmação.
   - O que acontece depende da permissão:
     - **Só ler**: não responde;
     - **Sugerir** ou **Agir com aprovação**: cria um rascunho para o dono;
     - **Agir sozinha**: envia.
   - Dentro da janela, responde com texto livre em **um balão**. Fora da janela, só template.
   - Assunto fora da empresa, ou pedido de "falar com alguém", vira transferência para humano e aviso ao dono.
   - Um eco do app (o dono respondeu pelo celular) põe a conversa em `human` por N horas.
5. **Telas:** `web/src/pages/Conversations.tsx` mostra conversas reais quando o WhatsApp está conectado, com o seletor Mira/Você e o estado da janela ("Pode responder até 14:32" ou "Fora das 24 h: só mensagens aprovadas"). O simulador aparece só sem WhatsApp.
6. **Áudio do cliente final:** a Cloud API entrega o áudio como mídia. A transcrição precisa de um serviço de fala para texto, porque a referência da API Claude não mostra entrada de áudio (**a confirmar** em outro documento).

### Fase 3: templates, rotinas e cobrança

1. Ao conectar, a Mira cria nos **templates da própria conta do cliente** (`POST /<WABA_ID>/message_templates`) um kit pt_BR **de utilidade**:
   - `lembrete_pagamento`
   - `confirmacao_horario`
   - `pedido_confirmado`
   - `retorno_atendimento`
   Cada um sem linguagem promocional, guardado em `message_templates` (a tabela já existe) e atualizado pelos webhooks de status e categoria. A montagem de componentes usa `provider_template_component_builder.py` e `template_guard.py`.
2. **Rotinas** (hoje nada as executa): job no `app/services/scheduler_service.py`. Exemplo: "cobrar dia 5/10/30 de cada cliente".
   1. Monta o template com nome, valor, vencimento e link ou Pix do gateway.
   2. Passa pelos guards de consentimento, opt-out e política de canal.
   3. Coloca na outbox, que reenvia com backoff.
   4. Respeita o limite de envio do portfólio.
3. **Mais tarde:** `order_details` com Pix e boleto, para o cliente pagar dentro do WhatsApp.

### Fase 4: custos e avisos

1. Nova tabela `whatsapp_usage_daily`, com `workspace_id`, `day`, `category`, `delivered`, `billable` e `est_brl`, alimentada pelo `pricing` dos webhooks de status (`billable`, `category`, `type`). Tabela de preços com data de vigência em `app/services/business/whatsapp_rates.py`.
2. Avisos novos em `app/services/business/watch.py`, cada um com uma ação:
   - `whatsapp_payment_missing`: "Falta cadastrar a forma de pagamento na Meta" (o código de erro exato está **a confirmar**);
   - `whatsapp_free_tier_ending`: "Já usamos 900 das 1.000 mensagens grátis do mês";
   - `whatsapp_quality_low`;
   - `whatsapp_template_rejected`;
   - `whatsapp_disconnected` (coexistência inativa por uns 14 dias).
3. Em `app/api/account.py`: exportar os dados do WhatsApp sem o token, e, ao apagar a conta, cancelar a assinatura dos webhooks e apagar as mensagens.
4. Em `web/src/pages/Privacy.tsx`: dizer que a Meta (WhatsApp) e a Anthropic tratam dados para a Mira funcionar e que **conversas do WhatsApp não treinam a Mira para outros clientes**.

### Fase 5: escala

- Access Verification e Tech Partner.
- `order_details` (Pix e boleto).
- Marketing Messages API, com teto de preço.
- Armazenamento local BR.
- Painel interno de qualidade por número.
- Calling API.

**Testes em todas as fases:**
- `app/tests/test_whatsapp_connect.py` (Graph API simulada com httpx, troca de código, assinatura de webhook);
- `app/tests/test_webhook_multitenant.py` (roteamento por `phone_number_id`, duplicatas, eco da coexistência);
- `web/src/pages/Connectors.test.tsx` e `Conversations.test.tsx`.

## 6. Custos e riscos

### 6.1 Quanto a Meta cobra do cliente (opção A, tabela de 1/10/2026)

Premissas abaixo são **exemplos**, não médias de mercado.

| Perfil | Volume do mês | Conta da Meta |
|---|---|---|
| Salão pequeno | 300 atendimentos × 4 respostas = 1.200 mensagens de serviço (1.000 grátis + 200 × R$ 0,035 = R$ 7,00), mais 300 lembretes de utilidade (R$ 10,50) | **≈ R$ 17,50** |
| Restaurante com delivery | 1.500 atendimentos × 5 respostas = 7.500 de serviço (6.500 × R$ 0,035 = R$ 227,50), mais 1.500 confirmações de pedido (R$ 52,50) | **≈ R$ 280,00** |
| Escola com mensalidade | 400 lembretes de cobrança (R$ 14,00) e 600 respostas (dentro das 1.000 grátis) | **≈ R$ 14,00** |
| Campanha de marketing | 1.000 contatos com opt-in × R$ 0,3217 | **≈ R$ 321,70** |

### 6.2 Quanto um intermediário somaria (só a taxa dele, além da Meta)

| Perfil | Twilio (US$ 0,005 enviada e recebida) | Bird (US$ 0,005 enviada) | Gupshup (US$ 0,001 enviada) | 360dialog |
|---|---|---|---|---|
| Salão (1.500 enviadas, ~1.200 recebidas) | ≈ US$ 13,50 ≈ **R$ 69** | ≈ US$ 7,50 ≈ **R$ 39** + plano | ≈ US$ 1,50 ≈ **R$ 8** | €15 a 49 por número/mês + €250 a 1.000/mês de plataforma |
| Restaurante (9.000 enviadas, ~7.500 recebidas) | ≈ US$ 82,50 ≈ **R$ 425** | ≈ US$ 45 ≈ **R$ 232** + plano | ≈ US$ 9 ≈ **R$ 46** | idem |

### 6.3 IA por resposta: estimativa para comparar

Os preços vêm da referência da API Claude (2026-11-08): Sonnet 5.5 a US$ 2 / US$ 10 por milhão de tokens, com leitura de cache a US$ 0,20; Haiku 5.5 a US$ 0,10 / US$ 0,50.

**Premissas:** 6.000 tokens fixos em cache, 1.500 tokens novos e 250 tokens de saída por resposta.

- **Sonnet 5.5:** ≈ US$ 0,0067 ≈ **R$ 0,034 por resposta**, o mesmo que uma mensagem de serviço da Meta. No restaurante (7.500 respostas) dá ≈ R$ 259/mês.
- **Haiku 5.5:** ≈ US$ 0,0009 a 0,0012 ≈ **R$ 0,005 a 0,006 por resposta**. No restaurante dá ≈ R$ 34 a 47/mês. O tokenizador do Haiku conta uns 30% a mais.
- **Conclusão para o plano de R$ 97:** mandar respostas simples para o modelo rápido e limitar atendimentos por plano. O detalhe fica no documento de custos de IA.
- **Para comparar:** a própria Meta estima o Meta Business Agent em 4 a 5 centavos de dólar por mensagem (≈ R$ 0,21 a 0,26). Mesmo somando Meta e IA, a Mira fica abaixo.

### 6.4 Riscos

| Risco | Impacto | Como reduzir |
|---|---|---|
| Verificação da empresa da Mira e App Review demorarem ou serem negados | Sem clientes reais | Começar já. Vídeos curtos (envio e criação de template), política de privacidade publicada, número de teste |
| Limite de 10 clientes novos por 7 dias até a Access Verification | Freia o lançamento | Fazer as três verificações antes da campanha de lançamento; fila de espera na Mira |
| Cliente sem forma de pagamento na Meta | Desde 1/10/2026, a Meta **para de entregar mensagens de serviço** cobradas | Checagem no onboarding, aviso `whatsapp_payment_missing` e guia em 2 toques |
| Template de utilidade virar marketing | Custo 9× maior (R$ 0,3217 contra R$ 0,035) e restrições | Kit de templates neutros revisado; tratar o webhook `template_category_update` |
| Qualidade baixa ou denúncias de spam | Restrições e bloqueio do número do cliente | Opt-in registrado, opt-out automático, nada de envio em massa sem consentimento, frequência controlada |
| Coexistência desconectar (14 dias sem abrir o app) | Mira para de atender | Aviso `whatsapp_disconnected` e lembrete ao dono |
| Termos §4.7 (IA e dados) mal interpretados | Suspensão da plataforma | Rede Mira sem dados do WhatsApp; parecer jurídico; IA sempre restrita ao assunto da empresa |
| Caso CADE e mudanças de regra para IA | Regras e preços podem mudar | Acompanhar o caso; a Mira não é "assistente de uso geral" |
| Meta muda preços a cada trimestre | Margem e estimativas | Tabela de preços com data de vigência; revisar em 1/1, 1/4, 1/7 e 1/10 |
| Versão da Graph API expirar de novo | Envio para de funcionar | Versão configurável e alerta 3 meses antes do fim (v25.0 vai até 29/7/2028) |
| Vazamento de tokens dos clientes | Acesso às contas do WhatsApp | Token cifrado no banco, segredo fora do Git, nada de token no log, rotação **a confirmar** |
| LGPD: a Mira opera dados pessoais em nome de cada empresa | Responsabilidade solidária e multas | Contrato de operador (DPA) com cada cliente; base legal e consentimento registrados; cláusulas-padrão da ANPD (Res. CD/ANPD nº 19/2024) para a transferência internacional à Meta e à Anthropic |
| Cobrança abusiva | Reclamações e Procon | Textos de cobrança respeitando o CDC art. 42 (sem constranger nem ameaçar); horário e frequência moderados |

## 7. O que o Luiz precisa providenciar

1. **Empresa da Mira com CNPJ ativo** e documentos para a **verificação no Meta Business**: contrato social ou cartão CNPJ, comprovante de endereço, domínio e e-mail profissional no domínio. Lista exata **a confirmar** no Meta Business Suite.
2. **Portfólio empresarial da Meta** da Mira (business.facebook.com) com 2 administradores e autenticação em dois fatores.
3. **App de desenvolvedor da Meta** do tipo empresa, com:
   - o caso de uso **WhatsApp**;
   - **Facebook Login for Business** com uma *configuração* de Embedded Signup (gera o `config_id`);
   - ícone sem logo da Meta ou do WhatsApp (exigência citada pela Twilio).
4. **Páginas públicas no domínio da Mira:**
   - Política de Privacidade;
   - Termos de Uso;
   - instruções de exclusão de dados.
   Tudo revisado por advogado, porque o App Review exige.
5. **App Review:** gravar 2 vídeos (uma mensagem enviada pelo app chegando no WhatsApp, e a criação de um template) e pedir **acesso avançado** a `whatsapp_business_messaging` e `whatsapp_business_management`. Depois disso, a **Access Verification** de Tech Provider.
6. **Um chip (número de teste)** só da Mira e uma **forma de pagamento** no portfólio da Mira para os testes.
7. **Hospedagem com HTTPS público** para o webhook. Uma única URL de callback serve para todos os clientes.
8. **Segredos** guardados fora do Git:
   - `META_APP_ID`;
   - App Secret (`WHATSAPP_APP_SECRET`);
   - `META_ES_CONFIG_ID`;
   - `WHATSAPP_VERIFY_TOKEN`;
   - `WHATSAPP_TOKEN_KEY`.
9. **Jurídico:**
   - modelo de DPA (Mira como operadora);
   - parecer sobre a seção 4.7 dos Termos da Meta (IA e uso de dados);
   - Termos da Mira dizendo que **o cliente paga a Meta direto** pelas mensagens.
10. **Só se escolher a opção B:** contrato com um Solution Partner (360dialog, Gupshup ou outro) e criação da Multi-Partner Solution.

## 8. Perguntas em aberto

1. Quais são os `extras` exatos do `FB.login` no Embedded Signup **v4** para abrir direto o fluxo de coexistência (`featureType`)?
2. Coexistência no Brasil: a Meta não lista países. Confirmar com um número real.
3. Na conta Meta do cliente brasileiro, que formas de pagamento valem (cartão, Pix, boleto)? A doc cita Visa e Mastercard desde 8/9/2026 e linha de crédito para elegíveis. Qual erro avisa a falta de pagamento?
4. O business token do Tech Provider expira? Como rodar ou renovar?
5. Clientes sem site podem informar Instagram ou Google Maps no Embedded Signup?
6. A Meta concorda que guardar fatos de conversas do WhatsApp no cérebro **da própria empresa** é "uso exclusivo", e não "melhorar modelo"? Precisa de parecer.
7. Como termina o caso CADE, e haverá cobrança especial para IA de atendimento?
8. Preços e condições de ISV de Gupshup, Zenvia, Blip, Infobip e Sinch.
9. O armazenamento local "BR" da Cloud API está disponível para todos os números?
10. Que serviço de fala para texto usar para os áudios dos clientes finais?
11. A Mira deve ter **um número próprio** para avisar donos (utilidade a R$ 0,035 cada) ou só push no app e e-mail?
12. O motor antigo de lembretes (um número só) continua ativo ou vira legado?

## 9. Fontes

Todas acessadas em **2026-11-08**.

**Meta e WhatsApp (oficiais)**
- Meta — *Pricing on the WhatsApp Business Platform*: https://developers.facebook.com/docs/whatsapp/pricing/
- Meta — *Rate cards* (PDF "BRL rates and volume tiers effective October 1, 2026" e o equivalente em USD, baixados pela seção *Rate cards and volume tiers*): https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing#rate-cards-and-volume-tiers
- Meta — *Non-template messages pricing*: https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/non-template-messages
- Meta — *AI Providers pricing*: https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/ai-providers
- Meta — *Get started for Tech Providers*: https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-tech-providers
- Meta — *Solution providers overview*: https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/overview
- Meta — *Multi-Partner Solutions*: https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/multi-partner-solutions
- Meta — *Embedded Signup overview*: https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/overview
- Meta — *Embedded Signup implementation*: https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/implementation
- Meta — *Onboarding customers as a Tech Provider*: https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-customers-as-a-tech-provider
- Meta — *Hosted Embedded Signup*: https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/hosted-es
- Meta — *Website optional*: https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/website-optional
- Meta — *Onboarding WhatsApp Business app users (coexistence)*: https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-business-app-users
- Meta — *Messaging limits*: https://developers.facebook.com/documentation/business-messaging/whatsapp/messaging-limits
- Meta — *Upcoming messaging limits changes*: https://developers.facebook.com/documentation/business-messaging/whatsapp/upcoming-messaging-limits-changes
- Meta — *Template categorization*: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/template-categorization
- Meta — *Per-user marketing template limits*: https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/marketing-templates/per-user-limits
- Meta — *Payments API Brazil overview*: https://developers.facebook.com/documentation/business-messaging/whatsapp/payments/payments-br/overview
- Meta — *Cloud API Local Storage*: https://developers.facebook.com/documentation/business-messaging/whatsapp/local-storage
- Meta — *QR Codes and Short Links*: https://developers.facebook.com/documentation/business-messaging/whatsapp/qr-codes
- Meta — *Graph API versions (changelog)*: https://developers.facebook.com/docs/graph-api/changelog/versions/
- Meta — *Índice da documentação (llms.txt)*: https://developers.facebook.com/documentation/business-messaging/whatsapp/llms.txt
- WhatsApp — *Política do WhatsApp Business* (pt-BR, atualizada em 23/9/2026): https://whatsappbusiness.com/pt-br/policy/
- Meta — *Termos da Meta para a Plataforma WhatsApp Business* (atualizados em 23/9/2026): https://www.facebook.com/legal/Meta-Terms-for-WhatsApp-Business-Platform
- WhatsApp — *Termos de Serviço*: https://www.whatsapp.com/legal/terms-of-service
- WhatsApp — *Preços da plataforma* (página comercial pt-BR, com texto desatualizado): https://whatsappbusiness.com/pt-br/products/platform-pricing/
- Meta — *Diretrizes da marca WhatsApp* (pt-BR): https://www.meta.com/pt-br/brand/resources/whatsapp/whatsapp-brand/
- WhatsApp Help Center — *How to use click to chat*: https://faq.whatsapp.com/5913398998672934

**Provedores**
- Bird — *WhatsApp pricing (Brasil)*: https://bird.com/pricing/whatsapp/br
- Bird — *WhatsApp numbers (docs)*: https://bird.com/docs/guides/whatsapp/numbers/overview
- Bird — *WhatsApp coexistence (docs)*: https://bird.com/docs/guides/whatsapp/coexistence
- Twilio — *WhatsApp pricing*: https://www.twilio.com/en-us/whatsapp/pricing
- Twilio — *Tech Provider Program FAQ*: https://www.twilio.com/docs/whatsapp/isv/tech-provider-program/faq
- Twilio — *Register WhatsApp senders (ISVs)*: https://www.twilio.com/docs/whatsapp/isv/register-senders
- 360dialog — *Pricing*: https://360dialog.com/pricing
- Gupshup — *WhatsApp pricing (self-serve)*: https://www.gupshup.ai/channels/self-serve/whatsapp/pricing
- Zenvia — *As novas regras de cobrança do WhatsApp Business em 2026*: https://zenvia.com/novas-regras-cobranca-whatsapp-2026/

**Análises e notícias (terceiros)**
- VecTalk — *WhatsApp Business API Pricing in Brazil (2026)*: https://vectalk.com.br/blog/en/whatsapp-api-pricing-brazil/
- CRMiner — *WhatsApp Business API pricing in Brazil changed in October 2026*: https://www.crminer.com.br/en/blog/whatsapp-business-api-cobranca-outubro-2026
- YCloud — *Atualização de preços a partir de 1º de outubro de 2026*: https://www.ycloud.com/pt/blog/whatsapp-api-message-pricing-update-effective-october-1-2026
- AiSensy — *Preços do WhatsApp em outubro de 2026*: https://m.aisensy.com/blog/pt/atualizacao-preco-whatsapp-api-outubro-2026/
- Chakra — *WhatsApp Coexistence: Now Available Globally*: https://chakrahq.com/article/whatsapp-coexistence-live-eu-uk-europe-whatsapp-business-for-api-live/
- Mercado & Consumo — *Cade mantém medida preventiva que obriga Meta a permitir chatbots de IA no WhatsApp* (4/3/2026): https://mercadoeconsumo.com.br/04/03/2026/noticias/cade-mantem-medida-preventiva-que-obriga-meta-a-permitir-chatbots-de-ia-no-whatsapp/
- MacMagazine — *Tribunal do Cade mantém liminar contra termos de IA do WhatsApp no Brasil* (4/3/2026): https://macmagazine.com.br/post/2026/03/04/tribunal-do-cade-mantem-liminar-contra-termos-de-ia-do-whatsapp-no-brasil/
- Mercado & Consumo — *Cade mantém multa diária contra a Meta* (23/4/2026): https://mercadoeconsumo.com.br/23/04/2026/noticias/cade-mantem-multa-diaria-contra-a-meta-no-caso-envolvendo-uso-de-chatbots-de-ia-no-whatsapp/amp/

**Leis e regulação (Brasil)**
- Lei nº 13.709/2018 (LGPD): https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm
- Lei nº 8.078/1990 (CDC), art. 42: https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm
- ANPD — Resolução CD/ANPD nº 19/2024 (transferência internacional): https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd/resolucao-cd-anpd-no-19-de-23-de-agosto-de-2024

**IA (referência de preços dos modelos)**
- Anthropic — *Pricing* (referência local da skill claude-api, `shared/models.md`): https://platform.claude.com/docs/en/about-claude/pricing.md
