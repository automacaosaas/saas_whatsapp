# 14 · Meta inclusa: por qual parceiro a Luvela paga as mensagens dos clientes (novembro de 2026)

> Pesquisa de 13/11/2026, feita depois da decisão do Luiz no mesmo dia: **uma conta só, da Luvela**. O dono nunca lida
> com a cobrança da Meta. Na tela de planos e no checkout ele arrasta a régua até o número de clientes que atende no mês
> e vê três linhas: o plano, "Mensagens para clientes" e o total.
> Parte de `docs/research/10-whatsapp-2026.md` (seções 1.1, 1.3 e 4) e de `docs/PRECOS_ESTUDO.md` (opção E) e não
> repete o que lá está certo. Nada foi alterado no código, nenhuma conta foi criada, nenhuma API foi chamada com
> credencial, nenhuma mensagem foi enviada. As páginas da Bird foram lidas pela ferramenta pública de documentação e
> preços da própria Bird (só leitura).
>
> **Marcas:** **[publicado]** é o que a página do fornecedor diz, com link, lida em 13/11/2026; **[terceiros]** é
> blog ou fonte que não é o fornecedor; **[premissa]** é suposição para conta; **nao confirmado** é o que não consegui
> conferir hoje numa fonte primária. Câmbio: **US$ 1 = R$ 5,8108** (PTAX de 12/11/2026 + IOF de 3,5%, o mesmo de
> `scripts/pricing_study.py`).
>
> **Revisão cética (13/11/2026, mesmo dia):** as afirmações de fora que o preço da opção F usa foram reabertas nas
> páginas dos fornecedores. Nenhum número do modelo mudou. Três correções: (1) a tabela de preços da Gupshup já diz que
> as 1.000 mensagens de serviço da Meta são grátis (antes estava "nao confirmado"); (2) a página de coexistência da
> Gupshup não fala em beta e só exclui Nigéria e África do Sul; (3) a página da carteira da Gupshup fala em "plan", o que
> indica planos de parceiro sem preço publicado. Continuam abertos: mensalidade da Gupshup, Pix ou boleto, coexistência
> pelo nosso Embedded Signup (nos dois parceiros), a regra do real de 2027, o valor em reais da tabela da Meta e uma
> frase da Meta dizendo que a mensagem do Instagram é grátis.

---

## Resumo para o Luiz

1. Dá para ter a Meta inclusa: um parceiro grande da Meta paga as mensagens de todos os seus clientes e manda uma conta só para a Luvela.
2. O mais barato é a **Gupshup**: US$ 0,001 por mensagem. Numa empresa com 300 clientes no mês, uns R$ 62 (Meta + Gupshup).
3. O reserva é a **Bird**: US$ 0,005 por mensagem enviada, tudo publicado e testável. Com 300 clientes, uns R$ 102.
4. Pagando a Meta direto, a mesma empresa pagaria uns R$ 34. A diferença é o preço de ter uma conta só.
5. As 1.000 respostas grátis por mês de cada número continuam valendo nos dois parceiros.
6. O dono continua usando o WhatsApp Business no celular, no mesmo número.
7. **Instagram: a Meta não cobra por mensagem.** Ligamos direto na Meta, sem parceiro. Na régua, só o WhatsApp pesa.
8. Tudo isso só funciona depois do CNPJ, da verificação da empresa e da Luvela virar Tech Provider da Meta.
9. Antes de assinar, uma conversa com a Gupshup precisa confirmar 4 pontos (seção 6). Se não confirmar, vamos de Bird.
10. Virar parceiro da Meta com conta própria (Solution Partner) só vale bem mais tarde: é longo e a Luvela passa a responder pela conta de todos.
11. Pergunta para o contador: impostos sobre pagar um serviço de fora (IOF e talvez outros).

---

## 1. Quem pode pagar a Meta pelos clientes (páginas da própria Meta)

### 1.1 Os quatro papéis [publicado]

Fonte: Meta, *Solution providers overview*, lida em 13/11/2026,
https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/overview.md

| Papel | Tem linha de crédito? | Quem paga a Meta | O que diz a página |
|---|---|---|---|
| **Solution Partner** | Sim | O parceiro, que cobra o cliente | "Solution Partners have credit lines which can be extended to clients who they bring on board", o que tira do cliente a necessidade de cadastrar pagamento |
| **Tech Provider** (o que a Luvela vai ser) | Não | O cliente | "Unlike Solution Partners, however, Tech Providers do not have credit lines"; "clients onboarded by Tech Providers must provide their own payment method after onboarding is complete" |
| **Tech Partner** | Não | O cliente | Tech Provider que é, ou pode virar, Meta Business Partner |
| **Multi-Partner Solution** | A do Solution Partner | O Solution Partner | Os clientes que entram pelo Embedded Signup com o `solutionID` "share the credit line of the Solution Partner associated with the solution" |

**O que um Tech Provider não pode fazer** [publicado, mesma página]: ter linha de crédito; entrar no programa
"Meta Business Partner SMB Accelerator" sem subir para Tech Partner; e verificar a empresa do cliente pelo parceiro,
que é só para Solution Partners Select ou Premier (pesquisa 10, seção 1.3).

### 1.2 Multi-Partner Solution: o caminho que serve à Luvela [publicado]

Fonte: Meta, *Multi-Partner Solutions*, lida em 13/11/2026,
https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/multi-partner-solutions.md

- "Multi-Partner Solutions allow Solution Partners and Tech Providers to jointly manage client WhatsApp assets."
- Qualquer um dos dois cria a solução; o outro aceita; fica "Pending" até a resposta. Prazo de aprovação: a página não
  dá.
- A Luvela hospeda o **próprio** Embedded Signup, com o `solutionID` no código de abertura. O cliente vê a nossa tela.
- Exigência para nós: ser Tech Provider com os passos de *Get started* concluídos (verificação da empresa, App Review)
  e assinar o webhook `account_update`.
- Limite: "Tech Providers who are part of a solution can onboard up to 200 total new clients in a rolling one week
  period."
- Coexistência e troca de parceiro: a página não fala. A migração de contas entre parceiros mudou com o novo modelo de
  contas da Meta ("Migrating a WhatsApp Business account between Solution Partners isn't part of the new WhatsApp
  account model"; o cliente compartilha a conta com cada parceiro e descompartilha para sair) [publicado, Meta,
  https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/support/migrating-wabas-among-solution-partners-via-embedded-signup,
  página marcada como "previous model"]. Como trocar a linha de crédito de um parceiro para outro sem parar o envio:
  **nao confirmado**.

### 1.3 A linha de crédito compartilhada [publicado]

Fonte: Meta, *Share and revoke credit lines*, lida em 13/11/2026,
https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/share-and-revoke-credit-lines.md

- "You are the 'Bill To Party' for all businesses sharing your credit line." "You are liable for and will pay Meta for
  all WhatsApp Business Platform spend made by these businesses." O cliente paga o parceiro; o parceiro paga a Meta numa
  fatura agregada.
- Moedas da API de compartilhamento: **AUD, EUR, GBP, IDR, INR e USD. Sem BRL.**
- A linha fica presa à Messaging account do cliente; trocar exige uma Messaging account nova.

**Ponto aberto sobre o real:** a página de preços diz que, desde 01/07/2026, "Only Solution Providers and
directly-integrated businesses whose Sold-To country is Brazil" podem ter conta em BRL, faturada pelo Facebook Brasil, e
que a partir de 01/07/2027 a Meta para de entregar as mensagens de contas não BRL "of eligible customers" [publicado,
Meta, *Pricing*, https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing.md]. Se um cliente
brasileiro na linha de crédito de um parceiro estrangeiro (Bird na Holanda, Gupshup, 360dialog na Alemanha) continua em
dólar depois de 01/07/2027: **nao confirmado**. Perguntar ao parceiro antes de assinar.

### 1.4 Virar Solution Partner [publicado, com lacunas]

- É preciso ser **Meta Business Partner**, e "becoming a Solution Partner is a lengthy process"; a Meta sugere ser Tech
  Provider "if you don't need a credit line or direct invoicing" [publicado, *Solution providers overview*].
- Critérios (faturamento, número de clientes, histórico), prazo e como se pede a linha de crédito: **nao confirmado**. A
  página de inscrição da Meta (https://www.facebook.com/business/marketing-partners/become-a-partner) só diz para entrar
  e preencher o formulário; a página *Get started for Solution Partners*
  (https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-solution-partners.md)
  não traz os critérios. Terceiros dizem que os requisitos variam por especialidade e região [terceiros,
  https://www.engagelab.com/blog/meta-business-partner].
- Moedas da linha: as do item 1.3 (sem BRL, salvo a regra de "Sold-To Brasil" acima, **nao confirmado** para linha de
  crédito).

---

## 2. Os parceiros, lado a lado

Todos somam a tarifa da Meta. Para o Brasil, a Meta cobra **US$ 0,0068** por mensagem de serviço (depois das 1.000
grátis), utilidade e autenticação, e **US$ 0,0625** por marketing [publicado, Bird, tabela que separa a "Meta fee",
https://bird.com/pricing/whatsapp/br; os 0,68 centavo também na página *Pricing* da Meta]. Pagando a Meta direto em
reais, seriam R$ 0,035 (doc 10, **nao confirmado** hoje).

### 2.1 Os três que importam

| | **Gupshup** | **Bird** | **360dialog** |
|---|---|---|---|
| Taxa por mensagem | **US$ 0,001** por modelo enviado e por mensagem de sessão **enviada e recebida**; "Charged on sent event from Meta"; mídia acima de 64 KB sem taxa [publicado, https://www.gupshup.ai/channels/self-serve/whatsapp/pricing] (a documentação de parceiros manda para esta mesma tabela [publicado, https://partner-docs.gupshup.io/docs/pricing.md]) | **US$ 0,005** por mensagem **enviada**, em toda categoria, inclusive as que a Meta não cobra; recebida é grátis [publicado, https://bird.com/pricing/whatsapp/br]. Planos Scale: 10% (US$ 500/mês) ou 20% (US$ 2.500/mês) de desconto na taxa | **Zero** sobre a Meta ("Billed at the Official Meta rate") [publicado, https://docs.360dialog.com/partner/get-started/pricing.md] |
| Taxa fixa | Mensalidade de parceiro: **nao confirmado**. A tabela de preços não cita mensalidade nem planos; a página da carteira diz que a taxa da Meta e a da Gupshup saem do saldo "depending on your plan", o que indica planos de parceiro sem tabela publicada [publicado, commissions.md, revisão cética de 13/11/2026] | Nenhuma obrigatória. Mas sem plano a API envia só **10 por minuto** para a organização inteira; Startup US$ 15/mês (60/min), **Growth US$ 100/mês (2.400/min)**. O valor do plano vira saldo para gastar, não some [publicado, pricing e https://bird.com/docs/knowledge-base/billing/plans-and-pricing] | Plano de parceiro: Starter US$ 300/mês (5 números), +US$ 59 por número; Growth US$ 600 (10), +US$ 30; Premium US$ 1.200 (20), +US$ 18. Em euro: € 250, € 500, € 1.000; +€ 49, € 25, € 15 [publicado, mesma página] |
| As 1.000 grátis da Meta chegam a nós? | **Sim na tabela de preços da Gupshup**: "Service (First 1,000 Service messages are free of WhatsApp fees.)" e a Meta é "billed at actuals" [publicado, mesma página de preços, para a qual a documentação de parceiros aponta; revisão cética de 13/11/2026]. A Meta conta a franquia por número ("Each business phone number has one free tier of 1,000 delivered service messages per month") [publicado, Meta, *Pricing*]. Que valha igual para conta de parceiro na linha de crédito da Gupshup: confirmar por escrito (provável). A taxa de US$ 0,001 da Gupshup continua nessas mensagens | **Sim**: "Meta counts the allowance itself, across every provider on the number, and Bird charges only what Meta reports as billable" [publicado, https://bird.com/docs/knowledge-base/whatsapp/october-2026-pricing-changes]. A taxa da Bird continua em todas: "A zero Meta charge does not by itself remove Bird processing charges" [publicado, pricing/whatsapp/br]. A frase da página de outubro pode ser lida como "a Bird não cobra a franquia"; o modelo usa a leitura mais cara, a da tabela de preços | **Sim**: "the first 1,000 per business phone number each calendar month are free" [publicado, pricing de parceiros] |
| Quem paga a Meta | A Gupshup: o vínculo com a solução "attaches the Gupshup credit line to the WABA" [publicado, https://partner-docs.gupshup.io/docs/partner-hosted-onboarding]. A mesma página diz que o processo de cobrança da solução conjunta é combinado entre o parceiro e a Gupshup, "based on your agreements with Meta": como a Gupshup nos cobra é ponto da conversa de vendas | A Bird: "Bird's credit line pays Meta for the messages you send through Bird", sem forma de pagamento do cliente na Meta [publicado, october-2026-pricing-changes] | A 360dialog: ela faz o "Credit line sharing with the client" [publicado, https://docs.360dialog.com/partner/onboarding/partner-hosted-embedded-signup.md] |
| Moeda e como pagamos | Carteira em **USD** (1 crédito = US$ 1), recarga de US$ 10 a US$ 10.000, por **Stripe ou EBANX** [publicado, https://partner-docs.gupshup.io/docs/commissions.md]. Pix ou boleto pela EBANX: provável, **nao confirmado** | Carteira em **USD ou EUR**, pré-paga; cartão (mínimo 15 na moeda) ou transferência bancária com fatura pro forma; saldo não é devolvido [publicado, https://bird.com/docs/knowledge-base/billing/payment-methods-wallet e refunds-and-wallet-balance]. Reais ou Pix: **nao confirmado** (nenhuma página cita) | **EUR ou USD**, escolhido na entrada. Cartão com taxa de 4%; **Pix e boleto sem taxa da 360dialog**, pela EBANX, ao câmbio da hora, com taxas da EBANX e IOF por nossa conta; fatura da 360Dialog GmbH (Alemanha), sem nota fiscal brasileira [publicado, pricing.md e https://docs.360dialog.com/partner/partner-hub/billing/brazil-pix-and-boleto-payments.md]. A página *Get started as a partner* diz "Credit Card is the only payment method accepted" (conflito entre páginas) |
| Uma conta só para todos os clientes | Sim: carteira do parceiro; "there is no customer-managed wallet" [terceiros, resumo de busca da página de suporte da Gupshup; **nao confirmado** na leitura direta] | Sim: plano, carteira e fatura são da organização; cada cliente pode ser um workspace [publicado, plans-and-pricing] | Sim, no modelo **Partner-Paid**: "one shared balance across all channels" e faturas consolidadas [publicado, https://docs.360dialog.com/partner/get-started/billing-models.md] |
| Como o número do cliente entra | **Nosso** Embedded Signup com o `solutionID` da solução conjunta; a Gupshup aprova a solução pelo gerente de conta (CSM) [publicado, partner-hosted-onboarding] | **Nosso** Embedded Signup por Multi-Partner Solution e depois `POST /v1/organization/workspaces/{id}/whatsapp/numbers`; só para organização com solução ativa (403 ou 409 antes disso); opção `data_localization_region: BR` [publicado, https://bird.com/docs/api/reference/create-organization-workspace-whatsapp-number]. Ou a tela da Bird no painel | **Nosso** Embedded Signup ("Partner-Hosted"), exige Tech Provider aprovado "with a live solution integrated with 360dialog"; ou o fluxo pronto da 360dialog (Integrated Onboarding) [publicado, partner-hosted-embedded-signup] |
| Coexistência (dono segue no app) | Documentada: "No additional enablement is required to use WhatsApp Coexistence"; app 2.24.17+, conta com uns 3 meses de uso e mensagens, **nenhuma forma de pagamento ligada no app**; países fora: só Nigéria e África do Sul, então o Brasil **não está excluído** [publicado, https://partner-docs.gupshup.io/docs/co-existence-closed-beta-phase.md, atualizada em 03/09/2026; o "closed beta" está só no endereço, o texto não fala em beta; revisão cética de 13/11/2026]. Pelo **nosso** Embedded Signup numa Multi-Partner Solution: a página não diz, **nao confirmado** | **Sim**, sem custo a mais; o que o dono manda pelo app segue grátis [publicado, https://bird.com/docs/guides/whatsapp/coexistence e coexistence/connect]. Pelo **nosso** Embedded Signup numa Multi-Partner Solution: a página não diz, **nao confirmado** | **Sim**: o fluxo próprio trata `FINISH_WHATSAPP_BUSINESS_APP_ONBOARDING` [publicado, partner-hosted-embedded-signup] |
| Limites de envio | Os da Meta (por portfólio do cliente; 20 por segundo na coexistência, doc 10). Da Gupshup: **nao confirmado** | Os da Meta mais os da Bird por plano (10, 60, 2.400, 4.800 a 18.000 envios por minuto) | Os da Meta; até 1.000 por segundo no plano Scale [publicado] |
| Webhooks | Webhooks do portal de parceiros (páginas de eventos); detalhes **nao confirmado** | 3 (sem plano e Startup), 10 (Growth), 25 (Scale) endereços, com entrega e leitura [publicado, pricing] | Webhook do Partner Hub obrigatório no fluxo próprio [publicado] |
| Instagram pelo mesmo parceiro | Sem página própria (só menção num item da API) [publicado, índice https://partner-docs.gupshup.io/llms.txt]. **nao confirmado** | Não há produto Instagram na lista de preços publicada (a ferramenta da Bird recusa "instagram"; a página antiga dá 404) [publicado, 13/11/2026] | Não citado nas páginas de preço e no índice de parceiros [publicado] |
| Quem pode abrir | Tech Provider da Meta + solução conjunta aprovada; empresa nova no Brasil: **nao confirmado** | Conta self-serve com e-mail; endereço de cobrança e situação fiscal antes do 1º pagamento; região de dados `us1` ou `eu1`, que não muda depois [publicado, payment-methods-wallet e https://bird.com/docs/knowledge-base/policies/supported-countries]. A Multi-Partner Solution exige Tech Provider (logo, CNPJ) | "A registration as Meta Tech Provider" e "A registered company" [publicado, https://docs.360dialog.com/partner/get-started/quickstarts/get-started-as-a-partner.md] |
| Contrato | Termos de parceiro (https://www.gupshup.ai/partner-terms-of-use, não lidos por inteiro); prazo e multa: **nao confirmado** | Sem plano: sem contrato. Planos mensais. Contrato com mínimo só se negociado [publicado, plans-and-pricing] | Mês a mês, ciclo de calendário, proporcional; plano cobrado na ativação do Partner Hub [publicado] |

### 2.2 Os outros

| Parceiro | Taxa | Por que fica fora (ou como reserva distante) | Fonte |
|---|---|---|---|
| **Twilio** | US$ 0,005 por mensagem, **enviada ou recebida**; US$ 0,001 por mensagem que falha; "Pricing current as of September 2026"; sem mensalidade publicada | Cobra a entrada também: quase o dobro da Bird. "Meta bills Twilio", programa de Tech Provider grátis, 200 clientes novos por 7 dias. Coexistência: sem página da Twilio; um concorrente diz que não tem [terceiros, chakrahq.com]: **nao confirmado**. Instagram: **nao confirmado** | [publicado] https://www.twilio.com/en-us/whatsapp/pricing e https://www.twilio.com/docs/whatsapp/isv/tech-provider-program/faq |
| **Infobip** | Preço total para o Brasil: utilidade, autenticação e mensagem livre **US$ 0,009909** (a Meta é 0,0068, então uns **US$ 0,0031** da Infobip); marketing US$ 0,096449; também em euro | Tabela publicada, mas pacote, mínimo e moeda de pagamento: "Contact sales". Se as 1.000 grátis passam: **nao confirmado**. Programa de Tech Provider com Embedded Signup próprio e coexistência documentados | [publicado] https://www.infobip.com/whatsapp-business/pricing, https://www.infobip.com/docs/whatsapp/tech-provider-program/isv-to-tech-provider.md, https://www.infobip.com/docs/whatsapp/manage-integration/coexistence |
| **Sinch** | Não publicada; a comunidade da Sinch diz que a taxa dela vale também nas mensagens recebidas e nas 1.000 grátis da Meta | Fale com vendas | [publicado em fórum da Sinch, não aberto hoje: https://community.sinch.com/t5/WhatsApp/Sinch-WhatsApp-Business-API-Pricing-Frequently-Asked-Questions/m-p/6867]; artigo de suporte da Sinch deu 403 |
| **Zenvia** (Brasil) | Pacotes em reais: mensagem de serviço **R$ 0,069 a R$ 0,056** (Meta inclusa; as 1.000 grátis valem); modelo **R$ 0,55 a R$ 0,47**, qualquer categoria; mais plano de software (Starter R$ 0 com 100 "Interactionz", extra R$ 2,50 cada; Specialist R$ 600) e ativação de R$ 649 para WhatsApp | **Fora:** vende a plataforma de atendimento dela, cobra por "Interactionz" e o modelo de utilidade sai 15 vezes a Meta. Tem nota em reais, Instagram grátis no pacote e API inclusa, mas não é feita para outro software revender | [publicado] https://zenvia.com/precos/ |
| **Blip** (Brasil) | Planos Plus e Super com conversas inclusas (extra R$ 1,40 e R$ 1,25); preços dos planos e do WhatsApp no Enterprise: fale com vendas | **Fora:** vende a plataforma dela; sem produto para software parceiro | [publicado] https://www.blip.ai/precos/ |
| **Positus / Robbu** (Brasil) | Não publicada: fale com vendas | API para quem programa, coexistência e Embedded Signup citados; cobrança, moeda e quem paga a Meta não aparecem. Vale uma cotação como alternativa em reais | [publicado] https://docs.robbu.global/en/positus/getting-started/introduction |

Não achei hoje um parceiro brasileiro com preço público por mensagem para software parceiro. A única forma de ter conta
em reais com nota brasileira parece ser cotação com Positus, Sinch Brasil ou Infobip Brasil (**nao confirmado**).

### 2.3 Instagram: a Meta não cobra por mensagem

- "The Messenger Platform is free to use" [publicado, Meta, *Messenger Platform overview*, lida em 13/11/2026,
  https://developers.facebook.com/documentation/business-messaging/messenger-platform/overview.md]. A mensagem do
  Instagram passa por essa plataforma; a página de Instagram Messaging não fala de preço e diz que a janela "For most
  user actions, it lasts 24 hours" [publicado,
  https://developers.facebook.com/documentation/business-messaging/instagram-messaging/overview]. Uma página da Meta
  dizendo com todas as letras "Instagram messages are free": **nao confirmado** (a confirmação é por ausência de tarifa
  e pela frase da Messenger Platform).
- Exceção: o Meta Business Agent cobra por token também no Instagram, segundo terceiros [terceiros,
  https://www.elev8or.io/blog/engage/meta-business-agent-instagram-dms]; não é o nosso caso.
- **Conclusão:** o Instagram liga direto no app da Luvela, pela API da Meta, sem parceiro. Exige conta profissional do
  Instagram e App Review da permissão de mensagens (a página cita `instagram_manage_messages`). O custo por mensagem é só
  a nossa IA. Na régua, "Mensagens para clientes" pode dizer "WhatsApp e Instagram" sem mudar a conta.

### 2.4 Impostos sobre a conta de fora

Todos os três parceiros faturam de fora do Brasil (Bird na Holanda, 360Dialog GmbH na Alemanha, Gupshup: entidade
**nao confirmado**). Na compra com cartão internacional entra o IOF de 3,5% (já no câmbio do estudo). Sobre importação de
serviço podem incidir IRRF, PIS/COFINS-Importação, CIDE e ISS, com alíquotas que as fontes dão de forma diferente; se
valem para pagamento por cartão ou carteira pré-paga e como ficam no Simples Nacional: **nao confirmado**, pergunta para o
contador [terceiros: https://www.rotinafiscal.com.br/operacoes-fiscais/importacao-de-servicos;
https://www.ozai.com.br/?p=17519]. As contas da seção 3 **não** incluem esses tributos.

---

## 3. Quanto custa à Luvela por empresa, por mês

Mensagens do mês de `scripts/pricing_study.py` (`mensagens_mes`, premissas do estudo: 1,2 conversa por cliente, 5
respostas por conversa, 1,3 modelo de utilidade por cliente, 10% vindo de anúncio, 1.000 grátis por número, o cliente
manda tantas quanto recebe):

| Clientes no mês | Cobradas pela Meta (serviço + utilidade) | Enviadas no total | Recebidas |
|---|---|---|---|
| 100 | 117 | 730 | 600 |
| 300 | 971 | 2.190 | 1.800 |
| 1.000 | 5.570 | 7.300 | 6.000 |
| 2.000 | 12.140 | 14.600 | 12.000 |

Fórmulas (em US$, vezes 5,8108):

- **Gupshup:** cobradas × 0,0068 + (enviadas + recebidas) × 0,001
- **Bird:** cobradas × 0,0068 + enviadas × 0,005 (com Scale 500: × 0,0045)
- **360dialog:** cobradas × 0,0068 + taxa do número (US$ 59 no Starter, US$ 30 no Growth, US$ 18 no Premium, valor marginal de cada número a mais)

| Por empresa, por mês | 100 clientes | 300 clientes | 1.000 clientes | 2.000 clientes |
|---|---|---|---|---|
| **Gupshup** | **R$ 12,35** | **R$ 61,55** | **R$ 297,37** | **R$ 634,26** |
| **Bird** (sem desconto) | R$ 25,83 | R$ 102,00 | R$ 432,18 | R$ 903,88 |
| Bird com Scale 500 (−10%) | R$ 23,71 | R$ 95,63 | R$ 410,97 | R$ 861,46 |
| **360dialog** Premium (US$ 18 por número) | R$ 109,22 | R$ 142,96 | R$ 324,68 | R$ 584,29 |
| 360dialog Starter (US$ 59 por número) | R$ 347,46 | R$ 381,20 | R$ 562,93 | R$ 822,53 |
| Referência: Meta em dólar, sem parceiro | R$ 4,62 | R$ 38,37 | R$ 220,09 | R$ 479,69 |
| Referência: empresa paga a Meta em reais (E1) | R$ 4,10 | R$ 33,99 | R$ 194,95 | R$ 424,90 |
| Fora do páreo: Twilio | R$ 43,26 | R$ 154,29 | R$ 606,51 | R$ 1.252,53 |
| Fora do páreo: Infobip (estimativa, se as 1.000 grátis passarem) | R$ 17,81 | R$ 77,93 | R$ 351,97 | R$ 743,45 |

O que a tabela mostra:

- **A Gupshup é a mais barata em todas as faixas.** Ela cobra 5 vezes menos que a Bird por mensagem, mas cobra também
  as recebidas; mesmo assim sai de 30% a 52% abaixo da Bird.
- **A 360dialog só compensa em empresa grande** e com muitos números no plano Premium (20 ou mais). No nosso mix, 75%
  das empresas ficam até 300 clientes (premissa do estudo), onde a taxa fixa por número pesa mais que tudo.
- **Custos que não são por empresa:** Bird Growth, US$ 100 por mês para a organização (vira saldo, então só pesa nos
  primeiros meses, com poucos clientes); 360dialog, o plano de parceiro inteiro (US$ 300 a US$ 1.200). Gupshup: taxa
  fixa **nao confirmado**.
- **Pagar a Meta em dólar sai uns 13% mais caro** que em reais (R$ 0,0395 contra R$ 0,035 por mensagem cobrada), por
  causa do IOF e do câmbio.
- **Sobre a régua:** em 300 clientes, a linha "Mensagens para clientes" custaria à Luvela uns R$ 62 (Gupshup) ou
  R$ 102 (Bird). O preço dessa linha sai do `pricing_study.py` com as entradas da seção 5.

---

## 4. Recomendação

| Quando | O quê | Por quê |
|---|---|---|
| **Lançamento** | **Gupshup**, por Multi-Partner Solution, com o **nosso** Embedded Signup e coexistência; carteira em dólar recarregada pela EBANX | A mais barata em todas as faixas (R$ 12 a R$ 634 por empresa); linha de crédito dela paga a Meta; Embedded Signup próprio e coexistência documentados. **Só assina se a conversa da seção 6 confirmar os 4 pontos** |
| **Reserva** | **Bird**, pelo mesmo caminho, no plano Growth (US$ 100 por mês, que viram saldo) | Tudo publicado e conferido hoje: Multi-Partner Solution por API, franquia de 1.000 repassada, coexistência, dados no Brasil, conta self-serve sem contrato. Custa uns 43% a 109% a mais por empresa que a Gupshup |
| **Instagram** | Direto na Meta, sem parceiro | A Meta não cobra por mensagem; nenhum dos três parceiros tem produto de Instagram publicado |
| **Solution Partner próprio** | **Não planejar agora.** Reavaliar quando a conta de mensagens passar de uns US$ 5.000 por mês ou de umas 300 empresas (premissa) | Processo longo, critérios não publicados, linha de crédito sem BRL e a Luvela vira responsável pela conta de todos os clientes. A economia é a taxa do parceiro (na Gupshup, uns R$ 0,006 por mensagem), que só vira dinheiro em escala |

**Como o código fica igual nos dois:** a Luvela é Tech Provider e hospeda o Embedded Signup com o `solutionID` do
parceiro escolhido. O que muda é só o "provedor de envio" (chamada de envio, webhook, leitura do custo). Trocar de
Gupshup para Bird depois exige que cada cliente compartilhe a conta com o novo parceiro e troque a linha de crédito, e
como isso acontece sem parar o envio é **nao confirmado** (seção 1.2). Por isso a escolha é feita antes do primeiro
cliente real.

**Riscos que continuam:** a Luvela passa a pagar a mensagem antes de receber a mensalidade (carteira pré-paga); o
calote vira nosso. A conta da Meta muda só em 01/01, 01/04, 01/07 e 01/10, com um mês de aviso [publicado, Meta,
*Pricing*]; a régua precisa ser revista nessas datas. E o risco da régua continua sendo o número de respostas por
conversa (`PRECOS_ESTUDO.md`, sensibilidade): "uma resposta, um balão" vale dinheiro.

---

## 5. Entradas exatas para o modelo de preço (`scripts/pricing_study.py`)

| Constante sugerida | Valor | Fonte (lida em 13/11/2026) |
|---|---|---|
| `META_USD_POR_MENSAGEM` | 0,0068 (serviço, utilidade, autenticação, Brasil) | Bird, https://bird.com/pricing/whatsapp/br; Meta, *Pricing* (0,68 centavo) |
| `META_USD_MARKETING` | 0,0625 | Bird, mesma página |
| `META_SERVICO_GRATIS` | 1.000 por número por mês | Meta, *Pricing* |
| `GUPSHUP_USD_POR_MENSAGEM` | 0,001, em enviadas **e** recebidas (sessão) e modelos enviados | https://www.gupshup.ai/channels/self-serve/whatsapp/pricing |
| `GUPSHUP_FIXO_USD` | **nao confirmado** (usar 0 até a cotação) | partner-docs.gupshup.io |
| `BIRD_USD_POR_ENVIADA` | 0,005 (Scale 500: 0,0045; Scale 2.500: 0,004) | https://bird.com/pricing/whatsapp/br |
| `BIRD_DEPOSITO_MINIMO_USD` | 100 por mês para a organização (Growth, 2.400 envios por minuto); vira saldo | mesma página |
| `D360_NUMERO_USD` | 59 (Starter), 30 (Growth), 18 (Premium) por número a mais por mês | https://docs.360dialog.com/partner/get-started/pricing.md |
| `D360_PLANO_USD` | 300 (5 números), 600 (10), 1.200 (20) por mês | mesma página |
| `D360_TAXA_CARTAO` | 4% (Pix e boleto: 0% da 360dialog, mais EBANX e IOF) | mesma página e brazil-pix-and-boleto-payments |
| `TWILIO_USD_POR_MENSAGEM` | 0,005 enviada ou recebida; 0,001 por falha | https://www.twilio.com/en-us/whatsapp/pricing |
| `INFOBIP_USD_TOTAL_BR` | 0,009909 por utilidade/serviço (Meta inclusa); 0,096449 marketing | https://www.infobip.com/whatsapp-business/pricing |
| `FX` | 5,8108 (PTAX 12/11/2026 + IOF 3,5%) | já no script |
| Mensagens por cliente | as do estudo; `recebidas = servico` (premissa) | `mensagens_mes` |

Para a régua: a linha "Mensagens para clientes" de cada degrau é o custo da Gupshup (ou Bird) no topo do degrau,
mais imposto, perdas e a margem que o Luiz decidir para essa linha. A tela mostra o plano, "Mensagens para clientes" e
o total; o nome "Meta" não aparece para o dono.

---

## 6. O que o Luiz precisa fazer

**Antes de qualquer parceiro (a mesma lista da pesquisa 10, seção 5.1):** CNPJ, verificação da empresa na Meta, App
Review e Tech Provider aprovado. Sem isso, nenhum dos três liga o número de um cliente pelo nosso Embedded Signup.

**Conversa com a Gupshup (eu preparo o roteiro; ele marca e conversa):** confirmar por escrito, antes de assinar:

1. Se existe mensalidade ou mínimo para parceiro, e se a taxa de US$ 0,001 vale para nós como parceiro.
2. Se a carteira em dólar aceita **Pix ou boleto pela EBANX**, quem emite a fatura e se dá para ter nota em reais.
3. Se a coexistência funciona para números do **Brasil** pelo nosso Embedded Signup numa Multi-Partner Solution (a
   página deles não exclui o Brasil e não fala em beta, mas não cita esse caminho).
4. Se a franquia de 1.000 da Meta, que a tabela de preços deles já dá como grátis, vale igual para as contas na linha
   de crédito da Gupshup, e o que acontece com a conta em dólar depois de 01/07/2027 (regra do real da Meta, seção 1.3).

Se uma dessas respostas for ruim, seguimos com a Bird.

**Para abrir a conta (quem clica é ele, não eu):**

- **Gupshup:** criar a solução conjunta com o CSM usando o ID do app da Gupshup que a documentação dá
  (2281283925530161), cadastrar a Luvela no portal de parceiros com o `solutionID`, criar a carteira e recarregar antes
  do primeiro cliente.
- **Bird (reserva, pode ser aberta já para conhecer o painel):** criar a conta com o e-mail da Luvela, escolher a
  região de dados com cuidado (não muda depois; para LGPD, conversar comigo antes), endereço de cobrança e situação
  fiscal; mais tarde, pedir a habilitação de Multi-Partner Solution e assinar o plano Growth.
- **Contador:** IOF e tributos sobre serviço contratado de fora (seção 2.4).

---

## 7. Perguntas que ficam abertas

1. Gupshup: mensalidade de parceiro, Pix/boleto, coexistência no Brasil, entidade que fatura.
2. Clientes brasileiros na linha de crédito de parceiro estrangeiro precisam ir para BRL até 30/06/2027?
3. Mensagem que a Luvela manda direto pela Cloud API numa conta de Multi-Partner Solution paga a taxa do parceiro?
4. Como trocar de parceiro sem parar o envio no novo modelo de contas da Meta.
5. Critérios, prazo e moeda para virar Solution Partner.
6. Tributos de importação de serviço pagos por cartão ou carteira, no Simples Nacional.
7. Preço de Infobip, Sinch e Positus para software parceiro, em reais, com nota.
8. Uma página da Meta que diga, com todas as letras, que a mensagem do Instagram é grátis.

## 8. Fontes (todas lidas em 13/11/2026)

**Meta**
- Solution providers overview: https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/overview.md
- Multi-Partner Solutions: https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/multi-partner-solutions.md
- Share and revoke credit lines: https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/share-and-revoke-credit-lines.md
- Get started for Solution Partners: https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/get-started-for-solution-partners.md
- Migrating WABAs among Solution Partners: https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/support/migrating-wabas-among-solution-partners-via-embedded-signup
- Pricing: https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing.md
- Messenger Platform overview: https://developers.facebook.com/documentation/business-messaging/messenger-platform/overview.md
- Instagram Messaging overview: https://developers.facebook.com/documentation/business-messaging/instagram-messaging/overview
- Become a partner: https://www.facebook.com/business/marketing-partners/become-a-partner

**Parceiros**
- Bird: https://bird.com/pricing/whatsapp/br; https://bird.com/docs/knowledge-base/whatsapp/october-2026-pricing-changes; https://bird.com/docs/api/reference/create-organization-workspace-whatsapp-number; https://bird.com/docs/knowledge-base/billing/payment-methods-wallet; https://bird.com/docs/knowledge-base/billing/plans-and-pricing; https://bird.com/docs/knowledge-base/billing/refunds-and-wallet-balance; https://bird.com/docs/guides/whatsapp/coexistence; https://bird.com/docs/guides/whatsapp/coexistence/connect; https://bird.com/docs/knowledge-base/policies/supported-countries
- Gupshup: https://www.gupshup.ai/channels/self-serve/whatsapp/pricing; https://partner-docs.gupshup.io/docs/pricing.md; https://partner-docs.gupshup.io/docs/partner-hosted-onboarding; https://partner-docs.gupshup.io/docs/commissions.md; https://partner-docs.gupshup.io/docs/co-existence-closed-beta-phase.md; https://partner-docs.gupshup.io/llms.txt
- 360dialog: https://360dialog.com/pricing; https://docs.360dialog.com/partner/get-started/pricing.md; https://docs.360dialog.com/partner/get-started/billing-models.md; https://docs.360dialog.com/partner/partner-hub/billing/brazil-pix-and-boleto-payments.md; https://docs.360dialog.com/partner/onboarding/partner-hosted-embedded-signup.md; https://docs.360dialog.com/partner/get-started/quickstarts/get-started-as-a-partner.md
- Twilio: https://www.twilio.com/en-us/whatsapp/pricing; https://www.twilio.com/docs/whatsapp/isv/tech-provider-program/faq
- Infobip: https://www.infobip.com/whatsapp-business/pricing; https://www.infobip.com/docs/whatsapp/tech-provider-program/isv-to-tech-provider.md; https://www.infobip.com/docs/whatsapp/manage-integration/coexistence
- Sinch: https://community.sinch.com/t5/WhatsApp/Sinch-WhatsApp-Business-API-Pricing-Frequently-Asked-Questions/m-p/6867 (via busca)
- Zenvia: https://zenvia.com/precos/
- Blip: https://www.blip.ai/precos/
- Positus/Robbu: https://docs.robbu.global/en/positus/getting-started/introduction

**Terceiros**
- Meta Business Partner: https://www.engagelab.com/blog/meta-business-partner
- Twilio sem coexistência (concorrente): https://chakrahq.com/article/whatsapp-coexistence-chakra-twilio-migrate-change/
- Meta Business Agent no Instagram: https://www.elev8or.io/blog/engage/meta-business-agent-instagram-dms
- Importação de serviços: https://www.rotinafiscal.com.br/operacoes-fiscais/importacao-de-servicos; https://www.ozai.com.br/?p=17519

**Neste repositório**
- `docs/research/10-whatsapp-2026.md`, `docs/PRECOS_ESTUDO.md`, `scripts/pricing_study.py` (`mensagens_mes`, `FX`)
