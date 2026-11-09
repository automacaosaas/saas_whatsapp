# 08 · Preços e custos: planos que se pagam

> Pesquisa para a Mira · 08/11/2026 · Status: **proposta para decisão do Luiz** (nada do código foi alterado).
> Câmbio usado nas contas: **R$ 5,30 por US$ + IOF 3,5% = R$ 5,49 por US$ gasto em APIs** (justificativa na seção 1.2).
> Todos os números de token são **estimativas** para a Mira "avançada" (com playbooks, ferramentas e cérebro completo). Os números reais virão dos logs que o roteador já escreve (seção 5).

## Resumo

Com o roteamento de hoje (Opus 5.5 para o dono, Sonnet 5.5 para clientes, Fable 5.1 para carrosséis) e as franquias anunciadas na tela de Planos (1.000 e 3.000 conversas), **os planos de R$ 97 e R$ 197 dão prejuízo já no uso típico** (Pro −30%, Studio −37%) e muito mais no teto. Três decisões resolvem: (1) **modelo certo por tarefa**: Haiku 5.5 primeiro (custa 1/20 do Sonnet por token), com escada para Sonnet e Opus, e Opus 5.5 no lugar do Fable 5.1 nos carrosséis comuns; (2) **cache e lote** bem montados (hoje o cérebro da empresa nunca entra no cache e o lote dá −50%); (3) **a Meta cobrada direto da empresa**: desde 01/10/2026 cada resposta no WhatsApp além de 1.000 por número/mês custa R$ 0,035. Mantendo R$ 0 / R$ 97 / R$ 197, mas com franquias de 300 pedidos e 400 atendimentos (Pro) e 600 pedidos, 800 atendimentos e 20 carrosséis (Studio), a margem de contribuição fica em **~59% (Pro) e ~56% (Studio) no uso típico** e **~35% e ~28% no teto**; pacotes extras rendem 41–61%. A Mira segue bem abaixo do mercado (Blip GO R$ 299, RD Station Conversas R$ 989, agente da Meta ~US$ 0,04 por resposta). Rever o preço (R$ 127 / R$ 247) depois de 90 dias de uso medido.

---

## 1. O que existe hoje no mercado

### 1.1 Preço oficial dos modelos Claude (página oficial lida em 08/11/2026)

Preços em US$ por milhão de tokens (MTok). Fonte: página **Pricing** da Anthropic e o guia **Optimizing for cost and intelligence**.

| Modelo | Entrada | Gravar cache 5 min | Gravar cache 1 h | Ler cache | Saída | Lote (entrada / saída) | Observações |
|---|---:|---:|---:|---:|---:|---:|---|
| **Claude Opus 5.5** | 4,00 | 5,00 | 8,00 | 0,20 (0,05×) | 20,00 | 2,00 / 10,00 | Pensamento não desliga (só o esforço controla; padrão `medium`). Modo rápido custa 8 / 40 (não usar). |
| **Claude Sonnet 5.5** | 2,00 | 2,50 | 4,00 | 0,10 (0,05×) | 10,00 | 1,00 / 5,00 | Esforço padrão `high`. `thinking: disabled` dá erro 400. |
| **Claude Haiku 5.5** (pedido até 100 mil tokens) | 0,10 | 0,125 | 0,20 | 0,01 (0,1×) | 0,50 | 0,05 / 0,25 | **Acima de 100 mil tokens tudo custa 5×** (0,50 / 0,625 / 1,00 / 0,05 / 2,50), inclusive a saída. |
| **Claude Fable 5.1** | 10,00 | 12,50 | 20,00 | 0,25 (0,025×) | 50,00 | 5,00 / 25,00 | Exige **retenção de dados de 30 dias** (sem ZDR). Sem Priority Tier. |

O que mais entra na conta, pela documentação oficial:

- **Lote (Batch API):** 50% de desconto em todos os tokens, inclusive cache. Resposta em até 24 h, então só serve para o que ninguém está esperando (estudos, resumos noturnos, notas do mês).
- **Cache:** gravar custa 1,25× (5 min) ou 2× (1 h). Ler custa 0,05× no Opus e no Sonnet 5.5, 0,1× no Haiku 5.5 e 0,025× no Fable 5.1. Nesses modelos, **trechos com menos de 512 tokens não entram no cache** (sem erro: simplesmente não acontece). O cache vale por workspace da Anthropic, então todas as empresas da Mira podem compartilhar o mesmo prefixo fixo.
- **Contexto de 1 milhão de tokens sem acréscimo** (menos no Haiku 5.5, que tem o degrau dos 100 mil).
- **Ferramentas:** cada pedido com ferramentas soma 286 tokens de instrução (Opus, Sonnet e Haiku 5.5). Busca na web: US$ 10 por 1.000 buscas. Leitura de página (`web_fetch`): sem custo extra, só os tokens (página média ≈ 2.500 tokens).
- **Imagens e PDF:** uma imagem custa ⌈largura/28⌉ × ⌈altura/28⌉ tokens, até 4.784 tokens (lado maior 2.576 px) nos modelos atuais. Exemplo oficial: 1000×1000 px = 1.296 tokens. PDF: 1.500 a 3.000 tokens de texto por página, mais a página como imagem.
- **Tokenizador novo** (Claude 4.7 em diante): cerca de 30% mais tokens para o mesmo texto.
- **Região:** `inference_geo: "us"` custa 1,1×. Não precisamos (o padrão é global).
- **Managed Agents:** US$ 0,08 por hora de sessão mais os tokens, sem desconto de lote. Não compensa para as rotinas da Mira: o agendador próprio é mais barato.
- **Divergência encontrada:** o arquivo local da skill (`shared/models.md`) diz que ler o cache do Sonnet 5.5 custa US$ 0,20. A página oficial diz US$ 0,10 (0,05×). **Vale a página oficial**, e as contas abaixo usam US$ 0,10.

O que a Anthropic mediu (mesmo guia, números internos e direcionais):

- Sem cache, a mesma tarefa custou **3,1× a 7,3× mais** (Sonnet 5.5 em SWE-bench Pro e num agente de triagem). Loops saudáveis leem em média **84%** da entrada do cache; **abaixo de 80%, algo está quebrando o cache**.
- Ponto de partida recomendado: Opus 5.5 no esforço padrão para agentes. Para alto volume com resposta verificável, **Haiku 5.5 primeiro**: ele acertou 85% num teste de conhecimento (GPQA), contra 91% do Opus e do Sonnet, com custo por acerto de ~1/20 do Opus e ~1/10 do Sonnet.
- Sonnet 5.5 em `medium` custou 59% do `high`, com ~7 pontos a menos em código. Opus 5.5 em `low` empatou com Sonnet 5.5 em `high` (87,4% vs 87,6%), custando ~7% mais por tarefa resolvida.
- A saída custa 5× a entrada em todos esses modelos: **respostas curtas e com formato fixo economizam**.

### 1.2 Outros custos variáveis

**Transcrição de áudio.** O Claude não recebe áudio, então áudios do dono e dos clientes precisam de um serviço de transcrição antes.

| Serviço | US$ por minuto | R$ por minuto | Observações |
|---|---:|---:|---|
| OpenAI `gpt-4o-mini-transcribe` | 0,003 | 0,0165 | Página oficial. **Recomendado** (preço e qualidade em pt-BR). |
| OpenAI `gpt-transcribe` | 0,0045 | 0,0247 | Página oficial. |
| OpenAI `gpt-4o-transcribe` / `whisper-1` | 0,006 | 0,0329 | Página oficial. |
| Deepgram Nova-3 multilíngue | 0,0052 | 0,0285 | Página oficial. US$ 200 de crédito grátis. Bom para tempo real. |
| Deepgram Nova-3 monolíngue | 0,0043 | 0,0236 | Página oficial. Suporte a pt-BR **a confirmar**. |
| Groq `whisper-large-v3-turbo` | ≈0,00067 (US$ 0,04/hora) | 0,0037 | Fonte secundária que cita a página do Groq (out/2026). Cobra no mínimo 10 s por pedido. **A confirmar.** |

**WhatsApp (Meta), Brasil.** As regras mudaram muito em 2026:

| Item | Preço | Desde | Observação |
|---|---|---|---|
| Resposta livre (serviço) dentro da janela de 24 h | **1.000 grátis por número/mês**, depois **R$ 0,035** (US$ 0,0068) por mensagem entregue | 01/10/2026 | Vale para IA de terceiros e para atendente humano usando a API. A franquia não acumula. |
| Modelo (template) de utilidade: cobrança, lembrete, confirmação | R$ 0,035 | Também cobrado dentro da janela desde 01/10/2026 | Desconto por volume de até −25% (R$ 0,0263). |
| Modelo de autenticação | R$ 0,035 | — | Desconto por volume. |
| Modelo de marketing | **R$ 0,3217** | — | Sem desconto por volume. Uma fonte cita US$ 0,075 desde 01/01/2026 (divergência; vale a tabela em reais). |
| Entrada por anúncio clique-para-WhatsApp | Grátis, todas as categorias | — | A documentação oficial fala em até 7 dias; a página comercial ainda fala em 72 h (divergência). |
| **Meta Business Agent** (o agente de IA da própria Meta) | **US$ 2 por milhão de tokens**, cerca de US$ 0,04 a 0,05 por resposta | Cobrança desde 01/08/2026 | É concorrente direto do atendimento da Mira. |
| "Provedor de IA" (assistente de uso geral, tipo ChatGPT) no Brasil | Cobrança por mensagem desde 11/03/2026; o valor só aparece na tabela da Meta (**a confirmar**) | — | Em disputa no CADE, que manteve multa diária de R$ 250 mil contra a Meta (abril/2026). Um assistente da própria empresa, em que a IA é acessória, segue permitido pelas regras novas. |
| Cobrança em reais | Disponível desde 01/07/2026 (fatura da Facebook Brasil) | Migração obrigatória até 30/06/2027 | — |
| Intermediários | Twilio: **US$ 0,005 por mensagem, entrando ou saindo**, além da Meta (set/2026). Cakto revende utilidade a R$ 0,10 e marketing a R$ 0,70 (24/10/2026). | — | A API direta da Meta, que o motor antigo do repositório já usa, não tem esse acréscimo. |

**Pagamentos da assinatura da Mira** (Luiz recebendo dos clientes):

| Provedor | Cartão | Pix | Boleto | Recorrência | Custo numa venda de R$ 97 |
|---|---|---|---|---|---|
| Stripe Brasil | 3,99% + R$ 0,39 (+2% em cartão estrangeiro) | 1,19% (só por convite) | R$ 3,45 | Stripe Billing: +0,7% | Cartão: R$ 4,94 (5,1%) |
| Asaas | **a confirmar** | R$ 1,99 (R$ 0,99 nos 3 primeiros meses) | R$ 1,99 por boleto pago (a página também mostra R$ 0,99) | Cobranças recorrentes; tarifa do Pix Automático **a confirmar** | Pix: R$ 1,99 (2,1%) |
| Cakto | 4,99% + R$ 2,49 | R$ 2,49 | Desativado | Cartão, Pix e Pix Automático; saque R$ 4,59 | Pix: R$ 2,49 (2,6%); cartão: R$ 7,33 (7,6%) |
| Mercado Pago, Efí, Pagar.me | a confirmar | a confirmar | a confirmar | a confirmar | — |

O **Pix Automático** (Banco Central, desde 16/06/2025) é grátis para quem paga; quem recebe paga a tarifa do seu banco. É o melhor caminho para assinatura no Brasil.

Os boletos e Pix que a Mira mandar **para os clientes de cada empresa** saem da conta da própria empresa (Asaas, Efí, Mercado Pago ou Stripe dela, ligada por chave ou OAuth). A tarifa é da empresa, e a Mira **não deve ficar com o dinheiro no meio** (isso exigiria autorização do Banco Central; **a confirmar com advogado**).

**Hospedagem** (o staging do repositório já é Render; a página oficial não carregou, então os valores vêm de fontes de 2026 e ficam **a confirmar**): web Standard (2 GB) US$ 25, worker Starter US$ 7, Postgres Basic-1gb US$ 19, workspace Pro US$ 25 (Hobby US$ 0). Total inicial ≈ **US$ 76/mês ≈ R$ 417/mês**. Com 100 a 200 contas pagantes, isso dá de R$ 2 a R$ 4 por conta. As contas usam **R$ 4 por conta pagante**, já incluindo ~R$ 0,70 de avisos ao dono pelo WhatsApp da própria Mira (20 por mês a R$ 0,035).

**Câmbio e impostos:**

| Item | Valor | Data |
|---|---|---|
| Dólar comercial | R$ 5,2226 (PTAX R$ 5,2132) | 28/09/2026 |
| Dólar à vista | R$ 5,189 | 01/10/2026 |
| Projeção Focus para o fim de 2026 | R$ 5,20 | out/2026 |
| IOF em compra internacional no cartão | 3,5% (**a confirmar com contador**) | Decreto de 2025, restabelecido pelo STF |
| Simples Nacional, Anexo III (1ª faixa, Fator R ≥ 28%) | 6% | 2026 |
| Simples Nacional, Anexo V (1ª faixa) | 15,5% | 2026 |
| **Usado nas contas** | R$ 5,30 + IOF = **R$ 5,49/US$**; imposto **6%**; taxa de pagamento **5%** | — |

Não achei cotação de novembro de 2026; R$ 5,30 deixa folga sobre o último dado (R$ 5,19–5,22). Tributos sobre importação de serviço (PIS/COFINS-Importação, ISS, CIDE, IRRF) ao pagar Anthropic e OpenAI: **a confirmar com contador**.

### 1.3 Concorrentes e referências de preço no Brasil

**Atendimento e automação com IA no WhatsApp:**

| Produto | Preço de entrada | O que inclui | Mensagens da Meta | Data do dado |
|---|---|---|---|---|
| Blip GO (Blip, vendido também pela Claro) | **R$ 299/mês** (os termos da Claro mostram R$ 179,90 a R$ 399,90) | IA + 100 disparos/mês (R$ 0,60 cada disparo extra); roda no app WhatsApp Business | Não informado | 23/09/2026 |
| Zenvia Specialist | R$ 600/mês + pacote de canal de R$ 100 a 2.000/mês + ativação de R$ 649 | 10 usuários, 5 bots, IA generativa | À parte (templates de R$ 0,47 a 0,55) | 23/09/2026 |
| RD Station Conversas Basic | **R$ 989/mês** no anual (R$ 1.099 no mensal) | 500 clientes atendidos/mês, 1 número, IA | À parte (créditos, mínimo R$ 300) | 23/09/2026 |
| VTEX CX (Weni) | **R$ 1,90 por conversa** a partir de 1.000/mês; R$ 1,50 a partir de 10 mil; R$ 1,20 a partir de 50 mil | IA incluída; conversa = uma sessão | Não informado | 23/09/2026 |
| Kommo | US$ 20/usuário/mês (Básico); US$ 30 (Avançado, até 3 agentes de IA); US$ 45 (Pro) | CRM + WhatsApp | Pagas direto à Meta | 23/09/2026 |
| Wati | US$ 39–49 (Growth); US$ 79–99 (Pro); IA Astra +US$ 99 | — | À parte | 26/10/2026 |
| ManyChat Pro | US$ 29/mês | 2.500 contatos; IA a partir do Pro | À parte | 23/09/2026 |
| Respond.io | US$ 79 (Starter); US$ 159 (Growth, com agentes) | — | Repassadas sem acréscimo | 23/09/2026 |
| Zaia | R$ 249/mês (5.000 créditos); R$ 490; R$ 990 | Agentes de IA; aceita chave própria do modelo | À parte | Listagem de terceiro, data incerta (**a confirmar**) |
| **Meta Business Agent** | **US$ 2 por milhão de tokens** (~US$ 0,04 por resposta; conversa simples US$ 0,16 a 0,20; complexa US$ 0,40 a 0,50) | Agente da própria Meta | Entrega incluída | 02/07/2026 |
| Meta Business AI (dentro do app WhatsApp Business) | Preço não informado | Responde 24 h com catálogo, horários e perguntas frequentes | — | Chegou ao Brasil em 24/02/2026 |
| Intercom Fin (referência internacional) | A partir de US$ 0,99 por resolução | — | — | 08/11/2026 |

**Conteúdo e redes sociais:** mLabs **R$ 29,90/mês por marca** (equivalente mensal no anual via Pix); Canva Pro **R$ 35/mês ou R$ 290/ano** (duas fontes secundárias de 2026; a página oficial bloqueou, **a confirmar**); Predis.ai **US$ 19/mês** (1.300 créditos, 1 marca), US$ 40 (Rise) e US$ 212 (Enterprise+), com geração de carrosséis.

**Gestão e financeiro:** Conta Azul **a partir de R$ 159,90/mês** (plano Essencial para MEI; a página oficial veio embaralhada, **a confirmar**); Asaas sem mensalidade, cobrando por cobrança paga.

**O que isso diz:** quem vende só atendimento com IA cobra de R$ 250 a R$ 1.000 por mês, ou de R$ 1,20 a R$ 1,90 por conversa. Ferramentas de conteúdo custam R$ 30 a 35. A Mira junta atendimento, cobranças, notas, cérebro e conteúdo por R$ 97 a R$ 197: o preço está **abaixo** do mercado, não acima. A ameaça real é a IA grátis ou barata da própria Meta, então a Mira precisa ganhar no que a Meta não faz: integrar com o sistema da empresa, cuidar do financeiro e das rotinas, e estudar o negócio.

### 1.4 O que o repositório faz hoje (e quanto isso custaria)

- **Roteador** (`app/services/business/ai_router.py`, com modelos e esforços em `app/core/config.py`): `watch` usa Haiku 5.5 em `low`; `customer_reply`, Sonnet 5.5 em `low`; `owner_chat` e `site_read`, Opus 5.5 em `medium`; `carousel`, Fable 5.1 em `medium` (volta para o Opus se a organização não tiver a retenção de 30 dias). `MAX_TOKENS = 16000` em todas as tarefas.
- **Cache hoje quase não acontece.** A parte fixa do prompt tem o ponto de cache, mas os prompts medidos têm MIRA_SYSTEM 2.754 caracteres, CREATIVE_SYSTEM 1.348, REPLY_SYSTEM 970, SITE_SYSTEM 795 e BRIEF_SYSTEM 669. Fora o MIRA_SYSTEM, todos devem ficar **abaixo dos 512 tokens mínimos**, então o `cache_control` não faz nada (dá para confirmar no log: `cache_write_tokens=0`). Pior: o **cérebro da empresa vem depois do ponto de cache** e é pago cheio em toda resposta a cliente, em todo carrossel e em todo resumo. Só o `owner_chat` tem o cache automático no fim do pedido.
- **Os limites atuais são por hora ou por dia** (`app/api/business.py`, `assist.py`, `carousels.py`): 40 conversas do dono por hora, 60 sugestões de resposta por hora, 20 carrosséis por dia e 10 leituras de site por dia. Servem contra abuso, mas não protegem a margem. No limite, **uma única conta poderia gastar ~R$ 10 mil/mês de IA**: 28.800 turnos de Opus (≈ R$ 6.379), 43.200 respostas de Sonnet (≈ R$ 2.635), 600 carrosséis de Fable (≈ R$ 806) e 300 leituras de Opus (≈ R$ 265). Além disso, esses contadores ficam na memória do servidor e zeram quando ele reinicia.
- **Planos:** R$ 97 com 1.000 conversas e R$ 197 com 3.000 conversas aparecem em `web/src/config.ts` e `web/src/pages/Plans.tsx`, mas "conversa" não está definida nem é contada em lugar nenhum.
- **Motor antigo de lembretes** (`app/services/whatsapp_service.py`): usa a **API Cloud da Meta direto** (`graph.facebook.com`, v20.0), com modo simulado, envio de template (`WHATSAPP_TEMPLATE_REMINDER_NAME`, `pt_BR`) e janela de 24 h configurável. Dá para reaproveitar e não tem taxa de intermediário.
- O roteador **já registra no log** tokens de entrada, saída e cache de cada chamada. Isso é a base da medição, mas não vai para o banco.

---

## 2. Opções comparadas

Margem de contribuição = (preço − imposto 6% − taxa de pagamento 5% − infra R$ 4 − IA e transcrição) ÷ preço. O uso de cada cenário está na seção 4.3.

| Opção | Como funciona | Simples para o dono? | Margem no uso típico (Pro / Studio) | Margem no teto (Pro / Studio) | Risco | Veredito |
|---|---|---|---|---|---|---|
| **A. Manter como está** | R$ 97 / 197, Opus no dono, Sonnet nos clientes, Fable nos carrosséis, 1.000 / 3.000 conversas | Sim | −30% / −37% | −142% / −156% (com as franquias de 1.000 / 3.000 conversas: −418% / −624%) | Altíssimo | **Não** |
| **B. Roteado, franquias recalibradas, Meta paga pela empresa** (R$ 97 / 197) | Haiku → Sonnet → Opus; Opus nos carrosséis e Fable só no "capricho máximo"; Pro 300 pedidos + 400 atendimentos; Studio 600 + 800 + 20 carrosséis | Sim (3 medidores) | **59% / 56%** | **35% / 28%** | Médio (câmbio e uso pesado) | **Sim, para lançar** |
| B'. Igual à B com o roteamento afinado depois da avaliação (70/25/5 no dono, 95/5 nos clientes) | — | Sim | 65% / 62% | 47% / 40% | Médio | Meta para os 90 dias |
| **C. Igual à B com preço maior** (R$ 127 / 247) | Mesmas franquias | Sim | 66% / 63% | 47% / 40% | Menor; preço acima do que já foi mostrado | Depois de 90 dias de dados |
| **D. Só por uso (créditos)** | Ex.: R$ 0,15 por atendimento, R$ 0,10 por pedido | Não (o dono não entende "créditos") | Alta | Alta | Baixo para a Mira, alto para a conversão | Só para os extras |
| **E. Plano de entrada sem WhatsApp** (R$ 47, para MEI) | Assistente do dono: lembretes, notas, cobranças e cérebro | Sim | 51% | 25% | Baixo | Avaliar (vira 4º plano) |

---

## 3. Recomendação para a Mira

### 3.1 Planos

| | **Grátis** | **Pro** | **Studio** |
|---|---|---|---|
| Preço | R$ 0 | **R$ 97/mês** · R$ 970/ano (2 meses grátis) | **R$ 197/mês** · R$ 1.970/ano |
| Para quem | Conhecer a Mira | A Mira cuidando da empresa | Tudo do Pro, mais aparecer nas redes |
| Pedidos à Mira (texto ou áudio) | 30/mês | **300/mês** | **600/mês** |
| Atendimentos no WhatsApp feitos pela Mira¹ | Demonstração | **400/mês** | **800/mês** |
| Carrosséis (Criar), com logo, cores e serviços da empresa | Exemplo | — | **20/mês**, até 5 em "capricho máximo" |
| Notas fiscais lidas | — | 100/mês | 200/mês |
| Áudio do dono transcrito | 10 min | 60 min | 120 min |
| Leituras do site | 1/mês | 4/mês | 6/mês |
| A Mira de olho (vigia) | Resumo + estudo leve semanal | Estudo diário + revisão semanal a fundo | Igual ao Pro |
| Rotinas (cobranças, lembretes, confirmações) | — | Sim, uso justo | Sim, uso justo |
| Números de WhatsApp | — | 1 | 1 (+R$ 29/mês por número extra) |
| Mensagens da Meta | — | Pagas pela empresa direto à Meta; a Mira mostra a estimativa do mês | Igual ao Pro |
| IA por trás | Haiku 5.5 (Sonnet 5.5 só para montar o cérebro) | Haiku → Sonnet → Opus 5.5, conforme a tarefa | Igual ao Pro, mais Opus 5.5 e Fable 5.1 no Criar |

¹ **Atendimento** = uma conversa com um cliente dentro de 24 h, com até 30 respostas da Mira. Passou disso, conta como um novo atendimento. É a unidade que o dono entende; "token" e "mensagem" nunca aparecem para ele.

Recomendações extras:
- Oferecer **teste do Pro por 7 dias** (até 50 atendimentos). Custa cerca de R$ 5 por teste.
- Dar **preço de fundador** travado por 12 meses aos primeiros clientes. Depois, subir para novos clientes (opção C) se os dados confirmarem.
- Na tela de Planos, mostrar só **3 medidores**: atendimentos, pedidos e carrosséis. O resto fica em "uso justo", com limites internos.

### 3.2 Pacotes extras e o que acontece no limite

Pacotes só entram com o "ok" do dono, nunca de forma automática.

| Pacote | Preço | Custo estimado | Margem de contribuição |
|---|---:|---:|---:|
| +500 atendimentos | R$ 69 | R$ 28,60 | 48% |
| +1.000 atendimentos | R$ 119 | R$ 57,20 | 41% |
| +100 pedidos à Mira | R$ 19 | R$ 6,54 | 55% |
| +10 carrosséis (Opus 5.5) | R$ 29 | R$ 8,06 | 61% |
| +5 carrosséis "capricho máximo" (Fable 5.1) | R$ 29 | R$ 10,08 | 54% |
| Número extra de WhatsApp | R$ 29/mês | ~R$ 1 de infra (e o número ganha sua própria franquia de 1.000 respostas grátis da Meta) | ~85% (**a confirmar**) |

O que acontece quando a franquia acaba:
- **Em 80%**, a Mira avisa com um aviso novo no vigia ("Já usamos 80% dos atendimentos do mês").
- **Em 100% dos atendimentos**, a Mira **nunca deixa o cliente sem resposta**. Ela segue em "modo econômico" (só Haiku, respostas curtas) por mais 10% e pergunta ao dono se ele quer um pacote. Depois disso, responde com uma mensagem fixa ("Recebi sua mensagem! Já já alguém da equipe te responde") e passa a conversa para a pessoa.
- **Em 100% dos pedidos ou carrosséis**, a Mira explica com gentileza e oferece o pacote. O que é urgente (por exemplo, cobranças agendadas) continua rodando.

### 3.3 O modelo certo para cada tarefa

| Tarefa | Modelo padrão | Escala para | Esforço | Teto de `max_tokens`² | Lote? | Cache |
|---|---|---|---|---:|---|---|
| Triagem (o que o dono ou o cliente quer) | Haiku 5.5 | — | low | 500 | Não | Prefixo global |
| Pedido simples do dono (consultar, lembrar, status) | Haiku 5.5 | Sonnet 5.5 | low | 4.000 | Não | Global → empresa → conversa |
| Pedido normal do dono (cadastrar cobrança, montar rotina) | Sonnet 5.5 | Opus 5.5 | medium (testar low) | 8.000 | Não | Igual |
| "Pensar a fundo" (análise do mês, plano, integrar o sistema da empresa) | Opus 5.5 | — | medium (testar low) | 16.000 | Não | Igual |
| Resposta a cliente no WhatsApp | **Haiku 5.5** | Sonnet 5.5 (pedido complexo, reclamação, baixa confiança) | low | 2.000 | Não | Global → empresa (cache de 1 h no horário comercial se as mensagens chegarem a cada 5–60 min) |
| Resumo do vigia | Haiku 5.5 | — | low | 500 | Não | — |
| Estudo diário da empresa | Haiku 5.5 | — | low | 4.000 | **Sim** | — |
| Revisão semanal a fundo (pontos críticos, próximos passos) | Opus 5.5 | — | medium | 16.000 | **Sim** | — |
| Leitura do site | Sonnet 5.5 (Haiku extrai página por página) | Opus 5.5 na síntese do estudo inicial | medium | 8.000 | Estudo inicial em lote | — |
| Leitura de nota fiscal | XML: sem IA. Foto ou PDF: Haiku 5.5 | Sonnet 5.5 se a conferência falhar (CNPJ, chave de 44 dígitos, soma) | low | 2.000 | Lote no fechamento do mês | — |
| Carrossel | **Opus 5.5** | Fable 5.1 só no "capricho máximo" | medium | 16.000 | Não | — |
| Rede Mira (aprender com todas as empresas, dados anonimizados) | Haiku 5.5 em lote + Opus 5.5 semanal | — | — | — | Sim | — |
| Transcrição | `gpt-4o-mini-transcribe` (OpenAI) | — | — | — | — | — |

² O `max_tokens` é só um **teto de segurança** contra custo descontrolado, não um ajuste de qualidade. O pensamento conta dentro dele, e `stop_reason: "max_tokens"` deve ser tratado como falha, sem repetir com o mesmo teto. Trocar de modelo no meio de uma conversa recomeça o cache (o cache é por modelo), por isso a escada deve trocar entre pedidos, passando um resumo curto, e não a cada mensagem.

### 3.4 Regras de proteção (guardrails)

1. **Franquias mensais no banco** (Postgres), por conta e por métrica, com incremento atômico. Os limites por hora continuam, mas só contra abuso.
2. **Alarme interno de custo**: se o custo de IA de uma conta passar de 50% do preço do plano no mês, a equipe é avisada. A 100%, a conta passa para "modo econômico" (só Haiku), e isso fica registrado.
3. **Por atendimento**: no máximo 30 respostas da Mira em 24 h, detecção de robô conversando com robô e resposta curta por padrão.
4. **Entradas com tamanho limitado**: áudio de até 3 min por mensagem, imagem reduzida para ~1.600 px no lado maior (≈2.500 tokens em vez de 4.784), nota de até 10 páginas e `web_fetch` com no máximo 3 páginas de 20 mil tokens (já existe).
5. **Haiku sempre abaixo de 100 mil tokens por pedido** (acima disso, tudo custa 5×): compactar o histórico antes.
6. **Esforço fixo por rota** (mudar o esforço entre pedidos derruba o cache) e prefixo determinístico (nada de data ou ID no prompt de sistema).
7. **Limite de gasto no Console da Anthropic** por workspace (produção e testes separados) como último freio.
8. **Plano Grátis**: só Haiku 5.5, 30 pedidos por mês, sem WhatsApp, estudo inicial com Sonnet (R$ 0,60) em vez de Opus (R$ 1,15), e limite de contas por IP ou telefone.

### 3.5 Por que assim

- **O cliente final paga a conta errada hoje.** Responder clientes com Sonnet custa R$ 0,37 por atendimento; com Haiku primeiro, R$ 0,057 (−84%). É a maior alavanca do plano Pro.
- **Opus continua presente onde faz diferença** (planejar, analisar, a revisão semanal, a síntese do cérebro), o que cumpre o "melhor modelo para cada tarefa" do Luiz sem pagar Opus para dizer "bom dia".
- **Fable 5.1 é 2,5× o Opus 5.5** por carrossel (R$ 2,02 contra R$ 0,81) e exige retenção de 30 dias. A própria Anthropic mostra Opus 5.5 empatando com Fable 5.1 por ~1/5 do custo em tarefas de agente. Fica como diferencial do Studio, com limite.
- **A Meta não pode estar no preço fixo.** Com 400 atendimentos, a Meta cobraria R$ 49/mês (metade do Pro). Pagando direto, a empresa vê o custo real (zero até ~160 atendimentos/mês por número), e a Mira não corre risco de crédito nem de mudança de tabela.
- **Os preços de R$ 97 e R$ 197 já são competitivos** (Blip GO R$ 299, Zaia R$ 249, RD R$ 989). Com as franquias certas, eles se pagam. Subir antes de ter dados reais seria chute.

---

## 4. A conta

### 4.1 Tokens estimados por tarefa

| Tarefa | Por chamada (estimativa) | Chamadas |
|---|---|---|
| Pedido do dono (turno) | Lê 15.000 do cache (instruções e playbook 8.000 + cérebro 4.000 + histórico 3.000), grava 1.200, 300 novos sem cache, 900 de saída (inclui pensamento). 20% dos turnos começam frios (lê 8.000 e grava 4.300). | 1 + 0,5 de continuação com ferramenta (lê 16.000, grava 800, 600 de saída) |
| Resposta a cliente | Lê 7.700 (instruções 4.000 + 60% do cérebro de 5.000 + 70% do histórico de 1.000), grava 2.400, 250 de saída | 1,2 por resposta; 6 respostas por atendimento |
| Áudio do cliente | 25% dos atendimentos têm um áudio de 40 s | — |
| Leitura do site (3 páginas) | 1.500 sem cache, 18.000 gravados (as páginas), 25.000 relidos, 3.000 de saída | Laço com ferramenta |
| Estudo inicial da empresa | 20 páginas × (6.000 de entrada / 600 de saída) no Haiku em lote, mais síntese no Opus (30.000 / 4.000) | Uma vez por conta |
| Resumo do vigia | 1.000 / 150 | Até 4 por dia |
| Estudo diário (lote) | 25.000 / 2.500 | 30 por mês |
| Revisão semanal (lote, Opus) | 25.000 / 2.500 | 4,33 por mês |
| Nota em foto ou PDF (1 página) | 5.500 / 600 | 85% no Haiku, 15% no Sonnet |
| Nota em XML | 1.500 / 200 (só para classificar) | — |
| Carrossel (7 lâminas) | 4.500 / 4.000 por geração | 1,5 geração por carrossel |

### 4.2 Custo por tarefa e por modelo (R$, a R$ 5,49 por US$)

| Tarefa | Haiku 5.5 | Sonnet 5.5 | Opus 5.5 | Fable 5.1 | Escolha recomendada |
|---|---:|---:|---:|---:|---|
| Pedido do dono | 0,0061 | 0,1108 | 0,2215 | — | Escada 60/32/8 (+15% pelas trocas): **0,0654** (afinada 70/25/5: 0,0495) |
| Resposta a cliente | 0,0033 | 0,0610 | 0,1220 | — | — |
| Atendimento (6 respostas) | 0,0198 | 0,3661 | 0,7322 | — | 90% Haiku / 10% Sonnet + áudio: **0,0572** (95/5: 0,0399) |
| Leitura do site | 0,023 | 0,442 | 0,883 | — | Sonnet: **0,442** |
| Estudo inicial da empresa | — | — | — | — | Haiku em lote + síntese Opus: **1,15** (no Grátis, síntese Sonnet: 0,60) |
| Resumo do vigia | 0,001 | — | — | — | Haiku |
| Estudo diário (lote) | 0,010 | — | — | — | Haiku |
| Revisão semanal (lote) | — | — | 0,411 | — | Opus |
| Vigia completo por mês | — | — | — | — | Pago: **2,21**; Grátis: **0,16** |
| Nota (foto ou PDF) | 0,0047 | 0,0933 | — | — | 85/15: 0,018; mistura com 30% de XML: **0,013** |
| Carrossel (1,5 geração) | — | 0,403 | **0,806** | 2,016 | 75% Opus / 25% Fable: **1,109** |
| Transcrição por minuto | — | — | — | — | `gpt-4o-mini-transcribe`: **0,0165** |

Em dólar, para conferir: pedido no Opus US$ 0,040; resposta no Haiku US$ 0,0006; resposta no Sonnet US$ 0,011; carrossel por geração US$ 0,245 no Fable e US$ 0,098 no Opus. O agente da própria Meta custa ~US$ 0,04 por resposta.

### 4.3 Margem por plano: leve, típico e pesado

Uso de cada cenário:
- **Grátis:** leve com 10 pedidos; típico com 20 pedidos, 5 min de áudio e 1 leitura do site; teto com 30 pedidos, 10 min e 1 leitura.
- **Pro:** leve com 50 pedidos, 10 min, 60 atendimentos, 1 leitura e 10 notas; típico com 150 / 30 / 200 / 2 / 40; teto com 300 / 60 / 400 / 4 / 100.
- **Studio:** leve com 100 pedidos, 20 min, 150 atendimentos, 2 leituras, 20 notas e 5 carrosséis; típico com 300 / 60 / 400 / 3 / 80 / 12; teto com 600 / 120 / 800 / 6 / 200 / 20.

**Cenário recomendado** (escada 60/32/8 no dono, 90/10 nos clientes, carrosséis 75% Opus e 25% Fable). Valores em R$ por mês por conta:

| Plano | Uso | Pedidos | Atendimentos | Áudio | Site | Notas | Vigia | Carrosséis | **IA total** | Imposto + taxa | Infra | **Sobra** | **Margem** |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Grátis | leve | 0,06 | — | — | — | — | 0,16 | — | 0,22 | — | 1,00 | −1,22 | — |
| Grátis | típico | 0,12 | — | 0,08 | 0,44 | — | 0,16 | — | 0,81 | — | 1,00 | −1,81 | — |
| Grátis | teto | 0,18 | — | 0,16 | 0,44 | — | 0,16 | — | 0,95 | — | 1,00 | −1,95 | — |
| Pro R$ 97 | leve | 3,27 | 3,43 | 0,16 | 0,44 | 0,13 | 2,21 | — | 9,64 | 10,67 | 4,00 | 72,69 | **75%** |
| Pro R$ 97 | típico | 9,80 | 11,44 | 0,49 | 0,88 | 0,52 | 2,21 | — | 25,35 | 10,67 | 4,00 | 56,98 | **59%** |
| Pro R$ 97 | teto | 19,61 | 22,88 | 0,99 | 1,77 | 1,30 | 2,21 | — | 48,75 | 10,67 | 4,00 | 33,58 | **35%** |
| Studio R$ 197 | leve | 6,54 | 8,58 | 0,33 | 0,88 | 0,26 | 2,21 | 5,54 | 24,34 | 21,67 | 4,00 | 146,99 | **75%** |
| Studio R$ 197 | típico | 19,61 | 22,88 | 0,99 | 1,32 | 1,04 | 2,21 | 13,31 | 61,35 | 21,67 | 4,00 | 109,98 | **56%** |
| Studio R$ 197 | teto | 39,22 | 45,76 | 1,97 | 2,65 | 2,60 | 2,21 | 22,18 | 116,58 | 21,67 | 4,00 | 54,75 | **28%** |

**Mesmo uso com o roteamento de hoje do repositório** (Opus no dono, Sonnet nos clientes, Fable nos carrosséis):

| Plano | Leve | Típico | Teto |
|---|---:|---:|---:|
| Pro R$ 97 | IA R$ 36,15 → margem 48% | IA R$ 111,10 → **−30%** | IA R$ 220,25 → **−142%** |
| Studio R$ 197 | IA R$ 91,24 → margem 41% | IA R$ 243,74 → **−37%** | IA R$ 477,74 → **−156%** |

Nas franquias anunciadas hoje (Pro com 1.000 conversas e Studio com 3.000), o custo de IA no teto seria de R$ 488 (Pro) e R$ 1.402 (Studio) com o roteamento atual. Mesmo roteado, daria R$ 98 e R$ 281: **as franquias de 1.000 e 3.000 não cabem nos preços de R$ 97 e R$ 197**.

**Cenário afinado depois da avaliação** (70/25/5 no dono, 95/5 nos clientes): Pro 77% / 65% / 47% e Studio 77% / 62% / 40% (leve / típico / teto).

**Grátis:** cerca de R$ 1,81 por conta ativa por mês, mais R$ 0,60 do estudo inicial. Com 100 contas grátis ativas, são ~R$ 180 por mês, coberto por 3 a 4 clientes Pro.

### 4.4 Sensibilidade: câmbio e imposto (cenário recomendado)

| Plano / uso | Dólar R$ 5,00 | R$ 5,30 (base) | R$ 6,00 | R$ 6,50 |
|---|---|---|---|---|
| Pro típico (Simples 6% / Anexo V 15,5%) | 60% / 51% | 59% / 49% | 55% / 46% | 53% / 43% |
| Pro teto | 37% / 28% | 35% / 25% | 28% / 18% | 23% / 14% |
| Studio típico | 58% / 48% | 56% / 46% | 52% / 42% | 49% / 39% |
| Studio teto | 31% / 22% | 28% / 18% | 20% / 10% | 14% / 5% |

Leitura: com dólar a R$ 6,50 e imposto do Anexo V, o teto do Studio quase zera. Por isso: (a) Fator R ≥ 28% (pró-labore) para ficar no Anexo III; (b) revisão de preço com cláusula de reajuste anual; (c) afinar o roteamento nos primeiros 90 dias.

### 4.5 O que fica com a empresa: mensagens da Meta (repasse, não entra no preço da Mira)

| Uso | Respostas no mês | Grátis (1.000/número) | Cobradas | **Custo da empresa com a Meta** |
|---|---:|---:|---:|---:|
| Pro leve (60 atendimentos) | 360 | 360 | 0 | R$ 0,00 |
| Pro típico (200) | 1.200 | 1.000 | 200 | **R$ 7,00** |
| Pro teto (400) | 2.400 | 1.000 | 1.400 | **R$ 49,00** |
| Studio típico (400) | 2.400 | 1.000 | 1.400 | R$ 49,00 |
| Studio teto (800) | 4.800 | 1.000 | 3.800 | R$ 133,00 |
| Cobranças: 100 clientes × 2 lembretes (utilidade) | 200 | — | 200 | R$ 7,00 |
| Campanha de marketing para 500 contatos | 500 | — | 500 | R$ 160,85 |

Dica de produto: a Mira deve responder **em menos mensagens, mais completas** (juntar confirmações), porque cada resposta acima da franquia custa R$ 0,035 para a empresa.

### 4.6 Taxa de pagamento por assinatura

| Plano | Stripe (cartão + Billing) | Asaas Pix | Cakto Pix | Cakto cartão |
|---|---:|---:|---:|---:|
| R$ 97 | R$ 4,94 (5,1%) | R$ 1,99 (2,1%) | R$ 2,49 (2,6%) | R$ 7,33 (7,6%) |
| R$ 197 | R$ 9,63 (4,9%) | R$ 1,99 (1,0%) | R$ 2,49 (1,3%) | R$ 12,32 (6,3%) |

As contas usam 5% como média conservadora. Incentivar o Pix Automático no checkout aumenta a margem em 2 a 3 pontos.

### 4.7 Ponto de equilíbrio

- Infra fixa inicial ≈ **R$ 417/mês** (Render, seção 1.2): **8 clientes Pro** no uso típico pagam a infra (R$ 56,98 de sobra cada).
- Com 70% Pro e 30% Studio, a sobra média é de ~R$ 72,90 por cliente.
- Os outros custos fixos do Luiz (contador, domínio, e-mail, ferramentas, jurídico) **precisam ser preenchidos por ele**: cada R$ 1.000 fixos pedem ~14 clientes nesse mix.

### 4.8 Alavancas de economia (o que cada uma rende)

| Alavanca | Onde | Efeito medido na nossa conta | Base |
|---|---|---|---|
| Haiku primeiro, com escada | Respostas a clientes | R$ 0,366 → R$ 0,057 por atendimento (−84%) | Preços oficiais |
| Escada Haiku → Sonnet → Opus | Pedidos do dono | R$ 0,222 → R$ 0,065 por pedido (−70%) | Preços oficiais |
| Opus no lugar do Fable (exceto "capricho") | Carrosséis | R$ 2,02 → R$ 0,81 (−60%) | Preços oficiais |
| Cérebro dentro do cache | Respostas a clientes | Por chamada: Sonnet −59%, Haiku −56% | Cache 0,05× / 0,1× |
| Lote (Batch) | Estudos, revisão, notas do mês | −50% (revisão semanal R$ 0,82 → R$ 0,41) | Preços oficiais |
| Esforço explícito e menor quando der | Todas | Sonnet `medium` = 59% do custo do `high` (código) | Guia de custo |
| Formato de saída fixo e curto | Respostas e resumos | A saída custa 5× a entrada | Guia de custo |
| Reduzir imagens | Notas | 4.784 → ~2.500 tokens (−48%) | Visão |
| XML em vez de foto | Notas | R$ 0,018 → R$ 0,0014 (−92%) | — |
| Transcrição mais barata | Áudios | R$ 0,0329 → R$ 0,0165/min (−50%); Groq R$ 0,0037 (a confirmar) | Preços oficiais |
| Meta direto, sem intermediário | WhatsApp | A Twilio somaria US$ 0,005 por mensagem: ~R$ 0,33 por atendimento, mais que a própria IA | Twilio |
| Uma franquia da Meta por número | WhatsApp | 1.000 respostas grátis por número/mês | Meta |

---

## 5. Como implementar na Mira

### Fase 1: medir e proteger (antes de cobrar)

1. **Tabela de preços versionada**: novo `app/services/business/pricing.py` com `PRICES_AS_OF = "2026-11-08"` e os preços por modelo da seção 1.1 (entrada, gravar 5 min, gravar 1 h, ler cache, saída, fator de lote, degrau de 100 mil do Haiku). Função `cost_usd(usage, model, batch)`.
2. **Registro de uso por chamada**: novo `app/models/ai_usage.py` e migração Alembic `0024_usage_metering.py` com `id`, `account_id`, `task`, `tier`, `model`, `served_by`, `request_id`, `input_tokens`, `cache_read_tokens`, `cache_write_5m_tokens`, `cache_write_1h_tokens`, `output_tokens`, `web_search_requests`, `batch`, `cost_usd_micros`, `created_at`, com índice em (`account_id`, `created_at`). Em `ai_router.py`, `run_structured(..., account_id=...)` e `_log_call` passam a gravar a linha (o log continua).
3. **Franquias mensais**: `app/models/usage_counter.py` (`account_id`, `period` "AAAA-MM", `metric`, `used`; chave primária nos três primeiros) e `app/services/business/quota.py` com `consume(account, metric, n)` atômico (`UPDATE ... SET used = used + n WHERE used + n <= limite`) e mensagens em pt-BR. Os limites ficam em `PLAN_LIMITS` em `app/services/business/plans.py`. Os contadores de `app/core/rate_limit.py` ficam só contra abuso, porque estão na memória e zeram quando o servidor reinicia.
4. **Atendimento contado**: `app/models/customer_session.py` (`account_id`, contato, `opened_at`, `last_message_at`, `ai_replies`) para contar um atendimento por cliente a cada 24 h, com teto de 30 respostas.
5. **Roteador**: novas tarefas `triage`, `customer_reply` com escada (`ai_model_reply_escalation`), `owner_chat` com níveis simples, normal e a fundo, `invoice_read`, `daily_study`, `weekly_review`, `carousel` (Opus) e `carousel_premium` (Fable). Teto de `max_tokens` e esforço por tarefa no lugar do `MAX_TOKENS = 16000` único. Tudo atrás de variáveis em `app/core/config.py` para voltar atrás sem deploy.
6. **Cache certo**: em `request_kwargs`, montar global → empresa → conversa. O cérebro vira um segundo bloco de sistema com o próprio `cache_control`, inclusive em `customer_reply`, `carousel` e `watch`. Opção de cache de 1 h no `customer_reply` no horário comercial. Conferir nos logs que `cache_read_tokens` domina e mirar ≥ 80% da entrada lida do cache.
7. **Avisos de uso**: novas regras em `app/services/business/watch.py` para 80% e 100% de cada medidor.

### Fase 2: mostrar e cobrar

8. **API**: `GET /api/plans` (planos, preços, limites e pacotes, como fonte única; `web/src/config.ts` deixa de ter números fixos), `GET /api/usage` (medidores do mês e estimativa da Meta), `POST /api/addons` (compra de pacote com confirmação explícita) e `POST /webhook/billing` (eventos do provedor de pagamento: ativar, falhar, período de tolerância). Novos `app/api/usage.py` e `app/api/billing.py`; em `app/models/account.py`, `billing_status`, `period_start` e `addons`.
9. **Telas**: `web/src/pages/Plans.tsx` com os limites novos, chave mensal/anual e pacotes; cartão "Seu uso este mês" com 3 medidores em `web/src/pages/Home.tsx`; em `web/src/pages/Connectors.tsx`, o WhatsApp mostra "quanto a Meta deve cobrar este mês"; tipos em `web/src/lib/types.ts` e chamadas em `web/src/lib/api.ts`.
10. **WhatsApp com a conta da empresa**: cadastro incorporado da Meta (Embedded Signup), em que a empresa usa a própria conta do WhatsApp Business e o próprio cartão na Meta. Reaproveitar `app/services/whatsapp_service.py` (API direta, templates, janela de 24 h).
11. **Assinatura da Mira**: integrar um provedor (Asaas, Stripe ou Cakto; decisão do Luiz) com Pix Automático e cartão, e emissão de NFS-e.

### Fase 3: tarefas novas com custo controlado

12. **Lotes**: novo `app/services/business/batch_jobs.py`, chamado por `app/services/scheduler_service.py`, para enviar à noite os estudos diários (Haiku) e a revisão semanal (Opus) e buscar os resultados.
13. **Transcrição**: novo `app/services/business/transcription.py` (`STT_PROVIDER=openai|groq|deepgram`, `OPENAI_API_KEY`), medindo a duração do áudio e limitando a 3 min por áudio. Converter OGG do WhatsApp se o provedor pedir (**a confirmar**).
14. **Notas fiscais**: `app/api/invoices.py` com XML lido sem IA e foto/PDF no Haiku com conferência (dígito do CNPJ, chave de 44 dígitos, soma dos itens) e escada para o Sonnet.

### Fase 4: afinar com dados

15. **Avaliações pequenas** (20 a 30 casos reais cada), seguindo o guia de avaliação da skill `claude-api`: respostas a clientes (Haiku vs Sonnet), pedidos do dono (Sonnet `medium` vs Opus `low`/`medium`) e carrosséis (Opus vs Fable). Usam a API de verdade, então **precisam de orçamento aprovado pelo Luiz** antes de rodar.
16. **Relatório de custo**: `scripts/cost_report.py` com custo por conta, por plano e por tarefa e taxa de leitura do cache. Alarme quando uma conta passar de 50% do preço do plano.
17. **Rever preço com 90 dias de dados**: decidir entre a opção B, B' ou C e atualizar `docs/MIRA_PRODUCT.md` §4 (roteamento) e §5 (planos).

---

## 6. Custos e riscos

| Risco | Impacto | Como reduzir |
|---|---|---|
| **Câmbio**: a IA é cobrada em dólar | Com R$ 6,50, o teto do Studio cai para 14% (5% no Anexo V) | Folga de margem, reajuste anual no contrato, afinar o roteamento |
| **Meta muda regras e preços** (2026 teve três mudanças) | Respostas cobradas desde 01/10/2026; a franquia de 1.000 pode mudar | Meta paga direto pela empresa; estimativa visível na tela |
| **A Mira ser tratada como "provedor de IA" pela Meta no Brasil** | Cada mensagem da IA poderia ter tarifa especial desde 11/03/2026 (valor a confirmar) | Posicionar como assistente da própria empresa (IA acessória); parecer jurídico; acompanhar o CADE |
| **Usuário pesado ou abuso** (inclusive cliente tentando fazer o robô escrever textos enormes) | Hoje, até ~R$ 10 mil/mês numa conta | Franquias mensais, tetos por tarefa, alarme de custo, 30 respostas por atendimento |
| **Qualidade do Haiku em pt-BR** | Resposta errada custa mais que o token | Avaliação antes de virar padrão; escada para o Sonnet; o cérebro como única fonte de fatos |
| **Pensamento do Opus 5.5 não desliga** | A saída pode vir maior que a estimativa | Esforço por tarefa; medir `output_tokens` nos logs |
| **Cache frio em empresa com pouco movimento** | Mais gravação que leitura | Medir a taxa de leitura; cache de 1 h só onde compensa |
| **Fable 5.1 exige retenção de 30 dias** | Dado do cliente fica 30 dias na Anthropic | Informar na política de privacidade ou usar só o Opus |
| **Impostos**: Anexo V (15,5%), IOF 3,5% e tributos de importação de serviço | De −4 a −10 pontos de margem | Contador; Fator R ≥ 28% |
| **Plano Grátis caro ou com fraude** | Contas múltiplas | Só Haiku, 30 pedidos, limite por IP ou telefone |
| **IA da Meta grátis ou barata no app** | Concorrência no "responder clientes" | Diferenciar pelo cérebro, integrações, financeiro e rotinas |
| **Novos fornecedores** (OpenAI na transcrição, provedor de pagamento) | LGPD: mais um operador de dados | Listar todos na política de privacidade e no contrato |
| **Ficar com o dinheiro dos clientes da empresa** | Regra do Banco Central para instituição de pagamento | Cobranças sempre pela conta da própria empresa (a confirmar com advogado) |

A "rede Mira" (aprender com todas as empresas) custa pouco: um lote semanal no Opus sobre dados agregados e anonimizados sai por cerca de US$ 0,50 por semana (≈R$ 12/mês no total, não por conta). O cuidado é jurídico: consentimento e anonimização (LGPD).

---

## 7. O que o Luiz precisa providenciar

1. **Anthropic**: organização no Console com cobrança em dólar no cartão, chaves separadas para produção e testes, **limite de gasto por workspace** e a decisão sobre a retenção de 30 dias (necessária para o Fable 5.1).
2. **Transcrição**: conta e chave da OpenAI (ou Groq ou Deepgram).
3. **Meta**: Business Manager verificado, app com WhatsApp no modelo de parceiro de tecnologia (cadastro incorporado), um **número próprio da Mira** para avisar os donos (com forma de pagamento na Meta, de preferência em reais) e as páginas de privacidade e termos que a Meta exige.
4. **Provedor de pagamento da assinatura** (conta PJ no Asaas, Stripe ou Cakto) com emissão de NFS-e.
5. **CNPJ e contador**: regime (Simples, Anexo III com Fator R), IOF e tributos sobre os serviços pagos em dólar, e nota fiscal de serviço.
6. **Hospedagem paga** (Render: web Standard, worker e Postgres Basic-1gb), domínio e e-mail transacional.
7. **Jurídico**: termos de uso, política de privacidade (LGPD) com a lista de fornecedores (Anthropic, OpenAI, Meta, Render, provedor de pagamento) e prazos de retenção, e o contrato com as empresas clientes.
8. **Os custos fixos dele** (contador, ferramentas, jurídico), para fechar o ponto de equilíbrio.

---

## 8. Perguntas em aberto

1. A Meta considera a Mira um "provedor de IA" no Brasil? Qual é o valor por mensagem dessa categoria? (Está só na tabela da Meta, e há disputa no CADE.)
2. Qual é a tabela oficial em reais da Meta, com as faixas de volume? (Baixar no Gerenciador de Negócios. As contas usaram R$ 0,035 e R$ 0,3217, confirmados em duas fontes.)
3. Em coexistência (app WhatsApp Business + API), as mensagens enviadas pelo app também são cobradas?
4. Quais são as taxas exatas de cartão e de Pix Automático no Asaas, e as do Mercado Pago, Efí e Pagar.me? (Não foram encontradas nas páginas oficiais.)
5. Quanto cada tarefa consome de verdade? (Medir 2 a 4 semanas com o registro da Fase 1.)
6. O Haiku 5.5 responde clientes em pt-BR tão bem quanto o Sonnet 5.5 com o cérebro da empresa? (Avaliação da Fase 4.)
7. Preço final: R$ 97 / R$ 197 (recomendado para lançar) ou R$ 127 / R$ 247? Haverá plano anual, teste grátis e preço de fundador?
8. Vale um plano de entrada de R$ 47, sem WhatsApp, para MEI?
9. O Studio fica com o Fable 5.1 no "capricho máximo" (retenção de 30 dias) ou só com o Opus 5.5?
10. A Render subiu preços em 2026; os valores exatos precisam ser conferidos no site oficial, que não carregou nesta pesquisa.
11. O limite de buscas na web desta sessão acabou no fim da pesquisa. Ficaram sem segunda checagem: a tarifa de "provedor de IA" no Brasil, as taxas de cartão do Asaas e do Mercado Pago, o preço oficial do Canva e o preço do Groq.

---

## 9. Fontes

Todas acessadas em **08/11/2026**. Entre parênteses, a data do conteúdo quando a página informa.

**Anthropic (oficial)**
- Pricing: https://platform.claude.com/docs/en/about-claude/pricing.md
- Optimizing for cost and intelligence: https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence.md
- Vision: https://platform.claude.com/docs/en/build-with-claude/vision.md
- PDF support: https://platform.claude.com/docs/en/build-with-claude/pdf-support.md
- Skill `claude-api` local, versão 2.1.317 (`shared/models.md`, `shared/prompt-caching.md`, `shared/cost-optimization.md`, `shared/live-sources.md`): C:\Users\LUIZ\AppData\Local\Temp\claude\bundled-skills\2.1.317\e18da47e006194b7c1337bc60d9cd66e\claude-api

**WhatsApp e Meta**
- Meta, Pricing on the WhatsApp Business Platform: https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing.md
- Meta, New pricing policy for AI Providers (atualizada em 15/10/2026): https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/ai-providers.md
- WhatsApp Business, Preços da plataforma: https://whatsappbusiness.com/pt-br/products/platform-pricing/
- Mobile Time, "WhatsApp cobra respostas" (01/07/2026): https://www.mobiletime.com.br/noticias/01/07/2026/whatsapp-cobra-respostas/
- ChatMaxima, WhatsApp API Pricing Brazil (jul/2026): https://chatmaxima.com/whatsapp-api-pricing/brazil/
- ChatMaxima, Service message pricing from October 1, 2026 (03/09/2026): https://chatmaxima.com/blog/whatsapp-service-message-pricing-october-2026/
- eesel AI, "Chatbot de IA para WhatsApp em 2026" (26/10/2026): https://www.eesel.ai/pt/blog/whatsapp-ai-chatbot
- Canaltech, "IA que responde por sua empresa no WhatsApp terá cobrança por uso" (02/07/2026): https://canaltech.com.br/inteligencia-artificial/ia-que-responde-por-sua-empresa-no-whatsapp-tera-cobranca-por-uso-explica-meta/
- Forbes Brasil, "WhatsApp Business lança IA agêntica para PMEs" (24/02/2026): https://forbes.com.br/forbes-tech/2026/02/whatsapp-business-lanca-ia-agentica-para-pmes/
- MacMagazine, "Tribunal do Cade mantém liminar contra termos de IA do WhatsApp no Brasil" (04/03/2026): https://macmagazine.com.br/post/2026/03/04/tribunal-do-cade-mantem-liminar-contra-termos-de-ia-do-whatsapp-no-brasil/
- Mercado&Consumo, "Cade mantém multa diária contra a Meta" (23/04/2026): https://mercadoeconsumo.com.br/23/04/2026/noticias/cade-mantem-multa-diaria-contra-a-meta-no-caso-envolvendo-uso-de-chatbots-de-ia-no-whatsapp/
- Twilio, WhatsApp pricing ("current as of September 2026"): https://www.twilio.com/en-us/whatsapp/pricing

**Transcrição**
- OpenAI, API pricing: https://developers.openai.com/api/docs/pricing
- Deepgram, Pricing: https://deepgram.com/pricing
- MorphLLM, "Groq Pricing (October 2026)" (fonte secundária): https://www.morphllm.com/groq-pricing

**Pagamentos**
- Stripe, Preços Brasil: https://stripe.com/br/pricing
- Asaas, Preços e taxas: https://www.asaas.com/precos-e-taxas
- Asaas, blog "Taxas Asaas" (atualizado em 23/04/2026): https://blog.asaas.com/taxas-asaas/
- Cakto, "Quais são as taxas da plataforma Cakto?": https://ajuda.cakto.com.br/pt-br/articles/72-quais-sao-as-taxas-da-plataforma-cakto
- Cakto, "Como funciona a cobrança de assinatura vencida pelo WhatsApp" (exemplo de 24/10/2026): https://ajuda.cakto.com.br/pt-br/articles/156-como-funciona-a-cobranca-de-assinatura-vencida-pelo-whatsapp
- Agência Brasil, "Banco Central anuncia o Pix Automático" (jun/2025): https://agenciabrasil.ebc.com.br/economia/noticia/2025-06/banco-central-anuncia-o-pix-automatico

**Hospedagem**
- Render, Pricing (não carregou): https://render.com/pricing
- Activepieces, "Render Pricing 2026" (secundária): https://www.activepieces.com/blog/render-pricing-2026-free-tier-workers-total-cost.md
- Costbench, "Render Pricing Change, April 2026" (secundária): https://costbench.com/changelog/render-price-increase-2026-04/

**Câmbio e impostos**
- Renova Invest, Dólar hoje (28/09/2026): https://renovainvest.com.br/dolar-hoje/
- Mercado Hoje, "Dólar hoje 01-10-2026": https://mercadohoje.uai.com.br/2026/10/01/dolar-hoje-01-10-2026-veja-as-informacoes-da-moeda-americana/
- Canal Rural, "Focus mantém dólar a R$ 5,20 no fim de 2026": https://www.canalrural.com.br/economia/focus-mantem-dolar-a-r-520-no-fim-de-2026-pela-quinta-semana
- CRC-SP, notícia sobre o IOF: https://online.crcsp.org.br/portal/noticias/noticia.asp?c=9414
- Câmara dos Deputados, Decreto 12.466/2025: https://www2.camara.leg.br/legin/fed/decret/2025/decreto-12466-22-maio-2025-797486-normaatualizada-pe.doc
- Agilize, "Tabela Simples Nacional 2026" (29/06/2026): https://artigos.agilize.com.br/tabela-simples-nacional-anexos-aliquotas/
- Contabilidade.com, "Fator R no Simples Nacional 2026": https://contabilidade.com/blog/fator-r-no-simples-nacional-2026-como-calcular-exemplos-praticos-e-quando-servicos-migram-do-anexo-v-para-o-iii/

**Concorrentes**
- Hora de Codar, "Automação de campanhas no WhatsApp: 10 plataformas" (preços conferidos em 23/09/2026): https://horadecodar.com.br/automacao-de-campanhas-no-whatsapp-10-plataformas-para-disparos-jornadas-e-recuperacao-de-vendas-no-brasil-em-2026/
- Claro, Blip Go: https://www.claro.com.br/empresas/servicos/blip-go
- Claro, termos do Blip Go (PDF): https://www.claro.com.br/files/104379/x/55058bcd79/tco-blip-go-1.pdf
- Intercom, Pricing: https://www.intercom.com/pricing
- Seektool, Zaia (terceiro): https://seektool.ai/ai/zaia-app
- mLabs, Planos: https://www.mlabs.com.br/planos
- mLabs, blog "Planos mLabs": https://www.mlabs.com.br/blog/mlabs-planos/
- Omid Saffari, "Canva Pro valor 2026" (secundária): https://omidsaffari.com/pt-br/blog/canva-pro-valor-2026
- Guia Ferramentas Digitais, "Canva Pro vale a pena" (secundária, mar/2026): https://guiaferramentasdigitais.com.br/guias/canva-pro-vale-a-pena/
- Predis.ai, Pricing: https://predis.ai/pricing/
- Conta Azul, Planos: https://www.contaazul.com/planos

**Repositório (lido em 08/11/2026)**
- `docs/MIRA_PRODUCT.md`
- `app/services/business/ai_router.py`, `claude_agent.py`, `assist.py`, `carousel_writer.py`, `watch.py` e `plans.py`
- `app/core/config.py`
- `app/api/limits.py`, `business.py`, `assist.py` e `carousels.py`
- `app/services/whatsapp_service.py`
- `web/src/config.ts` e `web/src/pages/Plans.tsx`
- `docs/RENDER_STAGING.md`
