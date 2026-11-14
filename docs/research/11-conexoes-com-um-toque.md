# 11 · Conexões com um toque: ligar os sistemas da empresa com o ok do dono

> Pesquisa feita em 13/11/2026. Parte do plano de integrações de 12/11 (`docs/INTEGRACOES_PLANO.md`) e das pesquisas
> 05, 06 e 09, sem refazer o que já está lá: aqui entra o que faltava (como o "toque no app do banco" funciona por
> dentro, Open Finance, NuPay, o desenho de uma conexão, a aprovação do dono e a ordem de trabalho). Nenhuma conta foi
> criada, nenhuma API foi chamada com credencial, nenhum código do produto mudou. Cada afirmação de fora tem fonte e
> data de leitura. Marcas usadas: **[publicado]** (está na página do provedor ou do regulador), **[medido]** (conferido
> no nosso código), **[suposição]** (minha conta ou meu julgamento), **[não confirmado]** (não achei fonte primária).

---

## Resumo para o Luiz

1. O que você viu no Uber são **três coisas diferentes** que parecem uma só: *ligar uma conta* (você autoriza um app a
   usar outro), *pagar* (o banco pede o seu ok) e *aprovar um pedido* (o celular pergunta "é você?"). A Luvela vai usar
   as três, cada uma no lugar certo.
2. **Ligar com um toque já existe** para Google, Instagram, WhatsApp, Mercado Pago, Bling e Conta Azul. Asaas e Omie
   ainda pedem que o dono copie uma chave; a Luvela guia passo a passo.
3. **NuPay** não é aberto para qualquer empresa: o próprio parceiro dele diz que o credenciamento "ainda está restrito".
   O mesmo efeito, para clientes de **qualquer banco**, vem do **Pix pelo Open Finance**, que só empresas autorizadas
   pelo Banco Central podem fazer. Nós usaríamos uma delas como parceira, mais tarde.
4. **Pix Automático** (a cobrança mensal que o cliente aprova uma vez) só vale para empresa com **CNPJ ativo há 6
   meses ou mais**. É regra do Banco Central, não só do Asaas. A assinatura da Luvela começa com Pix e cartão.
5. Ler o extrato do banco sozinha ficou mais caro: desde 26/10/2026 quem recebe esses dados por um parceiro precisa de
   auditoria anual. Fica para depois; o extrato por arquivo resolve agora.
6. Para coisas sérias (cobrar, emitir nota, publicar), o ok do dono será **com a digital ou o rosto do celular**, com
   prazo para valer, recibo e "Desfazer". A Luvela continua nunca mexendo no dinheiro.
7. Começamos pelo que não depende de aprovação de ninguém e deixamos os relógios longos (Meta, Google) correndo desde o
   dia do CNPJ. A tabela do fim mostra tudo, sistema por sistema.

---

## 1. Como o "toque no app do banco" funciona por dentro

### 1.1 Três padrões que parecem um

| Padrão | Exemplo do dia a dia | Quem aprova | Padrão técnico | Onde entra na Luvela |
|---|---|---|---|---|
| **Ligar uma conta** (delegar acesso) | "Entrar com Google" num app; ligar o Mercado Pago num site | O dono, na tela do próprio provedor | OAuth 2.0 (código de autorização + PKCE), às vezes OpenID Connect | Conexões: Google, Instagram, WhatsApp, Mercado Pago, Bling, Conta Azul |
| **Pagar** (iniciar um pagamento) | NuPay no Uber; "Pagar com Pix pelo meu banco" | Quem paga, no app do banco dele | Arranjo de pagamento (NuPay) ou iniciação de pagamento do Open Finance (FAPI) | Cobranças dos clientes das empresas; a assinatura da própria Luvela |
| **Aprovar uma ação** (pedido desacoplado) | O banco pergunta no celular "você está comprando R$ 180 na loja X?" | O dono, num segundo aparelho | OpenID CIBA; passkey (WebAuthn) para provar que é ele | Cartões de aprovação da Luvela (cobrar, emitir nota, publicar) |

A confusão é natural porque, para a pessoa, os três terminam do mesmo jeito: um toque num app que ela confia. Por
dentro, cada um tem regra, custo e licença diferentes. **[suposição]** (organização minha a partir das fontes abaixo)

### 1.2 Ligar uma conta: OAuth 2.0 e OpenID Connect

O fluxo que importa é o **código de autorização com PKCE**:

1. A Luvela abre a página do provedor (Google, Meta, Mercado Pago) com: quem somos (`client_id`), o que pedimos
   (`scope`), para onde voltar (`redirect_uri`), um valor aleatório para conferir a volta (`state`) e o desafio PKCE.
2. O dono entra **na página do provedor** (a Luvela nunca vê a senha) e vê a lista do que estamos pedindo.
3. Ele aprova. O provedor manda o navegador de volta para o nosso endereço com um código de uso único.
4. O nosso servidor troca o código por um token de acesso (curto) e, às vezes, um token de renovação (longo).

Regras de segurança atuais (OAuth 2.0 Security Best Current Practice, RFC 9700, jan/2025): PKCE sempre, nada de
fluxo implícito, `redirect_uri` comparada como texto exato, tokens com o menor privilégio e rotação do token de
renovação. **[publicado]** (resumido na pesquisa 06, seção 1.5)

Detalhes que mudam o produto:

- **Consentimento parcial.** O Google deixa o dono desmarcar escopos; o app precisa conferir o que de fato recebeu.
  **[publicado]** (pesquisa 06, seção 1.3). Na Luvela, a conexão guarda "pedidos" e "concedidos" separados.
- **Volta para o app.** Num app nativo, a volta usa *universal links* (iOS) ou *App Links* (Android): um endereço
  `https` que o sistema abre direto no app certo (é o que leva você do Uber para o Nubank e de volta). A Luvela é um
  PWA, então a volta é um endereço `https` nosso. **[suposição]** No iPhone, um PWA instalado na tela inicial pode
  abrir a página do provedor numa janela separada e voltar sem a sessão; precisa ser testado em aparelho real antes de
  prometer "um toque" no iPhone. Plano B: abrir a conexão numa aba normal do Safari e mostrar "Pronto, pode voltar".
- **Pedidos ricos.** Para autorizar algo específico ("pagar R$ 180 para Juliana"), o padrão é o *Rich Authorization
  Requests* (RFC 9396) enviado por *Pushed Authorization Requests* (RFC 9126). É o que os perfis financeiros usam.
  **[publicado]** (RFCs; não relidas hoje, citadas pelo que o perfil FAPI exige)
- **Perfil financeiro (FAPI 2.0).** A OpenID Foundation aprovou o **FAPI 2.0 Security Profile** como final em
  **fevereiro de 2025**; os testes de certificação das versões finais saíram em **09/07/2025**.
  Fontes: https://openid.net/specs/fapi-security-profile-2_0-final.html e
  https://openid.net/fapi2-0-final-conformance-tests-available/ (lidas em 13/11/2026). **[publicado]** Qual versão
  do FAPI o Open Finance Brasil exige hoje: **[não confirmado]**. Para a Luvela isso só importa se um dia formos
  participante; como cliente de um agregador, quem cumpre o FAPI é ele.

### 1.3 Aprovar no outro aparelho: CIBA, o desenho do "aprova no celular"

O **OpenID CIBA** (Client-Initiated Backchannel Authentication) descreve exatamente o "pedi aqui, aprovo no celular":
o pedido nasce num aparelho (o "de consumo") e a pessoa aprova em outro (o "de autenticação", em geral o celular), sem
redirecionar o navegador. Um texto curto, a *binding message*, aparece nos dois lados para a pessoa conferir que está
aprovando a coisa certa. O resultado volta por consulta (*poll*), aviso (*ping*) ou entrega direta (*push*).
Fonte: https://openid.net/specs/openid-client-initiated-backchannel-authentication-core-1_0.html (lida em
13/11/2026). **[publicado]**

Não vamos implementar CIBA como servidor de identidade. **[suposição]** O que vale copiar é o desenho: um pedido com
identificador, uma frase curta que aparece igual no app e na notificação, um prazo, e o resultado chegando por aviso.
É a base da Parte 4.

### 1.4 NuPay: o que é e se uma empresa recebe por API

- **Quem opera.** O regulamento do NuPay (vigência **02/02/2026**) diz que a **NuPay for Business** é a instituidora do
  arranjo e que a **Nu Pagamentos** é a credenciadora, que "habilita estabelecimentos para receber pagamentos", e a
  emissora. O fluxo descrito: o pagador escolhe NuPay, a NuPay for Business repassa à instituição onde ele tem conta,
  e essa instituição obtém a confirmação dele e emite a autorização.
  Fonte: https://nubank.com.br/contratos/regulamento-nupay (lida em 13/11/2026). **[publicado]**
- **Como uma loja recebe.** A documentação da Malga (um orquestrador de pagamentos) mostra o caminho: a loja precisa
  de **conta ativa na NuPay for Business**; o intermediário cria a cobrança, a NuPay **manda uma notificação para o
  celular do comprador**, ele paga no app do Nubank e o resultado volta por webhook; o comprador tem, por padrão,
  **1.800 segundos** para aprovar; há `returnUrl` para devolver o comprador ao site. Requisito do pagador: ser cliente
  do Nubank com **cartão de crédito** emitido por ele. E o aviso: "O processo de credenciamento da NuPay ainda está
  restrito". Fonte: https://docs.malga.io/documentations/payment-methods/nupay (lida em 13/11/2026). **[publicado]**
- **API própria e pública da NuPay for Business:** não achei portal oficial aberto; catálogos de terceiros citam uma
  "Checkout API" sem especificação pública. **[não confirmado]** Outros intermediários documentam NuPay (EBANX, PPRO,
  Yuno), o que indica um modelo por parceiros.

**Leitura para a Luvela.** NuPay é um método de pagamento de um banco, com credenciamento restrito e só para clientes
desse banco. Não é o caminho para as nossas empresas. O que o Luiz gostou (sair para o app do banco, aprovar, voltar)
existe para clientes de **qualquer banco** no Pix pelo Open Finance (1.5). **[suposição]**

### 1.5 Open Finance Brasil: dados, pagamento, jornada sem redirecionamento e Pix Automático

**a) Compartilhar dados (ler extrato, saldo).** A pessoa escolhe o banco, é levada ao app ou site dele, vê o que será
compartilhado, aprova, e pode revogar quando quiser. O limite fixo de 12 meses de consentimento acabou com a Resolução
Conjunta nº 7, de 26/10/2023: o prazo passa a ser compatível com a finalidade. Fontes: notícias da Agência Gov
(https://agenciagov.ebc.com.br/noticias/202310/bc-simplifica-renovacao-de-consentimentos-no-open-finance-e-amplia-prazo-de-validade-do-compartilhamento)
e Mattos Filho (https://www.mattosfilho.com.br/unico/bcb-renovacao-open-finance/), lidas por busca em 13/11/2026.
**[publicado, por fonte secundária]**; o texto exato da norma: **[não confirmado]**.

**b) A regra nova para parceiros (importante para nós).** A **Resolução Conjunta nº 21/2026**, publicada no Diário
Oficial em **26/10/2026** e em vigor na publicação, endurece as parcerias: o cliente autoriza **cada empresa parceira**
separadamente; a capacidade do parceiro de cumprir os requisitos é atestada **ao menos uma vez por ano por auditor
independente registrado na CVM**; o parceiro não pode repassar os dados; "dados derivados" (por exemplo, uma nota de
crédito calculada) entram no escopo; instituições com contratos vigentes listam os parceiros ao Banco Central até
**01/12/2026**; o cronograma de adaptação dos contratos e consentimentos ainda será definido.
Fontes: https://capitalaberto.com.br/regulacao/2026/10/bc-endurece-regras-de-parcerias-no-open-finance e
https://cesconbarrieu.com.br/open-finance-cmn-e-bcb-reformulam-as-regras-de-parcerias-e-de-governanca/ (lidas em
13/11/2026). **[publicado, por fonte secundária]**. **Conferido no texto oficial em 13/11/2026 (revisão cética):**
a Resolução Conjunta nº 21, de 22/10/2026 (DOU de 26/10/2026), diz que a capacidade do parceiro "deve ser atestada por
auditor independente registrado na Comissão de Valores Mobiliários" (art. 37, § 5º), no mínimo uma vez por ano
(art. 38, XX); o consentimento é expresso e específico para cada parceiro (art. 36, §§ 8º e 9º); o parceiro não pode
subcontratar a parceria nem montar negócio que repasse os dados a terceiros (art. 38, XII e XIII); contratos vigentes
são informados ao Banco Central até 01/12/2026 (art. 52-A, I). A norma também cria o "fluxo de aprovação
desacoplado" (o pedido nasce num lugar e é aprovado depois em outro, sem redirecionamento automático). Fonte:
https://www.bcb.gov.br/api/conteudo/app/normativos/exibenormativo?p1=Resolu%C3%A7%C3%A3o%20Conjunta&p2=21
**[publicado]**. Se a Luvela, como cliente de um agregador, vira "entidade parceira": **[não confirmado]**, pergunta
ao advogado.
**Consequência [suposição]:** a Luvela lendo extratos por um agregador vira "empresa parceira" e passa a ter custo de
auditoria anual, além dos R$ 2.500 por mês do agregador (2.3). Reforça a decisão de 12/11: extrato por arquivo agora.

**c) Iniciar pagamento (o "Pix pelo meu banco").** Só uma **instituição de pagamento autorizada como Iniciador de
Transação de Pagamento (ITP)** pode iniciar um Pix na conta de alguém, com o consentimento dele, sem nunca segurar o
dinheiro. A Resolução BCB nº 80/2021 exige autorização do Banco Central antes de começar. **Atualização de 13/11/2026
(revisão cética, texto no site do Banco Central):** o item "iniciador de transação de pagamento" do art. 9º da Res. 80
foi revogado pela **Resolução BCB nº 494, de 05/09/2025**, que reescreveu o art. 9º: hoje toda instituição de pagamento
"deve solicitar autorização ao Banco Central do Brasil para iniciar a prestação de serviço de pagamento", e o iniciador
continua sendo uma modalidade (art. 3º, IV). A regra de fundo não mudou; a citação certa é "Res. BCB 80/2021, arts. 3º e
9º, na redação da Res. BCB 494/2025" (https://www.bcb.gov.br/api/conteudo/app/normativos/exibenormativo?p1=Resolu%C3%A7%C3%A3o%20BCB&p2=80
e ...&p2=494). Notícias e um voto do Banco
Central citam capital mínimo de R$ 1 milhão. Fontes: https://legismap.com.br/leis-e-normas/resolucao-bcb-n-080-de-25-03-2021
e https://normativos.bcb.gov.br/Votos/BCB/2024122/Voto_do_BC_122_2024.pdf (por busca, 13/11/2026).
**[publicado]**; o valor de capital: **[não confirmado]** no texto da norma. **A Luvela não vai ser ITP.** Usaria um ITP
como parceiro. A Belvo, por exemplo, exige que o parceiro diga que não é a entidade regulada e identifique a Belvo como
responsável pela iniciação (https://developers.belvo.com/docs/brazil-ofpi, lida em 13/11/2026). **[publicado]**

**d) Jornada sem redirecionamento (JSR) e "jornada otimizada".** Em vez de ir ao app do banco a cada pagamento, a
pessoa **vincula a conta uma vez** (com padrão FIDO, preso ao aparelho) e depois aprova pagamentos com biometria no app
de quem cobra. É a base do **Pix por aproximação** (carteiras digitais com NFC), regulado pelas Resoluções BCB 406 e
407 (agosto de 2024) e lançado ao público em **28/02/2025**. Fontes: notícias da Finsiders
(https://finsidersbrasil.com.br/regulamentacao/regras-para-pix-por-aproximacao-saem-nesta-quarta-feira) e InfoMoney,
por busca em 13/11/2026. **[publicado, por fonte secundária]**. A **Instrução Normativa BCB nº 740, de 29/05/2026**,
marca a "jornada otimizada" (iniciação com compartilhamento de dados, incluindo "Transferências Inteligentes"): testes
em produção desde **22/04/2026** e oferta ao público desde **22/06/2026**; bancos detentores de conta listados
(Nubank, Itaú, Bradesco, Banco do Brasil, Santander, PicPay, Sicredi, Sicoob e outros) são obrigados; para o
iniciador, oferecer é opcional, mas oferecer ao público exige ser transmissor de dados no escopo aplicável.
Fonte: https://legismap.com.br/leis-e-normas/instrucao-normativa-bcb-n-740-de-29-05-2026 (lida em 13/11/2026).
**[publicado]** Produtos já anunciados por ITPs: "Pagamento por Biometria" e "Pix Agendado" da Belvo (página acima).

**e) Pix Automático e a idade da empresa.** O Regulamento Pix, art. 11-T, § 1º, alterado pela **Resolução BCB nº 482,
de 05/06/2025** (em vigor desde **16/06/2025**), só permite oferecer Pix Automático ao recebedor que:
"I - esteja com número de inscrição no CNPJ ativo há pelo menos seis meses" e "II - não possua indícios de
cometimento de fraude, de acordo com critérios estabelecidos pelo próprio participante".
Fonte: https://www.normasbrasil.com.br/norma/resolucao-482-2025_479301.html (lida em 13/11/2026). **[publicado]**
Conferido também na fonte primária em 13/11/2026 (revisão cética): Banco Central,
https://www.bcb.gov.br/api/conteudo/app/normativos/exibenormativo?p1=Resolu%C3%A7%C3%A3o%20BCB&p2=482 (Res. BCB 482, de
05/06/2025, DOU de 09/06/2025; art. 11-T, § 1º, I e II, com o mesmo texto citado acima; o § 7º manda o provedor do
recebedor checar a idoneidade do cliente antes e durante o contrato).
Isso corrige a leitura de 12/11, que tratava os 6 meses como regra do Asaas: **é regra do Banco Central**, vale para
qualquer provedor. O resto já está na pesquisa 05 (o pagador autoriza uma vez, define valor máximo, cancela quando
quiser; instrução enviada 2 a 10 dias antes).
- Para a Luvela: a nossa assinatura só pode usar Pix Automático uns 6 meses depois do CNPJ.
- Para as empresas clientes: salão aberto há 3 meses também não pode. A Luvela precisa perguntar a data de abertura
  antes de oferecer "cobrança mensal automática". **[suposição]**
- Stripe: empresas **domiciliadas no Brasil** não têm Pix Automático na Stripe ("Pix Automático isn't available in
  Brazil"); Pix avulso sim. Fonte: https://docs.stripe.com/payments/pix (consultada pela busca de documentação da
  Stripe em 13/11/2026). **[publicado]**

**f) Pix por API por um provedor.** Para gerar cobrança Pix com aviso automático de pagamento, a empresa precisa de
conta num provedor (banco ou instituição de pagamento) que ofereça a API Pix. Exemplos lidos hoje:
- **Efí:** cada aplicação tem `Client_Id` e `Client_Secret` por ambiente e **exige certificado** (P12 ou PEM) em todas
  as chamadas, inclusive na autorização (mTLS); token de 3.600 s; a Efí também tem uma API de Open Finance com escopos
  como `gn.opb.payment.pix.send`. Fonte: https://dev.efipay.com.br/en/docs/api-open-finance/credenciais/ (lida em
  13/11/2026). **[publicado]** Para o dono, isso significa baixar e entregar um certificado: nada de "um toque".
- **Asaas, Mercado Pago:** ver 2.3.
- **Sem provedor:** o QR estático do Pix do próprio banco do dono, sem aviso automático (plano de 12/11, A2).

---

## 2. Sistema por sistema: como é ligar hoje

Legenda do tipo: **API aberta** (qualquer desenvolvedor cria um app e usa), **programa de parceiro** (precisa de
aprovação, homologação ou contrato), **fechado** (sem API pública achada).

### 2.1 WhatsApp

Detalhe completo na **pesquisa 10 (WhatsApp)**. Resumo: programa de parceiro (Tech Provider da Meta); o dono liga o
número pelo **popup da Meta (Embedded Signup v4)**, que pode manter o número no app WhatsApp Business (coexistência);
limite de 10 empresas novas por semana até a verificação completa; o dono paga as mensagens à Meta.
Fonte: https://developers.facebook.com/docs/whatsapp/embedded-signup (lida em 12/11/2026, no plano de integrações).
**[publicado]**

### 2.2 Google

| Serviço | Tipo | Como liga | O que o dono aprova | Aprovação do Google | Custo |
|---|---|---|---|---|---|
| **Google Agenda** | API aberta | OAuth com escopos estreitos (`calendar.app.created`, `calendar.freebusy`) | "A Luvela pode criar uma agenda Luvela e ver quando você está ocupado" | Em teste: **até 100 usuários de teste** e a autorização **vence em 7 dias**. Em produção sem verificação: aviso de "app não verificado" e teto de 100 usuários para escopos sensíveis. Verificação de escopo sensível: "até 10 dias" | Zero |
| **Perfil da Empresa** (horários, avaliações, novidades) | Programa de parceiro | OAuth com `business.manage`, depois do acesso aprovado | "A Luvela pode gerenciar o seu perfil" | Pedido por formulário, feito por quem gerencia um perfil **verificado há 60+ dias**; cota 0 até aprovar; prazo de análise: a FAQ do Google diz "Requests are reviewed within 14 days" (https://developers.google.com/my-business/content/faq, lida em 13/11/2026 na revisão cética) | Zero |
| **Avaliações** | Dentro do Perfil da Empresa | Mesmo acesso | Cada resposta pública passa por cartão | Igual acima | Zero |

Fontes: https://support.google.com/cloud/answer/15549945 (modo de teste, lida em 13/11/2026);
https://developers.google.com/identity/protocols/oauth2/production-readiness/sensitive-scope-verification e
https://developers.google.com/my-business/content/prereqs (lidas em 12/11/2026). **[publicado]**
Desconectar: o Google tem endpoint de revogação de token (`https://oauth2.googleapis.com/revoke`, padrão RFC 7009).
**[publicado]** (documentação de OAuth do Google; não relida hoje)

### 2.3 Instagram e Facebook

| Serviço | Tipo | Permissões | O que o dono aprova | Aprovação da Meta | Custo |
|---|---|---|---|---|---|
| **Publicar no Instagram** | Programa de parceiro para contas de terceiros | `instagram_business_basic`, `instagram_business_content_publish` | Login do Instagram (conta profissional); cada post por cartão | Contas nossas: acesso padrão, sem revisão. Contas de clientes: **acesso avançado = revisão do app + empresa verificada** | Zero |
| **Mensagens do Instagram** | Idem | `instagram_business_basic`, `instagram_business_manage_messages` | Login do Instagram | Idem | Zero |
| **Página do Facebook** | Idem | `pages_manage_posts` e afins **[não confirmado hoje]** | Login do Facebook | Idem | Zero |

Regras das mensagens do Instagram (https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/messaging-api,
lida em 13/11/2026) **[publicado]**: a empresa só escreve para quem escreveu primeiro; janela de **24 horas** (até 7
dias depois de anúncio de clique para Direct); respostas de humano podem usar a etiqueta de **7 dias** "Human
Agent"; texto até 1.000 bytes; até 10 imagens de 8 MB; sem grupos. Prazo da revisão do app da Meta: **[não
confirmado]** (a Meta não publica um número; ver pesquisa 10).

### 2.4 Pagamentos e bancos

| Sistema | Tipo | Como liga | O que o dono aprova | Aprovação do provedor | Custo para o dono |
|---|---|---|---|---|---|
| **Mercado Pago** | API aberta | **OAuth de verdade (um toque)**: `auth.mercadopago.com/authorization` com `state`; código vale **10 min**; token **180 dias**; **PKCE opcional** (S256) | "A Luvela pode criar cobranças na sua conta" na tela do Mercado Pago | Conta comum do dono; nosso app de desenvolvedor | Pix 0,99% (blog do MP, 12/11) |
| **Asaas** | API aberta, sem OAuth | O dono **cria uma chave de API** no painel e cola na Luvela (tela guiada) | Ele mesmo escolhe as permissões da chave | Conta do dono: análise de até 2 dias úteis (12/11) | R$ 1,59 por cobrança paga (página de preços, 12/11) |
| **Efí** | API aberta, com certificado | Aplicação + `Client_Id`/`Client_Secret` + **certificado P12** do dono | Criar a aplicação e entregar o certificado | Conta Efí do dono | Pix 1,19% (12/11) |
| **Stripe (Brasil)** | API aberta | Stripe Connect (contas conectadas) **[não confirmado hoje o fluxo de Connect para contas BR]** | Cadastro na Stripe | Ativação da conta Stripe | Ver página de preços da Stripe; Pix avulso sim, **Pix Automático não** para empresa no Brasil |
| **NuPay** | Programa de parceiro restrito | Conta NuPay for Business + intermediário | Credenciamento da NuPay | "Ainda restrito" | **[não confirmado]** |
| **Pluggy** (Open Finance: dados e pagamentos) | Contrato | Widget de conexão: a pessoa escolhe o banco e aprova no app dele | Consentimento no banco, por empresa parceira (RC 21/2026) | Contrato com a Pluggy | Para nós: **Dados R$ 2.500/mês** (até 500 conexões ativas); **Pagamentos R$ 500/mês** (Pix por Open Finance, QR dinâmico, link de pagamento, **Pix Automático** e transferências programadas inclusos); sandbox incluso; teste grátis de 15 dias em produção |
| **Belvo** | Contrato | Pix via Open Finance com redirecionamento; Pagamento por Biometria (sem redirecionamento); Pix Agendado | Idem | Contrato | Preço não publicado **[não confirmado]** |
| **Iniciador, Celcoin** | Contrato (infraestrutura para quem quer ser ou usar ITP) | Idem | Idem | Contrato | Preço não publicado **[não confirmado]**; Celcoin não pesquisado a fundo hoje |

Fontes (lidas em 13/11/2026, salvo indicação): Mercado Pago, https://www.mercadopago.com.br/developers/pt/docs/security/oauth/creation;
Asaas, https://docs.asaas.com/docs/gerenciamento-de-permissões-de-chaves-de-api; Efí, link de 1.5 f; Stripe,
https://docs.stripe.com/payments/pix; Pluggy, https://www.pluggy.ai/pricing; Belvo, https://developers.belvo.com/docs/brazil-ofpi;
preços de Asaas, Mercado Pago e Efí, `docs/INTEGRACOES_PLANO.md` seção 3.2 (12/11/2026). **[publicado]**

**Correção ao plano de 12/11 (Asaas).** O plano diz que a chave do Asaas "pode tudo (não tem escopo)". A
documentação de hoje mostra **permissões por chave**: cada recurso com `READ` ou `READ_WRITE`, entre eles `CUSTOMER`,
`PAYMENT`, `WEBHOOK`, `PIX_AUTOMATIC`, e também `TRANSFER`, `PIX_TRANSACTION` e `BILL`. Em conta comum, as permissões
se definem **na interface web**; por API, só para subcontas. Sem permissões informadas, a chave nasce com **tudo em
`READ_WRITE`**. **[publicado]** O tutorial da Luvela deve pedir ao dono uma chave só com o necessário (clientes,
cobranças, webhooks; leitura do extrato se ele quiser conciliação), **nunca** `TRANSFER`, `PIX_TRANSACTION` nem `BILL`,
e a Luvela confere a permissão no primeiro uso: se a chave consegue transferir, recusa e explica. **[suposição]**
(como conferir sem tentar transferir: **[não confirmado]**; talvez pelo erro de permissão de um endpoint de leitura de
transferências).

**Pagar uma conta (boleto) pela Luvela.** Tecnicamente: pela API do provedor do dono (`BILL` no Asaas) ou por
iniciação de pagamento do Open Finance. Fica fora: mover dinheiro está na lista do que a Luvela nunca faz
(`NEVER_TYPES` em `app/services/business/actions.py`). **[medido]** O que cabe é preparar o boleto e abrir o app do
banco do dono com o código copiado.

### 2.5 Notas fiscais

| Serviço | Tipo | Como liga | Aprovação | Custo |
|---|---|---|---|---|
| **NFS-e, Emissor Nacional (API)** | API aberta do governo, com certificado | **mTLS com certificado ICP-Brasil A1 ou A3 da própria empresa**; o usuário do certificado precisa ser um ator da nota (prestador, tomador ou intermediário) | Nenhuma além do certificado | Zero de taxa; o certificado A1 custa à empresa |
| **NFS-e por provedor** (Focus NFe e outros) | API aberta paga | O dono sobe o A1 no provedor | Contrato | Focus Growth R$ 572/mês (12/11) |
| **Ler NF-e recebidas** (Distribuição DF-e) | API do governo, com certificado | A1 da empresa; resumo sem manifestação, XML completo depois da "ciência" | Nenhuma | Zero |

Fontes: Manual dos Contribuintes do Emissor Público Nacional v1.2, out/2025
(https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/documentacao-atual/manual-contribuintes-emissor-publico-api-sistema-nacional-nfs-e-v1-2-out2025.pdf/@@download/file),
lido por busca em 13/11/2026; ofício da Fenacon pedindo **procuração eletrônica** (jun/2026,
https://fenacon.org.br/wp-content/uploads/2026/06/OF.P.0100-Viabilizacao-de-procuracao-eletronica-na-NFS-e-Nacional.pdf);
pesquisa 05, seção 5. **[publicado]** Um blog de fornecedor afirma que já dá para emitir com um certificado para vários
CNPJs por procuração eletrônica: **[não confirmado]**. Se for verdade, muda o jogo (a Luvela emitiria com o ok de
cada empresa, sem guardar o A1 dela). Conferir no portal da NFS-e antes de decidir.

### 2.6 Delivery e marketplaces

| Sistema | Tipo | Como liga | Aprovação | Custo |
|---|---|---|---|---|
| **iFood** | Programa de parceiro | OAuth do iFood; cada restaurante autoriza o app | Conta de desenvolvedor com **CNPJ**; app inteiro homologado; no máximo 1 homologação a cada 4 h | Zero de taxa (pesquisa 06) |
| **99Food e Keeta** | Fechado para app avulso; aberto por padrão de setor | Integram pelo **Open Delivery** (padrão da Abrasel) e por sistemas de PDV (Saipos, Teknisa, CardápioWeb) | Pelo parceiro de PDV **[não confirmado]** | **[não confirmado]** |

Fontes: pesquisa 06, seção 1.4 (iFood, 08/11/2026); https://www.abcdacomunicacao.com.br/99food-e-keeta-concluem-integracao-ao-open-delivery/
(por busca, 13/11/2026). **[publicado, por fonte secundária]** API pública de desenvolvedor da 99Food ou da Keeta:
**não achei**. Lembrete da pesquisa 06: o iFood é dono da Anota AI, concorrente direta em restaurantes.

### 2.7 Sistemas de gestão

| Sistema | Tipo | Como liga | Notas |
|---|---|---|---|
| **Bling** | API aberta | OAuth 2.0 (código de autorização); token de renovação de 30 dias; **MCP oficial** com OAuth 2.1 + PKCE | Mudar os escopos do app revoga todos os usuários; 3 req/s por conta (pesquisa 06) |
| **Conta Azul** | API aberta + marketplace de parceiros | OAuth 2.0 (código de autorização), um par de tokens por empresa | Os termos de parceria dizem que **não há cobrança** para o parceiro no marketplace; guias de terceiros dizem que **não há webhooks** nativos (exige consulta periódica) **[não confirmado]** |
| **Omie** | API aberta, sem OAuth | `app_key` + `app_secret` que o dono copia do painel | Trocar o par no painel invalida o antigo |
| **Trinks** | Fechado | Sem documentação oficial achada | Só conectores de comunidade (pesquisa 06) |
| **Booksy** | Programa de parceiro | API de parceiros em "alpha", acesso a pedido | Chaves RSA trocadas por JWT curto, segundo catálogos de terceiros **[não confirmado]** |

Fontes: pesquisa 06 (Bling, 08/11/2026); https://contaazul.com/termos/parceria-de-integracao-v1/ e
https://contaazul.com/desenvolvedores/ (por busca, 13/11/2026); https://ajuda.omie.com.br/pt-BR/articles/499061-obtendo-a-chave-de-acesso-para-integracoes-de-api
(por busca, 13/11/2026); Booksy, https://apis.io/apis/booksy/booksy-public-api/ (catálogo de terceiro). **[publicado]**

---

## 3. Construir ou comprar, e o que é uma "conexão" dentro da Luvela

### 3.1 Plataformas de integração

Preços e cobertura conferidos na pesquisa 06 (08/11/2026); não reli hoje.

| Plataforma | O que faz | Preço de entrada | Brasil | Prisão ao fornecedor |
|---|---|---|---|---|
| **Nango** | Guarda e renova tokens de 1.200+ APIs; funções e proxy | Grátis até 10 conexões; US$ 50/mês + US$ 0,29 por conexão | Conta Azul e VTEX; sem Bling, Omie, Asaas, Mercado Pago, iFood | Média: os tokens moram lá; auto-hospedar só no Enterprise |
| **Composio** | Ferramentas prontas para agentes | Grátis (100 mil chamadas); Pro US$ 29/mês | Google Perfil, Instagram, WhatsApp, Agenda; nada brasileiro achado | Média |
| **Pipedream Connect** | Autenticação de 3.000+ APIs | US$ 99/mês (anual) | Hotmart, Nuvemshop, RD Station | Média; comprada pela Workday (anúncio de 19/11/2025) |
| **Merge** | API unificada (contabilidade, CRM, RH) | US$ 650/mês até 10 contas | Feita para EUA e Europa | Alta |
| **Pluggy, Belvo** | API unificada de bancos (Open Finance) | R$ 2.500/mês (dados) ou R$ 500/mês (pagamentos) na Pluggy | É o caso de uso | Média; RC 21/2026 pesa |

**Recomendação [suposição]:** construir direto. Os conectores que mais valem para a Luvela (WhatsApp, Google,
Instagram, Mercado Pago, Asaas, Bling, Conta Azul) são poucos, têm documentação boa, e nenhuma plataforma cobre os
brasileiros. Pagar por conexão para guardar seis tipos de token não compensa. Exceção: Open Finance, que é sempre
comprado (só um participante regulado acessa). Rever com uns 15 conectores ou quando os pilotos pedirem sistemas da
cauda longa.

### 3.2 O que uma conexão é, no nosso banco

O plano de 12/11 (seção 4.2) já define o contrato do conector (`capabilities`, `connect`, `health`, `handle_event`,
`execute`, `estimate_cost`, `disconnect`) e os campos novos de `connections`. Aqui entra o que falta para o "um toque":

**Estados de uma conexão** **[suposição]**:

```
nao_ligada -> autorizando -> ligada -> precisa_reconectar -> ligada
                  |             |            |
                  v             v            v
               recusada      com_erro    revogada (pelo dono, por nós ou pelo provedor)
```

- `autorizando` guarda `state`, o verificador PKCE e a hora; expira em 10 minutos (o código do Mercado Pago vale isso).
- `precisa_reconectar` nasce de: token de renovação vencido (Google em teste: 7 dias; Bling: 30 dias), erro 401,
  escopo retirado pelo dono, chave do Asaas desativada por **3 meses sem uso** (pesquisa 06). Vira aviso para o dono
  com um botão "Reconectar", que reabre o mesmo fluxo.
- Campos que faltam no plano de 12/11: `scopes_requested`, `scopes_granted`, `auth_kind` (`oauth`, `api_key`,
  `certificate`, `embedded_signup`, `manual`), `token_expires_at`, `refresh_expires_at`, `last_ok_at`,
  `last_sync_at`, `revoked_at`, `revoked_by`.
- **Saúde:** uma chamada barata de leitura por conector (por exemplo, "quem sou eu" ou listar 1 item), rodada pelo
  agendador e a cada uso; três falhas seguidas viram `com_erro`.
- **Revogar de verdade:** desconectar chama a revogação do provedor quando existe (Google: endpoint de revogação;
  Meta: remover permissões do app; Mercado Pago e Bling: **[não confirmado]** se há endpoint) e apaga o segredo. Se o
  provedor não revoga por API, a tela diz como o dono remove o acesso lá.

### 3.3 Onde os segredos moram

**[suposição]**, alinhado à pesquisa 09 (ASVS) e à RFC 9700:

1. **Tabela própria** (`integration_credentials`), nunca em `connections`, nunca na exportação de dados, nunca em log,
   nunca no contexto do modelo.
2. **Cifra em envelope:** cada segredo cifrado com AES-256-GCM e uma chave de dados própria; a chave de dados cifrada
   por uma chave mestra que fica fora do banco (cofre de segredos do servidor na produção, P1). O identificador da
   empresa entra como dado associado da cifra, então um segredo copiado para outra empresa não abre.
3. **Rotação:** trocar a chave mestra recifra só as chaves de dados. Token de renovação que o provedor gira (Bling,
   Mercado Pago) é salvo na hora, em transação, para não perder o novo.
4. **Menor privilégio:** escopos mínimos por conector (2.2 a 2.7); chave do Asaas sem transferência; IP fixo do
   servidor na lista de IPs permitidos do Asaas (o Asaas recusa com 403 o que vem de outro IP, pesquisa 06).
5. **Certificados A1:** a Luvela não guarda certificado de cliente enquanto houver alternativa (provedor fiscal ou
   procuração eletrônica, 2.5).

### 3.4 Como testar sem conta real

| Camada | Como |
|---|---|
| Testes automáticos | Conectores de mentira (sempre funciona, falha, repete eventos), como no plano A0; respostas gravadas dos provedores reproduzidas nos testes |
| OAuth | Um servidor OAuth falso local nos testes (emite código, troca por token, recusa `state` errado) **[suposição]** |
| Sandboxes oficiais | Asaas (`sandbox.asaas.com`); Mercado Pago (credenciais de teste com `test_token=true`); Stripe (sandbox com "Simulate scan" para Pix e CPF `000.000.000-00`); Efí (ambiente de homologação com credenciais próprias); Pluggy (sandbox incluso); Malga (sandbox para NuPay) |
| Contas nossas | Google em modo de teste (nossas contas como usuários de teste); Meta com número de teste e acesso padrão às nossas contas |
| Antes de cliente | Modo ensaio e lista de destinos permitidos (plano de 12/11, 4.3) |

Fontes dos sandboxes: as páginas de 2.4 e a seção 3.2 do plano de 12/11. **[publicado]**

---

## 4. O ok do dono num toque, provando que foi ele

### 4.1 O que já existe

`app/services/business/actions.py` já tem níveis de aprovação, executor com chave de idempotência, recibo e
"Desfazer"; `NEVER_TYPES` barra mover dinheiro. **[medido]** Hoje o ok é um toque no cartão dentro do app, com a
sessão aberta. Falta: pedir o ok **fora do app** e **provar** que foi o dono nas ações sérias.

### 4.2 O pedido de aprovação

Desenho **[suposição]**, inspirado no CIBA (1.3) e na "ligação dinâmica" da PSD2 europeia (o código de autenticação
fica preso ao valor e ao recebedor; Regulamento Delegado (UE) 2018/389, art. 5,
https://eur-lex.europa.eu/eli/reg_del/2018/389/oj, citado de memória, não relido hoje):

- Um registro `approval_requests`: ação de origem (`mira_actions.id`), **frase de conferência** (a *binding message*:
  "Cobrar R$ 180 da Juliana por Pix, vence sex."), **resumo assinado** (hash do conteúdo exato que será executado),
  canal, `expires_at`, nível exigido, situação, quem aprovou, como, e quando.
- **Prazo:** cobrança e mensagem para cliente, 24 h; publicação, 72 h; o que depende de horário (lembrete de amanhã)
  vence antes da hora do envio. Vencido, vira "Não aprovado a tempo"; nada acontece sozinho.
- **Mudou, perde o ok:** se o conteúdo muda depois da aprovação, o hash não bate e a ação volta para aprovação.

### 4.3 Por onde o pedido chega

| Canal | Como | Prova de que foi ele | Observações |
|---|---|---|---|
| **No app** (cartão) | Como hoje | Sessão aberta | Base de tudo |
| **Notificação do celular** | Web Push no PWA | Abre o app no cartão; a prova é a sessão ou a passkey | No iPhone, só a partir do **iOS 16.4**, só com o app **na tela inicial** e só depois de um toque do dono pedindo os avisos (https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/, lida em 13/11/2026) **[publicado]** |
| **WhatsApp com botão** | Mensagem com botões "Aprovar" / "Ver" no número da Luvela para o dono | Fraca: quem está com o celular aprova | Fora da janela de 24 h exige modelo aprovado e custa (pesquisa 10). Bom para ações N2 comuns; para as sérias, o botão abre o app e pede a passkey **[suposição]** |
| **Passkey (digital ou rosto)** | WebAuthn com verificação do usuário obrigatória; o desafio do servidor leva o hash da ação | Forte: chave presa ao aparelho, com biometria | A **WebAuthn Nível 3 virou Recomendação do W3C em 25/08/2026** (https://www.w3.org/TR/webauthn-3/, lida em 13/11/2026) **[publicado]** |

A **Secure Payment Confirmation** do W3C (uma tela do navegador que mostra valor e recebedor antes da biometria)
segue como rascunho de Candidata a Recomendação em 2026 (https://www.w3.org/TR/secure-payment-confirmation/, por
busca em 13/11/2026). **[publicado]** Não depender dela; a nossa própria tela faz o papel. **[suposição]**

### 4.4 Quais ações pedem o quê

**[suposição]**, sobre os níveis do plano de 12/11 (seção 4.5):

| Ação | Ok exigido |
|---|---|
| Responder cliente dentro do combinado, lembrete de horário | Toque (ou "Agir sozinha", se o dono ligou) |
| Enviar cobrança, responder avaliação, publicar post | Toque no app ou botão no WhatsApp, com a frase de conferência |
| Ligar uma conexão que escreve (Asaas, Mercado Pago, publicar no Instagram), emitir nota, ligar uma rotina para clientes, trocar a chave Pix | **Passkey**, com a frase de conferência |
| Mover dinheiro, pagar conta, transferir | **Nunca pela Luvela** (`NEVER_TYPES`); a Luvela abre o app do banco do dono com tudo preenchido e ele faz lá |

### 4.5 Recibo e "Desfazer"

- **Recibo** gerado pelo código a partir do resultado real (regra que já existe): o quê, para quem, quanto, quando,
  quem aprovou, por qual canal ("aprovado com a digital no iPhone, 14:02").
- **Desfazer** com prazo onde o mundo deixa: cancelar cobrança ainda não paga (Asaas e Mercado Pago permitem
  cancelar **[não confirmado hoje]** os endpoints), apagar post, apagar resposta de avaliação (o Google permite apagar
  a resposta, pesquisa 06). Mensagem enviada e nota emitida não se desfazem do mesmo jeito: o recibo diz isso antes do
  ok ("depois de enviada, não dá para apagar").

### 4.6 O que regulador e boa prática pedem (para pagamentos)

- **Pix:** o Regulamento tem um anexo de requisitos mínimos de experiência do usuário (por exemplo, mostrar valor e
  recebedor antes de confirmar). Versões futuras aparecem como "IV_RequisitosMinimosparaExperienciadoUsuario" no site
  do Banco Central (https://www.bcb.gov.br/content/estabilidadefinanceira/pix/Regulamento_Pix/versoes_futuras/IV_RequisitosMinimosparaExperienciadoUsuario-versao7-1.pdf).
  O texto: **[não confirmado]** (não abri o PDF). Vale para quem inicia o pagamento (banco ou ITP), não para a Luvela,
  mas é a referência de tela.
- **Open Finance:** consentimento específico por finalidade e por parceiro (RC 21/2026); jornada sem redirecionamento
  com vinculação FIDO ao aparelho (1.5 d).
- **CDC e LGPD na cobrança:** pesquisa 09, seções 2.5 e 5.8.

---

## 5. A ordem de trabalho

Base: as fatias do plano de 12/11 (A0 a A5, T1 a T4, P1 a P4, L1 a L7). O que muda com esta pesquisa:

**Agora, sem CNPJ e sem conta de ninguém:**
1. **A0 ampliada:** registro de conexões com os estados e campos de 3.2, o cofre de 3.3, o servidor OAuth falso de
   teste e `approval_requests` (4.2). **[suposição]** É o que deixa "um toque" igual para todo conector.
2. **Passkey do dono:** cadastrar a digital ou o rosto na configuração da conta e pedir na lista de 4.4. Funciona
   no PWA, sem provedor e sem custo.
3. **Web Push para o dono** (com o passo "adicione à tela inicial" no iPhone).
4. A1 a A5 do plano (agenda, Pix do seu banco, contatos, rotinas, extrato por arquivo), sem mudança.

**Em teste, com contas de desenvolvedor que não pedem CNPJ** (qual pede CNPJ: **[não confirmado]** para cada uma):
5. **Mercado Pago por OAuth** com credenciais de teste: é o melhor exemplo de "um toque" em pagamento, e o dono não
   precisa copiar nada. Sobe na fila em relação ao plano de 12/11 (era L5). **[suposição]**
6. **Asaas no sandbox** (T2) com o tutorial da chave **com permissões mínimas** (2.4).
7. **Google Agenda em modo de teste** (T4) e **Bling por OAuth** (só se um piloto usar Bling).
8. WhatsApp com o número de teste (T1, pesquisa 10).

**No dia do CNPJ (relógios que não são nossos):**
9. Verificação da empresa na Meta (WhatsApp, Instagram), Perfil da Empresa da Luvela no Google (conta 60 dias),
   projeto no Google Cloud verificado, conta de desenvolvedor do iFood se um piloto pedir.
10. **Anotar a data do CNPJ:** o Pix Automático da própria assinatura só abre 6 meses depois (Res. BCB 482/2025).

**Depois, por demanda e escala:**
11. Pix pelo Open Finance para as empresas cobrarem (via um ITP: Pluggy Pagamentos a R$ 500/mês é o piso achado),
    quando a conta fechar e a RC 21/2026 estiver clara. **[suposição]**
12. Extrato automático (Pluggy Dados), Conta Azul, Omie, NFS-e (provedor ou procuração eletrônica), iFood.
13. **Não fazer:** NuPay (restrito, um banco só), Trinks e Booksy (fechados), ser ITP (licença e capital).

---

## 6. Recomendação

1. Tratar "conexão" como produto: um registro único com estados, escopos pedidos e concedidos, saúde, última
   sincronização e revogação real, e um cofre com cifra em envelope. É barato agora e caro depois.
2. Usar **OAuth sempre que o provedor oferecer** (Google, Meta, Mercado Pago, Bling, Conta Azul) e um **tutorial
   guiado com permissões mínimas** onde não oferece (Asaas, Omie). Promover o Mercado Pago a primeiro provedor de
   cobrança "de um toque" nos testes, ao lado do Asaas.
3. Para ações sérias, **passkey com frase de conferência**, prazo, recibo e "Desfazer". WhatsApp com botão só para o
   que é de risco baixo.
4. **Não perseguir NuPay.** O equivalente aberto é o Pix pelo Open Finance, que entra mais tarde por um ITP parceiro.
5. **Open Finance de dados fica para depois**: além do preço, a RC 21/2026 exige auditoria anual do parceiro.
6. Corrigir dois pontos do plano de 12/11: os 6 meses do Pix Automático são **regra do Banco Central**; e a chave do
   Asaas **tem permissões por recurso**.

### Tabela final

| Sistema | Como conecta | O que o dono vê | O que precisamos primeiro | Tempo de aprovação do provedor | Custo |
|---|---|---|---|---|---|
| WhatsApp | Popup da Meta (Embedded Signup v4) | "Conectar WhatsApp" abre a Meta; escolhe o número que já usa | Conta de desenvolvedor (teste); CNPJ, verificação da empresa e revisão do app (real) | Revisão do app **[não confirmado]**; 10 empresas novas por semana até a verificação | A empresa paga a Meta por mensagem (pesquisa 10) |
| Google Agenda | OAuth, escopos estreitos | Tela do Google: "criar uma agenda Luvela e ver quando você está ocupado" | Projeto no Google Cloud; site e política no domínio | Teste já (100 usuários, 7 dias); verificação "até 10 dias" | Zero |
| Perfil da Empresa no Google | OAuth `business.manage` depois do acesso | Tela do Google; cada resposta a avaliação por cartão | Perfil verificado há 60+ dias; formulário de acesso | 60 dias + análise de até 14 dias (FAQ do Google) | Zero |
| Instagram (publicar e mensagens) | Login do Instagram | Tela do Instagram; cada post por cartão | Conta profissional; empresa verificada na Meta | Contas nossas: na hora. Clientes: revisão do app **[não confirmado]** | Zero |
| Mercado Pago | OAuth com PKCE | Tela do Mercado Pago: "criar cobranças na sua conta" | App de desenvolvedor; credenciais de teste | Na hora | Pix 0,99% para o dono |
| Asaas | Chave de API colada (tutorial) | Passo a passo para criar a chave só com o necessário | Sandbox; IP fixo do servidor | Conta do dono: até 2 dias úteis | R$ 1,59 por cobrança paga |
| Efí | Credenciais + certificado | Envio do certificado P12 | Homologação Efí | Conta do dono | Pix 1,19% |
| Stripe (Brasil) | Stripe Connect **[não confirmado]** | Cadastro na Stripe | Sandbox | Ativação da conta | Página de preços da Stripe; sem Pix Automático no Brasil |
| NuPay | Conta NuPay for Business + intermediário | Pagador aprova no app Nubank | Credenciamento NuPay | "Ainda restrito" | **[não confirmado]** |
| Pix pelo Open Finance (cobrar) | Pela API de um ITP (Pluggy, Belvo, Efí) | Cliente final aprova no app do banco ou com biometria | Contrato com ITP | Contrato | Pluggy Pagamentos R$ 500/mês para nós |
| Pix Automático | Pelo provedor de pagamento | Cliente autoriza uma vez no banco | CNPJ ativo há 6+ meses | Regra do Banco Central | Tarifa do provedor |
| Extrato pelo Open Finance | Widget do agregador | Escolhe o banco e aprova no app dele | Contrato; auditoria anual (RC 21/2026) | Contrato | Pluggy Dados R$ 2.500/mês + auditoria |
| NFS-e (Emissor Nacional) | API com mTLS e certificado | Cartão com todos os campos da nota | A1 da empresa ou provedor; procuração **[não confirmado]** | Nenhuma | Zero; provedor R$ 572/mês |
| Ler NF-e recebidas | Distribuição DF-e com certificado | Notas aparecem para conferir | A1 da empresa | Nenhuma | Zero |
| iFood | OAuth do iFood | Restaurante autoriza o app | Conta com CNPJ; homologação | Homologação (1 a cada 4 h) | Zero de taxa |
| 99Food, Keeta | Open Delivery via PDV | Pelo sistema do restaurante | Parceiro de PDV | **[não confirmado]** | **[não confirmado]** |
| Bling | OAuth 2.0 (e MCP oficial) | Tela do Bling | App de desenvolvedor | **[não confirmado]** | Zero |
| Conta Azul | OAuth 2.0 | Tela da Conta Azul | App no portal de desenvolvedores | **[não confirmado]** | Zero no marketplace |
| Omie | `app_key` + `app_secret` | Tutorial para copiar o par | Nada | Nenhuma | Zero |
| Trinks, Booksy | Fechado ou parceiro restrito | "Não achei meu sistema" + importar planilha | Contato comercial | **[não confirmado]** | **[não confirmado]** |

---

## 7. O que não consegui confirmar

- Texto oficial da Resolução Conjunta nº 21/2026 e da RC 7/2023 (li por escritórios e imprensa).
- Capital mínimo e prazo de autorização de um ITP no texto da norma.
- Se a NuPay for Business tem API própria aberta e qual o custo para o lojista.
- Preços de Belvo, Iniciador e Celcoin.
- Fluxo da Stripe Connect para contas brasileiras e a tabela de preços do Pix na Stripe Brasil.
- Prazo de revisão do app na Meta. (O prazo de análise do acesso ao Perfil da Empresa no Google foi achado na revisão
  cética de 13/11/2026: "Requests are reviewed within 14 days", FAQ do Google.)
- Se Bling, Mercado Pago e Conta Azul têm endpoint de revogação de token; se a Conta Azul tem webhooks.
- Se a emissão de NFS-e por procuração eletrônica já vale no Emissor Nacional.
- Quais contas de desenvolvedor (Mercado Pago, Bling, Conta Azul, iFood) exigem CNPJ para o modo de teste.
- Como um OAuth volta para um PWA instalado no iPhone (testar em aparelho real).
- O texto do anexo de requisitos mínimos de experiência do Pix.

## 8. Fontes

Lidas em 13/11/2026, salvo indicação:

- OpenID CIBA Core 1.0: https://openid.net/specs/openid-client-initiated-backchannel-authentication-core-1_0.html
- FAPI 2.0 Security Profile (final): https://openid.net/specs/fapi-security-profile-2_0-final.html
- FAPI 2.0, testes finais: https://openid.net/fapi2-0-final-conformance-tests-available/
- W3C WebAuthn Nível 3: https://www.w3.org/TR/webauthn-3/
- W3C Secure Payment Confirmation: https://www.w3.org/TR/secure-payment-confirmation/
- WebKit, Web Push no iOS 16.4: https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/
- Google, modo de teste do OAuth: https://support.google.com/cloud/answer/15549945
- Regulamento NuPay: https://nubank.com.br/contratos/regulamento-nupay
- Malga, NuPay: https://docs.malga.io/documentations/payment-methods/nupay
- Resolução BCB 482/2025 (Pix Automático, CNPJ de 6 meses): https://www.normasbrasil.com.br/norma/resolucao-482-2025_479301.html
- IN BCB 740/2026 (jornada otimizada): https://legismap.com.br/leis-e-normas/instrucao-normativa-bcb-n-740-de-29-05-2026
- Resolução BCB 80/2021 (ITP): https://legismap.com.br/leis-e-normas/resolucao-bcb-n-080-de-25-03-2021
- Voto BCB 122/2024 (ITP e jornada sem redirecionamento): https://normativos.bcb.gov.br/Votos/BCB/2024122/Voto_do_BC_122_2024.pdf
- Resolução BCB 494/2025 (reescreve o art. 9º da Res. 80), Banco Central (lida em 13/11/2026): https://www.bcb.gov.br/api/conteudo/app/normativos/exibenormativo?p1=Resolu%C3%A7%C3%A3o%20BCB&p2=494
- RC 21/2026, texto oficial no Banco Central (lido em 13/11/2026): https://www.bcb.gov.br/api/conteudo/app/normativos/exibenormativo?p1=Resolu%C3%A7%C3%A3o%20Conjunta&p2=21
- RC 21/2026 (parcerias), Capital Aberto: https://capitalaberto.com.br/regulacao/2026/10/bc-endurece-regras-de-parcerias-no-open-finance
- RC 21/2026, Cescon Barrieu: https://cesconbarrieu.com.br/open-finance-cmn-e-bcb-reformulam-as-regras-de-parcerias-e-de-governanca/
- Consentimento sem limite de 12 meses: https://agenciagov.ebc.com.br/noticias/202310/bc-simplifica-renovacao-de-consentimentos-no-open-finance-e-amplia-prazo-de-validade-do-compartilhamento
- Pix por aproximação: https://finsidersbrasil.com.br/regulamentacao/regras-para-pix-por-aproximacao-saem-nesta-quarta-feira
- Belvo, pagamentos no Brasil: https://developers.belvo.com/docs/brazil-ofpi
- Pluggy, preços: https://www.pluggy.ai/pricing
- Efí, Open Finance e credenciais: https://dev.efipay.com.br/en/docs/api-open-finance/credenciais/
- Asaas, permissões de chaves: https://docs.asaas.com/docs/gerenciamento-de-permissões-de-chaves-de-api
- Mercado Pago, OAuth: https://www.mercadopago.com.br/developers/pt/docs/security/oauth/creation
- Stripe, Pix: https://docs.stripe.com/payments/pix
- Instagram, mensagens: https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/messaging-api
- NFS-e, Manual dos Contribuintes v1.2: https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/documentacao-atual/manual-contribuintes-emissor-publico-api-sistema-nacional-nfs-e-v1-2-out2025.pdf/@@download/file
- Fenacon, procuração eletrônica: https://fenacon.org.br/wp-content/uploads/2026/06/OF.P.0100-Viabilizacao-de-procuracao-eletronica-na-NFS-e-Nacional.pdf
- 99Food e Keeta no Open Delivery: https://www.abcdacomunicacao.com.br/99food-e-keeta-concluem-integracao-ao-open-delivery/
- Conta Azul, termos de parceria: https://contaazul.com/termos/parceria-de-integracao-v1/
- Omie, chave de acesso: https://ajuda.omie.com.br/pt-BR/articles/499061-obtendo-a-chave-de-acesso-para-integracoes-de-api
- Booksy (catálogo de terceiro): https://apis.io/apis/booksy/booksy-public-api/
- Herdadas do plano de 12/11/2026 e da pesquisa 06 (08/11/2026): Embedded Signup da Meta, verificação de escopo do
  Google, Perfil da Empresa, preços de Asaas, Mercado Pago, Efí, Focus NFe, iFood, Bling, Nango, Composio, Pipedream,
  Merge (links completos em `docs/INTEGRACOES_PLANO.md` e `docs/research/06-integracoes-e-sistemas-do-cliente.md`).
