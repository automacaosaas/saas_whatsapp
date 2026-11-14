# 16 · Checkout e assinatura da Luvela (novembro de 2026)

> Pesquisa de 13/11/2026. Parte de `docs/PRECOS_ESTUDO.md` (a régua por clientes atendidos, as opções E1 e E2) e de
> `docs/research/10-whatsapp-2026.md` (quem paga a Meta), e usa `docs/research/05-cobrancas-pix-boletos-e-notas.md`
> (Asaas, Pix Automático, NFS-e). A pesquisa paralela `14-meta-inclusa-parceiros.md` ainda não existia quando este
> documento foi escrito; onde ela importa, está marcado. Nada foi alterado no código, nenhuma conta foi criada, nenhuma
> API foi chamada com credencial. Stripe e Cakto foram lidos só pela documentação pública.
>
> **Marcas:** **[publicado]** é o que a página do fornecedor, do governo ou da lei diz, com endereço e data de leitura
> (todas em 13/11/2026); **[derivado]** é conta ou conclusão minha a partir do publicado; **[premissa]** é suposição;
> **nao confirmado** é o que não consegui conferir numa fonte primária hoje.

---

## Resumo para o Luiz

1. Quase todo mundo deixa testar sem cartão (Bling 30 dias, Conta Azul 3, Zaia 7, Kommo 14). A Luvela já tem o Grátis: mantenha sem cartão.
2. O checkout cabe em 3 telas: escolher na régua "Quantos clientes você atende por mês?", pagar (Pix ou cartão) e "Pronto".
3. Na régua, o resumo mostra sempre três linhas: Plano Luvela, Mensagens para clientes e Total por mês.
4. Quem atende mais de 1.000 clientes vê uma escolha a mais: pagar as mensagens junto com a Luvela ou direto à Meta.
5. Pagar a Meta direto custa ao dono uns 4 a 5 toques na Luvela, mais a janela da Meta e o cartão dela: uns 5 minutos.
6. Comece pelo **Asaas**: Pix, cartão e boleto, nota fiscal automática a R$ 0,49 e cobrança com valor que muda.
7. O Stripe não serve de base no Brasil: o Pix é só para convidados e o Pix Automático não existe para empresa daqui.
8. A Cakto já está ligada e vende rápido, mas cobra mais (Pix R$ 2,49, cartão 4,99% + R$ 2,49) e segura 10% a 20%.
9. O Pix Automático só vale depois de 6 meses de CNPJ. Até lá: cartão automático, ou Pix que chega no WhatsApp todo mês.
10. A lei pede: preço total antes de pagar, 7 dias para desistir com o dinheiro de volta e cancelar pelo mesmo lugar.
11. Cancelar fica a 2 toques, ao lado de "Mudar quantidade de clientes". Sem tela de "tem certeza?" com chantagem.
12. O advogado confirma: se o MEI conta como consumidor, a regra de cancelamento e o texto de aceite.

---

## 1. Como o mercado vende assinatura ao pequeno negócio

### 1.1 Os exemplos, de "ver planos" a "pagando"

Todos lidos em 13/11/2026 [publicado], salvo o que está marcado.

| Produto | Como escolhe o plano | Teste ou grátis | Pede cartão para testar? | Formas de pagar a assinatura | Mensal e anual | Cancelar |
|---|---|---|---|---|---|---|
| **Conta Azul** (gestão) | Cartões por faturamento do ano (Essencial até R$ 81 mil, Controle, Avançado, Performance); escolhe o cartão, "Comece grátis", depois o período | 3 dias | Não: "sem informar dados de pagamento" | Cartão e boleto; outro trecho cita Pix ("Pagamentos por cartão ou Pix liberam o acesso imediatamente"); a página se contradiz | Trimestral e anual ("MAIOR DESCONTO"); não vende mensal | Em Configurações > Plano e faturamento, "Cancelar renovação", com 15 dias de antecedência; acesso até o fim do ciclo |
| **Bling** (ERP) | Cartões por pedidos importados por mês; o Titânio tem faixas de 500, 2.000 ou 5.000 pedidos (um "degrau" dentro do plano) | 30 dias "em qualquer plano" | Não: "Sem cartão de crédito" | Boleto por e-mail; cartão e Pix para a mensalidade: nao confirmado | Seletor Mensal / Anual ("Economize até R$1.300") | "Não há fidelidade"; cancela em Preferências |
| **Nibo** (financeiro) | nao confirmado (página de planos deu erro 404; um concorrente diz que só há demonstração) | nao confirmado | nao confirmado | nao confirmado | nao confirmado | nao confirmado |
| **Nuvemshop** (loja virtual) | Cartões de plano | 7 dias | nao confirmado | Cartão, Pix ou boleto; cartão pode ter débito automático. Pix confirma em até 1 hora, boleto e cartão em até 48 horas | Mensal, trimestral e anual, como "créditos" de 30, 90 ou 365 dias | A qualquer momento; dados guardados por 1 ano. Nota fiscal no painel a partir do 5º dia útil do mês seguinte |
| **Trinks** (agenda de salão) | Tabela por número de profissionais (1 a 2, 3 a 4, 5 a 10, depois "sob consulta"), arrastando para ver | 5 dias | nao confirmado | Só cartão de crédito citado | Mensal, semestral e anual; semestral e anual com fidelidade e multa de 50% das parcelas que faltam | Mensal sem multa citada |
| **Booksy** (agenda) | Um plano só, R$ 99,99 + impostos; R$ 20 por agenda de profissional a mais | 7 dias com acesso total | nao confirmado | nao confirmado | Só mensal, "sem fidelidade" | "Cancele quando quiser" |
| **Dealism** (atendente de IA) | Cartões Light (grátis), Starter R$ 99, Pro R$ 199; uso em créditos por resposta de IA | Plano grátis para sempre | Não: "Sem cartão de crédito, sem pegadinha" | nao confirmado | Só mensal | "Cancele quando quiser"; sobe e desce a qualquer momento |
| **Zaia** (agentes de IA) | Por "slot" (R$ 250 mensal, R$ 125 no anual), com R$ 25 de IA incluídos | 7 dias com R$ 15 de IA | Não: "Teste de 7 dias sem cartão"; "Nada é cobrado automaticamente" | nao confirmado | Anual pela metade do mensal | nao confirmado |
| **Fonio** (IA no WhatsApp) | Cartões por conversas por mês (Solo até 450, Team 2.000, Scale 5.000) | Garantia: "Teste por 30 dias ou receba seu dinheiro de volta" | Não diz | nao confirmado | Seletor com "-20%" no anual; preço riscado | nao confirmado. Conta da Meta: a página não diz |
| **Kommo** (CRM de WhatsApp) | Cartões por usuário | 14 dias, "sem precisar de cartão de crédito" | Não | Cartão, PayPal e Bexs, em dólar ou real | Só 6, 9, 12 ou 24 meses (parcelável) | "a qualquer momento", vale no fim do ciclo. Taxas da Meta: só um link para "calcular" |
| **Wati** (WhatsApp) | Cartões Pro e Business; créditos extras a US$ 20 por 1.000 | 14 dias no Pro | nao confirmado | nao confirmado | "Anual (economize 20%)" | nao confirmado |
| **Meta One** (planos da Meta, 15/09/2026) | Essencial R$ 59, Avançado R$ 199, Expert R$ 599, Máximo R$ 1.999, todos "a partir de" | O anúncio cita testes, sem regra para empresas | nao confirmado | nao confirmado | nao confirmado | nao confirmado |

**Três referências globais de checkout limpo** (telas reais na biblioteca Mobbin, lidas em 13/11/2026):

- **Amplitude, "Upgrade plan"** (https://mobbin.com/flows/a4e85b16-ef75-4307-8bbb-4321ddac5998): uma **régua** "Select how many users you expect to track each month", com o número grande no meio; ao lado, um **Resumo** com Mensal / Anual, a linha do plano, subtotal, impostos e "Prorated total due today" separado de "Total due on Jan 1". Embaixo da régua, uma frase com o uso real: "You've tracked 4 users this month". É o modelo mais próximo do que o Luiz pediu.
- **Descript, "Upgrading a plan"** (https://mobbin.com/flows/ab4e5781-922c-49a3-ab8f-61f970103e4f): resumo à esquerda (plano, Mensal ou Anual em dois cartões, o que vem incluído, "Add promo code" recolhido, Total) e pagamento à direita. Antes do botão, a frase do que vai acontecer: cobra agora e "renew monthly starting July 17"; abaixo do botão, a autorização de cobrança futura com link para os termos.
- **Stripe Checkout e portal do cliente** (documentação, https://docs.stripe.com/customer-management/configure-portal): o portal deixa o cliente trocar de plano, mudar quantidade, ver faturas e cancelar sozinho; o cancelamento vem ligado por padrão, com motivo opcional e "After canceling, customers can still renew subscriptions until the billing period ends".

Fluxos de cancelamento olhados no Mobbin: **Disney+** (https://mobbin.com/flows/07613377-f2a2-45b1-8440-c422450b41ab) mostra "Pausar" e "Cancelar" lado a lado, e depois do cancelamento diz até quando o acesso vale e oferece "Restart Subscription", com o motivo marcado como opcional ("By the way, this is optional"). **Hulu** (https://mobbin.com/flows/c5c13c6b-f29b-423c-9b31-0f3ffe6ce392) mostra a data de fim e um botão "Keep my subscription". **The New York Times** (https://mobbin.com/flows/92722f30-6ddb-49c3-b95c-6eb151941077) pede o motivo antes e oferece trocar de plano no meio: é o exemplo do que **não** copiar. **Teachable** e **Optimal Workshop** mostram a página "Billing" com próxima cobrança, forma de pagamento e faturas no mesmo lugar.

### 1.2 O que a maioria faz (e o que serve à Luvela)

- **Teste sem cartão é o normal** no Brasil e nas ferramentas de IA (Bling, Conta Azul, Dealism, Zaia, Kommo). Quem pede dinheiro antes dá garantia de devolução (Fonio, 30 dias) [derivado]. A Luvela já tem o Grátis e o teste do Pro: **não pedir cartão em nenhum dos dois**.
- **Plano por um número que o dono conhece**: faturamento (Conta Azul), pedidos (Bling), profissionais (Trinks, Booksy), conversas (Fonio). Ninguém pede "mensagens" [derivado]. A régua por **clientes atendidos** segue esse padrão.
- **Mensal sem fidelidade** é o que o pequeno espera (Bling, Booksy, Dealism). Fidelidade com multa (Trinks) e só anual (Conta Azul, Kommo) existem, mas afastam o MEI [derivado].
- **Anual com desconto de 17% a 50%**: Bling uns 17%, Fonio e Wati 20%, Zaia 50% [publicado]. O nosso "10 mensalidades" (uns 17%) está na faixa.
- **Pix já aparece para pagar a assinatura** (Nuvemshop, Conta Azul), com liberação mais rápida que boleto. Cartão continua sendo o automático [publicado].
- **A conta da Meta quase nunca aparece clara na página de preço** (Fonio, Kommo, Wati, Dealism não dizem quem paga) [publicado]. Quem explica usa um de dois modelos:
  1. **Cloud API direto:** "billed directly by Meta through your Business Manager account" (o cliente põe o cartão na Meta) [publicado, respond.io, https://respond.io/blog/whatsapp-pricing-change-2026].
  2. **Saldo pré-pago no parceiro:** o cliente recarrega de US$ 10 a US$ 2.000, com recarga automática; a taxa de cartão de 5,5% está "waived from 1 October 2026 until further notice"; sem saldo, só as 1.000 respostas grátis saem e o canal é suspenso [publicado, respond.io, https://respond.io/help/organization-settings/whatsapp-fees].
  Mostrar a conta da Meta numa linha separada, com o total, como a Luvela vai fazer, é **mais claro do que o mercado** [derivado].
- **Preço riscado e contador** aparecem (Fonio, Conta Azul, Trinks). A decisão de 13/11 de não usar "economize", contador nem preço riscado continua certa: o preço de fundador é real, com vagas reais [derivado].

---

## 2. Os processadores para uma empresa de software nova

### 2.1 Comparação

| | **Asaas** | **Stripe (conta Brasil)** | **Mercado Pago** | **Pagar.me (Stone)** | **Cakto** |
|---|---|---|---|---|---|
| Pix | R$ 0,99 nos 3 primeiros meses, depois R$ 1,99 por Pix recebido [publicado, blog do Asaas atualizado em 23/04/2026]. A página de preços mostra R$ 0,99 ao lado de R$ 1,99 | 1,19%, **"apenas para convidados"** [publicado] | 0,99%, na hora [publicado] | 0,99% [publicado] | R$ 2,49 por venda, 0% [publicado] |
| Cartão de crédito | R$ 0,49 + 2,99% à vista (3,49% de 7 a 12 parcelas) [publicado pela busca na página de preços; promoções de 1,99% nos 3 primeiros meses em outra página] | 3,99% + R$ 0,39; + 0,7% do Billing em assinatura [publicado] | 4,98% na hora, 4,48% em 14 dias, 2,95% em 30 dias [publicado; o FAQ da mesma página fala em 3,98% a 4,98%] | 4,19% à vista [publicado]; parcelado nao confirmado | 4,99% + R$ 2,49 (com 3DS, + 2%) [publicado] |
| Boleto | Cobrado só quando pago; valor hoje nao confirmado (o estudo de preços usou R$ 1,59) | R$ 3,45 [publicado] | R$ 3,99 [publicado] | nao confirmado | não tem (pesquisa 05) |
| Quando o dinheiro chega | Pix na hora; boleto D+0 ou D+1; cartão **32 dias**; débito 3 dias úteis [publicado] | Diário; cartão nacional **30 dias**, Pix e boleto 2 dias [publicado, suporte Stripe]. Primeiro repasse pode demorar | Pix na hora; cartão conforme a taxa escolhida; boleto até 3 dias [publicado] | "Dia seguinte" [publicado, com asterisco não explicado] | Pix D+1 útil com **10% retidos por 35 dias**; cartão 15 dias com **20% retidos por 35 dias**; Pix Automático 7 dias com 10% por 30 dias. Saque R$ 4,59 [publicado] |
| Checkout pronto (hospedado) | Link de pagamento e fatura do Asaas | **Stripe Checkout** e portal do cliente, os melhores da lista | Link de pagamento | nao confirmado | Checkout Cakto e portal do comprador em assinatura.cakto.com.br (entra com o e-mail, sem senha, troca cartão e cancela) [publicado] |
| Embutido no nosso app | Sim: API REST, cartão tokenizado | Sim: Payment Element | Sim: Checkout Bricks (nao confirmado hoje) | Sim (nao confirmado hoje) | Sim: API pública com tokenização de cartão no navegador e antifraude obrigatório [publicado] |
| Assinatura com valor que muda (plano + degrau) | **Sim, do jeito mais simples:** a Luvela cria a cobrança de cada mês com o valor certo (padrão da pesquisa 05). A assinatura nativa aceita mudar forma de pagamento, ciclo e vencimento; mudar `value` está implícito na página mas não aparece no esquema: nao confirmado | Sim: preços por faixas (`tiered`), quantidade e mudança com proporcional; o portal **não** deixa o cliente mudar assinatura com cobrança por uso (só cancelar) [publicado] | "Permita que assinantes escolham quanto pagar"; proporcional existe [publicado]; detalhes nao confirmado | nao confirmado | **Difícil:** cada pedido tem exatamente 1 oferta de preço fixo. Seria uma oferta por degrau, e a troca de degrau no meio do mês nao confirmado [publicado, docs Cakto] |
| Pix Automático | Sim, pela API (Jornada 3; cobranças em modo `MANUAL` ou `SUBSCRIPTION`) [publicado]; tarifa nao confirmado | **Não para empresa do Brasil:** "Pix Automático isn't available to businesses domiciled in Brazil" [publicado] | nao confirmado (a página de assinaturas lista Pix entre os meios, sem dizer se é automático) | nao confirmado | Sim (`pix_auto`), com até 3 tentativas por dia por 5 dias; sem sucesso, a assinatura é cancelada [publicado] |
| Nota fiscal (NFS-e) da própria Luvela | **Sim, R$ 0,49 por nota**, automática ao confirmar o pagamento (pesquisa 05) | Não | Não (pesquisa 05) | nao confirmado | API de NFS-e Nacional; custo nao confirmado (pesquisa 05) |
| O que pede para abrir | Conta de pessoa jurídica para a Luvela; aceitar CPF: nao confirmado hoje | Conta Brasil; exigências de CNPJ e prazo: nao confirmado hoje. Pix proibido para MCCs de saúde e bares [publicado] | nao confirmado hoje | "CNPJ ou MEI ativo" [publicado] | Abertura "concluída" com documentoscopia antes de cobrar pela API [publicado] |
| Integrar com FastAPI | **Médio-baixo:** REST simples, sandbox, webhooks com token (pesquisa 05). Sem SDK oficial em Python: nao confirmado | **Baixo:** SDK Python oficial, Checkout e portal prontos. Mas o que mais importa no Brasil (Pix, Pix Automático, nota) falta | Médio: SDK Python (nao confirmado hoje) | Médio, nao confirmado | Médio: OAuth, chave de idempotência obrigatória, oferta por degrau, webhook sem reenvio quando a resposta não é 2xx (pesquisa 05) |

### 2.2 Quanto cada um leva de uma mensalidade [derivado]

Com os preços publicados acima, sem promoções, para dois degraus da régua E1:

| Degrau | Asaas Pix | Asaas cartão | Mercado Pago Pix | Mercado Pago cartão (30 dias / na hora) | Pagar.me Pix / cartão | Stripe cartão + Billing | Cakto Pix / cartão |
|---|---|---|---|---|---|---|---|
| R$ 137 | R$ 1,99 | R$ 4,59 | R$ 1,36 | R$ 4,04 / R$ 6,82 | R$ 1,36 / R$ 5,74 | R$ 5,86 + R$ 0,96 | R$ 2,49 / R$ 9,33 |
| R$ 317 | R$ 1,99 | R$ 9,97 | R$ 3,14 | R$ 9,35 / R$ 15,79 | R$ 3,14 / R$ 13,28 | R$ 13,04 + R$ 2,22 | R$ 2,49 / R$ 18,31 |

- No Pix, o Mercado Pago e o Pagar.me saem mais baratos até uns R$ 200; o Asaas, acima disso.
- No cartão, Asaas e Mercado Pago (recebendo em 30 dias) empatam; Stripe e Cakto ficam mais caros.
- **Atenção para o estudo de preços:** ele usou Pix do Asaas a R$ 1,59. Hoje o Asaas publica R$ 1,99 (R$ 0,99 nos 3 primeiros meses). Trocar a constante em `scripts/pricing_study.py`.

### 2.3 A escolha: começar pelo Asaas

**Recomendo o Asaas como processador da assinatura da Luvela**, pelos motivos abaixo, em ordem de peso:

1. **A régua precisa de valor que muda.** O jeito mais simples e que funciona igual em qualquer meio de pagamento é a Luvela calcular o valor do mês (degrau, fundador, proporcional de troca, excedente) e criar a cobrança daquele mês. O Asaas faz isso com Pix, boleto e cartão tokenizado, e a pesquisa 05 já desenhou esse padrão. Na Cakto, cada degrau seria uma oferta separada; no Stripe, o portal não muda assinatura com cobrança por uso.
2. **Nota fiscal automática a R$ 0,49**, ligada ao pagamento. Desde 01/11/2026 a NFS-e nacional é obrigatória para ME e EPP do Simples (fonte no estudo de preços). Nenhum outro da lista entrega isso pronto e barato.
3. **Pix Automático pela API**, para quando a Luvela tiver 6 meses de CNPJ.
4. **Um provedor só para tudo:** a pesquisa 05 já escolheu o Asaas para as cobranças que os clientes da Luvela fazem aos clientes deles. Um provedor só é menos código e menos suporte.
5. Pix a preço fixo: quanto maior o degrau, melhor.

**Ponte, se o Asaas demorar a aprovar a conta:** a Cakto, que já está conectada, pode vender o **preço de fundador** (2 degraus, 2 ofertas fixas) com o checkout e o portal de cancelamento dela, enquanto o Asaas não libera. Custa mais e retém parte do dinheiro; não serve para a régua inteira. **Stripe:** não usar como base no Brasil (Pix só por convite, sem Pix Automático, cartão em 30 dias, sem nota).

**Plano B ao Asaas:** Mercado Pago (Pix 0,99% na hora, nome que o MEI conhece), sem nota fiscal própria (precisaria de um emissor à parte).

---

## 3. O que a lei e a boa prática pedem

Textos oficiais lidos em 13/11/2026 no Planalto. **Tudo nesta seção precisa ser confirmado pelo advogado** antes de ir ao ar.

### 3.1 O que está escrito

| Regra | Texto | O que vira no checkout |
|---|---|---|
| **7 dias para desistir** (CDC, art. 49) | "O consumidor pode desistir do contrato, no prazo de 7 dias a contar de sua assinatura"; os valores pagos "serão devolvidos, de imediato" | Até 7 dias depois de assinar, o botão de cancelar oferece o dinheiro de volta inteiro |
| **Desistir pelo mesmo caminho** (Decreto 7.962/2013, art. 5º) | "pela mesma ferramenta utilizada para a contratação"; no cartão, a operadora deve ser avisada para a compra "não seja lançada na fatura" ou haja o estorno; e "confirmação imediata do recebimento da manifestação de arrependimento" | Cancelar no app (onde assinou) e também pela conversa; e-mail de confirmação na hora |
| **Resumo antes de contratar** (Decreto 7.962, art. 4º, I a IV) | "apresentar sumário do contrato antes da contratação"; "ferramentas eficazes ao consumidor para identificação e correção imediata de erros"; "confirmar imediatamente o recebimento da aceitação"; contrato "em meio que permita sua conservação e reprodução" | Tela de resumo com o preço total e a renovação; botão "Voltar e mudar" em todas as telas; e-mail com o resumo e os termos em PDF |
| **Quem vende** (Decreto 7.962, art. 2º) | "nome empresarial e número de inscrição do fornecedor"; "informações claras e ostensivas a respeito de quaisquer restrições à fruição da oferta" | Razão social e CNPJ da Luvela no rodapé do checkout; limites do degrau escritos ao lado do preço |
| **Preço claro** (CDC, art. 6º, III, e art. 31) | Informação clara com "tributos incidentes e preço"; "corretas, claras, precisas, ostensivas e em língua portuguesa" | O total por mês aparece antes do botão de pagar, com tudo dentro; a conta da Meta, quando paga direto, marcada como estimativa |
| **Cláusulas que limitam direitos** (CDC, art. 54, §§ 3º e 4º) | Fonte "não será inferior ao corpo doze"; cláusulas limitativas "com destaque" | Renovação automática e regra de excedente em texto de 12 px ou mais, perto do botão |
| **Não cobrar o que não foi pedido** (CDC, art. 39, III) | Proíbe "fornecer qualquer serviço" sem solicitação prévia | Subir de degrau nunca é automático sem aviso e sem botão de recusar (já é a regra do estudo de preços) |
| **Dados para cobrar** (LGPD, art. 7º, V e II) | Tratamento permitido "para a execução de contrato" e "para o cumprimento de obrigação legal" | CPF ou CNPJ, nome e e-mail para cobrar e emitir nota **não precisam de consentimento**: base é contrato e obrigação fiscal |
| **Consentimento só para o que é extra** (LGPD, art. 8º, § 4º) | "as autorizações genéricas para o tratamento de dados pessoais serão nulas" | Novidades por e-mail em caixa separada, **desmarcada** |
| **Aviso de privacidade** (LGPD, art. 9º) | Finalidade, forma e duração, quem é o controlador, contato, compartilhamento, direitos | Link "Como usamos seus dados" no checkout, citando o processador de pagamento e o emissor da nota |

### 3.2 O SAC novo e os projetos de lei

- **Decreto 13.135, de 09/10/2026** (substituiu o 11.034/2022; vigor 20 dias depois da publicação de 13/10, uns 02/11/2026 [derivado]). Pede cancelamento "pelo mesmo menu eletrônico", "vedada a exigência de acesso a outro menu, atendente ou canal", com efeitos "imediatos, independentemente do adimplemento contratual", comprovante "por meio eletrônico" e o "cancelamento programado" só "sujeita à anuência do consumidor" [publicado, art. 20, § 1º]. **Mas o alcance** é de serviços regulados pelo Executivo federal e de quem presta "serviços financeiros" por meio digital (art. 1º, parágrafo único). A Luvela, software, provavelmente fica fora; se a função de cobrar por Pix para os clientes muda isso: **advogado**. Mesmo fora, vale seguir como boa prática.
- **Projetos sobre renovação automática** (PL 4983/2026, PL 4734/2024 na Câmara, PL 409/2026 em São Paulo): **não são lei** em 13/11/2026 pelo que a busca mostrou [terceiros, busca de 13/11/2026; nao confirmado no Planalto]. O desenho abaixo já cumpre o que eles propõem (aviso antes de renovar e cancelar na hora).

### 3.3 O MEI é consumidor?

O STJ usa a "teoria finalista mitigada": empresa pode ser consumidora se provar vulnerabilidade, e "a mera condição de microempresa não basta" [terceiros, Dizer o Direito e Legismap, lidos em 13/11/2026; acórdãos não abertos]. **Recomendação [derivado]:** tratar todo assinante como consumidor (7 dias de devolução, preço claro, cancelar fácil). Custa pouco, evita briga e combina com a promessa de honestidade da marca.

### 3.4 A nota fiscal

- Toda mensalidade paga gera NFS-e da Luvela para o CPF ou CNPJ do assinante. O MEI precisa do CNPJ na nota para lançar a despesa: por isso o checkout pede "CPF ou CNPJ" e explica o motivo.
- Se a nota do tomador exige endereço completo na NFS-e nacional: **nao confirmado**, pergunta para o contador. Se não exigir, o checkout não pede endereço.

### 3.5 Perguntas para o advogado

1. O MEI que assina a Luvela tem o direito de 7 dias? Aplicar a todos é seguro?
2. O Decreto 13.135/2026 alcança a Luvela, por ela gerar cobranças Pix para os clientes dela?
3. Texto de aceite (seção 4, tela 2): basta para a autorização de cobrança recorrente no cartão e no Pix Automático?
4. Cancelamento "no fim do período pago" como padrão, com "encerrar agora" como opção: está certo?
5. Excedente do degrau: pode ser cobrado no fim do mês, se escrito em destaque antes de pagar?
6. Preço de fundador "por 12 meses": como avisar a mudança para o preço de lista (prazo, forma)?

---

## 4. O checkout da Luvela, tela por tela

Princípios [derivado]: o menor número de telas honestas; o preço total sempre visível antes de pagar; nenhum dado pedido sem motivo; cancelar tão fácil quanto assinar; os números saem da tabela de preços com versão (`tabela_precos_versao`), nunca escritos à mão na tela. Os valores abaixo são **exemplos** da opção E1 do estudo de preços (13/11/2026) e mudam com a decisão final de preço e com a pesquisa 14.

### 4.0 Antes do checkout

- **Grátis e teste do Pro sem cartão.** No fim do teste, a conta volta ao Grátis sozinha. Nada é cobrado sem o dono tocar em "Assinar". Texto no fim do teste: "Seu teste do Pro terminou. Sua conta voltou para o Grátis e nada foi cobrado."
- **Entradas:** "Ver planos" no site; "Assinar" no app (no cartão da lua, nos avisos de limite e em Ajustes > Plano). Todas abrem a mesma tela 1.

### Tela 1: Escolha seu plano

Título: **"Quantos clientes você atende por mês?"**

Subtítulo: "Conte cada pessoa uma vez, mesmo que ela volte. Não sabe? Escolha o mais perto. A Luvela avisa antes de passar."

A régua (as 9 paradas do estudo de preços): até 100, até 200, até 300, até 500, até 750, até 1.000, até 1.500, até 2.000, Mais de 2.000. Onde começa: no número medido nos últimos 30 dias ("Nos últimos 30 dias você atendeu 238 clientes pela Luvela"), senão no que o dono respondeu no começo, senão em "até 100". Nunca começa num degrau mais caro.

Embaixo, o **Resumo**, que muda a cada parada (exemplo no degrau até 300):

```
Até 300 clientes por mês

Plano Luvela                      R$ 177
Mensagens para clientes            R$ 34   (ver como calculamos)
─────────────────────────────────────────
Total por mês                     R$ 211

Inclui: a Luvela para você, as respostas aos seus clientes no WhatsApp,
lembretes de horário e avisos de pagamento, o Cérebro da sua empresa.
Não inclui: campanhas de marketing no WhatsApp.

[ Mensal ]  [ Anual: pague 10 meses, use 12 ]   (só quando o anual funcionar)

            [ Continuar com R$ 211 por mês ]
```

Regras da linha "Mensagens para clientes":

- **Se a Luvela pagar a Meta pelos clientes** (o pedido do Luiz, possível só com um parceiro da Meta; ver pesquisa 14): a linha mostra o valor **fechado** do degrau, e o total é o preço. Ajuda curta: "As mensagens da Meta já estão neste preço. Você não precisa de cartão na Meta."
- **Enquanto isso não existir:** a linha diz "Mensagens para clientes: paga direto à Meta, estimativa de R$ 22 a R$ 34", e o total vira "cerca de R$ 199 a R$ 211 por mês". Nada de esconder o problema: o dono vê que vai precisar de cartão na Meta.
- Até uns 185 clientes: frase extra "Até aqui, as respostas cabem nas 1.000 grátis da Meta por mês." (estudo de preços).
- "Ver como calculamos" abre: respostas por conversa, lembretes por cliente, as 1.000 respostas grátis por número, a data da tabela da Meta.

**Só a partir de "até 1.500"** (o Luiz pediu "mais de 1.000 clientes"), aparece uma escolha a mais, logo acima do botão:

```
Como você prefere pagar as mensagens?

(•) Junto com a Luvela, numa conta só
    Total por mês: R$ A

( ) Direto à Meta, no cartão da sua empresa
    Luvela R$ B + Meta, estimativa de R$ C a R$ D
    Fica cerca de R$ E mais barato por mês.
    Você vai conectar o WhatsApp e cadastrar o cartão na Meta (uns 5 minutos).
```

Os valores A a E saem da tabela de preços da época. Com os números de hoje do estudo de preços (degrau até 1.500), seria Luvela R$ 407 + Meta R$ 252 a R$ 310 pela Meta direto, contra R$ 1.197 "sem lucro na Meta" ou R$ 2.797 com margem pela Bird [publicado no estudo, derivado do script]. Se a pesquisa 14 achar um parceiro mais barato, os números mudam; a tela não.

"Mais de 2.000": sem preço, botão "Falar com a gente" (abre a conversa com a Luvela, que chama o Luiz).

Fundador: enquanto houver vagas, um selo sobre o resumo: "Preço de fundador: R$ 97 por mês por 12 meses. Restam 18 de 30 vagas." Número real, nunca inventado. Some quando acabar.

Link pequeno sob a régua: "Ver todos os degraus" (tabela com um botão por linha, para quem não quer arrastar). Acessibilidade como já está no estudo de preços (`role="slider"`, `aria-valuetext` com a frase inteira).

### Tela 2: Pagamento

Título: **"Pagamento"**. No celular, uma coluna; no computador, resumo à esquerda e pagamento à direita (padrão Descript).

Bloco "Seus dados" (já preenchido com o que a conta tem):

- **CPF ou CNPJ** com a ajuda "Para a nota fiscal. Se for MEI, use o CNPJ." Ao digitar um CNPJ válido, o nome da empresa aparece para conferir (fonte da consulta: nao confirmado; se não houver fonte boa, o dono digita).
- **Nome na nota** (preenchido).
- **E-mail para recibo e nota** (preenchido, editável).
- Nada de endereço, telefone repetido, data de nascimento ou "como nos conheceu", salvo se o contador disser que a NFS-e exige endereço.

Bloco "Como você quer pagar?", duas abas:

**Aba Pix** (primeira, porque é o que o MEI mais usa):

- Enquanto a Luvela não tiver 6 meses de CNPJ: **"Pix todo mês"**. Texto: "Você paga este mês agora. Nos próximos, a Luvela manda o Pix no seu WhatsApp e no e-mail 5 dias antes do vencimento."
- Depois dos 6 meses: **"Pix Automático"**. Texto: "Você autoriza uma vez no app do seu banco. O banco avisa antes de cada débito e você pode cancelar no próprio banco quando quiser." O valor autorizado é o do degrau; ao subir de degrau, a Luvela pede nova autorização (2 toques no banco). Como cada processador trata a troca de valor: nao confirmado.
- Botão: **"Gerar Pix de R$ 211"**. Depois: QR Code, botão grande "Copiar código Pix" com aviso "Código copiado", o prazo ("Vale por 30 minutos") e a frase "Assim que o banco confirmar, sua assinatura começa. Pode deixar esta tela aberta." A tela muda sozinha quando o pagamento chega.

**Aba Cartão:**

- Campos: número, validade, código de segurança, nome no cartão. Campos do processador (tokenizados), nunca guardados pela Luvela.
- Frase antes do botão: "R$ 211 hoje. Depois, todo dia 13, R$ 211 no cartão final 4242, até você cancelar."
- Botão: **"Assinar por R$ 211 por mês"**.

"Tenho um cupom" recolhido, em texto pequeno (padrão Descript). O preço de fundador entra sozinho, sem cupom.

**Aceite, logo acima do botão, em texto de 12 px ou mais** (a confirmar com o advogado):

> Ao assinar, você concorda com os [Termos de Uso] e autoriza a cobrança mensal de R$ 211 até cancelar. Você pode cancelar quando quiser em Ajustes > Plano. Nos primeiros 7 dias, devolvemos todo o valor. [Como usamos seus dados]

Caixa separada, desmarcada: "Quero receber novidades da Luvela por e-mail."

Rodapé: razão social, CNPJ e endereço da Luvela; nome do processador ("Pagamento processado pelo Asaas").

Boleto: não aparece no mensal (demora até 3 dias e o MEI paga mais por Pix). Aparece só no anual, como "Prefere boleto?".

### Tela 3: Pronto

Título: **"Sua assinatura está ativa"**

```
Até 300 clientes por mês · R$ 211 por mês
Próxima cobrança: 13/12/2026, Pix no seu WhatsApp

O que já mudou:
✓ A lua do Pro está cheia
✓ A Luvela pode responder até 300 clientes neste mês
✓ Recibo enviado para ana@exemplo.com.br
  A nota fiscal chega no mesmo e-mail assim que a prefeitura autorizar.

Próximo passo: [ Conectar o WhatsApp ]
```

- O acesso muda **na hora** com cartão aprovado ou Pix confirmado (segundos).
- Recibo: e-mail na hora (o que assinou, quanto, como pagou, quando renova, como cancelar, termos em PDF), atendendo o art. 4º do Decreto 7.962.
- Nota fiscal: emitida pelo processador ao confirmar o pagamento; prazo de autorização da prefeitura: nao confirmado. Aparece também em Ajustes > Plano > Notas e recibos.

### Ajustes > Plano (a página "Minha assinatura")

```
Seu plano
Até 300 clientes por mês              R$ 177
Mensagens para clientes                R$ 34
Total por mês                         R$ 211
Este mês: 212 de 300 clientes atendidos

Próxima cobrança  13/12/2026 · R$ 211 · Pix no WhatsApp   [Trocar forma de pagamento]

[ Mudar quantidade de clientes ]   [ Cancelar assinatura ]

Notas e recibos
13/11/2026  R$ 211  Pago  [Recibo] [Nota fiscal]
```

"Cancelar assinatura" tem o mesmo tamanho e o mesmo peso de "Mudar quantidade de clientes".

### Mudar a quantidade de clientes depois

A mesma régua da tela 1, já no degrau atual, com a diferença escrita:

- **Subir:** "A partir de hoje: até 500 clientes por mês. Hoje você paga R$ 22,67 (a diferença dos 17 dias que faltam). A partir de 13/12, R$ 217 do plano mais as mensagens do novo degrau." Botão: **"Subir agora por R$ 22,67"**. Conta [derivado]: (R$ 217 - R$ 177) × 17 / 30 = R$ 22,67, mais a diferença da linha de mensagens se ela for fechada (no degrau até 500, a estimativa da Meta do estudo de preços vai a uns R$ 80). No Pix, gera um Pix desse valor; no cartão, cobra no cartão salvo.
- **Descer:** "Vale a partir de 13/12. Até lá você continua com até 300." Botão: **"Descer em 13/12"**. Sem devolução proporcional (padrão do mercado; o advogado confirma).
- Os avisos de 80% e 100% do degrau, o excedente e a regra de "dois meses seguidos" continuam como no estudo de preços. Nunca sobe sozinho sem aviso de 7 dias e botão de recusar.

### Cancelar

Dois toques: **"Cancelar assinatura"** abre:

```
Cancelar a assinatura?

Você continua com tudo até 13/12/2026.
Depois, sua conta volta para o Grátis. Seus dados, o Cérebro e as conversas ficam guardados.
Se o WhatsApp estiver ligado, a Luvela para de responder seus clientes em 13/12.

Quando encerrar?
(•) No fim do período pago, em 13/12
( ) Agora

Quer contar por quê? (opcional)  [ caixa de texto ]

[ Cancelar assinatura ]        [ Manter assinatura ]
```

- **Nos primeiros 7 dias** a tela muda: "Você assinou há 3 dias. Devolvemos os R$ 211 inteiros." Botão: **"Cancelar e receber R$ 211 de volta"**. Pix devolvido na hora; cartão estornado (prazo da fatura: o banco decide). Base: CDC art. 49 e Decreto 7.962 art. 5º.
- Depois: e-mail na hora com o comprovante do cancelamento (data, hora, número) e a frase "Mudou de ideia? É só assinar de novo, com o mesmo plano." (padrão Disney+).
- **Também pela conversa:** se o dono escrever "quero cancelar" no chat da Luvela, ela mostra o mesmo cartão com os mesmos botões. Nada de "fale com o suporte".
- **Não fazer:** motivo obrigatório, oferta de desconto antes do botão, tela de "tem certeza?" repetida, esconder o botão em submenu (o que o NYT faz).
- Pix Automático: ao cancelar na Luvela, a Luvela cancela a autorização no processador; se o dono cancelar no banco, a Luvela avisa e oferece o Pix todo mês.

### Pagamento que não passa [derivado, segue a pesquisa 05]

- Cartão recusado: nova tentativa em 1, 3 e 5 dias; aviso ao dono no app e no WhatsApp com "Trocar cartão" ou "Pagar com Pix".
- Pix não pago: lembretes 5 dias antes, no dia e 1 dia depois.
- Depois de 7 dias sem pagamento: a conta volta ao Grátis, com aviso. Uma conversa já começada com um cliente nunca é cortada no meio.

### 4.1 O caminho curto de quem paga a Meta direto (mais de 1.000 clientes)

O que o dono faz, contando com honestidade:

| Passo | Onde | Toques |
|---|---|---|
| 1. Escolhe "Direto à Meta, no cartão da sua empresa" na tela 1 | Luvela | 1 |
| 2. Paga a Luvela (tela 2) | Luvela | 2 a 3 |
| 3. Toca em "Conectar o WhatsApp" na tela 3 | Luvela | 1 |
| 4. Janela da Meta (Embedded Signup): entrar com o Facebook, aceitar, escolher o portfólio, informar o número, digitar o código que chega, nome de exibição | Meta | uns 6 a 8 [publicado na pesquisa 10; número exato nao confirmado até testar] |
| 5. Tela da Luvela: "Último passo: cadastre um cartão na Meta. Sem ele, a Meta para de entregar depois das 1.000 respostas grátis do mês." Botão **"Abrir a cobrança da Meta"** (abre o Billing Hub da Meta em outra aba) | Luvela e Meta | 1 + o formulário do cartão na Meta |
| 6. Volta à Luvela: "Pronto. A Meta vai cobrar as mensagens direto no seu cartão. Aqui você acompanha: Meta este mês, cerca de R$ X até agora." | Luvela | 0 |

- **Na Luvela são uns 4 a 5 toques.** O resto é da Meta e a Luvela não pode encurtar: quem cadastra o cartão na Meta é a empresa ("Each Messaging account maintains its own billing relationship, payment method, and spend limits") [publicado, Meta, *Pricing*]. Tempo total: uns 5 minutos [premissa].
- Se a conta da Meta aceita Pix ou boleto além do cartão no Brasil: **nao confirmado** (a página de preços só diz que a cobrança fica no Meta Business Suite e que contas em BRL são faturadas pelo Facebook Brasil).
- Se a Luvela consegue saber pela API se o cartão já foi cadastrado na Meta: **nao confirmado**. Se não conseguir, ela avisa pelo sinal indireto (mensagens recusadas por falta de pagamento depois das 1.000 grátis) e mostra o passo 5 de novo.
- Quem já tem conta da Meta com cartão (já usa a API) pula o passo 5.
- Trocar de modo (de "junto com a Luvela" para "direto à Meta" ou o contrário) vale na próxima renovação, pela mesma tela de mudar plano.

### 4.2 O que o checkout guarda (somando ao que o estudo de preços já lista)

- `processador` ("asaas" ou "cakto"), o ID da cobrança e da assinatura no processador, a forma (`pix_mensal`, `pix_automatico`, `cartao`, `boleto`).
- `quem_paga_meta` ("luvela" ou "empresa"), a estimativa mostrada e a versão da tabela usada.
- O texto exato do aceite (ou o hash) com data, hora e IP; o texto do cancelamento e o comprovante enviado.
- `nfse_id` e situação de cada nota.
- Nunca os dados do cartão.

---

## 5. Conexão com o resto

- **Preço:** este desenho funciona com a E1 (Meta direto, de hoje) e com a "Meta inclusa" (pesquisa 14). A única coisa que muda é a linha "Mensagens para clientes" e a escolha extra acima de 1.000 clientes.
- **Antes de ir ao ar:** CNPJ, conta no Asaas aprovada, termos e privacidade revisados pelo advogado, NFS-e testada com o contador, e o piloto medindo clientes por mês (regra do estudo de preços: a régua não vai ao site antes disso).
- **Ordem sugerida de construção [derivado]:** (1) Ajustes > Plano com cancelar e notas; (2) tela 2 com cartão e Pix todo mês no Asaas; (3) tela 1 com a régua; (4) mudar degrau com proporcional; (5) Pix Automático depois dos 6 meses de CNPJ; (6) o caminho da Meta direto quando o WhatsApp estiver ligado.

---

## 6. Fontes (todas lidas em 13/11/2026)

**Lei e governo**
- CDC, Lei 8.078/1990 (arts. 6º, 31, 39, 49, 54): https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm
- Decreto 7.962/2013 (comércio eletrônico, arts. 2º, 4º, 5º): https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2013/decreto/d7962.htm
- Decreto 11.034/2022 (SAC antigo, revogado): https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2022/decreto/D11034.htm
- Decreto 13.135/2026 (SAC novo, arts. 1º, 13, 20, 25): https://www.planalto.gov.br/ccivil_03/_Ato2023-2026/2026/decreto/d13135.htm ; análise: https://www.mattosfilho.com.br/?p=123191
- LGPD, Lei 13.709/2018 (arts. 7º, 8º, 9º): https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm
- Projetos de lei sobre renovação automática (terceiros, não são lei): https://www.diariodepernambuco.com.br/dptrends/?p=34811 ; https://www.congressoemfoco.com.br/noticia/112141/comissao-aprova-cancelamento-imediato-de-contratos-automaticos ; https://www.al.sp.gov.br/spl/2026/05/Propositura/1000688596_1000858419_Propositura.pdf
- MEI como consumidor, teoria finalista mitigada (terceiros): https://www.dizerodireito.com.br/2023/12/em-regra-o-cdc-nao-e-aplicado-para-os.html ; https://legismap.com.br/conteudos/decisoes-dos-tribunais/consumidor-pessoa-juridica-quando-as-empresas-podem-ter-a-protecao-do-cdc-stj
- Pix Automático (Resolução BCB 482/2025, 6 meses de CNPJ) e NFS-e nacional obrigatória desde 01/11/2026: fontes em `docs/PRECOS_ESTUDO.md`, conferidas lá em 13/11/2026.

**Processadores**
- Asaas, preços: https://www.asaas.com/precos-e-taxas ; blog de taxas (atualizado em 23/04/2026): https://blog.asaas.com/taxas-asaas/ ; meios e prazos: https://www.asaas.com/meios-de-pagamento ; cartão: https://www.asaas.com/cobranca-cartao ; Pix Automático na API: https://docs.asaas.com/docs/pix-automatico ; atualizar assinatura: https://docs.asaas.com/reference/update-existing-subscription
- Stripe Brasil, preços: https://stripe.com/br/pricing ; repasses no Brasil: https://support.stripe.com/questions/brazil-specific-payout-schedule-and-payment-availability ; Pix: https://docs.stripe.com/payments/pix ; Pix Automático: https://docs.stripe.com/payments/pix/pix-automatico ; portal do cliente: https://docs.stripe.com/customer-management/configure-portal e https://docs.stripe.com/customer-management ; preços por faixa: https://docs.stripe.com/subscriptions/pricing-models/tiered-pricing (lidos pela ferramenta de documentação da Stripe)
- Mercado Pago, assinaturas: https://www.mercadopago.com.br/developers/pt/docs/subscriptions/overview ; taxas: https://www.mercadopago.com.br/ferramentas-para-vender/check-out
- Pagar.me: https://pagar.me/precos/
- Cakto (lidos pela ferramenta de documentação pública da Cakto): taxas https://ajuda.cakto.com.br/pt-br/articles/72-quais-sao-as-taxas-da-plataforma-cakto ; prazos e retenção https://ajuda.cakto.com.br/pt-br/articles/8-quanto-tempo-leva-para-liberar-as-vendas-na-cakto ; recorrência https://ajuda.cakto.com.br/pt-br/articles/65-como-funciona-a-recorrencia-na-cakto ; Pix Automático https://ajuda.cakto.com.br/pt-br/articles/83-saiba-como-funciona-o-pix-automatico-na-cakto ; portal do comprador https://ajuda.cakto.com.br/pt-br/articles/151-como-ver-alterar-ou-cancelar-uma-assinatura ; API Pix Automático https://docs.cakto.com.br/api-reference/payments/create-pix-auto

**Produtos de referência**
- Conta Azul: https://contaazul.com/planos/
- Bling: https://www.bling.com.br/planos
- Nibo (não confirmado; comparativo de concorrente): https://www.planilhadefluxo.com.br/vs/nibo
- Nuvemshop: https://atendimento.nuvemshop.com.br/pt_BR/minha-conta/tudo-sobre-pagamento-de-sua-loja
- Trinks: https://negocios.trinks.com/planos/
- Booksy: https://biz.booksy.com/pt-br/precos
- Dealism: https://dealism.ai/pt/pricing
- Zaia: https://www.zaia.app/
- Fonio: https://www.fonio.ai/pt-br/planos
- Kommo: https://www.kommo.com/br/precos/compare-planos/
- Wati: https://www.wati.io/products/astra/pt-br/pricing/
- Meta One: https://about.fb.com/br/news/2026/09/apresentando-o-meta-one-um-servico-de-assinatura-com-mais-recursos-e-ia-para-criar-se-conectar-e-se-destacar/
- respond.io (como o cliente paga a Meta): https://respond.io/blog/whatsapp-pricing-change-2026 ; https://respond.io/help/organization-settings/whatsapp-fees
- Meta, preços e cobrança: https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing.md

**Telas (Mobbin, ferramenta de referência, lida em 13/11/2026)**
- Amplitude, upgrade com régua: https://mobbin.com/flows/a4e85b16-ef75-4307-8bbb-4321ddac5998
- Descript, upgrade: https://mobbin.com/flows/ab4e5781-922c-49a3-ab8f-61f970103e4f
- Optimal Workshop, upgrade: https://mobbin.com/flows/556d1694-fbc5-4041-b534-6c5461b74696
- Teachable, upgrade e cobrança: https://mobbin.com/flows/efb72f91-f139-411c-b348-bd688e598e10
- Disney+, cancelamento: https://mobbin.com/flows/07613377-f2a2-45b1-8440-c422450b41ab
- Hulu, cancelamento: https://mobbin.com/flows/c5c13c6b-f29b-423c-9b31-0f3ffe6ce392
- The New York Times, cancelamento: https://mobbin.com/flows/92722f30-6ddb-49c3-b95c-6eb151941077

**Neste repositório**
- `docs/PRECOS_ESTUDO.md`, `docs/research/05-cobrancas-pix-boletos-e-notas.md`, `docs/research/10-whatsapp-2026.md`
