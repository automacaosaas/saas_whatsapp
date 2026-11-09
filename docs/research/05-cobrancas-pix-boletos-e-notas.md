# Cobranças (Pix, boleto, Pix Automático) e notas fiscais — pesquisa para a Mira

Pesquisa 05 · tema `cobrancas-notas` · fontes acessadas em **2026-11-08** · rascunho para decisão do Luiz.
Convenção: todo número vem com fonte e data; o que não consegui confirmar está marcado **(a confirmar)**.
Documento irmão: `docs/research/04-whatsapp-business.md` (custos e regras do WhatsApp).

---

## Resumo

1. A Mira não deve guardar dinheiro: quem emite Pix e boleto e recebe é um provedor autorizado pelo Banco Central. A Mira combina com o dono, lembra o cliente pelo WhatsApp e **dá baixa sozinha** quando o provedor avisa que o pagamento caiu (webhook).
2. Recomendação: **Asaas** como provedor principal (boleto e Pix por R$ 1,99 por cobrança paga, Pix Automático e assinaturas pela API, multa e juros nativos, webhooks, subcontas para SaaS e NFS-e a R$ 0,49). **Mercado Pago** como segunda opção (botão "Conectar" por OAuth, Pix a 0,99%) e **Efí** como terceira.
3. **Stripe** não serve de base para empresas brasileiras (Pix só para convidados, sem Pix Automático no Brasil, Pix proibido para serviços médicos e bares). A **Cakto** é feita para produto digital: não tem boleto e cobra mais.
4. O "combinado" de cada cliente (valor, dia 5, 10 ou 30, forma de pagamento, lembretes) fica na Mira. A cobrança de cada mês é criada no provedor alguns dias antes do vencimento, dentro da janela do Pix Automático (de 10 a 2 dias antes).
5. A régua de lembretes segue o CDC: sem ameaça nem exposição, multa de no máximo 2%, empresa identificada com CNPJ e **nunca cobrar quem já pagou** (cobrança indevida dá direito à devolução em dobro).
6. Notas: o XML da NF-e se lê sem IA (exato e grátis). PDF ou foto se lê com Claude (Haiku 5.5, estimativa abaixo de 0,1 centavo de dólar por página) e validação automática. Desde 01/11/2026, ME e EPP do Simples emitem NFS-e no padrão nacional.
7. O motor antigo do repositório fala direto com a WhatsApp Cloud API da Meta e já tem evento `payment_due`, regras de lembrete, fila com idempotência e opt-out. Não tem gateway, valor em dinheiro, CPF/CNPJ nem baixa. Reaproveita-se a mensageria; o lado do dinheiro é novo.

---

## O que existe hoje no mercado

### 1. Como as pequenas empresas cobram no Brasil (nov/2026)

- **Pix** é o meio dominante. Na base do próprio Asaas, o Pix respondeu por 64% da quantidade de pagamentos em 2026 (dados até set/2026, divulgados pelo Asaas; via busca).
- **Boleto** continua forte para mensalidades e B2B. O dinheiro cai em 1 a 3 dias úteis (Mercado Pago: "até 3 dias"; Stripe: confirmação "typically on the next business day").
- **Boleto híbrido** (boleto com QR Code Pix): Efí chama de **Bolix** (R$ 3,45 por pago) e iugu de **Bolepix**.
- **Pix com vencimento (`cobv`)**: cobrança Pix com data de vencimento, multa, juros e desconto, prevista no padrão de API Pix do BCB. A Efí expõe `PUT /v2/cobv/:txid` (doc Efí, 2026-11-08).
- **Pix Automático** (desde **16/06/2025**): o cliente autoriza uma vez no app do banco e os débitos seguintes acontecem sozinhos. Substitui débito automático e cartão recorrente para quem não tem cartão. Regras na seção 3.
- **Cartão recorrente**: assinaturas com cobrança automática no cartão salvo.
- **Régua de cobrança pronta** (lembretes antes e depois do vencimento) já vem nos gateways. Exemplo Asaas: WhatsApp R$ 0,55 por notificação, e-mail e SMS R$ 0,99 por pacote, robô de voz R$ 0,55, carta R$ 2,91 e negativação no Serasa R$ 9,90 (asaas.com/precos-e-taxas, 2026-11-08).
- **O que os gateways não fazem**: conversar como gente, conhecer o negócio, decidir junto com o dono ("esse cliente sempre paga dia 12, quer mudar o vencimento dele?"). Também não juntam cobrança, contas a pagar e notas num lugar só. **Esse é o espaço da Mira.**

### 2. Quem é quem

| Grupo | Exemplos | Papel para a Mira |
|---|---|---|
| Gateways / instituições de pagamento | Asaas, Mercado Pago, Efí, Pagar.me (Stone), iugu, Stripe, Cakto | Emitem Pix e boleto, recebem o dinheiro na conta da empresa e avisam por webhook |
| APIs fiscais | Focus NFe, NFE.io, PlugNotas (TecnoSpeed), Nota Gateway (ex-eNotas), Cakto NFS-e, Asaas NFS-e | Emitem e recebem notas (NF-e, NFC-e, NFS-e) com o certificado da empresa |
| Governo | Emissor Nacional da NFS-e (grátis), SEFAZ (Distribuição DF-e) | Emissão oficial de NFS-e e download das NF-e emitidas contra o CNPJ |
| ERPs / gestão | Conta Azul, Omie, Bling, Tiny (Olist ERP) | Onde muitas empresas lançam vendas, contas a receber e notas. A Mira registra lá quando o dono usar |
| Contador | e-mail, portal do escritório | Recebe o pacote mensal de XML e PDF |

### 3. Pix Automático — regras oficiais

Fontes: Resolução BCB nº 402/2024 e Instrução Normativa BCB nº 436/2023, no texto reproduzido por lex.com.br (o portal do BCB não abriu na leitura automática). Ambas podem ter sido alteradas por normas posteriores, então **confirme a versão vigente (a confirmar)**.

- **Início:** 16/06/2025 (Res. 402/2024, art. 2º, I).
- **Quem pode cobrar:** só pessoa jurídica com CNPJ ativo (art. 11-T, § 1º). Oferecer ao recebedor é facultativo para o banco (art. 11-T). O Asaas exige **CNPJ ativo há pelo menos 6 meses** (FAQ Asaas). **MEI recém-aberto não usa.**
- **Pagador:** autoriza uma vez, define um **valor máximo por transação** (art. 11-U, V, b) e pode **cancelar a qualquer momento** (art. 11-Q, § 1º, IV). Todo banco com conta transacional tem de oferecer o Pix Automático ao pagador (art. 11-S).
- **Janela de envio:** a instrução de pagamento vai **entre 2 e 10 dias corridos antes** da data de liquidação (IN 436/2023, art. 4º, § 1º).
- **Falhou?** O banco do pagador tenta entre 0h e 8h e, se não conseguir, de novo entre 18h e 21h do mesmo dia (art. 6º). Depois disso, o recebedor pode reenviar por até **7 dias corridos**, em no máximo **3 datas**, com o mesmo valor (art. 6º, §§ 5º a 8º). O Asaas chama isso de `ALLOW_THREE_IN_SEVEN_DAYS` e a Efí de `PERMITE_3R_7D`, e a política é definida **na criação da autorização**.
- **Cancelamento de uma cobrança pelo pagador:** até 23h59 do dia anterior (art. 7º, I).
- **Pagou por fora?** No Asaas, se a cobrança for paga por outro meio até a véspera, "a instrução automática daquele ciclo é cancelada" e a autorização continua (FAQ Asaas).

### 4. NFS-e no padrão nacional — linha do tempo

| Data | O que muda | Fonte | Situação |
|---|---|---|---|
| 01/09/2023 | MEI passa a emitir NFS-e pelo padrão nacional (Res. CGSN nº 169/2022) | conhecimento geral | **(a confirmar)** |
| 16/01/2025 | LC 214/2025 (reforma tributária), art. 62: a partir de **01/01/2026**, o município adota o Emissor Nacional **ou** mantém sistema próprio compartilhando os dados com o **Ambiente de Dados Nacional (ADN)** | TCE-MT, Meu Contador Online e reformatributaria.com (via busca) | Há divergência de leitura: parte entende que só o compartilhamento é obrigatório. **Conferir o texto da LC (a confirmar)** |
| 01/09/2026 → 01/11/2026 | **ME e EPP do Simples Nacional** que prestam serviço devem emitir NFS-e de padrão nacional **pelo Emissor Nacional (web ou API)**. A Res. CGSN nº 191, de 04/08/2026, trocou a data de 01/09 (Res. 189/2026) para **01/11/2026** | Receita Federal, notícia de 14/08/2026 | **Em vigor hoje** |
| 01/01/2027 | Regras de CBS e IBS para optantes do Simples passam a produzir efeitos | Receita Federal, 14/08/2026 | Futuro |

O que isso significa para a Mira:
- A **API do Emissor Nacional** exige certificado ICP-Brasil **A1 ou A3** com **autenticação mútua (mTLS)**. Os XML trafegam compactados em GZip e Base64 (guia oficial das APIs v1.02, via busca).
- Pela regra vigente, **cada contribuinte usa o próprio certificado**. A Fenacon pediu procuração eletrônica em jun/2026 justamente porque isso trava a operação em escala (ofício Fenacon, via busca). Se a Mira emitir direto, terá de guardar o A1 de cada empresa. Por isso a recomendação é emitir por um provedor que guarde o certificado.
- O código do serviço no padrão nacional tem dois campos: **cTribNac (6 dígitos)** e **NBS (9 dígitos)**. Alguns municípios pedem ainda um desdobro municipal de 3 dígitos (contrato da API NFS-e da Cakto, 2026-11-08).

### 5. Notas recebidas (compras): XML, DANFE e Distribuição DF-e

- **O documento fiscal é o XML.** O DANFE (o PDF) é só a representação impressa. Toda NF-e tem uma **chave de acesso de 44 dígitos** com dígito verificador, o que permite validar o que a IA leu.
- Leiaute NF-e 4.00 (MOC; nomes de campos usuais, **conferir versão vigente**): `nfeProc` → `NFe/infNFe` (`ide`, `emit`, `dest`, `det/prod`, `total/ICMSTot/vNF`, **`cobr/dup`** com `nDup`, `dVenc` e `vDup`, ou seja, as **parcelas a pagar com vencimento**) e `protNFe` (`chNFe`, `cStat`, `nProt`). O grupo `cobr/dup` vira "contas a pagar" automaticamente.
- **Baixar sozinho as notas emitidas contra o CNPJ** (Distribuição DF-e, NT 2014.002 v1.40, jul/2026): sem manifestação, o destinatário recebe só o **resumo**. O XML completo vem depois da manifestação, e a "ciência da operação" basta, segundo relatos de usuários (ACBr). Os documentos ficam disponíveis por **até 3 meses** no Ambiente Nacional, e o leiaute já aceita **CNPJ alfanumérico**. Exige o certificado A1 da empresa.
- **CNPJ alfanumérico:** as validações da Mira não podem assumir CNPJ só com números (NT 2014.002 v1.40 trocou o tipo do campo CNPJ de "N" para "C").

### 6. Ler PDF e foto com Claude (referência oficial da API)

- **Suporte a PDF:** Opus 5.5, Sonnet 5.5 e Haiku 5.5, entre outros. Cada página vira **imagem + texto extraído**. O texto custa tipicamente de 1.500 a 3.000 tokens por página, mais o custo da imagem. Limites: até **600 páginas** por requisição (100 se a janela for menor que 1M) e **128 MB** por requisição. Não aceita PDF com senha (platform.claude.com, PDF support, 2026-11-08).
- **Imagens:** o custo cresce com a área, cerca de 1 token por quadradinho de 28×28 px. Uma imagem de 1280×720 fica perto de 1.200 tokens (skill claude-api, `cost-optimization.md`, verificar na doc de Vision).
- **Saída estruturada** (`output_config.format` com JSON Schema), que o `ai_router.py` já usa.
- **Files API**: arquivo de até 500 MB e 100 GB por organização; o conteúdo usado é cobrado como tokens de entrada. **Batch:** 50% de desconto em todos os tokens, para o que não tem ninguém esperando (skill claude-api).
- **Preços** por milhão de tokens de entrada / saída: Haiku 5.5 US$ 0,10 / 0,50 (prompt até 100 mil tokens), Sonnet 5.5 US$ 2 / 10, Opus 5.5 US$ 4 / 20, Fable 5.1 US$ 10 / 50 (skill claude-api, `models.md`).

### 7. E no nosso repositório: o que o motor antigo já faz

Fora de `app/services/business/`, o repositório tem um **motor de lembretes por WhatsApp**. Ele **não é um motor de cobrança**: não fala com nenhum gateway, não gera Pix nem boleto e não sabe se alguém pagou.

| Peça | Onde | O que faz | Serve para cobrança? |
|---|---|---|---|
| Provedor | `app/services/whatsapp_service.py` | **WhatsApp Cloud API da Meta direto** (`graph.facebook.com/{versão}/{phone_number_id}/messages`, padrão `v20.0`). Texto ou template. **Modo mock por padrão**; envio real só com `WHATSAPP_MOCK_MODE=false` **e** `WHATSAPP_REAL_SEND_ENABLED=true` | Sim, envia os lembretes |
| Janela de 24 h | `app/core/config.py` (`whatsapp_customer_service_window_hours=24`) e `reminder_service.plan_outbound_delivery` | Decide entre texto livre e template | Sim, lembrete fora da janela = template de utilidade |
| Webhook | `app/api/webhook.py` | Verificação da Meta e assinatura **HMAC SHA-256** (`X-Hub-Signature-256`) | O padrão de validação se repete nos webhooks de pagamento |
| Fila de saída | `app/services/outbound_message_service.py`, `app/models/outbound_message.py` | Outbox com `idempotency_key`, retry com backoff, recuperação de envio preso e status de entrega | Sim |
| Domínio novo | `app/models/event.py` (o tipo **`payment_due`** já existe), `reminder_rule.py` (`before_event`, `at_event_time`, `after_event`, `if_no_response`), `reminder_job.py` (lease, lock, idempotência, `requires_consent`/`requires_opt_out_check`) | Modelo "alguém cria um evento para alguém ser avisado" | Sim, a cobrança vira um evento `payment_due` com regras D-3, D0, D+1 |
| Guardas | `consent_guard.py`, `opt_out_guard.py`, `template_guard.py`, `destination_guard.py`, `provider_capability_guard.py`, `send_time_revalidation_service.py` | Checam consentimento, opt-out, template aprovado e destino, e revalidam **na hora do envio** | Sim. Falta uma guarda nova: "a cobrança ainda está em aberto?" |
| Agendador | `app/services/scheduler_service.py` | APScheduler **dentro do processo da API**: lembretes vencidos a cada 60 s e vigia da Mira a cada 30 min | Ganha jobs novos |

Limites encontrados:
- O **envio que funciona hoje é o fluxo legado** (`Reminder` → `SchedulerService` → `OutboundMessage` → `WhatsAppService`). A cadeia nova (Event → ReminderRule → ReminderJob → claim → revalidação → reserva antes do provedor) existe como fundação, com guardas e testes, **mas o agendador ainda não a dispara**.
- `reminder_jobs.purpose` e `channel_policy_rules.purpose` só aceitam `appointment_reminder`, `appointment_confirmation`, `reschedule`, `follow_up` e `marketing_campaign`. **Falta `payment_reminder`**, o que pede migração.
- `contacts` tem nome, telefone e e-mail, mas **não tem CPF/CNPJ nem endereço**, que boleto e NFS-e exigem.
- Na camada Mira: o conector `payments` existe só como **permissão** (`catalog.py`: "Asaas, Mercado Pago ou Stripe", padrão "Sugerir", só no Pro). Ligar o conector grava o fato "Gateway de pagamento conectado". O agente de demonstração propõe "Cobrança mensal no dia X" como rotina de texto. **Nada executa.**

---

## Opções comparadas (tabela)

### A. Provedores de pagamento para as empresas clientes da Mira

Tarifas padrão de 2026-11-08 nas páginas oficiais. O provedor pode negociar valores diferentes por contrato.

| | **Asaas** | **Mercado Pago** | **Efí** | **Pagar.me (Stone)** | **iugu** | **Stripe (conta BR)** | **Cakto** |
|---|---|---|---|---|---|---|---|
| Boleto | **R$ 1,99** por pago (R$ 0,99 nos 3 primeiros meses) | R$ 3,49 (cai em até 3 dias) | R$ 3,45 (boleto, Bolix ou carnê) | (a confirmar) | sob consulta | R$ 3,45 | **desativado** |
| Pix | **R$ 1,99** por pago (R$ 0,99 nos 3 primeiros meses) | **0,99%** (na hora) | 1,19% (30 grátis/mês só pelo app, não pela API) | 0,99% | sob consulta | 1,19%, **só para convidados** | R$ 2,49 fixo por venda |
| Pix Automático | **Sim**, Jornada 3 via API; CNPJ com 6+ meses; tarifa (a confirmar) | não achei na doc consultada (a confirmar) | **Sim**, Jornadas 1 a 4; **R$ 3,50** por Pix liquidado; exige conta Efí Empresas | (a confirmar) | Sim (site) | **Não para empresas no Brasil** | Sim (`pix_auto` na API); tarifa (a confirmar) |
| Cartão à vista | R$ 0,49 + 2,99% (1,99% nos 3 primeiros meses) | 4,98% na hora / 4,49% em 14 dias / 3,98% em 30 dias | 3,49% | 4,19% | sob consulta | 3,99% + R$ 0,39 | 4,99% + R$ 2,49 |
| Recorrência com dia por cliente | **Assinaturas** com `nextDueDate` e `cycle` (semanal a anual); cobrança gerada 40 dias antes (configurável para 14 ou 7); multa, juros e desconto nativos | Assinaturas semanais, mensais ou anuais, com Pix, boleto, cartão e saldo, segundo a doc | Assinaturas grátis; `cobv` com vencimento | "Venda por assinatura" | Recorrência com ciclos e pró-rata | Billing (0,7% do volume) com boleto | Assinatura a partir de um pedido do checkout |
| Webhook (dar baixa) | `PAYMENT_RECEIVED`, `CONFIRMED`, `OVERDUE` e outros; token no header `asaas-access-token`; entrega *at least once*; fila **pausa após 15 falhas**; eventos guardados 14 dias; **até 10 webhooks por conta**; cria por API (`POST /v3/webhooks`) | `x-signature` (`ts`, `v1`); resposta em até 22 s; reenvio a cada 15 min | webhooks Pix; certificado obrigatório em toda chamada à API (regras do webhook a confirmar) | (a confirmar) | gatilhos (a confirmar) | `payment_intent.succeeded` no dia útil seguinte | HMAC `X-Cakto-Signature`; timeout 8 s; **resposta não-2xx não é reenviada** |
| Como a Mira se conecta | Chave de API da conta da empresa **ou** subcontas criadas pela API (`POST /v3/accounts`), cada uma com `apiKey` e `walletId` | **OAuth** ("Conectar com Mercado Pago"); código vale 10 min, `refresh_token` 6 meses | Client_Id e Secret **mais certificado .p12** da conta (difícil para leigo) | chave secreta (a confirmar) | (a confirmar) | Connect | OAuth (*client credentials*) da conta Cakto |
| NFS-e | **R$ 0,49 por nota**, automática por assinatura (`invoiceSettings`) | não | não verificado | não verificado | não verificado | não | NFS-e Nacional automática por venda e pela API (custo a confirmar) |
| Observações | Instituição de pagamento autorizada pelo BCB, código 461 (segundo o Asaas). Sandbox. Negativação R$ 9,90 | Base gigante de vendedores; boleto mais caro | Bom em Pix (API padrão BCB), integração mais técnica | Pix barato, cartão caro | Sem preço público | Pix proibido para MCCs médicos (8099, 8062, 8071), farmácia (5912) e bar (5813); saldo de cartão no Brasil só após 30 dias no início | Feita para infoproduto (ofertas e checkout). Saque R$ 4,59 |

### B. Quanto custa receber, em exemplos

Contas feitas com as tarifas padrão da tabela A.

| Cobrança | Asaas | Mercado Pago | Efí | Pagar.me | Stripe | Cakto |
|---|---|---|---|---|---|---|
| Mensalidade de R$ 150 no **Pix** | R$ 1,99 | R$ 1,49 | R$ 1,79 | R$ 1,49 | R$ 1,79 (se convidado) | R$ 2,49 |
| Mensalidade de R$ 150 no **boleto** | R$ 1,99 | R$ 3,49 | R$ 3,45 | (a confirmar) | R$ 3,45 | indisponível |
| Venda de R$ 1.000 no **Pix** | **R$ 1,99** | R$ 9,90 | R$ 11,90 | R$ 9,90 | R$ 11,90 | R$ 2,49 |
| Plano **Pro da Mira (R$ 97)** no cartão | R$ 3,39 | R$ 4,83 (na hora) | R$ 3,39 | R$ 4,06 | R$ 4,94 (com Billing 0,7%) | R$ 7,33 |

Leitura: a tarifa fixa do Asaas ganha a partir de cerca de **R$ 201 por cobrança** contra 0,99% e de **R$ 167** contra 1,19%. Em tíquete pequeno, Mercado Pago e Pagar.me saem mais baratos no Pix. **Quem paga a tarifa é a empresa cliente**, na conta dela, e não a Mira.

### C. Notas fiscais: emitir e receber

| Opção | Documentos | Preço (2026-11-08) | Recebe notas? | Observação |
|---|---|---|---|---|
| **Emissor Nacional (governo)** | NFS-e Nacional | grátis | consulta pelo ADN só para quem aparece na nota | API com certificado ICP-Brasil e mTLS; **cada empresa usa o próprio certificado** |
| **Asaas NFS-e** | NFS-e | **R$ 0,49 por nota** | não | Automática por assinatura: na confirmação do pagamento, no vencimento, X dias antes ou no mês seguinte. Webhooks `INVOICE_AUTHORIZED` e `INVOICE_ERROR` |
| **Cakto NFS-e** | NFS-e Nacional | (a confirmar) | não | Emissor = empresa da conta Cakto, com certificado A1; nota de teste antes de produção; `X-Idempotency-Key`; status `processando` → `autorizada`/`erro` |
| **Focus NFe** | Emite NF-e, NFS-e, NFC-e, CT-e, MDF-e, NFCom e DC-e | Solo R$ 94,90/mês (1 CNPJ, 100 documentos, R$ 0,11 por extra). Start R$ 119,90 (3 CNPJs, +R$ 39,90 por CNPJ). **Growth R$ 572/mês (CNPJs ilimitados, 4.000 documentos, R$ 0,125 por extra)**. Teste de 30 dias | **Sim**: NF-e, CT-e e NFS-e Nacional | Cada documento emitido ou recebido conta como uma unidade |
| **NFE.io** | NFS-e, NF-e, NFC-e | Plano Base **R$ 190/mês até 250 notas**, pelo trecho da página oficial na busca (a página não abriu) **(a confirmar)**; Enterprise sob consulta | Tem "Distribuição NFS-e inbound" | — |
| **PlugNotas (TecnoSpeed)** | NF-e, NFC-e, NFS-e (municipal e nacional), NFCom, MDF-e | sob consulta | Sim (DF-e destinadas por webhook) | 2.200+ municípios; idempotência por `idIntegracao`; sandbox público |
| **Nota Gateway (ex-eNotas)** | NFS-e, NF-e, NFC-e, CT-e, DC-e | sob consulta | monitoramento de notas | Diz cobrir 3.700+ cidades e emitir sem certificado em 1.000+ cidades (alegação do site) |

### D. ERPs e contabilidade

| ERP | API | Autenticação | Útil para a Mira | Observação |
|---|---|---|---|---|
| **Conta Azul** | API pública (developers.contaazul.com) | OAuth 2.0 | Vendas, contas a pagar e receber, baixas, cobranças, notas (consulta e vínculo), pessoas, contratos recorrentes | A API antiga foi desligada em 2025; terceiros divergem sobre a data (20/10 ou 05/11/2025) **(a confirmar)** |
| **Omie** | API JSON/SOAP (`app.omie.com.br/api/v1/...`) | chave do aplicativo Omie | `IncluirContaReceber`, `LancarRecebimento` (baixa), `UpsertContaReceber`; webhooks | Recorrência limitada a 120 repetições |
| **Bling** | API v3 (`api.bling.com.br`) | OAuth (endpoint `/oauth/token`) | Contas a receber (com baixa, segundo a doc da Koncili, terceiro), pedidos de venda | **3 requisições/s e 120.000/dia por conta**; bloqueio de IP por excesso; sem sandbox (Koncili) |
| **Tiny (Olist ERP)** | API v3 (Swagger público) | OAuth via Keycloak, ou token de API no painel | Pedidos de venda, contas a receber, boletos | Fontes de terceiros; confirmar limites **(a confirmar)** |

### E. Como ler cada tipo de nota

| Entrada | Método | Modelo | Custo estimado por nota | Confiabilidade |
|---|---|---|---|---|
| **XML** da NF-e ou NFS-e | parser determinístico (`defusedxml`) | nenhum | ~0 | exata (é o documento legal) |
| **PDF do DANFE** | Claude com PDF e saída estruturada, depois validação (DV da chave, DV do CNPJ, soma dos itens) | **Haiku 5.5** (`fast`); se a validação falhar, Sonnet 5.5 (`reply`) | Haiku ≈ US$ 0,0009 por página; Sonnet ≈ US$ 0,018 (premissa: ~5.000 tokens de entrada e ~800 de saída) | alta, com validação e confirmação do dono |
| **Foto** do cupom ou nota | Claude com visão, mesma validação | Haiku 5.5, Sonnet de reserva | parecido ou menor (reduzir a imagem antes) | média: pedir confirmação |
| **Chave de 44 dígitos** lida no PDF ou na foto | baixar o XML oficial (Focus NFe ou DF-e) | nenhum | conforme o plano fiscal | exata |

---

## Recomendação para a Mira (com o porquê)

### R1. Provedor principal: Asaas. Depois Mercado Pago e Efí

- **Por que Asaas:** entre os pesquisados, é o que reúne numa conta só, com preço público, **boleto e Pix a preço fixo baixo** (R$ 1,99, com R$ 0,99 nos 3 primeiros meses), **Pix Automático pela API**, **assinaturas com dia de vencimento por cliente** e multa, juros e desconto prontos. Tem ainda **webhooks maduros** (token, *at least once*, criação pela API), **subcontas para SaaS** com chave própria, **NFS-e a R$ 0,49** e sandbox.
- **Mercado Pago (Fase 3):** muita gente já tem conta, e o **OAuth** dá o botão "Conectar com Mercado Pago", a melhor experiência para leigo. O Pix (0,99%) sai mais barato em tíquete pequeno. O boleto é mais caro, e o Pix Automático não foi confirmado.
- **Efí (opcional):** Pix Automático com preço público (R$ 3,50), Bolix e `cobv`. Exige certificado .p12 em toda chamada, o que é difícil para o dono. Só quando um cliente já usar Efí.
- **Stripe: não usar como base** para empresas brasileiras. O Pix é "apenas para convidados", o Pix Automático "isn't available to businesses domiciled in Brazil" e há **MCCs proibidos para Pix** (serviços médicos 8099, hospitais 8062, laboratórios 8071, farmácias 5912, bares 5813), justamente nichos da Mira. **Ação:** trocar "Stripe" por "Efí" no texto do conector em `app/services/business/catalog.py`.
- **Cakto: não usar para a cobrança das empresas clientes.** Não tem boleto, o modelo é produto, oferta e checkout de infoproduto, e não há cobrança avulsa com vencimento por cliente. Pode servir para a **assinatura da própria Mira** no curto prazo, já que está conectada a este ambiente, mas o Asaas sai mais barato (cartão do Pro: R$ 3,39 contra R$ 7,33).
- Confiança: **alta** para Asaas como principal; **média** para a ordem das demais (faltam tarifas de Pix Automático e de boleto de alguns provedores).

### R2. Como conectar a conta da empresa

- **Fase 1, "traga sua conta":** o dono conecta a conta Asaas dele colando a chave de API numa tela guiada com passo a passo e imagens. A Mira **cria o webhook pela API** (`POST /v3/webhooks`, com `authToken` de 32 a 255 caracteres) e testa a conexão.
  - Por quê: o dinheiro fica na conta do dono, não precisa de contrato com o Asaas e **a Mira não vira intermediária financeira**.
- **Fase 2, "Conta Mira Pagamentos":** quem não tem conta abre uma subconta Asaas sem sair da Mira (`POST /v3/accounts`).
  - Exige conta-mãe PJ e acordo com o gerente do Asaas para o formato white label/BaaS.
  - No período de avaliação, o limite é de **até 10 subcontas, R$ 2.000 em cobranças por subconta e até 60 dias** (doc Asaas).
  - Criar subconta pode ter taxa (ver Configurações > Taxas) **(a confirmar)**.
  - Abre a porta para receita extra (split ou spread) **(a confirmar comercialmente)**.

### R3. O "combinado" mora na Mira; a cobrança do mês nasce no provedor

- A Mira guarda um **acordo de cobrança** por cliente: valor, **dia do vencimento (1 a 31)**, forma de pagamento, multa e juros, régua de lembretes e permissão.
- **Cada cobrança mensal é criada como cobrança avulsa no provedor**, numa janela móvel antes do vencimento: boleto e Pix 10 dias antes; Pix Automático entre 10 e 2 dias antes (IN 436/2023). Por quê:
  1. As regras ficam explícitas na Mira: dia 30 vira o último dia em fevereiro, e pode haver ajuste opcional para dia útil.
  2. Mudar valor ou dia vale para a próxima cobrança, sem editar assinatura.
  3. **Funciona igual em qualquer provedor** (Asaas, Mercado Pago, Efí).
  4. No Pix Automático, o modo `MANUAL` do Asaas existe justamente para a aplicação criar cada ciclo.
- Assinatura nativa do Asaas (com cobrança gerada 40, 14 ou 7 dias antes) fica como **opção** para quem só precisa de valor e dia fixos.

Exemplo com os três casos do Luiz:

| Cliente | Valor | Dia | Forma | Cobrança criada no provedor | Lembretes |
|---|---|---|---|---|---|
| Ana (pilates) | R$ 180 | 5 | Pix Automático | entre D-10 e D-2 | D0 "vai debitar hoje"; D+1 só se falhar |
| Bruno (consultoria) | R$ 450 | 10 | Boleto com Pix | D-10 | D-3, D0, D+1, D+5 |
| Carla (escola) | R$ 900 | 30 | Pix | D-10 (em fevereiro, último dia do mês) | D-3, D0, D+2 |

### R4. Régua de cobrança segura (CDC e LGPD) e aprovação do dono

Regras de lei, todas no Planalto:
- **Sem ridículo, constrangimento ou ameaça** (CDC, art. 42). É **crime** usar ameaça, coação, afirmação falsa ou qualquer procedimento que exponha o consumidor ao ridículo "ou interfira com seu trabalho, descanso ou lazer" (art. 71).
- **Identificação**: todo documento de cobrança traz **nome, endereço e CPF/CNPJ do fornecedor** (art. 42-A).
- **Multa de mora de no máximo 2%** da prestação (art. 52, § 1º).
- **Juros**: se não foram combinados, vale a **taxa legal (Selic menos IPCA)**, pelo Código Civil, art. 406, na redação da Lei 14.905/2024. A correção sem índice combinado é o IPCA (art. 389). Juros combinados têm limites legais: **validar com o contador ou advogado (a confirmar)**.
- **Cobrar valor indevido** dá ao consumidor direito à **devolução em dobro**, salvo engano justificável (art. 42, parágrafo único). Por isso **nenhum lembrete sai sem conferir se a cobrança ainda está em aberto**.
- **Negativação**: o cadastro tem de ser comunicado **por escrito** ao consumidor (art. 43, § 2º). Só oferecer pelo Serasa do provedor e com aprovação explícita.
- **LGPD**: as bases legais são a **execução de contrato** (art. 7º, V) e a **proteção do crédito** (art. 7º, X). Dados mínimos, segurança (art. 46) e direitos do titular (art. 18) entram no "baixar e apagar meus dados".

Regras de produto da Mira (boa prática, não números de lei):
- Envio só de **segunda a sexta, das 8h às 20h, e sábado das 9h às 14h**, nunca domingo ou feriado. **Leis estaduais sobre horário de cobrança não foram verificadas (a confirmar).**
- No máximo **1 mensagem a cada 48 h** depois do vencimento e **5 por cobrança**. Depois disso a Mira devolve para o dono ("quer que eu proponha um acordo?").
- **Só o devedor** recebe a mensagem: nunca grupo, parente ou terceiro. Número errado = parar.
- **"PARAR"** desliga os lembretes (reaproveita `opt_out_logs`). O débito continua existindo e o dono decide o próximo passo.
- **Templates de utilidade neutros**, sem tom promocional, para não virarem marketing (doc 04):
  - D-3: "Oi, {nome}! A mensalidade de {mês} da {empresa} (R$ {valor}) vence em {data}. Pix copia e cola: {pix}. Se já pagou, desconsidere 🙂"
  - D+1: "Não encontramos o pagamento de {data}. Se já pagou, desconsidere. Quer que eu gere um novo Pix?"
  - Pago: "Recebemos seu pagamento de R$ {valor}. Obrigado!"
- **Permissão padrão: "Agir com aprovação".** O dono aprova a régua uma vez e a Mira pede de novo quando algo foge do padrão (valor ou dia mudou, segunda cobrança no mesmo dia).

### R5. Dar baixa sem erro: webhook, conciliação e revalidação

1. **Webhook** do provedor → tabela de eventos com `provider_event_id` único (idempotência), resposta 200 rápida e processamento depois.
2. **Conciliação diária**: perguntar ao provedor o status das cobranças em aberto. É necessária porque a fila do Asaas pausa após 15 falhas e apaga eventos após 14 dias, e a Cakto não reenvia quando a resposta não é 2xx.
3. **Revalidação na hora do envio**: guarda nova no fluxo de envio, consultando a cobrança local e, se o último evento for antigo, o provedor.
4. Ao pagar: para a régua, avisa o dono ("Maria pagou R$ 150 no Pix ✓"), registra no Histórico e, opcionalmente, emite a NFS-e e lança a baixa no ERP.
5. **Baixa manual** ("recebi em dinheiro"): marca como pago na Mira e cancela no provedor.

### R6. "Me lembre de pagar o freelancer": contas a pagar

- O dono fala no chat. A Mira (Opus 5.5, tarefa `owner_chat`) propõe uma **conta a pagar** com título, valor e data, e pergunta o que faltar.
- Aprovada a proposta, os **avisos** do app saem na véspera e no dia, às 9h. Isso reaproveita `agent_notice` e `watch.py`. A notificação push do PWA é assunto de outro documento.
- As parcelas (`cobr/dup`) das NF-e recebidas viram contas a pagar automaticamente.

### R7. Notas: ler primeiro, emitir depois, contador sempre

- **Ler (Fase 2):** XML com parser; PDF e foto com Claude Haiku 5.5 e validação; o dono confirma o que tiver baixa confiança. Entrada por upload no app e, depois, por **WhatsApp ou e-mail encaminhado**.
- **Contador:** **pacote mensal** no dia 1 com ZIP de XML e PDF, mais planilha resumo (CSV), enviado por e-mail ou link. O primeiro envio é aprovado pelo dono.
- **Emitir NFS-e (Fase 3):** quem cobra pelo Asaas emite a **NFS-e do Asaas** (R$ 0,49, automática na confirmação do pagamento; documentado para assinaturas, e para cobrança avulsa está a confirmar). Para emissão ampla (NF-e de produto, NFC-e) e **recebimento automático** das notas de compra, usar a **Focus NFe Growth** (CNPJs ilimitados, R$ 572/mês por 4.000 documentos, cerca de R$ 0,14 por documento). O **certificado A1 de cada empresa fica com o provedor fiscal, não na Mira**.
- **ERPs (Fase 3+):** começar pelo ERP que os primeiros clientes mais usarem. Conta Azul e Bling têm OAuth, o que é melhor para leigo; Omie usa chave do app.
- Confiança: **alta** para ler XML, PDF e foto; **média** para a escolha do provedor fiscal (NFE.io e PlugNotas sem preço público confirmado).

### R8. Cobrança da própria Mira (planos Pro e Studio)

- Usar **Asaas**: cartão recorrente (R$ 0,49 + 2,99%), Pix Automático e boleto para quem não tem cartão, e **NFS-e a R$ 0,49** para a nota da própria Mira. Um provedor só reduz trabalho.
- A Cakto fica como alternativa rápida se o Luiz já vende por ela.

---

## Como implementar na Mira

> Ordem pensada para o Luiz ver resultado cedo. Cada fase termina com testes verdes (`pytest` e `vitest`) e modo demonstração funcionando **sem chaves**, como o resto da Mira.

### Fase 1 — Cobrança com Asaas (MVP)

**Dados (migração nova `alembic/versions/0024_billing_foundation.py`)**

| Tabela | Campos principais | Regras |
|---|---|---|
| `billing_customers` | `workspace_id`, `contact_id` (opcional), `name`, `document` (CPF ou CNPJ, **aceitando CNPJ alfanumérico**), `email`, `phone`, endereço (`zip`, `street`, `number`, `district`, `city`, `state`), `provider_customer_id` | único (`workspace_id`, `document`) |
| `billing_agreements` | `customer_id`, `title`, `amount_cents`, `recurrence` (`monthly`, `weekly`, `yearly`, `once`, `installments`), `due_day` (1 a 31), `month_end_rule` (`last_day`), `business_day_rule` (`none` ou `next_business_day`), `methods` (JSON: `pix`, `boleto`, `pix_automatico`, `card`), `fine_bps` (≤ 200 em relação de consumo), `interest_monthly_bps`, `discount_bps` e `discount_days`, `start_date`, `end_date`, `status` (`active`, `paused`, `ended`), `reminder_policy` (JSON: offsets `[-3, 0, 1, 5]`, horários), `approval_mode`, `source_message_id` | `fine_bps <= 200` validado no backend |
| `charges` | `agreement_id` (opcional), `customer_id`, `competence` (`2026-12`), `amount_cents`, `due_date`, `status` (`planned`, `issued`, `pending`, `paid`, `overdue`, `canceled`, `refunded`, `failed`), `provider`, `provider_charge_id`, `invoice_url`, `pix_copy_paste`, `boleto_line`, `boleto_pdf_url`, `paid_at`, `paid_amount_cents`, `net_amount_cents`, `method_paid`, `idempotency_key` (único), `external_reference` | único (`agreement_id`, `competence`), para nunca gerar duas no mesmo mês |
| `payment_events` | `provider`, `provider_event_id`, `event_type`, `provider_charge_id`, `payload` (JSON **sem dados de cartão**), `received_at`, `processed_at`, `status`, `error` | único (`provider`, `provider_event_id`) |
| `provider_credentials` | `workspace_id`, `provider`, `api_key_encrypted`, `webhook_id`, `webhook_token_encrypted`, `environment` (`sandbox` ou `production`), `status`, `last_verified_at` | criptografia em repouso; **nunca** no log, no Histórico ou na exportação |
| `payables` | `title`, `payee_name`, `amount_cents` (opcional), `due_date`, `recurrence`, `status`, `source` (`chat`, `nfe`, `manual`), `fiscal_document_id`, `paid_at` | — |

Também na mesma migração:
- Incluir **`payment_reminder`** no CHECK de `reminder_jobs.purpose` e de `channel_policy_rules.purpose`.

**Backend (arquivos novos)**

- `app/models/billing.py`: os modelos acima, registrados em `app/models/__init__.py`.
- `app/services/payments/base.py`: interface `PaymentProvider`, com `create_customer`, `create_charge(method, due_date, amount, fine, interest, discount)`, `cancel_charge`, `get_charge`, `register_webhook` e `parse_webhook(headers, body)`. Esta última devolve um evento normalizado (`paid`, `overdue`, `refunded`, `canceled`, `updated`).
- `app/services/payments/asaas.py`: cliente `httpx` para sandbox e produção. Cria cliente, cobrança, webhook (`POST /v3/webhooks`, `sendType` `SEQUENTIALLY`) e Pix Automático (autorização Jornada 3; criação `MANUAL`).
- `app/services/payments/fake.py`: provedor falso para testes e modo demonstração, sem rede.
- `app/services/payments/secrets.py`: criptografa e lê chaves com **Fernet** (nova dependência `cryptography` em `requirements.txt`; chave na variável `MIRA_SECRETS_KEY`).
- `app/services/billing/schedule.py`: calcula o vencimento (`due_day` e regra de fim de mês, dia útil opcional) e decide **quando criar** cada cobrança (boleto e Pix em D-10; Pix Automático entre D-10 e D-2).
- `app/services/billing/reconcile.py`: processa `payment_events` de forma idempotente, marca `charges`, cancela lembretes pendentes, grava em `agent_activity` e cria aviso. Faz também a conciliação diária pelo `get_charge`.
- `app/services/billing/dunning.py`: a régua. Para cada cobrança, cria um `Event(type="payment_due", source_type="charge", source_id=charge.id)` e as `ReminderRule` (D-3, D0, D+1, D+5).
  - Enquanto a cadeia ReminderJob não dispara, envia pelo **`OutboundMessageService` e `WhatsAppService`** existentes, com `idempotency_key` (`charge:{id}:{offset}`).
  - Passa pelas guardas de opt-out, consentimento e template e por uma **guarda nova `charge_still_open`**.
  - Respeita horário e frequência da R4.
- `app/api/billing.py` (rotas `/api`, exigem o plano Pro por `plans.require`):
  - `GET/POST /billing/customers`, `PATCH /billing/customers/{id}`
  - `GET/POST /billing/agreements`, `PATCH /billing/agreements/{id}`, `POST /billing/agreements/{id}/pause`
  - `GET /billing/charges?status=overdue&month=2026-12`, `POST /billing/charges` (cobrança avulsa), `POST /billing/charges/{id}/cancel`, `POST /billing/charges/{id}/mark-paid`
  - `GET/POST /payables`, `POST /payables/{id}/paid`
  - `PUT /connections/payments/credentials` (chave de API e teste da conexão)
- `app/api/payment_webhooks.py`: `POST /webhook/payments/asaas/{connection_public_id}`. O prefixo `/webhook` já é backend em `app/core/web_build.py`.
  - Valida `asaas-access-token` com `hmac.compare_digest`, grava o evento e responde 200.
  - Depois: `/webhook/payments/mercadopago/...` (`x-signature`) e `/webhook/payments/cakto/...` (`X-Cakto-Signature`).
- `app/services/scheduler_service.py`: jobs `billing-issue-charges` (a cada hora), `billing-dunning` (a cada 15 min, só no horário permitido), `billing-reconcile` (diário, 6h de Brasília) e `payables-due` (diário, 8h).
  - O agendador roda dentro da API, então os jobs usam lock e lease no banco, como `reminder_jobs`, para não duplicar com mais de uma instância.

**Backend (arquivos existentes que mudam)**

- `app/services/business/catalog.py`: texto do conector `payments` ("Asaas, Mercado Pago ou Efí"); manter `pro_only`.
- `app/services/business/claude_agent.py` e `app/schemas/business.py`: novas propostas `billing_agreement` ("Cobrar a Maria R$ 150 todo dia 5 no Pix") e `payable`. Equivalentes por regra em `demo_agent.py`.
- `app/services/business/agent_service.py`: aprovar a proposta cria o acordo ou a conta a pagar.
- `app/services/business/watch.py`, avisos novos:
  - "3 cobranças vencidas (R$ 450)" (`warning`)
  - "Pagamento recebido" (`success`)
  - "Conta a pagar vence amanhã" (`warning`)
  - "Conexão de pagamentos parou de receber avisos" (`warning`, quando falha o webhook ou a conciliação)
- `app/services/business/workspace_state.py`: a camada **Financeiro** do Cérebro mostra números reais (em aberto, vencido, recebido no mês) além dos fatos.
- `app/api/account.py`: incluir as tabelas de cobrança em **exportar** e **apagar conta**; chaves de API ficam de fora da exportação.
- `docs/MIRA_PRODUCT.md`: vocabulário novo ("Cobranças", "Contas a pagar", "Notas") e contrato das rotas.

**Frontend (`web/src`)**

- `pages/Connectors.tsx`: cartão "Pagamentos" com logo do Asaas (Mercado Pago e Efí como "em breve"). Passo a passo para gerar a chave de API e colar; status "Recebendo avisos de pagamento ✓".
- Página nova `pages/Billing.tsx` ("Cobranças"):
  - lista por cliente, com valor, dia, forma e o status do mês (Pago, Em aberto, Vencido);
  - **uma ação principal** por linha ("Cobrar agora" ou "Marcar como pago").
- `pages/Automations.tsx` (Rotinas): a régua aparece como rotina, com chave liga e desliga e "o que a Mira vai dizer".
- `pages/Chat.tsx` (Chat): cartões de proposta "Nova cobrança" e "Lembrar de pagar".
- `lib/types.ts`, `lib/api.ts`, `lib/backendPaths.ts`: tipos e chamadas novas.

**Testes**

- `app/tests/test_billing_schedule.py`: dia 30 em fevereiro, dia 31 em abril, janela do Pix Automático.
- `test_billing_webhooks.py`: token inválido dá 403; evento repetido é processado uma vez só; "pago" para a régua.
- `test_billing_dunning.py`: nunca envia para cobrança paga, respeita horário, frequência e opt-out.
- `test_billing_limits.py`: multa acima de 2% dá 422.

### Fase 2 — Notas recebidas e pacote do contador

- Migração `0025_fiscal_documents.py`:
  - `fiscal_documents`: `direction`, `kind`, `access_key` (único por empresa), número, série, emissão, emitente, destinatário, total, itens, `installments` (do `cobr/dup`), `category`, `file_xml_key`, `file_pdf_key`, `source`, `extraction`, `confidence`, `review_status`.
  - `accountant_contacts` e `accountant_packages`.
- `app/services/fiscal/nfe_xml.py`: parser com **`defusedxml`** (nova dependência, contra XXE e XML malicioso). Lê NF-e 4.00 e NFS-e Nacional e cria `payables` a partir de `cobr/dup`.
- `app/services/fiscal/extract_ai.py`: Claude com PDF ou imagem e `output_config.format`.
  - Valida o DV da chave de 44 dígitos (módulo 11), o DV do CNPJ (inclusive alfanumérico) e as somas.
  - Confiança baixa vira revisão do dono.
- `app/services/business/ai_router.py`: tarefa nova `doc_extract` no nível `fast` (Haiku 5.5), com reserva no `reply` (Sonnet 5.5) quando a validação falhar.
  - Reprocessamento e resumo mensal para o contador vão pela **Batch API** (50% de desconto).
- `app/api/fiscal.py`:
  - `POST /fiscal/documents` (upload multipart)
  - `GET /fiscal/documents?month=2026-11`
  - `PATCH /fiscal/documents/{id}` (confirmar ou corrigir)
  - `POST /fiscal/packages/{period}/send` (contador)
  - `GET /fiscal/packages/{period}/download`
- Infraestrutura: guardar arquivos num **storage compatível com S3**, com chave por empresa. E-mail transacional para o contador (outro documento).
- Frontend: página "Notas" (enviar, ver o mês, confirmar) e cartão do contador em Cérebro → Financeiro.

### Fase 3 — Emitir notas, receber sozinho e falar com o ERP

- **NFS-e:** se a empresa cobra pelo Asaas, configurar `POST /v3/subscriptions/{id}/invoiceSettings` (para cobrança avulsa, o endpoint equivalente está a confirmar) com `effectiveDatePeriod=ON_PAYMENT_CONFIRMATION` e ouvir `INVOICE_AUTHORIZED` e `INVOICE_ERROR`.
- **Focus NFe Growth:** NF-e e NFC-e para quem vende produto, e **recebimento automático** de NF-e, CT-e e NFS-e Nacional, que entram em `fiscal_documents` com `source=dfe`.
- **Pix Automático** para clientes recorrentes: a Mira manda o link de autorização (Jornada 3) pelo WhatsApp e cria cada ciclo na janela de D-10 a D-2. Se o CNPJ da empresa tiver menos de 6 meses, cai para boleto com Pix.
- **Mercado Pago por OAuth** como segundo provedor (`app/services/payments/mercadopago.py`).
- **ERP:** conector `conta_azul`, `bling`, `omie` ou `tiny` para lançar conta a receber e dar baixa. Exige ampliar o CHECK de `connections.connector`.
- **WhatsApp:** botão de pagar dentro da conversa (API de pagamentos Brasil com `order_details`, ver doc 04), usando o Pix e o boleto do gateway.

### Fase 4 — Rede Mira

- Métricas **anônimas e agregadas** por segmento: "empresas como a sua recebem mais quando o lembrete sai às 9h na véspera".
- Exige base legal, anonimização de verdade e explicação na tela Privacidade.

---

## Custos e riscos

### Custos

| Item | Quem paga | Valor (fonte, 2026-11-08) |
|---|---|---|
| Tarifas de Pix e boleto | a empresa cliente, na conta dela | tabelas A e B |
| Lembrete por WhatsApp (template de utilidade, Meta direto) | quem for dono da conta WhatsApp (a definir) | **R$ 0,0350 por mensagem** no Brasil desde 01/10/2026 (doc 04, rate card da Meta). Exemplo: 4 lembretes × 100 clientes = R$ 14,00 por mês |
| Notificação de WhatsApp **pelo Asaas** | a empresa | R$ 0,55 por notificação, cerca de 16 vezes o custo direto na Meta. **Desligar as notificações do Asaas** e mandar pela Mira (campo exato na API a confirmar) |
| Leitura de notas com IA | Mira | Haiku 5.5 ≈ US$ 0,09 por 100 páginas; Sonnet 5.5 ≈ US$ 1,80 por 100 páginas (estimativa; medir com *token counting*) |
| NFS-e pelo Asaas | a empresa | R$ 0,49 por nota |
| Provedor fiscal Mira-wide (Focus Growth) | Mira, repassável | R$ 572/mês (4.000 documentos e CNPJs ilimitados) |
| Conversa do dono (Opus 5.5) para criar acordos | Mira | já prevista no plano (`owner_chat`) |

### Riscos e como reduzir

| Risco | Impacto | Como reduzir |
|---|---|---|
| Webhook perdido → lembrete para quem já pagou | **Devolução em dobro** do que foi cobrado indevidamente (CDC, art. 42, parágrafo único), reclamação e Procon | Webhook + conciliação diária + guarda `charge_still_open` + "se já pagou, desconsidere" |
| Fila de webhook do Asaas pausada (15 falhas) ou eventos apagados (14 dias) | Baixas param | Responder 200 rápido, monitorar, aviso "Conexão parou" e conciliação |
| Guardar chaves de API e certificado A1 | Vazamento = alguém cobra ou emite nota no nome da empresa | Fernet com chave fora do banco, nada em log, permissão mínima; **certificado A1 fica no provedor fiscal** |
| Virar "intermediária financeira" sem autorização do BCB | Risco regulatório | A Mira **nunca recebe dinheiro**: conta do próprio cliente (Fase 1) ou subconta do Asaas, que é a instituição autorizada (Fase 2) |
| Régua agressiva | Crime (CDC, art. 71) e quebra de confiança | Textos neutros, horário, limite de mensagens, só o devedor e aprovação do dono |
| Template de utilidade recategorizado como marketing | Custo cerca de 9 vezes maior e restrições (doc 04) | Kit de textos neutros revisado |
| Pix Automático exige CNPJ com 6+ meses e o cliente pode cancelar a qualquer momento | Não serve para todos | Cair para boleto com Pix; aviso "autorização cancelada" |
| Municípios diferentes e certificado vencido na NFS-e | Nota recusada | Provedor com nota de teste (Cakto ou Focus); aviso antes de vencer |
| IA lê errado um valor | Conta a pagar errada | Validação matemática e da chave, e confirmação do dono quando a confiança for baixa |
| XML malicioso (XXE) | Segurança do servidor | `defusedxml`, limite de tamanho e antivírus no upload (a definir) |
| Agendador dentro do processo da API | Lembrete duplicado ou perdido em deploy | Lease e idempotência (padrão de `reminder_jobs`); depois, worker separado |
| Stripe com MCC proibido para Pix | Clínica, farmácia ou bar não recebe Pix | Não usar Stripe como base |
| Dependência de um provedor | Preço sobe | Interface `PaymentProvider` e cobranças avulsas (troca fácil) |

---

## O que o Luiz precisa providenciar

1. **Conta PJ no Asaas** com o CNPJ da Mira, mais a **chave de API do sandbox** (para eu testar sem dinheiro real) e, depois, a de produção.
2. **Decidir o modo:** cada empresa traz a própria conta (recomendado para começar) ou "Conta Mira" com subcontas, que exige **falar com o gerente de contas do Asaas** sobre white label/BaaS, taxas de criação de subconta e homologação.
3. **WhatsApp:** conta Meta Business e templates de utilidade aprovados (lembrete, vence hoje, venceu, pagamento recebido). Detalhes no doc 04.
4. **Notas:** escolher o provedor fiscal (sugestão: **teste grátis de 30 dias da Focus NFe**) e o **certificado digital A1 (e-CNPJ) da Mira** para emitir as notas da própria Mira. Cada empresa cliente vai precisar do próprio A1 para emitir ou receber automaticamente.
5. **Contador da Mira:** regime tributário, CNAE e códigos do serviço (cTribNac e NBS) para a NFS-e da assinatura.
6. **Advogado ou consultoria:** revisar os textos da régua (CDC), os Termos de Uso e a Política de Privacidade (a Mira como **operadora** dos dados dos clientes finais) e os contratos de tratamento de dados com Asaas, provedor fiscal e Anthropic.
7. **Infraestrutura:** domínio público com HTTPS para os webhooks, **storage S3** para XML e PDF, a chave secreta `MIRA_SECRETS_KEY` guardada no servidor e backup do banco.
8. **(Fase 3)** App de desenvolvedor no **Mercado Pago** (client id e secret de OAuth) e conta de desenvolvedor no ERP escolhido.

---

## Perguntas em aberto

1. Cada empresa usa a **própria conta** de pagamento ou a Mira oferece a **"Conta Mira"** (subcontas e receita extra, com mais compromisso comercial e regulatório)?
2. **Quem paga as mensagens de WhatsApp da cobrança:** a Mira, dentro do plano, ou repasse à empresa? Por qual número sai: o da empresa ou um número da Mira?
3. **Régua padrão:** D-3, D0, D+1 e D+5 está bom? A Mira começa em "Agir com aprovação" ou "Agir sozinha"?
4. **Negativação no Serasa** (R$ 9,90 no Asaas): oferecer ou deixar de fora por risco de imagem?
5. **Emitir NFS-e automaticamente** ao receber? Depende do município e do regime de cada cliente, então faz sentido ser opcional por empresa?
6. **Qual ERP primeiro?** Perguntar aos primeiros clientes: Conta Azul, Bling, Omie ou Tiny.
7. O conector deve deixar de citar **Stripe** e passar a citar **Efí**?
8. A assinatura da própria Mira vai pelo **Asaas** ou pela **Cakto** no começo?
9. **Ainda sem confirmação:**
   - tarifa de Pix Automático no Asaas, no Mercado Pago e na Cakto;
   - boleto no Pagar.me;
   - preços de iugu, NFE.io e PlugNotas;
   - data exata da NFS-e nacional para MEI;
   - leis estaduais de horário de cobrança;
   - campo da API do Asaas para desligar as notificações dele.

> Limite desta pesquisa: a cota de buscas na web acabou perto do fim (cota da sessão, compartilhada entre agentes). Os itens acima ficaram sem segunda fonte. Um novo pedido pode continuar a verificação.

---

## Fontes

Todas acessadas em **2026-11-08**. "Via busca" = li só o trecho do resultado de busca, não a página inteira. "Navegador" = lida no navegador embutido (a página bloqueia leitura automática).

**Pagamentos**
1. Asaas — Preços e taxas (navegador) — https://www.asaas.com/precos-e-taxas
2. Asaas Blog — Taxas Asaas (atualizado em 23/04/2026) — https://blog.asaas.com/taxas-asaas/
3. Asaas Blog — Pix domina 64% das transações na base do Asaas em 2026 (via busca) — https://blog.asaas.com/release/pix-domina-64-das-transacoes-na-base-do-asaas/amp/
4. Asaas Docs — Pix Automático — https://docs.asaas.com/docs/pix-automatico
5. Asaas Docs — FAQ do Pix Automático — https://docs.asaas.com/docs/faq-2
6. Asaas Changelog — Pix Automático: cobranças recorrentes automatizadas (19/05/2026, via busca) — https://docs.asaas.com/changelog/pix-automático-cobranças-recorrentes-automatizadas
7. Asaas Docs — Assinaturas (recorrência) — https://docs.asaas.com/docs/assinaturas-recorrência
8. Asaas API — Criar nova assinatura — https://docs.asaas.com/reference/criar-nova-assinatura.md
9. Asaas Docs — Webhook para cobranças — https://docs.asaas.com/docs/webhook-para-cobrancas
10. Asaas Docs — Sobre os Webhooks — https://docs.asaas.com/docs/sobre-os-webhooks
11. Asaas Docs — Criar novo Webhook pela API — https://docs.asaas.com/docs/criar-novo-webhook-pela-api
12. Asaas Docs — Criação de subcontas — https://docs.asaas.com/docs/criacao-de-subcontas
13. Asaas Docs — Emitir notas fiscais automaticamente para assinaturas — https://docs.asaas.com/docs/emitir-notas-fiscais-automaticamente-para-assinaturas
14. Mercado Pago — Quanto custa receber pagamentos com Checkout? (navegador) — https://www.mercadopago.com.br/ajuda/33399
15. Mercado Pago Developers — Assinaturas (visão geral) — https://www.mercadopago.com.br/developers/pt/docs/subscriptions/overview
16. Mercado Pago Developers — Webhooks — https://www.mercadopago.com.br/developers/pt/docs/your-integrations/notifications/webhooks
17. Mercado Pago Developers — OAuth — https://www.mercadopago.com.br/developers/pt/docs/security/oauth/introduction
18. Efí — Tarifas — https://sejaefi.com.br/tarifas
19. Efí Dev — Pix Automático — https://dev.efipay.com.br/docs/api-pix/pix-automatico
20. Efí Dev — Credenciais, certificado e autorização — https://dev.efipay.com.br/docs/api-pix/credenciais
21. Pagar.me — Ofertas (plano Essencial; navegador) — https://www.pagar.me/ofertas
22. iugu — site oficial — https://www.iugu.com/
23. Stripe Docs — Pix payments — https://docs.stripe.com/payments/pix
24. Stripe Docs — Pix Automático — https://docs.stripe.com/payments/pix/pix-automatico
25. Stripe Changelog — Adds support for Pix recurring payments (22/04/2026) — https://docs.stripe.com/changelog/dahlia/2026-04-22/pix-recurring-payments-support
26. Stripe Docs — Boleto payments — https://docs.stripe.com/payments/boleto
27. Stripe Docs — Use Boleto with subscriptions — https://docs.stripe.com/payments/boleto/set-up-subscription
28. Stripe Docs — Balances and settlement time — https://docs.stripe.com/payments/balances
29. Stripe — Preços no Brasil — https://stripe.com/br/pricing
30. Stripe — Preços de métodos locais — https://stripe.com/pt-br/pricing/local-payment-methods
31. Cakto Ajuda — Quais são as taxas da plataforma Cakto? — https://ajuda.cakto.com.br/pt-br/articles/72-quais-sao-as-taxas-da-plataforma-cakto
32. Cakto Ajuda — Como alterar a validade do boleto (aviso de boleto desativado) — https://ajuda.cakto.com.br/pt-br/articles/21-como-alterar-a-validade-do-boleto
33. Cakto Ajuda — Como emitir NFS-e automática na Cakto — https://ajuda.cakto.com.br/pt-br/articles/146-como-emitir-nfs-e-automatica-na-cakto
34. Cakto Docs — Criar Cobrança Pix Automático — https://docs.cakto.com.br/api-reference/payments/create-pix-auto
35. Cakto Docs — Guia de Webhooks — https://docs.cakto.com.br/conceitos/webhooks
36. Cakto API — contratos `nfse_emissores_create`, `nfse_notas_create` e `nfse_requisitos` (via CaktoMCP, `cakto_get_endpoint`) — https://api.cakto.com.br/public_api/nfse/notas/

**Regras (BCB, leis)**
37. Resolução BCB nº 402/2024 (Pix Automático; texto reproduzido) — https://www.lex.com.br/resolucao-bacen-no-402-de-22-de-julho-de-2024/
38. Instrução Normativa BCB nº 436/2023 (texto reproduzido) — https://www.lex.com.br/instrucao-normativa-bacen-no-436-de-7-de-dezembro-de-2023/
39. BCB — Guia do Pix Automático (PDF criado em 19/08/2026; baixado, mas o texto não pôde ser extraído) — https://www.bcb.gov.br/content/estabilidadefinanceira/pix/automatico/guia_pix_automatico.pdf
40. Open Finance Brasil — Pix Automático, guia v2.1.0 (via busca) — https://openfinancebrasil.atlassian.net/wiki/spaces/OF/pages/628457473/Pix+Autom+tico
41. Código de Defesa do Consumidor (Lei 8.078/1990, compilada) — https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm
42. Lei 14.905/2024 (juros legais e IPCA no Código Civil) — https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2024/lei/l14905.htm
43. LGPD (Lei 13.709/2018, compilada) — https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm

**Notas fiscais**
44. Receita Federal — "Simples Nacional: NFS-e Nacional será obrigatória para ME e EPP a partir de 1º de novembro de 2026" (14/08/2026) — https://www.gov.br/receitafederal/pt-br/assuntos/noticias/2026/agosto/simples-nacional-nfs-e-nacional-sera-obrigatoria-para-me-e-epp-a-partir-de-1o-de-novembro-de-2026/
45. Portal NFS-e (gov.br) — https://www.gov.br/nfse/pt-br
46. NFS-e — Anexo II, Guia para utilização das APIs v1.02 (via busca) — https://www.gov.br/nfse/pt-br/nfs-e-via/documentacao-tecnica/manuais-e-anexos/anexo-ii-guia-para-utilizacao-das-apis-v-1-02.pdf
47. Fenacon — OF.P.0100, Viabilização de procuração eletrônica na NFS-e Nacional (jun/2026, via busca) — https://fenacon.org.br/wp-content/uploads/2026/06/OF.P.0100-Viabilizacao-de-procuracao-eletronica-na-NFS-e-Nacional.pdf
48. TCE-MT — material sobre LC 214/2025, art. 62 (via busca) — https://www.tce.mt.gov.br/conteudo/download/id/145537
49. Reformatributaria.com — "NFSe Nacional em 2026? A verdade por trás da obrigatoriedade" (opinião, via busca) — https://www.reformatributaria.com/opiniao/nfse-nacional-em-2026-a-verdade-por-tras-da-obrigatoriedade-e-migracao-dos-municipios/
50. Meu Contador Online — NFS-e Nacional em 2026 (via busca) — https://www.meucontadoronline.com.br/blog/nfs-e-nacional-2026-mudancas/
51. NT 2014.002 v1.40, WsNFeDistribuicaoDFe, CNPJ alfanumérico (jul/2026; espelho, via busca) — https://www.reformatributaria.com/wp-content/uploads/2026/07/NT2014.002_v1.40-WsNFeDistribuicaoDFe-CNPJ-alfa.pdf
52. Fórum ACBr — DistribuiçãoDFe não baixa XML completo (relato de usuários, via busca) — https://www.projetoacbr.com.br/forum/topic/36459-distribuicaodfe-n%C3%A3o-baixa-xml-completo/
53. Focus NFe — Preços — https://focusnfe.com.br/precos/
54. NFE.io — Preços de emissão de NFS-e (via busca; a página não abriu) — https://nfe.io/precos/emissao-nfse/
55. TecnoSpeed — PlugNotas — https://tecnospeed.com.br/plugdfe/plugnotas/
56. Nota Gateway (ex-eNotas Gateway) — https://notagateway.com.br/

**ERPs**
57. Conta Azul — Portal do desenvolvedor — https://developers.contaazul.com/
58. APIs.io — perfil de autenticação da Conta Azul (terceiro, via busca) — https://apis.io/security/conta-azul/conta-azul-authentication/
59. Omie — Portal do desenvolvedor — https://developer.omie.com.br/
60. Omie — API Contas a Receber — https://app.omie.com.br/api/v1/financas/contareceber/
61. Bling — Limites da API — https://developer.bling.com.br/limites
62. Koncili — Bling, technical information (terceiro, via busca) — https://developers.koncili.com/en/docs/direct-erp-integration/bling/technical-information/
63. Olist Dev — OAuth2 (via busca) — https://dev.olist.com/en/guides-and-tutorials/authentication/oauth2
64. Olist ERP (Tiny) MCP server (terceiro, via busca) — https://glama.ai/mcp/servers/opastorello/olist-mcp-server

**WhatsApp e IA**
65. Meta — WhatsApp Business Platform Pricing — https://developers.facebook.com/docs/whatsapp/pricing
66. Mira — `docs/research/04-whatsapp-business.md` (rate card da Meta em BRL desde 01/10/2026)
67. Anthropic — PDF support — https://platform.claude.com/docs/en/build-with-claude/pdf-support
68. Referência local da API Claude (skill claude-api 2.1.317): `shared/models.md`, `shared/cost-optimization.md`, `python/claude-api/files-api.md`

**Repositório (lido em 2026-11-08)**
69. `app/services/whatsapp_service.py`, `app/services/scheduler_service.py`, `app/api/webhook.py`, `app/models/{event,reminder_rule,reminder_job,contact,consent_log,opt_out_log,channel_policy_rule,business_brain}.py`, `app/services/business/{catalog,ai_router,demo_agent,claude_agent,watch}.py`, `app/core/{config,web_build}.py`, `docs/MIRA_PRODUCT.md` e `docs/DOMAIN_CURRENT_STATE.md`
