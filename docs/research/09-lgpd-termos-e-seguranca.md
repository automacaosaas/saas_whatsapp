# 09 — LGPD, Termos de Uso e Segurança da Mira

> **Status:** pesquisa de apoio, feita em 08/11/2026. **Não é parecer jurídico.** Todo texto com cara de documento legal
> (Termos, Política, contrato de tratamento de dados) aparece como **MINUTA PARA REVISÃO DE ADVOGADO** e não pode ser
> publicado assim.
> **Marcas usadas:** **(a confirmar)** = não consegui confirmar em fonte primária; **(interpretação)** = leitura minha da
> regra, que um advogado precisa validar; **(estimativa)** = número de planejamento, não é fato.
> **Limite da pesquisa:** o orçamento de buscas na web acabou no meio do trabalho. Depois disso, só li páginas oficiais
> já conhecidas. Onde não deu para confirmar, está escrito.

---

## 1. Resumo

A Mira é **controladora** dos dados dos donos que assinam e **operadora** dos dados dos clientes de cada empresa
(WhatsApp, cobranças, pedidos, notas), agindo sob as instruções do dono. Falta sobretudo documento e processo: Termos,
Política de Privacidade, DPA com cada cliente, encarregado, registro das operações, plano de incidentes (3 dias úteis,
Res. CD/ANPD 15/2024) e uma decisão sobre transferência internacional: o DPA da Anthropic não traz as cláusulas-padrão da
ANPD, exigidas desde 23/08/2025. No produto, antes de falar com clientes finais: o atendimento não pode esconder que é IA
(exigência da Política de Uso da Anthropic); cobranças por cliente não podem ficar na camada "Financeiro", que é pública; e
a "Rede Mira" não pode aprender com dados do WhatsApp (os termos da Meta proíbem, mesmo anonimizados). A segurança do repo
já tem boa base; o alvo é o **OWASP ASVS 5.0 nível 2**, começando por hash de senha mais forte, cookie `__Host-`, `/docs`
fechado em produção, registros de acesso por 6 meses (Marco Civil) e MFA.

---

## 2. O que existe hoje no mercado (regras, padrões e prática)

### 2.1 Quem é quem na LGPD dentro da Mira

| Dado | Quem decide finalidade e meios (controlador) | Papel da Mira | Por quê |
|---|---|---|---|
| Conta do dono (nome, e-mail, senha em hash), empresa, plano, uso do app, cobrança da assinatura, registros de acesso | **Mira** | **Controladora** | A Mira decide por que e como trata. Precisa de Política de Privacidade própria, base legal e encarregado ou canal |
| Cérebro, conversas do dono com a Mira, rotinas, carrosséis, logo e marca | **Empresa cliente** (quase tudo é dado da empresa; o que for pessoal, como o nome de um cliente citado no chat, é da empresa) | **Operadora** | A Mira trata para servir aquela empresa |
| Clientes finais: conversas no WhatsApp, pedidos, boletos/Pix, lembretes, notas fiscais, freelancers a pagar | **Empresa cliente** | **Operadora** | O operador trata conforme as instruções do controlador (LGPD art. 39). Responde solidariamente se descumprir a lei ou as instruções lícitas (art. 42 §1º, I) |
| O que a Mira usa para fins próprios: Rede Mira, métricas de produto, antifraude, segurança | **Mira** | **Controladora dessa finalidade** | O operador só trata para a finalidade do controlador ([guia da ANPD sobre agentes de tratamento, v2.0, 27/04/2022](https://www.conjur.com.br/2022-jun-23/limae-salgado-guia-orientativo-20-anpd//?print=1)). Usar o dado para finalidade própria faz da Mira controladora, com base legal própria (interpretação) |
| Suboperadores: Anthropic (IA), Meta (WhatsApp Cloud API), hospedagem, e-mail, pagamentos, transcrição de voz | — | — | A Anthropic se declara *processor* do cliente no DPA (seção B.1). A Meta aplica os *Meta Global Processor Terms* quando atua como processadora (Termos da Plataforma WhatsApp, §1.4) |

Consequência prática: a Mira precisa de **dois conjuntos de documentos**.
- Política de Privacidade, para o papel de controladora.
- Termos de Uso com um **Acordo de Tratamento de Dados (DPA)** anexo, para o papel de operadora. Esse acordo define
  instruções, suboperadores, segurança, incidentes, devolução e exclusão.

### 2.2 Normas brasileiras que valem hoje

| Norma | O que importa para a Mira | Data / situação |
|---|---|---|
| **LGPD** (Lei 13.709/2018) | Bases legais: art. 7º (10 hipóteses) e art. 11 (dados sensíveis). Informação ao titular (art. 9º). Direitos (art. 18): confirmação, acesso, correção, anonimização, bloqueio ou eliminação, portabilidade, informação sobre compartilhamento, revogação. Resposta simplificada imediata ou completa em até 15 dias (art. 19). Revisão de decisão só automatizada (art. 20). Transferência internacional (art. 33; cláusulas-padrão no inciso II, "b"). Registro das operações pelo controlador **e** pelo operador (art. 37). RIPD a pedido da ANPD (art. 38). Encarregado (art. 41). Segurança desde a concepção (art. 46). Incidentes (art. 48). Multa de até 2% do faturamento no Brasil, sem tributos, limitada a R$ 50 milhões por infração (art. 52, II) | Em vigor. Texto lido em 08/11/2026 |
| **Res. CD/ANPD 2/2022** (agentes de pequeno porte) | Microempresas, EPP e startups podem não nomear encarregado, mas mantêm um canal com o titular (art. 11), e têm prazos em dobro (art. 14). **Não valem** para quem faz tratamento de **alto risco** (art. 3º, I). Alto risco é um critério geral (larga escala ou afetar significativamente direitos) somado a um específico: tecnologia emergente ou inovadora, vigilância, decisão só automatizada, ou dados sensíveis, de crianças, adolescentes ou idosos (art. 4º) | Em vigor. Em set/2026 a ANPD arquivou o guia de alto risco e o tema deve voltar junto com o RIPD |
| **Res. CD/ANPD 15/2024** (incidentes) | Avisar a ANPD e os titulares em **3 dias úteis** desde o conhecimento (arts. 6º e 9º). O prazo é **em dobro** para pequeno porte (art. 6º §8º e art. 9º §6º). A comunicação pode ser complementada em até 20 dias úteis (art. 6º §3º, conforme resumos de escritórios). Risco relevante = afetar significativamente direitos **e** envolver dado sensível, de criança, adolescente ou idoso, financeiro, de autenticação, protegido por sigilo ou em larga escala (art. 5º). **Registrar todo incidente, mesmo sem comunicação, por no mínimo 5 anos** (art. 10). Aviso ao titular em linguagem simples (art. 9º) | Resolução de 24/04/2024, no DOU de 26/04/2024 |
| **Res. CD/ANPD 18/2024** (encarregado) | Regulamenta a atuação do encarregado (a confirmar: detalhes sobre divulgação, pessoa física ou jurídica e conflito de interesse) | Em vigor (a confirmar no texto) |
| **Res. CD/ANPD 19/2024** (transferência internacional) | Cláusulas-padrão (SCCs) da ANPD incorporadas **sem alterar o texto**, só os campos permitidos. As alternativas (cláusulas específicas, normas corporativas globais, adequação) dependem de decisão ou aprovação da ANPD. Exportador e importador entregam as cláusulas ao titular que pedir e publicam informação simplificada | Publicada em 23/08/2024. O prazo para adaptar contratos **acabou em 23/08/2025** |
| **Adequação mútua Brasil–UE** | Transferências entre Brasil e UE/EEE dispensam cláusulas-padrão. **Não cobre os EUA** | Anunciada em 26/01/2026. Número da resolução: Res. 32/2026 em fonte secundária (a confirmar) |
| **Lei 15.352/2026** | A ANPD vira **Agência Nacional de Proteção de Dados** (agência reguladora com autonomia) e ganha papel central no ECA Digital | Conversão da MP 1.317/2025. Publicada por volta de 25/02/2026 (a confirmar a data no DOU) |
| **Agenda regulatória 2025-2026** (Res. 23/2024, atualizada pela Res. 31/2025) | Itens pendentes: direitos dos titulares, **IA** (critérios para revisar decisões automatizadas e aplicar a LGPD no treino e no uso de IA), alto risco, RIPD | Em andamento. Em 01/09/2026 abriu a consulta para a agenda 2027-2028 (IA, biometria, crianças, direitos) |
| **Res. CD/ANPD 30/2025** (Mapa de Temas Prioritários 2026-2027) | **IA e tecnologias emergentes** viram eixo de fiscalização, o primeiro capítulo próprio sobre IA | Resolução de 23/12/2025 |
| **ECA Digital** (Lei 15.211/2025) | Vale para produtos e serviços de TI **direcionados** a crianças e adolescentes ou de **acesso provável** por eles. Exige verificação de idade confiável (a autodeclaração não basta), supervisão parental e outras regras. Sanções podem chegar a 10% do faturamento (fonte secundária; a confirmar) | Em vigor desde **17/03/2026** |
| **Marco Civil da Internet** (Lei 12.965/2014) | Art. 15: o provedor de aplicação com CNPJ e fins econômicos **guarda os registros de acesso** (data, hora e IP) **por 6 meses**, sob sigilo e em ambiente controlado. Art. 7º, X: o usuário pode pedir a exclusão definitiva ao fim da relação, salvo guarda obrigatória | Em vigor |
| **CDC** (Lei 8.078/1990) | Art. 6º, III: informação clara. Art. 42: cobrança sem ridículo, constrangimento ou ameaça; quem foi cobrado a mais recebe em dobro (parágrafo único). Art. 42-A: todo documento de cobrança traz nome, endereço e CPF ou CNPJ do fornecedor. Art. 43 §2º: avisar por escrito a abertura de cadastro. Art. 49: arrependimento em 7 dias na contratação fora do estabelecimento. **Art. 71 (crime):** cobrar com ameaça, coação, constrangimento ou afirmação falsa, ou de forma que exponha o consumidor a ridículo ou **interfira no trabalho, descanso ou lazer**. Pena de 3 meses a 1 ano de detenção, mais multa | Em vigor |
| **Decreto 7.962/2013** (comércio eletrônico) | Exibir em destaque nome, CNPJ e endereço físico e eletrônico, preço e condições (art. 2º). Resumo do contrato, canal de atendimento com resposta em até 5 dias e contrato que o cliente possa guardar (art. 4º). Arrependimento pela mesma ferramenta da contratação (art. 5º) | Em vigor. Vale para a venda dos planos da Mira, se o cliente for consumidor (ver seção 8) |

### 2.3 Inteligência artificial: o que o Brasil exige hoje

- **Ainda não há lei de IA.** O PL 2338/2023 passou no Senado em dez/2024 e está em comissão especial na Câmara. Segundo
  fonte secundária de out/2026, o parecer ainda não foi apresentado (a confirmar). Se for aprovado, a ANPD coordena o
  sistema nacional de IA.
- **A ANPD já atua sobre IA.**
  - Publicou o *Radar Tecnológico* vol. 3 sobre IA generativa em nov/2024. Os riscos apontados: coleta por raspagem
    sem base legal, conteúdo sintético com dados de pessoas reais e "alucinações".
  - Pôs a IA como eixo de fiscalização em 2026-2027 (Res. 30/2025).
  - Prevê na agenda critérios para revisar decisões automatizadas.
  - Roda um *sandbox* de transparência algorítmica até dez/2026, sem relatório final ainda.
- **O que já vale hoje:**
  - LGPD: transparência (art. 6º, VI), informação (art. 9º) e revisão de decisão automatizada (art. 20).
  - CDC: informação clara (art. 6º, III). Fingir ser uma pessoa pode ser lido como prática enganosa (interpretação).
  - **Política de Uso da Anthropic** (contrato), detalhada na seção 2.4. É a regra mais objetiva e exige avisar o cliente
    final.

### 2.4 Regras dos fornecedores que a Mira usa

**Anthropic (Claude)**

| Documento | O que diz (resumo, não citação) | Data |
|---|---|---|
| *Commercial Terms* | O cliente mantém os direitos sobre o que envia e é dono das saídas. A Anthropic **não treina modelos** com o conteúdo do cliente. O DPA vem incorporado. O cliente deve avisar seus usuários de que afirmações factuais das saídas precisam ser checadas antes de usar. A responsabilidade de cada parte tem teto no valor pago nos últimos 12 meses. A Anthropic dá indenização de propriedade intelectual, com exceções. Os serviços não são para uso de consumidor | Vigência 17/06/2025 |
| *Data Processing Addendum* | A Anthropic é **operadora (processor)** e o cliente é o controlador. Há suboperadores com aviso prévio e **15 dias para objeção**. Avisa violação de segurança **sem demora e em até 48 h**. Devolve e apaga os dados **em até 30 dias** após o fim do contrato. Tem auditoria externa anual (cita relatório SOC 2). Para transferências usa as SCCs da UE e os adendos do Reino Unido e da Suíça. **Não menciona LGPD, ANPD nem cláusulas-padrão brasileiras** | Vigência 24/02/2025 |
| Privacy Center: retenção da API | Entradas e saídas da API são **apagadas em até 30 dias**, com estas exceções: acordo específico (ZDR), recursos com retenção controlada pelo cliente (ex.: Files API), aplicação da Política de Uso ou exigência legal. Conteúdo sinalizado por violação fica **até 2 anos**, e as pontuações dos classificadores **até 7 anos**. Sites de terceiros falam em "7 dias desde set/2025", mas a página oficial diz 30 dias. Adoto 30 | Página atualizada em 01/07/2026 |
| *Covered Models* | São **Covered Models** o Claude Fable 5 e o Mythos 5 (desde 09/06/2026) e o **Fable 5.1** e o Mythos 5.1 (desde 31/08/2026). Para eles, prompts e respostas ficam **no mínimo 30 dias** e depois são apagados, salvo investigação de segurança ou obrigação legal. Sistemas automáticos de segurança analisam o que fica retido. Revisão humana só por caminho controlado, quando algo é sinalizado. **Não há ZDR** para esses modelos; existe uma opção temporária para clientes elegíveis até os *Enterprise Frontier Safeguards*, que começam no outono de 2026 do hemisfério norte. Na API, uma org ou workspace com ZDR recebe erro 400 nesses modelos | Página de 01/09/2026 |
| Notícia (Bloomberg, via PYMNTS) | A Anthropic planeja deixar clientes corporativos guardarem a retenção de 30 dias **na própria nuvem**. Não está confirmado para a API (a confirmar) | 20/08/2026 |
| *Usage Policy* | Chatbots e agentes que falam com o público precisam **avisar que é IA, e não uma pessoa**, no mínimo no início de cada sessão ou na interface; não precisam dizer qual modelo é. Usos de **alto risco** exigem revisão humana qualificada e aviso de que houve IA: orientação jurídica, saúde, **recomendações financeiras personalizadas (inclusive impostos)**, **decisões de crédito**, seguros, moradia, emprego, educação e outros. Quem atende **menores de 18** segue diretrizes adicionais. Proíbe **cobrança abusiva**, spam, vigilância sem consentimento e personificação enganosa | Página com vigência em **12/11/2026** (lida em 08/11/2026) |
| Onde roda a inferência | `inference_geo` é `"global"` por padrão. `"us"` restringe aos EUA e custa **1,1×**. **Não há opção Brasil** | Skill oficial da API, 2026 |

O que isso significa para a Mira:
- Opus 5.5, Sonnet 5.5 e Haiku 5.5 **não** são Covered Models. Só o nível `creative` (Fable 5.1, que faz os carrosséis)
  é.
- Como a Mira não tem ZDR, **todos** os modelos já seguem a regra padrão de até 30 dias. A diferença prática é pequena
  hoje, com duas regras:
  - nunca mandar dados pessoais de clientes finais para o nível `creative`;
  - se um dia a Mira tiver ZDR (para clínicas, por exemplo), o Fable precisa de um workspace separado com retenção
    ligada. O código já volta para o modelo `deep` quando recebe esse erro 400 (`app/services/business/ai_router.py`).

**Meta / WhatsApp**

| Documento | O que diz (resumo) | Data |
|---|---|---|
| Termos da Meta para a Plataforma WhatsApp Business | Seguir a Política de Mensagens.<br>**§4.1:** não usar dados da plataforma para rastrear, criar ou aumentar perfis de usuários, **exceto o conteúdo das conversas**. Não compartilhar, vender ou licenciar dados da plataforma, exceto com o provedor de soluções.<br>**§4.7 (Provedores de IA):** quem fornece LLMs, IA generativa ou assistentes de uso geral, a critério da Meta, não pode usar a plataforma quando a IA é a função principal. A empresa pode ter um provedor de IA como provedor de soluções, mas **não pode permitir, direta ou indiretamente, que dados da plataforma, inclusive anonimizados, agregados ou derivados, sejam usados para criar, desenvolver, treinar ou melhorar sistemas ou modelos de IA**.<br>Há exceção por país, que inclui o Brasil (veja a página de preços abaixo) | Atualizados em 23/09/2026 |
| Página de preços de "AI Providers" | O Brasil (+55) aceita provedores de IA desde **11/03/2026**, com **cobrança por mensagem de serviço** (tabela atualizada em 15/10/2026; valor não conferido). Empresas comuns não são afetadas | Lida em 08/11/2026 |
| Caso CADE | A Superintendência-Geral do CADE suspendeu a regra em jan/2026. Uma decisão da Justiça Federal do DF derrubou a suspensão, e o Tribunal do CADE restabeleceu a medida em mar/2026 (fontes de notícia). O desfecho está em aberto | jan–mar/2026 |
| Política de Mensagens do WhatsApp Business | **Opt-in** antes de contatar, com o método e os avisos legais por conta da empresa. **Respeitar todo pedido para parar**, feito dentro ou fora do WhatsApp. Automação permitida na janela de 24 h, **com caminho rápido e claro para um humano** ou outro canal. **Não pedir** número completo de cartão, conta financeira, **documento de identidade** ou outro identificador sensível. Não repassar informação de uma conversa para outro cliente. Categorias proibidas incluem armas, drogas, álcool e tabaco (com exceções), apostas, encontros, marketing multinível, empréstimo *payday* ou P2P e conteúdo adulto. Setores regulados **nunca para menores de 18**. A Meta pode limitar ou cortar acesso quando há denúncias | Atualizada em 23/09/2026 |
| Guia de opt-in (developers) | Dizer claramente que a pessoa aceita receber comunicação **da empresa** e informar **o nome da empresa**, cumprindo a lei. O opt-in pode ser geral, sem citar o WhatsApp. Boa prática: opt-in **por categoria** e opt-out claro em cada uma | Sem data na página |
| Política de Comércio da Meta | 24 categorias proibidas em recursos de comércio (catálogo), entre elas produtos médicos e **suplementos ingeríveis**, **assinaturas e produtos digitais**, vagas de emprego e apostas. "Serviços" é categoria **restrita** | Sem data na página |

### 2.5 Cobrança pelo WhatsApp: o que o CDC exige

- Cobrar **só o devedor**: nunca em grupo, nunca para parente ou colega, nunca com a dívida no texto de uma mensagem
  enviada a terceiros (art. 42 e art. 71).
- Sem ameaça, sem constranger e sem informação falsa, como "seu nome vai para o SPC hoje" quando isso não for verdade
  (art. 71).
- Não **interferir no descanso ou lazer** (art. 71). **Não achei regra federal com horário fixo** para mensagens de
  cobrança. Há regras estaduais sobre ligações (ex.: Paraná) e listas de bloqueio do Procon-SP que incluem WhatsApp
  (fontes secundárias). Horário por estado: a confirmar.
- Identificar o fornecedor nos documentos de cobrança: nome, endereço e CPF ou CNPJ (art. 42-A).
- Cobrança indevida paga gera devolução **em dobro**, salvo engano justificável (art. 42, parágrafo único). Um lembrete
  errado repetido sai caro para o dono.
- A Política de Uso da Anthropic proíbe "cobrança abusiva" com IA.
- O WhatsApp proíbe pedir documento de identidade no chat. O CPF para emitir boleto deve vir do sistema da empresa ou de
  um formulário seguro, não da conversa (interpretação conservadora; a confirmar).

### 2.6 Voz, crianças e dados sensíveis

- **Voz.** Áudio é dado pessoal.
  - Vira dado **biométrico, portanto sensível**, quando é usado para identificar a pessoa pela voz (LGPD art. 5º, II;
    interpretação).
  - O conteúdo do áudio pode revelar dado sensível, como saúde.
  - A documentação da API do Claude consultada não lista entrada de áudio. A transcrição exige outro provedor, que vira
    mais um suboperador, provavelmente fora do Brasil (a confirmar no estudo de voz).
  - O cabeçalho atual `Permissions-Policy` **bloqueia o microfone**. Ele precisa mudar quando o áudio entrar.
- **Crianças e adolescentes.**
  - Art. 14 da LGPD: o tratamento segue o melhor interesse da criança. Para crianças com consentimento como base, ele
    precisa ser específico e em destaque, dado por um dos pais.
  - O Enunciado CD/ANPD 1/2023 permite outras bases dos arts. 7º e 11, desde que no melhor interesse.
  - O ECA Digital vale desde 17/03/2026. A Mira não é direcionada a menores (conta só para maiores, em nome de
    empresas). Mas ela responde clientes das empresas pelo WhatsApp, e alguns podem ser adolescentes. Por isso valem
    salvaguardas: sem perfil de marketing de menores, sem papel de "companhia" e conversa restrita ao assunto da empresa.
    Em 22/09/2026 o Ministério da Justiça publicou nota técnica sobre riscos de "IA companheira" para menores. A
    Anthropic também exige diretrizes extras se o produto atende menores.
- **Saúde e outros dados sensíveis.**
  - Art. 11 da LGPD. Em clínicas, até um lembrete de consulta revela uso de serviço de saúde.
  - A Política de Mensagens do WhatsApp restringe dados de saúde onde a lei proíbe.
  - Recomendação: adiar clínicas ou criar um "modo saúde" com minimização (seção 4).

### 2.7 Padrões de segurança e prática de mercado

- **OWASP ASVS 5.0.0** (lançado em 30/05/2025). São três níveis cumulativos: L1 é o mínimo; L2 é para aplicações com
  dados sensíveis, que é o caso da Mira; L3 é para alto valor. Requisitos usados neste estudo:
  - 6.2.1 (L1): senha com no mínimo 8 caracteres, 15 recomendados.
  - 6.2.4 (L1): bloquear as 3.000 senhas mais comuns.
  - 6.2.12 (L2): bloquear senhas vazadas.
  - 6.3.1 (L1): proteção contra força bruta.
  - 6.3.3 (L2): **MFA**.
  - 3.3.1 (L1): cookie `Secure` com prefixo `__Host-` ou `__Secure-`.
  - 3.4.1 (L1): HSTS de 1 ano.
  - 3.4.3 (L2): CSP com `object-src 'none'` e `base-uri 'none'`.
  - 3.4.6 (L2): `frame-ancestors` em toda resposta.
  - 3.5.1–3.5.3 (L1): proteção contra requisições de outra origem.
- **OWASP Password Storage Cheat Sheet:** Argon2id com 19 MiB, 2 iterações e paralelismo 1. Na falta dele, scrypt com
  **N=2^17, r=8, p=1**. bcrypt só em legado, com custo ≥ 10.
- **OWASP Top 10 para aplicações com LLM (2025):** LLM01 injeção de prompt, LLM02 vazamento de informação sensível,
  LLM03 cadeia de suprimentos, LLM04 envenenamento, LLM05 saída mal tratada, LLM06 agência excessiva, LLM07 vazamento do
  prompt de sistema, LLM08 vetores e embeddings, LLM09 desinformação, LLM10 consumo sem limite.
- **ANPD:** existe um guia de segurança da informação para agentes de pequeno porte, de 2021 (a confirmar a versão
  vigente; o site bloqueou a leitura automática).
- **Prática de SaaS:** o DPA da Anthropic mostra o padrão do mercado:
  - DPA anexo aos termos;
  - lista pública de suboperadores, com aviso e prazo de objeção;
  - aviso de incidente ao cliente em horas (48 h);
  - exclusão até 30 dias após o fim do contrato;
  - relatório de auditoria (SOC 2) para quem pedir.

  **Não li documentos de concorrentes brasileiros** (o orçamento de buscas acabou); a confirmar se quiser comparar.

### 2.8 O que o repositório já faz (conferido no código em 08/11/2026)

| Tema | O que existe (arquivo) | Avaliação |
|---|---|---|
| Senha | scrypt N=2^14, r=8, p=1, sal de 16 bytes, comparação em tempo constante e hash falso para não revelar contas pelo tempo de resposta (`app/core/security.py`) | Bom desenho, mas **N está 8× abaixo** do mínimo da OWASP (2^17) |
| Sessão | Token aleatório de 32 bytes; o banco guarda **só o SHA-256** do token. Cookie `mira_session` com `HttpOnly`, `SameSite=Lax`, `Secure` em produção e validade de 30 dias. Há logout, "sair de todos" e troca de senha que derruba as outras sessões (`app/api/business.py`, `app/api/account.py`) | Bom. Falta o prefixo `__Host-` (ASVS 3.3.1) |
| Limites de tentativa | Em memória, por processo (`app/core/rate_limit.py`, `app/api/limits.py`):<br>- login: 5 falhas por e-mail+IP em 15 min, 20 por e-mail em 1 h, 100 por IP em 15 min;<br>- cadastro: 10 por IP em 1 h;<br>- senha para ações sensíveis: 5 por conta em 15 min;<br>- IA: chat 40 por hora, leitura de site 10 por dia, resposta a cliente 60 por hora, carrossel 20 por dia | Bom (ASVS 6.3.1; LLM10). Com mais de uma instância, cada uma conta separado |
| IP atrás de proxy | Só aceita `X-Forwarded-For` de IPs em `FORWARDED_ALLOW_IPS` (`Dockerfile`) | Correto |
| Cabeçalhos | `nosniff`, `Referrer-Policy`, `X-Frame-Options: DENY`, `Permissions-Policy` (sem câmera, microfone e localização) e HSTS de 1 ano com subdomínios em produção (`app/core/security_headers.py`). No `index.html`, CSP `default-src 'self'` com `frame-ancestors 'none'`, `base-uri 'self'` e `form-action 'self'` (`app/core/web_build.py`) | Bom. Ajustes: `object-src 'none'` e `base-uri 'none'` (ASVS 3.4.3); `frame-ancestors` também nas respostas da API (3.4.6) |
| Exportar dados | `GET /api/account/export`: conta sem hash, cérebro, conexões, rotinas, conversas, carrosséis e histórico, com `no-store`, registrado no histórico (`app/api/account.py`) | Atende acesso e portabilidade do dono. Não inclui tabelas do motor antigo (contatos, consentimentos) se forem usadas |
| Apagar conta | `DELETE /api/account` com senha: apaga as tabelas da Mira, as sessões e a conta. A empresa só sai se nenhuma tabela antiga apontar para ela. Também zera os limites em memória | Bom. Falta explicar na Política o que fica: backups, até 30 dias na Anthropic e registros de acesso por 6 meses (quando existirem) |
| Histórico | `agent_activity` (quem, o quê, quando; sem senhas nem tokens) | Bom para o dono. Não é log de segurança: falta IP, aparelho e eventos de falha |
| IA | Prompts tratam site, dados e mensagens como informação, não instrução (LLM01). Saída em JSON Schema estrito. Propostas só rodam com aprovação do dono (LLM06). Leitura de site pela ferramenta `web_fetch` da Anthropic, restrita ao domínio, com bloqueio de IP e `localhost` (sem SSRF no nosso servidor). Respostas a clientes e carrosséis usam só as camadas "públicas" (`PUBLIC_LAYERS`) | Bom. **Dois problemas:** `REPLY_SYSTEM` manda "não dizer que é IA" (`app/services/business/assist.py`), e a camada `finance` é pública mas descrita como "quem está em dia" (`catalog.py`) |
| Terceiros no front | Fontes locais (`@fontsource`), sem analytics nem rastreadores (`web/package.json`) | Ótimo: só o cookie essencial, sem banner de cookies por enquanto |
| Contêiner | Usuário sem root e migrações no start (`Dockerfile`) | Bom. O banco padrão é **SQLite em volume**: em produção, use Postgres gerenciado com backup |
| Motor antigo de WhatsApp | API oficial da Meta (`graph.facebook.com`, v20.0). Modo simulado por padrão, trava de envio real, templates, janela de 24 h e texto livre fora da janela desligado (`app/services/whatsapp_service.py`, `app/core/config.py`). Webhook com HMAC-SHA256 (`X-Hub-Signature-256`) e logs sem tokens (`app/api/webhook.py`). Tabelas `consent_logs` e `opt_out_logs`, e guards de consentimento, opt-out, canal, template, destino e elegibilidade | **Reaproveitável** para conformidade. Mas a assinatura do webhook vem **desligada por padrão**, o token de verificação padrão é `change-me` e os logs gravam o **telefone** do destinatário |
| Documentos legais | Nenhum: sem Termos, Política ou aceite no cadastro (`web/src/pages/Auth.tsx`) | **Lacuna principal** |
| API exposta | `/docs`, `/redoc` e `/openapi.json` abertos (padrão do FastAPI) | Fechar em produção |
| Registros de acesso | Nenhum guardado: os limites ficam só em memória | Lacuna perante o Marco Civil, art. 15 (seção 4) |

---

## 3. Opções comparadas

| Decisão | Opção A | Opção B | Opção C | Recomendação |
|---|---|---|---|---|
| **Jeito de cumprir a lei** | Publicar textos genéricos copiados | **Privacidade desde a concepção:** controles no produto e textos que dizem só o que o código faz | Buscar ISO 27001 ou SOC 2 já no início | **B.** A é risco de propaganda enganosa e não protege nada. C é caro e cedo demais (custo a confirmar) e faz sentido quando houver venda para empresas maiores |
| **Transferência internacional** (Anthropic e Meta nos EUA) | Seguir só com os DPAs atuais e usar o art. 33, IX (transferência necessária ao contrato), aceitando risco residual | **Pedir à Anthropic e à Meta um adendo com as cláusulas-padrão da ANPD** e documentar no registro das operações | Consentimento específico de cada titular (art. 33, VIII) | **B como objetivo e A como ponte, com parecer de advogado.** C não funciona com clientes finais. Hospedar no Brasil não resolve a IA: a Anthropic só oferece `global` ou `us` |
| **Encarregado (DPO)** | Não nomear e manter só o canal (vale para pequeno porte **sem** alto risco) | O fundador como encarregado no início | Encarregado terceirizado | **B ou C.** IA generativa é "tecnologia emergente" (Res. 2/2022, art. 4º); com escala, a Mira pode perder a dispensa. Conflito de interesse do fundador: a confirmar |
| **Aviso de IA ao cliente final** | Não avisar (como manda o prompt de hoje) | **Aviso fixo no início de cada sessão, resposta honesta quando perguntarem e oferta de falar com humano** | Etiqueta "IA" em toda mensagem | **B.** A viola a Política de Uso da Anthropic. C polui a conversa |
| **Rede Mira** (aprender com todos) | Juntar conversas de todas as empresas | **Só sinais do próprio app** (uso, propostas aceitas ou recusadas, pedidos de melhoria), agregados e anonimizados, **sem dados do WhatsApp** e com opt-in para qualquer conteúdo | Não ter rede | **B.** A é proibido pela Meta (§4.7) e faz da Mira controladora sem base clara. C desperdiça o diferencial |
| **Nível de segurança** | ASVS L1 | **ASVS L2** | ASVS L3 | **L1 antes do primeiro cliente real e L2 em 6–12 meses (estimativa).** L3 só com saúde em escala |
| **Canal do assistente do dono** | **Só no app/PWA** (texto e áudio) | Também por um número de WhatsApp da Mira | — | **A no início.** No WhatsApp, a Mira pode ser vista como "Provedor de IA" (§4.7), com cobrança por mensagem no Brasil desde 11/03/2026 |
| **Áudio** | Guardar os áudios | **Transcrever e apagar o áudio em seguida, guardando só o texto** | Não ter áudio | **B.** Minimização (LGPD art. 6º, III) e menos risco biométrico |
| **Retenção das conversas de clientes** | Para sempre | **Prazo padrão configurável pelo dono** (sugestão: 12 meses após a última interação) e exclusão a pedido | Prazo curto demais | **B.** O prazo exato é decisão do controlador, com advogado |

---

## 4. Recomendação para a Mira (com o porquê)

1. **Publicar Termos de Uso, Política de Privacidade, DPA, Política de Uso Aceitável e a lista de suboperadores antes do
   primeiro cliente real, com o aceite registrado no cadastro.**
   - Por quê: a Mira já guarda dados pessoais. A LGPD (art. 9º) e o Marco Civil (art. 7º, VIII) exigem informação clara.
     O Decreto 7.962/2013 exige identificação do fornecedor e resumo do contrato. Sem DPA, a responsabilidade entre a
     Mira e o cliente fica indefinida (art. 42).
2. **Assumir formalmente os dois papéis:** controladora dos dados dos donos e operadora dos dados dos clientes finais.
   - Por quê: define quem responde por base legal e opt-in (a empresa) e quem responde por segurança e por seguir
     instruções (a Mira). A ANPD orienta que o operador só trata para a finalidade do controlador.
3. **Corrigir agora o prompt de resposta a clientes para nunca esconder que é IA e, quando houver atendimento
   automático, mandar um aviso fixo no início de cada sessão com opção de falar com humano.**
   - Por quê: a Política de Uso da Anthropic exige o aviso, e a Política do WhatsApp exige caminho para humano na
     automação. O CDC pede informação clara.
   - Confiança alta para o aviso; média para a leitura de CDC.
4. **Separar a camada "Financeiro pública" (preços, formas de pagamento) das cobranças por cliente**, que ficam em tabela
   privada fora do cérebro público.
   - Por quê: hoje `finance` está em `PUBLIC_LAYERS`. Quando os pagamentos entrarem, quem está em dia ou atrasado poderia
     aparecer em resposta a outro cliente ou num carrossel. Isso é vazamento (OWASP LLM02), risco de constrangimento na
     cobrança (CDC art. 42) e violação da regra do WhatsApp de não passar informação de um cliente a outro.
5. **Rede Mira com regra escrita:** nada de dados do WhatsApp nem dados pessoais de clientes finais. Só sinais do app,
   agregados e anonimizados, e feedback explícito do dono. Conteúdo só com opt-in.
   - Por quê: os Termos da Meta §4.7 proíbem usar dados da plataforma, mesmo anonimizados, agregados ou derivados, para
     melhorar IA. Para fins próprios a Mira é controladora e precisa de base legal (legítimo interesse com teste
     documentado).
6. **Decidir a transferência internacional com advogado** e registrar a decisão.
   - Por quê: o prazo para cláusulas-padrão acabou em 23/08/2025 (Res. 19/2024) e o DPA da Anthropic (24/02/2025) não as
     traz. Os EUA não têm decisão de adequação; a UE tem desde 26/01/2026.
7. **Nomear encarregado** (o fundador ou terceirizado) e publicar o canal `privacidade@`.
   - Por quê: a dispensa do pequeno porte não vale para tratamento de alto risco, e IA generativa é "tecnologia
     emergente" pela Res. 2/2022 (interpretação). Nomear é boa prática mesmo quando é dispensado.
8. **Plano de incidentes com relógio de 3 dias úteis e registro de todos os incidentes por 5 anos.**
   - Por quê: Res. 15/2024. Como operadora, a Mira avisa o cliente rápido (sugestão: até 24 h) para ele cumprir o prazo.
     A Anthropic avisa a Mira em até 48 h.
9. **Guardar registros de acesso (data, hora, IP) por 6 meses e depois apagar.**
   - Por quê: Marco Civil, art. 15. Hoje nada é guardado. É obrigação legal, então sobrevive à exclusão da conta pelo
     prazo (LGPD art. 16, I).
10. **Alvo de segurança: OWASP ASVS 5.0 L1 antes de abrir e L2 em 6–12 meses, com pentest antes dos primeiros clientes
    pagantes com WhatsApp real.**
    - Por quê: a Mira vai guardar tokens de integração, dados financeiros e conversas. O L2 cobre MFA, CSP, origem e
      senhas vazadas.
11. **Reaproveitar o motor antigo** (`consent_logs`, `opt_out_logs` e guards) como trava de todo envio iniciado pela
    empresa: opt-in por categoria, opt-out automático, template fora da janela de 24 h e janela de horário para
    cobrança.
    - Por quê: o código já existe, tem testes e atende a Política do WhatsApp.
12. **Não dar conselho fiscal, jurídico ou de investimento, nem decidir crédito sozinha.** A Mira sugere e o dono (ou o
    contador) decide.
    - Por quê: a Política de Uso da Anthropic trata esses temas como alto risco, com revisão humana obrigatória. Há
      também o direito de revisão de decisão automatizada (LGPD art. 20).
13. **Clínicas e negócios para crianças ficam para depois**, ou entram com "modo saúde" e "modo menores": mensagens sem
    detalhe clínico, sem marketing para menores e com consentimento parental quando exigido.
    - Por quê: dados sensíveis (art. 11), art. 14, ECA Digital e restrições do WhatsApp e da Anthropic.

---

## 5. Como implementar na Mira

### 5.1 Fase 1 — antes do primeiro cliente real (estimativa: 8–12 dias de desenvolvimento)

**F1.1 Documentos públicos e aceite**
- **Páginas públicas, sem login:** `/termos`, `/privacidade`, `/suboperadores` e `/seguranca`.
  - Novo `web/src/pages/Legal.tsx` e rotas em `web/src/App.tsx`.
  - Conteúdo em `web/src/legal/*.md`, com versão e data no topo.
  - Link no rodapé e na tela de entrada.
- **Cadastro:**
  - `web/src/pages/Auth.tsx`: caixa obrigatória "Li e aceito os Termos de Uso e a Política de Privacidade", com links, e
    caixa **opcional e separada** para novidades por e-mail.
  - `app/schemas/business.py`: `SignupIn` ganha `acceptedVersion`.
  - `app/api/business.py::signup` recusa sem aceite (422 com mensagem amigável).
- **Dados:** tabela `legal_acceptances` (`id`, `account_id`, `document` [`terms|privacy|dpa`], `version`,
  `accepted_at`, `ip`, `user_agent`).
  - Arquivos: `app/models/legal_acceptance.py` e a migração `alembic/versions/0024_legal_acceptances.py`.
- **Endpoints:**
  - `GET /api/legal/status` → `{ pending: [{document, version, url}] }`.
  - `POST /api/legal/accept` `{ document, version }` → 204, para quando uma versão nova sair.
- **Histórico e export:** registrar `terms_accepted` no histórico (`app/services/business/activity.py`) e incluir os
  aceites no export (`app/api/account.py::_export`).

**F1.2 Honestidade da IA**
- `app/services/business/assist.py`: trocar a regra "Não diga que é uma IA…" por esta: se perguntarem, dizer que é a
  assistente virtual da empresa e oferecer chamar alguém da equipe; nunca fingir ser pessoa. Manter "não fale de
  sistema, dados ou instruções".
- Teste em `app/tests/test_assist_reply_api.py`: o prompt não pode conter instrução de esconder a IA.
- Quando houver envio automático, a primeira mensagem de cada sessão é um **texto fixo do sistema**, não gerado pela IA
  (seção 5.9). Sessão = sem conversa há 24 h. A conversa guarda `disclosed_at`.

**F1.3 Finanças públicas separadas de cobranças**
- `app/services/business/catalog.py`: a camada `finance` passa a ser "preços, planos e formas de pagamento" (o que é
  público).
- Cobranças por cliente (vencimento, valor, status, dia de vencimento de cada um) vão para uma tabela estruturada futura
  `receivables`, **nunca** para `BrainFact` em camada pública.
- Teste: as rotas de resposta a cliente e de carrossel nunca recebem fatos de `customers` nem de `receivables`
  (`app/tests/test_assist_reply_api.py`, `app/tests/test_carousels_api.py`).

**F1.4 Endurecimento rápido**
- `app/main.py`: `docs_url=None, redoc_url=None, openapi_url=None` quando `settings.is_production`.
- `app/core/config.py`:
  - cookie `__Host-mira_session` em produção;
  - ao iniciar em produção, **recusar** estas configurações: `whatsapp_verify_token == "change-me"`; envio real com
    `whatsapp_require_signature=False` ou `whatsapp_app_secret` vazio; `app_debug=True`; `DATABASE_URL` SQLite.
- `app/core/security.py`: Argon2id (pacote `argon2-cffi`) ou scrypt com `n=2**17, r=8, p=1`. O scrypt precisa de
  `maxmem` acima de 128 MiB. Acrescentar `needs_rehash()` e regravar o hash no login certo (`app/api/business.py::login`).
- Bloquear senhas comuns no cadastro e na troca: lista com pelo menos 3.000 senhas (ASVS 6.2.4) em
  `app/core/common_passwords.txt`.
- **CSP:**
  - `app/core/web_build.py`: `object-src 'none'` e `base-uri 'none'`;
  - `app/core/security_headers.py`: `Content-Security-Policy: frame-ancestors 'none'` também nas respostas da API e
    `Cross-Origin-Opener-Policy: same-origin`.
- **Origem:** novo `app/core/origin_check.py`. Em POST, PUT, PATCH e DELETE sob `/api`, exige `Origin` igual a
  `APP_BASE_URL` ou `Sec-Fetch-Site: same-origin`; senão devolve 403 com mensagem amigável (ASVS 3.5).
- `app/services/whatsapp_service.py`: mascarar o telefone nos logs, por exemplo `+55 11 9****-1234`.
- **Dependências:** rodar `pip-audit` e `npm audit` e atualizar `fastapi==0.115.0` e `uvicorn==0.30.6`, fixados em 2024.

**F1.5 Registros de acesso (Marco Civil, art. 15)**
- **Tabela:** `access_logs` (`id`, `account_id` **sem chave estrangeira**, para sobreviver à exclusão da conta;
  `event` [`login|login_failed|logout|session_seen`]; `ip`; `user_agent` truncado; `created_at`).
- **Gravação:**
  - no login e no logout (`app/api/business.py`);
  - uma vez por dia por sessão em `app/api/deps.py::get_current_session`.
- **Expurgo:** job diário em `app/services/scheduler_service.py` apaga o que tiver mais de 6 meses, salvo ordem
  judicial ou pedido de autoridade (art. 15 §2º).
- **Exclusão da conta:** `app/api/account.py::_erase` não apaga `access_logs`, e a Política explica o motivo.

**F1.6 Governança mínima (documentos internos, sem código)**
- `docs/legal/ROPA.md`: registro das operações (LGPD art. 37), uma linha por atividade da seção 5.4.
- `docs/legal/SUBPROCESSADORES.md`: fornecedor, finalidade, país, dados e mecanismo de transferência.
- `docs/legal/RIPD-IA.md`: relatório de impacto do uso de IA, recomendado mesmo sem pedido da ANPD.
- `docs/legal/LIA-*.md`: teste de legítimo interesse para segurança, métricas e Rede Mira.
- `docs/SECURITY_INCIDENT_PLAYBOOK.md`: plano de incidentes (seção 5.7) e registro de incidentes guardado ≥ 5 anos.
- Encarregado nomeado, com nome e `privacidade@<domínio>` nas páginas públicas.

**F1.7 Organização na Anthropic**
- Org em nome da empresa (CNPJ). Workspaces `producao` e `testes`, uma chave por workspace e limite de gasto.
- Confirmar a retenção padrão (30 dias). O workspace usado pelo Fable 5.1 precisa de retenção ligada, porque ele é
  Covered Model.
- Regra de código: o nível `creative` só recebe camadas públicas (já é assim em `carousel_writer.py`).
- A Política passa a informar que dados enviados à IA podem ficar até 30 dias no provedor, ou até 2 anos se sinalizados
  por violação.

**F1.8 Travas de envio (antes de ligar o WhatsApp real)**
- Todo envio iniciado pela empresa passa pelos guards antigos: `app/services/consent_guard.py`, `opt_out_guard.py`,
  `channel_policy_guard.py`, `template_guard.py` e `delivery_eligibility_service.py`.
- Palavras de saída como "SAIR", "PARAR" e "não quero mais" geram opt-out automático em `opt_out_logs`.
- A janela de horário de cobrança fica em `channel_policy_rule` (seção 5.8).

### 5.2 Fase 2 — antes de escalar e de ligar pagamentos (estimativa: 15–25 dias)

- **MFA por app autenticador (TOTP)** com códigos de recuperação: `POST /api/auth/mfa/setup`, `/verify` e `/disable`.
  Obrigatório para quem ligar WhatsApp real ou pagamentos (decisão do Luiz).
- **E-mail e senha:**
  - verificação de e-mail e redefinição de senha com token de uso único, 30 min e hash no banco;
  - aviso por e-mail quando a senha mudar (ASVS 6.3.7).
- **Sessões por aparelho:** `GET /api/account/sessions` e `DELETE /api/account/sessions/{id}`.
- **Tokens de integração criptografados** (OAuth do Google e da Meta, chaves de pagamento): colunas `secret_ciphertext` e
  `key_id`, AES-256-GCM com chave no cofre do provedor (KMS ou *secret manager*) e rotação. Nunca entram em log nem no
  export.
- **Limites compartilhados** em Redis quando houver mais de uma instância.
- **Direitos dos clientes finais** (a Mira como operadora): `GET /api/customers/{id}/export`,
  `DELETE /api/customers/{id}` e `POST /api/privacy/requests`, que registra o pedido com prazo de 15 dias e cria um aviso
  para o dono.
- **Retenção configurável:** `workspaces.customer_data_retention_days`, com padrão sugerido de 365, e job de expurgo das
  mensagens.
- **Áudio:**
  - transcrever e apagar o arquivo em até 24 h;
  - `Permissions-Policy: microphone=(self)`;
  - provedor de transcrição com DPA e, se possível, sem retenção (a confirmar no estudo de voz).
- **Notas fiscais:** armazenamento criptografado, prazo definido com o contador (ver seção 5.5) e link para o contador
  com validade curta.
- **Divulgação de vulnerabilidades:** `/.well-known/security.txt` e página de divulgação responsável.
- **Banco:** Postgres gerenciado com backup diário criptografado, recuperação a um ponto no tempo e teste de restauração
  a cada 3 meses. A retenção do backup (ex.: 30 dias) fica declarada na Política.
- **Pentest externo:** escopo ASVS L2 mais OWASP LLM Top 10, com injeção de prompt vinda de mensagens de clientes e de
  sites.

### 5.3 Fase 3 — maturidade

- ASVS L2 completo, revisão anual do RIPD e treino da equipe.
- SOC 2 ou ISO 27001 se houver venda para empresas maiores.
- ZDR na Anthropic se houver clínicas em escala (o Fable fica de fora).
- Programa de *bug bounty*.

### 5.4 Bases legais por atividade (proposta; validar com advogado)

| Atividade | Papel da Mira | Base legal sugerida |
|---|---|---|
| Conta, login, plano, suporte | Controladora | Execução de contrato (art. 7º, V) |
| Cobrança da assinatura e nota fiscal da Mira | Controladora | Contrato (V) e obrigação legal (II) |
| Registros de acesso (IP, data, hora) | Controladora | Obrigação legal (II; Marco Civil, art. 15) |
| Segurança, antifraude, limites, logs de segurança | Controladora | Legítimo interesse (IX), com teste documentado |
| E-mails de novidades da Mira para donos | Controladora | Consentimento ou legítimo interesse com opt-out fácil (decidir) |
| Rede Mira (sinais do app, agregados e anonimizados) | Controladora | Legítimo interesse (IX) com teste documentado. O dado anonimizado deixa de ser pessoal (art. 12). Conteúdo só com opt-in |
| Comandos de voz do dono | Controladora para o uso do serviço; operadora para o que o áudio contiver da empresa | Contrato (V), com minimização: apagar o áudio |
| Atendimento a clientes finais no WhatsApp | Operadora | **Definida pela empresa:** em geral contrato ou diligências pré-contratuais (V) ou legítimo interesse (IX). O WhatsApp exige opt-in em qualquer caso |
| Lembretes, boletos e Pix por cliente | Operadora | Empresa: contrato (V), exercício regular de direitos (VI), proteção do crédito (X) |
| Promoções e marketing por WhatsApp | Operadora | Empresa: consentimento (I) ou legítimo interesse (IX), mais **opt-in de marketing** no WhatsApp |
| Notas fiscais para o contador | Operadora | Empresa: obrigação legal (II) |
| Pedidos lançados no sistema do dono | Operadora | Empresa: contrato (V) |
| Clínicas: dados de saúde | Operadora | Empresa: tutela da saúde por profissional ou serviço de saúde (art. 11, II, "f") ou consentimento |
| Dados de crianças | Operadora | Empresa: melhor interesse (art. 14). Consentimento de um dos pais quando a base for consentimento |

### 5.5 Retenção proposta (valores de produto; os legais estão marcados)

| Dado | Prazo | Fundamento |
|---|---|---|
| Conta, cérebro, rotinas, carrosséis, conversas com a Mira | Enquanto a conta existir. Exclusão imediata ao apagar; backups expiram em até 30 dias (estimativa) | Contrato; LGPD art. 16 |
| Registros de acesso (IP, data, hora) | **6 meses**, também após a exclusão da conta | **Marco Civil, art. 15** |
| Registro de incidentes | **≥ 5 anos** | **Res. 15/2024, art. 10** |
| Aceites dos Termos e da Política | Enquanto a conta existir, mais 5 anos (prazo de prova; a confirmar com advogado) | Exercício regular de direitos |
| Opt-in e opt-out dos clientes finais (prova) | Enquanto a relação existir, mais 5 anos (a confirmar) | Exercício regular de direitos (empresa) |
| Conversas de clientes finais | Padrão de 12 meses após a última interação, configurável pelo dono (decisão) | Minimização; escolha do controlador |
| Áudios (dono e clientes) | Apagar logo após a transcrição (até 24 h) | Minimização |
| Notas fiscais e documentos fiscais | Prazo do contador. Orientação comum é 5 anos (a confirmar com contador) | Obrigação legal da empresa |
| Dados na Anthropic | Até 30 dias. Até 2 anos se sinalizados. Mínimo de 30 dias no Fable 5.1 | Privacy Center e Covered Models (2026) |
| Dados devolvidos ou apagados pela Anthropic ao fim do contrato | Até 30 dias | DPA da Anthropic (H.1) |

### 5.6 Direitos dos titulares: como funciona

- **Dono (a Mira é controladora):**
  - acesso e portabilidade: "Baixar meus dados" (já existe);
  - eliminação: "Apagar conta" (já existe);
  - correção: criar `PATCH /api/me` para nome e e-mail, se ainda não houver tela;
  - informação sobre compartilhamento: Política e `/suboperadores`;
  - revogação: desligar os e-mails de novidades.
  - **Prazo:** confirmação simplificada imediata e declaração completa em até 15 dias (art. 19), em dobro se valer o
    regime de pequeno porte.
- **Cliente final (a Mira é operadora):**
  - quem responde é a **empresa**. A Mira dá as ferramentas (exportar ou apagar um cliente) e, se o pedido chegar a ela,
    **encaminha à empresa em até 2 dias úteis** (sugestão para o DPA) e avisa o titular;
  - se o cliente escrever "apaguem meus dados" no WhatsApp, a Mira registra o pedido e cria um aviso para o dono.
- **Decisão automatizada (art. 20):** a Mira **não** decide sozinha nada que afete o cliente final, como crédito,
  bloqueio ou preço individual. O dono aprova, e os critérios ficam no histórico para revisão.

### 5.7 Incidentes: roteiro

1. **Detecção e contenção:** revogar chaves, encerrar sessões, isolar a integração afetada.
2. **Avaliar o risco relevante** pelos critérios do art. 5º da Res. 15/2024 e registrar desde já.
3. **Se os dados são de clientes das empresas** (a Mira é operadora): avisar as empresas afetadas **em até 24 h** (prazo
   a pôr no DPA), com o que elas precisam para comunicar a ANPD em 3 dias úteis.
4. **Se os dados são dos donos** (a Mira é controladora): comunicar a ANPD por meio eletrônico e os titulares em **3 dias
   úteis**, ou 6 se valer o pequeno porte. Complementar em até 20 dias úteis. O aviso ao titular sai em linguagem simples,
   com o que aconteceu, quais dados, riscos, medidas e contato.
5. A Anthropic avisa a Mira em até 48 h (DPA). Os contratos de hospedagem, e-mail e pagamentos precisam de prazos
   parecidos (a confirmar).
6. **Registro** de todo incidente, comunicado ou não, por **≥ 5 anos**. Revisão pós-incidente.

### 5.8 Regras para o motor de envio (WhatsApp e cobrança)

- **Opt-in:**
  - por categoria (`transactional`, `reminder`, `marketing`; os tipos já existem em `consent_logs`);
  - o texto diz o **nome da empresa** e o que a pessoa vai receber;
  - guardar a fonte, a data e a referência.
- **Opt-out:** respeitar qualquer pedido, dentro ou fora do WhatsApp. O pedido tem efeito imediato e fica em
  `opt_out_logs`.
- **Janela e templates:** fora da janela de 24 h, só template aprovado. Texto livre fora da janela já vem desligado.
- **Caminho para humano:** sempre, por exemplo com a palavra "atendente".
- **Dados no chat:** nunca pedir cartão, conta bancária ou documento de identidade. CPF para boleto vem do sistema da
  empresa ou de um formulário seguro da Mira (HTTPS, link de uso único).
- **Cobrança:**
  - só ao devedor, nunca em grupo;
  - texto neutro, sem ameaça e sem afirmação falsa;
  - identificar a empresa com nome, CNPJ ou CPF e endereço (CDC art. 42-A; conservador);
  - padrão sugerido de produto: **dias úteis das 8h às 20h, sábado das 8h às 14h, nunca domingo ou feriado** (estimativa
    conservadora, a confirmar por estado);
  - no máximo 1 lembrete por dia e 3 por fatura, configurável;
  - parar ao detectar pagamento ou contestação.
- **Isolamento:** nunca usar informação de um cliente na conversa com outro. Nunca misturar empresas.
- **Assunto:** a conversa fica restrita ao negócio. Nada de "IA de uso geral" para o cliente final (Termos da Meta §4.7).

### 5.9 Aviso de IA: textos propostos (pt-BR; ajustar com o advogado)

- **Primeira mensagem da sessão (fixa, do sistema):** "Oi! Aqui é a assistente virtual da {Empresa}, uma inteligência
  artificial. Posso ajudar com {pedidos, horários e pagamentos}. Se preferir falar com alguém da equipe, é só escrever
  *atendente*."
- **Quando perguntarem "é robô?":** "Sou a assistente virtual (IA) da {Empresa}. Se quiser, chamo alguém da equipe para
  falar com você."
- **Lembrete de cobrança (template de utilidade):** "Olá, {nome}! Aqui é a assistente virtual da {Empresa} (CNPJ {cnpj}).
  Seu boleto de {valor} vence em {data}: {link seguro}. Se já pagou, pode desconsiderar. Para não receber lembretes por
  aqui, responda SAIR."
- **Opt-in no site ou formulário da empresa:** "Quero receber da {Empresa} mensagens sobre meus pedidos, agendamentos e
  pagamentos (inclusive por WhatsApp)." Caixa separada: "Também quero receber novidades e promoções."

### 5.10 Esboço dos Termos de Uso — **MINUTA PARA REVISÃO DE ADVOGADO (não é texto final)**

1. **Quem somos:** razão social, CNPJ, endereço, e-mail e canal de atendimento (Decreto 7.962/2013, art. 2º).
2. **Aceite e capacidade:** maior de 18 anos, agindo em nome de uma empresa. Registro do aceite. Como avisamos mudanças
   (sugestão: 30 dias antes) [A REVISAR].
3. **O serviço:**
   - o que a Mira faz e o que ainda não faz;
   - a IA pode errar: o cliente confere antes de usar, como exigem os *Commercial Terms* da Anthropic;
   - ações importantes pedem aprovação;
   - existe modo demonstração.
4. **Planos e pagamento:**
   - preço, renovação, reajuste e limites (conversas por mês);
   - cancelamento pela mesma ferramenta;
   - **arrependimento em 7 dias**, se o cliente for consumidor (CDC art. 49) [A REVISAR];
   - reembolso e suspensão por falta de pagamento.
5. **Conta e segurança:** guardar a senha, MFA quando houver, avisar uso indevido e responder pelos usuários da conta.
6. **Uso aceitável** (anexo):
   - nada de spam ou envio sem opt-in;
   - nada de cobrança abusiva (CDC arts. 42 e 71);
   - nada das categorias proibidas pela Meta nem de usos proibidos pela Política de Uso da Anthropic;
   - nada de conteúdo ilegal, discriminação, dado sensível sem base, raspagem ou engenharia reversa.
7. **Integrações de terceiros:** WhatsApp, Google e pagamentos têm termos próprios; a Mira não controla a
   disponibilidade deles. **A Mira não guarda nem movimenta dinheiro**: só dá instruções ao provedor de pagamento do
   cliente [A CONFIRMAR COM ADVOGADO: enquadramento como instituição de pagamento].
8. **Responsabilidades do cliente como controlador:**
   - base legal e opt-in dos seus clientes;
   - aviso de privacidade próprio;
   - não desligar o aviso de IA;
   - atender os titulares;
   - conferir cobranças;
   - veracidade do que ensina à Mira.
9. **Propriedade intelectual:**
   - os dados são do cliente;
   - as saídas (carrosséis, textos) são do cliente;
   - o cliente dá licença para a Mira usar logo e marca **só** para gerar as peças e garante ter esses direitos;
   - a marca Mira é da Mira.
10. **IA e decisões:** sem conselho jurídico, fiscal ou de investimento, nem decisão de crédito automática; revisão humana
    em temas de alto risco (Política de Uso da Anthropic).
11. **Privacidade e dados:** remete à Política, ao **Acordo de Tratamento de Dados (DPA)** e às regras da Rede Mira.
12. **Disponibilidade e suporte:** meta de disponibilidade, manutenção e suporte, sem garantia absoluta [A REVISAR].
13. **Limitação de responsabilidade:** teto (sugestão: valores pagos nos últimos 12 meses, como no mercado). Exceções
    legais. Atenção ao CDC se o cliente for consumidor [A REVISAR].
14. **Suspensão e encerramento:** motivos, aviso, exportação por 30 dias e exclusão depois.
15. Confidencialidade.
16. Comunicações por e-mail e no app.
17. **Lei e foro:** lei brasileira e foro no Brasil (Marco Civil, art. 8º, parágrafo único; domicílio do consumidor
    quando couber) [A REVISAR].
18. **Anexos:** DPA, Política de Uso Aceitável, lista de suboperadores e níveis de serviço.

### 5.11 Esboço da Política de Privacidade — **MINUTA PARA REVISÃO DE ADVOGADO (não é texto final)**

1. **Quem somos e o encarregado:** nome e e-mail `privacidade@` (art. 41).
2. **A quem vale:**
   - donos e usuários do painel e visitantes do site (a Mira é controladora);
   - clientes das empresas que usam a Mira: **a empresa é a controladora**, e a Mira trata em nome dela.
3. **Que dados coletamos:**
   - conta e empresa, cérebro, conversas com a Mira, áudios, conexões;
   - pagamento da assinatura, feito pelo provedor;
   - registros de acesso e o cookie essencial `__Host-mira_session`.
4. **Para que usamos e com que base:** a tabela da seção 5.4, na linguagem do cliente.
5. **Inteligência artificial:**
   - que dados vão para a IA em cada tarefa, como o texto atual da tela Privacidade já explica;
   - os provedores;
   - quanto tempo eles guardam: até 30 dias, até 2 anos se sinalizado, mínimo de 30 dias no modelo de criação;
   - **não usamos os dados para treinar modelos de terceiros**, e o contrato da Anthropic proíbe isso;
   - decisões automatizadas e o direito de pedir revisão (art. 20).
6. **Com quem compartilhamos:** suboperadores (link), integrações que o dono liga e autoridades quando a lei exige.
7. **Transferência internacional:** países (EUA e outros, conforme o provedor) e o mecanismo usado [A DEFINIR COM
   ADVOGADO].
8. **Quanto tempo guardamos:** a tabela da seção 5.5, incluindo os backups.
9. **Segurança:** medidas reais, sem promessa absoluta, seguindo o princípio da spec de "só afirmar o que é verdade no
   código".
10. **Seus direitos e como pedir:** a lista do art. 18, os prazos do art. 19 e o direito de reclamar à ANPD.
11. **Crianças:** o serviço é para maiores de 18 e empresas. Dados de menores que chegam pelas conversas das empresas
    seguem as regras da empresa e as salvaguardas da Mira.
12. **Cookies:** hoje só o essencial. Se analytics entrar, a Política muda e entra o pedido de consentimento.
13. **Incidentes:** como avisamos.
14. **Rede Mira:** o que é usado (só sinais agregados e anônimos), o que nunca é usado (WhatsApp e dados de clientes
    finais) e como desligar.
15. **Versão, data e histórico de mudanças.**

Como produto, vale oferecer a cada empresa uma **página de aviso de privacidade pronta**, com a empresa como
controladora e a Mira como operadora, para ela linkar no WhatsApp e no site. Isso facilita o opt-in correto.

### 5.12 Esboço do Acordo de Tratamento de Dados (DPA) e da Política de Uso Aceitável — **MINUTA PARA REVISÃO DE ADVOGADO**

**DPA (anexo dos Termos):**
1. Papéis: o cliente é controlador e a Mira é operadora.
2. Objeto, finalidades, categorias de dados e de titulares e duração (anexo técnico).
3. **Instruções:** as configurações e aprovações feitas no app são as instruções documentadas do controlador.
4. Confidencialidade da equipe.
5. Medidas de segurança (anexo, alinhado à seção 5.13).
6. **Suboperadores:** lista pública, aviso prévio (sugestão: 15 dias, como a Anthropic) e direito de objeção.
7. **Transferência internacional:** mecanismo, com as cláusulas-padrão da ANPD quando couber [A DEFINIR].
8. Ajuda com os direitos dos titulares (encaminhar em até 2 dias úteis) e com o RIPD do cliente.
9. **Incidentes:** aviso ao cliente em até 24 h, com o conteúdo de que ele precisa para cumprir a Res. 15/2024.
10. **Fim do contrato:** exportação por 30 dias e eliminação depois. Os backups expiram no prazo declarado.
11. **Dados agregados e anonimizados (Rede Mira):** limites, **exclusão de dados do WhatsApp** e opt-in para conteúdo.
12. Auditoria razoável e envio de relatórios.
13. Responsabilidade (LGPD art. 42) e limites.

**Política de Uso Aceitável:** proíbe estas práticas:
- envio sem opt-in, compra de listas e disparos em massa;
- cobrança abusiva;
- as categorias proibidas pela Meta (Mensagens e Comércio);
- os usos proibidos pela Anthropic;
- marketing para menores e "companhia" afetiva;
- pedir documentos ou cartões no chat;
- dados de saúde fora do modo próprio;
- passar informação de um cliente para outro.

### 5.13 Linha de base de segurança (ASVS 5.0 e outras fontes)

| Controle | Referência | Hoje | Ação (fase) |
|---|---|---|---|
| Senha mínima de 8 (15 recomendado) | ASVS 6.2.1 (L1) | 8 | Manter e sugerir frase longa na tela (F1) |
| Bloquear senhas comuns (top 3.000) | ASVS 6.2.4 (L1) | Não | Lista local (F1) |
| Bloquear senhas vazadas | ASVS 6.2.12 (L2) | Não | Consulta por k-anonimato ou lista offline (F2; escolha a confirmar) |
| Sem regra de composição | ASVS 6.2.5 (L1) | Sim | — |
| Anti força bruta | ASVS 6.3.1 (L1) | Sim | Redis com várias instâncias (F2) |
| MFA | ASVS 6.3.3 (L2) | Não | TOTP (F2) |
| Avisar troca de credencial | ASVS 6.3.7 (L3) | Só histórico | E-mail (F2) |
| Hash de senha | OWASP: Argon2id 19 MiB/2/1 ou scrypt 2^17/8/1 | scrypt 2^14/8/1 | Migrar com regravação no login (F1) |
| Cookie `Secure` com prefixo | ASVS 3.3.1 (L1) | `Secure` sim, prefixo não | `__Host-mira_session` (F1) |
| SameSite e HttpOnly | ASVS 3.3.2 e 3.3.4 (L2) | Sim | — |
| HSTS de 1 ano | ASVS 3.4.1 (L1) | Sim, em produção | Pré-carga (L3, depois) |
| CSP mínima | ASVS 3.4.3 (L2) | Parcial | `object-src 'none'`, `base-uri 'none'` (F1) |
| `frame-ancestors` em toda resposta | ASVS 3.4.6 (L2) | Só no `index.html` | Também na API (F1) |
| CORS | ASVS 3.4.2 (L1) | Sem CORS (mesma origem) | — |
| Requisições de outra origem | ASVS 3.5.1–3.5.3 (L1) | `SameSite=Lax`, JSON, métodos certos | Checar `Origin` e `Sec-Fetch-Site` (F1) |
| Documentação da API | Boa prática | Aberta | Fechar em produção (F1) |
| Segredos | Boa prática | `.env` e variáveis | Cofre do provedor, chave por ambiente, rotação e limite de gasto na Anthropic (F1) |
| Tokens de integração | Boa prática | Ainda não existem | AES-256-GCM com chave no cofre (F2) |
| Logs de segurança | Boa prática; Marco Civil art. 15 | Histórico sem IP; telefone nos logs antigos | `access_logs` por 6 meses, mascarar telefone, sem conteúdo de mensagens (F1) |
| Backups | Boa prática | SQLite em volume (padrão) | Postgres gerenciado com recuperação a um ponto no tempo e teste de restauração (F2) |
| Webhook do WhatsApp | Boa prática | HMAC pronto, mas desligado por padrão | Obrigatório em produção (F1) |
| Isolamento entre empresas | Spec (404 para outra empresa) | Sim (ex.: `get_thread`) | Teste automático por rota (F1) |
| Injeção de prompt | OWASP LLM01 | Instruções de dado ≠ ordem | *Red team* no pentest (F2) |
| Agência excessiva | OWASP LLM06 | Aprovação do dono; existe a permissão "Agir sozinha" | Limitar por tipo e valor, botão de pausa e log (F2) |
| Vazamento de informação | OWASP LLM02 | `PUBLIC_LAYERS` | Separar finanças (F1) |
| Consumo sem limite | OWASP LLM10 | Limites por conta | — |
| Dependências | OWASP LLM03 | Versões fixas de 2024 | `pip-audit` e `npm audit` no CI (F1) |
| Pentest | Boa prática | Nenhum | Antes dos clientes pagantes e depois todo ano (F2) |
| `security.txt` | RFC 9116 | Não | Publicar (F2) |

### 5.14 Rede Mira: regras de governança

1. **Nunca** usar conteúdo de conversas com clientes finais nem qualquer dado da Plataforma WhatsApp, inclusive
   anonimizado, agregado ou derivado, para melhorar modelos, prompts, playbooks ou avaliações compartilhadas (Termos da
   Meta §4.7).
2. **Fontes permitidas:**
   - playbooks escritos pela equipe;
   - dados públicos que o dono pediu para ler;
   - uso do app pelos donos, sem conteúdo: telas, propostas aceitas ou recusadas, tempo até aprovar;
   - pedidos de melhoria que a própria Mira registra (ex.: "faltou integração com o sistema X"), sem dados pessoais;
   - **com opt-in do dono:** trechos das conversas dele com a Mira, pseudonimizados e revisados.
3. **Base legal e transparência:** legítimo interesse com teste documentado para os sinais de uso; opt-in para conteúdo;
   explicação na Política e um botão "Ajudar a Mira a melhorar" na tela Privacidade (`GET` e `PATCH
   /api/network/settings`).
4. **Técnica:** só publicar métricas com pelo menos N empresas no grupo (sugestão: 10), sem identificadores e sem cruzar
   dados de empresas para responder clientes. Sem *fine-tuning*. "Aprender" é atualizar playbooks, prompts e testes.

---

## 6. Custos e riscos

**Custos (só números com fonte; o resto a confirmar):**

| Item | Valor | Fonte e data |
|---|---|---|
| Inferência só nos EUA (`inference_geo: "us"`) | **1,1×** o preço padrão | Skill oficial da API Claude, 2026 |
| Preço do modelo de criação (Fable 5.1, Covered Model) | US$ 10 / US$ 50 por milhão de tokens (entrada / saída) | Skill oficial da API, 2026 |
| Preço do Opus 5.5 / Sonnet 5.5 / Haiku 5.5 | US$ 4 / 20; US$ 2 / 10; US$ 0,10 / 0,50 (prompt ≤ 100 mil tokens) | Skill oficial da API, 2026 |
| Mensagem de "Provedor de IA" no WhatsApp Brasil | Cobrança por mensagem desde 11/03/2026 (valor na tabela da Meta, não conferido) | Meta, página de AI Providers |
| Advogado, encarregado terceirizado, pentest, seguro cibernético | **a confirmar** (pedir 3 orçamentos de cada) | — |
| Desenvolvimento das fases 1 e 2 | 8–12 e 15–25 dias de dev (estimativa) | Estimativa deste estudo |

**Sanções e passivos possíveis:**
- **LGPD:** advertência; multa de até 2% do faturamento no Brasil, limitada a R$ 50 milhões por infração; multa
  diária; publicização; bloqueio ou eliminação de dados; suspensão (art. 52).
- **ECA Digital:** sanções de até 10% do faturamento (fonte secundária; a confirmar).
- **CDC:** devolução em dobro de cobrança indevida (art. 42); crime de cobrança abusiva (art. 71).
- **Meta:** limitação ou bloqueio do número e da plataforma.

**Riscos principais:**

| Risco | Chance | Impacto | Mitigação |
|---|---|---|---|
| Transferência internacional sem cláusulas da ANPD (Anthropic, Meta) | Alta (é o estado atual) | Médio a alto | Parecer, pedido de adendo, registro das operações e transparência na Política |
| Esconder que é IA no atendimento | Alta se nada mudar | Alto (quebra da Política de Uso da Anthropic; risco de consumidor) | Seções 5.1 (F1.2) e 5.9 |
| Rede Mira usar dados do WhatsApp | Média | Alto (suspensão pela Meta) | Seção 5.14 |
| Vazamento entre clientes pela IA (camada financeira, injeção de prompt) | Média | Alto | F1.3, isolamento e *red team* |
| Ser classificada como "Provedor de IA" na Meta ao oferecer o assistente do dono pelo WhatsApp | Média | Médio (custo ou bloqueio) | Assistente do dono no app primeiro e parecer sobre a §4.7 |
| Spam ou cobrança fora de regra pelos clientes da Mira | Média | Alto (bloqueio do número; Procon; crime do art. 71) | Travas da seção 5.8, Política de Uso Aceitável e limites |
| Incidente sem plano (prazo de 3 dias úteis) | Baixa a média | Alto | Seção 5.7 |
| Falta de registros de acesso (Marco Civil) | Alta (estado atual) | Médio | F1.5 |
| Senha fraca e sem MFA | Média | Alto (tomada de conta com integrações ligadas) | F1.4 e MFA na F2 |
| Mudança de regras (PL de IA, agenda da ANPD, caso CADE, retenção da Anthropic) | Alta | Médio | Revisão trimestral destes pontos |
| Saúde e crianças sem modo próprio | Média | Alto | Adiar ou criar os modos (recomendação 13) |

---

## 7. O que o Luiz precisa providenciar

- **Empresa:** CNPJ, razão social, endereço e contato públicos. Os Termos, o site e as cobranças da Mira exigem isso
  (Decreto 7.962 e CDC art. 42-A). Tipo societário e atividade com o **contador**; o MEI tem atividades restritas (a
  confirmar).
- **Advogado de proteção de dados e direito digital:** revisar Termos, Política, DPA e Política de Uso Aceitável. Decidir
  o mecanismo de transferência internacional, a leitura da §4.7 da Meta e se clientes pequenos contam como consumidores.
- **Encarregado:** decidir quem é (o próprio Luiz ou terceirizado). Criar `privacidade@` e `seguranca@` no domínio.
- **Contador:** prazos de guarda de notas fiscais e da própria Mira, e emissão das notas da assinatura.
- **Anthropic:**
  - org em nome do CNPJ, cobrança e workspaces de produção e testes, com chaves e limites de gasto;
  - conferir a retenção (30 dias) e que o workspace do Fable tem retenção ligada;
  - perguntar ao comercial se assinam adendo com as **cláusulas-padrão da ANPD**.
  - Os *Commercial Terms* e o DPA valem automaticamente com o uso.
- **Meta:** Business Manager verificado, app da Plataforma WhatsApp (Cloud API), aceite dos Termos da Plataforma, número
  e nome de exibição. Se for usar parceiro (BSP), contrato com DPA. Também perguntar sobre adendo com as cláusulas da ANPD.
- **Hospedagem, e-mail e pagamentos:** contratos com DPA e prazo de aviso de incidente. Preferir região Brasil quando
  existir (a confirmar no estudo de infraestrutura).
- **Gov.br:** conta para comunicar incidentes à ANPD pelo canal eletrônico (a confirmar o caminho atual).
- **Orçamentos:** pentest (ASVS L2 e LLM Top 10) e, se quiser, seguro cibernético.

---

## 8. Perguntas em aberto

1. **Transferência internacional:** sem cláusulas da ANPD no DPA da Anthropic, qual base o advogado aceita? Art. 33, IX,
   adendo negociado ou outra? E na Meta?
2. A Mira se enquadra como agente de **pequeno porte**, ou o uso de IA generativa com escala configura **alto risco**
   (Res. 2/2022, arts. 3º e 4º)? Isso define encarregado obrigatório e prazos em dobro.
3. Clientes pequenos (MEI, microempresa) são **consumidores** perante o CDC? Daí dependem o arrependimento de 7 dias, as
   cláusulas e o teto de responsabilidade.
4. Oferecer o assistente do dono por um **número de WhatsApp da Mira** faz dela "Provedor de IA" (§4.7)? Quanto custaria
   por mensagem no Brasil?
5. Na §4.7 da Meta, **métricas derivadas** (tempo de resposta, taxa de conversão) contam como "dados derivados" que não
   podem melhorar a IA, mesmo agregadas?
6. Pedir **CPF** pelo WhatsApp para emitir boleto fere a regra de "documento de identidade"? Formulário seguro resolve?
7. **Horário de cobrança:** quais estados têm lei para mensagens, e não só para ligações?
8. **Clínicas e negócios infantis** entram no lançamento?
9. Qual **provedor de transcrição** de áudio, onde ele processa e quanto tempo guarda?
10. **Prazo padrão** das conversas de clientes finais: 12 meses é bom para a maioria dos negócios?
11. O **fundador pode ser o encarregado** sem conflito de interesse (Res. 18/2024)?
12. **Google Maps e Perfil da Empresa:** os termos do Google podem limitar guardar esses dados no cérebro (a confirmar no
    estudo de integrações).
13. **O que vem por aí:** PL 2338/2023, a regulamentação de direitos dos titulares, RIPD e IA pela ANPD, o caso CADE e a
    retenção da Anthropic na nuvem do cliente. Revisar a cada trimestre.

---

## 9. Fontes (todas com acesso em 2026-11-08)

**Leis e normas**
- Lei 13.709/2018 (LGPD), texto compilado — https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm
- Lei 12.965/2014 (Marco Civil da Internet) — https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2014/lei/l12965.htm
- Lei 8.078/1990 (CDC), texto compilado — https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm
- Decreto 7.962/2013 (comércio eletrônico) — https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2013/decreto/d7962.htm
- Resolução CD/ANPD nº 2/2022 (pequeno porte), página oficial — https://www.gov.br/anpd/pt-br/documentos-e-publicacoes/regulamentacoes-da-anpd/resolucao-cd-anpd-no-2-de-27-de-janeiro-de-2022
- Resolução CD/ANPD nº 15/2024 (incidentes), texto — https://www.legisweb.com.br/legislacao/?id=458235
- Mattos Filho — "ANPD publica regulamento de comunicação de incidente de segurança" — https://www.mattosfilho.com.br/unico/regulamento-incidente-seguranca/
- Lefosse — "Transferência internacional de dados: prazo para adoção das cláusulas-padrão da ANPD se encerra em 23 de agosto" — https://lefosse.com/noticias/transferencia-internacional-de-dados-prazo-para-adocao-das-clausulas-padrao-da-anpd-se-encerra-em-23-de-agosto/
- Mayer Brown — "End of grace period: implementation of Brazil's SCCs" (ago/2025) — https://www.mayerbrown.com/pt/insights/publications/2025/08/end-of-grace-period-implementation-of-brazils-standard-contractual-clauses-in-international-transfers-of-personal-data
- Lefosse — "ANPD anuncia decisão de adequação mútua entre Brasil e União Europeia" (26/01/2026) — https://lefosse.com/noticias/alerta/transferencia-internacional-de-dados-pessoais-anpd-anuncia-decisao-de-adequacao-mutua-entre-brasil-e-uniao-europeia/
- Wagner Advogados / Congresso em Foco — "Lula sanciona lei que transforma ANPD em agência reguladora" (03/03/2026) — https://wagner.adv.br/lula-sanciona-lei-que-transforma-anpd-em-agencia-reguladora/
- Legismap — "ANPD publica Mapa de Temas Prioritários para o biênio 2026-2027 e atualiza Agenda Regulatória 2025-2026" — https://legismap.com.br/conteudos/artigos-e-noticias/anpd-publica-mapa-de-temas-prioritarios-para-o-bienio-2026-2027-e-atualiza-agenda-regulatoria-2025-2026
- Okai — Resolução CD/ANPD nº 30/2025 — https://okai.com.br/documento/2025-12-24/resolucao-cd-anpd-nº-30-de-23-de-dezembro-de-2025
- Lefosse — "Telecomunicações, plataformas digitais, proteção de dados e IA — setembro 2026" — https://lefosse.com/noticias/telecomunicacoes-plataformas-digitais-protecao-de-dados-e-inteligencia-artificial-setembro-2026/
- Congresso Nacional — PL 2338/2023 (ficha) — https://www.congressonacional.leg.br/web/atividade/materias/-/materia/157233
- Teletime — "PL de inteligência artificial fica para fevereiro de 2026" (16/12/2025) — https://teletime.com.br/16/12/2025/pl-de-inteligencia-artificial-fica-para-fevereiro-de-2026/
- Jornal de Brasília — "ECA Digital entra em vigor nesta terça (17)" — https://jornaldebrasilia.com.br/noticias/brasil/eca-digital-entra-em-vigor-nesta-terca-17-veja-o-que-muda-para-plataformas-e-usuarios/
- Lefosse — "ECA Digital: nova lei introduz mudanças significativas" — https://lefosse.com/noticias/alerta/eca-digital-nova-lei-introduz-mudancas-significativas-no-ecossistema-digital-do-brasil/
- Felsberg — "ANPD publica enunciado sobre o tratamento de dados pessoais de crianças e adolescentes" — https://www.felsberg.com.br/importante-anpd-publica-enunciado-sobre-o-tratamento-de-dados-pessoais-de-criancas-e-adolescentes/
- Legismap — "IA generativa é tema do 3º volume da série Radar Tecnológico da ANPD" — https://legismap.com.br/conteudos/artigos-e-noticias/ia-generativa-e-tema-do-3-volume-da-serie-radar-tecnologico-da-anpd
- Teletime — "ANPD: sandbox regulatório de IA focará em transparência algorítmica" (01/12/2025) — https://teletime.com.br/01/12/2025/anpd-sandbox-regulatorio-de-ia-focara-em-transparencia-algoritmica/
- Conjur — "Guia orientativo 2.0 da ANPD" (2022) — https://www.conjur.com.br/2022-jun-23/limae-salgado-guia-orientativo-20-anpd//?print=1
- ANPD — publicações (guias de segurança, cookies e legítimo interesse; a leitura automática foi bloqueada) — https://www.gov.br/anpd/pt-br/documentos-e-publicacoes

**Anthropic**
- Commercial Terms of Service — https://www.anthropic.com/legal/commercial-terms
- Data Processing Addendum — https://www.anthropic.com/legal/data-processing-addendum
- Usage Policy — https://www.anthropic.com/legal/aup
- Privacy Center — "How long do you store my organization's data?" — https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data
- Help Center — "Covered Models" — https://support.claude.com/en/articles/15425695-covered-models
- Privacy Center — "Data retention practices for covered models" — https://privacy.claude.com/en/articles/15425996-data-retention-practices-for-covered-models
- PYMNTS — "Anthropic plans to tweak data retention rules after enterprise concerns" (ago/2026) — https://www.pymnts.com/artificial-intelligence-2/2026/anthropic-plans-to-tweak-data-retention-rules-after-enterprise-concerns/
- Skill oficial da API Claude (local; catálogo de modelos, preços, Covered Models, `inference_geo`): `shared/models.md`, `shared/model-migration.md`, `shared/error-codes.md` e `shared/platform-availability.md`, em `C:\Users\LUIZ\AppData\Local\Temp\claude\bundled-skills\2.1.317\e18da47e006194b7c1337bc60d9cd66e\claude-api\`

**Meta / WhatsApp**
- Termos da Meta para a Plataforma WhatsApp Business — https://www.facebook.com/legal/Meta-Terms-for-WhatsApp-Business-Platform
- Política de Mensagens do WhatsApp Business (pt-BR) — https://whatsappbusiness.com/pt-br/policy/ (inglês: https://whatsappbusiness.com/policy/)
- Getting opt-in (developers) — https://developers.facebook.com/documentation/business-messaging/whatsapp/getting-opt-in
- AI Providers (preços e países) — https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/ai-providers
- Políticas de Comércio da Meta — https://www.facebook.com/policies_center/commerce
- Canaltech — "WhatsApp libera IA de terceiros novamente no Brasil após nova decisão do Cade" (06/03/2026) — https://canaltech.com.br/mercado/whatsapp-libera-ia-de-terceiros-novamente-no-brasil-apos-nova-decisao-do-cade/
- TechCrunch — "After Italy, WhatsApp excludes Brazil from rival chatbot ban" (15/01/2026; vista só nos resultados de busca) — https://techcrunch.com/2026/01/15/after-italy-whatsapp-excludes-brazil-from-rival-chatbot-ban

**Segurança**
- OWASP ASVS 5.0.0 — V6 Authentication — https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x15-V6-Authentication.md
- OWASP ASVS 5.0.0 — V3 Web Frontend Security — https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x12-V3-Web-Frontend-Security.md
- OWASP ASVS (projeto e notas de versão) — https://github.com/OWASP/ASVS
- OWASP Password Storage Cheat Sheet — https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- OWASP Top 10 for LLM Applications 2025 — https://genai.owasp.org/llm-top-10/

**Repositório (lido em 08/11/2026)**
- `docs/MIRA_PRODUCT.md`, `app/core/security.py`, `app/core/security_headers.py`, `app/core/web_build.py`,
  `app/core/rate_limit.py`, `app/api/limits.py`, `app/api/business.py`, `app/api/account.py`, `app/api/deps.py`,
  `app/core/config.py`, `app/main.py`, `app/services/business/ai_router.py`, `app/services/business/claude_agent.py`,
  `app/services/business/assist.py`, `app/services/business/workspace_state.py`, `app/services/business/catalog.py`,
  `app/services/whatsapp_service.py`, `app/api/webhook.py`, `app/models/consent_log.py`, `app/models/opt_out_log.py`,
  `app/models/agent_activity.py`, `web/src/pages/Privacy.tsx`, `web/package.json`, `Dockerfile`, `docker-compose.yml`,
  `.env.example`.

> Nota: a página dos Termos da Meta trazia uma linha de ferramenta de tradução ("repetir para o segmento…"), sem
> relação com o conteúdo. Ela foi ignorada.
