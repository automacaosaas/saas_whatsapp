# Luvela: o plano para conectar tudo o que cuida de uma empresa

> Estudo feito em 12/11/2026. Li o plano aprovado (`docs/MIRA_BRAIN_PLAN.md`), as pesquisas 01 a 09, os próximos passos
> do Luiz e o código (conexões, ações, rotinas, lua do mês, o motor antigo de WhatsApp). Depois conferi, nas páginas
> oficiais de cada serviço, o que mudou desde a pesquisa de 08/11. Onde não consegui confirmar, está escrito
> **[não confirmado]**. Nada foi alterado no repositório, nenhuma conta foi criada e nenhuma API foi chamada.

---

## Parte 1 · Resumo para o Luiz (uma página)

**A ideia em uma frase:** a Luvela começa cuidando da empresa com o que não depende de ninguém (agenda, Pix do banco do
dono, contatos, rotinas), aprende a falar com o mundo em contas de teste, e só então liga o WhatsApp e as cobranças de
verdade, quando o CNPJ existir. As aprovações demoradas (Google, Instagram, iFood) correm em paralelo.

**O que dá para entregar já, sem CNPJ e sem conta nenhuma:**

1. **Agenda da Luvela.** "Marca a Juliana sábado às 10h, corte." Vira um horário na agenda, com o lembrete do cliente
   pronto. Enquanto o WhatsApp oficial não está ligado, o lembrete aparece com um botão **"Enviar pelo meu WhatsApp"**:
   abre o WhatsApp do próprio dono com a mensagem escrita, e ele só toca em enviar. A Luvela nunca diz "enviei".
2. **Pix do seu banco.** O dono informa a chave Pix uma vez. A Luvela gera o "copia e cola" e o QR Code com o valor
   certo. O dinheiro cai direto na conta dele, em qualquer banco, **sem taxa e sem provedor**. Ele confirma com um toque
   ("Recebi").
3. **Contatos.** O dono sobe uma planilha ou o arquivo de contatos do celular e a Luvela organiza os clientes.
4. **Rotinas que rodam de verdade.** Hoje elas ficam só guardadas. Passam a rodar em **ensaio**: a Luvela mostra o que
   faria e quando, e o que é só para o dono (o resumo da agenda do dia, por exemplo) já acontece de fato.

**O que pede só contas de teste (você cria em uma tarde, sem CNPJ):** o número de teste do WhatsApp na Meta e o
ambiente de testes do Asaas. Com os dois, a Luvela atende, lembra horário e cobra de ponta a ponta, só com o seu celular
e dinheiro de mentira.

**O que espera o CNPJ:** WhatsApp real para clientes (verificação da empresa na Meta e uma revisão do app), cobranças
reais pelo Asaas, a assinatura da própria Luvela e o e-mail profissional.

**O que demora por regra dos outros, e por isso começa cedo:** o Perfil da Empresa no Google só libera o acesso para
quem tem um perfil verificado há **60 dias ou mais**; Instagram e Google pedem revisão do app; o iFood pede homologação.

**Cinco coisas que mudam a conta do plano de R$ 97 e R$ 197:**

| O que descobri | O que isso muda |
|---|---|
| A Meta cobra por mensagem desde 01/10/2026, com 1.000 respostas grátis por número por mês. | Continua valendo: cada empresa paga a Meta direto. A Luvela mostra a estimativa, não embute no preço. |
| Um intermediário de WhatsApp custa mais que o plano: 360dialog cobra €49 por número por mês; a Twilio, US$ 0,005 por mensagem que entra ou sai. | Ficamos na API oficial da Meta, direto. Sem intermediário. |
| A página de preços do Asaas mostra hoje **R$ 1,59** por Pix ou boleto pago (R$ 0,79 nos 3 primeiros meses). Outras páginas do próprio Asaas ainda dizem R$ 1,99. | Para quem cobra valores pequenos (um corte de R$ 40), R$ 1,59 por cobrança pesa. O "Pix do seu banco", que é grátis, vira a opção padrão; o Asaas entra quando o dono quer baixa automática, boleto ou recorrência. |
| O **Pix Automático** do Asaas exige CNPJ ativo há 6 meses. | A assinatura da própria Luvela não pode usar Pix Automático nos primeiros 6 meses da empresa. Começa com Pix mensal e cartão. |
| Ler o extrato do banco sozinha (Open Finance) custa a partir de **R$ 2.500 por mês** na Pluggy. | Não vale agora: são 26 assinaturas Pro só para pagar a ferramenta. O dono sobe o extrato em arquivo, de graça. |

**Um alerta de honestidade:** o site novo diz, sem "em breve", que o Pro tem "atendimento no WhatsApp" e "agenda e
cobranças no Pix", e que o Studio deixa "seu perfil no Google e no Instagram em dia". Hoje o código não faz nenhuma
dessas ligações. Agenda e Pix ficam prontos em semanas. WhatsApp depende do CNPJ e da Meta. Google e Instagram dependem
de aprovações de um a três meses. A ordem deste plano foi montada para essas frases virarem verdade o mais cedo
possível, mas até lá o site precisa combinar com o que o app faz (decisão sua, no fim deste documento).

**O que só você pode fazer, na ordem que mais destrava** (a lista completa está na Parte 6):

1. Terminar o CNPJ (Integrador, taxa e Registro Digital). Destrava tudo o que é "de verdade".
2. Hoje, sem CNPJ: criar a conta de desenvolvedor na Meta e o app com WhatsApp (número de teste).
3. Hoje, sem CNPJ: criar a conta de testes do Asaas.
4. No dia do CNPJ: marca no INPI, conta PJ, verificação da empresa na Meta, e criar e verificar o Perfil da Empresa da
   Luvela no Google (começa a contar os 60 dias).
5. Advogado de LGPD: termos, privacidade, contrato de dados e a régua de cobrança.

---

## Parte 2 · Todos os serviços, lado a lado

Legenda da recomendação: **agora** (não depende de ninguém) · **em teste** (só contas de teste) · **com o CNPJ** ·
**depois** (aprovação longa ou custo que pede escala) · **não vale**.

| Serviço | O que a Luvela faz pelo dono | Dificuldade | Custo | Depende de | Recomendação |
|---|---|---|---|---|---|
| **Agenda própria** | Marca, remarca e cancela horários pela conversa; mostra o dia; prepara o lembrete do cliente | Média | Zero | Nada | **Agora** |
| **Pix do seu banco** (BR Code estático) | Gera o copia e cola e o QR com o valor; lista quem deve; dá baixa com o "Recebi" do dono | Baixa | Zero, para a Luvela e para o dono | Só a chave Pix do dono | **Agora** |
| **Importar contatos** (planilha, arquivo .vcf) | Monta a lista de clientes sem digitar um por um | Baixa | Zero | Nada | **Agora** |
| **Rotinas** (motor próprio) | Roda o que foi combinado: resumo do dia, lembrete de horário, régua de cobrança | Média | Zero | Nada para o ensaio; WhatsApp para enviar sozinha | **Agora** (ensaio) |
| **Extrato por arquivo** (OFX, CSV) | Confere quem pagou o Pix sem o dono olhar linha por linha | Baixa | Zero | Nada | **Agora**, depois do Pix |
| **Rascunho de nota de serviço** | Prepara os dados da NFS-e e leva o dono ao Emissor Nacional para emitir | Baixa | Zero | Nada | **Agora**, opcional |
| **WhatsApp Business** (API da Meta, direto) | Atende clientes, confirma horário, envia cobrança, passa para humano | Alta | A empresa paga a Meta: 1.000 respostas grátis por número por mês; depois R$ 0,035; marketing R$ 0,3217 | Teste: conta de desenvolvedor. Real: CNPJ, verificação, revisão do app | **Em teste** já; **com o CNPJ** de verdade |
| **Asaas** (Pix, boleto, cartão) | Cria a cobrança, recebe o aviso de pagamento, dá baixa sozinha | Média | O dono paga R$ 1,59 por cobrança paga (R$ 0,79 nos 3 primeiros meses) | Teste: conta sandbox. Real: conta PJ do dono | **Em teste** já; **com o CNPJ** |
| **E-mail da Luvela** (envio e um endereço por empresa para receber notas) | Manda o pacote do mês ao contador; recebe notas encaminhadas | Média | Cerca de US$ 16,50 por mês (Postmark Pro, que inclui receber e-mail) | Domínio e e-mail da empresa | **Com o CNPJ** |
| **Google Agenda** | Espelha a agenda da Luvela no calendário do dono e enxerga quando ele está ocupado | Média | Zero | Projeto no Google Cloud, verificação do app (até 10 dias) | **Em teste** nas nossas contas; **depois** para todos |
| **Perfil da Empresa no Google** | Lê e atualiza horários, responde avaliações, publica novidades, mostra ligações e rotas | Média | Zero | Pedido de acesso; um perfil verificado há 60+ dias; site | **Depois** (comece o relógio cedo) |
| **Instagram** | Publica os carrosséis do Studio | Média | Zero | Conta profissional do dono; revisão do app e empresa verificada na Meta | **Depois** |
| **Mercado Pago, Efí, Pagar.me** | O mesmo do Asaas, para quem já recebe por lá | Média cada | Mercado Pago: Pix 0,99%. Efí: Pix 1,19%, boleto R$ 3,45. Pagar.me: Pix 0,99% | Conta de desenvolvedor; demanda medida | **Depois**, pela demanda |
| **Emitir NFS-e por provedor** (Focus NFe) | Emite a nota quando o cliente paga | Média | R$ 572 por mês para CNPJs ilimitados (4.000 documentos) | Certificado A1 de cada empresa, guardado no provedor | **Depois** (com 15 a 20 clientes pedindo) |
| **iFood** | Traz pedidos e avaliações para o Cérebro; responde avaliação com o ok do dono | Alta | Zero de taxa; custo de servidor (consulta a cada 30 s) | CNPJ com atividade de tecnologia; homologação | **Depois** |
| **Extrato automático** (Pluggy, Belvo) | Baixa automática de qualquer Pix, sem arquivo | Média | Pluggy: a partir de R$ 2.500 por mês, até 500 contas ligadas | Contrato; escala | **Depois**, só com uns 150 clientes pagantes ou como extra pago |
| **Gmail do dono** (ler a caixa) | Leria notas e pedidos direto do e-mail | Alta | Avaliação de segurança paga todo ano | Escopo restrito do Google | **Não vale**: o endereço de encaminhamento resolve |
| **Apps de agenda** (Trinks, Booksy, Doctoralia) | Sincronizaria horários | Incerta | — | Nenhum tem API pública aberta | **Não vale agora**: agenda própria + importar |
| **Intermediário de WhatsApp** (Twilio, 360dialog, Gupshup, Bird) | O mesmo da Meta, com alguém no meio | Média | Mais caro que o plano (ver 3.1) | Contrato | **Não vale** |
| **Bibliotecas não oficiais de WhatsApp** | — | — | Risco de banir o número do cliente | — | **Nunca** |

---

## Parte 3 · Serviço por serviço: o que conferi hoje

Todas as conferências são de **12/11/2026**. Câmbio usado nas contas: US$ 1 = R$ 5,49 (o mesmo do plano).

### 3.1 WhatsApp Business

**O que conferi (páginas da Meta):**

- **Preço por mensagem.** A Meta cobra por mensagem entregue desde 01/07/2025. As mensagens de serviço (resposta
  livre dentro da janela) voltaram a ser cobradas em **01/10/2026**; cada número tem **1.000 grátis por mês**, que não
  acumulam; sem forma de pagamento cadastrada, a Meta para de entregar depois das 1.000. Utilidade dentro da janela
  também passou a ser cobrada em 01/10/2026. Fonte: https://developers.facebook.com/docs/whatsapp/pricing
- **Em reais.** A Meta fatura em BRL desde 01/07/2026 para quem é do Brasil, pela Facebook Brasil; contas antigas migram
  até 30/06/2027. Mesma fonte.
- **Valores do Brasil.** R$ 0,0350 (serviço, utilidade, autenticação) e R$ 0,3217 (marketing) vêm da nossa pesquisa de
  08/11 e de sites de terceiros. A página da Meta cita "0,68 centavo de dólar" para utilidade no Brasil, o que bate
  com US$ 0,0068. **[não confirmado hoje]** o arquivo oficial da tabela em reais: a página lista o arquivo, mas não
  consegui abri-lo.
- **Atenção:** a página comercial em português (https://whatsappbusiness.com/pt-br/products/platform-pricing/) ainda
  diz que mensagens de serviço não são cobradas e que a janela de anúncio dura 72 horas. A documentação técnica diz o
  contrário (cobradas desde outubro; até 7 dias). Vale a técnica.
- **Janela de 24 horas, modelos, opt-in.** Política atualizada em **23/09/2026**
  (https://whatsappbusiness.com/pt-br/policy/): só pode contatar quem deu o número e autorizou; todo pedido para parar
  deve ser respeitado; fora da janela, só modelo aprovado; a automação precisa de um caminho para humano; nunca pedir
  número completo de cartão, conta ou documento.
- **Limite de envio.** Conta nova começa em **250** pessoas diferentes por 24 horas, fora da janela, por portfólio.
  Sobe para 2.000 ao verificar a empresa. Fonte: https://developers.facebook.com/docs/whatsapp/messaging-limits
- **Números por empresa.** Portfólio novo: até 2 números; depois de verificado, 20.
  Fonte: https://developers.facebook.com/docs/whatsapp/phone-numbers
- **Virar Tech Provider.** Passos: verificar a empresa, depois a revisão do app com **2 vídeos** (um enviando mensagem,
  outro criando um modelo) e acesso avançado a `whatsapp_business_messaging` e `whatsapp_business_management`.
  Fonte: https://developers.facebook.com/docs/whatsapp/solution-providers/get-started-for-tech-providers
- **Cada cliente conecta o próprio número (Embedded Signup).** As versões 2 e 3 foram desligadas em 15/10/2026; usar a
  **v4**. Limite: **10 clientes novos por semana**, que sobe para **200** depois de verificação, revisão do app e
  verificação de acesso. Funciona com número que já está no app WhatsApp Business (coexistência). Quem não é parceiro
  com linha de crédito: o cliente cadastra a própria forma de pagamento.
  Fonte: https://developers.facebook.com/docs/whatsapp/embedded-signup
- **Número de teste.** A Meta cria um número de teste junto com o app, com o modelo `hello_world`; o token temporário
  vence rápido (usar token de usuário do sistema). **[não confirmado hoje]** o limite de 5 destinatários: aparece no
  painel do app, não nas páginas públicas que abri. Fonte: https://developers.facebook.com/docs/whatsapp/cloud-api/get-started
- **Bibliotecas não oficiais.** Os Termos do WhatsApp proíbem acesso "por meios automatizados" não autorizados e
  "bulk messaging, auto-messaging"; a consequência é suspender ou desativar a conta.
  Fonte: https://www.whatsapp.com/legal/terms-of-service. Para a Luvela, o número banido seria o do cliente. Fora.

**Meta direto ou intermediário? A conta, para um Pro no uso típico** (200 atendimentos, umas 1.200 respostas enviadas e
1.200 recebidas no mês; estimativa minha):

| Caminho | Custo além da Meta | Para o plano de R$ 97 |
|---|---|---|
| **Meta direto** | Zero | A empresa paga uns R$ 7 à Meta (200 respostas acima das 1.000 grátis) |
| Twilio | US$ 0,005 por mensagem, entrando ou saindo (página de set/2026) | Uns R$ 66 por mês a mais |
| Bird | US$ 0,005 por mensagem enviada | Uns R$ 33 por mês a mais |
| Gupshup | US$ 0,001 por mensagem | Uns R$ 13 por mês a mais |
| 360dialog | Sem acréscimo por mensagem, mas €49 por número por mês; plano de parceiro €250 por mês + €49 por canal | Mais que o próprio plano |

Fontes: https://www.twilio.com/en-us/whatsapp/pricing · https://bird.com/pricing/whatsapp/br ·
https://www.gupshup.ai/channels/self-serve/whatsapp/pricing · https://360dialog.com/pricing

**Decisão mantida:** API da Meta direto, a Luvela como Tech Provider, cada empresa com o próprio número e pagando a Meta.

**Os trabalhos da Luvela:** responder clientes com o que está no Cérebro (dizendo que é uma IA), confirmar e lembrar
horários, enviar cobrança, avisar o dono do que precisa dele, passar para humano.
**O que o dono autoriza:** conectar o número pelo popup da Meta; o nível de cada trabalho (Sugerir, Agir com
aprovação, Agir sozinha); os modelos de mensagem.
**Riscos:** modelo de utilidade com tom de promoção vira marketing (9 vezes mais caro); a coexistência cai se o
celular ficar uns 14 dias sem abrir o app; regra da Meta proíbe usar conversas do WhatsApp para melhorar IA entre
empresas (a Rede Luvela nunca usa); LGPD (a empresa é a controladora dos dados dos clientes dela; a Luvela, operadora).
**Dinheiro:** é o motivo de pagar o Pro. O custo de IA de cada atendimento entra no balde de atendimentos (ver 4.8); a
Meta é paga pelo dono.

### 3.2 Pagamentos e Pix

**Pix do seu banco (sem provedor).** O Banco Central define o **BR Code**: um texto padronizado que qualquer banco lê.
No formato estático ele leva a chave Pix, o nome e a cidade de quem recebe, o valor (opcional), um identificador curto e
um código de conferência. É gerado por conta, sem API e sem contrato: basta a chave. O limite é não haver aviso
automático de pagamento, então o dono confirma ("Recebi") ou sobe o extrato. O manual do Banco Central
(https://www.bcb.gov.br/content/estabilidadefinanceira/pix/Regulamento_Pix/II_ManualdePadroesparaIniciacaodoPix.pdf)
tem versão de 29/10/2026 nos dados do arquivo; **[não confirmado hoje]** o texto, porque o PDF não abriu como texto
aqui. Antes de programar, reler a seção do QR estático e os tamanhos máximos de cada campo.

**Provedores (o que conferi):**

| Provedor | Pix | Boleto | Cartão de crédito | Conta | Observações |
|---|---|---|---|---|---|
| **Asaas** | R$ 1,59 por cobrança paga (R$ 0,79 nos 3 primeiros meses) | Igual ao Pix | R$ 0,49 + 2,99% à vista (resultado de busca no site do Asaas) | Pessoa física e jurídica; análise em até 2 dias úteis | Sem mensalidade. Pix Automático: mesma tarifa do Pix, mas exige **CNPJ ativo há 6 meses** |
| **Mercado Pago** | 0,99% (link e checkout, na hora) | R$ 3,49 | Cerca de 4,98% na hora | Física e jurídica | Conecta por botão (OAuth). A página oficial de taxas não abriu (erro 403); os números vêm do blog do próprio Mercado Pago |
| **Efí** | 1,19% | R$ 3,45 por boleto pago | 3,49% à vista | Conta com CNPJ, sem CNPJ e pessoa física | Pix Automático: R$ 3,50 por Pix liquidado |
| **Pagar.me** (Stone) | 0,99% | não informado | 4,19% à vista | Exige CNPJ ou MEI ativo | Números de uma página de campanha (Black Friday); podem ser promocionais |

Fontes: https://www.asaas.com/precos-e-taxas · https://docs.asaas.com/docs/faq-2 ·
https://www.mercadopago.com.br/blog/quanto-custa-receber-pagamentos-via-pix-e-codigo-qr ·
https://sejaefi.com.br/tarifas · https://www.pagar.me/precos

**Divergência no Asaas:** a página de preços mostra R$ 1,59 e R$ 0,79; o blog e a página de Pix do próprio Asaas
ainda citam R$ 1,99 e R$ 0,99 (o número que o nosso plano usava). Vale o que aparecer em "Taxas" dentro da conta.

**Tarifa fixa ou porcentagem?** Com R$ 1,59 fixo contra 0,99%, o ponto de virada é **R$ 160**. Abaixo disso (um corte,
uma marmita, uma manicure), a porcentagem do Mercado Pago sai mais barata; acima (mensalidade, pacote, serviço), o
Asaas ganha. E o Pix do seu banco é grátis nos dois casos. Por isso a ordem: Pix do seu banco para todos, Asaas para
quem precisa de baixa automática, boleto ou recorrência, Mercado Pago em seguida.

**Sandbox do Asaas** (https://docs.asaas.com/docs/sandbox): conta separada em `sandbox.asaas.com`, API em
`https://api-sandbox.asaas.com/v3`, com clientes, cobranças, webhooks, cartões fictícios e "confirmação manual de
cobranças". A página avisa para não usar dados reais de terceiros. **[não confirmado]** se o cadastro de testes aceita
só CPF: a página diz "siga o fluxo normal de cadastro".

**Webhooks do Asaas** (https://docs.asaas.com/docs/sobre-os-webhooks): entrega "pelo menos uma vez" (o mesmo evento
pode chegar duas vezes; usar o `id` do evento); um token nosso volta no cabeçalho `asaas-access-token`; a fila pausa
depois de **15 falhas seguidas**; eventos parados há mais de **14 dias** são apagados; até **10 webhooks** por conta.

**Os trabalhos:** cobrar no dia de cada cliente, lembrar antes e depois do vencimento, dar baixa, mostrar quem está
atrasado, preparar o acordo. **O dono autoriza:** a chave Pix (sempre por cartão) ou a chave de API do Asaas; cada
cobrança (sempre com ok); a régua.
**Riscos:** cobrar quem já pagou dá direito à devolução em dobro (CDC, art. 42), então toda mensagem de cobrança
confere na hora do envio se ainda está em aberto; a chave de API do Asaas "pode tudo" (não tem escopo), então fica
cifrada no cofre e a Luvela nunca saca nem transfere; chave Pix errada manda dinheiro para outra pessoa, então o
cartão de cadastro mostra o nome que o código vai exibir e pede um Pix de teste de R$ 0,01.
**Dinheiro:** a Luvela não fica com nada do que passa (nunca toca no dinheiro). É o segundo motivo de pagar o Pro.
Para cobrar a própria assinatura: Pix no Asaas custa R$ 1,59 (1,6% do Pro); cartão recorrente, R$ 3,39 (3,5%).

### 3.3 Agenda e Google Agenda

**Agenda própria primeiro.** O código já tem a base: `events` (com `appointment`, `awaiting_confirmation`,
`confirmed`, `reschedule_requested`, `cancelled`, `missed`), `contacts`, e a cadeia de lembretes Event → regra → tarefa
(`reminder_rules`, `reminder_jobs`), com testes, que o agendador ainda não dispara. Falta a tela, as ações e ligar a
cadeia ao motor de rotinas.

**Google Agenda depois, com os escopos mais estreitos:** `calendar.app.created` (uma agenda "Luvela" criada por nós) e
`calendar.freebusy` (ver quando o dono está ocupado, sem ler os compromissos). A lista de escopos está em
https://developers.google.com/workspace/calendar/api/auth. **[não confirmado hoje]** a classificação de cada escopo
(sensível ou não): a página não mostra; o console do Google Cloud mostra ao adicionar. A verificação de escopo sensível
leva "até 10 dias" e pede página inicial pública, política de privacidade no mesmo domínio, domínio verificado no
Search Console e um vídeo do fluxo
(https://developers.google.com/identity/protocols/oauth2/production-readiness/sensitive-scope-verification). Antes da
verificação, o app funciona em modo de teste com contas cadastradas por nós. **[não confirmado hoje]** os limites
exatos desse modo (100 contas, acesso que vence em 7 dias): vêm do que eu já sabia, não das páginas de hoje.

**Os trabalhos:** marcar, remarcar, cancelar, confirmar presença, lembrar o cliente, avisar o dono de buracos e
faltas. **Riscos:** horário marcado em dobro (a agenda da Luvela é a fonte da verdade; o Google é espelho); dados de
saúde em clínicas (ficam para o "modo saúde"). **Dinheiro:** custo zero; uma falta evitada num salão (R$ 60) paga uns
1.700 lembretes de R$ 0,035.

### 3.4 Perfil da Empresa no Google

**Acesso** (https://developers.google.com/my-business/content/prereqs): pedido pelo formulário "Application for Basic
API Access", feito por um e-mail que seja dono ou gerente de um perfil **verificado e ativo há 60 dias ou mais**, com
um site que represente a empresa. Antes da aprovação a cota é 0; aprovada, 300 consultas por minuto, divididas entre
todos os clientes da Luvela. A página não diz quanto tempo a análise leva.

**O que dá para fazer** (escopo único `business.manage`):
- **Avaliações:** listar, ler, responder e apagar a resposta
  (https://developers.google.com/my-business/content/review-data).
- **Novidades (posts):** criar, editar e apagar posts de evento, oferta e chamada para ação; post de produto não é
  aceito pela API (https://developers.google.com/my-business/content/posts-data).
- **Dados do perfil:** atualizar por `locations.patch` com a lista de campos
  (https://developers.google.com/my-business/reference/businessinformation/rest/v1/locations/patch). **[não
  confirmado hoje]** os nomes exatos dos campos de horário; estão na página do recurso `Location`.

**Os trabalhos:** manter horários e feriados certos, responder avaliações (sempre com ok; 4 e 5 estrelas sozinha se o
dono ligar), publicar novidades, contar ligações e pedidos de rota. **Risco:** resposta ruim a uma avaliação é pública.
**Dinheiro:** custo zero; junto do Instagram, é o que justifica o Studio de R$ 197.

**O relógio de 60 dias é do nosso lado:** quem pede o acesso precisa gerenciar um perfil verificado. A Luvela precisa
do próprio Perfil da Empresa (ou você pede com o e-mail que já gerencia o perfil da sua loja; **[a confirmar]** se o
Google aceita um perfil de outro negócio seu para um projeto da Luvela).

### 3.5 Instagram

**Conferido** (https://developers.facebook.com/docs/instagram-platform/content-publishing e
https://developers.facebook.com/docs/instagram-platform/app-review): conta profissional; com o login do Instagram, as
permissões são `instagram_business_basic` e `instagram_business_content_publish`; só imagem **JPEG**, em endereço
público na hora da publicação; carrossel de até **20** itens; limite de **100** posts por 24 horas (um trecho da mesma
página diz 50; conferir pela própria API). App que atende várias empresas precisa de **revisão do app** com vídeo de
cada permissão; acesso avançado exige empresa verificada desde 01/02/2023
(https://developers.facebook.com/docs/development/release/business-verification). Para contas nossas, o acesso padrão
basta, sem revisão.

**Os trabalhos:** publicar o carrossel aprovado, agendar, mais tarde responder comentários e mensagens. **O dono
autoriza:** o login do Instagram e cada publicação (cartão). **Riscos:** publicação errada é pública; imagens precisam
ficar num endereço público por alguns minutos (endereço difícil de adivinhar, vida curta). **Dinheiro:** custo zero;
argumento do Studio.

### 3.6 Site

Já existe: a Luvela lê o site, o cardápio ou o catálogo pelo link e monta o Cérebro. O que vem de fora é dado, nunca
ordem (`untrusted.py`). Nada a acrescentar aqui além de usar a mesma regra em toda integração nova.

### 3.7 E-mail

**Ler o Gmail do dono não vale.** `gmail.readonly`, `gmail.modify`, `gmail.metadata` e `gmail.compose` são escopos
**restritos**; só `gmail.send` é sensível (https://developers.google.com/workspace/gmail/api/auth/scopes). Escopo
restrito com dados passando por servidor exige avaliação de segurança por empresa credenciada, refeita **a cada 12
meses**, e "pode levar várias semanas"
(https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification).
**[não confirmado]** o preço dessa avaliação (a página não diz).

**O caminho:** um endereço de e-mail da Luvela por empresa (algo como `notas-<código>@…luvela.com.br`). O dono
encaminha as notas, ou pede ao fornecedor para mandar direto para lá. Um serviço de e-mail recebe e entrega ao nosso
servidor. Exemplo conferido: Postmark, plano Pro, **US$ 16,50 por mês** para 10 mil e-mails, com recebimento incluído
(https://postmarkapp.com/pricing). O mesmo serviço envia o pacote do mês ao contador e os avisos da conta.

**Riscos:** o endereço recebe qualquer coisa, inclusive golpe: todo e-mail é dado em quarentena, anexos só dos tipos
esperados (PDF, XML, imagem), e nada vira ação sem cartão. **Dinheiro:** custo fixo pequeno nosso (uma assinatura Pro
paga).

### 3.8 Notas fiscais

**Ler:** já existe (XML por código; foto e PDF com IA e conferência).

**Emitir NFS-e:** desde **01/11/2026**, microempresas e empresas de pequeno porte do Simples emitem a nota de serviço
pelo **Emissor Nacional**, "pela aplicação web" ou "por integração via API" (Resolução CGSN 191/2026;
https://www.gov.br/receitafederal/pt-br/assuntos/noticias/2026/agosto/simples-nacional-nfs-e-nacional-sera-obrigatoria-para-me-e-epp-a-partir-de-1o-de-novembro-de-2026).
Isso ajuda muito: um sistema nacional no lugar de milhares de prefeituras. **[não confirmado hoje]** os requisitos da
API para o contribuinte (certificado, credenciamento): o portal https://www.gov.br/nfse/pt-br lista a documentação,
mas não li os detalhes.

**Três degraus:**
1. **Rascunho, agora, sem custo:** a Luvela junta tomador, valor, descrição e código do serviço, e leva o dono ao
   Emissor Nacional para ele emitir. Ela não emite e não diz que emitiu.
2. **Pelo Asaas**, para quem já cobra por lá. **[não confirmado hoje]** a tarifa (o plano falava em R$ 0,49).
3. **Por provedor fiscal**, quando houver volume. Focus NFe (https://focusnfe.com.br/precos/): Solo R$ 94,90 (1 CNPJ,
   100 documentos), Start R$ 119,90 (3 CNPJs), **Growth R$ 572** (CNPJs ilimitados, 4.000 documentos, R$ 0,125 por
   documento extra); emite NFS-e, NF-e e NFC-e e recebe NF-e e NFS-e Nacional. O certificado A1 de cada empresa fica no
   provedor, nunca conosco.

**Riscos:** nota emitida errada tem consequência fiscal, então é sempre cartão, com todos os campos à vista.
**Dinheiro:** R$ 572 por mês são 6 assinaturas Pro; só com 15 a 20 clientes pedindo, ou como pacote extra.

### 3.9 Extrato bancário (Open Finance)

Pluggy (https://www.pluggy.ai/pricing): dados "a partir de R$ 2.500/mês, com até 500 conexões ativas"; pagamentos "a
partir de R$ 500/mês"; teste grátis de 15 dias. Belvo: a página de preços não abriu (erro 404); um relato de fórum
fala em R$ 6 mil por mês **[não confirmado]**.

**Agora:** o dono baixa o extrato do banco (OFX ou CSV) e sobe pelo "+". A Luvela casa cada Pix recebido com a
cobrança em aberto e propõe a baixa. **Depois:** com uns 150 clientes pagantes o piso da Pluggy cai para perto de
R$ 5 por conta ligada (R$ 2.500 ÷ 500) e vira um extra pago. **Risco:** extrato tem dado de terceiros; guardar só o
necessário (valor, data, nome do pagador) e apagar o arquivo depois de ler.

### 3.10 iFood e apps de agenda

**iFood** (portal https://developer.ifood.com.br; conferi por resultados de busca do próprio portal, porque a página
de homologação devolveu erro 403): só conta com **CNPJ** e atividade (CNAE) de tecnologia; homologação pelo assistente
do portal para Pedidos e Eventos, e por chamado para Avaliações e Catálogo; consulta de eventos a cada 30 segundos,
filtrando até 100 lojas por pedido. As atividades da LUVELA TECNOLOGIA (6203-1/00, 6311-9/00, 6209-1/00) são de
tecnologia. **Os trabalhos:** trazer pedidos e avaliações para os números e avisos; responder avaliação com ok.
**Risco:** o iFood é dono de concorrentes diretos em restaurantes. **Quando:** depois, se os pilotos de restaurante
pedirem.

**Apps de agenda de beleza e saúde:** Trinks não tem documentação pública oficial (só conectores da comunidade); a API
da Booksy é "alpha", só para parceiros; Doctoralia não publica API. Fontes: resultados de busca de 12/11/2026, sem
página oficial. **Decisão:** nenhum conector agora. A agenda própria resolve, com importação de planilha para quem
vem de outro sistema, e o botão "Não achei meu sistema" mede a demanda.

### 3.11 Contatos

**Agora:** planilha (CSV), o arquivo de contatos do celular (.vcf) ou colar uma lista. A Luvela mostra o que entendeu
(nome, telefone, quantos repetidos) e o dono confirma. **Depois:** os contatos que a coexistência do WhatsApp
sincroniza e, se pedirem, o Google Contatos (https://developers.google.com/people/contacts-api-migration;
classificação do escopo **[não confirmado]**).

**O cuidado que importa (LGPD e regra do WhatsApp):** contato importado não é autorização para receber mensagem. Cada
contato nasce com o consentimento "não registrado". A Luvela só propõe mensagem para quem já escreveu para a empresa
ou para quem o dono marcou como autorizado, e guarda de onde veio a autorização (`consent_logs` já existe).

---

## Parte 4 · A arquitetura no nosso código

### 4.1 O que já existe e será reaproveitado

| Peça | Onde | Situação |
|---|---|---|
| Catálogo de conexões com "a ligação existe?" (`live`) | `app/services/business/catalog.py` | 6 conexões, nenhuma `live`; conectar só guarda a permissão |
| Tabela de conexões e permissões | `connections` (`app/models/business_brain.py`) | Lista fixa de 6 nomes numa regra do banco |
| Níveis de aprovação N0 a N3 e o que nunca se faz | `app/services/business/actions.py`, `mira_actions` | 10 tipos de ação, executor com chave de idempotência, recibo e Desfazer |
| Rotinas | `agent_automations` | Texto livre (título, horário, canal); **nada executa** |
| Agendador | `app/services/scheduler_service.py` (APScheduler dentro da API) | Vigia a cada 30 min, Sono, lotes; lembretes do motor antigo a cada 60 s |
| Cliente do WhatsApp | `app/services/whatsapp_service.py` | Um número só (token global); modo simulado por padrão; trava dupla para envio real; versão v26.0 |
| Webhook do WhatsApp com assinatura | `app/api/webhook.py`, `app/core/config.py` | HMAC conferido; obrigatório em produção; não sabe de qual empresa é a mensagem |
| Fila de saída com novas tentativas | `outbound_messages`, `outbound_message_service.py` | Presa aos lembretes e usuários do produto antigo |
| Consentimento e "parar" | `consent_logs`, `opt_out_logs`, guardas | Prontos, por empresa e contato |
| Agenda | `events`, `contacts`, `reminder_rules`, `reminder_jobs` | Cadeia com testes, sem disparo |
| Lua do mês | `app/services/business/spend.py`, `plans.py`, `quota.py` | Mede o gasto de IA por categoria; a categoria `customer` (o balde do WhatsApp) existe e não enche a lua; trilho `customer_replies` 400/800 escondido |
| Texto de fora é dado | `app/services/business/untrusted.py` | Em uso para site e notas |

### 4.2 Um contrato só para todo conector

Um pacote novo, `app/services/integrations/`, e toda ligação obedece ao mesmo contrato. Assim, entrar um serviço novo
não muda o resto do app.

```python
class Connector(Protocol):
    id: str                                   # "agenda", "pix_bank", "whatsapp", "asaas", ...
    def capabilities(self) -> list[Capability]        # cada uma: nome, ler ou escrever, nível mínimo, risco
    def connect(self, ctx, payload) -> ConnectionState    # nenhum, chave de API, OAuth ou Embedded Signup
    def health(self, ctx) -> Health                       # ok, precisa reconectar, erro (vira aviso no vigia)
    def handle_event(self, ctx, event) -> list[Change]    # o que chegou por webhook vira mudança no nosso domínio
    def execute(self, ctx, operation) -> Result           # só a fila de saída chama; sempre com chave de idempotência
    def estimate_cost(self, operation) -> Cost | None     # custo de fora (ex.: R$ da Meta), para mostrar ao dono
    def disconnect(self, ctx) -> None                     # revoga o acesso e apaga a credencial
```

Regras do contrato:

- **Ler roda direto; escrever vira operação na fila**, e só entra na fila depois da regra de aprovação (4.5).
- **Ferramentas estreitas**, uma por trabalho. Nada de "faça qualquer chamada".
- **A empresa vem da sessão ou do roteamento do webhook**, nunca do modelo nem do corpo do pedido.
- **Nenhum segredo vai para o modelo**, para o log, para a tela nem para a exportação de dados.
- O catálogo passa a nascer daqui (`integrations/catalog.py`); `business/catalog.py` reexporta para não quebrar nada.
  Cada conector diz: tipo de autenticação, o que alimenta no Cérebro, plano mínimo, situação (`live`, `test`, `soon`,
  `request`) e os passos de ajuda que a Luvela usa para explicar como conectar.
- A regra fixa de 6 nomes em `connections` sai do banco e passa para o código (validação pelo catálogo). `connections`
  ganha: `mode`, `status` (ligada, precisa reconectar, erro), `account_label` (ex.: "WhatsApp +55 31 9…"),
  `external_account_id`, `last_sync_at`, `last_error`.

### 4.3 Três modos por conexão: ensaio, teste e de verdade

| Modo | O que sai da Luvela | Como aparece |
|---|---|---|
| **Ensaio** (`rehearsal`) | Nada. A operação é montada inteira e fica na fila como "eu faria isto" | Etiqueta pequena "ENSAIO" no cartão e no recibo: "Ensaio: eu teria enviado para a Juliana às 9h" |
| **Teste** (`test`) | Só para destinos de teste: os celulares cadastrados no número de teste da Meta, o sandbox do Asaas | Etiqueta "TESTE"; o recibo diz "Enviado em modo de teste para o seu número" |
| **De verdade** (`live`) | Para clientes reais | Sem etiqueta |

- Em ensaio e em teste existe uma **lista de destinos permitidos** por empresa. A fila recusa qualquer outro destino,
  no servidor. É a garantia de que um teste nunca chega a um cliente.
- Passar para "de verdade" é uma ação do dono, com cartão, e só fica disponível quando o que a Parte 5 lista como
  "precisa ser verdade" está cumprido (conferido por código, como o `show_requirements` de hoje).
- A Luvela nunca diz "enviei", "cobrei" ou "respondi" em ensaio. O recibo é gerado pelo código, a partir do resultado
  real da fila, nunca pelo modelo.
- As travas que já existem continuam: `WHATSAPP_MOCK_MODE` ligado por padrão, `WHATSAPP_REAL_SEND_ENABLED` desligado, e
  o cliente recusa envio real com configuração insegura.

### 4.4 O que entra (webhooks) e o que sai (fila)

**Entrada.** Um endereço por provedor, `/webhooks/{provedor}`:
1. confere a assinatura (Meta: HMAC no cabeçalho `X-Hub-Signature-256`, que `webhook.py` já faz; Asaas: o nosso token
   no cabeçalho `asaas-access-token`, comparado em tempo constante);
2. descobre a empresa pelo identificador de fora (o `phone_number_id` da Meta, a conta do Asaas), nunca pelo conteúdo;
3. grava em `integration_events` com chave única (provedor + id do evento) e responde 200 na hora;
4. um trabalhador pega o evento com trava e prazo (o padrão que `inbound_events` e os serviços de *claim* já usam),
   chama `handle_event` e marca como feito. Evento repetido ou fora de ordem não causa efeito em dobro.

O `/webhook` de hoje continua atendendo o WhatsApp até a fatia T1 e depois vira `/webhooks/whatsapp`.

**Saída.** Uma fila geral, `outbox_operations`, com o desenho da `outbound_messages` (que hoje só serve os lembretes
antigos): empresa, conector, operação, conteúdo, **chave de idempotência**, modo, situação (pendente, enviando,
enviado, falhou, cancelado), tentativas, próxima tentativa, a ação que originou (`mira_actions.id`) e o custo estimado.

- Novas tentativas com espera crescente; o que ficou "enviando" por tempo demais é recuperado (já existe).
- **Conferência na hora do envio** (o `send_time_revalidation` que o motor antigo já tem), com as perguntas do
  negócio: a cobrança ainda está em aberto? O horário ainda existe? O cliente pediu para parar? A janela de 24 horas
  está aberta ou precisa de modelo? Está dentro do horário permitido?
- O trabalhador roda dentro da API enquanto houver uma instância só (como hoje) e vai para um processo separado na
  produção (P1), com a mesma trava no banco.

### 4.5 Aprovação, consentimento e registro

**Níveis.** Os mesmos de hoje, com tipos novos em `ACTION_TYPES`:

| Ação nova | Nível padrão | Teto | Observação |
|---|---|---|---|
| `appointment_create` / `appointment_update` | N3 quando sai das palavras do dono; senão N2 | N3 | Recibo com Desfazer |
| `contact_import` | N2 | N2 | O cartão mostra a prévia e quantos entram |
| `pix_key_set` | N2 | N2 | Dado de pagamento é sempre cartão |
| `pix_charge_create` | N3 para gerar o código (não sai da empresa); enviar é `message_send` | N3 | Gerar o QR não envia nada |
| `charge_create` (Asaas) | N2 | **N2** | Dinheiro: nunca sozinha |
| `message_send` | N2 | N3 só dentro da janela de 24 h, com a conexão em "Agir sozinha" e conteúdo apoiado no Cérebro | Fora da janela, só modelo aprovado |
| `routine_enable` | N2 | N2 | Aprovar a rotina é o ok para aquele modelo de mensagem e aquele público, nada além |
| `review_reply`, `post_publish` | N2 | N3 só para avaliação de 4 e 5 estrelas, se o dono ligar | Público |
| `invoice_issue` | N2 | **N2** | Fiscal: nunca sozinha |

- `ACTION_ORIGINS` hoje aceita `chat`, `sleep`, `document`, `review`. Entram `routine` (uma rotina aprovada gerou) e
  `inbound` (uma mensagem de cliente ou um webhook gerou). Tudo que não vem da conversa com o dono nasce como cartão
  (N2), como já é regra; a exceção é a rotina que o dono aprovou e ligou em "Agir sozinha", dentro do limite por hora.
- A lista do que **nunca** se faz (`NEVER_TYPES`) não muda: mover ou sacar dinheiro, marketing sem opt-in, pedir senha.

**Consentimento.** `consent_logs` e `opt_out_logs` já guardam, por empresa e contato: canal, tipo, origem e data. A
fila consulta os dois antes de todo envio. "SAIR" ou "PARAR" desliga na hora. Contato importado nasce sem
consentimento.

**Registro.** Cada chamada a um serviço de fora grava uma linha em `integration_calls`: conector, operação, quem pediu
(Luvela, dono, sistema), resultado, duração, a ação de origem. Sem conteúdo de mensagem. O dono vê o resumo no
Histórico (`agent_activity`, que já existe).

**Segredos.** `integration_credentials`: chave de API ou token cifrado (cofre com troca de chave), com validade. A
tabela nunca aparece na exportação da conta. Desconectar apaga e revoga.

### 4.6 Como cada integração alimenta o Cérebro

- **Dados estruturados ficam nas suas tabelas** (clientes, horários, cobranças, pedidos). O Cérebro não vira banco de
  dados: a "foto" leva um resumo curto ("Agenda: 14 horários esta semana, 2 sem confirmação") e a Luvela consulta o
  resto por ferramentas estreitas.
- **O que um serviço de fora "conta" sobre a empresa** (o horário no Google, o endereço) entra como **proposta** de
  fato, com origem `connector:<id>` e o trecho que prova. O dono confirma. É a mesma regra do site e das notas.
- **Texto escrito por terceiros** (mensagem de cliente, avaliação, e-mail, descrição de cobrança) passa por
  `untrusted.py`: é dado entre marcadores, nunca instrução.
- **Quem deve, quanto e quando** nunca vai para as camadas públicas do Cérebro (regra que o catálogo já tem).
- **Conectar não grava "X conectado" no Cérebro.** Só o que foi lido de verdade (regra que o código já segue).

### 4.7 Rotinas que rodam

Hoje `agent_automations` guarda título, descrição, horário e canal em texto. Para rodar:

- Cada rotina ganha um **tipo** de uma lista fechada (`owner_digest`, `appointment_reminder`,
  `appointment_confirmation`, `billing_reminder`, `payables_digest`), **parâmetros** (ex.: "1 dia antes, às 9h"),
  **modo**, `last_run_at`, `next_run_at`. O texto livre continua, para o dono ler.
- Uma tabela `routine_runs` guarda cada rodada: quando, o que achou, quantas operações criou, o que foi pulado e por quê.
- O agendador ganha um trabalho, a cada minuto, que pega as rotinas vencidas com trava e cria as operações na fila.
  Para lembrete de horário, reaproveita a cadeia Event → regra → tarefa.
- **Rotinas só para o dono** (resumo do dia, contas da semana) viram avisos no app e já rodam de verdade.
- **Rotinas para clientes** rodam em ensaio até existir um canal: a tela Rotinas mostra "Próxima vez: amanhã, 9h ·
  3 lembretes" e, depois, "Ensaio de hoje: eu teria enviado 3 lembretes", com a lista. Hoje a tela diz, com razão, que
  nada roda; esse texto só muda quando o motor existir.

### 4.8 Como os custos entram na lua do mês

| Custo | Quem paga | Onde aparece |
|---|---|---|
| IA das conversas com o dono, áudios, notas, releitura do site | Luvela, dentro do plano | A lua (como hoje) |
| IA de cada atendimento a cliente no WhatsApp | Luvela, dentro do plano | O **balde de atendimentos**: a categoria `customer` de `spend.py`, que já existe e não enche a lua. Ganha o seu próprio valor incluído por plano e o seu próprio aviso de 80% e 100%. Quando enche, a Luvela continua respondendo no modo econômico e avisa o dono; nunca deixa um cliente sem resposta |
| IA das rotinas e da triagem do que entra | Luvela | `system` (não enche a lua), com teto diário por empresa |
| Mensagens da Meta | A empresa, direto à Meta | Fora da lua. Uma linha "Meta este mês: cerca de R$ X", calculada pelos avisos de preço que a própria Meta manda em cada mensagem |
| Tarifa do Asaas ou do Mercado Pago | A empresa, direto ao provedor | Fora da lua. No cartão da cobrança: "O Asaas cobra R$ 1,59 quando o cliente pagar" |
| E-mail, provedor fiscal, Open Finance | Luvela (custo fixo) | Relatório de custo interno; decide o preço de pacotes extras |

A regra para o dono continua simples: **uma lua para o que ele pede à Luvela, um medidor para os atendimentos, e o que
é de terceiros aparece em reais, com o nome de quem cobra.** A tela de Planos só promete número de atendimentos
quando o balde estiver medido em uso real (decisão de 12/11 que este plano mantém).

---

## Parte 5 · A ordem de construção, em fatias que vão ao ar uma por uma

Tamanhos: **P** (até 2 dias de uma equipe de agentes), **M** (3 a 5 dias), **G** (1 a 2 semanas). Os objetos de tela são
os do desenho novo: cartão de aprovação, recibo, aviso, balão, cartão Pix, nota impressa e página de agenda.

### Etapa A · O que não depende de ninguém

**A0 · Fundação das integrações (M).** *Depende de:* nada.
- *O dono vê:* a tela Conexões separada em "Ligadas" e "Para ligar", cada cartão com a situação verdadeira (ligada,
  teste, em breve).
- *Construímos:* o contrato do conector, o catálogo novo, os três modos, `integration_events`, `outbox_operations`,
  `integration_calls`, o cofre de credenciais, as origens `routine` e `inbound`, a lista de destinos permitidos.
- *Testamos:* conectores de mentira nos testes (um que sempre funciona, um que falha, um que repete eventos);
  repetição não duplica; destino fora da lista é recusado.
- *Antes de ir ao ar:* migração reversível; a exportação e a exclusão de conta cobrem as tabelas novas; nenhuma tela
  afirma algo que não existe.

**A1 · Agenda da Luvela (M).** *Depende de:* A0.
- *O dono vê:* "Marca a Juliana sábado às 10h, corte" vira uma linha na página de agenda, com recibo e Desfazer. A
  tela Agenda mostra o dia e a semana. Cada horário tem o lembrete pronto e o botão **"Enviar pelo meu WhatsApp"**, que
  abre o WhatsApp dele com o texto escrito (link `wa.me`, recurso oficial).
- *Construímos:* ações `appointment_create`, `appointment_update`, tela Agenda, conector `agenda`, fila de lembretes em
  ensaio, ligação com `events`, `contacts` e a cadeia de lembretes.
- *Testamos:* banco de teste e relógio falso (fuso de São Paulo, virada de mês, horário em dobro). O link `wa.me` só
  abre o app do dono; a Luvela não envia nada.
- *Antes de ir ao ar:* a Luvela diz "preparei o lembrete", nunca "enviei"; `scheduling` passa a `live` no catálogo, com
  teste.

**A2 · Pix do seu banco (P a M).** *Depende de:* A0.
- *O dono vê:* um cartão para cadastrar a chave Pix (mostra o nome e a cidade que vão aparecer para quem paga). Depois:
  "Cobra R$ 180 da Juliana" vira um cartão Pix com valor, QR e "Copiar código". Uma lista: A receber, Recebidas. O botão
  "Recebi" dá baixa, com recibo.
- *Construímos:* gerador do BR Code estático (com o código de conferência), `pix_key_set` (N2), `pix_charge_create`,
  tabela de cobranças simples, conector `pix_bank`.
- *Testamos:* exemplos do manual do Banco Central; leitura do código gerado por uma biblioteca independente; e você
  paga R$ 0,01 para a sua própria chave em dois bancos diferentes.
- *Antes de ir ao ar:* reler o manual do BR Code; a tela diz que a baixa é manual; a chave Pix fica fora das camadas
  públicas do Cérebro; texto de privacidade atualizado (guardamos a chave Pix).

**A3 · Contatos (P).** *Depende de:* nada.
- *O dono vê:* "+" → "Importar contatos" → prévia ("Achei 132 contatos, 9 repetidos") → cartão de confirmação.
- *Construímos:* leitura de CSV e .vcf, normalização de telefone, junção de repetidos, `contact_import` (N2),
  consentimento "não registrado" por padrão.
- *Testamos:* arquivos inventados (acentos, telefones sem DDD, 5 mil linhas, arquivo malicioso).
- *Antes de ir ao ar:* limite de tamanho; a tela explica que contato importado não é autorização de mensagem.

**A4 · Rotinas que rodam (M).** *Depende de:* A0 e A1.
- *O dono vê:* a tela Rotinas com "Próxima vez" e "Última vez"; o resumo do dia chega como aviso de verdade; rotinas
  para clientes mostram o ensaio do dia.
- *Construímos:* tipos de rotina, `routine_runs`, o trabalho do agendador com trava, `routine_enable` (N2).
- *Testamos:* relógio falso; rodar duas vezes não cria nada em dobro; rotina pausada não roda; plano Grátis não roda.
- *Antes de ir ao ar:* `routines_run` vira `live` só para o que de fato roda; o texto "por enquanto eu guardo" sai da
  tela junto com a entrega.

**A5 · Sem provedor: extrato por arquivo e rascunho de nota (P cada, opcionais).** *Depende de:* A2.
- *O dono vê:* sobe o extrato e recebe "3 Pix batem com cobranças em aberto. Dar baixa?"; e "Preparei a nota da
  Juliana" com os campos e o botão para o Emissor Nacional.
- *Testamos:* extratos inventados de três bancos; nenhum dado real.
- *Antes de ir ao ar:* o arquivo é apagado depois de lido; a Luvela não diz que emitiu a nota.

### Etapa B · O que pede só contas de teste

**T1 · WhatsApp com o número de teste da Meta (G).** *Depende de:* A0. *Do Luiz:* conta de desenvolvedor e app.
- *O dono (você) vê:* manda mensagem do seu celular para o número de teste; a conversa aparece na tela Conversas; a
  Luvela sugere a resposta; você aprova e ela chega no seu WhatsApp, com a etiqueta TESTE no app.
- *Construímos:* cliente do WhatsApp por empresa (token no cofre), webhook roteado pelo `phone_number_id`, conversas
  reais na tela, estado da janela de 24 h, aviso de IA no início de cada conversa, "SAIR", passar para humano, modelos
  de utilidade em pt_BR, o balde de atendimentos medindo.
- *Testamos:* webhooks gravados e reproduzidos nos testes; o número de teste só entrega para os celulares que você
  cadastrou; a lista de destinos permitidos barra o resto.
- *Antes de ir ao ar (para clientes):* é a fatia P2. Aqui nada vai ao ar para cliente.

**T2 · Asaas no sandbox (M).** *Depende de:* A0, A2. *Do Luiz:* conta de testes.
- *O dono vê:* cola a chave de teste numa tela guiada; cria uma cobrança; "paga" no painel do sandbox; a baixa aparece
  sozinha, com recibo.
- *Construímos:* camada `PaymentProvider` com dois adaptadores (Pix do seu banco e Asaas), `charge_create`, webhook com
  token, conciliação diária.
- *Testamos:* dinheiro de mentira; eventos repetidos e fora de ordem; fila pausada.
- *Antes de ir ao ar:* é a fatia P3.

**T3 · Ponta a ponta em teste (M).** *Depende de:* A4, T1, T2.
- *O dono vê:* o lembrete de horário chega no seu celular na hora combinada; a régua de cobrança (3 dias antes, no
  dia, 2 dias depois) roda e para sozinha quando o sandbox marca "pago".
- *Construímos:* a conferência na hora do envio com as perguntas do negócio; horários permitidos; a régua.
- *Testamos:* só o seu número e o sandbox; relógio acelerado.

**T4 · Google Agenda e Instagram nas nossas contas (M).** *Depende de:* A1 e do Criar. Pode esperar o CNPJ.
- *O dono vê:* a agenda da Luvela espelhada no seu Google; um carrossel publicado na conta de teste da Luvela.
- *Testamos:* modo de teste do Google com as nossas contas; acesso padrão da Meta na conta que é nossa.

### Etapa C · Produção, depois do CNPJ

**P1 · A casa pronta (G).** Servidor com PostgreSQL, trabalhador separado, cofre de segredos, HTTPS, cópias de
segurança, Termos e Política publicados com aceite, e-mail `privacidade@`. *Antes de ir ao ar:* advogado revisou;
teste de restauração da cópia feito.

**P2 · WhatsApp de verdade (G).** *Depende de:* P1, T3, empresa verificada na Meta, revisão do app aprovada.
- *O dono vê:* "Conectar WhatsApp" abre o popup da Meta; ele escolhe "usar o número que já tenho no app" e passa a ver
  as conversas com as sugestões da Luvela.
- *Antes de ir ao ar:* os 2 vídeos aprovados; respostas começam em "Sugerir" e "Agir com aprovação"; no máximo 10
  empresas novas por semana; cada piloto com autorização escrita; forma de pagamento do cliente cadastrada na Meta.
- *Como não atingimos quem não deve:* o primeiro número real é o da própria Luvela; cada piloto começa em ensaio por
  alguns dias, depois em "Sugerir".

**P3 · Asaas de verdade (M).** A assinatura da Luvela (Pix e cartão; Pix Automático só depois de 6 meses de CNPJ) e
o "traga sua conta" para os clientes. *Antes de ir ao ar:* régua revisada pelo advogado; primeira cobrança real é uma
de R$ 1,00 entre contas suas.

**P4 · E-mail da Luvela (M).** Envio do pacote ao contador (com cartão) e o endereço de notas por empresa.
*Antes de ir ao ar:* domínio com SPF, DKIM e DMARC; anexos em quarentena.

### Etapa D · As aprovações longas (começam cedo, entregam depois)

| Fatia | Tamanho | O relógio que não é nosso |
|---|---|---|
| **L1 · Google Agenda para todos** | P | Verificação do app: até 10 dias depois de site, política e vídeo prontos |
| **L2 · Perfil da Empresa no Google** | M | Perfil verificado há 60+ dias, mais a análise do pedido |
| **L3 · Instagram** | M | Revisão do app, com empresa verificada |
| **L4 · Emitir NFS-e por provedor** | M | Contrato com o provedor; A1 de cada cliente |
| **L5 · Mercado Pago e Efí** | M cada | Contas de desenvolvedor; entra pela resposta a "onde você recebe hoje?" |
| **L6 · iFood** | G | Homologação (conta com CNPJ) |
| **L7 · Extrato automático** | M | Só com escala para pagar R$ 2.500 por mês |

---

## Parte 6 · O que só o Luiz pode fazer, na ordem que mais destrava

| # | O que | Por quê | Quando |
|---|---|---|---|
| 1 | **Terminar o CNPJ:** Integrador na JUCEMG (contrato e taxa), pagar o DAE, Registro Digital com assinatura gov.br | Sem CNPJ não há Meta verificada, Asaas real, e-mail da empresa, marca no nome certo, iFood | Agora (é o passo 3 da sua lista) |
| 2 | **Conta de desenvolvedor na Meta** com o seu Facebook, app do tipo empresa com WhatsApp, e cadastrar o seu celular como destinatário de teste | Destrava a fatia T1 inteira, sem CNPJ | Esta semana |
| 3 | **Conta de testes do Asaas** (sandbox.asaas.com) e gerar a chave de teste | Destrava T2. Me avise se o cadastro pedir CNPJ | Esta semana |
| 4 | **Sua chave Pix e dois bancos** para o teste de R$ 0,01 | Prova que o código do Pix do seu banco funciona em bancos diferentes | Quando a A2 ficar pronta |
| 5 | **Reservar o nome da Luvela no Instagram** (conta profissional, sem publicar nada) e criar a Página no Facebook | A conta de teste do Instagram precisa existir; sem postar, não atrapalha o pedido da marca | Esta semana |
| 6 | **No dia do CNPJ:** pedido da marca no INPI; opção pelo Simples (prazo curto); conta PJ (pode ser o Asaas, análise de até 2 dias úteis); certificado e-CNPJ A1 | Já estava na sua lista; aqui só entra na ordem | No dia |
| 7 | **No dia do CNPJ: criar e verificar o Perfil da Empresa da Luvela no Google** | O acesso à API só sai para perfil verificado há 60+ dias. Cada dia de atraso aqui atrasa o Google no Studio | No dia |
| 8 | **Portfólio empresarial na Meta e verificação da empresa** (documentos do CNPJ, endereço, telefone, site luvela.com.br com o nome da empresa, e-mail no domínio; 2 administradores com dois fatores) | É o primeiro passo obrigatório para WhatsApp real e Instagram | Na semana do CNPJ |
| 9 | **E-mail profissional no domínio** (privacidade@, seguranca@, contato@) | A Meta e o Google usam para confirmar a empresa; a LGPD pede o canal | Na semana do CNPJ |
| 10 | **Advogado de LGPD e direito digital** | Termos, Política, contrato de dados, a cláusula de IA do WhatsApp, a régua de cobrança (CDC), contatos importados | Contratar já; entrega antes da P2 |
| 11 | **Projeto no Google Cloud na conta da empresa**, domínio verificado no Search Console | Base da verificação do Google (Agenda e Perfil da Empresa) | Depois do item 9 |
| 12 | **Gravar os 2 vídeos da revisão do app da Meta** (eu escrevo o roteiro; você grava a tela) | Sem eles não há acesso avançado | Quando a T1 estiver funcionando |
| 13 | **3 a 5 empresas piloto**, uma por ramo, com autorização escrita | O WhatsApp real começa por elas, no máximo 10 por semana | Antes da P2 |
| 14 | **Contas de desenvolvedor do iFood e do Mercado Pago** | Só se os pilotos pedirem | Depois |

**Decisões que esperam por você:**

1. **O site e os planos.** Manter as frases do Pro e do Studio como estão e correr para torná-las verdade, ou marcar
   WhatsApp, Google e Instagram como "em breve" até a ligação existir? Minha recomendação: marcar "em breve" enquanto
   não for verdade. É a regra da casa.
2. **Pix do seu banco como padrão** e Asaas como opção para quem quer baixa automática. Recomendo sim.
3. **Trocar o cartão "Gmail" das Conexões** por "E-mail de notas" (o endereço de encaminhamento). Recomendo sim.
4. **A sua loja como piloto zero** do WhatsApp real, antes de qualquer cliente. Recomendo, se você topar o risco de
   testar com os seus próprios clientes.

---

## Parte 7 · O que não consegui confirmar hoje

- O arquivo oficial da tabela de preços da Meta em reais (os valores de R$ 0,0350 e R$ 0,3217 vêm da pesquisa de 08/11
  e de terceiros; a estrutura, as datas e o valor em dólar para utilidade batem com a página da Meta).
- O limite de destinatários do número de teste da Meta (o plano fala em 5).
- A tarifa certa do Asaas: R$ 1,59 (página de preços) ou R$ 1,99 (blog e página de Pix). E se o sandbox pede CNPJ.
- A tarifa de NFS-e do Asaas e os requisitos da API do Emissor Nacional para o contribuinte.
- A página oficial de taxas do Mercado Pago (erro 403) e a página de homologação do iFood (erro 403).
- A classificação de cada escopo do Google Agenda e do Google Contatos, e os limites do modo de teste do Google.
- O preço da avaliação de segurança do Google para escopos restritos.
- Preços da Belvo; APIs oficiais de Trinks, Booksy e Doctoralia.
- O texto do manual do BR Code do Banco Central (o PDF não abriu como texto) e a lista de documentos que a Meta aceita
  na verificação da empresa.
- Se o Google aceita o perfil da sua loja como o "perfil verificado há 60 dias" para um projeto da Luvela.

## Fontes (todas abertas em 12/11/2026)

- Meta, preços do WhatsApp: https://developers.facebook.com/docs/whatsapp/pricing
- Meta, primeiros passos e número de teste: https://developers.facebook.com/docs/whatsapp/cloud-api/get-started
- Meta, limites de envio: https://developers.facebook.com/docs/whatsapp/messaging-limits
- Meta, números de telefone: https://developers.facebook.com/docs/whatsapp/phone-numbers
- Meta, Tech Provider: https://developers.facebook.com/docs/whatsapp/solution-providers/get-started-for-tech-providers
- Meta, Embedded Signup: https://developers.facebook.com/docs/whatsapp/embedded-signup
- Meta, verificação da empresa: https://developers.facebook.com/docs/development/release/business-verification
- WhatsApp, política para empresas: https://whatsappbusiness.com/pt-br/policy/
- WhatsApp, página comercial de preços: https://whatsappbusiness.com/pt-br/products/platform-pricing/
- WhatsApp, Termos de Serviço: https://www.whatsapp.com/legal/terms-of-service
- Twilio: https://www.twilio.com/en-us/whatsapp/pricing
- 360dialog: https://360dialog.com/pricing
- Gupshup: https://www.gupshup.ai/channels/self-serve/whatsapp/pricing
- Bird: https://bird.com/pricing/whatsapp/br
- Asaas, preços: https://www.asaas.com/precos-e-taxas
- Asaas, sandbox: https://docs.asaas.com/docs/sandbox
- Asaas, webhooks: https://docs.asaas.com/docs/sobre-os-webhooks
- Asaas, Pix Automático: https://docs.asaas.com/docs/faq-2
- Mercado Pago (blog): https://www.mercadopago.com.br/blog/quanto-custa-receber-pagamentos-via-pix-e-codigo-qr
- Efí: https://sejaefi.com.br/tarifas
- Pagar.me: https://www.pagar.me/precos
- Banco Central, manual do BR Code: https://www.bcb.gov.br/content/estabilidadefinanceira/pix/Regulamento_Pix/II_ManualdePadroesparaIniciacaodoPix.pdf
- Google Agenda, escopos: https://developers.google.com/workspace/calendar/api/auth
- Google, verificação de escopo sensível: https://developers.google.com/identity/protocols/oauth2/production-readiness/sensitive-scope-verification
- Google, verificação de escopo restrito: https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification
- Gmail, escopos: https://developers.google.com/workspace/gmail/api/auth/scopes
- Google, Perfil da Empresa, requisitos: https://developers.google.com/my-business/content/prereqs
- Google, avaliações: https://developers.google.com/my-business/content/review-data
- Google, posts: https://developers.google.com/my-business/content/posts-data
- Google, atualizar o perfil: https://developers.google.com/my-business/reference/businessinformation/rest/v1/locations/patch
- Google, contatos: https://developers.google.com/people/contacts-api-migration
- Instagram, publicação: https://developers.facebook.com/docs/instagram-platform/content-publishing
- Instagram, revisão do app: https://developers.facebook.com/docs/instagram-platform/app-review
- Receita Federal, NFS-e obrigatória para ME e EPP: https://www.gov.br/receitafederal/pt-br/assuntos/noticias/2026/agosto/simples-nacional-nfs-e-nacional-sera-obrigatoria-para-me-e-epp-a-partir-de-1o-de-novembro-de-2026
- Portal da NFS-e: https://www.gov.br/nfse/pt-br
- Focus NFe: https://focusnfe.com.br/precos/
- Pluggy: https://www.pluggy.ai/pricing
- Postmark: https://postmarkapp.com/pricing
- iFood, portal do desenvolvedor: https://developer.ifood.com.br/

---

## Atualização de 13/11/2026

> **Resumo para o Luiz:** a ordem mudou em quatro pontos. O WhatsApp de teste vem logo depois da fundação (antes da
> agenda), como você pediu. O Mercado Pago sobe para a fase de testes. Entram a digital ou o rosto para aprovar o que é
> sério e os avisos no celular. E duas correções: os 6 meses do Pix Automático são regra do Banco Central, e a chave do
> Asaas tem permissões. O plano completo, que junta este documento com as pesquisas 10 a 13, está em
> `docs/LUVELA_PLANO_MESTRE.md`. O resto deste arquivo continua valendo, salvo o que esta seção corrige.

Fontes desta seção: `docs/research/10-whatsapp-2026.md`, `docs/research/11-conexoes-com-um-toque.md`,
`docs/research/12-cerebro-que-acumula.md` e `docs/research/13-agente-tarefas-maiores.md`, todas de 13/11/2026, com os
endereços e as datas de leitura na seção 10 do plano mestre. As fatias novas (H1.01 a H3.12) estão na seção 4 dele.

### O que mudou na ordem das integrações

| # | Antes (12/11) | Agora (13/11) | Por quê |
|---|---|---|---|
| 1 | A0 · Fundação | **A0 ampliada** e dividida em fatias de 1 a 3 dias: registro de conexões com estados (`autorizando`, `ligada`, `precisa_reconectar`, `com_erro`, `revogada`), escopos pedidos e concedidos, saúde e revogação de verdade; cofre com cifra em envelope e chave mestra fora do banco; servidor OAuth falso para os testes (H1.01 a H1.03) | Deixa "um toque" igual para todo conector e é barato agora, caro depois (pesquisa 11 §3) |
| 2 | Etapa A inteira (A1 a A5) antes de T1 | **T1 (WhatsApp com o número de teste) vem logo depois da fundação**, dividida em 7 fatias: webhook multiempresa pelo `phone_number_id` com o campo `standby` e o eco do dono, cliente da API por empresa e kit de modelos, laço do atendimento em TESTE, áudio do cliente, contador da conta da Meta, régua de planos, Embedded Signup v4 com as credenciais do Luiz (H1.04 a H1.10). A1 a A5 continuam iguais e andam em paralelo | Pedido do Luiz ("já quero conectar ao WhatsApp"); o número de teste é grátis e não depende do CNPJ (pesquisa 10 §5) |
| 3 | Aprovação só por toque no cartão | **Entram `approval_requests`** (frase de conferência, resumo assinado, prazo), **passkey do dono** (digital ou rosto) para as ações sérias e **Web Push** (H1.18 a H1.20) | Provar que foi o dono em cobrar, emitir nota, ligar conexão que escreve, trocar a chave Pix (pesquisa 11 §4) |
| 4 | L5 · Mercado Pago "depois" | **Mercado Pago por OAuth em teste**, logo depois do Asaas no sandbox (H1.31) | É o melhor exemplo de "um toque" em pagamento: código de 10 min, token de 180 dias (pesquisa 11 §2.4) |
| 5 | Planos sem régua | **Régua de planos** no app (o dono arrasta "clientes atendidos por mês" e vê Luvela, Meta e total), marcada como estimativa; no site só depois da medida do piloto (H1.09 e H2.17) | Pedido do Luiz; fórmula da pesquisa 10 §4.3 |
| 6 | Cérebro e agente fora deste plano | **Fatias do Cérebro v3 e do agente intercaladas**: cartões do Sono que faltam, linha do tempo, detector de padrões, avaliação "Cérebro", pedido de trabalho com cartão de plano, permissão de pé (H1.11 a H1.17, H1.34 a H1.38) | Não dependem de ninguém de fora nem gastam IA (pesquisas 12 §6 e 13 §4) |
| 7 | P2 · WhatsApp de verdade | P2 com **coexistência como padrão**, tratamento do `standby` (se o dono ligar o agente da Meta, a Luvela para de responder e avisa) e o **número da Luvela só para avisos por modelo de utilidade**, nunca para conversa livre (H2.07 e H2.08) | O Meta Business Agent é concorrente e vira o primeiro a responder quando ligado; a regra de IA da Meta (§4.7) (pesquisa 10 §3) |
| 8 | Depois: extrato pela Pluggy (L7) | Continua depois, agora também porque a **RC 21/2026** exige auditoria anual do parceiro. **Pix pelo Open Finance** para as empresas cobrarem entra por um iniciador autorizado (Pluggy Pagamentos, R$ 500 por mês), no lugar de qualquer ideia de NuPay (H3.09) | NuPay tem credenciamento restrito e só serve clientes Nubank (pesquisa 11 §1) |
| 9 | Intermediário de WhatsApp: "não vale" | Continua não valendo no lançamento. **Depois**, uma Multi-Partner Solution com a Bird, que já liga por API números do nosso Embedded Signup, fica como opção para "mensagens inclusas" numa conta só, se a fricção do cartão na Meta travar a adesão (H3.11) | A Bird lançou a API desde 08/11 (pesquisa 10 §1.3) |
| 10 | Linha 9 desta tabela | **Substituída no mesmo dia pela decisão do Luiz ("Meta inclusa"):** no lançamento, a Luvela paga a Meta por uma Multi-Partner Solution com a Gupshup (Bird de reserva) e o dono vê "Mensagens para clientes" no preço; teste continua direto na Meta com o número de teste; Instagram direto na Meta, sem parceiro (fatias H1.39, H1.40, H2.21 a H2.23 do plano mestre) | `docs/research/14-meta-inclusa-parceiros.md` e `docs/LUVELA_PLANO_MESTRE.md` §2.1, §2.2 e §3.5 |

### Correções a este documento

- **Pix Automático:** os 6 meses de CNPJ ativo são **regra do Banco Central** (Regulamento Pix, art. 11-T §1º, pela
  Resolução BCB 482/2025), não só do Asaas. Vale para a assinatura da Luvela e para qualquer cliente dela, em qualquer
  provedor (pesquisa 11 §1.5). Anotar a data do CNPJ.
- **Chave do Asaas:** onde a seção 3.2 diz que a chave "pode tudo (não tem escopo)", vale agora: a chave tem
  **permissões por recurso** (`READ` ou `READ_WRITE`), definidas na interface web, e nasce com tudo liberado se ninguém
  escolher. O tutorial pede só clientes, cobranças e webhooks, e a Luvela recusa chave com `TRANSFER`,
  `PIX_TRANSACTION` ou `BILL` (pesquisa 11 §2.4).
- **"Agir sozinha" no WhatsApp** (seção 4.5, `message_send`): passa a ser a **permissão de pé (N3P)**, dada uma vez pelo
  dono com escopo, limites e prazo de 90 dias, só depois de 2 semanas do piloto em N2 sem erro (pesquisa 13 §3.3).
- **Limite de atendimentos:** para planejar e para a régua valem Pro 300 e Studio 750 (`docs/PRECOS_ESTUDO.md`); o
  código ainda diz 400 e 800 e muda na fatia da régua.

O detalhe de cada decisão, a arquitetura, as fatias com teste e custo, os riscos e o que fica de fora estão em
`docs/LUVELA_PLANO_MESTRE.md`.
