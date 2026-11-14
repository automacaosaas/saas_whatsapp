# 15 · Como os outros cobram as mensagens do WhatsApp (novembro de 2026)

> Pesquisa de 13/11/2026, para o pedido do Luiz no mesmo dia: ver como outros agentes de IA e ferramentas de
> atendimento cobram as mensagens do WhatsApp, o que é mais fácil para o dono de um negócio pequeno (a maioria é MEI) e
> qual jeito a Luvela deve usar, com a opção de "pagar a Meta direto" para quem atende mais de 1.000 clientes.
> Parte de `docs/PRECOS_ESTUDO.md` (opção E, a régua), `docs/research/10-whatsapp-2026.md` e
> `docs/research/14-meta-inclusa-parceiros.md` (Gupshup e Bird como parceiros que pagam a Meta por nós) e não repete o
> que lá está certo. Nada foi alterado no código, nenhuma conta foi criada, nenhuma mensagem foi enviada.
>
> **Marcas:** **[publicado]** é o que a página do próprio fornecedor diz, com link, lida em 13/11/2026; **[terceiros]**
> é blog, imprensa ou concorrente; **[derivado]** é conta minha em cima de números publicados; **[premissa]** é
> suposição para conta; **nao confirmado** é o que não consegui conferir hoje numa fonte primária.

---

## Resumo para o Luiz

1. Olhei 28 produtos. Quase todos cobram a mensalidade de um lado e as mensagens da Meta de outro, numa linha separada.
2. A maioria (13 dos 15 que dizem quem paga a Meta) cobra as mensagens na própria conta: saldo pré-pago, pacote ou conta depois do uso.
3. Poucos (Kommo, Chatsac) mandam o dono pôr o cartão na Meta. É o mais barato, mas o dono fica com duas contas.
4. Os preços muito baixos (R$ 99 com mensagens sem limite) são de conexão pelo QR code do WhatsApp Web: não é oficial e o número pode ser banido.
5. O que mais irrita cliente: o saldo acaba e o robô para sem aviso, a conta de excedente chega sem aviso, e a taxa escondida em cima da Meta.
6. Para quem atende até uns 185 clientes por mês, a Meta quase não cobra (R$ 2 a R$ 6). O que pesa no preço é o assistente, não a mensagem.
7. Recomendo para os pequenos: **uma conta só**, preço fechado do degrau com a linha "Mensagens para clientes" (60 clientes: R$ 137 + R$ 15 = R$ 152).
8. Recomendo para quem atende mais de 1.000: oferecer também **"pagar as mensagens direto à Meta"** (1.200 clientes: R$ 648 em vez de R$ 937).
9. Nunca pôr lucro em cima das mensagens: com 60% de margem nelas, 400 clientes custariam R$ 697 em vez de R$ 364.
10. Avisar aos 80% e nunca cortar conversa nem mandar conta-surpresa: é o que os concorrentes erram.
11. Tudo isso só liga depois do CNPJ e de a Luvela virar Tech Provider da Meta (pesquisas 10 e 14).

---

## 1. Por que o jeito de cobrar importa tanto agora

Desde **01/10/2026** a Meta cobra cada resposta dentro da janela de 24 horas depois das **1.000 grátis por número por
mês**, e cobra também os lembretes (modelos de utilidade) mesmo com a janela aberta. Para o Brasil: US$ 0,0068 por
mensagem de serviço ou utilidade (R$ 0,035 na conta em reais, **nao confirmado** hoje) e US$ 0,0625 por marketing
[publicado, Meta, *Pricing*, https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing.md; pesquisa
10, seção 4.1]. A imprensa confirma a leitura: "Responder cliente no WhatsApp passa a ter custo para empresas a partir de
hoje", com R$ 0,035 por mensagem e 1.000 grátis [terceiros, Forbes Brasil, 01/10/2026,
https://forbes.com.br/forbes-tech/2026/10/responder-cliente-no-whatsapp-passa-a-ter-custo-para-empresas-a-partir-de-hoje/].

Isso mudou o problema de todo mundo que vende atendimento no WhatsApp: antes a resposta era grátis e só os disparos
custavam; agora cada balão a mais custa. Um robô que quebra uma resposta em cinco balões paga cinco vezes [terceiros,
Viva, 15/10/2026, https://viva.com.br/tecnologia/taximetro-do-whatsapp-veja-como-diminuir-o-custo-das-conversas-com-robos.html].

**Duas divergências que encontrei, para não confundir:**

- Janela grátis de quem chega por anúncio: a Meta fala em até **7 dias** (pesquisa 10); a Forbes e a Octadesk falam em
  **72 horas**. Vale a página da Meta.
- O Meta Business Agent (o robô da própria Meta) **no app WhatsApp Business** é grátis até um limite; pela API ele cobra
  por token (US$ 0,04 a 0,05 por mensagem). São dois produtos diferentes (seção 2.4).

---

## 2. A auditoria, produto por produto

Para cada um: a conexão (API oficial da Meta ou QR code do WhatsApp Web), quem paga a Meta, as palavras que usam e
onde, o que acontece no limite e o que mudaram depois de 01/10/2026. Onde a página não diz, está escrito
**nao confirmado**. Os preços são os da página na data da leitura.

### 2.1 Atendentes de IA e ferramentas de chat brasileiras

| Produto | Preço de entrada | Conexão | Quem paga a Meta | Palavras que usam (onde) | No limite | Depois de 01/10/2026 | Fonte |
|---|---|---|---|---|---|---|---|
| **BotConversa** | Starter R$ 189, Pro + API Oficial R$ 199 por mês | Starter: **sem conexão oficial** (QR, segundo terceiros); Pro: API oficial com coexistência | O dono, por uma **Carteira pré-paga** separada da assinatura | "A Meta cobra cada mensagem enviada"; sem taxa extra do BotConversa (página de preços) | Pro inclui 5.000 interações do Agente de IA; o excedente é descontado da Carteira. Carteira vazia: **nao confirmado** | **nao confirmado** | [publicado] https://www.botconversa.com.br/ ; [terceiros, concorrente] https://dealism.ai/pt/blog/botconversa-price-setup-whatsapp-api-review |
| **Dealism** | Light grátis, Starter R$ 99, Pro R$ 199 | Light: "WhatsApp App" por aparelho conectado (QR, app de computador ligado); Starter e Pro: WABA oficial, com coexistência | **nao confirmado** (a página de preços não fala da Meta) | Limite em créditos de IA por dia: "Créditos base dos planos pagos são adicionados automaticamente todos os dias" (página de preços) | Créditos do dia acabam; o que acontece com a resposta: **nao confirmado** | **nao confirmado** | [publicado] https://dealism.ai/pt/pricing ; https://dealism.ai/pt/help/connect-whatsapp-to-dealism |
| **Zaia** | R$ 250 por vaga (R$ 125 no anual), com R$ 25 de IA | Dois canais listados: "WhatsApp Official" e "WhatsApp Waha" (o segundo tem nome de um projeto de WhatsApp Web; a página não explica: **nao confirmado**) | **nao confirmado** | Nada sobre a Meta na página de preços | Créditos de IA e 5.000 execuções por vaga; o que acontece ao acabar: **nao confirmado** | **nao confirmado** | [publicado] https://www.zaia.app/ ; https://docs.zaia.app/channels/channel-types/whatsapp-official |
| **SocialHub** | Essencial R$ 299 | **nao confirmado** | **nao confirmado** | "créditos/mês" por plano (2.500 a 20.000), sem dizer o que pagam | **nao confirmado** | **nao confirmado** | [publicado] https://socialhub.pro/precos/ |
| **Fonio** | Solo R$ 499 (R$ 399 no anual), "Ideal para até 450 conversas/mês" | **nao confirmado** | **nao confirmado** | Única menção à Meta é sobre cópias de dados | Preço de conversa extra: não publicado | **nao confirmado** | [publicado] https://www.fonio.ai/pt-br/planos |
| **Leadster** | Preço oficial não encontrado (terceiros citam R$ 134 a R$ 142) | **nao confirmado** | **nao confirmado** | **nao confirmado** | **nao confirmado** | **nao confirmado** | [terceiros] https://www.useinvent.com/pt-BR/blog/leadster-vs-invent-qual-combina-com-seu-negocio |
| **Umbler Talk** | R$ 99,90 por atendente (mínimo 2) | API oficial: "utiliza a API oficial do WhatsApp e segue todas as diretrizes da plataforma" | **nao confirmado** (a página não fala) | Nada sobre a Meta | **nao confirmado** | **nao confirmado** | [publicado] https://a.umbler.com/br/talk/ |
| **Huggy** | Página de preços fora do ar (404) | Parceira oficial da Meta (página institucional) | **nao confirmado** | **nao confirmado** | **nao confirmado** | Títulos de reclamação pública sobre cobrança de mensagens de serviço depois da mudança da Meta (conteúdo não aberto) | [terceiros] busca em reclameaqui.com.br, 13/11/2026 |
| **Chatsac** | R$ 75 por usuário (Starter) | API oficial; Chatsac é Tech Provider; o dono mantém o número | **O dono, direto à Meta**: "O Chatsac cobra só a plataforma" | "Sem taxa em cima da Meta" (página de preços); explica as 1.000 grátis por número | Cota de contatos ativos (300 a 8.000) e de créditos de IA; ao passar: **nao confirmado** | Página já explica as 1.000 grátis e a cobrança da 1.001ª | [publicado] https://chatsac.com/pt-BR/precos |
| **Poli Digital** | Entrada com 3 usuários (valores na página sem moeda clara) | API oficial (pelo artigo de custos) | **A Poli cobra o uso da Meta num boleto separado**, depois do mês; o dono não põe cartão na Meta | "Quem define e cobra o valor é a Meta, não a Poli"; dois boletos para que "você enxerga exatamente o que está pagando, e para quem" (central de ajuda) | Pós-pago: paga o que usou no mês anterior. Teto: **nao confirmado** | Separou os boletos "a partir de agosto" (ano não citado) e avisou que a mensagem de serviço passa a ser cobrada em 1º de outubro | [publicado] https://ajuda.poli.digital/pt/articles/24300-como-funcionam-os-custos-das-mensagens-da-api ; https://ajuda.poli.digital/pt/articles/24349-faturamento-poli-por-que-agora-voce-recebe-dois |
| **Octadesk** | Care R$ 1.399 com 1.500 "conversas" (DAUs) | API oficial em todo plano | Conversas: **dentro do plano** (DAU = contato com conversa ativa em 24 h). Modelos: tarifa da Meta à parte, por modelo | "Você pagou apenas a tarifa da Meta pelo template"; "O DAU só existe quando existe conversa" (página de preços) | "Você recebe alertas automáticos antes de atingir o limite"; compra blocos de 500 DAUs, avulsos ou mensais, pré-pagos | Modelo por DAU; mudança específica de outubro: **nao confirmado** | [publicado] https://www.octadesk.com/precos |
| **RD Station Conversas** (agora RD Atendimento) | Basic R$ 989 por mês, até 1.000 clientes atendidos; ativação de WhatsApp R$ 1.999 | API oficial | **Carteira de Créditos da RD**, em reais, mínimo R$ 300, validade 12 meses, ou pós-pago | "Se a sua carteira ficar zerada, o envio de mensagens continua normalmente" e o excedente vai para a fatura seguinte (página de planos) | Clientes atendidos acima do plano: cobrados por cliente na fatura seguinte | Publicou página própria: cortou o preço por mensagem "em até 61%"; serviço e utilidade a **R$ 0,04 nos créditos** ou **R$ 0,05 no pós-pago**; marketing R$ 0,39 ou R$ 0,45 | [publicado] https://www.rdstation.com/planos/conversas/ ; https://www.rdstation.com/nova-precificacao-meta-2026/ |
| **Zenvia** | Starter R$ 0 de software + pacote de canal a partir de R$ 100; ativação R$ 649 | API oficial (exige CNPJ) | **Pacote pré-pago da Zenvia**, com a Meta dentro do preço por envio | "As primeiras 1.000 mensagens de serviço do mês são gratuitas, sendo cobrado apenas o volume excedente"; modelo a uns R$ 0,55 (pacote de R$ 100) até R$ 0,47 | Excedente vai para a fatura: "Caso queira um pacote sem excedentes, adicione um pacote de maior valor" | Página já com a franquia de 1.000; promoção de 10% até 30/11/2026 | [publicado] https://zenvia.com/precos/ |
| **Nuvem Chat** (Nuvemshop) | Sem mensalidade: por conversa atendida pela IA, R$ 1,50 (plano grátis da loja) a R$ 0,70 | API oficial (pela Nuvemshop) | **A Nuvemshop cobra a Meta na mesma fatura da loja**, em linha separada "Meta WhatsApp" | "Nuvemshop, em parceria com a Meta, oferece gratuidade nos custos do WhatsApp nas primeiras 1.000 mensagens"; "unificado na mesma fatura" (central de ajuda) | Sem teto publicado. Fatura atrasada: 7 dias de tolerância, depois a IA para de responder conversas novas, com aviso por e-mail antes | **Muda de "por conversa" para "por mensagem" em dezembro de 2026**, com fatura intermediária em 30/11/2026 (a FAQ diz novembro: conflito na própria página) | [publicado, atualizado em 12/11/2026] https://atendimento.nuvemshop.com.br/pt_BR/nuvem-chat/como-funciona-a-cobran-a-do-nuvem-chat-na-nuvemshop ; https://atendimento.nuvemshop.com.br/pt_BR/ativar-nuvem-chat/qual-o-custo-do-nuvem-chat |

### 2.2 Ferramentas de fora vendidas no Brasil

| Produto | Preço de entrada | Conexão | Quem paga a Meta | Palavras que usam (onde) | No limite | Depois de 01/10/2026 | Fonte |
|---|---|---|---|---|---|---|---|
| **SleekFlow** | Essential R$ 259; Pro R$ 569; número de WhatsApp R$ 79 por mês | API oficial | **Saldo de créditos na SleekFlow** (por conta Meta ou por WABA), recarga manual ou automática pelo Stripe | "A Meta cobra pelas mensagens enviadas pela API do WhatsApp Business com base em cada mensagem entregue" (central de ajuda) | Saldo negativo: envio **suspenso** até recarregar. Contatos ativos: soma 100 por vez sozinha, a R$ 99 por 100 | Central atualizada em 05/11/2026 com as regras novas | [publicado] https://sleekflow.io/pt-br/pricing ; https://help.sleekflow.io/pt_BR/whatsapp/pricing ; https://help.sleekflow.io/pt_BR/tagihan-whatsapp |
| **Wati** | Growth R$ 239 (anual), 500 contatos ativos | API oficial | **Créditos Wati** numa Carteira, com recarga automática só em dólar | "Créditos Wati são a moeda usada para enviar mensagens"; sem crédito "você não poderá enviar nenhuma mensagem, incluindo campanhas e mensagens automatizadas" (central de ajuda) | **Para tudo**, até as respostas automáticas | Artigo em português atualizado em 21/10/2026. Um concorrente mediu a tarifa da Wati em **1,2 vez a Meta no serviço e 1,8 vez na utilidade** [terceiros] | [publicado] https://www.wati.io/pricing/ ; https://support.wati.io/pt-BR/articles/16954666-alteracoes-nos-precos-da-whatsapp-business-platform-api-mensagens-de-servico-e-anuncios-de-click-to-message ; [terceiros] https://www.eesel.ai/pt/blog/wati-pricing |
| **Kommo** | US$ 20 por usuário (mínimo 6 meses) | API oficial; e também o **WhatsApp Lite**, integração grátis por QR code do aparelho conectado | **O dono, direto à Meta** | "A Meta cobra essas taxas diretamente e separadamente da sua assinatura Kommo"; "A Kommo não cobra por mensagens do WhatsApp"; manda pôr o pagamento "na Central de Cobrança da Meta" (blog e suporte) | Sem forma de pagamento na Meta, as respostas depois das 1.000 grátis não são entregues | Suporte atualizado em 21/10/2026; blog de 30/09/2026 | [publicado] https://www.kommo.com/br/blog/update-precos-whatsapp/ ; https://support.kommo.com/docs/updated-pricing-rules-for-whatsapp-business ; https://www.kommo.com/br/integracoes/whatsapp-lite |
| **ManyChat** | Página de preços bloqueou a leitura (403) | API oficial | **Linha de crédito da ManyChat paga a Meta**, debitando a Wallet do cliente; não aceita outra forma de pagamento | Diz repassar a tarifa da Meta sem margem (blog, lido pelo resumo da busca); um usuário do fórum diz que há "um pequeno percentual": **nao confirmado** | Fórum oficial tem tópicos de respostas **bloqueadas por saldo insuficiente** e de linhas de crédito presas ("Access removed") ao trocar de conexão | Blog sobre a data de 01/10 para manter a Wallet com saldo | [publicado, lido pelo resumo de busca, páginas com 403] https://manychat.com/blog/whatsapp-pricing-changes/ ; https://help.manychat.com/hc/en-us/articles/16339428975900-WhatsApp-Credit-Line-troubleshooting ; títulos em https://community.manychat.com |
| **Respond.io** | Starter US$ 79 (anual) | API oficial | **Saldo de WhatsApp na plataforma** ("topping up WhatsApp credit") | "WhatsApp fees are not included in any respond.io subscription" (página de preços) | Contatos ativos acima do plano: "your operations will not be interrupted", cobra US$ 12 a 15 por 100 no fim do ciclo | Publicou calculadora de custo do WhatsApp | [publicado] https://respond.io/pricing |
| **Trengo** | Base € 119 por mês, 1.200 conversas por ano | API oficial | **Tarifa da Meta na conta da Trengo** depois das 1.000 grátis; margem: **nao confirmado** | "Service messages: first 1,000 per number each month free, then Meta rates" (página de preços) | Conversas extras a € 15 a 18 por 100; bloqueio ou cobrança automática: **nao confirmado** | Página já com a franquia de 1.000 | [publicado] https://trengo.com/pricing |
| **Intercom** | Por contrato | API oficial | **Na conta da Intercom**, por mensagem entregue | Brasil, em centavos de dólar: serviço, utilidade e autenticação **0,79**; marketing **7,29**; 1.000 de serviço grátis por número (central de ajuda) | **nao confirmado** | "Existing customers move to the rates in this article from December 1, 2026" | [publicado] https://www.intercom.com/help/en/articles/17664641-whatsapp-messaging-rates |
| **HubSpot** | Marketing ou Service Hub Professional | API oficial | **Dentro do plano**: 1.000 mensagens de modelo por mês, divididas entre as contas | "A limit of 1,000 template messages per month is shared by all your connected WhatsApp business accounts"; "HubSpot does not charge for free entry point conversations" (base de conhecimento, 20/10/2026) | Pacote extra "WhatsApp Messages Limit Increase" a **US$ 70 por mês por 1.000 modelos** (comunidade, 2025) | Mudança de outubro: **nao confirmado** | [publicado] https://knowledge.hubspot.com/inbox/connect-whatsapp-to-the-conversations-inbox ; https://community.hubspot.com/t/heads-up-meta-changing-whatsapp-conversation-pricing-effective-july-1/134720 |

### 2.3 Agendas que mandam lembrete

| Produto | Preço | Lembrete pelo WhatsApp | Como cobra | Fonte |
|---|---|---|---|---|
| **Booksy Biz** | R$ 99,99 por mês, um plano só | A página lista "Confirmações e lembretes" sem taxa extra, **sem dizer o canal**: WhatsApp **nao confirmado** | Incluso no plano (se for WhatsApp, quem paga a Meta: **nao confirmado**) | [publicado] https://biz.booksy.com/pt-br/precos |
| **Trinks** | R$ 38 a R$ 146 conforme os profissionais | Existe, como "recurso adicional ao valor contratado" | Pago à parte; unidade, preço e conexão: **nao confirmado** | [publicado] https://negocios.trinks.com/planos/ |
| **AgendaPro** | US$ 9 a US$ 199 | Adicional a partir de **US$ 7 por mês com 50 mensagens** | Pacote fixo de mensagens; acima de 50: **nao confirmado** | [publicado] https://agendapro.com/br/planes |

O padrão das agendas: **o lembrete é um pacote pequeno com número fechado de mensagens**, vendido em cima do plano, e
ninguém fala em "Meta" para o dono.

### 2.4 A própria Meta

| Produto | Preço | Como cobra | No limite | Fonte |
|---|---|---|---|---|
| **Meta Business Agent no app WhatsApp Business** | Grátis até um limite | Não há cobrança por mensagem no app | "O acesso ao Meta Business Agent é limitado"; no limite, assinar o Meta One "ou esperar que o limite gratuito seja atualizado". Quantas respostas: **nao confirmado** | [publicado] https://faq.whatsapp.com/2112106596314330 |
| **Meta One para empresas** | Essencial a partir de R$ 59, Avançado R$ 199, Expert R$ 599, Máximo R$ 1.999 por mês | Assinatura com "mais acesso ao Meta Business Agent para responder aos clientes 24/7" e créditos de transmissão (Expert 1.250, Máximo 5.000, segundo a imprensa) | Número de respostas por plano: **nao confirmado** (nem a Meta publica); assinatura em Configurações > Assinaturas no WhatsApp Business; "teste limitado" | [publicado] https://about.fb.com/br/news/2026/09/apresentando-o-meta-one-um-servico-de-assinatura-com-mais-recursos-e-ia-para-criar-se-conectar-e-se-destacar/ ; [terceiros] https://canaltech.com.br/apps/beneficios-assinantes-do-meta-one/ (27/09/2026) |
| **Meta Business Agent pela API** | US$ 2,00 por milhão de tokens, uns US$ 0,04 a 0,05 por mensagem | Cobrado sempre da empresa dona do agente, sem mensagens grátis | Pesquisa 10, seção 3.1 | [publicado] pesquisa 10 |

**Leitura:** para o MEI, a Meta vende o atendimento por IA **sem taxímetro**: preço fixo, o robô responde no próprio
app e, quando acaba, ele espera o mês virar ou sobe de plano. É a referência de simplicidade com que a Luvela será
comparada. O que a Meta não faz: saúde (categoria excluída), agenda, Pix, notas (pesquisa 10, seção 3.1).

### 2.5 Os não oficiais (QR code do WhatsApp Web)

| Produto | Preço | O que dizem | Fonte |
|---|---|---|---|
| **Z-API** | R$ 99,99 por mês por canal (R$ 89,99 com 10 ou mais) | Funciona "on the basis of WhatsApp WEB protocol"; "Unlimited messages for a fixed price"; admite que outras bibliotecas tiveram números "immediately banned" | [publicado] https://www.z-api.io/ ; https://v2.developer.z-api.io/en/tips/Z-APIvsAPI-OFICIAL |
| **Whapi.Cloud** | Assinatura fixa por número | Vende "APIs não oficiais" que ficam "completamente fora do escopo do faturamento do servidor da Meta" | [publicado, autointeressado] https://whapi.cloud/blog/pt/metas-october-2026-pricing-shock (25/08/2026) |
| **Kommo WhatsApp Lite, BotConversa Starter, Dealism Desktop** | Grátis ou dentro do plano | Conexão por "aparelhos conectados" e QR code; depende do celular ou do computador ligado | Fontes nas tabelas acima |

**Por que são tão baratos:** não pagam nada à Meta por mensagem. Os Termos do WhatsApp proíbem o acesso automatizado
não autorizado, e o número banido é o do dono (pesquisa 10, seção 1.4). Para a Luvela, que promete nunca dizer que fez o
que não fez, um canal que cai sem aviso não serve. **Importa para o preço:** quando o Luiz ouvir "o fulano cobra R$ 99
com mensagens ilimitadas", quase sempre é QR code.

---

## 3. Os padrões

### 3.1 O que a maioria faz, por tamanho de cliente

Dos 15 produtos de API oficial em que a página diz quem paga a Meta [derivado da seção 2], **13 cobram as mensagens
na conta da própria plataforma e 2 mandam o dono pagar a Meta direto**:

| Jeito | Quem | Quantos |
|---|---|---|
| Saldo ou créditos pré-pagos na plataforma (a plataforma paga a Meta) | BotConversa, Wati, SleekFlow, ManyChat, Respond.io, RD (créditos), Zenvia (pacotes) | 7 |
| Conta da plataforma depois do uso, em linha separada | Poli (boleto separado), Nuvem Chat (mesma fatura), Intercom, Trengo (provável), RD (pós-pago) | 5 |
| Franquia dentro do plano, com pacote extra | Octadesk (conversas no plano, modelos à parte), HubSpot (1.000 modelos), RD (clientes atendidos) | 3 |
| O dono paga a Meta direto, com o cartão dele | Kommo, Chatsac | 2 |

(Alguns aparecem em mais de uma linha: a RD tem os três jeitos. Fonio e AgendaPro também vendem por franquia, mas não
dizem quem paga a Meta.)

- **Micro (1 a 3 pessoas, até uns R$ 300):** a maioria usa o **app WhatsApp Business** (com a IA grátis da Meta ou o
  Meta One) ou uma conexão por **QR code**. Entre os oficiais nessa faixa (BotConversa Pro, Dealism, Chatsac, Umbler),
  o dono paga a Meta por fora: carteira pré-paga ou cartão na Meta. A única que entrega "uma conta só" para o pequeno é
  a **Nuvem Chat**, e ela cobra por conversa atendida, sem mensalidade.
- **Pequeno (R$ 250 a R$ 1.000):** **saldo pré-pago na plataforma** (Wati, SleekFlow, Respond.io, ManyChat, BotConversa),
  quase sempre em dólar nas de fora.
- **Médio (R$ 1.000 para cima):** **franquia no plano** (conversas, clientes atendidos, modelos) com pacote extra, e a
  tarifa da Meta repassada na conta da plataforma (Octadesk, RD, Zenvia, Intercom, HubSpot).

**Em todos os tamanhos, a mensagem aparece separada da mensalidade.** Ninguém que eu tenha achado esconde a Meta num
preço único sem limite, a não ser os de QR code. É o formato que o Luiz pediu (plano + "Mensagens para clientes" =
total), e ele é o normal do mercado.

### 3.2 O que é mais simples para um micro

Em ordem do mais simples para o mais complicado, pelo que o dono precisa fazer [derivado]:

1. **Preço fechado com franquia** (Meta One, agendas, Octadesk): sabe quanto paga antes de começar; nada para recarregar.
2. **Uma fatura só, com a linha das mensagens** (Nuvem Chat, Poli): não põe cartão na Meta; mas o valor varia.
3. **Carteira pré-paga** (Wati, SleekFlow, BotConversa): precisa lembrar de recarregar; se esquecer, o robô para.
4. **Cartão na Meta** (Kommo, Chatsac): a entrada exige uma tela da Meta, em inglês às vezes, cartão que aceite compra
   internacional (segundo um guia de terceiros, **nao confirmado** para a conta em reais) e duas contas no mês.

### 3.3 O que dá conta-surpresa e reclamação

Olhei o padrão em páginas oficiais, fóruns oficiais dos fornecedores e títulos de reclamações públicas (o Reclame Aqui
recusou a leitura direta, código 403; uso só o assunto dos títulos, sem citar pessoas):

| O que acontece | Onde aparece | Fonte |
|---|---|---|
| **O saldo acaba e o robô para**, inclusive no meio do atendimento | Wati ("não poderá enviar nenhuma mensagem, incluindo... mensagens automatizadas"); SleekFlow (saldo negativo suspende o envio); ManyChat (tópicos de respostas bloqueadas por saldo insuficiente) | Seção 2.2 |
| **O cartão na Meta vence ou não existe e o WhatsApp para em silêncio** depois das 1.000 grátis | Kommo ("will not be delivered"); um fornecedor descreve o cartão vencido como algo que "quietly stops your WhatsApp" | [publicado] Kommo; [publicado] https://help.dmchamp.com/messaging-channels/whatsapp-pricing/ |
| **Excedente cobrado na fatura seguinte sem aviso** | Pós-pago da RD e da Zenvia; título de reclamação pública contra uma plataforma brasileira sobre "excedente de mensagens sem aviso prévio" | [publicado] RD, Zenvia; [terceiros] títulos vistos na busca em reclameaqui.com.br |
| **Taxa escondida em cima da Meta** | Wati 1,2 a 1,8 vez a Meta [terceiros]; HubSpot US$ 70 por 1.000 modelos, ou US$ 0,07 cada, contra US$ 0,0068 da utilidade da Meta [derivado]; Zenvia, modelo a R$ 0,47 a R$ 0,55 em qualquer categoria; Intercom 0,79 centavo contra 0,68 da Meta, uns 16% a mais [derivado]; RD R$ 0,04 a R$ 0,05 contra R$ 0,035 [derivado, com o R$ 0,035 **nao confirmado**] | Seções 2.1 e 2.2 |
| **Cobrança que continua depois que a regra mudou**, ou crédito descontado em canal próprio que não custa nada à Meta | Títulos de reclamação pública contra duas plataformas brasileiras; a Octadesk responde em FAQ que o crédito em conversa de serviço é o processamento do software dela, não repasse da Meta | [terceiros] títulos e resumos da busca em reclameaqui.com.br, 13/11/2026, conteúdo **nao confirmado** |
| **Preso ao parceiro**: a linha de crédito fica "presa" ao trocar de fornecedor e o envio para | Vários tópicos no fórum oficial da ManyChat de 2026 ("Access removed", linha de crédito "orphaned") | [publicado, títulos] https://community.manychat.com |
| **Um balão vira cinco cobranças** | Imprensa sobre a mudança de outubro | [terceiros] Viva e Forbes Brasil |

**O que os bons fazem contra isso:** aviso antes do limite (Octadesk: "alertas automáticos antes de atingir o limite"),
nunca parar no meio (Respond.io: "your operations will not be interrupted"), tolerância antes de cortar (Nuvem Chat: 7
dias e e-mail antes), e mostrar para quem vai cada real (Poli: "você enxerga exatamente o que está pagando, e para
quem").

### 3.4 Checkout: o que se repete

- Preço em reais, mensal com desconto no anual de 17% a 20% (Chatsac, SleekFlow, Fonio, BotConversa) [publicado].
- Teste grátis de 7 dias (Booksy, BotConversa, Respond.io, Zaia) ou 15 dias (Nuvem Chat), muitas vezes sem cartão
  [publicado].
- As de fora pedem cartão internacional e cobram em dólar (Wati, Respond.io, Kommo) [publicado]; as brasileiras aceitam
  boleto ou cartão (RD) [publicado].
- A conta da Meta quase nunca aparece no checkout: aparece depois, na tela de saldo ou na fatura. **Mostrar a linha das
  mensagens já no checkout, com o total, é raro e seria um diferencial** [derivado].

---

## 4. Quatro jeitos para a Luvela

Todas as contas saem de `scripts/pricing_study.py` com as premissas do estudo (1,2 conversa por cliente, 5 respostas
por conversa, 1,3 lembrete ou aviso por cliente, 10% vindo de anúncio, 1.000 grátis por número, assistente do dono com a
lua do Pro inteira, dólar a R$ 5,8108) [premissa], e das tarifas da Gupshup (US$ 0,001 por mensagem enviada ou
recebida, sem mensalidade, que é **nao confirmado**) e da Meta (US$ 0,0068; R$ 0,035 em reais, **nao confirmado**)
[publicado, pesquisa 14]. Os degraus da régua são os de `PRECOS_ESTUDO.md` (até 100 R$ 137, até 200 R$ 157, até 500
R$ 217, até 1.500 R$ 407). "Nos custa" soma tudo o que aquele cliente gera para a Luvela: IA, mensagens (quando somos nós
que pagamos), cobrança, nota, imposto, INSS do Fator R, perdas, infraestrutura e contas grátis [derivado]. As contas com
script estão em `C:\Users\LUIZ\AppData\Local\Temp\claude\461a312f199226c1\9a45096e-05f7-443f-b2c0-592ea66a5e3e\scratchpad\calc15b.py`
(fora do projeto; nada no script do projeto mudou).

Mensagens do mês nessas premissas [derivado]:

| | 60 clientes | 150 clientes | 400 clientes | 1.200 clientes |
|---|---|---|---|---|
| Enviadas pela Luvela | 438 | 1.095 | 2.920 | 8.760 |
| Cobradas pela Meta | 70 (só lembretes) | 176 (só lembretes) | 1.628 | 6.884 |
| Conta da Meta, empresa pagando em reais | R$ 2,46 | R$ 6,14 | R$ 56,98 | R$ 240,94 |
| Meta + Gupshup, a Luvela pagando | R$ 7,41 | R$ 18,53 | R$ 95,24 | R$ 364,75 |

Até uns **185 clientes** por mês todas as respostas cabem nas 1.000 grátis; a Meta cobra só os lembretes. Nessa faixa a
taxa do parceiro é maior que a própria Meta.

### Jeito 1. Uma conta só, preço fechado por degrau (o modelo Nuvem Chat e Octadesk)

**O que o dono vê** no checkout e na fatura, sem nunca ver a palavra "Meta":

> Até 100 clientes por mês
> Luvela: R$ 137
> Mensagens para clientes: R$ 15
> **Total: R$ 152 por mês**
> A Luvela avisa quando você chegar a 80 clientes. Ninguém fica sem resposta.

A linha "Mensagens para clientes" é o custo da Gupshup e da Meta **no topo do degrau**, repassado **sem lucro** (só
cobre imposto, perdas e cartão). Preço fixo: o dono sabe o total antes de assinar.

| | 60 clientes | 150 clientes | 400 clientes | 1.200 clientes |
|---|---|---|---|---|
| Dono paga | R$ 137 + R$ 15 = **R$ 152** | R$ 157 + R$ 32 = **R$ 189** | R$ 217 + R$ 147 = **R$ 364** | R$ 407 + R$ 530 = **R$ 937** |
| Nos custa | R$ 61,20 | R$ 81,58 | R$ 192,68 | R$ 573,80 |
| Sobra (margem) | R$ 90,80 (59,7%) | R$ 107,42 (56,8%) | R$ 171,32 (47,1%) | R$ 363,20 (38,8%) |

- **Bom:** é o que o Luiz pediu; uma fatura, um checkout, sem cartão na Meta, sem recarga; preço fixo, sem surpresa.
- **Ruim:** a Luvela paga a mensagem antes de receber (carteira pré-paga da Gupshup) e carrega o calote; em volume alto
  o dono paga bem mais que pagando a Meta direto (R$ 937 contra R$ 648 em 1.200 clientes).
- **No limite:** 80% avisa; 100% oferece subir de degrau ou pagar o excedente; no primeiro mês o excedente é cortesia;
  nunca corta conversa (regras de `PRECOS_ESTUDO.md`, "O controle de arrastar").

### Jeito 2. Plano + carteira de mensagens (o modelo Wati, SleekFlow, BotConversa)

**O que o dono vê:** "Luvela R$ 137 por mês" e, ao lado, "Saldo de mensagens: R$ 20. Recarregar com Pix". Cada
mensagem desconta do saldo pelo custo real.

| | 60 clientes | 150 clientes | 400 clientes | 1.200 clientes |
|---|---|---|---|---|
| Dono paga (plano + uso real) | R$ 137 + R$ 8,42 = **R$ 145,42** | R$ 157 + R$ 21,05 = **R$ 178,05** | R$ 217 + R$ 108,20 = **R$ 325,20** | R$ 407 + R$ 414,38 = **R$ 821,38** |
| Nos custa | R$ 60,41 | R$ 80,27 | R$ 188,04 | R$ 559,95 |
| Sobra (margem) | R$ 85,01 (58,5%) | R$ 97,78 (54,9%) | R$ 137,16 (42,2%) | R$ 261,43 (31,8%) |

- **Bom:** o dono paga só o que usou; a Luvela não adianta dinheiro (o saldo entra antes).
- **Ruim:** é exatamente o que mais gera reclamação: o saldo acaba e o robô para, ou a recarga automática cai num cartão
  sem limite. Duas cobranças por mês (mensalidade e recargas, cada recarga com taxa de Pix de R$ 1,59 [publicado,
  Asaas, `PRECOS_ESTUDO.md`]). Não combina com "a Luvela cuida de tudo".
- **Variante pós-paga** (Poli, Intercom): mesma conta, mas a linha vem na fatura do mês seguinte. Tira a recarga, põe o
  risco de conta-surpresa e de calote.

### Jeito 3. A empresa paga a Meta direto (o modelo Kommo e Chatsac, e a opção E1 do estudo)

**O que o dono vê:** "Luvela R$ 137 por mês" e, embaixo, "Mensagens: a Meta cobra direto no cartão da sua empresa.
Estimativa: R$ 2 a R$ 4 por mês". Na conexão, ele passa por uma tela da Meta para pôr o cartão.

| | 60 clientes | 150 clientes | 400 clientes | 1.200 clientes |
|---|---|---|---|---|
| Dono paga (Luvela + Meta) | R$ 137 + R$ 2,46 = **R$ 139,46** | R$ 157 + R$ 6,14 = **R$ 163,14** | R$ 217 + R$ 56,98 = **R$ 273,98** | R$ 407 + R$ 240,94 = **R$ 647,94** |
| Nos custa | R$ 51,99 | R$ 59,22 | R$ 79,84 | R$ 145,57 |
| Sobra (margem) | R$ 85,01 (62,0%) | R$ 97,78 (62,3%) | R$ 137,16 (63,2%) | R$ 261,43 (64,2%) |

- **Bom:** o mais barato para o dono em toda faixa; a Luvela não adianta nada nem carrega calote; dá para fazer no
  lançamento como Tech Provider, sem parceiro (pesquisa 10).
- **Ruim:** duas contas; o cartão na Meta é um passo a mais que pode fazer o pequeno desistir; se o cartão vencer, o
  WhatsApp para em silêncio depois das 1.000 grátis (a Luvela precisa avisar). Formas de pagamento aceitas na conta em
  reais (Pix, boleto): **nao confirmado** (pesquisa 10).

### Jeito 4. Híbrido: uma conta só por padrão, Meta direto como opção para quem manda muito (recomendado)

**O que o dono vê:** a régua do Jeito 1 para todo mundo. A partir de "até 1.500 clientes" aparece uma segunda escolha,
lado a lado:

> **Uma conta só:** Luvela R$ 407 + Mensagens para clientes R$ 530 = R$ 937 por mês.
> **Pagar as mensagens direto à Meta:** Luvela R$ 407 + Meta, estimativa de R$ 190 a R$ 310, paga no cartão da sua
> empresa. Economia estimada: cerca de R$ 290 por mês. [Configurar em 3 passos]

| | 60 clientes | 150 clientes | 400 clientes | 1.200 clientes |
|---|---|---|---|---|
| Dono paga | **R$ 152** (conta só) | **R$ 189** (conta só) | **R$ 364** (conta só) | **R$ 937** (conta só) ou **R$ 648** (Meta direto) |
| Nos custa | R$ 61,20 | R$ 81,58 | R$ 192,68 | R$ 573,80 ou R$ 145,57 |
| Sobra (margem) | 59,7% | 56,8% | 47,1% | 38,8% ou 64,2% |

- **Bom:** o pequeno tem a simplicidade do Meta One (preço fechado, nada a configurar); o grande tem o preço justo e a
  Luvela não adianta R$ 365 por mês de mensagens dele. É o que o Luiz pediu: "para quem atende mais de 1.000 clientes,
  oferecer também a opção de pagar a Meta direto".
- **Ruim:** dois jeitos de ligar o número no código (Embedded Signup com o `solutionID` do parceiro, ou sem ele).
  **Trocar um cliente de um jeito para o outro depois** exige mudar a linha de crédito da conta, e como isso acontece sem
  parar o envio é **nao confirmado** (pesquisa 14, seção 1.2; os tópicos da ManyChat mostram que dá problema). Por isso
  a escolha é feita na hora de conectar e a troca é testada no piloto antes de prometer.
- **"Poucos cliques" do lado da Meta:** a Luvela não pode pegar o cartão do dono pela Meta; o melhor possível é um
  passo a passo com o link direto para a tela de pagamento da Meta e uma verificação depois. Se a API deixa a Luvela ver
  se a conta já tem forma de pagamento: **nao confirmado**.

### O contra-exemplo: pôr lucro nas mensagens

Se a Luvela vendesse um preço único com os mesmos 60% de margem também em cima da Meta e da Gupshup [derivado]:

| | 60 clientes | 150 clientes | 400 clientes | 1.200 clientes |
|---|---|---|---|---|
| Preço único | R$ 187 | R$ 257 | R$ 697 | R$ 2.097 |

Fica de 23% a 124% acima do Jeito 1 e fora do mercado a partir de 400 clientes. Todos os concorrentes que mostram a
mensagem separada estão, no fundo, dizendo "aqui não tem lucro escondido". A regra deve ser a mesma da pesquisa 14:
**mensagem pelo custo, lucro só na Luvela.**

---

## 5. Recomendação

| Para quem | Jeito | Por quê |
|---|---|---|
| **Os menores (até 1.000 clientes por mês, quase todos os MEI)** | **Jeito 1: uma conta só, preço fechado do degrau, com a linha "Mensagens para clientes" pelo custo** | É o mais simples depois do Meta One: preço fixo, nada para recarregar, sem cartão na Meta, uma fatura. Para quem atende até uns 185 clientes, a linha custa R$ 15 a R$ 32, porque a Meta quase não cobra. Evita os três erros que mais geram reclamação (saldo que acaba, excedente sem aviso, taxa escondida) |
| **Quem manda muito (mais de 1.000 clientes por mês)** | **Jeito 4: oferecer, ao lado, "pagar as mensagens direto à Meta"** | Em 1.200 clientes o dono economiza uns R$ 290 por mês (R$ 648 contra R$ 937) e a Luvela deixa de adiantar uns R$ 365 de mensagens e de correr o calote. A margem da Luvela sobe de 38,8% para 64,2% |

**Regras que valem nos dois:**

1. A mensagem aparece sempre numa linha própria, pelo custo, no checkout e na fatura. O nome "Meta" só aparece na
   escolha de pagar direto.
2. Avisos aos 80% e aos 100% do degrau, nunca cortar uma conversa, cortesia no primeiro excesso e sugerir descer de
   degrau quando sobrar (regras de `PRECOS_ESTUDO.md`).
3. Quem paga a Meta direto recebe da Luvela o aviso de cartão vencido ou faltando antes de passar das 1.000 grátis
   (o webhook de status traz o preço de cada mensagem, pesquisa 10, seção 4.1).
4. "Uma resposta, um balão": cada balão a mais custa; no Jeito 1 o custo é nosso.
5. Nada disso vai ao site antes do piloto medir respostas por conversa e clientes por mês, e antes de a Gupshup
   confirmar por escrito os quatro pontos da pesquisa 14 (seção 6).

**O que me faria mudar:**

- Se a Gupshup cobrar mensalidade de parceiro ou não deixar trocar de linha de crédito sem parar o envio, o Jeito 3
  (Meta direto) vira o padrão de lançamento, como já previa `PRECOS_ESTUDO.md`.
- Se no piloto muitos donos não conseguirem pôr o cartão na Meta, a fronteira do Jeito 4 sobe (Meta direto só acima de
  1.500 ou 2.000 clientes).
- Se a Meta mudar a tabela (próxima data possível: 01/01/2027) ou a franquia de 1.000.

**Uma observação sobre o preço, fora do escopo das mensagens:** para o MEI com 60 clientes, a mensagem é R$ 15 de um
total de R$ 152. O que afasta o preço da Luvela do Meta One Essencial (R$ 59) é o assistente do dono e a margem de 60%,
não o WhatsApp. Se o objetivo for atrair muitos MEI, a alavanca é o degrau de entrada (`PRECOS_ESTUDO.md` mostra R$ 117
com margem de 55%), não a forma de cobrar a mensagem.

---

## 6. Perguntas que ficam abertas

1. Quantas respostas grátis o Meta Business Agent dá por mês no app WhatsApp Business e quantas cada plano do Meta One
   acrescenta (a Meta não publica).
2. Se a Gupshup cobra mensalidade de parceiro e se deixa trocar um cliente da linha de crédito dela para o pagamento
   próprio sem parar o envio.
3. Se a API da Meta mostra à Luvela que a conta do cliente já tem forma de pagamento.
4. Formas de pagamento aceitas pela Meta na conta em reais (Pix, boleto).
5. Como BotConversa, Umbler, Huggy, Fonio, SocialHub, Dealism e Zaia pagam a Meta (as páginas não dizem).
6. O conteúdo das reclamações públicas sobre excedente e cobrança de mensagens (o site recusou a leitura direta).
7. Se o lembrete do Booksy é por WhatsApp e quem paga a Meta nele.

## 7. Fontes (todas lidas em 13/11/2026, salvo indicação)

**Meta**
- Pricing: https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing.md
- Meta Business Agent no app e Meta One: https://faq.whatsapp.com/2112106596314330 ; https://faq.whatsapp.com/1207803437582342
- Meta One (15/09/2026): https://about.fb.com/br/news/2026/09/apresentando-o-meta-one-um-servico-de-assinatura-com-mais-recursos-e-ia-para-criar-se-conectar-e-se-destacar/

**Fornecedores (páginas próprias)**
- BotConversa: https://www.botconversa.com.br/
- Dealism: https://dealism.ai/pt/pricing ; https://dealism.ai/pt/help/connect-whatsapp-to-dealism
- Zaia: https://www.zaia.app/ ; https://docs.zaia.app/channels/channel-types/whatsapp-official
- SocialHub: https://socialhub.pro/precos/
- Fonio: https://www.fonio.ai/pt-br/planos
- Umbler Talk: https://a.umbler.com/br/talk/
- Chatsac: https://chatsac.com/pt-BR/precos
- Poli Digital: https://poli.digital/planos/ ; https://ajuda.poli.digital/pt/articles/24300-como-funcionam-os-custos-das-mensagens-da-api ; https://ajuda.poli.digital/pt/articles/24349-faturamento-poli-por-que-agora-voce-recebe-dois
- Octadesk: https://www.octadesk.com/precos
- RD Station: https://www.rdstation.com/planos/conversas/ ; https://www.rdstation.com/nova-precificacao-meta-2026/
- Zenvia: https://zenvia.com/precos/
- Nuvemshop: https://atendimento.nuvemshop.com.br/pt_BR/nuvem-chat/como-funciona-a-cobran-a-do-nuvem-chat-na-nuvemshop ; https://atendimento.nuvemshop.com.br/pt_BR/ativar-nuvem-chat/qual-o-custo-do-nuvem-chat
- SleekFlow: https://sleekflow.io/pt-br/pricing ; https://help.sleekflow.io/pt_BR/whatsapp/pricing ; https://help.sleekflow.io/pt_BR/tagihan-whatsapp
- Wati: https://www.wati.io/pricing/ ; https://support.wati.io/pt-BR/articles/16954666-alteracoes-nos-precos-da-whatsapp-business-platform-api-mensagens-de-servico-e-anuncios-de-click-to-message ; https://support.wati.io/pt-BR/articles/11462999-como-recarregar-ou-adicionar-creditos-no-wati
- Kommo: https://www.kommo.com/br/precos/compare-planos/ ; https://www.kommo.com/br/blog/update-precos-whatsapp/ ; https://support.kommo.com/docs/updated-pricing-rules-for-whatsapp-business ; https://www.kommo.com/br/integracoes/whatsapp-lite
- ManyChat (403 na leitura direta; lido pelo resumo da busca): https://manychat.com/blog/whatsapp-pricing-changes/ ; https://help.manychat.com/hc/en-us/articles/16339428975900-WhatsApp-Credit-Line-troubleshooting ; https://community.manychat.com
- Respond.io: https://respond.io/pricing
- Trengo: https://trengo.com/pricing
- Intercom: https://www.intercom.com/help/en/articles/17664641-whatsapp-messaging-rates
- HubSpot: https://knowledge.hubspot.com/inbox/connect-whatsapp-to-the-conversations-inbox ; https://community.hubspot.com/t/heads-up-meta-changing-whatsapp-conversation-pricing-effective-july-1/134720
- Booksy: https://biz.booksy.com/pt-br/precos
- Trinks: https://negocios.trinks.com/planos/
- AgendaPro: https://agendapro.com/br/planes
- Z-API: https://www.z-api.io/ ; https://v2.developer.z-api.io/en/tips/Z-APIvsAPI-OFICIAL
- Whapi.Cloud (25/08/2026): https://whapi.cloud/blog/pt/metas-october-2026-pricing-shock
- DMChamp (exemplo de fornecedor sobre cartão vencido): https://help.dmchamp.com/messaging-channels/whatsapp-pricing/

**Terceiros**
- Forbes Brasil (01/10/2026): https://forbes.com.br/forbes-tech/2026/10/responder-cliente-no-whatsapp-passa-a-ter-custo-para-empresas-a-partir-de-hoje/
- Viva (15/10/2026): https://viva.com.br/tecnologia/taximetro-do-whatsapp-veja-como-diminuir-o-custo-das-conversas-com-robos.html
- Consumidor Moderno (10/08/2026): https://consumidormoderno.com.br/whatsapp-cobranca-atendimento-empresas/
- Digisac (sobre 01/10/2026): https://digisac.com.br/blog/preco-whatsapp-api-outubro-2026
- eesel (concorrente da Wati, 26/10/2026): https://www.eesel.ai/pt/blog/wati-pricing
- Dealism sobre BotConversa (concorrente): https://dealism.ai/pt/blog/botconversa-price-setup-whatsapp-api-review
- Canaltech, Meta One (27/09/2026): https://canaltech.com.br/apps/beneficios-assinantes-do-meta-one/
- Respond.io sobre o Meta Business Agent (12/11/2026): https://respond.io/pt/blog/meta-business-agent-vs-respond-io
- Invent sobre a Leadster (concorrente): https://www.useinvent.com/pt-BR/blog/leadster-vs-invent-qual-combina-com-seu-negocio
- Reclame Aqui: só títulos e resumos vistos no buscador em 13/11/2026; a leitura direta deu 403

**Neste repositório**
- `docs/PRECOS_ESTUDO.md`, `docs/research/10-whatsapp-2026.md`, `docs/research/14-meta-inclusa-parceiros.md`,
  `scripts/pricing_study.py` (`mensagens_mes`, `custo_regua`, `preco_degrau`, `PARTE_PROPORCIONAL`, `FX`)
