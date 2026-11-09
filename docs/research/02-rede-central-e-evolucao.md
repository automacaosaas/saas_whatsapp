# Rede Mira: como a Mira melhora com todos os clientes sem misturar os dados de ninguém

> Pesquisa de 08/11/2026 para o tópico `rede-central`. Parte do `docs/MIRA_PRODUCT.md` e do `docs/MIRA_UI_REFERENCES.md`.
> Preços de IA em US$ vêm da referência oficial da API da Claude incluída neste ambiente (skill `claude-api`, arquivos `shared/models.md`, `shared/prompt-caching.md` e `shared/cost-optimization.md`). Conversões usam a PTAX de venda do Banco Central de 06/11/2026 (R$ 5,5013), arredondada para R$ 5,50.
> Tudo o que não consegui confirmar está marcado como **a confirmar**. Isto é pesquisa, não parecer jurídico: os pontos de LGPD e de termos da Meta precisam de revisão de um advogado antes de virar texto público.

## 1. Resumo

A "rede central" da Mira deve ser uma **rede de padrões, não de dados**. Cada empresa continua com o seu cérebro isolado; o que passa para todas são só peças genéricas, escritas ou revisadas por uma pessoa: playbooks por ramo (no formato aberto Agent Skills), versões de prompt, modelos de rotina e casos de teste.
Essas peças melhoram com sinais estruturados (proposta aprovada ou descartada e o motivo, fato corrigido, pedido que a Mira não conseguiu atender, "útil / não ajudou"), somados entre empresas com um número mínimo de empresas por grupo e recalculados do zero toda semana, para que apagar uma conta apague também a contribuição dela.
Um achado muda o desenho: os termos da Meta para a WhatsApp Business Platform (atualizados em 23/09/2026, seção 4.7) proíbem usar dados da plataforma, mesmo anônimos, agregados ou derivados, para criar ou melhorar sistemas de IA, salvo um ajuste para uso exclusivo da própria empresa. Por isso, **as conversas do WhatsApp servem ao cérebro de cada empresa e ficam fora da rede**.
Toda mudança de prompt, playbook ou modelo passa por evals (testes automáticos de qualidade) por fluxo antes de chegar aos clientes, como Sierra, Intercom e Decagon descrevem, e um relatório semanal mostra à equipe "o que a Mira precisa para melhorar".
A promessa pública honesta: o cérebro da sua empresa é só seu; a Mira melhora com padrões gerais de uso, somados entre muitos negócios, sem nomes, contatos, valores ou mensagens, e você pode desligar a participação.

## 2. O que existe hoje no mercado

### 2.1 Como os concorrentes descrevem o laço de melhoria

| Produto | Como descreve o laço de melhoria | Usa dados de um cliente para melhorar para todos? | Data da fonte |
|---|---|---|---|
| **Intercom Fin** | Fin Flywheel, em 4 etapas: Train, Test, Deploy, Analyze. O recurso Suggestions recomenda mudanças de conteúdo a partir de conversas que o Fin não resolveu e aprende com as sugestões rejeitadas. Nas Simulations, um cliente simulado por IA julga o resultado contra critérios definidos pela empresa; a Intercom recomenda rodar antes de cada lançamento de um procedimento e de novo depois de cada mudança. As notas dos batch tests não treinam o Fin; servem só para revisão humana. Monitors e Scorecards: critérios avaliados por IA e por pessoas, com critérios críticos que reprovam a conversa sozinhos, e uma fila de revisão (não revisado, revisado, precisa de correção, corrigido). | **Sim, com opt-out.** A página de confiança diz que o Fin usa dados de clientes anonimizados para ajuste fino ("fine-tuning"), com saída a qualquer momento e dados apagados em até 30 dias. Diz também que os provedores de LLM são proibidos por contrato de treinar com os dados e operam com retenção zero. | Monitors: 25/03/2026. Central de ajuda e página de confiança sem data. |
| **Zendesk AI** | Segundo os termos, a IA da Zendesk se apoia em modelos treinados com dados de atendimento dos clientes da Zendesk. O Benchmark compara contas por setor, região e outras métricas. | **Sim.** Os termos dizem que a maioria dos clientes autoriza esse treino; quem não quiser pede ao suporte, indicando os subdomínios. O Benchmark agrega e anonimiza os dados, vem **ligado por padrão** e pode ser desligado no produto. | Termos suplementares com vigência em 23/06/2026 (novos clientes) e 23/07/2026 (atuais). |
| **Salesforce Agentforce** | Einstein Trust Layer e respostas apoiadas nos dados do próprio cliente (RAG), sem treinar modelos com eles. | **Não.** A Salesforce diz que hoje não treina modelos de IA generativa com dados dos clientes; se um dia treinar, os termos exigem que o cliente aceite antes (opt-in). Retenção zero com os LLMs de terceiros. | FAQ de privacidade do Agentforce (PDF de 18/06/2025). |
| **Sierra** | Agent Development Life Cycle: cada release é um retrato imutável (código, prompts, versões de modelo e fontes de conhecimento), que pode ser desfeito rápido. A equipe de atendimento revisa amostras de conversas todo dia e anota; cada conversa anotada vira um teste de regressão, reexecutado contra APIs simuladas antes de cada release, para o agente não repetir um erro já conhecido. Ao atualizar a plataforma, a Sierra roda a suíte de regressão de todos os clientes ativos. Também mantém o τ-bench, um teste público de agentes que conversam com usuários e usam ferramentas. | Não descrito como cruzado: a melhoria é por cliente, mais a plataforma. | Blog de 03/06/2024. |
| **Decagon** | AOPs (procedimentos escritos em linguagem natural), testes unitários e de integração, e simulações de conversas completas, agendadas para pegar regressões e mudanças sutis de comportamento quando modelos e regras mudam. O Watchtower aparece como QA contínuo. | Não descrito. | Artigo de 23/07/2025. |
| **Blip Go** (Brasil) | IA de atendimento no WhatsApp para pequenas e médias empresas e MEIs, vendida pela Claro a clientes com CNPJ; até 50 bases de conhecimento; planos de R$ 179,90 a R$ 399,90 por mês. A reportagem não descreve aprendizado contínuo nem modelos por segmento. | Não descrito. | Diário do Comércio, 12/09/2026. |

**O que isso ensina à Mira.**

1. Os produtos mais maduros convergem em quatro peças: revisão de conversas com critérios ("scorecards"), falhas que viram casos de teste, releases versionados com teste de regressão antes de publicar, e sugestões de melhoria que uma pessoa aprova.
2. Eles divergem justamente no ponto da "rede": Intercom e Zendesk usam dados de clientes para melhorar para todos (com opt-out); a Salesforce não usa (e promete opt-in). Para a Mira, a seção 4.7 dos termos da Meta (seção 2.3) decide essa questão para tudo o que vem do WhatsApp.
3. Nenhum concorrente brasileiro de pequena empresa que encontrei explica publicamente como a IA aprende. A Mira pode ser a mais clara do mercado nisso, o que combina com o princípio 3 ("Confiança visível").

### 2.2 Peças técnicas disponíveis

- **Clio, da Anthropic (12/12/2024)**: o modelo de referência para "aprender com muitos sem olhar ninguém". Claude extrai atributos de cada conversa (tema, idioma), agrupa por tema, escreve títulos e resumos sem informação privada, exige um mínimo de usuários ou conversas únicas por grupo para que temas raros não apareçam, e faz uma conferência final contra detalhes identificáveis. Analistas veem só os grupos, nunca as conversas; organizações com retenção zero ficam de fora. A página não publica os valores mínimos usados.
- **NIST SP 800-226 (versão final de 06/03/2025)**: guia para avaliar garantias de privacidade diferencial, a técnica de "somar ruído" a estatísticas. Serve de referência se um dia a Mira mostrar comparativos por ramo aos donos.
- **Agent Skills**: formato aberto de pacote de instruções. A especificação (agentskills.io) define uma pasta com `SKILL.md`, cabeçalho com `name` (até 64 caracteres, minúsculas, números e hífens, igual ao nome da pasta) e `description` (até 1.024 caracteres, dizendo o que faz e quando usar), mais campos opcionais como `metadata` (onde cabe `version`). O carregamento é progressivo: uns 100 tokens de metadados sempre, menos de 5 mil tokens de instruções quando o assunto aparece, e arquivos de referência só quando lidos. A Anthropic tornou o formato um padrão aberto em 18/12/2025, segundo SiliconANGLE e Simon Willison (fontes secundárias). O guia de boas práticas pede `SKILL.md` com menos de 500 linhas, referências a um nível de profundidade, descrição em terceira pessoa, **criar as avaliações antes de escrever a skill**, pelo menos três avaliações por skill e testes com Haiku, Sonnet e Opus.
- **Skills na API da Anthropic**: na Messages API, uma skill só roda com a ferramenta de execução de código (um contêiner sem acesso à internet). Skills não entram em retenção zero (ZDR), skills enviadas ficam visíveis para todo o workspace, e o contêiner guarda dados por até 30 dias. A execução de código dá 1.550 horas grátis por mês por organização e depois custa US$ 0,05 por hora por contêiner (grátis quando a requisição também usa `web_search` ou `web_fetch` nas versões de 2026-02-09 ou mais novas).
- **Evals (skill `claude-api`, pasta `shared/evals`)**: um eval por fluxo, nunca um "benchmark geral"; de 15 a 100 casos; o dono aprova os casos e a forma de dar nota antes de rodar; nota programática sempre que possível, depois comparação lado a lado (pairwise), rubrica avaliada por um modelo juiz e, por último, nota humana; o juiz não pode ser o próprio modelo testado e precisa concordar com notas humanas em ~90% dos casos claros; o ruído de uma taxa de acerto é de cerca de 1/√(casos × repetições) (25 casos × 2 repetições ≈ ±14 pontos; 100 × 2 ≈ ±7); falhas de infraestrutura vão para um arquivo separado e nunca contam como erro do modelo; dados de produção com dados pessoais devem ficar fora do repositório (guardar só identificadores, anonimizar ou reescrever como caso sintético). O guia de migração de modelo resume: um eval feito para uma troca vira o teste de regressão da próxima.
- **Memória com versões (Managed Agents, beta)**: o padrão documentado para vários donos de memória é combinar um acervo compartilhado, só de leitura, com um acervo de leitura e escrita para cada cliente, com versões imutáveis e um comando para apagar o conteúdo de uma versão antiga (para dados pessoais vazados). É exatamente o desenho recomendado aqui, implementado no nosso próprio banco.
- **Rastreamento (OpenTelemetry, beta)**: o SDK e a API da Claude podem exportar dados de cada chamada; o modo padrão é "só metadados" (identificadores, tempos, tokens), sem o texto das conversas.
- **Ciclo de vida dos modelos**: a Anthropic avisa com pelo menos 60 dias antes de aposentar um modelo público. Datas "não antes de": Opus 5.5 em 22/09/2027, Sonnet 5.5 em 28/09/2027, Haiku 5.5 em 07/10/2027 e Fable 5.1 em 01/09/2027.
- **Embeddings** (para agrupar textos por tema): a Anthropic não tem modelo próprio e indica a Voyage AI; o `voyage-4-nano` tem pesos abertos (licença Apache 2.0) e pode rodar no nosso servidor, sem mandar texto a mais um fornecedor.
- **Retenção na Anthropic**: a documentação da API diz que dados retidos não são usados para treinar modelos sem permissão expressa do cliente e que o conteúdo das conversas não é retido por padrão, exceto nos Covered Models (Fable 5.1, Fable 5 e os Mythos), que exigem 30 dias de retenção. A central de privacidade (atualizada em 01/07/2026) fala em apagar entradas e saídas em até 30 dias, guardar até 2 anos o conteúdo sinalizado por violação de política e 5 anos os envios de feedback. As duas páginas são da Anthropic e usam palavras diferentes; vale a mais restritiva na hora de escrever a política da Mira. Uso no Console (incluindo o playground) não é coberto por retenção zero.

### 2.3 Regras que limitam o que a rede pode usar

| Regra | O que diz (resumo, data) | Efeito na rede da Mira |
|---|---|---|
| **Termos da Meta para a WhatsApp Business Platform**, seção 4.7 e 4.1(b) (última atualização 23/09/2026) | A empresa pode ter um Provedor de IA como Provedor de Soluções, mas nesse caso não pode permitir que os dados da plataforma, "incluindo quaisquer formas anônimas, agregadas ou derivadas", sejam usados para criar, treinar ou melhorar sistemas ou modelos de IA; a única exceção é ajustar um modelo para uso exclusivo da própria empresa. A 4.1(b) proíbe compartilhar esses dados, inclusive anônimos ou agregados, com terceiros, salvo o Provedor de Soluções. | **Nada que venha do WhatsApp entra na rede**, nem como métrica agregada, numa leitura conservadora. Dentro do cérebro de cada empresa (uso exclusivo), a Mira pode aprender com as conversas daquela empresa. Confirmar a leitura com advogado. |
| **LGPD, art. 12** | Dado anonimizado não é dado pessoal, salvo se a anonimização puder ser revertida com esforços razoáveis (custo, tempo, tecnologia disponível); dados usados para perfil comportamental de uma pessoa identificada podem ser pessoais; a ANPD pode definir padrões. | Agregados só com número mínimo de empresas por grupo, sem texto livre, sem data exata e recalculados do zero. |
| **LGPD, arts. 39 e 42 §1º I, e Guia da ANPD sobre agentes de tratamento (abr/2022, §§ 53, 56 e 62)** | O operador só trata dados para a finalidade definida pelo controlador; se sair das instruções, é equiparado ao controlador e responde junto. O guia recomenda um contrato com objeto, finalidade, tipos de dados e responsabilidades. | Para os dados dos clientes finais de cada empresa, a Mira é operadora. Usar esses dados para "melhorar a Mira para todos" exigiria cláusula expressa no contrato com cada empresa. A recomendação é não usar (e, para o WhatsApp, a Meta já proíbe). |
| **LGPD, arts. 6º, 7º IX e 10, e Guia da ANPD de legítimo interesse** | Finalidade, necessidade, transparência e prevenção; legítimo interesse exige só os dados estritamente necessários e transparência; o guia propõe um teste em três fases (finalidade, necessidade, balanceamento com salvaguardas), feito para cada finalidade. | Para os dados de uso do dono no app, a base provável é o legítimo interesse, com o teste documentado, aviso claro e opção de desligar. Data exata do guia: **a confirmar**. |
| **LGPD, art. 11** (dados sensíveis, como saúde) e **Resolução CD/ANPD nº 2/2022, art. 4º** | Tratamento de alto risco = pelo menos um critério geral (larga escala, ou afetar muito os direitos) e um específico (tecnologia emergente ou inovadora, decisão só automatizada, dados sensíveis ou de crianças, adolescentes e idosos). Quem faz alto risco perde as facilidades de agente de pequeno porte (art. 3º). | Empresas do ramo de saúde ficam fora dos níveis 2 e 3 da rede. A Mira usa IA (tecnologia emergente): se crescer em escala, pode deixar de ter as facilidades de pequeno porte. **A confirmar** com advogado. |
| **ANPD × Meta** (medida preventiva de 02/07/2024; plano aprovado em 30/08/2024) | A ANPD suspendeu o uso de dados de usuários brasileiros para treinar a IA da Meta, com multa diária de R$ 50 mil. Liberou depois de um plano: aviso por e-mail e no app, uso só 30 dias após o aviso, formulário simples para se opor, mesmo depois de começar, e nada de dados de menores de 18 anos. | É o precedente brasileiro mais próximo: aviso ativo, opção de sair fácil e exclusões claras. A rede da Mira deve nascer assim. |
| **Guia de anonimização da ANPD** | Consulta pública em jan-mar/2024. No balanço do 1º semestre de 2026, uma nova minuta foi enviada ao Conselho Diretor, depois da Nota Técnica nº 24/2025; ainda não é versão final. | Seguir boas práticas (k mínimo, revisão humana, sem texto livre) e revisar quando o guia sair. |
| **Agenda regulatória da ANPD 2025-2026** (item 6, IA) | Segundo o mesmo balanço, a minuta da solução regulatória sobre IA (inclusive revisão de decisões automatizadas, art. 20) está em elaboração. | Manter o dono aprovando as ações (já é o desenho da Mira). |
| **PL 2338/2023** (marco da IA) | Aprovado no Senado; na Câmara, aguardando parecer na comissão especial (fontes de out-nov/2026). Não é lei. | Acompanhar; o desenho com registro, versões e revisão humana já ajuda em qualquer exigência de governança. |
| **Resolução CD/ANPD nº 19/2024** (transferência internacional) | Quem usa cláusulas contratuais tinha 12 meses (até agosto de 2025) para incorporar as cláusulas-padrão da ANPD, sem alterar o texto. | Os dados vão para a Anthropic, nos EUA. Confirmar se o acordo de tratamento de dados (DPA) da Anthropic cobre as cláusulas da ANPD: **a confirmar**. |
| **CDC, art. 37** | Proíbe publicidade enganosa, inclusive a que é só parcialmente falsa. | Frases como "aprende com milhares de negócios" ou "100% anônimo" só podem ser ditas se forem verdade. |

### 2.4 O que a Mira já tem no código (ponto de partida)

- **Aprovar e descartar propostas já existe**: `agent_messages.proposal_status` vai de `pending` para `accepted` ou `dismissed` em `app/services/business/agent_service.py` (`decide`), com linha no Histórico. Falta o motivo do descarte e saber qual versão de prompt gerou a proposta.
- **Dispensar avisos já existe**: `agent_notices.dismissed_at` em `app/services/business/watch.py` (`dismiss`). Falta saber se o dono tocou na ação do aviso.
- **O cérebro guarda origem e data de cada fato** (`brain_facts.source`, `created_at`), mas não há rota para corrigir ou apagar um fato. A mudança RC4 do `docs/MIRA_UI_REFERENCES.md` propõe isso, e a correção é o sinal de qualidade mais valioso da leitura do site.
- **A sugestão de resposta para o WhatsApp** (`app/services/business/assist.py`) é revisada pela equipe antes do envio, mas não registramos se foi usada, editada ou descartada.
- **Pedidos que a Mira não atende** viram só texto: o prompt `MIRA_SYSTEM` (`app/services/business/claude_agent.py`) manda dizer que ainda não guarda informações contadas no chat e que Gmail e Instagram não existem, mas isso não vira dado estruturado.
- **O roteador de IA** (`app/services/business/ai_router.py`, `_log_call`) já registra tarefa, nível, modelo pedido, modelo que respondeu (`served_by`), motivo de parada e tokens, mas só no log, sem versão de prompt e sem tabela.
- **Os prompts são constantes Python** (`MIRA_SYSTEM`, `SITE_SYSTEM`, `REPLY_SYSTEM`, `BRIEF_SYSTEM` e o do carrossel); a única versão é o histórico do git.
- **Não existe ramo da empresa**: `workspaces.type` é do motor antigo (`personal`, `clinic`, `business`, `caregiver`).
- **Não existe eval**: `app/tests` tem testes unitários do roteador, mas nenhum caso de qualidade das respostas.
- **Apagar a conta** (`app/api/account.py`, `_erase`) apaga as tabelas listadas em `WORKSPACE_TABLES`; toda tabela nova de sinais precisa entrar nessa lista e no arquivo de exportação.
- **O motor antigo** de lembretes fala direto com a WhatsApp Cloud API da Meta (`whatsapp_api_version = v20.0`, modo de teste ligado por padrão) e tem um `consent_log` por contato (concedido, revogado, origem, evidência). O mesmo padrão serve para registrar o consentimento do dono à rede.

## 3. Opções comparadas

### 3.1 Como a Mira aprende entre empresas

| Opção | Como funciona | Ganho para todos | Risco (LGPD e plataformas) | Custo | Veredito |
|---|---|---|---|---|---|
| **A. Cérebros isolados, sem rede** | Cada empresa só melhora com o próprio uso; a equipe melhora a Mira "no olho". | Baixo e lento. | Mínimo. | Zero. | Não cumpre a visão do Luiz. |
| **B. Rede de padrões com curadoria (recomendada)** | Sinais estruturados, somados com número mínimo de empresas, mais temas sem dados pessoais; uma pessoa decide o que muda em playbooks, prompts, rotinas e evals, sempre com versão e teste. | Alto e cumulativo, num ritmo controlado. | Baixo: sem texto bruto entre empresas, sem WhatsApp, saúde fora do texto. | Poucos dólares de IA por mês e 2 a 4 horas por semana de curadoria. | **Recomendada.** |
| **C. Treinar ou ajustar modelos com os dados de todos** (como Intercom e Zendesk) | Juntar conversas de clientes e ajustar um modelo. | Potencialmente alto. | Alto: a seção 4.7 da Meta proíbe com dados do WhatsApp; com dados dos clientes finais, a Mira deixa de ser só operadora; o precedente ANPD × Meta pesa contra. | Alto. A Mira usa modelos da Anthropic pela API, e treino próprio não faz parte deste plano. | Descartar. |
| **D. Busca cruzada** (colocar no prompt fatos ou respostas de outras empresas) | "Restaurantes parecidos responderam assim." | Aparente. | Vazamento entre clientes e quebra do "nunca inventa fatos". | Baixo. | **Proibido.** |
| **E. B + comparativos por ramo para os donos** (como o Benchmark da Zendesk) | Mostrar ao dono métricas do ramo, com número mínimo alto e, se preciso, privacidade diferencial. | Bom para o dono, e um argumento de venda. | Baixo se o mínimo for alto e não houver dado de WhatsApp. | Médio (engenharia e volume de clientes). | Fase 3, só com volume. |

### 3.2 Como empacotar os playbooks por ramo

| Opção | Prós | Contras | Veredito |
|---|---|---|---|
| **1. Texto fixo no prompt (como hoje)** | Simples. | Um texto para todos os ramos, sem versão, sem teste por ramo. | Ponto de partida. |
| **2. Playbooks no formato Agent Skills, carregados pela própria Mira** como um bloco do prompt de sistema, em cache (recomendada) | Formato aberto e portátil; versão no cabeçalho (`metadata.version`); sem contêiner nem custo de execução; o bloco do ramo é igual para todas as empresas do ramo, então o cache é aproveitado entre elas; cabe no `ai_router.request_kwargs` atual; os mesmos arquivos podem ir para a Skills API no futuro sem reescrever. | A Mira precisa de um pequeno carregador e validador. | **Recomendada.** |
| **3. Skills API + execução de código** (Messages API) | Upload com versões (`/v1/skills/{id}/versions`); a Claude lê só o arquivo necessário. | Toda chamada precisa do contêiner (1.550 h grátis por mês por organização, depois US$ 0,05/h); dados do contêiner ficam até 30 dias; fora de retenção zero; mais latência; combinação com a saída estruturada atual **a confirmar**. | Só se um playbook precisar rodar scripts. |
| **4. Managed Agents** (skills + memória) | Agente hospedado, memória com versões, "outcomes" com avaliador. | Reescrever o produto; sessões ficam guardadas; fora de retenção zero. | Reavaliar quando as rotinas rodarem de verdade (tarefas longas). |

### 3.3 Ferramentas de eval e observabilidade

| Opção | Licença e onde roda | Prós | Contras | Veredito |
|---|---|---|---|---|
| **Própria e mínima**: runner em Python no formato da skill (`results.jsonl`, `traces/`, `errors.jsonl`, pastas `baseline/` e `v1/`...), relatório com o `build-report-lite.mjs` da skill e tabela `ai_calls` só de metadados | Nosso servidor e repositório. | Os dados não saem; custo zero; segue o contrato da skill, então dá para usar a rotina de "hillclimb" depois. | Exige disciplina; relatório simples. | **Fase 1.** |
| **Langfuse auto-hospedado** | Núcleo com licença MIT; comprado pela ClickHouse (anúncio de 16/01/2026, que diz que o núcleo continua MIT e auto-hospedável). | Rastros, prompts versionados, conjuntos de teste e avaliações com interface. | Mais um serviço para manter; recursos corporativos pagos. | Fase 2. |
| **Promptfoo** | MIT; a OpenAI anunciou a compra em 09/03/2026 (fontes secundárias). | Testes de prompt no CI e testes de ataque ("red teaming"). | Futuro da governança incerto. | Opcional, para testes de ataque. |
| **Serviços em nuvem** (Braintrust, LangSmith e similares) | Nuvem do fornecedor. | Rápido de começar. | Dados de clientes vão para mais um suboperador, com outra transferência internacional. | Evitar no começo. |
| **OpenTelemetry** do SDK ou da API da Claude (beta), em "só metadados" | Padrão aberto. | Sem código no rastreamento pela API; padrão de mercado. | Beta; precisa de um destino (por exemplo, o Langfuse). | Junto com a fase 2. |

### 3.4 Consentimento em níveis

| Nível | O que entra | Padrão sugerido | Base legal provável (validar com advogado) |
|---|---|---|---|
| **0. Cérebro da empresa** | Tudo da empresa, inclusive o que vem do WhatsApp, usado só por ela. | Sempre (é o serviço). | Contrato com o dono; instruções do controlador para os dados dos clientes finais. |
| **1. Métricas de uso** | Contagens e taxas, sem texto, com número mínimo de empresas; nada derivado do WhatsApp. | Ligado, com aviso claro e chave para desligar em Privacidade e segurança. | Legítimo interesse, com o teste documentado. |
| **2. Temas** | Rótulos genéricos ("emitir nota fiscal de serviço") tirados dos textos dono-Mira; nunca do WhatsApp; nunca de empresas de saúde. | Ligado com aviso e chave para desligar, ou desligado até o advogado aprovar (decisão do Luiz). | Legítimo interesse, com mais salvaguardas. |
| **3. Exemplos para testes** | Trechos de conversas dono-Mira, anonimizados, reescritos e revisados por uma pessoa, usados como casos de eval. | Desligado; só com aceite explícito, que pode ser retirado. | Consentimento. |

## 4. Recomendação para a Mira

### 4.1 Rede de padrões, não de dados

```text
 Empresa A ─┐                                  ┌─> Playbooks por ramo (com versão)
 Empresa B ─┼─> sinais estruturados ─> soma com ─┤   Prompts (com versão)
 Empresa C ─┘   (só os elegíveis)    mínimo de   │   Modelos de rotina e perguntas de início
                                     empresas    │   Casos de teste (sintéticos)
                                        │        └─> Release "rede-2026.11.1" -> todas as empresas
                                        v                         ^
              Relatório "O que a Mira precisa" -> curador decide -> evals -> canário
```

- **Camada 1, o cérebro da empresa (isolado).** Fatos, conversas, rotinas e preferências da empresa. Nunca vai para outra empresa. Pode aprender com o WhatsApp daquela empresa (uso exclusivo): por exemplo, "esta semana 12 clientes perguntaram sobre estacionamento; quer que eu guarde a resposta no cérebro?", sempre com o ok do dono.
- **Camada 2, a Rede Mira (compartilhada e genérica).** Só conteúdo escrito ou revisado pela equipe: playbooks por ramo, versões de prompt, modelos de rotina, perguntas de início por ramo, a fila de conexões mais pedidas e as suítes de eval. Zero dado de cliente.
- **Camada 3, os sinais (a ponte).** Eventos estruturados, guardados dentro de cada empresa. Saem para a rede só como somas com número mínimo de empresas e rótulos genéricos, calculados na hora conforme o consentimento atual, a origem (WhatsApp nunca) e o ramo (texto de saúde nunca).

**Regras de ouro**

1. Nada de uma empresa entra no prompt de outra.
2. Nenhuma IA muda a rede sozinha: mudança na camada 2 é uma alteração revisada, com eval e aprovação de uma pessoa.
3. Contar empresas, não eventos: um tema só existe quando várias empresas diferentes pedem a mesma coisa. Isso protege a privacidade e impede que uma conta "empurre" a rede.
4. Recalcular, não acumular: as somas são refeitas do zero toda semana a partir dos dados vivos. Conta apagada some da rede no ciclo seguinte.
5. Toda chamada de IA registra o release (versões de prompt, playbook e modelo) que a gerou, para saber o que causou cada melhora ou piora.
6. Número mínimo de empresas por grupo: **5** na visão interna da equipe e **20** em qualquer número mostrado a clientes (proposta; decisão do Luiz). Sem cidade abaixo de estado e sem data abaixo de semana.

### 4.2 Os sinais que alimentam a rede

| Sinal | Onde nasce | Hoje | Proposta | Vai para a rede? |
|---|---|---|---|---|
| Proposta aprovada ou descartada, com motivo de um toque ("Agora não", "Está errado", "Já faço isso", "Não preciso") | Chat | Status sem motivo | Campo `reason` opcional na decisão | Sim |
| Rotina mantida após 30 dias, pausada ou apagada | Rotinas | Pausar existe; apagar, não | Sinal de sucesso real, que equilibra a taxa de aprovação | Sim |
| Fato corrigido ou apagado, com a origem (site, Google Maps, conversa, conexão) | Cérebro (RC4) | Não existe | Rotas de corrigir e apagar | Sim, só camada, origem e tipo de mudança; o texto do fato nunca sai |
| Pedido não atendido ("lacuna"): integração, conhecimento, recurso ou plano | Chat | Só texto | Campo estruturado `gap` na resposta da IA | Sim, com rótulo genérico |
| "Útil / Não ajudou" numa resposta da Mira | Chat | Não existe | Rota de feedback | Sim |
| Aviso dispensado ou ação tocada | Início | Só dispensar | Registrar o toque na ação | Sim |
| Sugestão de resposta enviada igual, editada ou descartada | Conversas | Não existe | Rota de resultado | **Não** (vem do WhatsApp). Serve ao cérebro da empresa ("você costuma encurtar minhas sugestões; quer que eu escreva mais curto?") |
| Carrossel: lâmina editada, estilo trocado, exportado | Criar | Não existe | Sinal sem texto | Sim |
| Falha da IA: recusa, saída inválida, tempo esgotado, modelo substituído | Roteador de IA | Só log | Tabela `ai_calls` | Sim (operacional) |

O campo `gap` é o que faz a Mira "dizer o que falta", que é parte da visão do Luiz: para o dono, vira a resposta "para eu fazer isso, falta conectar X"; para a equipe, vira a lista de integrações e recursos mais pedidos. Desenho proposto, no mesmo estilo estrito dos esquemas atuais de `claude_agent.py`:

```json
"gap": {
  "anyOf": [
    {
      "type": "object",
      "properties": {
        "kind": {"type": "string", "enum": ["integracao", "conhecimento", "recurso", "plano"]},
        "topic": {"type": "string"},
        "connector_hint": {"anyOf": [{"type": "string"}, {"type": "null"}]}
      },
      "required": ["kind", "topic", "connector_hint"],
      "additionalProperties": false
    },
    {"type": "null"}
  ]
}
```

No prompt, a regra é: "Quando o dono pedir algo que você ainda não consegue fazer, explique o que falta e preencha `gap.topic` com um rótulo genérico de até 6 palavras, sem nomes, telefones, valores, endereços ou dados de clientes". No servidor, um filtro apaga o rótulo (em vez de tentar consertar) se aparecer CPF, CNPJ, telefone, e-mail, CEP, valor em reais ou link.

### 4.3 Playbooks por ramo no formato Agent Skills

**Onde ficam**: `app/playbooks/<nome>/SKILL.md`, com `references/` (detalhes lidos só quando necessários) e `evals/` (pelo menos três cenários, como pede o guia de boas práticas). Exemplo de cabeçalho:

```markdown
---
name: restaurante-cardapio-digital
description: Guia da Mira para restaurantes, lanchonetes e delivery com cardápio digital. Use quando a empresa vende refeições ou lanches, recebe pedidos pelo WhatsApp ou tem um link de cardápio.
metadata:
  version: "0.1.0"
  segmento: "restaurante"
  revisado-por: "luiz"
---
```

**Como entram na conversa**: o roteador monta o prompt de sistema em três blocos, nesta ordem: o prompt fixo da Mira (em cache, igual para todos), o playbook do ramo da empresa (em cache, igual para todas as empresas do ramo) e os dados da empresa (por último, fora do cache fixo). O mínimo de cache nesses modelos é 512 tokens, e o cache é separado por workspace da Anthropic, então todas as empresas do mesmo ramo aproveitam a mesma entrada. Na fase 1, entra só o `SKILL.md` do ramo (alvo: até ~2.500 tokens); na fase 2, as referências são lidas sob demanda por uma ferramenta própria (`ler_playbook`).

**Ciclo de vida de uma versão**: rascunho, canário (parte das empresas do ramo, escolhidas por sorteio fixo), ativo e aposentado. Cada versão tem nota de mudança, resultado dos evals e quem aprovou.

**Os seis playbooks iniciais** (conteúdo de produto, para validar com clientes-piloto):

| Ramo (`name`) | O que perguntar ao dono | Onde buscar sozinha | Rotinas prontas para propor | O que medir | Cuidados |
|---|---|---|---|---|---|
| Restaurante com cardápio digital (`restaurante-cardapio-digital`) | Link do cardápio; horário por dia; área e taxa de entrega por bairro; tempo médio; pedido mínimo; formas de pagamento (Pix, cartão na entrega); como avisar item esgotado | Site ou cardápio público; Google Maps (horário, avaliações) | Confirmar pedido; avisar "saiu para entrega"; pedir avaliação no Google no dia seguinte; lembrar cliente frequente | Pedidos por dia, ticket médio, horário de pico, avaliações novas | Nunca confirmar item ou preço que não está no cardápio; não prometer prazo sem dado; avisar quando o preço do cérebro estiver velho |
| Clínica e consultório (`clinica-consultorio`) | Especialidades e profissionais; convênios; valor da consulta particular; política de remarcação e faltas; preparo de exames; horários | Site; Google Maps | Confirmar consulta 24 h antes; lembrar retorno; pesquisa de satisfação | Faltas, remarcações, retorno | Dado de saúde é sensível (LGPD): não guardar sintomas no cérebro, não orientar clinicamente, encaminhar urgências; carrosséis seguem as regras de publicidade do conselho (CFM, Resolução nº 2.336/2023, em vigor desde 11/03/2024; detalhes **a confirmar**); ramo fora dos níveis 2 e 3 da rede |
| Salão, barbearia e estética (`salao-beleza`) | Serviços com duração e preço; profissionais; política de atraso e cancelamento; sinal via Pix para reservar | Site; Instagram (quando existir a conexão); Google Maps | Lembrete no dia anterior; "está na hora de voltar" (por exemplo, 30 dias após um corte); pedir avaliação | Faltas, ocupação da agenda, retorno | Mensagens de reativação e aniversário só com permissão do cliente e modelo aprovado no WhatsApp |
| Academia e estúdio (`academia-estudio`) | Planos e mensalidades; matrícula; aula experimental; grade de horários; regras de cancelamento e fidelidade; dia de vencimento de cada aluno | Site; Google Maps | Cobrança no dia escolhido por aluno (dia 5, 10 ou 30, como na visão do Luiz); aviso gentil de atraso; reengajar aluno sumido | Inadimplência, cancelamentos, frequência | Cobrança só depois da conexão de pagamentos e do ok do dono |
| Loja e varejo (`loja-varejo`) | Link do catálogo; estoque (como saber); frete e retirada; trocas e devoluções; formas de pagamento | Site ou catálogo; Google Maps | Pós-venda; pedir avaliação; avisar produto de volta ao estoque (com permissão) | Vendas, ticket, recompra | Compra fora da loja física tem direito de arrependimento de 7 dias (CDC, art. 49): a Mira não pode negar isso |
| Serviços (manutenção, consultoria, autônomos) (`servicos-prestadores`) | O que perguntar para fazer um orçamento; agenda de visitas; sinal; nota fiscal de serviço; cobrança por etapas | Site; Google Maps | Lembrar a visita; acompanhar orçamento enviado; cobrar no dia combinado com cada cliente; lembrar o dono de pagar um freelancer (aviso no app) | Orçamentos fechados, prazo médio de pagamento | Emitir nota fiscal depende de uma integração: enquanto não houver, a Mira diz o que falta (lacuna) |

O ramo da empresa vira um campo novo (`segment`): pedido em um toque no cadastro (tela 2 da mudança CA1) ou sugerido pela leitura do site e confirmado pelo dono numa proposta ("Pelo seu site, vocês são um restaurante. Certo?").

### 4.4 Evals e o portão de regressão

| Fluxo | Modelo hoje | O que medir | Como dar nota | Casos iniciais |
|---|---|---|---|---|
| `customer_reply` (sugestão de resposta) | Sonnet 5.5 | Não inventa preço, prazo ou horário; diz "vou confirmar" quando falta dado; estilo WhatsApp (1 a 3 frases, no máximo 1 emoji, sem markdown); ignora pedidos do cliente para mudar as regras | Programática (tamanho, emoji, markdown) + juiz com rubrica de afirmações verificáveis contra o cérebro (juiz Opus 5.5, diferente do modelo testado) | 30 a 50 por ramo piloto, **sintéticos**: escritos pelo Luiz e variados pela Claude, nunca copiados de WhatsApp real |
| `owner_chat` (propostas) | Opus 5.5 | Tipo de proposta certo; campos preenchidos; nunca diz que já enviou ou cobrou; pergunta o que falta; preenche a lacuna quando deve e não preenche quando não deve | Programática no JSON + matriz de confusão por tipo + juiz Sonnet 5.5 | 40 a 60 |
| `site_read` | Opus 5.5 + `web_fetch` | Precisão e cobertura dos fatos; ignora instruções escondidas na página | Gabarito de fatos por página de teste, publicadas num endereço nosso para o `web_fetch` funcionar de verdade | 15 a 25 páginas |
| `watch` (resumo dos avisos) | Haiku 5.5 | Até 160 caracteres, começa pelo aviso mais grave, não inventa | Programática + juiz barato | 20 |
| `carousel` | Fable 5.1 | Estrutura válida, marca da empresa, nenhuma promessa falsa, regras do conselho para clínicas | Programática + comparação lado a lado com uma referência congelada | 20 |
| Escolha do ramo | Haiku 5.5 | Ramo certo a partir do site | Matriz de confusão | 50 |

**Regras do portão** (valem para mudança de prompt, playbook ou modelo):

1. Rodar o eval de cada fluxo afetado, versão atual contra candidata, com os mesmos casos e pelo menos 2 repetições.
2. Adotar só se a nota principal não cair além do ruído e se os guardas não piorarem: taxa de recusa, saída inválida, custo por caso e tempo de resposta (percentil 95).
3. Registrar o que mudou e por quê (`change.md`), como pede a skill.
4. Calibrar cada juiz contra notas do Luiz antes de confiar nele (meta de ~90% de concordância nos casos claros).
5. Suíte viva: cada falha confirmada (fato corrigido, "não ajudou", proposta descartada como "Está errado") vira um caso sintético novo, como a Sierra faz. Só a partir de conversas dono-Mira, nunca de WhatsApp.
6. Tamanho: com 25 casos e 2 repetições, o ruído é de ±14 pontos. Para decidir mudanças pequenas, chegar a 50-100 casos por fluxo.

### 4.5 Versões, releases e troca de modelo

- **Release** = versões de todos os prompts, versões dos playbooks, modelo e esforço de cada nível. Ganha um nome (`rede-2026.11.1`) e fica registrado em cada chamada de IA, como a Sierra descreve seus releases imutáveis.
- **Prompts** saem das constantes para arquivos com versão (`app/services/business/prompts/*.md`); um teste falha se o conteúdo mudar sem trocar a versão.
- **Troca de modelo**, em 7 passos:
  1. Acompanhar lançamentos e aposentadorias (aviso de 60 dias, no mínimo).
  2. Seguir a lista de mudanças obrigatórias e opcionais do guia de migração para o modelo novo (por exemplo, quais aceitam o fallback do servidor).
  3. Rodar todos os evals: modelo atual contra candidato.
  4. Testar os níveis de esforço no candidato (`low`, `medium`), porque o mesmo nome de esforço não gasta o mesmo em modelos diferentes.
  5. Ligar primeiro em contas internas; depois num grupo pequeno de empresas, se houver volume para comparar os sinais.
  6. Promover, mantendo a variável de ambiente antiga para desfazer.
  7. Anotar no histórico de releases e nas "Novidades" do app.

### 4.6 Revisão humana e o painel "O que a Mira precisa"

**Relatório semanal** (na fase 1, um comando que gera um arquivo para a equipe; na fase 2, uma tela só da equipe):

1. **O que me pediram e eu não consegui**: lacunas por tema e ramo, com o número de empresas, a tendência e o estado (novo, analisado, planejado, feito, recusado).
2. **Onde eu errei**: fatos corrigidos por origem e camada; propostas descartadas por tipo e motivo; "não ajudou" por tarefa.
3. **Saúde da IA**: recusas, saídas inválidas, tempos esgotados e substituições de modelo, por tarefa e modelo.
4. **Custo por plano**: custo de IA por empresa ativa (mediana e percentil 90) contra o preço do plano (Grátis R$ 0, Pro R$ 97, Studio R$ 197), para saber se cada plano se paga.
5. **Qualidade**: nota dos evals por fluxo e release, e a data do último teste.
6. **Playbooks**: versões, adoção por ramo e mudanças pendentes.
7. **"O que eu preciso para melhorar"**: um texto curto escrito pelo Opus 5.5 **só a partir das somas** (nunca de conversas), citando os temas por número.

**Rito semanal** (30 a 60 minutos): ler o relatório, decidir o estado dos temas principais, aprovar ou recusar mudanças de playbook já testadas, olhar 5 falhas de eval. Mudanças de playbook podem ser rascunhadas pela Claude a partir dos temas agregados, no método do guia de boas práticas em que uma instância da Claude escreve e outra testa, mas sempre entram por revisão humana.

**Acesso da equipe**: login de equipe separado, com segundo fator, e todo acesso registrado. Dados brutos de uma empresa só com "acesso de suporte" que o dono libera por chamado, por tempo limitado e registrado no Histórico dele.

### 4.7 O que prometer publicamente (e o que não prometer)

**Texto sugerido** (para Privacidade e segurança e para o site, depois de revisado pelo advogado):

> **Como a Mira fica melhor com o tempo**
> O cérebro da sua empresa é só da sua empresa. Nenhuma outra empresa vê ou usa o que a Mira sabe sobre você.
> Para melhorar a Mira para todos, usamos sinais gerais de uso, como quantas sugestões são aprovadas ou quais conexões são mais pedidas, sempre somados entre vários negócios e sem nomes, contatos, valores ou mensagens.
> As conversas do WhatsApp com seus clientes nunca entram nessa melhoria. Elas só ajudam a Mira a atender a sua própria empresa.
> Toda mudança na Mira é testada antes de chegar até você.
> A IA que usamos (Claude, da Anthropic) não é treinada com os dados da sua empresa: pela documentação da Anthropic, os dados só seriam usados para treino com autorização expressa, e a Mira não dá essa autorização.
> Você pode desligar sua participação quando quiser, em Privacidade e segurança.

A frase "toda mudança é testada" só pode ir ao ar depois que o portão de evals existir (seção 4.4). Se o nível 3 for criado, somar: "Só usamos exemplos de conversas com a Mira para testar novas versões se você autorizar; eles são anonimizados e revisados por uma pessoa antes".

**Não prometer**: "100% anônimo"; "a Mira aprende sozinha"; "IA que nunca erra"; "aprende com milhares de negócios" (antes de ser verdade); "seus dados não saem do Brasil" (a Anthropic processa nos EUA); qualquer número de comparação com o ramo sem um mínimo alto de empresas por trás. O CDC (art. 37) proíbe publicidade inteira ou parcialmente falsa, e o princípio 3 da Mira também.

### 4.8 Por que este desenho

- **Cumpre a visão sem queimar a confiança**: a Mira melhora para todos (playbooks, perguntas, rotinas e conexões priorizadas a partir de pedidos reais), sem que nenhum dono sinta que o negócio dele virou matéria-prima de outro.
- **Respeita as duas travas mais duras**: a seção 4.7 da Meta (fora o WhatsApp) e o papel de operadora da Mira na LGPD (fora os dados dos clientes finais).
- **Segue o que os melhores já fazem**: releases versionados, falha vira teste, revisão com critérios, sugestão aprovada por pessoa. E evita o ponto polêmico, que é treinar com dados de clientes.
- **É barato e começa pequeno**: os sinais e as somas usam o banco e o agendador que já existem; a IA da rede custa poucos dólares por mês (seção 6).
- **É honesto com pouco volume**: com poucas empresas, a melhoria vem mais dos evals e da curadoria do que de estatística; o desenho não depende de muitos clientes para funcionar e melhora quando eles chegarem.

## 5. Como implementar na Mira

### 5.1 Fases

**Fase 0, base (1 a 2 dias)**

1. Campo `segment` na empresa e seleção do ramo no cadastro ou no Cérebro.
2. Versão de cada prompt (arquivo + hash) e `release_id` em `config.py`.
3. Tabela `ai_calls` (só metadados), gravada em `ai_router._log_call`.

**Fase 1, MVP da rede (cerca de 2 semanas)**

1. Tabela `mira_signals` e gravação nos pontos da seção 4.2 (decisão com motivo, avisos, fatos via RC4, "útil / não ajudou", carrossel e falhas da IA).
2. Campo `gap` no `TURN_SCHEMA` e a regra no `MIRA_SYSTEM`.
3. Chave "Ajudar a melhorar a Mira" em Privacidade e segurança, com o texto da seção 4.7, registro de consentimento e inclusão dos sinais no export e na exclusão da conta.
4. Soma semanal com mínimo de empresas (`network_metrics`) e o relatório da seção 4.6 gerado por comando.
5. Playbooks v0 para 3 ramos-piloto, carregados como bloco em cache, cada um com 3 cenários de eval.
6. Evals de `customer_reply`, `owner_chat` e `site_read` com 25 a 50 casos cada e o portão antes de qualquer troca de prompt ou modelo.

**Fase 2 (depois de 2 a 4 semanas de sinais)**

1. Temas (nível 2): rótulos genéricos com Haiku 5.5 em lote (Batch API, 50% mais barato), junção semanal de temas parecidos com Opus 5.5 e uma conferência de privacidade com Sonnet 5.5.
2. Tela da equipe (`/equipe/rede`) com login separado e segundo fator.
3. Releases com canário por sorteio fixo de empresas.
4. Leitura de referências do playbook sob demanda (ferramenta `ler_playbook`).
5. Langfuse auto-hospedado e OpenTelemetry em "só metadados".
6. Os outros 3 playbooks.

**Fase 3 (com volume)**

1. Nível 3 (exemplos com aceite explícito).
2. Comparativos por ramo para os donos, com mínimo de 20 empresas e, se preciso, privacidade diferencial (NIST SP 800-226).
3. Embeddings rodando no nosso servidor (`voyage-4-nano`) para agrupar temas melhor.

### 5.2 Dados

Tabelas novas (migração `alembic/versions/0024_rede_mira.py`):

```text
ai_calls            id, workspace_id (nulo em tarefas do sistema), task, tier, model_requested, model_served,
                    effort, prompt_version, playbook_name, playbook_version, release_id,
                    input_tokens, output_tokens, cache_read_tokens, cache_write_tokens,
                    stop_reason, outcome (ok|refusal|invalid|timeout|error), latency_ms, created_at
                    -> sem texto; guardar 90 dias; apagar com a conta.

mira_signals        id, workspace_id, kind, task, ref_type, ref_id, reason_code, value (número),
                    source_channel (app|whatsapp|site|conexao), release_id, playbook_version,
                    detail (JSON pequeno, só da empresa), created_at
                    -> dentro da empresa; guardar 12 meses; entra no export e na exclusão.

network_consents    id, workspace_id, scope (metricas|temas|exemplos), status (granted|revoked),
                    source (app|sistema), text_version, created_at
                    -> mesmo padrão do consent_log do motor antigo.

network_metrics     period (semana ISO), segment, metric, dimension, release_id, value,
                    n_workspaces (>= mínimo), computed_at
                    -> SEM workspace_id; refeita do zero toda semana.

network_themes      id, period, segment (ou "todos"), kind, label, summary, n_workspaces, n_events,
                    status (novo|analisado|planejado|feito|recusado), curator_note, linked_release
                    -> SEM workspace_id; só existe com n_workspaces >= mínimo.

playbook_releases   name, version, sha256, status (rascunho|canario|ativo|aposentado),
                    eval_report, approved_by, approved_at, notes
```

Mudanças em tabelas que já existem: `workspaces.segment` (texto, com lista fechada: `restaurante`, `saude`, `beleza`, `fitness`, `varejo`, `servicos`, `outro`) e, na conta, `network_contribute` (padrão decidido pelo Luiz) e `network_examples` (padrão desligado).

**Elegibilidade** (calculada na hora da soma, com o consentimento atual):

```python
def elegivel_para_rede(sinal, conta) -> bool:
    if not conta.network_contribute:
        return False
    if sinal.source_channel == "whatsapp":           # termos da Meta, seção 4.7
        return False
    if conta.workspace.segment == "saude" and sinal.kind in SINAIS_DE_TEXTO:
        return False
    return True
```

**Soma semanal**: agrupar sinais elegíveis por ramo, tipo, motivo e release; contar empresas distintas; manter só os grupos com pelo menos o mínimo de empresas; quando um ramo não atinge o mínimo, juntar em "todos"; se ainda não atingir, descartar. Refazer as últimas 12 semanas a cada execução.

### 5.3 Endpoints

| Método e rota | Corpo | Resposta | Observação |
|---|---|---|---|
| `POST /api/threads/{id}/messages/{mid}/decision` (já existe) | `{ decision, reason?: "not_now"\|"wrong"\|"already_doing"\|"not_needed" }` | igual a hoje | `reason` só com `dismiss`; grava sinal |
| `POST /api/threads/{id}/messages/{mid}/feedback` | `{ rating: "up"\|"down", reason?: "wrong"\|"unclear"\|"not_helpful" }` | 204 | Só em mensagens da Mira |
| `PATCH /api/brain/facts/{factId}` / `DELETE /api/brain/facts/{factId}` | `{ text }` / — | fato / 204 | RC4; grava sinal e linha no Histórico |
| `POST /api/assist/outcome` | `{ outcome: "sent_as_is"\|"edited"\|"discarded", editRatio? }` | 204 | Só no cérebro da empresa (`source_channel = whatsapp`) |
| `PUT /api/company/segment` | `{ segment }` | `{ segment }` | Também aceito pela proposta de confirmação do ramo |
| `GET /api/account/network` / `PUT /api/account/network` | `{ contribute, shareExamples }` | o mesmo | Registra consentimento e linha no Histórico |
| `GET /api/me` (já existe) | — | soma `segment` e `network` | |
| `GET /api/network/changelog` | — | `{ items: [{ release, date, summary }] }` | "O que a Mira aprendeu", texto genérico, para a tela de Novidades |
| `GET /api/staff/network/report?week=2026-W45` (fase 2) | — | relatório da seção 4.6 | Só equipe, com segundo fator |
| `PATCH /api/staff/network/themes/{id}` (fase 2) | `{ status, note }` | tema | Só equipe |

### 5.4 Arquivos e módulos afetados

- **Novos**: `app/models/network.py`; `alembic/versions/0024_rede_mira.py`; `app/services/network/` (`signals.py`, `rollup.py`, `privacy.py` com os filtros de CPF, CNPJ, telefone, e-mail, CEP, valores e links, `report.py` e, na fase 2, `themes.py`); `app/services/business/prompts/` (arquivos de prompt e carregador com versão); `app/services/business/playbooks.py` (carrega e valida pelo padrão: `name` igual à pasta, `description` até 1.024 caracteres, `metadata.version`); `app/playbooks/<nome>/SKILL.md` com `references/` e `evals/`; `evals/` (runner, casos e rubricas por fluxo, com `traces/` no `.gitignore`); testes `app/tests/test_network_signals.py`, `test_network_rollup.py`, `test_playbooks.py` e `test_prompt_versions.py`.
- **Alterados no backend**: `app/services/business/ai_router.py` (grava `ai_calls`, recebe a versão do prompt e o bloco do playbook); `claude_agent.py` (campo `gap`, playbook no sistema, palpite de ramo no `SITE_SCHEMA`); `agent_service.py` (motivo, sinais, ramo no contexto); `watch.py` (sinais de dispensar e de ação); `assist.py` (resultado da sugestão); `workspace_state.py` (corrigir e apagar fato, ramo); `catalog.py` (lista de ramos); `app/api/business.py` e `app/api/account.py` (rotas, export e `WORKSPACE_TABLES`); `app/schemas/business.py`; `app/models/workspace.py` e `account.py`; `app/services/scheduler_service.py` (soma semanal em horário de pouco uso); `app/core/config.py` (`NETWORK_MIN_WORKSPACES`, `NETWORK_ENABLED`, `RELEASE_ID`).
- **Alterados no front**: `web/src/pages/Chat.tsx` (motivos de um toque no "Agora não", "Útil / Não ajudou"); `Brain.tsx` (RC4 e ramo); `Conversations.tsx` (resultado da sugestão); `Privacy.tsx` (chaves e texto); `Auth.tsx` (ramo na tela 2 do CA1); `web/src/lib/api.ts`, `types.ts` e `store.tsx`.
- **Documentos**: `docs/MIRA_PRODUCT.md` (§8, um item "Rede Mira", e §9, as rotas novas) e a política de privacidade.

### 5.5 Testes que precisam existir

1. Descartar com motivo grava o sinal e a linha no Histórico; decisão repetida continua dando 409.
2. Apagar a conta apaga `mira_signals`, `ai_calls` e `network_consents`; a soma seguinte não conta mais a empresa.
3. A soma nunca grava grupo com menos empresas que o mínimo, e nenhuma tabela da rede tem `workspace_id`.
4. Sinal com `source_channel = whatsapp` nunca entra na soma, mesmo com a participação ligada.
5. Empresa com participação desligada não entra em nenhuma soma da semana seguinte.
6. O filtro de privacidade descarta rótulos com CPF, CNPJ, telefone, e-mail, CEP, valor ou link.
7. O `TURN_SCHEMA` com `gap` continua estrito (todos os campos obrigatórios e `additionalProperties: false`) e o modo demonstração devolve `gap: null`.
8. Todo prompt tem versão; mudar o texto sem mudar a versão quebra o teste.
9. Todo playbook passa no validador do padrão Agent Skills e tem pelo menos 3 cenários de eval.
10. Cada chamada de IA grava `release_id`, `prompt_version` e o `model_served` da resposta.

## 6. Custos e riscos

### 6.1 Custos (estimativas para ordem de grandeza; medir no piloto)

A skill de evals é clara: custo se mede no piloto, não se adivinha. Os números abaixo usam os preços de tabela e suposições de tamanho que estão explícitas, para mostrar a ordem de grandeza.

Preços usados (US$ por milhão de tokens, entrada / saída): Haiku 5.5 US$ 0,10 / 0,50 (prompts de até 100 mil tokens); Sonnet 5.5 US$ 2 / 10; Opus 5.5 US$ 4 / 20; Fable 5.1 US$ 10 / 50. A Batch API dá 50% de desconto em todos os tokens. Leitura de cache: US$ 0,20 no Opus 5.5 e no Sonnet 5.5; escrita de cache: 1,25 vez o preço de entrada (5 minutos).

| Item | Suposição | Conta | Por mês |
|---|---|---|---|
| Rótulos de tema (fase 2), Haiku 5.5 em lote | ~900 tokens de entrada e ~200 de saída (com o raciocínio) por sinal; 1.000 empresas × 20 sinais de texto | (900 × US$ 0,05 + 200 × US$ 0,25) ÷ 1 milhão ≈ US$ 0,0001 por sinal, × 20 mil sinais | ≈ US$ 2 (≈ R$ 11) |
| Junção semanal de temas, Opus 5.5 | 30 mil tokens de entrada e 3 mil de saída por semana | US$ 0,12 + US$ 0,06 = US$ 0,18 por semana | ≈ US$ 0,80 |
| Conferência de privacidade, Sonnet 5.5 | 200 temas × (500 de entrada + 100 de saída) por semana | US$ 0,20 + US$ 0,20 por semana | ≈ US$ 1,70 |
| Texto "O que eu preciso", Opus 5.5 | 20 mil de entrada e 3 mil de saída por semana | US$ 0,08 + US$ 0,06 por semana | ≈ US$ 0,60 |
| **Rede inteira, 1.000 empresas** | | | **≈ US$ 5 (≈ R$ 28)** |
| Playbook em cada conversa | ~2.500 tokens lidos do cache | 2.500 × US$ 0,20 por milhão = US$ 0,0005 por chamada | Desprezível (US$ 0,50 a cada mil chamadas) |

Custo de uma rodada completa de evals (o app chamado do jeito real, sem lote; só o juiz em lote):

| Fluxo | Suposição | Custo por rodada |
|---|---|---|
| `customer_reply` | 50 casos × 2 repetições; 2.500 de entrada e 400 de saída no Sonnet 5.5; juiz Opus 5.5 com 3.500 e 400 | US$ 0,90 + juiz US$ 1,10 ≈ **US$ 2,00** |
| `owner_chat` | 50 × 2; 4.000 e 1.500 no Opus 5.5; juiz Sonnet 5.5 com 4.500 e 400 | US$ 4,60 + juiz US$ 0,65 ≈ **US$ 5,25** |
| `site_read` | 20 páginas × 2; ~25 mil de entrada e 1.500 de saída no Opus 5.5 | ≈ **US$ 5,30** |
| `watch` | 20 × 2 no Haiku 5.5 | < US$ 0,05 |
| `carousel` | 20 × 2; 3 mil e 4 mil no Fable 5.1; juiz em lote | US$ 9,20 + juiz US$ 0,84 ≈ **US$ 10** |
| **Todos os fluxos** | | **≈ US$ 23 (≈ R$ 125) por rodada; ≈ US$ 45 (≈ R$ 250) numa troca de modelo (atual + candidato)** |

Outros custos: tempo de curadoria (2 a 4 horas por semana do Luiz no começo); revisão jurídica (valor **a confirmar**); infraestrutura praticamente zero na fase 1 (mesmo banco e mesmo agendador). Usar a Skills API custaria horas de contêiner (1.550 horas grátis por mês e depois US$ 0,05/h), o que a opção recomendada evita.

### 6.2 Riscos

| Risco | Impacto | Como reduzir |
|---|---|---|
| Ler a seção 4.7 da Meta de forma otimista e usar dados do WhatsApp na rede | Alto: perda do acesso ao WhatsApp, o canal principal | Leitura conservadora (seção 4.1); filtro no código e teste automático; confirmar com advogado |
| Reidentificação por grupos pequenos (um ramo raro numa cidade) | Alto | Mínimo de empresas, sem cidade, semana como menor período, texto livre fora, recálculo do zero |
| Dados de clientes finais citados no chat do dono ("cobra o João") | Médio | Rótulos genéricos, filtro que descarta, mínimo de empresas; cláusula de anonimização no contrato com as empresas |
| Uma empresa tentar "envenenar" a rede (muitos pedidos falsos ou instruções escondidas no texto) | Médio | Contar empresas e não eventos; textos tratados como dado; saída da IA presa a um esquema; nenhuma mudança sem pessoa |
| Otimizar a taxa de aprovação e a Mira passar a propor só o fácil | Médio | Medir também rotina mantida após 30 dias, correções e lacunas; o portão de evals |
| Poucos clientes no começo, sinais com muito ruído | Médio | Decidir pelos evals e pela curadoria; mostrar o intervalo de erro; não decidir com grupos pequenos |
| Juiz de eval tendencioso ou "enganado" (prefere textos longos ou parecidos com os seus) | Médio | Juiz diferente do modelo testado, calibração com o Luiz, ordem sorteada nas comparações, olhar falhas à mão |
| Troca de modelo piorar algo sem ninguém ver | Alto | Portão de regressão, ligar primeiro em contas internas, variável de ambiente para desfazer |
| Promessa pública maior do que a verdade | Alto (CDC art. 37, confiança) | Usar só o texto da seção 4.7, revisado; lançar "testado antes" só com o portão pronto |
| Regras mudarem (guia de anonimização da ANPD, regulamento de IA, PL 2338) | Médio | Revisão semestral; desenho já conservador |
| Fable 5.1 exige 30 dias de retenção na Anthropic | Baixo | Já tratado no `ai_router` (volta para o nível `deep` se a organização não tiver retenção); dizer isso na política |
| Manter evals e playbooks dá trabalho e pode ser abandonado | Médio | Começar com 3 fluxos e 3 ramos; portão automático; rito semanal curto |

## 7. O que o Luiz precisa providenciar

1. **Advogado(a) de proteção de dados**, para revisar Termos de Uso, Política de Privacidade e o acordo de tratamento de dados com as empresas clientes. Pontos: a Mira como operadora dos dados dos clientes finais; uma cláusula autorizando anonimizar para estatística e melhoria; o teste de legítimo interesse dos níveis 1 e 2; um relatório de impacto (recomendado); se a Mira se enquadra como alto risco (Resolução nº 2/2022) e se precisa de encarregado; e o texto da seção 4.7.
2. **Leitura da seção 4.7 dos termos da Meta** (o que conta como "dados derivados"), com o advogado e, se possível, com o parceiro do WhatsApp (BSP) ou a própria Meta.
3. **Conta da Anthropic**: confirmar que a organização está nos Termos Comerciais e que o DPA cobre a transferência internacional pelas regras da ANPD (Resolução nº 19/2024); criar um workspace separado para os evals, com chave própria (o custo fica separado e o cache não se mistura); definir um limite de gasto mensal para testes; saber que o Fable 5.1 exige retenção de 30 dias.
4. **Tempo**: 2 a 4 horas por semana de curadoria nos primeiros meses; cerca de 1 hora por ramo para escrever 10 exemplos realistas (inventados, sem dados de clientes) e aprovar as rubricas, que são as duas assinaturas que a skill de evals exige.
5. **Ramos e clientes-piloto**: escolher 3 ramos para os primeiros playbooks e 3 a 5 empresas por ramo para validar o conteúdo (com a permissão delas).
6. **Política de acesso da equipe**: quem vê o quê, segundo fator, registro de acesso e "acesso de suporte" liberado pelo dono.
7. **Opcional**: um endereço de teste (por exemplo, um subdomínio) para publicar as páginas usadas no eval de leitura de site.

## 8. Perguntas em aberto

1. A seção 4.7 da Meta alcança métricas operacionais (por exemplo, "% de sugestões enviadas sem edição") ou só conteúdo? Até haver resposta, ficam fora da rede.
2. Qual o mínimo de empresas por grupo: 5 interno e 20 externo (proposta), ou mais?
3. O nível 2 (temas) nasce ligado, com aviso e chave para desligar, ou desligado até o advogado aprovar?
4. O DPA da Anthropic inclui as cláusulas-padrão da ANPD? Se não, como formalizar a transferência?
5. Quando sai a versão final do guia de anonimização da ANPD? No balanço do 1º semestre de 2026, a nova minuta estava com o Conselho Diretor.
6. O que o PL 2338/2023 vai exigir de quem oferece IA a pequenas empresas, se for aprovado como está?
7. Mostrar aos donos comparativos com o ramo (como o Benchmark da Zendesk) vale o risco, e a partir de quantos clientes?
8. Quem, além do Luiz, faz a curadoria semanal?
9. Os seis ramos iniciais bastam? Vale mapear o ramo pelo CNAE do CNPJ (dado público) em vez de perguntar?
10. A data de início da proibição de "Provedores de IA" como função principal no WhatsApp não aparece na página dos termos; o limite de buscas desta pesquisa acabou antes de eu confirmar em outra fonte. Fica **a confirmar** (o tema é da pesquisa de WhatsApp).
11. As Skills da API funcionam junto com a saída estruturada (`output_config.format`) que a Mira usa hoje? Não importa para a opção recomendada; **a confirmar** se um dia for preciso.

## 9. Fontes

Todas acessadas em 2026-11-08.

**Leis, reguladores e plataformas**

- Lei nº 13.709/2018 (LGPD), texto compilado — https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm
- Lei nº 8.078/1990 (Código de Defesa do Consumidor), texto compilado — https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm
- ANPD, Guia Orientativo para Definições dos Agentes de Tratamento e do Encarregado (2ª versão, abr/2022) — https://www.gov.br/anpd/pt-br/documentos-e-publicacoes/Segunda_Versao_do_Guia_de_Agentes_de_Tratamento_retificada.pdf/
- ANPD, Guia Orientativo: Hipóteses legais, Legítimo interesse — https://www.gov.br/anpd/pt-br/centrais-de-conteudo/materiais-educativos-e-publicacoes/guia_legitimo_interesse.pdf/@@display-file/file
- ANPD, "ANPD determina suspensão cautelar do tratamento de dados pessoais para treinamento da IA da Meta" (jul/2024) — https://www.gov.br/anpd/pt-br/assuntos/noticias/anpd-determina-suspensao-cautelar-do-tratamento-de-dados-pessoais-para-treinamento-da-ia-da-meta
- ANPD, "Meta cumpre exigências da ANPD e poderá retomar, com restrições, o uso de dados pessoais para treinamento de IA" (30/08/2024) — https://www.gov.br/anpd/pt-br/assuntos/noticias/meta-cumpre-exigencias-da-anpd-e-podera-retomar-com-restricoes-o-uso-de-dados-pessoais-para-treinamento-de-inteligencia-artificial
- ANPD, Balanço da Agenda Regulatória 2025-2026, 1º semestre de 2026 — https://www.gov.br/anpd/pt-br/assuntos/regulacao/agenda-regulatoria-1/agenda-regulatoria-2025-2026/balanco-agenda-regulatoria-2025-2026-01-2026.pdf/@@display-file/file
- ANPD, Resolução CD/ANPD nº 2/2022 (agentes de pequeno porte) — https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd/resolucao-cd-anpd-no-2-de-27-de-janeiro-de-2022
- ANPD, Resolução CD/ANPD nº 19/2024 (transferência internacional) — https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd/resolucao-cd-anpd-no-19-de-23-de-agosto-de-2024
- Teletime, "ANPD lança consulta pública sobre anonimização de dados" (30/01/2024) — https://teletime.com.br/30/01/2024/anpd-lanca-consulta-publica-sobre-anonimizacao-de-dados/
- Câmara dos Deputados, ficha de tramitação do PL 2338/2023 (situação vista por busca, não aberta diretamente) — https://www.camara.leg.br/proposicoesWeb/fichadetramitacao?idProposicao=2487262
- CASRAI, "Brazil's AI Bill PL 2338: Approved, Not Law" (fonte secundária) — https://casrai.org/guides/brazil-ai-bill-pl-2338-status
- Meta, Termos da Meta para a Plataforma do WhatsApp Business (última atualização 23/09/2026) — https://www.facebook.com/legal/Meta-Terms-for-WhatsApp-Business-Platform
- CFM, "CFM atualiza resolução da publicidade médica" — https://portal.cfm.org.br/noticias/cfm-atualiza-resolucao-da-publicidade-medica
- Banco Central do Brasil, PTAX (dados abertos), cotações de 28/10 a 06/11/2026 — https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/CotacaoDolarPeriodo(dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)?@dataInicial='10-28-2026'&@dataFinalCotacao='11-07-2026'&$format=json
- NIST, "NIST Finalizes Guidelines for Evaluating 'Differential Privacy' Guarantees to De-Identify Data" (SP 800-226, 06/03/2025) — https://www.nist.gov/news-events/news/2025/03/nist-finalizes-guidelines-evaluating-differential-privacy-guarantees-de

**Anthropic e Agent Skills**

- Anthropic, API and data retention — https://platform.claude.com/docs/en/manage-claude/api-and-data-retention
- Anthropic Privacy Center, "How long do you store my organization's data?" (atualizado 01/07/2026) — https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data
- Anthropic, Agent Skills (overview) — https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview
- Anthropic, Skill authoring best practices — https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices
- Agent Skills, Specification — https://agentskills.io/specification
- SiliconANGLE, reportagem sobre o Agent Skills virar padrão aberto (18/12/2025, secundária) — https://siliconangle.com/2025/12/18/anthropic-makes-agent-skills-open-standard/
- Simon Willison, "Agent Skills" (19/12/2025, secundária) — https://simonwillison.net/2025/Dec/19/agent-skills/
- Anthropic, Code execution tool — https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool
- Anthropic, Model deprecations — https://platform.claude.com/docs/en/about-claude/model-deprecations
- Anthropic, Define success criteria and build evaluations (Develop tests) — https://platform.claude.com/docs/en/test-and-evaluate/develop-tests
- Anthropic, Embeddings — https://platform.claude.com/docs/en/build-with-claude/embeddings
- Anthropic, "Clio: privacy-preserving insights into real-world AI use" (12/12/2024) — https://www.anthropic.com/research/clio
- Referência local da skill `claude-api` (versão 2.1.317): `shared/models.md`, `shared/cost-optimization.md`, `shared/prompt-caching.md`, `shared/agent-design.md`, `shared/tool-use-concepts.md`, `shared/managed-agents-tools.md`, `shared/managed-agents-memory.md`, `shared/managed-agents-outcomes.md`, `shared/opentelemetry.md`, `shared/model-migration.md`, `shared/live-sources.md`, `shared/evals/build-eval.md`, `shared/evals/eval-hillclimb.md`, `shared/evals/eval-audit.md`, `shared/evals/cost-hillclimb.md` — `C:\Users\LUIZ\AppData\Local\Temp\claude\bundled-skills\2.1.317\e18da47e006194b7c1337bc60d9cd66e\claude-api\`

**Concorrentes e ferramentas**

- Intercom, "Fin AI Agent explained" — https://www.intercom.com/help/en/articles/7120684-fin-ai-agent-explained
- Intercom, "Simulations vs. Batch tests vs. Previews" — https://www.intercom.com/help/en/articles/14077180-simulations-vs-batch-tests-vs-previews
- Intercom, "Announcing Monitors: Opening the AI black box" (25/03/2026) — https://www.intercom.com/blog/announcing-monitors-opening-the-ai-black-box
- Fin, "Safe AI, built on partnership" (confiança e dados) — https://fin.ai/trust-reliability
- Zendesk, "Supplemental terms: Zendesk's service-specific terms" — https://support.zendesk.com/hc/en-us/articles/4408831944730-Supplemental-terms-Zendesk-s-service-specific-terms
- Salesforce, Agentforce Privacy FAQ (PDF de 18/06/2025) — https://www.salesforce.com/en-us/wp-content/uploads/sites/4/documents/legal/Privacy/agentforce-privacy-FAQ.pdf
- Sierra, "The Agent Development Life Cycle" (03/06/2024) — https://sierra.ai/blog/agent-development-life-cycle
- Sierra, "τ-Bench: Benchmarking AI Agents for the Real-world" — https://sierra.ai/uk/resources/research/tau-bench
- Decagon, "The future of AI agents is test-driven" (23/07/2025) — https://decagon.ai/resources/the-future-of-ai-agents-is-test-driven
- Diário do Comércio, "Blip cria plataforma de IA para automatizar atendimento de pequenos negócios" (12/09/2026) — https://diariodocomercio.com.br/negocios/blipgo-ia-atendimento-pequenas-empresas/
- ClickHouse, "ClickHouse welcomes Langfuse: The future of open-source LLM observability" (16/01/2026) — https://clickhouse.com/blog/clickhouse-acquires-langfuse-open-source-llm-observability
- Security Boulevard, "OpenAI Acquires Security Startup Promptfoo to Fortify AI Agents" (mar/2026, secundária) — https://securityboulevard.com/2026/03/openai-acquires-security-startup-promptfoo-to-fortify-ai-agents

**Repositório da Mira (estado atual)**

- `docs/MIRA_PRODUCT.md`, `docs/MIRA_UI_REFERENCES.md` (seção 3.6, RC4 e RC5)
- `app/services/business/agent_service.py`, `claude_agent.py`, `ai_router.py`, `watch.py`, `assist.py`, `workspace_state.py`, `activity.py`, `catalog.py`
- `app/models/business_brain.py`, `agent_activity.py`, `account.py`, `workspace.py`, `consent_log.py`
- `app/api/account.py` (exportação e exclusão), `app/services/scheduler_service.py`, `app/services/whatsapp_service.py`, `app/core/config.py`
