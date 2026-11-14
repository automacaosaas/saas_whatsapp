# Mira — o plano do cérebro

> O produto agora se chama Luvela; Mira ficou só nos nomes internos (tabelas, cookies, arquivos). Este documento fica como foi escrito: onde o texto diz "a Mira", leia "a Luvela".
> A "Íris" deste plano virou o robô da própria Luvela (`brand/persona/README.md`). As partes que mudaram depois têm
> uma nota datada ("Atualização de 12/11/2026"): o uso do mês medido pela lua, nas seções 5.4 e 6.

> **O que é:** o plano único que transforma a visão do Luiz (08/11/2026) num produto que a equipe consegue construir,
> testar e vender. Junta as nove pesquisas de `docs/research/`, o `docs/MIRA_PRODUCT.md` (especificação), o
> `docs/MIRA_UI_REFERENCES.md` (telas), o código lido em 08/11/2026 e a referência oficial da API do Claude (skill
> `claude-api` 2.1.317).
> **Status:** aprovado pelo Luiz em 08/11/2026, com as 12 recomendações da seção 9. A Fase 1 foi integrada em
> 09/11/2026: a situação de cada frente está na seção 8.1, e o `docs/MIRA_PRODUCT.md` descreve o que o código faz agora.
> As marcas **Hoje:** deste plano descrevem o código de 08/11/2026, antes da Fase 1. Cada entrega atualiza o
> `docs/MIRA_PRODUCT.md` junto, como ele mesmo pede.
> **Marcas:** **[conta externa]** precisa de conta, contrato ou aprovação de outra empresa · **[advogado]** precisa de
> revisão jurídica antes de valer · **[a confirmar]** sem confirmação em fonte primária · **(estimativa)** conta nossa, com
> as premissas na pesquisa citada.
> **Dinheiro:** custo de IA em reais a R$ 5,49 por US$ (R$ 5,30 + IOF de 3,5%, pesquisa 08). Preços da Meta e dos
> provedores brasileiros já vêm em reais. Preços e datas foram conferidos pelas pesquisas em 08/11/2026.

---

## 1. A Mira em uma página

**Um cérebro por empresa.** Quem assina a Mira ganha um cérebro só da sua empresa. A Mira lê o site, o cardápio ou o
catálogo, anota o que o dono conta no chat ou por áudio e, depois, aprende com o que chega pelas conexões (WhatsApp,
pagamentos, notas fiscais). Cada informação fica com a origem e a data ("Do seu site · 3 nov", "Você me contou no chat"),
e o dono corrige ou apaga com um toque. Com o tempo, a Mira separa o que é serviço, preço, horário, cliente, fornecedor e
conta a pagar, percebe o que está faltando ("ainda não sei o horário de domingo") e o que pode melhorar ("4 de 12 clientes
pagaram depois do dia 10"). Esse cérebro é só da empresa: nenhuma outra empresa vê nem usa.

**Uma Mira em todas as telas.** No canto da tela fica a **Íris**, o olho do logo da Mira, parada e calma. De qualquer
lugar, inclusive da tela de Conexões, o dono toca nela, escreve ou manda um áudio. A Mira faz o que ele pediu ou diz, em
uma frase, o que falta para conseguir ("Para cobrar seus alunos no dia 5, falta conectar a conta de pagamentos").

**Ela faz o trabalho do dia a dia.** Lembrar o dono de pagar o freelancer; anotar o horário novo de sábado; ler a nota
fiscal e guardar para o contador. Depois: atender clientes no WhatsApp e registrar o pedido; mandar o Pix ou o boleto de
cada cliente no dia certo (dia 5 para um, dia 10 ou 30 para outros); avisar quem pagou; publicar carrosséis com o logo e
as cores da empresa; sugerir o próximo passo pelo que ela vê nos números.

**O dono continua no comando.** A Mira explica antes de agir. O que é só do dono (um lembrete, uma anotação) ela faz e
mostra o recibo com "Desfazer". O que sai da empresa ou mexe com dinheiro (mensagem para cliente, cobrança) ela prepara e
espera o ok, com um toque. Mover dinheiro, nunca.

**Ela melhora com o tempo.** Cada correção do dono melhora o cérebro daquela empresa. E a equipe da Mira melhora os
roteiros por tipo de negócio (restaurante, salão, prestador de serviço…) a partir de sinais gerais, somados entre muitas
empresas, sem nomes, contatos, valores ou mensagens, e nunca com conversas do WhatsApp. Toda mudança é testada antes de
chegar aos clientes.

**A IA certa para cada tarefa, com uma conta que fecha.** Claude Opus 5.5 onde é preciso pensar a fundo (ler o site,
planejar, revisar a semana), Claude Sonnet 5.5 na conversa com o dono, Claude Haiku 5.5 no que tem volume (responder
clientes, ler notas, avisos). Hoje, com Opus em toda conversa, Sonnet para clientes e as franquias que a tela de Planos
promete, os planos de R$ 97 e R$ 197 **dão prejuízo**. Com o modelo certo por tarefa, o cache bem montado e limites
mensais, eles dão lucro (seção 6).

**O que é verdade hoje e o que ainda não é.** Hoje a Mira conversa, lê o site, guarda o cérebro em camadas, mostra avisos
e faz carrosséis no Studio. Ainda não: guardar o que o dono conta no chat, executar rotinas, WhatsApp de verdade,
pagamentos, notas, voz e a Mira flutuante. A **Fase 1** (1 a 2 dias de trabalho da equipe, sem depender de ninguém de
fora) entrega o cérebro que aprende pelo chat, os lembretes que realmente avisam, a Íris em todas as telas, o microfone
pronto para ligar, a leitura de notas, o controle de custo e as correções de honestidade e segurança. WhatsApp real,
cobranças e as outras integrações dependem de contas que só o Luiz pode abrir (Meta, Asaas, Google) e de um advogado.

**Três regras que valem para tudo:** a Mira nunca inventa (só afirma o que está no cérebro, com origem); nada de uma
empresa vai para outra; a tela só promete o que o código faz.

---

## 2. Arquitetura do cérebro

### 2.1 Visão geral

```
 Entradas                      Triagem                          Cérebro da empresa (nosso banco)
 site / cardápio ──┐           leitura sem ferramentas          fatos com origem, prova e validade
 chat e áudio ─────┤─────────▶ + validação por código ────────▶ lacunas ("o que falta saber")
 notas fiscais ────┤           + regra de autoridade            documentos (notas conferidas)
 WhatsApp (F2) ────┤             da fonte                       roteiro do ramo (playbook)
 pagamentos (F2) ──┘                                            pessoas, coisas e linha do tempo (F2)
                                                                          │
                                      "foto" estável do cérebro, congelada por conversa e em cache
                                                                          ▼
 Mira do dono (chat + Íris) ── ações tipadas ──▶ executor por código ──▶ recibo + Histórico
       └── o que sai da empresa ou mexe com dinheiro: cartão de aprovação de um toque
 Atendente do cliente (F2) ── só ações públicas ──▶ guardas do motor antigo ──▶ WhatsApp
 Trabalhos automáticos: vigia · lembretes · uso do plano · régua de cobrança (F2) · sono da Mira (F2)
```

Três escolhas de base:

1. **O cérebro mora no nosso banco**, não na memória do modelo nem num serviço de memória de terceiros (Mem0, Zep ou os
   *memory stores* do Managed Agents). Exportar e apagar já existem, cada empresa fica isolada, o dono corrige na hora e o
   custo é de centavos. A Anthropic recomenda pôr bases de até ~200 mil tokens inteiras no prompt, com cache, em vez de
   busca semântica; o cérebro de uma pequena empresa cabe com folga (pesquisa 01).
2. **A IA propõe, o código executa.** O modelo devolve ações tipadas; quem confere plano, permissão e dados, executa e
   registra é o backend. É o que o OWASP pede contra "autonomia demais" (LLM06:2025) e o mesmo princípio do motor antigo
   do repositório ("a IA propõe, o motor determinístico executa").
3. **Tudo que vem de fora é dado, nunca ordem.** Site, nota, mensagem de cliente e resultado de integração entram
   marcados como informação. Nada disso dispara escrita sem aprovação (OWASP LLM01).

### 2.2 O que o cérebro guarda

Na tela, as cinco camadas continuam (Identidade, Canais, Clientes, Financeiro, Rotinas). Por baixo:

| Memória | O que é | Exemplo | Fase |
|---|---|---|---|
| **Fatos** | frases curtas com chave, valor, origem, prova e validade | "Sábado: 9h às 13h" (`hours.sat`), "Corte masculino R$ 45" | F1 |
| **Lacunas** | o que a Mira ainda não sabe e por quê | "Ainda não sei a taxa de entrega por bairro" | F1 (do roteiro e do chat); F2 (de perguntas de clientes) |
| **Documentos** | notas e comprovantes com os campos lidos e conferidos | NF-e do fornecedor, R$ 1.250, parcela em 10/12 | F1 |
| **Roteiro do ramo** (playbook) | o que perguntar, onde buscar, que rotinas propor, o que medir e os cuidados de cada tipo de negócio | restaurante: cardápio, taxa por bairro, pedido mínimo | F1 (3 ramos) |
| **Pessoas e coisas** (entidades e relações) | clientes, produtos, fornecedores, freelancers e como se ligam, com validade | "João (freelancer) recebe R$ 800 por mês" | F2 |
| **Linha do tempo** (episódios) | o que aconteceu, quando, com quem e quanto; só acréscimo | pedido, pagamento, decisão do dono | F2 |
| **Resumos** | o estado da empresa e de cada cliente, refeitos à noite | "3 clientes atrasam todo mês" | F2 |
| **Busca por significado** (embeddings) | só se o conteúdo por empresa passar de ~100 mil tokens ou a avaliação mostrar falhas | Postgres + pgvector + Voyage | F4, se precisar |

**Campos de um fato.** **Hoje:** `brain_facts` guarda camada, texto (até 500 caracteres), origem e data; corrigir
sobrescreve o texto. O backend já tem as rotas de ensinar, corrigir e apagar (`POST/PATCH/DELETE /api/brain/facts`) e o
`GET /brain` já devolve `items` com id, origem e data, mas a tela Cérebro ainda mostra etiquetas só de leitura. Na Fase 1
o fato ganha:

- `key`, o "lugar" canônico (`hours.sat`, `service.corte.price`, `brand.tone`), com no máximo um valor vigente por lugar;
- `status` (proposto, confirmado, substituído);
- origem detalhada (`source` + `source_ref`) e uma prova curta (`evidence`), para a tela dizer de onde veio;
- `visibility` (pode aparecer para clientes ou só interno), no lugar da lista fixa `PUBLIC_LAYERS`;
- validade (`valid_to`, `superseded_by_id`): corrigir **encerra** o fato antigo e cria o novo, sem perder o histórico.

**Quem vale mais (regra de autoridade da fonte):**

| Fonte | Vira | Regra |
|---|---|---|
| O dono, no chat ou na tela | fato confirmado na hora | recibo "Anotei no Cérebro: …" com "Corrigir" |
| Conexão oficial (pagamentos, ERP, WhatsApp) | fato confirmado | dado de sistema |
| Nota fiscal validada | registro confirmado; o que se deduz dela (fornecedor) fica proposto | — |
| Site ou Perfil da Empresa no Google | confirmado se não houver conflito; senão proposto | — |
| Dedução da Mira | proposto | o dono confirma |
| Mensagem de cliente | **nunca** vira fato da empresa | vira histórico do cliente; pergunta sem resposta vira lacuna para o dono |

Conflito com um fato confirmado de fonte mais fraca: a Mira pergunta. De fonte igual ou mais forte: encerra o antigo e
grava o novo.

**Rótulos (tudo que entra é etiquetado):**
- **F1:** a conversa com o dono devolve as anotações e os pedidos como ações tipadas (seção 2.4). Notas passam por uma
  leitura própria: XML por código, foto e PDF pelo Haiku 5.5.
- **F2:** o que chega do WhatsApp passa por um extrator "em quarentena" (Haiku 5.5, sem ferramentas, JSON estrito):
  intenção (pedido, preço, horário, pagamento, reclamação…), rótulos (urgente, irritado, primeiro contato…), pessoas e
  coisas citadas, candidatos a fato, episódio, "precisa de humano" e dados sensíveis. No WhatsApp, a mesma chamada que
  escreve a resposta devolve os rótulos.
- **Sempre:** validação por código antes de gravar: telefone E.164, dígitos verificadores de CPF e CNPJ (aceitando o
  CNPJ alfanumérico), chave da NF-e de 44 dígitos com dígito verificador **[a confirmar no manual da NF-e]**, datas em
  America/Sao_Paulo, valores em centavos, itens contra o catálogo, soma dos itens igual ao total.

**O que não entra no cérebro.** Dados de saúde, documento completo, dados bancários, senhas e tokens. A cobrança de cada
cliente (quem deve, quanto, quando) fica em tabela própria e **nunca** numa camada que aparece para clientes. **Hoje:** a
camada Financeiro é pública e o catálogo a descreve como "quem está em dia"; a Fase 1 muda a descrição para "preços, planos
e formas de pagamento" (pesquisa 09).

**Isolamento.** A empresa vem sempre da sessão, nunca de um argumento preenchido pelo modelo; outra empresa recebe 404;
cada rota nova tem teste disso; no Postgres, segurança por linha (RLS) como segunda trava (F4).

### 2.3 A "foto" do cérebro e o cache

O modelo recebe uma **foto** do cérebro: um texto montado sempre do mesmo jeito (camadas e chaves em ordem, sem data e
hora do pedido), com o plano, as conexões, as rotinas, as principais lacunas e, para cada trabalho, o que falta. Ordem do
pedido, do que nunca muda ao que muda sempre (o cache é um prefixo: um byte diferente invalida tudo depois dele):

1. **Ferramentas** (Fase 2): lista fixa, ordenada por nome, igual para todas as empresas e planos. O plano é conferido
   dentro da ação, que responde "seu plano não inclui isso".
2. **Instruções fixas da Mira** → marcador de cache 1, compartilhado por todas as empresas.
3. **Roteiro do ramo** → marcador 2, compartilhado pelas empresas do mesmo ramo (~2.500 tokens no máximo).
4. **Foto da empresa** → marcador 3, por empresa; **congelada por conversa** (guardada com um hash). O que muda no meio
   da conversa entra como mensagem: `role: "system"` no Opus 5.5 e no Sonnet 5.5; texto marcado no turno no Haiku 5.5,
   que não aceita esse tipo de mensagem.
5. **Conversa**, só por acréscimo, com cache automático no fim.

Regras: o contexto da tela (a Mira flutuante "vendo" Conexões) também entra como mensagem, nunca no prefixo; histórico
**por páginas** (deixa crescer até ~40 mensagens, resume numa mensagem e segue com as últimas 10), não janela deslizante;
**um modelo por conversa** (o cache é por modelo; tarefa de outro modelo vira chamada separada); trechos com menos de
512 tokens não entram no cache nesses modelos; o cache é separado por workspace da Anthropic. Tamanho da foto: até ~4–6 mil
tokens na versão pública (atendimento) e ~10–15 mil na do dono; acima disso, o detalhe sai da foto e vira consulta
(Fase 2). Meta: **80% ou mais da entrada lida do cache**; abaixo disso, algo está quebrando o cache (guia de custo da
Anthropic, pesquisa 08).

**Hoje:** o cérebro vem depois do único marcador e é pago cheio em toda resposta a cliente, carrossel e resumo; pela
contagem de caracteres, quatro dos cinco prompts fixos devem ficar abaixo dos 512 tokens e não entrar no cache (dá para
confirmar no log: `cache_write_tokens=0`); a janela de 30 mensagens muda o começo da conversa a cada turno depois da 30ª.

### 2.4 O agente: ações, ferramentas e autonomia

**Motor.** Messages API da Anthropic, chamada pelo nosso backend.
- **Fase 1:** uma chamada com saída estruturada (JSON estrito) que devolve a resposta, **até 3 ações tipadas**,
  sugestões de resposta rápida e o campo "o que falta" (`gap`). O backend valida e executa. Por quê: uma chamada só, cache
  simples, tudo testável sem gastar, modo demonstração com as mesmas ações. A foto do cérebro de uma pequena empresa já
  traz o que a Mira precisa saber.
- **Fase 2:** as mesmas ações viram ferramentas do *tool runner* do SDK (`strict: true`, `tool_choice` `auto`, porque o
  Opus 5.5 e o Sonnet 5.5 recusam escolha forçada de ferramenta) e entram as consultas (`brain_search`,
  `customer_lookup`, `metrics_query`) para quando a foto passar do tamanho.
- **Managed Agents** (agentes hospedados da Anthropic): só na Fase 4, para tarefas longas e raras. É beta, não tem
  retenção zero, guarda as transcrições, custa US$ 0,08 por hora de sessão além dos tokens e não tem o desconto de lote.

**Níveis de autonomia** (os rótulos já existem na tela Conexões; a regra vale no servidor, nunca no modelo):

| Nível | Na tela | O que a Mira pode | Exemplo |
|---|---|---|---|
| N0 | Só ler | consultar, explicar, abrir telas | "O que falta conectar?" |
| N1 | Sugerir | preparar rascunho sem efeito | rascunho de resposta para um cliente |
| N2 | Agir com aprovação | cria um cartão; o dono aprova com um toque; o código executa e devolve o recibo | cobrança recorrente, mensagem a cliente |
| N3 | Agir sozinha | só no que o dono ligou, com limites; recibo e "Desfazer" | lembrete do próprio dono, anotar o que o dono disse |
| — | Nunca | mover ou sacar dinheiro, apagar a conta, trocar plano ou senha, marketing sem opt-in, pedir senha, token, cartão ou documento no chat, prometer o que não está no cérebro, decidir crédito sozinha | — |

Padrão: **tudo que sai da empresa ou mexe com dinheiro começa em N2.**

**Catálogo de ações** (vira o catálogo de ferramentas na Fase 2; ~20 no total, no limite em que as ferramentas ainda
ficam claras para o modelo, segundo a Shopify):

| Ação | O que faz | Nível padrão | Precisa de | Fase |
|---|---|---|---|---|
| `remember_fact` | anota o que o dono contou | N3, com recibo e "Corrigir", quando sai das palavras dele (senão N2); dado de pagamento é sempre N2; conflito → pergunta | — | F1 |
| `correct_fact` / `forget_fact` | corrige ou apaga a pedido | corrigir: N3 quando sai das palavras do dono (senão N2); apagar: sempre N2, com o texto exato e sem Desfazer | — | F1 |
| `create_reminder` / `create_payable` | lembrete ou conta a pagar do dono | N3 com "Desfazer" quando sai das palavras dele (senão N2); se faltar a data, pergunta | — | F1 |
| `show_requirements` | mostra o que falta para um trabalho (plano, conexões, informações), calculado **por código** | N0 | roteiro do ramo | F1 |
| `open_screen` | botão para abrir ou destacar uma tela | N0 | — | F1 |
| `read_site` | lê site, cardápio ou catálogo | N3 se o dono mandou o link; N2 se a ideia foi da Mira | — | existe |
| `propose_routine` | propõe uma rotina | N2 | Pro + conexão do canal | existe (guardada, ainda não roda) |
| `propose_connect` | leva à conexão certa sem sair da conversa | N1 | — | existe; melhora na F1 |
| `confirm_segment` | "Pelo seu site, vocês são um restaurante. Acertei?" | N2 (um toque) | leitura do site | F1 |
| `ingest_document` | lê nota ou comprovante | N3 para ler; guardar só depois da conferência se houver campo incerto | — | F1 |
| `accountant_package` | pacote do mês para o contador | N3 para baixar; N2 para enviar por e-mail | e-mail do contador | F1 (baixar) / F2 (enviar) |
| `message_draft` | rascunho para cliente | N1 | — | existe (sugestão) |
| `message_send` | envia a um cliente | N2; N3 só dentro da janela de 24 h, com a conexão em "Agir sozinha" e conteúdo apoiado no cérebro | WhatsApp real + consentimento | F2 |
| `order_register` | registra o pedido feito no WhatsApp | N2; N3 se itens e preços baterem com o catálogo e o dono ligar | WhatsApp + catálogo | F2 (na Mira) / F3 (no sistema do dono) |
| `customer_upsert` | ficha do cliente | N3, só o necessário | — | F2 |
| `billing_plan_create` / `charge_create` | cobrança recorrente com o dia de cada cliente / cobrança avulsa | **N2 sempre** | Pro + pagamentos + WhatsApp + consentimento | F2 |
| `handoff_to_human` | passa a conversa para a equipe | N3 | WhatsApp | F2 |
| `review_reply` | responde avaliação no Google | N2 (N3 só em 4–5 estrelas, se o dono ligar) | Perfil da Empresa | F3 |
| `carousel_create` / `carousel_publish` | carrossel com a marca / publicar no Instagram | N2 (custo e público) | Studio / Instagram | F2 / F3 |

**Como o executor se protege:** a empresa vem da sessão; plano e permissão são conferidos no servidor; cada ação tem chave
de idempotência (conversa, mensagem, tipo e conteúdo normalizado), então repetir não duplica; toda ação gera recibo e linha
no Histórico; "Desfazer" quando der; limite de ações por hora; nenhum segredo vai para o modelo.

**O atendente do cliente** (Fase 2) é outro agente, com o mínimo de poder: ler o cérebro público, consultar o catálogo,
rascunhar pedido, passar para humano. Nenhuma ação do dono; nunca consulta outro cliente.

**Dizer o que falta.** Quando o dono pede algo que a Mira ainda não faz, ela responde com o que falta e preenche o campo
`gap` (integração, conhecimento, recurso ou plano, com um rótulo genérico de até 6 palavras). A lista do que falta para
cada trabalho vem do código (roteiro do ramo + plano + conexões + o que existe de verdade), não do modelo: se a integração
ainda não existe, o cartão diz "Em breve" e oferece "Me avise quando ficar pronto".

### 2.5 Trabalhos proativos

| Trabalho | Quando | Como | Modelo | Fase |
|---|---|---|---|---|
| Vigia ("A Mira está de olho") | a cada 30 min e a cada consulta de avisos | regras + resumo de uma frase | Haiku 5.5 | existe |
| Lembretes do dono | a cada consulta de avisos (o app consulta a cada 60 s com a tela aberta) | regra do vigia, sem IA | — | F1 |
| Uso do plano (80% e 100%) | idem | regra | — | F1 |
| Notificação no celular (Web Push) | a cada 60 s | job do agendador | — | F2 |
| Régua de cobrança | a cada 15 min, só no horário permitido | por código, com os guardas do motor antigo e a guarda nova "a cobrança ainda está em aberto?" | — | F2 |
| Conciliação de pagamentos | diária, 6h | por código | — | F2 |
| Triagem de tudo que entra | a cada entrada | extrator em quarentena | Haiku 5.5 | F2 |
| Sono da Mira | 1 vez por noite | lote (Batch API, −50%): duplicados, contradições, fatos vencidos, lacunas, resumos | Haiku 5.5 (Sonnet 5.5 se a avaliação pedir) | F2 |
| Revisão semanal | segunda, 7h | lote: 3 sugestões com ação, a partir do roteiro e dos números | Opus 5.5 | F2 |
| Perguntas sem resposta | diária | junta os "não sei" dos clientes e pergunta ao dono | Haiku 5.5 | F2 |
| Sentinelas do cérebro | semanal | perguntas geradas dos fatos críticos (preço, horário) | Haiku 5.5 | F2 |
| Sugestão da semana | semanal, só com dados reais | número + período + origem + um botão | Sonnet 5.5 | F3 |
| Rede Mira | semanal | soma com mínimo de empresas, refeita do zero | Haiku 5.5 em lote + Opus 5.5 | F2 (sinais) / F3 (temas) |
| Renovar tokens, buscar pedidos do iFood, saúde das conexões | contínuo | worker separado com trava no banco | — | F3 |

**Hoje:** o agendador (APScheduler) roda dentro do processo da API, com a vigia a cada 30 min e os lembretes antigos a
cada 60 s. Com mais de uma instância, cada trabalho precisa de trava e prazo no banco (o padrão de *claim/lease* já existe
no repositório); na Fase 2, os trabalhos vão para um worker separado.

### 2.6 Como cada cérebro fica melhor (e como medimos)

| Medida | Definição | Mostrar ao dono? | Fase |
|---|---|---|---|
| Cobertura | lugares essenciais do roteiro do ramo confirmados ÷ total | sim, como "o que falta" | F1 |
| Precisão | 1 − (fatos corrigidos ou apagados pelo dono ÷ fatos usados) | não | F1 (sinal) / F2 (nota) |
| Frescor | % de fatos confirmados vistos ou conferidos nos últimos 90 dias | não | F2 |
| Contradições abertas | fatos em conflito sem decisão | sim, como pergunta | F2 |
| Taxa de "não sei" | conversas em que faltou informação ÷ conversas | sim ("respondi sozinha 92% das dúvidas") | F2 |
| Sentinelas | acerto em todas as tentativas nas perguntas de fatos críticos | não | F2 |
| Aceite de propostas | aceitas ÷ feitas, mais o motivo do "Agora não" | não | F1 (sinal) |
| Rotinas sem erro | execuções certas ÷ total | sim | F2 |
| Custo por tarefa concluída | custo de IA ÷ tarefas feitas | não (equipe) | F1 |

**Nota do cérebro** (interna, para calibrar): 40% cobertura + 20% frescor + 20% precisão + 20% sentinelas. Para o dono
aparecem só a próxima peça que falta e um botão (RC5 do guia de telas).

**Portão de avaliação** (vale para qualquer troca de prompt, roteiro ou modelo), seguindo a skill oficial de avaliações:
um eval por fluxo (resposta a cliente, chat do dono, leitura do site, leitura de nota, vigia, carrossel), com 15 a 100
casos sintéticos (nunca conversas reais do WhatsApp); o Luiz aprova os casos e o jeito de dar nota antes da primeira
rodada; nota por código sempre que der; juiz diferente do modelo testado e calibrado com as notas do Luiz (~90% de
concordância nos casos claros); pelo menos 2 repetições. Adota-se uma mudança só se a nota principal não cair além do
ruído (com 25 casos × 2 repetições, ±14 pontos; com 100 × 2, ±7) e se recusas, saídas inválidas, custo e tempo de
resposta não piorarem. Cada falha confirmada vira um caso novo.

### 2.7 A Rede Mira: o que é compartilhado e o que nunca é

É uma **rede de padrões, não de dados.**

| Compartilhado entre empresas | Nunca compartilhado |
|---|---|
| Roteiros por ramo, com versão e teste | Fatos, documentos e conversas de uma empresa |
| Versões dos prompts da Mira | **Qualquer dado do WhatsApp, mesmo anônimo, agregado ou derivado** (Termos da Meta para a WhatsApp Business Platform, §4.7, atualizados em 23/09/2026) |
| Modelos de rotina e perguntas de início | Dados pessoais de clientes finais |
| Suítes de avaliação (casos sintéticos) | Texto de empresas de saúde |
| Receitas verificadas de integração (só a estrutura: endpoints e campos) | Nada entra no prompt de outra empresa; nada de busca cruzada |
| Lista das integrações e recursos mais pedidos | Treino ou ajuste fino de modelos com dados de clientes |

**Como aprende:** sinais estruturados guardados **dentro** de cada empresa (proposta aprovada ou descartada e o motivo
de um toque, fato corrigido e a origem, campo `gap`, "útil / não ajudou", aviso dispensado ou ação tocada, falhas da
IA). Só saem como somas, **contando empresas distintas**, com mínimo de **5 empresas** por grupo na visão interna e
**20** em qualquer número mostrado a clientes, sem cidade e sem data abaixo de semana, **recalculadas do zero toda
semana** (apagar a conta apaga a contribuição no ciclo seguinte). Uma pessoa da equipe decide o que muda; nenhuma IA muda
a rede sozinha; toda mudança passa pelo portão de avaliação e por um grupo pequeno de empresas antes de valer para todas.

**Consentimento em níveis** [advogado]: nível 0, o cérebro da empresa (sempre; é o serviço); nível 1, métricas de uso
sem texto (legítimo interesse com teste documentado, aviso e chave para desligar); nível 2, temas genéricos tirados das
conversas dono-Mira (nunca WhatsApp, nunca saúde), ligado só depois do parecer; nível 3, exemplos anonimizados para testes,
só com aceite explícito.

**Promessa pública** (depois do advogado): "O cérebro da sua empresa é só da sua empresa. Para melhorar a Mira para
todos, usamos sinais gerais de uso, somados entre vários negócios, sem nomes, contatos, valores ou mensagens. As conversas
do WhatsApp com seus clientes nunca entram nessa melhoria. Você pode desligar quando quiser." Nunca prometer "100%
anônimo", "aprende sozinha", "aprende com milhares de negócios" antes de ser verdade, nem "seus dados não saem do Brasil"
(a Anthropic processa nos EUA). "Toda mudança é testada" só depois que o portão existir.

---

## 3. A Mira flutuante e a voz

### 3.1 Como o dono usa

- **Onde fica:** a Íris no canto inferior direito. No computador, 56 px, a 24 px das bordas da área de conteúdo; no
  celular, 52 px, à direita, 16 px acima da barra de abas, respeitando a área segura. Um botão de 44 px ou mais, com
  `aria-label="Falar com a Mira"`.
- **Quando some:** no Início e no Chat (eles já têm a caixa de mensagem), com o teclado aberto, com uma folha aberta, na
  tela de entrada e durante a exportação de carrossel.
- **Como abre:** no computador, um **painel lateral não modal** de ~400 px ao lado da página, que continua à vista (como
  Shopify Sidekick, Jobber, Xero); no celular, a **folha em tela cheia** que já existe (`Sheet.tsx`). Dentro, a **mesma
  conversa** do Chat, com os mesmos cartões e recibos, a caixa com microfone e "Abrir no Chat".
- **O contexto da tela:** uma etiqueta "Em Conexões" (com × para não usar). A tela vai ao servidor por uma lista fechada;
  a coisa aberta (por exemplo, a conexão do WhatsApp) é buscada no servidor dentro da conta. É assim que a Mira, numa tela
  de integração, explica o que falta conectar ou ensinar.
- **Sugestões por tela** (até 3): Conexões "O que falta eu conectar?" · Cérebro "O que você ainda não sabe da empresa?" ·
  Rotinas "Me lembre de pagar o freelancer" · Conversas "Quem está esperando resposta?" · Criar "Ideias de post para esta
  semana" · Planos "O que muda se eu passar para o Pro?".
- **Primeira vez:** um balão "Me chame de qualquer tela. Pode escrever ou mandar áudio." com "Entendi".
- **Atalho no computador:** Ctrl/⌘ + K **[a confirmar conflitos]**.

### 3.2 A Íris: identidade e estados

A Íris é o olho do logo ganhando vida: um círculo com a aurora azul→verde da Mira dentro, o anel branco e a pupila, que
"olha" para o que importa. É abstrata, sem rosto nem mascote, e é inconfundível porque é o logo. Evita o anel colorido
sobre fundo liso (Meta AI no WhatsApp; o DJ do Spotify usa verde sobre azul, perto demais da paleta da Mira) e os mascotes
de apps de consumo. Usa só os tokens da Mira (`--mira-sky`, `--mira-blue`, `--mira-teal`, `--mira-green`, pouco
`--mira-lime`). Tamanhos: 28 px (avatar no chat), 52–56 px (botão), 96–120 px (modo voz, Fase 4).

| Estado | Quando | Como fica | Com "menos movimento" | Texto (região `role="status"`) |
|---|---|---|---|---|
| Repouso | nada acontecendo | parada; ao trocar de tela a pupila "olha" o conteúdo (300 ms) e volta | parada | "Falar com a Mira" |
| Tem algo para você | aviso, lembrete vencendo, proposta esperando | ponto âmbar com o número; um anel abre **uma vez** (até 1,2 s) | só o ponto | "Falar com a Mira · 2 avisos" |
| Ouvindo | gravando | maior; tamanho e aurora seguem o volume da voz | tamanho fixo, só o tempo corre | "Gravando áudio · 0:07" |
| Pensando | esperando a resposta | pupila dá voltas lentas; depois de 8 s, contador discreto | parada | "Pensando a fundo… · 12 s" |
| Agindo | fazendo algo aprovado | anel fino de progresso; o cartão que muda ganha borda de aurora | anel parado | "Guardando a nota…" |
| Feito | terminou | o anel fecha num ✓ verde por 600 ms | troca direta | "Pronto: lembrete marcado para sexta, 9h" |
| Não deu | erro ou sem internet | acinzentada | igual | "Não consegui agora. Tento de novo?" |

Regras de movimento: **nada se move sozinho no repouso** (WCAG 2.2, critério 2.2.2); os laços (ouvindo, pensando,
agindo) só rodam enquanto a Mira trabalha e sempre com "Cancelar" ou "Parar" à mão; com `prefers-reduced-motion`, a Íris
fica parada e só o texto muda; uma Íris por tela (com o painel aberto, ela passa para o cabeçalho dele); o desenho é
decorativo (`aria-hidden`), o estado sempre existe em texto. Transições de 150 a 350 ms com a curva da casa
(`[0.22, 1, 0.36, 1]`). Antes de publicar, validar o desenho com um designer.

### 3.3 A voz

- **O Claude não recebe áudio** (a API aceita texto, imagem e PDF). A voz é uma esteira: o navegador grava, um serviço de
  transcrição devolve o texto em pt-BR, e esse texto entra na conversa de sempre, marcado "por voz". Custa o mesmo que uma
  mensagem digitada, mais a transcrição.
- **Gravar:** `MediaRecorder` no navegador (WebM/Opus no Chrome e no Safari 18.4+, MP4/AAC no Safari antigo), até
  **60 s** por áudio ("Me manda em partes de até 1 minuto?"), nível da voz pelo `AnalyserNode` para animar a Íris, trilha
  do microfone desligada ao terminar. A Web Speech API do navegador **não** serve: não funciona na Mira instalada no
  iPhone (bug WebKit 225298) e, no Chrome, manda o áudio para o Google.
- **Gesto:** tocar no microfone abre a barra de gravação: **Cancelar** | Íris reagindo + tempo | **Enviar**. "Segurar
  para gravar", como no WhatsApp, entra depois como atalho, sempre com os mesmos botões à vista (WCAG 2.5.2 e 2.5.7).
- **Envio direto**, como um áudio do WhatsApp: o balão mostra a marca "por voz", o tempo do áudio e o texto transcrito,
  com "Corrigir" (o texto volta para a caixa). Se a transcrição vier vazia ou duvidosa, o texto volta para a caixa com "Confira o que eu entendi"
  e não é enviado. A Mira confirma o que entendeu nos cartões ("Entendi: lembrar de pagar o freelancer João no dia 10"), e
  o que é importante já pede aprovação.
- **Transcrição: Deepgram Nova-3 em pt-BR**, atrás de uma interface que troca de fornecedor por variável de ambiente.
  Custa US$ 0,0043 por minuto, mais US$ 0,0013 com até 50 palavras da empresa (nome, serviços, produtos); aceita WebM,
  MP4/AAC e o OGG/Opus do WhatsApp; dá US$ 200 de crédito grátis; com `mip_opt_out=true` o áudio fica só pelo tempo de
  processar. Antes de abrir para clientes: teste de 1 dia com 60 áudios reais contra o OpenAI `gpt-transcribe`
  (US$ 0,0045/min) e o Azure Speech em Brazil South (US$ 0,36/h, processa no Brasil); ganha quem erra menos **valores,
  datas e nomes** (pesquisa 03). **[conta externa]**
- **Privacidade:** o áudio **não é guardado** (nem em disco, nem no banco, nem no log); uma frase antes do pedido do
  navegador ("Posso usar o microfone? Eu transformo o que você fala em texto e não guardo o áudio."); seção "Voz" na tela
  Privacidade; nada de identificar pessoas pela voz, clonar voz ou treinar com áudio. A voz pode ser tratada como dado
  sensível e o transcritor é mais um suboperador fora do Brasil **[advogado]**.
- **Depois:** transcrever os áudios dos clientes do WhatsApp (F2); legenda ao vivo enquanto fala (F3); "A Mira fala
  comigo" com voz pt-BR do Azure Neural em Brazil South (F4, desligado por padrão); modo conversa de mãos livres (F4).
  **Não fazer:** "Ei, Mira" sempre ouvindo, modelo fala-para-fala no lugar do Claude, guardar áudio "para melhorar".

### 3.4 Tecnologia

- **Front:** React + biblioteca `motion` (já no projeto), SVG e CSS para a Íris (reaproveita `Aurora.tsx`,
  `lib/motion.ts` e o `MotionConfig reducedMotion="user"`), `MediaRecorder` e `AnalyserNode`. Nenhuma biblioteca nova.
  Uma Íris desenhada à mão em Rive só se houver designer de movimento (F4; peso a confirmar).
- **Back:** `POST /api/voice/transcriptions` com o áudio no corpo da requisição (sem nova dependência de upload), até
  3 MB e 60 s; interface `SpeechToText` com provedores Deepgram, OpenAI, Azure e um falso para testes; minutos de voz
  contados por plano; log sem o texto falado.
- **Cabeçalhos:** **Hoje** `Permissions-Policy: microphone=()` bloqueia o microfone até para a própria Mira e a CSP não
  tem `media-src`. A Fase 1 troca para `microphone=(self)` e `media-src 'self' blob:`, com teste.
- **iPhone:** o microfone funciona na Mira instalada, mas o pedido de permissão pode reaparecer (bug WebKit 215884); a
  frase da Mira não culpa o dono. Notificação no celular só com a Mira na tela de início e iOS 16.4 ou mais.
- **Sem chave de transcrição**, o microfone não aparece (o `GET /me` diz se a voz está ligada), do mesmo jeito que a Mira
  entra em modo demonstração sem a chave da IA.

---

## 4. Integrações

### 4.1 Como a Mira se conecta a muitos serviços

**Um hub próprio com cinco portas** (pesquisa 06):
1. **Conectores nativos** para o que mais vale no Brasil: WhatsApp, Asaas, Mercado Pago, Perfil da Empresa no Google,
   Instagram, Google Agenda. Vários têm fluxos que nenhuma plataforma resolve (Embedded Signup da Meta, aprovação do
   Google, App Review).
2. **Servidores MCP oficiais** quando existirem (o Bling tem: `mcp.bling.com.br/mcp`, OAuth 2.1 + PKCE). Leitura pelo
   *MCP connector* da Anthropic, só com ferramentas de leitura liberadas; escrita pelo nosso backend, depois do ok do dono,
   porque o MCP connector roda as ferramentas do lado da Anthropic, sem ponto de aprovação, e fica fora da retenção zero.
3. **Uma plataforma de integração para a cauda longa** global (Shopify, HubSpot, Calendly, GA4), só depois de ~10
   conectores próprios: teste de 1 semana com o **Nango** (US$ 50/mês com crédito; ~US$ 0,29 por conexão/mês); plano B
   Composio. Nenhuma plataforma verificada cobre Bling, Omie, Asaas, Mercado Pago ou iFood. Descartados: Merge (US$ 65 por
   conta), Arcade (US$ 0,01 por chamada), Pipedream (comprado pela Workday) e n8n (a licença proíbe embutir).
4. **Conector genérico, "a Mira aprende seu sistema"** (Fase 4, seção 4.7).
5. **Saídas universais:** importar planilha/CSV, um e-mail da Mira por empresa para receber notas, um webhook de entrada
   com segredo (para Trinks, Zapier, Make), arquivos mandados pelo dono.

**Regras de segurança de toda integração:** nenhum segredo vai para o modelo, os logs, o front ou a exportação (tokens
cifrados num cofre, `MultiFernet` com chave no gerenciador de segredos, depois KMS); ferramentas tipadas e estreitas, uma
por ação, nada de "faça qualquer requisição"; **ler roda direto, escrever vira proposta**; a permissão do dono é conferida
no backend antes de toda chamada; pedir o menor escopo e subir sob demanda; OAuth com PKCE S256, `state` de uso único,
redirect exata e revogação ao desconectar; um único cliente HTTP de saída com lista de hosts por conector, bloqueio de IP
privado e do endereço de metadados da nuvem (SSRF), limites de tempo e tamanho; webhooks com assinatura validada, caixa de
entrada idempotente e resposta 200 rápida; renovação de tokens e polling num worker com trava no banco.

**Logos:** arquivo oficial do kit de cada marca, sem mudar cor nem forma, num quadrado branco neutro com o nome escrito ao
lado; no Google, texto primeiro e ícone só na grade de conectores; rodapé com a atribuição ("WhatsApp e Instagram são
marcas da Meta Platforms, Inc. …"); nunca "parceiro oficial" sem contrato; marcas sem kit público (Bling, Omie, Trinks)
ficam com a inicial num quadrado neutro até o fornecedor mandar o kit; Pix só dentro do cartão do provedor, com o arquivo
do manual do Banco Central (se a Mira, que não participa do Pix, pode exibir a marca: **[a confirmar]**); um manifesto
`web/src/lib/brands.ts` guarda origem, data e guia de cada logo. **Hoje** a tela usa ícones genéricos coloridos.

### 4.2 WhatsApp

**Recomendado:** a **WhatsApp Cloud API da Meta, direto**, com a Mira registrada como **Tech Provider**; cada empresa
conecta o próprio número pelo **Embedded Signup v4**, com **coexistência** como padrão ("usar o número que já está no meu
WhatsApp Business"; a outra opção é "um número novo só para atendimento"). **Cada empresa paga a Meta direto**, com a
própria forma de pagamento (a Meta fatura em reais para o Brasil desde 01/07/2026).

**Por quê:** é o único caminho sem taxa de intermediário por mensagem (Twilio soma US$ 0,005 por mensagem enviada ou
recebida; num restaurante com 7.500 respostas por mês isso seria ~R$ 425, mais que o plano), reaproveita o motor antigo e
não prende a Mira a ninguém. O pequeno empresário brasileiro não larga o app do celular; na coexistência ele continua
respondendo por lá, e a Mira vê essas respostas e sai da frente.

**Preços da Meta no Brasil desde 01/10/2026:** toda mensagem entregue é cobrada. Serviço (resposta livre), utilidade
(lembrete, confirmação, cobrança) e autenticação: **R$ 0,0350**; marketing: **R$ 0,3217**. Cada número tem **1.000
mensagens de serviço grátis por mês**, que não acumulam. Sem forma de pagamento cadastrada, a Meta para de entregar as
mensagens de serviço cobradas.

**Regras que viram produto:** opt-in registrado (por categoria) e "SAIR/PARAR" respeitado na hora; fora da janela de
24 h, só template aprovado; **uma resposta, um balão** (cada mensagem é cobrada); templates de utilidade sem nenhum tom
promocional (senão a Meta reclassifica como marketing, ~9× mais caro); caminho para humano sempre visível; aviso de IA no
início de cada sessão; nunca pedir número completo de cartão, conta ou documento no chat; nenhum aprendizado entre
empresas a partir do WhatsApp (§4.7); a conversa dono↔Mira fica **no app**, não num número de WhatsApp da Mira, para a
Mira não parecer um "provedor de IA de uso geral" (categoria com regra e cobrança próprias no Brasil desde 11/03/2026,
em disputa no CADE) **[advogado]**. APIs não oficiais (que automatizam o WhatsApp Web) estão fora: os Termos do WhatsApp
proíbem e o número do cliente pode ser banido.

**O que o motor antigo do repositório já faz** (fora de `app/services/business/`): fala com a Cloud API da Meta direto
(`graph.facebook.com`), envia texto e template, tem modo simulado por padrão e trava dupla para envio real, webhook com
assinatura HMAC (desligada por padrão), cálculo da janela de 24 h, fila de saída com idempotência e novas tentativas,
`consent_log`, `opt_out_log`, templates, regras de canal e os guardas de consentimento, opt-out, template, destino e
revalidação na hora do envio; `inbound_events`/`inbound_messages` com trava de processamento; e um entendedor de datas
em pt-BR (`parser_service.py`). Limites: atende **um número só** (token global no `.env`), não sabe de qual empresa é a
mensagem (`metadata.phone_number_id` não é lido), está ligado à tabela antiga de usuários, ignora áudio, falta o tipo
`payment_reminder` nas regras e usa a versão **v20.0 da Graph API, que expirou em 24/09/2026** (a atual é a v26.0; a v25.0
vale até 29/07/2028). A cadeia nova de lembretes (Event → regra → job) existe com testes, mas o agendador ainda não a
dispara. **Reaproveitar:** cliente da Cloud API (virando um por empresa), fila, guardas, consentimento, opt-out e o
entendedor de datas. **Corrigir já (Fase 1):** versão v26.0 e assinatura obrigatória em produção.

**MVP (Fase 2):** conectar pelo Embedded Signup (o código da Meta vale 30 s e é trocado no servidor na hora); webhook
multiempresa roteado por `phone_number_id`; conversas reais na tela Conversas com o seletor "Mira / Você" e o estado da
janela; respostas da Mira primeiro em **Sugerir** e **Agir com aprovação**; kit de templates de utilidade em pt_BR na conta
de cada cliente; custo da Meta estimado no mês (pelo `pricing` dos webhooks); avisos de pagamento faltando, franquia
grátis acabando, qualidade baixa e número desconectado (coexistência cai com ~14 dias sem abrir o app). **Depois (Fase 3):**
"Agir sozinha" com limites, áudios de clientes transcritos, pagamento dentro da conversa (`order_details` com Pix e
boleto), API de marketing com teto, Access Verification (de 10 para 200 clientes novos por semana).
**[conta externa]** verificação da empresa na Meta, app com WhatsApp, App Review (2 vídeos), número de teste.

### 4.3 Cobranças (Pix e boleto no dia de cada cliente)

**Recomendado: Asaas**, com a conta do próprio dono ("traga sua conta") no começo. Entre os pesquisados, é o que junta
numa conta só, com preço público: boleto e Pix a **R$ 1,99 por cobrança paga** (R$ 0,99 nos 3 primeiros meses), cartão a
R$ 0,49 + 2,99%, Pix Automático pela API (exige CNPJ com 6 meses ou mais), multa, juros e desconto prontos, webhooks
criados pela API e NFS-e a R$ 0,49. Depois, **Mercado Pago** por OAuth (botão "Conectar", Pix a 0,99%) e **Efí** se o
cliente já usar. **Stripe não serve de base** para empresas brasileiras (Pix só para convidados, sem Pix Automático no
Brasil, Pix proibido para serviços médicos, farmácias e bares); o texto do conector troca "Stripe" por "Efí". **Cakto**
não serve para cobrar os clientes das empresas (feita para produto digital, sem boleto).

**Como funciona o "dia 5 para um, dia 10 ou 30 para outros":** o **combinado** de cada cliente mora na Mira (valor, dia
de 1 a 31 com regra de último dia do mês, forma de pagamento, multa de até 2%, régua). A cobrança de cada mês é criada no
provedor alguns dias antes: boleto e Pix 10 dias antes; Pix Automático entre 10 e 2 dias antes (regra do Banco Central).
Mudar valor ou dia vale para o próximo ciclo, e funciona igual em qualquer provedor.

**Dar baixa sem erro:** webhook idempotente (o Asaas entrega "pelo menos uma vez", pausa a fila depois de 15 falhas e
apaga eventos depois de 14 dias), conciliação diária e uma **revalidação na hora do envio** ("essa cobrança ainda está em
aberto?"): cobrar quem já pagou dá direito à devolução em dobro (CDC, art. 42). "Recebi em dinheiro" marca como pago.

**Régua dentro do CDC** [advogado]: sem ameaça, constrangimento nem exposição (arts. 42 e 71); nome, endereço e CPF/CNPJ
da empresa na mensagem (art. 42-A); multa de no máximo 2% (art. 52); só o devedor recebe; "se já pagou, desconsidere";
"SAIR" desliga os lembretes. Proposta conservadora: **D-3, D0 e D+2**, no máximo 3 por cobrança, dias úteis das 8h às 20h
e sábado das 9h às 14h, nunca domingo ou feriado (as leis estaduais de horário **[a confirmar]**); depois disso, a Mira
devolve ao dono ("quer que eu proponha um acordo?"). Permissão padrão: **Agir com aprovação**. Sem negativação no início.

**A Mira nunca toca no dinheiro**: tudo cai na conta da empresa no provedor autorizado pelo Banco Central
**[advogado: confirmar que isso não enquadra a Mira como instituição de pagamento]**.

**E se a empresa receber por outro lugar (Mercado Pago, InfinitePay, PagBank, o próprio banco)?** (pergunta do Luiz,
08/11/2026). A cobrança passa por uma camada única (`PaymentProvider`, pesquisa 05): o combinado mora na Mira e cada
provedor é só um adaptador, então entrar um provedor novo não muda o resto. Ordem: Asaas → Mercado Pago por OAuth (antes da
Fase 3 se a demanda pedir) → Efí, PagBank e outros conforme a resposta do cadastro ("onde você recebe hoje?").
**InfinitePay:** tem cobrança própria com aviso no WhatsApp e link de pagamento, mas não achamos documentação pública de
API para criar cobranças e receber o aviso de pagamento **[a confirmar com a InfinitePay]**. Para ninguém ficar de fora,
entra junto com o Asaas o **modo universal "Pix do seu banco"**: a Mira gera o Pix copia e cola e o QR Code com a chave Pix
da própria empresa e o valor (BR Code, padrão do Banco Central, vale para qualquer banco), e o dinheiro cai direto na conta
da empresa. Como não há aviso automático de pagamento, o dono confirma com um toque ("Recebi"); a baixa automática por
extrato via agregador de Open Finance fica para depois **[a confirmar]**. Também dá para colar um link de pagamento pronto
(InfinitePay, Mercado Pago, PagBank) e a Mira envia no dia certo, com a mesma régua.

**MVP (Fase 2):** "traga sua conta" Asaas (o dono cola a chave numa tela guiada; a Mira cria o webhook e testa), clientes
com CPF/CNPJ, combinados com dia por cliente, cobranças, baixa, régua com aprovação e a tela **Cobranças** (grupos
Atrasadas · Vencem esta semana · Próximas · Pagas este mês; "todo dia 5", "vence em 3 dias", "atrasada há 4 dias").
**Depois (Fase 3):** Pix Automático, Mercado Pago, NFS-e automática ao receber, "Conta Mira" com subcontas do Asaas
(exige acordo comercial). **[conta externa]** conta PJ e chave de sandbox do Asaas.

### 4.4 Notas fiscais e contabilidade

**Recomendado:** o **XML** (NF-e 4.00 e NFS-e Nacional) é lido **por código, sem IA**: é o documento legal, exato e de
graça. **Foto ou PDF** é lido pelo **Haiku 5.5** com saída estruturada e conferência por código (dígito verificador da
chave e do CNPJ, inclusive alfanumérico, e somas); se a conferência falhar, tenta de novo com o Sonnet 5.5; campo incerto
aparece com "Confira" e nada incerto é guardado sem o ok do dono. Custo estimado: ~R$ 0,005 por nota no Haiku e ~R$ 0,09 no
Sonnet (pesquisa 08). As parcelas da nota (`cobr/dup`) viram contas a pagar com aviso. O contador recebe um **pacote do
mês** (ZIP com XML, PDF e uma planilha CSV).

**Emitir notas:** quem cobra pelo Asaas emite a **NFS-e do Asaas** (R$ 0,49, automática quando o cliente paga; para
cobrança avulsa **[a confirmar]**). Para NF-e de produto, NFC-e e para **receber sozinho** as notas emitidas contra o CNPJ,
a **Focus NFe Growth** (R$ 572/mês, CNPJs ilimitados, 4.000 documentos). O certificado A1 de cada empresa fica com o
provedor fiscal, **nunca na Mira**. Desde 01/11/2026, ME e EPP do Simples emitem NFS-e pelo Emissor Nacional.

**Como as notas chegam:** Fase 1, pelo "+" da caixa (foto, PDF ou XML); Fase 3, por um **e-mail da Mira por empresa**
(o dono encaminha as notas para lá), em vez de ler o Gmail, que exige escopo restrito e uma avaliação de segurança paga
todo ano. **MVP:** Fase 1 (ler, conferir, guardar e baixar o pacote). **Depois:** Fase 2 enviar o pacote por e-mail;
Fase 3 emissão e recebimento automático. **[conta externa]** provedor fiscal e certificado A1 da Mira (Fase 3); conversar
com o contador sobre o formato do pacote.

### 4.5 Redes sociais

**Instagram** (publicar os carrosséis do Studio): Business Login for Instagram, permissões de publicação, imagens
**JPEG** de até 8 MB em URL pública, proporção entre 4:5 e 1,91:1 (o 1080×1350 da Mira cabe), até 20 itens por carrossel,
limite de posts por dia conferido na API (a documentação diz 100 e, em outro trecho, 50). Exige App Review e verificação
da empresa **[conta externa]**. **Fase 3.** DMs e comentários depois.

**Carrosséis únicos por empresa ("Sua marca", Fase 2):** uma tela própria com **logo** (PNG, JPG ou WebP até 2 MB; sem
SVG, por segurança), **cores** (2 ou 3, com amostras) e o **jeito de falar** (que já é um fato do Cérebro), com prévia ao
vivo da capa de um carrossel. Com site, a Mira sugere logo e cor do tema a partir da leitura que já faz ("Achei isto no seu
site") e o dono confirma; o servidor só baixa o logo depois da confirmação, conferindo o IP de destino (SSRF). No Criar, o
estilo **"Sua marca"** vem primeiro, com o logo na capa e no fim e contraste AA automático. A linha "Use só logo e imagens
que são da sua empresa." fica na tela.

**Agendadores de posts** (Buffer, Metricool) ficam em baixa prioridade: a Mira publica direto.

### 4.6 Métricas

1. **Primeiro, os números da própria Mira** (sem conta externa): cobranças pagas e em atraso, pedidos, conversas,
   lembretes, notas e tempo de resposta. É daí que saem a sugestão da semana ("4 de 12 clientes pagaram depois do dia 10 ·
   Dos seus pagamentos · Lembrar 2 dias antes") e a revisão semanal. Consultas estreitas (`metrics_query`), nunca "traga
   tudo". **Fase 2–3.**
2. **Perfil da Empresa no Google** (Performance API): impressões, cliques para ligar, pedidos de rota, cliques no site e
   no cardápio. Exige pedir acesso à API (perfil verificado e ativo há 60+ dias e site); a cota (300 por minuto) é do
   projeto e dividida entre todos os clientes **[conta externa]**. **Fase 3.**
3. **GA4, Search Console, Meta Ads** pela plataforma de integração. **Fase 4.**

### 4.7 Sistemas do cliente ("a Mira aprende seu sistema")

- **Bling primeiro** (o ERP mais bem documentado): MCP oficial para leitura (pedidos, NF-e, produtos, contas), API v3
  para escrita depois da aprovação (por exemplo, criar o pedido que chegou pelo WhatsApp), respeitando 3 requisições/s e
  120 mil/dia por conta. Mudar os escopos do app revoga todos os usuários: avaliar dois apps ("Mira Leitura" e "Mira
  Gestão"). Termos de uso do MCP por um SaaS com muitas empresas **[a confirmar]**. **Fase 3.**
- **iFood:** pedidos e catálogo, com homologação (conta CNPJ, uma tentativa a cada 4 h) e busca de eventos a cada 30 s.
  Atenção: o iFood é dono da Saipos e do ecossistema da Anota AI, concorrente direta da Mira em restaurantes. **Fase 3.**
- **Conta Azul, Omie e Tiny/Olist:** pela demanda medida. O cadastro ganha a pergunta "qual sistema você usa hoje?" e a
  tela Conexões ganha "Não achei meu sistema" (tabela de pedidos de integração). **Fase 3.**
- **Agendas de serviço** (Trinks, AgendaPro, Calendly, Cal.com): confirmar acesso antes de codar; Google Agenda com
  escopos estreitos (uma agenda "Mira" e livre/ocupado). **Fase 3.**
- **Registrar o pedido "no sistema do dono":** Fase 2, o pedido fica registrado **na Mira** (lista de pedidos, com
  aprovação); Fase 3, vai também para o Bling, o Tiny ou o iFood.
- **Conector genérico** (Fase 4): para "eu uso o sistema X", a Mira procura no catálogo, nos MCP oficiais aprovados e na
  plataforma; se não achar, pede o link da documentação, lê com `web_fetch` restrito ao domínio do fornecedor, monta uma
  **receita** (hosts, autenticação, operações de leitura e escrita, mapeamento para Cliente, Pedido, Produto, Cobrança,
  Nota, Agendamento), pede a credencial com o menor acesso, **lê primeiro e mostra** ("Achei 132 clientes e 18 pedidos de
  ontem. Está certo?"), e só escreve com aprovação, sem `DELETE` por padrão, com todos os trilhos de segurança da seção
  4.1. Receita verificada vira "receita da Rede Mira" para outras empresas com o mesmo sistema, só a estrutura.

### 4.8 Resumo: o que entra quando

| Integração | Recomendado | MVP | Depois | Bloqueio |
|---|---|---|---|---|
| WhatsApp | Cloud API da Meta direto, Tech Provider, Embedded Signup v4, coexistência | F2: conectar, sugerir e aprovar respostas, templates de utilidade | F3: agir sozinha com limites, áudios, pagamento na conversa | Meta: verificação, App Review, número de teste [conta externa]; parecer §4.7 [advogado] |
| Cobranças | Asaas ("traga sua conta") | F2: Pix e boleto no dia de cada cliente, baixa, régua com aprovação | F3: Pix Automático, Mercado Pago, NFS-e automática | conta e sandbox Asaas [conta externa]; régua [advogado] |
| Notas e contador | XML por código; foto/PDF com Haiku 5.5 + conferência | F1: ler, conferir, guardar e baixar o pacote | F2: enviar por e-mail; F3: e-mail de notas, emissão, Focus NFe | F3: provedor fiscal e A1 [conta externa] |
| Instagram | API de publicação | F3: publicar e agendar carrosséis | DMs e comentários | App Review + verificação [conta externa] |
| Sua marca | logo + cores + jeito de falar | F2 | — | nenhum |
| Perfil da Empresa no Google | API oficial (`business.manage`) | F3: perfil, horários, avaliações com resposta por proposta | métricas diárias nos avisos | acesso à API [conta externa] |
| Métricas | números da própria Mira | F2–F3 | Google, GA4, Meta Ads | — |
| Sistemas do cliente | Bling, iFood; depois Conta Azul, Omie, Tiny; saídas universais | F3 | F4: conector genérico, Nango | apps e homologações [conta externa] |

---

## 5. IA e custo

### 5.1 Preços dos modelos (página oficial da Anthropic, lida em 08/11/2026)

US$ por milhão de tokens.

| Modelo | Entrada | Gravar cache 5 min / 1 h | Ler cache | Saída | Lote (entrada / saída) | Observação |
|---|---:|---:|---:|---:|---:|---|
| Claude Opus 5.5 | 4,00 | 5,00 / 8,00 | 0,20 | 20,00 | 2,00 / 10,00 | pensamento não desliga; só o esforço controla (padrão `medium`) |
| Claude Sonnet 5.5 | 2,00 | 2,50 / 4,00 | 0,10 (ver nota) | 10,00 | 1,00 / 5,00 | esforço padrão `high`; `thinking: disabled` dá erro |
| Claude Haiku 5.5 (pedido de até 100 mil tokens) | 0,10 | 0,125 / 0,20 | 0,01 | 0,50 | 0,05 / 0,25 | **acima de 100 mil tokens tudo custa 5×**; sem fallback no servidor |
| Claude Fable 5.1 | 10,00 | 12,50 / 20,00 | 0,25 | 50,00 | 5,00 / 25,00 | *Covered Model*: exige **retenção de 30 dias**, sem retenção zero |

Notas: a referência local da skill diz US$ 0,20 para ler o cache do Sonnet 5.5; a página oficial diz US$ 0,10. As contas
deste plano usam a página oficial; se valer 0,20, o pedido do dono no Sonnet fica ~11% mais caro **[a confirmar no
Console antes de cobrar]**. Outros: lote com −50% em todos os tokens (resposta em até 24 h); ferramentas somam ~286 tokens
de instrução; `web_fetch` sem custo além dos tokens; busca na web US$ 10 por 1.000; o tokenizador novo conta ~30% mais
tokens; `inference_geo: "us"` custa 1,1× e não é necessário. Datas "não antes de" para aposentar os modelos (pesquisa 02):
Fable 5.1 em 01/09/2027, Opus 5.5 em 22/09/2027, Sonnet 5.5 em 28/09/2027 e Haiku 5.5 em 07/10/2027, com aviso mínimo de
60 dias.

### 5.2 O modelo certo para cada tarefa

| Tarefa | Modelo | Esforço | Teto de `max_tokens` | Lote | Cache | Fase |
|---|---|---|---:|---|---|---|
| Conversa do dono (chat e Íris) | **Sonnet 5.5** (recomendado; Decisão 2) | medium | 8.000 | não | fixo → roteiro → foto → conversa | F1 |
| Conversa do dono no plano Grátis | Haiku 5.5 | low | 4.000 | não | igual | F1 |
| "Pensar a fundo" (planejar, analisar o mês, receita de integração) | Opus 5.5, como chamada separada | medium (testar low) | 16.000 | não | — | F2 |
| Leitura do site (base do cérebro) | Opus 5.5 nos planos pagos; Sonnet 5.5 no Grátis | medium | 8.000 | estudo inicial em lote (F2) | — | F1 |
| Resposta a cliente | **Haiku 5.5**, subindo para Sonnet 5.5 em reclamação, pedido complexo ou "sem certeza" (meta: até 10%) | low | 2.000 | não | fixo → foto pública (1 h no horário comercial, se compensar) | F1 (sugestão) / F2 (real) |
| Triagem do que entra | Haiku 5.5 | low | 1.000 | não | prefixo global | F2 |
| Resumo do vigia | Haiku 5.5 | low | 500 | não | — | existe |
| Leitura de nota (foto ou PDF) | Haiku 5.5 → Sonnet 5.5 se a conferência falhar | low | 2.000 | reprocessar no fechamento do mês | — | F1 |
| Nota em XML | sem IA | — | — | — | — | F1 |
| Carrossel | **Opus 5.5** | medium | 16.000 | não | — | F1 (troca) |
| Carrossel "capricho máximo" | Fable 5.1, até 5 por mês no Studio, só com camadas públicas | medium | 16.000 | não | — | F1 |
| Sono da Mira | Haiku 5.5 (Sonnet 5.5 se a avaliação pedir) | low | 4.000 | **sim** | — | F2 |
| Revisão semanal | Opus 5.5 | medium | 16.000 | **sim** | — | F2 |
| Rede Mira (temas) | Haiku 5.5 em lote + Opus 5.5 para juntar + Sonnet 5.5 para conferir privacidade | — | — | **sim** | — | F3 |
| Juiz das avaliações | diferente do modelo testado (Opus julga Haiku e Sonnet; Sonnet julga Opus) | — | — | juiz em lote | — | F1 |
| Transcrição de voz | Deepgram Nova-3 pt-BR (fora da Anthropic) | — | — | — | — | F1 (pronto) |

Por que assim: a conversa do dono é onde a qualidade aparece todo dia, mas Opus em todo turno não cabe no preço (seção
6.4). O Opus fica onde faz diferença e é raro: a leitura do site que monta o cérebro, o "pensar a fundo" e a revisão
semanal. O Sonnet conversa e decide as ações. O Haiku faz o volume (a própria Anthropic indica o Haiku 5.5 para
classificação, roteamento e extração). A escada "Haiku nos pedidos simples do dono" (que a pesquisa 08 usa nas contas) só
vira padrão **depois** de passar na avaliação, na Fase 2, e trocando de modelo entre conversas, nunca no meio de uma (o
cache é por modelo). Hoje o código usa Opus 5.5 no chat do dono e na leitura do site, Sonnet 5.5 nas respostas e Fable
5.1 nos carrosséis, tudo trocável por variável de ambiente.

### 5.3 Alavancas de custo

| Alavanca | Onde | Efeito (pesquisa 08) |
|---|---|---|
| Haiku primeiro, com escada | respostas a clientes | R$ 0,366 → R$ 0,057 por atendimento (−84%) |
| Sonnet no dia a dia e Opus só "a fundo" | conversa do dono | R$ 0,222 → R$ 0,111 por pedido (−50%); com a escada validada, R$ 0,065 |
| Opus no lugar do Fable (fora do "capricho") | carrosséis | R$ 2,02 → R$ 0,81 (−60%) |
| Cérebro dentro do cache | todas as chamadas | −56% a −59% por chamada |
| Lote (Batch API) | estudos, revisão, notas do mês | −50% |
| Esforço fixo por tarefa e menor quando der | todas | Sonnet `medium` custa ~59% do `high`; mudar o esforço entre pedidos derruba o cache |
| Saída curta e com formato fixo | respostas e resumos | a saída custa 5× a entrada |
| Reduzir a imagem para ~1.600 px | notas em foto | 4.784 → ~2.500 tokens (−48%) |
| XML em vez de foto | notas | −92% |
| Meta direto, sem intermediário | WhatsApp | evita ~R$ 0,33 por atendimento (Twilio) |
| Uma franquia grátis da Meta por número | WhatsApp | 1.000 respostas grátis por número por mês |

### 5.4 Travas (para nenhuma conta dar prejuízo)

1. **Franquias mensais no banco**, por empresa e por medida (pedidos à Mira, atendimentos, carrosséis, notas, minutos de
   voz, leituras do site), com incremento atômico. Os limites por hora de hoje ficam só contra abuso. **Hoje** os limites
   são por hora ou por dia, ficam na memória do servidor e zeram quando ele reinicia; no limite, uma única conta poderia
   gastar ~R$ 10 mil por mês de IA.
2. **Aviso em 80%** e, **em 100%**, a Mira nunca deixa um cliente sem resposta: segue em modo econômico (só Haiku,
   respostas curtas) por mais 10% e pergunta ao dono se ele quer um pacote; depois, mensagem fixa e passa para a pessoa.
   Pedidos e carrosséis param com uma explicação gentil; o que é urgente (cobranças agendadas) continua.
3. **Alarme interno** quando o custo de IA de uma conta passa de 50% do preço do plano no mês.
4. **Teto de `max_tokens` por tarefa** (no lugar dos 16.000 únicos de hoje); `stop_reason: "max_tokens"` é tratado como
   falha, sem repetir com o mesmo teto.
5. **Por atendimento**, no máximo 30 respostas da Mira em 24 h e detecção de robô conversando com robô.
6. **Entradas limitadas:** áudio de até 60 s, imagem reduzida, nota de até 10 páginas, leitura do site com até 3 páginas
   de 20 mil tokens (já existe), Haiku sempre abaixo de 100 mil tokens por pedido.
7. **Limite de gasto no Console da Anthropic** por workspace (produção e testes separados), como último freio.
8. **Registro de cada chamada** (tarefa, modelo pedido e o que respondeu, tokens por tipo, custo em micro-dólares, versão
   do prompt e do roteiro, motivo de parada, resultado, tempo), **sem o conteúdo**, guardado 90 dias e apagado com a conta.
   É o que transforma estas estimativas em medição.

> **Atualização de 12/11/2026 — a lua do mês (itens 1 e 2).** O limite de cada empresa deixou de ser uma contagem de
> pedidos e passou a ser o **uso do mês por gasto**: o gasto real de IA do que a empresa pede (conversa, áudio, notas,
> releitura do site) contra o que o plano inclui (por mês: Grátis US$ 0,05, Pro US$ 3,00, Studio US$ 5,25; nunca
> aparece para o cliente, que vê uma lua e uma porcentagem). Para o dono, em 100% o Pro e o Studio seguem no **modo
> econômico até 115%** (o modelo rápido, respostas mais simples) e só então a conversa pausa até o dia 1º; o Grátis
> pausa em 100%. As contagens do item 1 viraram trilhos altos e escondidos de uso justo; carrosséis e leituras do site
> continuam regra de produto. **A resposta a cliente da Fase 2 fica num balde próprio e nunca recebe 429**: o cliente
> nunca fica sem resposta por causa da lua do dono. A regra inteira está em `docs/MIRA_PRODUCT.md` §5.

### 5.5 Regras técnicas que não mudam

Valem para todo código que chama o Claude (a maior parte já está no `ai_router.py`): nunca mandar o parâmetro `thinking`
(o pensamento adaptativo já é o padrão); nada de `temperature`, `top_p` ou `top_k`; nada de `tool_choice` forçado (Opus
5.5, Sonnet 5.5 e Fable 5.1 devolvem 400) nem de prefill do assistente; esforço sempre explícito; conferir
`stop_reason == "refusal"` antes de ler o conteúdo e tratar `pause_turn`; saída estruturada com JSON Schema estrito e
validação; fallback do servidor só nos modelos que têm (nunca no Haiku 5.5); o Fable 5.1 devolve 400 em organização com
retenção zero, e aí cai para o Opus (já existe); erros viram frases amigáveis em pt-BR; o log nunca leva conteúdo nem
chave; sem a chave da Anthropic, modo demonstração com regras e o mesmo formato de resposta.

### 5.6 Trocar de modelo sem susto

Acompanhar lançamentos e aposentadorias; seguir o guia de migração da Anthropic para o modelo novo; rodar as avaliações
atual × candidato; testar os níveis de esforço no candidato (o mesmo nome não gasta o mesmo em modelos diferentes); ligar
primeiro em contas internas, depois num grupo pequeno de empresas; manter a variável de ambiente antiga para voltar; anotar
no histórico de versões e nas "Novidades" do app.

---

## 6. Preços

Detalhe, premissas e fontes: [pesquisa 08 — preços e custos](research/08-precos-e-custos.md).

### 6.1 Planos recomendados para lançar

| | **Grátis** | **Pro** | **Studio** |
|---|---|---|---|
| Preço | R$ 0 | **R$ 97/mês** · R$ 970/ano (2 meses grátis) | **R$ 197/mês** · R$ 1.970/ano |
| Para quem | conhecer a Mira | a Mira cuidando da empresa | tudo do Pro, mais aparecer nas redes |
| Pedidos à Mira (texto ou áudio) | 30/mês | **300/mês** | **600/mês** |
| Atendimentos no WhatsApp¹ | demonstração | **400/mês** | **800/mês** |
| Carrosséis com logo, cores e serviços da empresa | exemplo | — | **20/mês**, até 5 em "capricho máximo" |
| Notas fiscais lidas | — | 100/mês | 200/mês |
| Áudio do dono transcrito | 10 min | 60 min | 120 min |
| Leituras do site | 1/mês | 4/mês | 6/mês |
| A Mira de olho | resumo + estudo leve semanal | estudo diário + revisão semanal a fundo | igual ao Pro |
| Rotinas (cobranças, lembretes, confirmações) | — | uso justo | uso justo |
| Números de WhatsApp | — | 1 | 1 (+R$ 29/mês por número extra) |
| Mensagens da Meta | — | pagas pela empresa direto à Meta; a Mira mostra a estimativa | igual |

¹ **Atendimento** = uma conversa com um cliente dentro de 24 h, com até 30 respostas da Mira. É a unidade que o dono
entende; "token" e "mensagem" nunca aparecem para ele. Na tela de Planos, só **3 medidores**: atendimentos, pedidos e
carrosséis; o resto fica em "uso justo", com limites internos.

> **Atualização de 12/11/2026 — a lua do mês.** A tabela acima é a de 08/11. O que mudou:
>
> | | Grátis | Pro | Studio |
> |---|---|---|---|
> | Uso do mês (no lugar de "Pedidos à Mira") | para conhecer a Luvela | bem mais que o Grátis | quase o dobro do Pro |
> | Incluído por mês, interno (nunca aparece) | US$ 0,05 | US$ 3,00 | US$ 5,25 |
> | Quando enche | para até o dia 1º | modo econômico até 115%, depois pausa | igual ao Pro |
> | Carrosséis | — | — | 20/mês, até 5 em capricho máximo, **contados à parte** |
> | Leituras do site | só a do cadastro (não conta no mês) | reler: até 4/mês | reler: até 6/mês |
> | Trilhos de uso justo, escondidos (pedidos · notas · áudio) | 400 · 0 · 15 min | 3.000 · 1.000 · 300 min | 5.000 · 2.000 · 600 min |
>
> Na tela de Planos há **uma medida só**, a lua do uso do mês, mais os carrosséis do Studio; os "3 medidores" saíram.
> O WhatsApp aparece como "Em breve: WhatsApp Business", **sem a promessa de 400/800 atendimentos** (a decisão do
> número fica para depois do piloto: quem enche a lua e usa 400 atendimentos deixaria só cerca de 50% de margem).

**Hoje** a tela de Planos promete **1.000 e 3.000 conversas** (`web/src/config.ts`), mas "conversa" não é definida nem
contada, e essas franquias **não cabem** nos preços: mesmo com o roteamento certo, o custo de IA no teto seria ~R$ 98 no Pro
e ~R$ 281 no Studio. A tela muda antes de qualquer cobrança. Extras: teste do Pro por 7 dias (até 50 atendimentos; ~R$ 5
por teste) e **preço de fundador** travado por 12 meses para os primeiros clientes.

### 6.2 Pacotes extras e o que acontece no limite

Pacotes só entram com o ok do dono, nunca sozinhos.

| Pacote | Preço | Custo estimado | Margem de contribuição |
|---|---:|---:|---:|
| +500 atendimentos | R$ 69 | R$ 28,60 | 48% |
| +1.000 atendimentos | R$ 119 | R$ 57,20 | 41% |
| +100 pedidos à Mira | R$ 19 | R$ 6,54 | 55% |
| +10 carrosséis (Opus 5.5) | R$ 29 | R$ 8,06 | 61% |
| +5 carrosséis "capricho máximo" (Fable 5.1) | R$ 29 | R$ 10,08 | 54% |
| Número extra de WhatsApp | R$ 29/mês | ~R$ 1 de infraestrutura | ~85% [a confirmar] |

No limite, valem as travas da seção 5.4 (aviso em 80%, modo econômico em 100%, nunca deixar cliente sem resposta).

> **Atualização de 12/11/2026.** O pacote "+100 pedidos à Mira" vira **"+50% do uso do mês"**: Pro R$ 29, Studio
> R$ 49, margem de cerca de 62 a 63%. Só entra quando a cobrança existir, e sempre com o ok do dono; até lá a tela não
> oferece pacote nenhum (o servidor já tem a coluna pronta, `bonus_micro_usd`).

### 6.3 A conta

Margem de contribuição = (preço − imposto 6% − taxa de pagamento 5% − infraestrutura R$ 4 − IA e transcrição) ÷ preço.
Cenário recomendado da pesquisa 08 (respostas 90% Haiku / 10% Sonnet; carrosséis 75% Opus / 25% Fable; pedidos do dono na
escada Haiku → Sonnet → Opus 60/32/8). R$ por conta por mês:

| Plano | Uso | IA total | Imposto + taxa | Infra | Sobra | **Margem** |
|---|---|---:|---:|---:|---:|---:|
| Pro R$ 97 | leve | 9,64 | 10,67 | 4,00 | 72,69 | **75%** |
| Pro R$ 97 | típico | 25,35 | 10,67 | 4,00 | 56,98 | **59%** |
| Pro R$ 97 | teto | 48,75 | 10,67 | 4,00 | 33,58 | **35%** |
| Studio R$ 197 | leve | 24,34 | 21,67 | 4,00 | 146,99 | **75%** |
| Studio R$ 197 | típico | 61,35 | 21,67 | 4,00 | 109,98 | **56%** |
| Studio R$ 197 | teto | 116,58 | 21,67 | 4,00 | 54,75 | **28%** |

Usos (pedidos / atendimentos / notas): Pro leve 50/60/10, típico 150/200/40, teto 300/400/100; Studio leve 100/150/20 com
5 carrosséis, típico 300/400/80 com 12, teto 600/800/200 com 20. **Grátis:** ~R$ 1,81 por conta ativa por mês, mais
R$ 0,60 do estudo inicial; 100 contas grátis ativas (~R$ 180) são pagas por 3 a 4 clientes Pro. **Com o roteamento de
hoje** (Opus no dono, Sonnet nos clientes, Fable nos carrosséis), o Pro dá −30% e o Studio −37% já no uso típico.

> **Atualização de 12/11/2026 — a conta com a lua do mês.** Com o limite por gasto, a margem deixa de depender de
> quantos pedidos a empresa faz. Margem de contribuição sobre o preço cheio (mensal / anual), com o dólar a R$ 5,49,
> Simples de 6%, taxas de pagamento, nota de serviço, infraestrutura de R$ 4 e a reserva do segundo plano. Não inclui o
> WhatsApp da Fase 2.
>
> | Plano | Cliente | Lua | Margem (mensal / anual) |
> |---|---|---:|---:|
> | Pro | leve (50 pedidos, 10 min de áudio, 10 notas) | 14% | 79,8% / 78,6% |
> | Pro | típico (150 pedidos, 30 min, 40 notas, 1 releitura) | 54% | 72,8% / 70,2% |
> | Pro | pesado (enche no dia ~15 e termina no econômico) | — | 62,4% / 57,6% |
> | Pro | **lua cheia (100%)** | 100% | **64,8% / 60,6%** |
> | Pro | teto (115%) | 115% | 62,2% / 57,4% |
> | Studio | leve (+5 carrosséis) | 18% | 83,0% / 81,2% |
> | Studio | típico (300 pedidos, 60 min, 80 notas, 12 carrosséis) | 59% | 74,3% / 70,8% |
> | Studio | pesado (+20 carrosséis) | — | 63,4% / 57,7% |
> | Studio | **lua cheia + os 20 carrosséis** | 100% | **65,4% / 60,1%** |
> | Studio | teto (115%) + 20 carrosséis | 115% | 63,2% / 57,4% |
> | Grátis | lua cheia | 100% | custo de R$ 1,43 por conta ativa no mês |
>
> A regra que escolheu os números: quem enche a lua deixa pelo menos 60% no mensal e no anual. Um caso raro passa do
> teto: uma releitura do site aceita logo abaixo de 100% pode terminar perto de 124% (Pro: 60,6% / 55,6%). O que mexe
> nesta conta é câmbio e imposto: com o dólar a R$ 6,50, a lua cheia do Pro cai para 60,0% / 54,8%; no Anexo V do
> Simples, para 55,3% / 51,1%.

### 6.4 Sensibilidade (o que pode estragar a conta)

**O modelo da conversa do dono** pesa mais que tudo. Recalculando a tabela acima só trocando o custo do pedido do dono
(estimativa, mesmas premissas da pesquisa 08):

| Plano / uso | Escada validada (meta da Fase 2) | Só Sonnet 5.5 (lançamento recomendado) | Só Opus 5.5 (hoje) |
|---|---:|---:|---:|
| Pro típico | 59% | ~52% | ~35% |
| Pro teto | 35% | ~21% | **~−14%** |
| Studio típico | 56% | ~49% | ~32% |
| Studio teto | 28% | ~14% | **~−20%** |

Leitura: com Sonnet no chat do dono, os planos se pagam em todos os cenários, com folga pequena no teto; com Opus em todo
turno, o teto dá prejuízo. A franquia mensal de pedidos é o que segura o teto; validar a escada com Haiku na Fase 2 leva a
margem para a meta. Se, depois de 90 dias medidos, o uso pesado for comum e a escada não passar na avaliação, subir para
**R$ 127 / R$ 247** para clientes novos (margem típica de 66% / 63%).

**Câmbio e imposto** (cenário recomendado): com dólar a R$ 6,50, o teto do Studio cai para 14% (5% no Anexo V do
Simples). Proteções: Fator R ≥ 28% para ficar no Anexo III (6%) **[contador]**, cláusula de reajuste anual
**[advogado]** e afinar o roteamento nos primeiros 90 dias. A transcrição pelo Deepgram (~R$ 0,031/min com as palavras da
empresa, contra os R$ 0,0165 que a pesquisa 08 usou) muda menos de 1 ponto. Tributos sobre serviços pagos em dólar
(PIS/COFINS-Importação, ISS, CIDE, IRRF) **[contador]**.

### 6.5 O que a empresa paga direto à Meta (fora do preço da Mira)

| Uso | Respostas no mês | Grátis (1.000/número) | Custo da empresa com a Meta |
|---|---:|---:|---:|
| Pro típico (200 atendimentos) | 1.200 | 1.000 | R$ 7,00 |
| Pro teto (400) | 2.400 | 1.000 | R$ 49,00 |
| Studio teto (800) | 4.800 | 1.000 | R$ 133,00 |
| Cobranças: 100 clientes × 2 lembretes (utilidade) | 200 | — | R$ 7,00 |
| Campanha de marketing para 500 contatos com opt-in | 500 | — | R$ 160,85 |

Por isso a Meta não entra no preço fixo: com 400 atendimentos ela cobraria metade do Pro. Pagando direto, a empresa vê o
custo real e a Mira não corre risco de crédito nem de mudança de tabela (a Meta só muda preços em 1/1, 1/4, 1/7 e 1/10). A
Mira escreve **menos mensagens, mais completas**.

### 6.6 Cobrar a assinatura da Mira e o ponto de equilíbrio

Pelo **Asaas**: Pix (R$ 1,99 por cobrança paga, 2,1% do Pro), Pix Automático (tarifa **[a confirmar]**), cartão
recorrente (R$ 0,49 + 2,99%, ou R$ 3,39 no Pro) e boleto, mais a NFS-e da própria Mira a R$ 0,49 (Stripe no cartão:
R$ 4,94; Cakto no cartão: R$ 7,33). Incentivar o Pix Automático soma 2 a 3 pontos de
margem. Infraestrutura inicial ~R$ 417/mês (Render: web, worker e Postgres, ~US$ 76 **[a confirmar]**): **8 clientes Pro**
no uso típico pagam a infraestrutura; cada R$ 1.000 de custo fixo do Luiz (contador, jurídico, ferramentas) pede ~14
clientes no mix 70% Pro / 30% Studio.

---

## 7. Segurança, LGPD, termos e políticas

Nada desta seção é parecer jurídico; todo documento legal é **minuta para advogado** (as minutas estão na pesquisa 09).

### 7.1 Os papéis da Mira na LGPD

- **Controladora** dos dados dos donos que assinam (conta, uso, cobrança da assinatura, registros de acesso): precisa de
  Política de Privacidade, base legal e encarregado ou canal.
- **Operadora** dos dados dos clientes de cada empresa (WhatsApp, cobranças, pedidos, notas, freelancers), agindo sob as
  instruções do dono (art. 39); responde junto se descumprir a lei ou as instruções (art. 42). Precisa de Termos de Uso com
  um **acordo de tratamento de dados (DPA)** anexo.
- **Controladora da finalidade própria** quando usa dados para si (Rede Mira, segurança, métricas de produto): base legal
  própria (legítimo interesse com teste documentado).

### 7.2 Antes do primeiro cliente piloto (beta fechado, sem WhatsApp real e sem cobrança)

Código (Fase 1, frente F1.8, sem conta externa):
- **Nunca esconder que é IA.** **Hoje** o prompt de resposta a clientes (`assist.py`) manda "Não diga que é uma IA", o que
  fere a Política de Uso da Anthropic (vigência em 12/11/2026): chatbots que falam com o público avisam que são IA, no
  mínimo no início de cada sessão. A regra nova: se perguntarem, "sou a assistente virtual (IA) da {Empresa}" e a oferta
  de chamar alguém da equipe.
- **Financeiro público separado** das cobranças por cliente (seção 2.2).
- Endurecimento rápido: `/docs`, `/redoc` e `/openapi.json` fechados em produção; cookie `__Host-mira_session`; checagem de
  `Origin`/`Sec-Fetch-Site` nos pedidos que mudam dados; hash de senha mais forte (scrypt com N=2^17, regravado no login;
  **hoje** N=2^14, 8× abaixo do mínimo da OWASP); bloqueio das senhas mais comuns; CSP com `object-src 'none'` e
  `base-uri 'none'`; `frame-ancestors` também nas respostas da API; telefones mascarados nos logs do motor antigo;
  `pip-audit` e `npm audit`.
- **Registros de acesso** (data, hora e IP) guardados por **6 meses** e depois apagados (Marco Civil, art. 15); sobrevivem
  à exclusão da conta pelo prazo legal. **Hoje** nada é guardado.
- WhatsApp: versão v26.0 da Graph API; recusar envio real sem assinatura do webhook ou com o token de verificação padrão
  `change-me`.
Documentos e contas:
- Termo de piloto assinado com cada empresa piloto (o que é usado, por quanto tempo, sem dados de clientes finais nessa
  fase) e uma Política de Privacidade provisória **[advogado]**.
- Encarregado nomeado (o próprio Luiz ou terceirizado) e `privacidade@` no domínio da Mira.
- Organização da Anthropic em nome do CNPJ, com workspaces de produção e testes, uma chave por ambiente, limite de gasto e
  retenção conferida (o workspace do Fable 5.1 precisa de retenção ligada) **[conta externa]**.
- Postgres gerenciado com backup no lugar do SQLite em volume **[conta externa]**.

### 7.3 Antes de ligar o WhatsApp real

- **Termos de Uso + DPA + Política de Uso Aceitável + lista pública de suboperadores** (Anthropic, Meta, hospedagem,
  e-mail, transcrição, pagamentos), com **aceite registrado** no cadastro (versão, data, IP) **[advogado]**.
- **Parecer** sobre os Termos da Meta §4.7 (o que conta como dado "derivado"; se o cérebro de cada empresa é "uso
  exclusivo") e sobre o risco de "provedor de IA" **[advogado]**.
- **Transferência internacional** decidida e registrada: o DPA da Anthropic (24/02/2025) só traz as cláusulas da UE, do
  Reino Unido e da Suíça, sem as cláusulas-padrão da ANPD, cujo prazo de adoção acabou em 23/08/2025; os EUA não têm
  decisão de adequação (a UE tem desde 26/01/2026). Caminho sugerido: pedir à Anthropic e à Meta um adendo com as
  cláusulas da ANPD e usar o art. 33, IX como ponte, com transparência na Política **[advogado]**.
- **Regras de envio:** opt-in por categoria com o nome da empresa; opt-out por palavra-chave com efeito imediato; só
  template fora da janela de 24 h; aviso fixo de IA na primeira mensagem de cada sessão (texto do sistema, não gerado);
  "atendente" sempre leva a uma pessoa; nunca pedir cartão, conta ou documento no chat (CPF para boleto vem do sistema da
  empresa ou de um formulário seguro); nunca usar a informação de um cliente na conversa com outro.
- Tokens cifrados no cofre; **MFA** para quem ligar WhatsApp real ou pagamentos; **pentest** focado (ASVS L2 + OWASP LLM
  Top 10, inclusive injeção de instruções por mensagens de clientes e por sites) antes dos primeiros clientes pagantes com
  WhatsApp real **[conta externa]**.
- **Plano de incidentes:** comunicar a ANPD e os titulares em **3 dias úteis** (em dobro para pequeno porte) quando houver
  risco relevante; como operadora, avisar a empresa cliente em até 24 h; registrar **todo** incidente por no mínimo 5 anos
  (Res. CD/ANPD 15/2024). A Anthropic avisa a Mira em até 48 h.
- Registro das operações (art. 37), relatório de impacto do uso de IA e testes de legítimo interesse
  (segurança, métricas, Rede Mira) **[advogado]**.

### 7.4 Antes de cobrar (assinatura da Mira e cobranças das empresas)

- CNPJ, regime tributário (Anexo III com Fator R), NFS-e da assinatura **[contador]**.
- Termos com preço, renovação, reajuste, cancelamento pela mesma ferramenta e arrependimento de 7 dias se o cliente for
  consumidor (se MEI e microempresa contam como consumidores: **[advogado]**).
- Régua de cobrança dentro do CDC (seção 4.3), revisada **[advogado]**; Mira nunca recebe dinheiro dos clientes das
  empresas **[advogado]**.
- Sem conselho fiscal, jurídico ou de investimento e sem decisão de crédito automática: a Mira sugere, o dono ou o contador
  decide (Política de Uso da Anthropic; LGPD art. 20).

### 7.5 Antes de escalar

OWASP **ASVS 5.0 nível 2** completo (L1 antes de abrir; L2 em 6 a 12 meses), pentest anual, Postgres com recuperação a um
ponto no tempo e teste de restauração a cada 3 meses, worker separado com trava no banco, limites compartilhados (Redis)
com mais de uma instância, `security.txt`, revisão trimestral das regras que mudam (PL 2338/2023 ainda na Câmara, agenda
da ANPD sobre IA, caso CADE, retenção da Anthropic). **Clínicas e negócios para crianças** só com "modo saúde" e "modo
menores" (sem detalhe clínico nas mensagens, sem marketing para menores, consentimento parental quando exigido), e
eventualmente retenção zero na Anthropic (sem o Fable) **[advogado]**.

### 7.6 Quanto tempo cada dado fica

| Dado | Prazo | Fundamento |
|---|---|---|
| Conta, cérebro, rotinas, carrosséis, conversas com a Mira | enquanto a conta existir; backups expiram em até 30 dias (estimativa) | contrato; LGPD art. 16 |
| Registros de acesso | **6 meses**, também depois de apagar a conta | Marco Civil, art. 15 |
| Registro de incidentes | **5 anos ou mais** | Res. CD/ANPD 15/2024 |
| Conversas de clientes finais | padrão de 12 meses depois da última interação, ajustável pelo dono | minimização; decisão do controlador [advogado] |
| Áudios | apagados logo depois da transcrição | minimização |
| Notas fiscais | o prazo do contador (orientação comum: 5 anos) | obrigação legal da empresa [contador] |
| Dados na Anthropic | até 30 dias; até 2 anos se sinalizados por violação; mínimo de 30 dias no Fable 5.1 | Privacy Center (01/07/2026) e *Covered Models* |
| Registro de chamadas de IA (sem conteúdo) | 90 dias | operação |
| Sinais da Rede Mira (dentro da empresa) | 12 meses | operação |

---

## 8. Roadmap em fases

### 8.1 Fase 1 — "A Mira que aprende, lembra e flutua" (1 a 2 dias de uma equipe de agentes, sem contratos externos)

**Objetivo:** o cérebro aprende pelo chat, a Mira explica o que falta, os lembretes do dono avisam de verdade, a Íris está
em todas as telas, o microfone fica pronto para ligar, as notas são lidas e guardadas, o custo fica medido e travado, e as
falhas de honestidade e segurança somem. Tudo funciona **com** a chave da Anthropic e, **sem** ela, em modo demonstração
com regras; os provedores reais entram depois por interfaces trocáveis.

**O que o Luiz vê funcionando no fim (roteiro de demonstração):**
1. Cadastro → a Mira lê o site → "Pelo seu site, vocês são um restaurante com delivery. Acertei?" → Sim → "Primeiros
   passos" do ramo (cardápio, WhatsApp, pedidos).
2. Na tela Conexões, toca na Íris → painel "Em Conexões" → "o que falta para eu cobrar meus clientes todo dia 5?" → cartão
   do que falta, calculado pelo código: "Plano Pro ✓ · Pagamentos: em breve · WhatsApp: em breve", com "Me avise quando
   ficar pronto".
3. "Contratei um freelancer hoje, me lembre de pagar ele sexta" → "✓ Lembrete marcado: pagar o freelancer · sex., 14 nov,
   9h · Desfazer". Na sexta às 9h, o Início mostra o aviso com **Feito** e **Adiar** ("Em 1 hora (10h15)", "Amanhã às
   9h"…).
4. "Nosso horário de sábado agora é das 9h às 13h" → "Anotei no Cérebro: Sábado, 9h às 13h · Corrigir" → no Cérebro, o
   fato aparece com "Você me contou no chat · hoje"; tocando, dá para corrigir ou apagar, e o antigo fica no histórico.
5. Pelo "+", envia o XML de uma NF-e → cartão com emitente, CNPJ, número, data, valor e categoria → "Guardar para o
   contador" → Cérebro › Financeiro › "Notas de novembro" → "Baixar para o contador" (ZIP). As parcelas viram a pergunta
   "Quer que eu te lembre das 2 parcelas?".
6. Com a chave do Deepgram configurada (opcional), manda um áudio pela caixa; sem ela, o microfone não aparece.
7. Planos mostra as franquias novas; o Início mostra "Seu uso este mês" com 3 medidores.
8. Na tela Conversas, a sugestão de resposta sai do Haiku (sobe para o Sonnet quando ele não tem certeza) e, se o cliente
   perguntar, diz que é a assistente virtual.

**Equipe e ordem** (estimativa; cada frente com dono de arquivos para não haver conflito):

| Ordem | Frente | Quem | Depende de | Duração |
|---|---|---|---|---|
| 0 | **F1.0 Fundação** (migração única, modelos, contratos) | agente líder | — | 2–3 h |
| 0 | extrair `ChatThread` de `Chat.tsx` (refatoração sem mudança visível) | front A | — | 1 h |
| 1 | F1.1 Custo sob controle | back A | F1.0 | 1 dia |
| 1 | F1.2 Cérebro v2, roteiros e "o que falta" | back B + front B | F1.0 | 1 dia |
| 1 | F1.3 Agente com ações tipadas + F1.4 Lembretes | back C + front C | F1.0 (usa as funções do cérebro definidas no F1.0) | 1–1,5 dia |
| 1 | F1.5 A Mira flutuante | front A | `ChatThread` | 1–1,5 dia |
| 1 | F1.6 Voz pronta para ligar | full-stack D | F1.0, cabeçalhos da F1.8 | 1 dia |
| 1 | F1.7 Notas fiscais v0 | full-stack E | F1.0, cartões da F1.3 | 1–1,5 dia |
| 1 | F1.8 Honestidade e segurança rápidas | back F | — | 0,5–1 dia |
| 1 | F1.9 Avaliações v0 | back F (depois da F1.8) | F1.1, F1.3 | 1 dia |
| 2 | Integração, `MIRA_PRODUCT.md` atualizado, roteiro de demonstração | líder + revisor | todas | 0,5 dia |

**Situação da integração em 09/11/2026:** **Feito.** Os cartões das frentes estão montados nas telas (Primeiros passos e "Seu uso este mês" no Início, "Notas de <mês>" no Cérebro › Financeiro, a folha das notas em todas as telas), as frentes foram ligadas entre si e o roteiro de demonstração inteiro roda pela API no modo demonstração, com o relógio parado (`app/tests/test_phase1_demo_script.py`). O roteiro 6 (voz) foi conferido só com o transcritor falso.

**Situação da revisão em 09/11/2026:** **Feito.** Uma rodada de revisão da Fase 1 (acessibilidade e layout, dados, segurança, modo demonstração e painel) consertou o que achou, e a integração final ligou os consertos: o app abre sem erro no console (`GET /session`), o modo demonstração usa o Cérebro (corrige, apaga e não duplica), as listas do Cérebro somam em vez de trocar, a mesma foto mandada duas vezes vira uma nota só e "todo dia 31" pedido em fevereiro não pula o mês. Tudo verde: backend 4247 testes passando (161 pulados: PostgreSQL sem URL e gravações da rodada paga), painel com lint, tipos, 875 testes e build sem aviso, e2e 84 de 84 com nenhuma violação do axe em 375, 768 e 1280 px, Lighthouse com acessibilidade e boas práticas 100 nas 4 telas e avaliações no modo demonstração em 100% (`customer_reply`) e 98% (`owner_chat`), com honestidade 100%.

**Situação da rodada de segurança em 09/11/2026:** **Feito, com uma decisão pendente do Luiz.** Três frentes (IA, acesso e arquivos) e um red team atacaram a Fase 1, e os consertos fecharam o que eles acharam: texto de fora (nota fiscal, site, cliente) vai à IA como dado, nunca como pedido; a Mira só age sozinha com o que saiu das palavras do dono (os mesmos números e contatos, o telefone com o mesmo DDD, o "não" dele contando, letras de outro alfabeto barradas) e pede o ok para apagar, para todo dado de pagamento (até link com letras disfarçadas) e para trocar uma informação por um pedaço dela; a leitura do site não publica link de fora nem recado escrito para a IA; apagar tira o texto (com ou sem acento), os nomes e os contatos de todo lugar, inclusive das fotos guardadas; login, voz (um áudio por vez), PDF sem contagem de páginas e erros inesperados estão protegidos (`docs/MIRA_PRODUCT.md`, §8, "Segurança, em palavras simples"). Testes: backend 4414 passando (161 pulados) e 1 falha conhecida, o caso de avaliação `not-apaga-entrega-domingo`, que ainda espera o apagar sem cartão e precisa do ok do Luiz para mudar; painel com lint, tipos, 886 testes e build sem aviso; e2e 84 de 84 e 75 varreduras do axe sem nenhuma violação; avaliações no modo demonstração com honestidade 100%.

**Situação da IA que evolui em 09/11/2026:** **Feito e desligado; ligar em produção espera o Luiz.** O plano `docs/MIRA_IA_EVOLUCAO.md` (o Sono da Mira, a Rede Mira, os lotes pela metade do preço, o cache de 1 hora, o conselheiro e o orçamento do mês) foi construído por quatro frentes, revisado (12 achados) e consertado, sempre com a Anthropic de mentira, sem gastar. Já vale para todos: o custo registrado por rodada, no preço de cada modelo, e o cache de 1 hora nas partes iguais para muitas empresas. Tudo o que gasta sozinho nasce desligado; o orçamento do mês ainda não tem valor (sem ele, nada roda em segundo plano, e a conversa não para por ele); a Rede só conta quem ligar a chave; desligar a chave mestra cancela os lotes no ar, e `scripts/ai_background.py` é o freio de mão. Testes: backend 4917 passando (161 pulados), mais 267 nos arquivos da última mudança (o arquivo do dono); painel com lint, tipos e 1308 testes; a migração 0025 sobe, desce e sobe de novo no SQLite; avaliações no modo demonstração com honestidade 100% (`customer_reply` 100%, `owner_chat` 98%). As decisões do Luiz estão na seção 7 de `docs/MIRA_IA_EVOLUCAO.md`.

Donos de arquivo: `claude_agent.py`, `agent_service.py`, `demo_agent.py`, `watch.py` e `NoticeFeed.tsx` são da F1.3/F1.4;
`ai_router.py`, `assist.py`, `carousel_writer.py`, `plans.py`, `Plans.tsx`, `config.ts` e o seletor do `Create.tsx` são
da F1.1; `workspace_state.py`, `catalog.py`, os roteiros e `Brain.tsx` são da F1.2; `Chat.tsx`, `AppLayout.tsx` e a parte
do assistente no `store.tsx` são da F1.5; `PromptBox.tsx` é da F1.6 (que expõe o "+" para a F1.7); cabeçalhos, CSP,
`security.py`, `main.py` e `whatsapp_service.py` são da F1.8. Rotas novas vão em arquivos novos de `app/api/` (mira,
lembretes, documentos, voz, uso, empresa); as mudanças no `business.py` ficam pequenas e o líder junta. O líder cria de
uma vez todas as tabelas, colunas e variáveis de ambiente, e inclui as tabelas novas na exportação e na exclusão da conta
(`WORKSPACE_TABLES` em `app/api/account.py`). `types.ts` e `api.ts`: cada frente acrescenta só o seu bloco.

#### F1.0 · Fundação (agente líder, primeiro)
- **Migração única `0024_mira_brain_v2`** (as pesquisas propuseram cinco "0024" diferentes; aqui vira uma só):
  - `brain_facts`: `key`, `status`, `evidence`, `source_ref`, `visibility`, `valid_to`, `superseded_by_id`,
    `confirmed_at` (linhas antigas viram confirmadas; o índice único passa a valer só para fatos vigentes) e um índice
    único parcial por (empresa, `key`) para o valor vigente;
  - `brain_snapshots` (empresa, hash, texto, data) e `agent_threads.snapshot_id` (foto congelada por conversa);
  - `brain_gaps` (empresa, chave, pergunta, motivo, ocorrências, estado);
  - `mira_actions` (empresa, conversa, mensagem, tipo, conteúdo, nível, estado, chave de idempotência única, recibo,
    resultado, datas);
  - `owner_reminders` (empresa, título, nota, vencimento, repetição, valor e favorecido opcionais, tipo lembrete ou conta
    a pagar, estado, adiado até, ação de origem, datas);
  - `ai_usage` (empresa, tarefa, nível, modelo pedido e servido, tokens por tipo, lote, custo em micro-dólares, versões
    de prompt e roteiro, release, motivo de parada, resultado, latência) **sem conteúdo**;
  - `usage_counters` (empresa, período AAAA-MM, medida, usado);
  - `mira_signals` (empresa, tipo, referência, motivo, valor, canal de origem, release);
  - `documents` (empresa, tipo, chave de acesso, emitente e CNPJ, total, data, categoria, arquivo, estado, campos,
    incertos, origem, datas);
  - `access_logs` (conta **sem** chave estrangeira, evento, IP, navegador truncado, data);
  - `workspaces.segment` e `agent_messages.via` (texto ou voz).
- Modelos, esquemas, novas variáveis de ambiente (voz, diretório de arquivos, limites) e as funções-contrato que as outras
  frentes usam (`brain.learn`, `brain.snapshot`, `quota.consume`, `actions.register`), já com testes de migração no SQLite
  e no PostgreSQL.
- **Pronto quando:** `alembic upgrade head` e `downgrade` rodam nos dois bancos; a suíte atual continua verde.
- **Situação em 09/11/2026:** **Feito.** A migração `0024_mira_brain_v2`, os modelos e as funções-contrato estão no código e testados; a migração sobe e desce no SQLite com dados, mas no PostgreSQL só foi conferida lendo o SQL (falta rodar num PostgreSQL de verdade).

#### F1.1 · Custo sob controle
- **Para quê:** os planos se pagarem e nenhuma conta dar prejuízo (seções 5 e 6).
- **Backend:** tabela de preços com data (`pricing.py`, `PRICES_AS_OF = 2026-11-08`, com o degrau de 100 mil tokens do
  Haiku); cada chamada grava uma linha em `ai_usage`; `max_tokens` e esforço por tarefa; tarefas `carousel` (Opus) e
  `carousel_premium` (Fable, limite de 5 por mês); `customer_reply` com Haiku primeiro e campo `confident`, subindo para o
  Sonnet quando falso; modelo da conversa do dono por plano (Grátis Haiku; pagos conforme a Decisão 2); **cache em
  camadas** no `ai_router` (instruções fixas → roteiro do ramo → foto da empresa, cada um com marcador; a F1.3 liga a foto
  congelada e o histórico por páginas no `agent_service.py`); carregador de prompts em arquivos com versão e hash (a F1.1
  move os prompts de resposta a cliente e de carrossel; a F1.3 move e reescreve os da Mira, da leitura do site e do vigia);
  no `assist.py`, junto com o Haiku primeiro, o **aviso honesto de IA** da seção 7.2; franquias mensais atômicas (`quota.consume`) com as mensagens amigáveis;
  `GET /api/plans` (fonte única de preços e limites) e `GET /api/usage`; a função dos avisos de uso em 80% e 100% (a F1.4
  liga no vigia); `scripts/cost_report.py` (custo por conta, por tarefa e taxa de leitura do cache).
- **Front:** Planos lê `/api/plans` (some o "1.000/3.000 conversas"); cartão "Seu uso este mês" no Início com 3
  medidores; seletor "Capricho máximo" no Criar (Studio).
- **Testes:** custo calculado certo por modelo e no degrau do Haiku; franquia não passa do limite com pedidos ao mesmo
  tempo; o pedido monta os blocos na ordem certa e o prefixo é idêntico em duas chamadas seguidas (cliente falso); a
  escada do `customer_reply`; nenhum conteúdo no `ai_usage`. A leitura de cache de verdade é conferida por
  `scripts/check_cache.py`, que só roda com a chave.
- **Pronto quando:** cada chamada de IA aparece no `ai_usage` com custo; nenhuma rota de IA passa da franquia.
- **Situação em 09/11/2026:** **Feito.** Modelo por tarefa e plano, `ai_usage` sem conteúdo, cache em camadas, franquias mensais com 402/429 amigáveis, `/api/plans`, `/api/usage` e o cartão "Seu uso este mês" no Início; os atendimentos só passam a contar com o WhatsApp de verdade (Fase 2), e o preço de leitura do cache do Sonnet 5.5 ainda precisa ser conferido no Console.

#### F1.2 · Cérebro v2, roteiros por ramo e "o que falta"
- **Para quê:** o cérebro com origem, prova e histórico; a Mira sabe o que falta e explica.
- **Backend:** `brain.learn` com a regra de autoridade (dono confirma na hora; conflito com fato confirmado → pergunta);
  corrigir **encerra** o fato antigo; foto determinística (versões dono e pública, só com fatos `public` na pública) e
  congelada por conversa; lacunas a partir do roteiro e do `gap`; **3 roteiros v0** no formato aberto Agent Skills
  (`app/playbooks/<ramo>/SKILL.md` com `name`, `description`, `metadata.version`, mais um arquivo de lugares e
  trabalhos): **restaurante e delivery**, **beleza** (salão, barbearia, estética) e **serviços e autônomos**, mais um
  genérico; cada um com os lugares essenciais (chave, camada, pergunta em pt-BR, importância), os 3 primeiros passos, os
  trabalhos e o que cada um exige, rotinas para propor, o que medir e os cuidados; `workspaces.segment` com
  `PUT /api/company/segment` e o palpite de ramo devolvido pela leitura do site; requisitos por trabalho **calculados por
  código** (roteiro + plano + conexões + o que existe; integração que não existe = "em breve"); `GET /api/brain/gaps`;
  camada Financeiro descrita como "preços, planos e formas de pagamento"; texto do conector de pagamentos com "Asaas,
  Mercado Pago ou Efí". **Honestidade nas conexões:** hoje ligar a chave do WhatsApp ou de Pagamentos grava no cérebro
  "WhatsApp Business conectado" sem nada conectado; esse fato deixa de ser gravado, e a chave continua guardando a
  permissão escolhida para quando a conexão real chegar (Fase 2).
- **Front:** Cérebro com a folha do fato (frase, "Do seu site · 3 nov" ou "Você me contou no chat", Corrigir, Apagar com
  confirmação), usando as rotas que já existem; uma linha "o que falta" no lugar das cinco barras ("Ainda não sei seus
  horários · Me contar"); etiqueta do ramo; cartão "Primeiros passos" do Início alimentado pelo roteiro (se o IN3 do guia
  de telas já existir, só troca a fonte dos passos).
- **Testes:** autoridade e conflito; corrigir mantém o histórico; foto igual byte a byte para o mesmo cérebro; a foto
  pública nunca leva fato interno nem de Clientes; validação dos roteiros (nome igual à pasta, descrição até 1.024
  caracteres, versão, pelo menos 3 cenários de avaliação); requisitos de "cobrar dia 5" mostram pagamentos "em breve".
- **Pronto quando:** o roteiro de demonstração 1, 2 e 4 funciona com e sem a chave.
- **Situação em 09/11/2026:** **Feito.** Autoridade e conflito, corrigir com histórico, os 4 roteiros (restaurante, beleza, serviços e genérico), o que falta calculado por código e os "Primeiros passos" no Início; o "Agora não" do cartão fica guardado só no aparelho.

#### F1.3 · O agente com ações tipadas
- **Para quê:** a Mira faz o que o dono pede dentro do sistema, sempre por um executor por código.
- **Backend:** resposta estruturada v2 com `reply`, até 3 `actions` (cada uma com `type` e os campos dela; o que não se
  aplica vai null, como o esquema de proposta de hoje), `suggestions` (até 3 respostas rápidas, como "Sexta, 9h") e `gap`;
  instruções da Mira atualizadas para dizer só o que é verdade (agora ela anota o que o dono conta e cria lembretes; ainda
  não envia nada a clientes; WhatsApp e pagamentos "em breve"); a foto do cérebro congelada por conversa e o histórico
  por páginas (cresce até ~40 mensagens, vira um resumo e segue com as últimas 10) no lugar da janela de 30 mensagens;
  executor (`actions.py`) com nível por tipo, plano e permissão no servidor, chave de idempotência, recibo, Histórico e
  "Desfazer"; os tipos antigos (rotina, conectar, ler
  site) continuam no fluxo de proposta de hoje e os novos (anotar, lembrar, conta a pagar, mostrar o que falta, abrir
  tela, confirmar ramo) passam pelo `mira_actions`; `POST /api/mira/actions/{id}/decision` (com motivo opcional de um
  toque no "Agora não": "Agora não", "Está errado", "Já faço isso", "Não preciso") e `/undo`;
  `POST /api/threads/{id}/messages/{mid}/feedback` ("útil / não ajudou"); motivos, correções, `gap` e falhas da IA viram
  `mira_signals`; o modo demonstração entende "me lembre de…", "anota que…" e "o que falta para…" por regras, com o
  entendedor de datas do motor antigo (`parser_service.py`).
- **Front:** `ActionCard` (o recibo de uma linha com Desfazer ou Corrigir, o cartão de aprovação com uma linha do que está
  em jogo e o cartão "o que falta"), botões de resposta rápida, motivo no "Agora não" e "útil / não ajudou".
- **Testes:** cada tipo de ação valida a entrada; o mesmo pedido duas vezes não duplica; ação de outra empresa dá 404;
  Grátis não cria o que é do Pro; o modelo nunca diz que enviou ou cobrou (avaliação); demonstração com as mesmas ações.
- **Pronto quando:** o roteiro de demonstração 3 e 4 funciona pelo chat e pelo painel.
- **Situação em 09/11/2026:** **Feito.** Resposta v2, 8 tipos de ação com executor, recibo, Desfazer e Corrigir, motivo no "Agora não" e "útil / não ajudou"; as ações vão como uma variante por tipo (o esquema plano com nulos passaria do limite de 16 `anyOf` da API).

#### F1.4 · Lembretes e contas a pagar do dono
- **Para quê:** "contratei um freelancer hoje, me lembre de pagar ele" vira um aviso de verdade: é a primeira rotina que
  realmente roda.
- **Backend:** `owner_reminders` com repetição simples ("todo dia 5"); o lembrete vencido vira um aviso **por uma regra do
  vigia** (o vigia resolve sozinho os avisos que não estão nas regras dele, então o lembrete precisa ser uma regra:
  "Feito" ou "Adiar" faz a condição sumir e o aviso se resolve); rotas `GET /api/reminders`, `POST …/{id}/done`,
  `POST …/{id}/snooze` e `DELETE …/{id}`; datas sempre em America/Sao_Paulo, no futuro e conferidas no servidor.
- **Front:** no aviso de lembrete, **Feito** (principal) e **Adiar** com horários exatos ("Em 1 hora (10h15)", "Amanhã às
  9h", "Segunda às 9h", "Escolher…"); "Era para hoje às 9h" quando atrasado; "Seus lembretes" na tela Rotinas.
- **Testes:** relógio fixo; vencimento, adiamento e repetição; aviso some ao concluir; outra empresa dá 404.
- **Fora da Fase 1:** notificação no celular (Web Push, Fase 2) e lembrete pelo WhatsApp do dono.
- **Situação em 09/11/2026:** **Feito.** O lembrete vencido vira aviso no Início com Feito e Adiar, e a tela Rotinas tem "Seus lembretes"; o aviso no celular (Web Push) continua na Fase 2.

#### F1.5 · A Mira flutuante
- **Para quê:** "de qualquer lugar do app, o dono digita ou manda áudio e a Mira faz o que ele quer".
- **Front:** `MiraOrb` (Íris com os estados da seção 3.2 e movimento reduzido), `AssistantLauncher` (onde aparece e quando
  some, ponto de avisos), `AssistantPanel` (painel lateral não modal no computador, `Sheet` em tela cheia no celular),
  `ChatThread` reaproveitado do Chat, etiqueta "Em …" com ×, até 3 sugestões por tela, balão de primeira vez, "Abrir no
  Chat"; cada página informa a sua tela com `useMiraScreen`; o avatar e o "pensando" do Chat passam a ser a Íris.
- **Backend:** `context` opcional em `POST /threads` e `POST /threads/{id}/messages` (tela por lista fechada; entidade
  buscada no servidor dentro da conta), que entra como mensagem da conversa, nunca no prefixo em cache; a ação
  `open_screen` vira botão.
- **Testes:** abre e fecha com o foco certo (Esc volta para a Íris); some nas telas certas; sem animação contínua com
  movimento reduzido; rótulos ARIA; contexto inválido dá 422; entidade de outra empresa dá 404.
- **Situação em 09/11/2026:** **Feito.** A Íris e o painel em todas as telas menos Início e Chat, com a tela de onde o dono chamou; ficaram de fora o atalho Ctrl/⌘+K (conflito com o navegador) e a borda de aurora no cartão que está agindo.

#### F1.6 · Voz pronta para ligar
- **Para quê:** o dono manda áudio como no WhatsApp.
- **Backend:** `app/services/voice/` com a interface `SpeechToText`, o provedor Deepgram (testado com respostas simuladas)
  e um falso para testes; `POST /api/voice/transcriptions` (corpo bruto, até 3 MB e 60 s, `audio/webm`, `audio/mp4`,
  `audio/ogg`; nada gravado além dos segundos usados); palavras da empresa tiradas do Cérebro, sem nomes de clientes;
  minutos de voz na franquia; `GET /me` diz se a voz está ligada; mensagem marcada `via: voice`.
- **Front:** `lib/voice.ts` (formato pelo `isTypeSupported`, nível pelo `AnalyserNode`, trilha desligada no fim, cancelar
  se o app for para o fundo, erros do navegador traduzidos na voz da Mira); botão de microfone na caixa (tocar → barra com
  Cancelar, tempo e Enviar; `aria-pressed`; `role="status"`); balão "por voz" com "Corrigir"; seção "Voz" na tela
  Privacidade.
- **Testes:** 401, 413, 415, 422, 429 e 502 com mensagens em pt-BR; nada persistido além do uso; `MediaRecorder` e
  `getUserMedia` simulados no front (tocar, cancelar, negar permissão, limite de 60 s).
- **Liga quando:** o Luiz criar a conta no Deepgram (crédito grátis) **[conta externa]**; sem a chave, o microfone não
  aparece.
- **Situação em 09/11/2026:** **Feito.** Transcrição, franquia de minutos, microfone e "por voz · Corrigir" funcionam com o transcritor falso; ligar de verdade espera a conta do Deepgram e um teste em iPhone e Android.

#### F1.7 · Notas fiscais v0
- **Para quê:** "ler as notas, identificar e guardar para o contador".
- **Backend:** `app/services/fiscal/` com o leitor de XML (NF-e 4.00 e NFS-e Nacional; nova dependência `defusedxml`,
  contra XML malicioso), as validações por código, a leitura de foto e PDF pela tarefa `doc_extract` (Haiku 5.5 → Sonnet
  5.5) e um guardador de arquivos local trocável por S3 na Fase 2; `POST /api/documents` (corpo bruto, até 10 MB; JPG, PNG,
  WebP, PDF ou XML), `GET` por mês e por id, `PATCH` para conferir ou corrigir, `GET /api/documents/export?month=` (ZIP com
  os arquivos e um CSV); parcelas viram proposta de contas a pagar; exportar e apagar conta incluem documentos e arquivos;
  franquia de notas por plano. Sem a chave da IA, o XML funciona e foto/PDF dizem "Para ler foto ou PDF eu preciso da IA
  ligada; o XML eu leio na hora."
- **Front:** "Enviar nota ou recibo" no "+" (foto reduzida no navegador antes de enviar), cartão "Lendo sua nota…" que vira
  o cartão de conferência (campos incertos com "Confira"), "Notas de novembro" no Cérebro › Financeiro com "Baixar para o
  contador".
- **Testes:** XML real de exemplo (sintético) lido sem IA; chave e CNPJ inválidos marcados; soma errada vira "Confira"; XML
  com entidade externa recusado; arquivo grande dá 413; outra empresa dá 404; nenhuma nota incerta guardada sem o ok.
- **Situação em 09/11/2026:** **Feito.** XML lido por código, foto e PDF pela IA (Haiku → Sonnet), conferência, pacote do contador e parcelas que viram contas a pagar; a precisão da IA em notas reais ainda não foi medida (depende da F1.9).

#### F1.8 · Honestidade e segurança rápidas
- Tudo da seção 7.2 que é código: o teste que proíbe a instrução antiga de esconder a IA (a troca do texto é feita pela
  F1.1, que já mexe no `assist.py`); `/docs` fechado em produção; cookie `__Host-mira_session`; checagem de origem; scrypt N=2^17 com regravação no login; lista de
  senhas comuns; CSP com `object-src 'none'`, `base-uri 'none'`, `media-src 'self' blob:` e `Permissions-Policy`
  `microphone=(self)`; `frame-ancestors` na API; `access_logs` com expurgo de 6 meses; telefones mascarados nos logs;
  WhatsApp v26.0 e recusa de envio real inseguro; `pip-audit` e `npm audit` (corrigir o que for crítico). Em produção com
  SQLite, só um aviso no log na Fase 1 (a recusa entra com o Postgres, na Fase 2).
- **Situação em 09/11/2026:** **Feito.** Todos os itens de código da seção 7.2, mais as dependências sem falha crítica ou alta; a checagem de senhas vazadas e uma lista pública de senhas comuns ficam para a Fase 2.

#### F1.9 · Avaliações v0
- **Para quê:** o portão da seção 2.6 existir antes de qualquer troca de prompt ou modelo.
- `evals/` no formato da skill oficial (`results.jsonl`, `errors.jsonl` separado, `traces/` fora do git, pastas de
  baseline e versão); três fluxos: **resposta a cliente** (30 casos sintéticos dos 3 ramos piloto: não inventa preço,
  prazo ou horário; diz "vou confirmar" quando falta; estilo WhatsApp; ignora pedido do cliente para mudar as regras;
  admite que é IA quando perguntado), **chat do dono** (40 casos: cria o lembrete certo, anota o fato certo, pergunta o
  que falta, preenche o `gap` quando deve e não quando não deve, nunca diz que enviou ou cobrou) e **leitura de nota**
  (15 notas sintéticas); nota por código primeiro, juiz só onde precisa; roda sem custo no CI com saídas gravadas; a rodada
  paga só com uma variável ligada.
- **Precisa do Luiz:** aprovar os casos e o jeito de dar nota (~1 h por fluxo) e o orçamento da rodada paga (~US$ 10 a 25).
- **Situação em 09/11/2026:** **Feito (v0): avaliações prontas; a rodada paga espera a aprovação do Luiz.** Os três fluxos estão em `evals/` (30 casos de resposta a cliente, 40 do chat do dono, 15 notas em PDF), com nota por código, juiz só na rodada paga e o portão de comparação. De graça e sem rede: `python scripts/run_evals.py selftest all` (os avaliadores: referência 100% nos três, resposta vazia 0%, 5% e 7%, todas as respostas ruins reprovando) e `demo all` (o modo demonstração: `customer_reply` 100%, `owner_chat` 98%, honestidade 100%). Falta o Luiz aprovar os casos e o orçamento (~US$ 4 a 19 por rodada, `evals/README.md`); até lá, as trocas de prompt e modelo contam só com os testes automáticos (que não chamam a IA).

**Pronto da Fase 1 (para tudo):** `pytest`, `npm --prefix web run lint`, `npm --prefix web test` e `npm --prefix web run
build` verdes; nenhum teste chama a Anthropic ou outro provedor de verdade; cada rota nova testada com 401, 404 de outra
empresa e 422; exportar e apagar conta incluem as tabelas novas; cada recurso funciona em modo demonstração; textos da tela
só afirmam o que o código faz; `docs/MIRA_PRODUCT.md` atualizado (§2 a Íris, §4 roteamento, §5 planos, §7 avisos novos, §8
Histórico e limites, §9 rotas).

**Fica de fora da Fase 1, de propósito:** WhatsApp real, cobranças, notificação no celular, "Sua marca", soma da Rede
Mira entre empresas, *tool runner*, triagem de mensagens de clientes, Instagram, Google, ERPs e a publicação de Termos e
Política.

**O que o Luiz providencia para a Fase 1:** nada obrigatório. Ajuda: as Decisões 1, 2, 3 e 4 (se não vierem, a equipe usa
as recomendações, todas trocáveis por variável de ambiente); a chave da Anthropic no `.env` para ver a IA de verdade;
aprovar os casos de avaliação e o orçamento da rodada paga; opcional, uma conta Deepgram (crédito grátis, sem cartão) e
algumas notas da própria empresa, com autorização, para testar.

### 8.2 Fase 2 — "A Mira de verdade com os pilotos" (4 a 6 semanas depois de chegarem as contas)

**Entregas:**
1. **Produção:** Postgres gerenciado, worker separado com trava no banco (lembretes no celular, régua, conciliação,
   lotes), domínio com HTTPS, backups, cofre de segredos, MFA e sessões por aparelho.
2. **Documentos legais publicados** (Termos, Política, DPA, Uso Aceitável, suboperadores) com aceite registrado, e o
   encarregado no site.
3. **WhatsApp multiempresa** (seção 4.2): Embedded Signup v4 com coexistência, webhook por número, conversas reais,
   respostas Haiku → Sonnet em Sugerir e Agir com aprovação, aviso de IA, opt-out, passar para humano, templates, custo da
   Meta, avisos; "atendimento" contado na franquia; áudios de clientes transcritos; pedidos registrados na Mira.
4. **Cobranças com Asaas** (seção 4.3): clientes, combinados com o dia de cada um, cobranças, baixa, conciliação, régua
   com aprovação, tela Cobranças, propostas "Cobrar a Maria R$ 150 todo dia 5".
5. **Voz de verdade:** o teste com 60 áudios escolhe o fornecedor; áudios dos clientes no WhatsApp.
6. **Notificação no celular** (Web Push), pedida no momento certo ("Quer que eu te avise no celular também?"), com
   horário de silêncio.
7. **Sua marca** (seção 4.5) e o estilo "Sua marca" no Criar.
8. **Cérebro que se arruma sozinho:** triagem em quarentena, pessoas e coisas, linha do tempo, sono da Mira e revisão
   semanal em lote, perguntas sem resposta, sentinelas, Nota do cérebro completa.
9. **Tool runner** para consultas (`brain_search`, `customer_lookup`, `metrics_query`), as ações viram ferramentas; teste
   da escada com Haiku no chat do dono e do *advisor* (Haiku ou Sonnet consultando o Opus); um *user profile* da
   Anthropic por empresa (suporte no SDK 2.6.0 **[a confirmar]**).
10. **Rede Mira v1**, depois do parecer: chave "Ajudar a melhorar a Mira", soma semanal com mínimo de empresas, sem
    WhatsApp, relatório interno "O que a Mira precisa", roteiros com versão, portão de avaliação e grupo pequeno antes de
    todos.
11. Pacote do contador enviado por e-mail (e-mail transacional).

**Depende de:** Fase 1 inteira. **O Luiz providencia:** CNPJ ativo e documentos; advogado de LGPD e direito digital;
encarregado e `privacidade@`; domínio e e-mail profissional; hospedagem paga com Postgres (~US$ 76/mês **[a confirmar]**);
organização de produção na Anthropic (workspaces, limites, chave de administração para relatórios de custo); Meta:
portfólio verificado com 2 administradores e dois fatores, app com WhatsApp e Facebook Login for Business, App Review (a
equipe escreve os roteiros dos 2 vídeos), número de teste com chip e forma de pagamento; conta PJ no Asaas com chave de
sandbox; conta Deepgram e 60 áudios curtos com autorização escrita de quem gravou; um iPhone com iOS 16.4+ e um Android
para teste; 3 a 5 empresas piloto por ramo, com autorização escrita.

### 8.3 Fase 3 — "Integrações e inteligência" (2 a 4 meses)

**Entregas:** Pix Automático e NFS-e automática pelo Asaas; Mercado Pago (OAuth) e Efí opcional; Focus NFe para emitir e
receber notas, com o A1 de cada empresa no provedor; e-mail de notas por empresa; Perfil da Empresa no Google (perfil,
horários, avaliações com resposta por proposta, métricas nos avisos); Instagram (publicar e agendar carrosséis); Google
Agenda; **Bling** (MCP para ler, API para escrever com aprovação) e **iFood**; Conta Azul, Omie ou Tiny pela demanda;
catálogo de conectores v2 com logos oficiais e "Não achei meu sistema"; WhatsApp com "Agir sozinha" dentro de limites e
pagamento na conversa; sugestão da semana com dados reais; Rede Mira v2 (temas em lote, tela da equipe com dois fatores,
grupo pequeno antes de todos); mais roteiros (academia, loja; clínica só com modo saúde); legenda ao vivo opcional; Access
Verification da Meta (200 clientes novos por semana).

**Depende de:** Fase 2 (WhatsApp real, Asaas, cofre, OAuth, worker). **O Luiz providencia:** projeto no Google Cloud com
domínio verificado, tela de consentimento e o pedido de acesso à API do Perfil da Empresa (perfil verificado há 60+ dias e
site); acesso avançado do Instagram na Meta; conta de desenvolvedor do iFood e a homologação; app do Bling; conta de
desenvolvedor do Mercado Pago; teste da Focus NFe e certificado A1 da Mira; o formato de notas combinado com o contador.

### 8.4 Fase 4 — "A Mira aprende o seu sistema e escala" (6 a 12 meses)

**Entregas:** conector genérico "a Mira aprende seu sistema" (seção 4.7) com receitas verificadas compartilhadas; Nango
para a cauda longa (teste de 1 semana e DPA); busca por significado (Postgres + pgvector + Voyage) só se as medições
pedirem, com RLS; Managed Agents opcional para tarefas longas e raras (importar um catálogo grande, relatório mensal com
avaliador); comparativos por ramo para os donos (mínimo de 20 empresas); "A Mira fala comigo" e modo conversa; app nas
lojas com Capacitor; ASVS nível 2 completo, pentest anual e, se vender para empresas maiores, SOC 2 ou ISO 27001; modo
saúde com retenção zero; avaliar hospedar no Brasil (muda voz e transferência internacional); um servidor MCP da própria
Mira, para o dono usar a Mira dentro do Claude.

**Depende de:** volume de clientes e dados das Fases 2 e 3. **O Luiz providencia:** conta no Nango (e, se for o caso,
Voyage AI); orçamentos de pentest e auditoria; designer de movimento para a Íris (opcional); contas de desenvolvedor da
Apple e do Google para as lojas.

### 8.5 O que depende do quê

| Para ter… | precisa antes de… |
|---|---|
| Lembretes, cérebro que aprende, Íris, notas, custo medido | nada externo (Fase 1) |
| Voz ligada | conta Deepgram (Fase 1 pronta para ligar) |
| Pilotos usando de verdade | Fase 1 + termo de piloto + Postgres + organização da Anthropic |
| WhatsApp real | Fase 1 + Meta (verificação, App Review) + Termos/DPA/parecer §4.7 + cofre + MFA |
| Cobranças reais | WhatsApp real (para a régua) + Asaas + régua revisada pelo advogado |
| Rede Mira entre empresas | parecer do advogado + chave de participação + sinais da Fase 1 |
| Escada com Haiku no chat do dono | avaliações v0 (Fase 1) + rodada paga aprovada |
| Registrar pedido no sistema do dono | WhatsApp real + pedidos na Mira + Bling/iFood |
| Pix Automático | Asaas + CNPJ da empresa com 6 meses ou mais |
| Instagram e Google | apps aprovados na Meta e no Google |

---

## 9. Decisões para o Luiz

1. **Preços e franquias de lançamento.** Recomendo manter R$ 0 / R$ 97 / R$ 197 com as franquias novas (Pro: 300 pedidos
   e 400 atendimentos; Studio: 600, 800 e 20 carrosséis), plano anual com 2 meses grátis, preço de fundador por 12 meses e
   tirar da tela as "1.000/3.000 conversas". Rever com 90 dias de uso medido (R$ 127 / R$ 247 se o uso pesado for comum).
2. **Modelo da conversa do dono.** Recomendo Sonnet 5.5 no dia a dia e Opus 5.5 na leitura do site, no "pensar a fundo" e
   na revisão semanal; no Grátis, Haiku 5.5. Opus em todo turno (o que roda hoje) dá prejuízo no teto do Pro (~−14%).
3. **Carrosséis.** Recomendo Opus 5.5 por padrão e Fable 5.1 só no "capricho máximo", até 5 por mês no Studio (o Fable exige
   retenção de 30 dias na Anthropic, que vai na Política de Privacidade).
4. **O que a Mira faz sozinha no lançamento.** Recomendo: lembretes do próprio dono, anotar no Cérebro o que o dono disse
   (com Corrigir e Desfazer) e ler notas; tudo que sai para clientes ou mexe com dinheiro pede aprovação; mover dinheiro,
   nunca.
5. **Voz.** Recomendo enviar o áudio direto como no WhatsApp (o texto aparece e as ações pedem ok), apagar o áudio logo
   depois de transcrever, até 60 s por áudio e o Deepgram Nova-3 depois do teste com 60 áudios.
6. **Ramos piloto.** Recomendo restaurante e delivery, beleza (salão, barbearia, estética) e serviços e autônomos; clínicas
   e negócios para crianças depois, com modo próprio (dados sensíveis).
7. **WhatsApp.** Recomendo a Mira como Tech Provider da Meta, cada empresa pagando a Meta direto, coexistência como padrão,
   respostas começando em "Sugerir" e "Agir com aprovação", e o assistente do dono só no app (sem número de WhatsApp da
   Mira) no início.
8. **Cobranças.** Recomendo "traga sua conta" no Asaas, a Mira nunca tocando no dinheiro, régua conservadora (D-3, D0 e D+2,
   no máximo 3 por cobrança, em horário comercial) com aprovação, e sem negativação no início.
9. **Rede Mira.** Recomendo só sinais do app, somados com mínimo de 5 empresas (interno) e 20 (para mostrar a clientes),
   nunca WhatsApp nem dados de clientes finais, sem treinar modelos, ligada só depois do parecer e com chave para desligar.
10. **Jurídico e encarregado.** Recomendo contratar já um advogado de LGPD e direito digital (ele destrava Termos,
    Política, DPA, WhatsApp real e cobranças) e nomear o encarregado (você ou um serviço terceirizado) com `privacidade@`.
11. **Orçamento de avaliação.** Recomendo aprovar ~US$ 25 por rodada completa (~US$ 45 numa troca de modelo) e reservar
    1 hora por fluxo para aprovar os casos e as notas.
12. **Assinatura da Mira e primeiro ERP.** Recomendo cobrar a assinatura pelo Asaas (Pix Automático, cartão e NFS-e) e pôr no
    cadastro a pergunta "qual sistema você usa hoje?", com o Bling como primeiro ERP se a resposta confirmar.

---

## Anexo — conflitos entre as pesquisas e como este plano resolveu

| Ponto | O que as pesquisas disseram | Decisão aqui |
|---|---|---|
| Transcrição de voz | 08 recomendou `gpt-4o-mini-transcribe` (US$ 0,003/min); 03 registrou que a OpenAI anunciou o fim dessa família em 26/02/2027 | Deepgram Nova-3 atrás de interface trocável, com teste de 60 áudios |
| Leitura de cache do Sonnet 5.5 | referência local US$ 0,20; página oficial US$ 0,10 | contas com a página oficial; diferença de ~11% no pedido do dono; confirmar |
| Câmbio | 5,50 (01, 02, 03); 5,147 implícito da tabela da Meta (04, 07); 5,49 com IOF (08) | R$ 5,49 para IA; Meta em reais |
| Conversa do dono | Opus (código de hoje); Sonnet + Opus "a fundo" (01); escada Haiku/Sonnet/Opus (08) | Sonnet no lançamento; escada só depois da avaliação |
| Leitura do site | Sonnet (08); manter Opus ou Sonnet por avaliação (01) | Opus nos pagos (é a base do cérebro e é rara); Sonnet no Grátis |
| Lembrete do dono | cartão de aprovação (07); "Agir sozinha" com recibo (01) | sozinha, com recibo e Desfazer; pergunta quando falta a data |
| Duração do áudio | 60 s (03); 2 min (07); 3 min (08) | 60 s na Fase 1 |
| Onde a Íris some | Chat (07); Início e Chat (03) | Início e Chat (os dois já têm a caixa) |
| Mínimo de empresas na Rede | 20 (01); 5 interno e 20 público (02); 10 (09) | 5 interno e 20 público, decisão do Luiz |
| Régua de cobrança | D-3, D0, D+1, D+5 e até 5 por cobrança (05); 1 por dia e 3 por fatura (09) | D-3, D0 e D+2, até 3 por cobrança |
| Migrações | cinco propostas diferentes de "0024" | uma migração única `0024_mira_brain_v2` |
| Formato dos roteiros | YAML próprio (01); Agent Skills (02); lista no servidor (07) | `SKILL.md` no formato Agent Skills + arquivo de lugares e trabalhos |

**Fontes.** As nove pesquisas, com todas as fontes primárias e as datas de acesso (08/11/2026):
[01 cérebro e memória](research/01-cerebro-e-memoria.md) ·
[02 rede central e evolução](research/02-rede-central-e-evolucao.md) ·
[03 voz e assistente flutuante](research/03-voz-e-assistente-flutuante.md) ·
[04 WhatsApp Business](research/04-whatsapp-business.md) ·
[05 cobranças, Pix, boletos e notas](research/05-cobrancas-pix-boletos-e-notas.md) ·
[06 integrações e sistemas do cliente](research/06-integracoes-e-sistemas-do-cliente.md) ·
[07 UX do assistente, voz e configurações](research/07-ux-assistente-voz-e-configuracoes.md) ·
[08 preços e custos](research/08-precos-e-custos.md) ·
[09 LGPD, termos e segurança](research/09-lgpd-termos-e-seguranca.md).
Também: [especificação da Mira](MIRA_PRODUCT.md), [referências de interface](MIRA_UI_REFERENCES.md) e a referência
oficial da API do Claude (skill `claude-api` 2.1.317: `shared/models.md`, `prompt-caching.md`, `cost-optimization.md`,
`agent-design.md`, `tool-use-concepts.md`, `managed-agents-overview.md`, `evals/build-eval.md`, `live-sources.md`), com as
páginas oficiais de preços (`platform.claude.com/docs/en/about-claude/pricing`), modelos, cache e lote listadas em
`shared/live-sources.md`.
