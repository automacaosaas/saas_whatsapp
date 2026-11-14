# Próximos passos do Luiz

> Lista viva do que só você pode fazer (contas, documentos, decisões), na ordem certa. Eu atualizo a cada etapa e te
> lembro quando chegar a vez de cada item. **Senhas e chaves nunca passam pelo chat:** elas vão no arquivo `.env` da
> pasta do projeto, que fica só no seu computador e não vai para o GitHub.
>
> Ordem combinada em 08/11/2026: **fase 1** (agora) → **fase 2 em modo de teste** → **produção quando o CNPJ sair**.
> O CNPJ corre em paralelo desde já. Plano completo: `docs/MIRA_BRAIN_PLAN.md`.

## Em paralelo, desde já

- [ ] **1. Abrir o CNPJ** — **viabilidade APROVADA em 10/11/2026** (LUVELA TECNOLOGIA LTDA, protocolo
  **MGP2601096923**): nome reservado na JUCEMG, prefeitura de Ouro Preto deferiu e os dados já foram para a Receita.
  A antiga (MIRA) aparece como cancelada. **Agora, nesta ordem:**
  - **O "Alto Risco" da prefeitura (conferido em 12/11):** o "Ver detalhes" mostra as três atividades como
    "Exercida no local: Sim" e "Aprovado: Sim", sem dizer o motivo do alto risco. Isso **não impede o CNPJ**. Pode
    significar alvará (e talvez vistoria) antes de a empresa poder funcionar. **Antes de pagar a taxa da Junta (o
    DAE):** clique em **"Simular Grau de Risco"** na mesma tela e me mande o que aparecer; e vale perguntar ao setor de
    alvarás da prefeitura de Ouro Preto (ou à Sala Mineira do Empreendedor, se a cidade tiver) o que o alto risco
    exige de uma empresa de software em casa, sem atender público.
  - **Passo 2, o DBE (cadastro na Receita Federal): FEITO em 12/11/2026, às 23h20.** O recibo saiu com o mesmo
    protocolo, **MGP2601096923**, e a mensagem "Seu pedido de dispensa foi transmitido com sucesso": na tela final a
    Receita informou que as três atividades ficam **dispensadas de alvará e licença** pela Lei da Liberdade Econômica
    (empresa na casa do sócio, sem circulação de pessoas, de forma digital), e você declarou que cumpre as condições.
    Para acompanhar: https://www.gov.br/empresas-e-negocios/pt-br/redesim/acompanhar-protocolo
  - **Passo 3, o Integrador (o contrato e a taxa), agora:** no Portal de Serviços da JUCEMG
    (https://portalservicos.jucemg.mg.gov.br/Portal/), "Integrador" → "Novo FCN/REMP", com o protocolo. Ele gera o
    contrato social e o DAE (a taxa). Me mande as telas.
  - Como o DBE foi feito (guardado para referência): pelo "Coletor Nacional" da Receita, direto na opção de abrir
    empresa (matriz): https://redesimservicos.rfb.gov.br/coletor-nacional/opcoes/inscricao-matriz. Nome, endereço e
    atividades vieram da viabilidade. Você completa o capital social, os seus dados de sócio e administrador (CPF e
    documentos só você digita) e o objeto social, igual ao texto guardado abaixo. No fim, "Finalizar preenchimento" e
    guarde o **número do recibo e o de identificação do DBE**. Me mande a imagem de cada tela em que tiver dúvida.
  - **Depois:** Integrador (contrato e taxa), pagamento do DAE e Registro Digital com assinatura pelo gov.br (a lista
    completa está no fim deste item). O CNPJ sai junto com o registro na Junta.
  - Histórico: a primeira viabilidade foi enviada no mesmo dia, ainda com o nome antigo. **A JUCEMG não deixa editar uma
  viabilidade enviada**: o caminho é cancelar a antiga (se o portal mostrar "Cancelar" no protocolo; se não mostrar,
  é só não usar, ela vence sozinha) e **fazer uma nova como `LUVELA TECNOLOGIA LTDA`** (opção 2:
  `LUVELA TECNOLOGIA DA INFORMACAO LTDA`), com as mesmas respostas anotadas abaixo (é grátis). Depois, siga para o
  DBE com o número novo. Assim o CNPJ, as notas fiscais e a verificação da Meta ficam com o mesmo nome da marca. Agora é esperar a resposta da prefeitura de Ouro Preto e da JUCEMG (chega por
  e-mail; costuma levar alguns dias úteis). Aprovada, o próximo passo é o **DBE na Receita**, usando esse número: me
  chame que eu te guio tela a tela.
  - Enquanto espera: pense no **capital social** (não tem mínimo; de R$ 1.000 a R$ 5.000 é comum para começar) e
    separe o **número do recibo da sua última declaração de Imposto de Renda** ou o **título de eleitor** (a Receita
    usa um deles para confirmar que é você).
  - Depois que o CNPJ sair, a **opção pelo Simples Nacional** tem prazo curto: até 30 dias da última inscrição
    (municipal ou estadual), sem passar de 60 dias da abertura. Eu te lembro.
  - Tipo: **SLU (Sociedade Limitada Unipessoal)**, porte ME, Simples Nacional. MEI não serve para software por
    assinatura. Se tiver sócio, vira LTDA.
  - Atividades (o contador confirma): principal **6203-1/00**; secundárias **6311-9/00** e **6209-1/00**.
  - **Nome empresarial: `MIRA TECNOLOGIA LTDA` está livre** — o "Pesquisar" da JUCEMG em 09/11 só achou nomes
    parecidos que não impedem a reserva (Miari, Miir, Mitra e Mura Tecnologia). A análise definitiva vem depois do
    envio do processo.
  - Opções pensadas (viabilidade, 09/11): opção 1 `MIRA TECNOLOGIA LTDA`, opção 2
    `MIRA TECNOLOGIA DA INFORMACAO LTDA`. Regras da própria JUCEMG: "LTDA" no fim; nunca "Unipessoal", "SLU", "ME" ou
    "EPP"; se o nome citar uma atividade, ela precisa estar no objeto social (por isso nada de "inteligência
    artificial" no nome). Se o "Pesquisar" mostrar empresas parecidas com "MIRA", use um nome jurídico com o seu
    sobrenome (ex.: `PIRES TECNOLOGIA LTDA`) e deixe **Mira** como nome fantasia, que é o que os clientes veem e não
    precisa ser único. A marca é protegida à parte, no INPI (item 2).
  - **Respostas da viabilidade** (repita as mesmas no DBE da Receita): natureza do imóvel **Urbano**; tipo de unidade
    **Produtiva**; forma de atuação, se perguntarem, **Internet**; sócio único: o seu CPF (só você digita).
  - **Objeto social** (guarde este texto: ele precisa ser repetido igual, palavra por palavra, no cadastro da Receita;
    a JUCEMG não aceita ponto e vírgula):
    "Desenvolvimento e licenciamento de programas de computador não customizáveis. Tratamento de dados, provedores de
    serviços de aplicação e serviços de hospedagem na internet. Suporte técnico, manutenção e outros serviços em
    tecnologia da informação."
  - Imposto: peça ao contador para planejar o pró-labore pelo **Fator R** (folha ≥ 28% do faturamento leva do Anexo V
    para o Anexo III, bem mais barato). Na prática, um pró-labore de uns R$ 2.800 a cada R$ 10 mil faturados no mês.
    Isso pesa na margem dos planos: no Anexo V, a margem de quem usa o Pro inteiro cai de cerca de 65% para 55%.
  - Caminho recomendado: uma **contabilidade online** abre a empresa e cuida do mês a mês. Se fizer você mesmo no
    gov.br: viabilidade → DBE → Junta Comercial → inscrição municipal → opção pelo Simples (prazo curto).
  - Antes de começar: endereço (fica público; pode ser escritório virtual), razão social (ex.: "Mira Tecnologia Ltda")
    e capital social (sem mínimo).
  - **Em Minas Gerais (JUCEMG), pelo Portal de Serviços com o gov.br**, na ordem oficial
    ([passo a passo da JUCEMG](https://jucemg.mg.gov.br/servicos/14/ABRIR+UMA+EMPRESA)):
    1. ~~**Viabilidade**~~ → aprovada em 10/11/2026 (MGP2601096923).
    2. **DBE** no Coletor Nacional da Receita (Redesim), informando o protocolo da viabilidade → "Finalizar Preenchimento". Guarde o protocolo do DBE.
    3. **Integrador** → "Novo FCN/REMP": preencher o contrato (ele gera o contrato social) e gerar o DAE.
    4. Pagar o **DAE** (banco ou app).
    5. **Registro Digital** → "Novo Registro" com o protocolo do Integrador, e assinar (gov.br ou certificado digital).
    6. Enviar o processo e acompanhar em **Consulta Protocolo**.
    7. Aprovado: baixar em **Retirar Documentos** (30 dias, até 3 downloads grátis).
- [x] **2. Pesquisar a marca "Mira" no INPI** — **feito em 09/11, e "Mira" não está livre** nas classes que importam:
  - **Classe 42 (software como serviço):** a **VLC Tecnologia Ltda** pediu "MIRA" para *"Software como serviço
    [SaaS]"* em 21/08/2026 (processo 944921850, ainda em análise e já contestado pela Munich Re). Há também 3
    registros "MIRA" em vigor em outras áreas da classe 42 e um pedido de pessoa física de 2024.
  - **Classe 9 (software):** a **Munich Re** (resseguradora alemã) tem "MIRA" registrada para software de seguradoras,
    em vigor até 2028, e defende a marca. Pedidos "MIRA" de empresas de software foram negados em 2009 e 2012.
  - **Classe 35 (gestão de negócios):** 41 processos, com vários registros em vigor (ex.: MIRA S.A., 2022).
  - **Conclusão:** um pedido "Mira" provavelmente seria negado, e usar o nome no mercado traz risco de ter que trocar
    depois (com o app já conhecido). **Decisão pendente:** escolher um nome novo e registrável para o produto. Se
    trocar, vale refazer a viabilidade com o nome novo antes do DBE (é o momento mais barato).
  - Custo do registro quando tivermos um nome livre: **R$ 440 por classe** com o desconto de pequena empresa
    (especificação pré-aprovada), pago uma vez só e válido por 10 anos.
  - **Pesquisa de nomes novos (09/11): 60 nomes checados** no INPI (classes 9, 35 e 42, busca exata e por sons
    parecidos), nos domínios e na web. Finalistas, todos com o `.com.br` livre e sem produto com o mesmo nome:
    **Jacina** (a libélula: olhos enormes, azul e verde; o mais forte no INPI, mas rima com "chacina"),
    **Luvela** (lua + vela + velar; o mais equilibrado), **Olani** (de "olá"; existe o concorrente Olano AI),
    **Zelami** (zelar + amiga; risco com a marca ZELLA, de software) e **Tinela** (tino + sentinela; risco com
    SENTINELA). A assistente flutuante deixa de se chamar "Íris" (IRIS já é marca registrada de software) e passa a
    ser a própria persona.
  - **Decidido em 09/11/2026: o nome é LUVELA.** Reconferido no mesmo dia: nenhuma marca Luvela ou de som parecido
    nas classes 9, 42, 36 e 38; na 35, o mais perto é LIVELA (Livela Joias, joalheria), de outro ramo. Domínios
    livres: **luvela.com.br**, luvela.app.br, useluvela.com.br (o luvela.com tem dono).
  - **Liro (checado em 09/11): não recomendado.** O "Lyro", da Tidio, é um agente de IA de atendimento para pequenas
    e médias empresas, conhecido no mundo todo: mesmo som e mesmo tipo de produto (risco de confusão e de oposição
    por marca notória, mesmo sem registro no Brasil). Além disso, liro.com.br e liro.com têm dono, e "ÓTICA LIRO'S"
    está em vigor na classe 35.
  - **Mero e Mera (checados em 09/11): não servem.** MERO está registrada na classe 42 (software) e na 35 pela Mero
    Comunicação, e mero.com.br, mero.com e mero.app.br têm dono. MERA está registrada na classe 35 (Isicare), mera.com.br
    e mera.com têm dono, e fica a 1 letra de MIRA, justamente a marca que estamos deixando por conflito. Os dois ainda
    significam "simples, sem importância" ("mera coincidência"). **Fica Luvela.**
- [x] **2a. Domínio luvela.com.br** — **pedido feito em 09/11/2026** no Registro.br (pedido nº 32593969), pago por 5
  anos. Falta só o e-mail de confirmação do Registro.br. Ative a verificação em duas etapas na sua conta do
  Registro.br. Quando o CNPJ sair, dá para passar o domínio para a empresa; eu configuro o resto quando formos
  publicar. Opcional: luvela.app.br.
- [ ] **2b. Marca no INPI** (o nome primeiro; a logo depois, quando estiver aprovada):
  - **Situação em 12/11/2026:** nada foi pedido ainda, de propósito. Conferi de novo no INPI: ninguém pediu "Luvela"
    nas classes 9, 35, 38 e 42 (a busca só mostra pedidos já lançados no sistema; os dos últimos dias podem não
    aparecer).
  - **Melhor caminho:** pedir no nome da **LUVELA TECNOLOGIA LTDA**, **no mesmo dia em que o CNPJ sair**: sai mais
    barato que pedir no seu CPF e transferir depois. No Brasil a marca é de quem pede primeiro, então o que protege é
    a data do pedido. Até lá o site pode ficar no ar, mas **sem divulgação** (nada de anúncio ou postagem com o nome).
  - **O guia para esse dia está pronto: `docs/INPI_PEDIDO_LUVELA.md`** (conferido nas páginas do INPI em 13/11/2026):
    o que ter em mãos, o cadastro da empresa no e-INPI, as duas guias (código 389), o formulário campo a campo e os
    itens exatos para marcar em cada classe. São **dois pedidos** (um por classe), **R$ 440,00 cada** com o desconto
    de microempresa, **R$ 880,00 no total**, e esse pagamento já cobre os primeiros dez anos (não há segunda taxa na
    concessão). No dia eu faço uma busca nova antes.
  - **Como pedir** (você mesmo, ou um agente de propriedade industrial por você): cadastro no **e-INPI** (gov.br) →
    gerar a **GRU** do pedido com especificação pré-aprovada (cerca de **R$ 440 por classe** com o desconto de pequena
    empresa; confira o valor na hora) → pagar → no **e-Marcas**, "Depósito de pedido de registro de marca":
    apresentação **nominativa**, marca **LUVELA**, classe **42** (escolha na lista pronta itens como "software como
    serviço [SaaS]") e classe **9** (itens de software e aplicativos baixáveis). A classe 35 pode vir depois.
  - **A logo** vira um segundo pedido (marca figurativa: só o símbolo da lua com a luz), depois da sua aprovação, do
    teste de 5 segundos e de uma busca por figura no INPI que eu faço antes. O arquivo para o pedido já está pronto:
    `brand/inpi/simbolo-inpi.jpg`.
- [x] **2c. Identidade visual da Luvela** — **aprovada em 09/11/2026**. Estou aplicando no app e no site. A ideia: **a
  lua deitada que segura uma luz acesa**, a Luvela cuidando da luz da sua empresa. Ainda vale o **teste de 5
  segundos** (uns 15 minutos) antes do pedido da logo no INPI: mostre o ícone a 5 a 8 donos de negócio e pergunte "o
  que você vê?" (bom: "uma lua"; atenção se disserem "tigela", "sorriso" ou "bonequinho").
- [ ] **2d. Site no ar como vitrine** (decidido em 09/11/2026): o site novo vai para **luvela.com.br** sem cadastro e
  sem coletar dados ("Criar conta" vira "em breve" até o app ir para um servidor).
  - **Hospedagem (definida em 12/11/2026):** um servidor só da Luvela, **separado da loja**: Debian, IP interno
    10.0.100.140, IPv6 público 2804:2b44:ffff:bebe::140 e, **desde 14/11/2026, IPv4 público 201.77.147.11**. O
    servidor da loja (10.0.100.80) não é tocado em nada.
  - **O site já está no servidor (14/11/2026, 18h06).** Conferi daqui: o servidor entrega a versão C pelos dois
    endereços (o interno e o público), com as regras de segurança, e os 320 arquivos são idênticos aos deste
    computador. **Falta o domínio apontar para lá** (passo 2): sem isso ninguém chega pelo nome. A porta do cadeado
    (443) entra no passo 5.
  - **Acesso:** SSH só por chave; a senha do sudo só você digita. A minha chave entra desde 14/11, e a pasta do site
    (`/srv/luvela/site`) é do usuário `luis`: as próximas atualizações eu envio sem a sua senha.
  - **O que está no ar lá:** a versão C do site, no modo vitrine, do jeito que estava na tarde de 14/11. A rodada D
    (planeta, "Desfazer", Planos, "Tudo o que ela faz") entra depois, como atualização. A vitrine antiga não vai
    mais: ela mostra os preços antigos.
  - **O roteiro, com cada comando, está em `docs/PUBLICAR_VITRINE.md`.** A sua parte, nesta ordem:
    - [x] **Passo 1:** liberar a minha chave. Feito em 14/11 (o usuário `luis` não tinha pasta pessoal; criamos).
    - [ ] **Passo 2:** no Registro.br, criar quatro registros: **A** para 201.77.147.11 e **AAAA** para
      2804:2b44:ffff:bebe::140, cada um para `luvela.com.br` e para `www.luvela.com.br`. **É o que falta agora.**
      Quem cria é o **Gleber**: o domínio está na conta dele no Registro.br até ele transferir para o seu CNPJ. Você
      mandou a tabela para ele em 14/11; quando ele avisar, eu confiro daqui.
    - [x] **Passo 3:** a pasta e o nginx, com `sudo`. Feito em 14/11, numa linha só.
    - [ ] **Passo 5:** o cadeado (certbot), depois que o DNS estiver valendo. O certbot já está instalado no
      servidor: é um comando só, com a sua senha.
    - [ ] **Passo 6:** abrir no celular, no 4G.
    O passo 4 (enviar) está feito, e as atualizações seguintes são minhas, sem precisar da sua senha.
  - **Mais para frente (o app, não a vitrine):** o app guarda dados dos seus clientes; se ele for para um servidor de
    outra pessoa, precisa de um contrato simples sobre esses dados (LGPD). Entra na lista do advogado (item 13).
  - **A marca:** com o site no ar, o pedido da LUVELA no INPI (2b) deve sair assim que o CNPJ existir.
- [x] **3. Registrar o domínio** `.com.br` — feito (veja o 2a).

## Agora: a fase 1 terminou (09/11), hora de ligar a IA de verdade

> A fase 1 está pronta e testada: cérebro v2, a Luvela flutuante, lembretes, leitura de notas fiscais, voz pronta para
> ligar, controle de custo, segurança e avaliações. Sem as chaves abaixo, o app roda em **modo demonstração**: funciona,
> mas a Luvela só entende pedidos simples.

- [x] **4. Chave da Anthropic** — **feito em 09/11**: chave `luiz-mira-api`, no "Espaço de trabalho padrão", colada no
  `.env`. Testei com pedidos reais: a Luvela saiu do modo demonstração, criou um lembrete e respondeu sobre a empresa
  (primeiro pedido de uma conversa: US$ 0,027; os seguintes saem mais baratos pelo cache).
  - **Créditos:** confira o saldo e a validade dos créditos gratuitos em console.anthropic.com → Settings → Billing.
    Deixe a **recarga automática desligada**: assim o gasto nunca passa do saldo, mesmo se a chave vazar. US$ 68
    dão para uns 2.500 a 3.500 pedidos à Luvela.
  - **Validade:** se você escolheu 90 dias, a chave vence por volta de **07/02/2027**. Eu te aviso antes para criar
    outra (2 minutos) e trocar no `.env`.
  - A pasta do projeto fica no OneDrive, então o `.env` também vai para a sua nuvem da Microsoft. Tudo bem, ela é
    privada, mas não compartilhe essa pasta com ninguém.
- [x] **5. Conta da Deepgram para a voz** — **feito em 09/11**: chave `voz-mira-api` (função Default, 90 dias,
  crédito grátis de US$ 200), colada no `.env`. Testei com um áudio de verdade em português pelo mesmo caminho do
  microfone do app: a Luvela transcreveu certo, com confiança, por menos de US$ 0,001. A chave também vence por volta
  de **07/02/2027**: eu te aviso antes, junto com a da Anthropic.
- [ ] **6. Aprovar as avaliações da Luvela** (depois da chave da Anthropic): são 85 casos de teste (respostas a clientes,
  conversas com você e leitura de notas) que medem se a Luvela acerta antes de cada mudança. Uma rodada completa custa
  perto de **US$ 4** (teto de US$ 19). Eu te mostro os casos em linguagem simples, você aprova e eu rodo.

## Fase 2 em modo de teste (antes do CNPJ)

> O plano completo para ligar todos os serviços está em **`docs/INTEGRACOES_PLANO.md`** (12/11/2026; a primeira
> página é o resumo para você). A ordem: primeiro o que não depende de ninguém (agenda própria, "Pix do seu banco",
> contatos, rotinas rodando em ensaio), depois o que pede só contas de teste (itens 7 e 8 abaixo), depois a produção
> com o CNPJ; Google, Instagram e iFood têm aprovações demoradas e começam cedo.

- [ ] **7b. Reservar o nome da Luvela no Instagram** (conta profissional, sem publicar nada ainda) e criar a
  **Página no Facebook**. A Meta pede as duas para o WhatsApp oficial e para publicar carrosséis.
- [ ] **7. Conta de desenvolvedor na Meta** (com o seu Facebook): criar um app do tipo empresa e adicionar o WhatsApp.
  A Meta dá um **número de teste grátis**; você cadastra até 5 números (o seu, por exemplo) para receber as mensagens.
  Te guio tela a tela quando chegarmos lá.
- [ ] **8. Ambiente de testes do Asaas** (sandbox.asaas.com): conta de testes, com dinheiro de mentira, e uma chave de
  API de teste. (A confirmar se o cadastro de testes pede CNPJ.)

## Quando o CNPJ sair (produção)

- [ ] **9.** Conta PJ (pode ser no próprio Asaas) e certificado digital **e-CNPJ A1** (para notas fiscais).
- [ ] **10.** Domínio e e-mail profissional no nome da empresa (privacidade@ e seguranca@).
- [ ] **11.** Verificação da empresa na **Meta** (documentos do CNPJ e comprovante de endereço) para os clientes
  conectarem os próprios números.
- [ ] **12.** Conta de produção no **Asaas** para receber as assinaturas da Luvela.
- [ ] **13.** **Advogado de LGPD e direito digital**: revisa os Termos, a Política de Privacidade e o contrato de dados
  (eu deixo os rascunhos prontos), e confirma as regras de cobrança e da Rede Luvela. Levar também três perguntas: o uso
  da voz (a Deepgram processa o áudio fora do Brasil), se os registros de acesso precisam guardar a porta de origem
  da conexão (alguns juízes pedem por causa do CGNAT), e o texto da página de Privacidade, que agora cita um cookie
  de segurança no navegador.
- [ ] **14.** (Comigo, na hora de publicar) servidor com **PostgreSQL** no lugar do SQLite e o endereço do proxy
  configurado (FORWARDED_ALLOW_IPS), para os limites de segurança funcionarem por usuário.

## Decisões já tomadas

- 08/11/2026: seguir as 12 recomendações do `docs/MIRA_BRAIN_PLAN.md` (seção 9).
- 08/11/2026: cobranças com vários provedores (Asaas primeiro, Mercado Pago em seguida) e o modo **"Pix do seu banco"**
  para qualquer banco (seção 4.3 do plano).
- 08/11/2026: construir tudo antes e abrir o CNPJ em paralelo.
- 09/11/2026 (decisões de segurança do Claude; se não concordar, é só me dizer):
  - Quando você pedir no chat para **apagar algo do Cérebro**, a Luvela pede o seu ok antes; depois de apagar, apaga
    de todo lugar, inclusive das conversas.
  - Texto que vem de **nota fiscal, site ou mensagem de cliente** nunca vira ordem para a Luvela: o que ela tirar dali
    vira uma proposta para você aprovar.
  - **Dados de pagamento** (chave Pix, banco, conta) só entram no Cérebro com o seu ok, venha de onde vier.
  - Ler o **mesmo site de novo** troca o que a leitura anterior aprendeu, sem mexer no que você ensinou.
  - Depois da rodada de segurança (09/11): a Luvela só age sozinha no que veio das **suas** mensagens (os mesmos números,
    o mesmo DDD, e o seu "não" conta). Fora disso, ela mostra um cartão para você aprovar. Fica um pouco menos
    automático e bem mais seguro.
  - Apagar uma informação também apaga os nomes que estavam nela, em conversas, recibos, lembretes e avisos. Uma frase
    que você escreveu de outro jeito só sai com **"Apagar conversa"** (botão novo).
  - O caso de avaliação de "apagar" foi atualizado para a regra nova (cartão antes de apagar).
- 12/11/2026: o site fala no presente e mostra "A Luvela em ação" no lugar de frases de exemplo. O título, "Sua
  empresa em órbita. A Luvela no centro.", veio das suas palavras (a Luvela no centro da órbita, gerenciando a empresa).
- 12/11/2026: a vitrine vai para um servidor só da Luvela (10.0.100.140), separado do servidor da loja.
- 13/11/2026 (decisões do Claude no site; se não concordar, é só me dizer): o estilo da página viaja dentro dela (a
  página pesa 47 KB e o texto principal aparece em menos de 1 segundo no teste de celular), e a conversa de "A Luvela
  em ação" só começa quando os celulares estão inteiros na tela.

## Site de apresentação (versão 2, pronta em 13/11/2026)

- **Para ver no computador:** com o app rodando, abra **http://localhost:8000/site.html**. O endereço principal
  (http://localhost:8000/) mostra o mesmo site para quem não está logado; quem tem conta aberta cai direto no app.
- **A vitrine** é a versão sem cadastro que vai para luvela.com.br (o botão diz "Abre em breve"). Para ver no
  computador, com os mesmos cuidados de segurança do servidor: `.venv/Scripts/python.exe scripts/serve_vitrine.py` e
  abra http://localhost:8170/.
- **O que tem:** o título "Sua empresa em órbita. A Luvela no centro.", o planeta com os cartões em órbita, "A Luvela
  em ação" (dois celulares e cinco situações; quem visita toca em Marcar ou Enviar), "Tudo o que ela faz", o Cérebro,
  confiança, planos, perguntas e o envelope do final. Os textos e as regras estão em `docs/MIRA_SITE.md`.
- [ ] **Olhe e me diga o que ajustar.** Em especial o título, as cinco situações e as perguntas.
- **Três coisas que o site diz e você precisa confirmar antes de abrir o cadastro** (na vitrine não tem cadastro,
  então ninguém compra nada ainda):
  - O site fala no presente de coisas que o app ainda não faz sozinho (responder no WhatsApp, cobrar no Pix, Google e
    Instagram). Foi a sua decisão de 12/11. Dentro do app, a tela de Planos ainda diz "Em breve: WhatsApp Business".
    Antes de abrir o cadastro, ou o app já faz, ou o site volta a dizer "em breve".
  - "No anual, 2 meses grátis" e "preço de fundador por 12 meses" (vêm do plano aprovado em 08/11).
  - "O dinheiro cai direto na sua conta" (é como a cobrança no Pix vai funcionar).
- **Só foi testado no Chrome deste computador.** Quando estiver no ar, abra num iPhone e me mande uma captura.
- **Antes de abrir o cadastro:** a LGPD pede a **Política de Privacidade** e os **Termos de Uso** no ar (o rodapé
  mostra os links sozinho quando existirem). Eu preparo os rascunhos; o advogado (item 13) revisa. A vitrine não
  coleta nada de quem visita, então pode ir ao ar antes.

## O próximo site: "Planeta Luvela" (protótipo C, 13/11/2026)

- **O que é:** o site redesenhado como um sistema só, com a Luvela como planeta do começo ao fim. Ainda é um
  protótipo (um rascunho que dá para rolar e clicar), não o site de verdade. O site da seção acima continua valendo
  até você aprovar este.
- **Para ver no computador:** peça "abre o protótipo C" (eu abro em http://localhost:8173/), ou veja as telas e a
  folha da personagem que mandei na conversa. A versão B continua em http://localhost:8172/ para comparar.
- **Onde ele está guardado:** o protótipo mora numa pasta temporária do computador. Deixei uma cópia compactada em
  `tmp/prototipos/site-v3c-2026-11-14.zip`, dentro da pasta do projeto (ela não entra no histórico do código).
- **O que a versão C mudou, a partir da sua revisão da B:**
  - **Layout em qualquer tela.** A página inteira cresce e encolhe junto com a janela. Uma checagem automática
    confere nove tamanhos, incluindo a sua janela baixa (1263 × 577) e uma tela muito larga (2560 × 1300): nenhuma
    sobreposição, nenhum título embaixo do cabeçalho, nenhuma mensagem cortada nos celulares de "A Luvela em ação".
  - **A Luvela é o planeta, não um robô.** O rosto de robô saiu de tudo. Ela vive pela luz: respira, fica atenta,
    fala, pensa e fica feliz. Há três variações para você escolher: **Luz** (só a borda acesa e a brasa), **Olhar**
    (com dois olhos de luz) e **Lua** (o crescente da marca).
  - **Cabeçalho novo.** Uma cápsula de vidro só, que pega o tom da seção, com um ponto âmbar marcando onde você
    está. A lua da logo vai enchendo conforme a página desce e fica cheia no amanhecer do final.
  - **Planos refeito.** O mostrador em arco ficou grande, a conta virou um recibo com os números rolando, e
    embaixo há três cartões (Grátis com o kit MEI, Conteúdo para o Instagram, Preço travado) e a faixa "Em qualquer
    plano", com seis integrações animadas. Os preços aprovados não mudaram.
  - **Movimento feito no Higgsfield:** o planeta respirando no herói e o amanhecer do final, que cresce com a
    rolagem.
- [ ] **Escolha a variação da Luvela** (Luz, Olhar ou Lua). A que você escolher vale também para a assistente
  dentro do app.
- [ ] **Diga "aprovo" ou o que ajustar.** Com o seu ok eu construo o site de verdade em cima dele, com testes,
  textos revisados e as regras de segurança da vitrine.
- [ ] **Confirme com o contador três regras do MEI que aparecem no cartão Grátis:** o DAS vence no dia 20, o teto
  de faturamento do ano é R$ 81 mil e a declaração anual vai até 31 de maio. Escrevi como sei que é hoje; num site
  no ar, isso precisa estar conferido.
- **O que ainda é provisório nele:** os preços dependem da resposta do parceiro de mensagens (seção Preços); os
  botões "Assinar" e "Criar conta grátis" ainda não levam a lugar nenhum; só foi testado no Chrome (Safari e
  Firefox ficam para a construção de verdade); e sobram duas faixas vazias (papel embaixo da constelação em telas
  largas, e escuro entre o horizonte e o rodapé).
- **Fluidez:** medi quadro a quadro neste computador. A descida do herói rodava a uns 30 quadros por segundo; achei
  quatro causas no código e corrigi, e ela passou para uns 50 (o resto da página já ia a 60). Falta medir num
  celular de verdade, no Safari e no Firefox. Se ao rolar você ainda sentir travar em algum trecho, me diga qual.

## O uso do mês (a lua): o que falta você decidir

> A luazinha na caixa de mensagem mostra quanto do mês a empresa já usou. Os valores são de configuração: dá para
> mudar sem mexer no app.

- [ ] **U1. Quanto o plano Grátis inclui por mês?** Hoje: o equivalente a umas 135 mensagens curtas (ou 30 mensagens
  e uns 7 minutos de áudio). Custa para você no máximo R$ 1,43 por conta grátis ativa no mês. Recomendo manter.
- [ ] **U2. O WhatsApp continua prometido como "400 atendimentos" (Pro) e "800" (Studio)?** Com esses números, quem
  usa tudo deixa só uns 50% de margem no plano mensal e 43% no anual, a R$ 97. Recomendo **não prometer número agora**
  e decidir depois de medir o piloto (preço maior para quem entrar com o WhatsApp, ou 200 e 400 com pacotes).
- [ ] **U3. Levar ao contador:** a Luvela fica no **Simples, Anexo III** (Fator R de 28% ou mais)? Recomendo que sim,
  com pró-labore de pelo menos 28% do faturamento. No Anexo V, a margem de quem usa o mês inteiro cai de uns 65% para
  uns 55%.
- **O que eu decidi (se não concordar, é só dizer):**
  - Resposta que falha não gasta o mês do cliente, até um limite de 5% do mês. Acima disso passa a contar, para
    ninguém abusar.
  - A primeira leitura do site no plano Grátis só é gasta quando a leitura dá certo.
  - O arquivo de "baixar meus dados" não mostra os nossos custos internos.
- **A margem hoje**, para quem enche o mês e usa toda a tolerância: Pro 64,5% no mensal e 60,2% no anual; Studio 65,3%
  e 60,0%. O Studio anual está no limite: se o dólar passar de R$ 5,30 ou os carrosséis pesarem, cai para uns 57%.
- **Lembretes para mim:** conferir o preço da leitura de cache na primeira fatura da Anthropic; subir o orçamento
  mensal da IA (hoje US$ 50) quando entrarem contas pagas; criar um teto mensal por empresa para o aprendizado em
  segundo plano antes de ligá-lo para clientes.

## O plano mestre de 13/11/2026: WhatsApp, conexões, cérebro e tarefas maiores

> A pesquisa técnica que você pediu virou um plano único: **`docs/LUVELA_PLANO_MESTRE.md`** (o resumo para você está
> no topo). As quatro pesquisas por trás dele estão em `docs/research/10` a `13`. As afirmações mais importantes foram
> conferidas nas páginas oficiais; o que não deu para confirmar está marcado como "não confirmado".

- **O caminho do WhatsApp:** agora, em modo de teste, direto na Meta, com o número de teste que ela dá de graça. No
  lançamento, cada empresa conecta o próprio número e continua usando o WhatsApp no celular.
- **W1, andamento em 13/11/2026:** a conta de desenvolvedor e o app estão criados. App **Luvela**, identificação
  `952128861111513`, em modo de desenvolvimento, no portfólio empresarial **Luvela** (`1798623074704833`), com o caso de
  uso "Conectar no WhatsApp". Com o seu ok, aceitei os termos da Meta para o WhatsApp e o **número de teste** foi
  criado: **+1 (555) 195-3115** (identificação do número `1416336681569608`, conta de mensagens `1659543462205790`). Já
  deixei as linhas prontas no arquivo `.env`. No mesmo dia você colou o token no `.env` (ele funciona: a Meta respondeu
  ao meu teste de leitura) e clicou em "Enviar mensagem". A Meta mostrou "Mensagem enviada", mas o "Olá, Mundo" não
  tinha chegado no seu celular. Combinamos de você mandar "oi" para o número de teste e clicar de novo. **Me diga se
  chegou.** Esse token do painel vale por pouco tempo; para testar por mais dias criamos um permanente.
- [x] **W1. Criar a sua conta de desenvolvedor na Meta** (feito em 13/11/2026: conta, app e número de teste).
- **O WhatsApp em modo de teste ficou pronto em 13/11/2026.** O guia completo é o `docs/WHATSAPP_TESTE.md`. O que já
  funciona, testado com uma Meta de mentira: a mensagem do cliente chega na empresa certa; áudio vira texto; a Luvela
  prepara a resposta e mostra um cartão no chat, na conversa "WhatsApp · cliente final 1234"; só o seu "Enviar" manda;
  o recibo diz se a resposta saiu de verdade ou se foi simulada; e a Luvela conta as mensagens e os clientes atendidos
  no mês. O envio de verdade está **desligado** (modo simulado) até você pedir.
- **Revisão e correções (13/11/2026, à noite).** Uma equipe independente de revisão achou 24 pontos. Nenhum deixava
  uma mensagem sair sem o seu ok, mas vários atrapalhariam o uso de verdade. Todos foram corrigidos e conferidos de
  novo. Os mais importantes: se a Meta aceita uma resposta e depois avisa que não entregou, o cartão muda para "Não
  deu" e você recebe um aviso (antes ele continuava dizendo "enviada"); uma mensagem de cliente não se perde mais
  quando o banco está ocupado (a Luvela tenta de novo); a Luvela deixou de ouvir áudios longos demais e mais de 8
  áudios por conversa no dia; um cartão cuja resposta usava uma informação que você apagou não pode mais ser
  enviado. Depois vieram mais duas conferências independentes, e o que elas acharam também foi corrigido: um cartão
  feito no modo simulado nunca manda de verdade; a Luvela diz que é uma IA até o WhatsApp confirmar que uma resposta
  com essa frase foi entregue (vale de novo se o número mudar ou a mensagem falhar); o aviso "Um cliente espera sua
  resposta" não some quando o cartão fica em "Não deu", e cada mensagem nova do cliente é um aviso novo, mesmo que
  você tenha fechado o anterior no X; e o guia agora manda reiniciar as duas portas (8000 e 8010) depois de mexer no
  `.env`. O banco do seu computador foi atualizado (cópia de segurança feita antes) e a tela foi reconstruída.
- **Atenção (14/11/2026): a Meta pediu para confirmar a sua conta de desenvolvedor.** Ao abrir as configurações do
  app, apareceu "Confirmação de conta necessária: notamos uma atividade incomum nessa conta desenvolvedor", com o
  botão "Confirmar conta". Só você pode fazer essa confirmação (eu não clico em etapa de segurança). Enquanto ela
  não for feita, o teste abaixo não anda. Pode ser também o motivo de a mensagem "Olá, Mundo" nunca ter chegado. Daqui
  em diante, no painel da Meta eu só abro a página e te digo onde clicar.
- [x] **W7. O primeiro teste ao vivo com o seu celular: feito em 14/11/2026.** O que ficou provado, com a Meta de
  verdade:
  - **Receber funciona.** O seu "oi" chegou na Luvela (com a assinatura da Meta conferida), virou a conversa "WhatsApp
    · cliente final NNNN" e a Luvela preparou a resposta em uns 9 segundos. O cartão esperou o seu "Enviar".
  - **O modo simulado funciona:** o recibo disse "Modo simulado: a resposta não saiu de verdade".
  - **O envio de verdade sai da Luvela e a Meta aceita**, mas ela **não entregou** no seu celular (código 130497). O
    cartão mudou sozinho para "Não deu: a resposta não foi entregue pelo WhatsApp. Responda pelo celular." e o aviso
    "Um cliente espera sua resposta" continuou no Início. Ou seja: a Luvela não disse que entregou o que não entregou.
  - **Por que a Meta não entrega (ela mesma respondeu):** o cadastro da sua empresa na Meta está **bloqueado para
    envio**: faltam Razão social, País e Site nas informações da empresa, e a empresa não está verificada. A conta de
    teste também está sem forma de pagamento, o que só bloqueia conversas que a empresa começa (não respostas). É o
    mesmo motivo de o "Olá, Mundo" de 13/11 nunca ter chegado.
  - **O que travou no caminho e ficou anotado em `docs/WHATSAPP_TESTE.md`:** em app novo, a conta de teste não avisa
    o nosso app até eu fazer uma segunda inscrição pela API; e o token do painel dura só cerca de uma hora e meia.
  - **Um defeito que o teste mostrou e já foi corrigido:** a resposta se apresentava duas vezes (a frase obrigatória
    e a IA de novo). Agora a IA é avisada de que a frase já vai na frente; no teste seguinte saiu uma apresentação só.
  - **Áudio funciona.** O seu áudio de teste chegou, virou texto em cerca de 1 segundo e o cartão nasceu uns 20
    segundos depois de a Meta avisar. Detalhe para acertar: o transcritor escreveu "1 áudio" onde você disse "um
    áudio".
  - **Como ficou no fim do teste:** envio de volta no modo simulado, túnel fechado, endereço do túnel removido da Meta
    e a porta só da Meta parada. Para repetir, o roteiro curto está na seção 9 de `docs/WHATSAPP_TESTE.md`.
- [ ] **W8. Destravar o envio de verdade na Meta** (a sua parte; eu abro as telas):
  1. [x] **Dados da empresa: feito por você em 14/11.** Razão social, endereço no Brasil e site preenchidos. A Meta
     passou a empresa de "bloqueada" para "limitada" (o normal de empresa não verificada). Mesmo assim o segundo envio
     de verdade foi recusado com o mesmo código (130497): para empresa nova e não verificada, mandando pelo número de
     teste (que é americano), a Meta não entrega para celulares do Brasil.
  2. [ ] **No dia do CNPJ: pedir a verificação da empresa na Meta.** Em Meta Business Suite > Configurações > Central
     de Segurança, a Luvela já aparece como **"Qualificada para verificação"**, com o botão "Iniciar verificação". Ela
     pede documentos da empresa (o CNPJ), então não adianta começar antes. Na hora, troque a razão social pelo nome
     exato do CNPJ. Depois da verificação repetimos o teste de envio.
  3. [ ] **Confirmar o e-mail de contato do portfólio:** em Informações da empresa ele aparece como "Confirmação
     pendente". É só clicar no link que a Meta mandou para a sua caixa de entrada.
  4. [ ] **Proteger a sua conta (recomendado, 5 minutos):** criar uma chave de acesso (passkey) no seu Facebook e,
     quando der, colocar um segundo administrador de confiança no portfólio: hoje, se você perder o acesso à sua
     conta, perde a empresa na Meta. Os dois avisos "Action needed" da Central de Segurança (domínio confiável e
     passkey) são conselhos de segurança: **não travam** o envio nem a verificação. No aviso da passkey, **não** use
     o "Agir" para remover usuário: o único usuário é você.
  5. [ ] **Quando formos mandar mensagem que a empresa começa** (modelos aprovados): cadastrar uma forma de pagamento
     na conta do WhatsApp. Para responder cliente dentro das 24 horas, não precisa.
- **O que ainda falta no WhatsApp (não é para agora):** conectar o número do dono com um botão; nova tentativa
  automática quando a Meta não responde; editar o rascunho antes de enviar; a tela Conversas com as conversas de
  verdade; o "SAIR" do cliente; e revisar a Privacidade e os Termos antes de qualquer cliente de verdade. Da revisão
  ficaram para antes de abrir a clientes: uma conferência de hora em hora para avisos da Meta que ficaram parados;
  desligar de vez o endereço antigo do robô de lembretes (`/webhook`); a Luvela do chat parar de dizer que o WhatsApp
  "chega em breve" para quem já tem número ligado; testar a atualização do banco no PostgreSQL; e, no PostgreSQL,
  guardar para tentar de novo um aviso de entrega que chegue antes de o envio terminar de ser gravado (no banco de
  hoje isso não acontece).
- [ ] **W2. Criar a conta de testes do Asaas** (sandbox.asaas.com) **sem gerar a chave ainda**: eu escrevo o passo a
  passo de uma chave só com as permissões necessárias. E criar uma conta de desenvolvedor no Mercado Pago. Se algum
  dos dois pedir CNPJ, me avise.
- [ ] **W3. Separar um iPhone e um Android** para testarmos a aprovação por digital ou rosto e os avisos do app.
- [ ] **W4. Perguntar a 3 a 5 donos de negócio** que você conhece por onde eles recebem hoje (Mercado Pago, Asaas,
  banco) e que sistema usam para a agenda ou a gestão. Isso decide quais conexões vêm primeiro.
- [ ] **W5. Advogado de LGPD e direito digital:** o plano mestre tem sete perguntas prontas para ele (seção 6.2).
- **No dia do CNPJ:** anotar a data de abertura, pedir a verificação da empresa na Meta e criar o Perfil da Empresa no
  Google (o Google só libera a conexão 60 dias depois de o perfil estar verificado).
- [ ] **W6. Parceiro das mensagens (para a conta única, com as mensagens inclusas):** em 13/11/2026, com o seu ok,
  mandei do seu Gmail um e-mail para o comercial da Gupshup (sales@gupshup.ai) pedindo quatro confirmações por escrito:
  mensalidade ou mínimo, recarga por Pix ou boleto, o dono continuar usando o WhatsApp no celular, e as 1.000 mensagens
  grátis da Meta. Mandei em seguida um aviso de que o site ainda não está no ar. **Quando responderem, me avise** (a
  resposta chega na sua caixa de entrada). No mesmo dia abri um chamado no suporte da **Bird**, pela sua conta de lá
  (ela aparece com o nome ArsenalFit), com cinco perguntas parecidas; a resposta chega por lá e no e-mail dessa conta.
  Nenhum parceiro assina antes do CNPJ e da aprovação da Luvela na Meta.

## Preços: o estudo de 13/11/2026 e o que você decide

> O estudo completo está em `docs/PRECOS_ESTUDO.md` (a primeira página é o resumo para decidir). Os números saem de
> `scripts/pricing_study.py`: quando um custo mudar, eu rodo de novo e as tabelas se atualizam.

- **O que ele mostra:** no preço de hoje (R$ 97 e R$ 197, ainda sem WhatsApp), um cliente Pro deixa de R$ 53 a R$ 65
  por mês e um Studio de R$ 112 a R$ 135, depois de IA, imposto e taxa de cobrança. Com uns R$ 2.000 de custos fixos
  por mês, de 24 a 29 clientes pagam as contas. Perto do mercado, os nossos preços estão baratos.
- **O cuidado maior:** desde 1/10/2026 a Meta cobra as respostas no WhatsApp acima de 1.000 por mês em cada número
  (conferi na página da Meta em 13/11). A conta da Meta precisa ficar no nome de cada cliente, nunca no nosso.
- **A Meta virou concorrente:** em 15/09/2026 ela lançou o Meta One, com um agente de IA que responde clientes, a
  partir de R$ 59 por mês (conferi no anúncio). Responder no WhatsApp sozinho não segura preço: o valor da Luvela é
  cuidar da empresa inteira (agenda, cobrança, notas, lembretes, o Cérebro) com o seu ok.
- [x] **P1. Tabela final de preços: APROVADA por você em 13/11/2026** (está no topo do `docs/PRECOS_ESTUDO.md`). Ela
  entra no site, no app e no checkout na construção; os números ainda dependem de o parceiro de mensagens confirmar as
  taxas (item W6). Uma conta só, da Luvela, pelo
  número de clientes atendidos por mês: **seu plano + mensagens para clientes = total**. As mensagens entram a preço
  de custo.
  - **Grátis**, para sempre, com o kit do MEI (DAS, teto de faturamento, declaração anual).
  - **Luvela MEI, até 100 clientes: R$ 59 + R$ 20 = R$ 79.**
  - Até 200: R$ 139. Até 300: R$ 209. Até 500: R$ 389. Até 750: R$ 539. Até 1.000: R$ 689. Até 1.500: R$ 999. Até
    2.000: R$ 1.349. Acima disso, "fale com a gente".
  - A partir do degrau de 1.500, o dono pode escolher pagar as mensagens direto no cartão da empresa dele (sai uns
    R$ 280 a R$ 430 mais barato por mês).
  - **Conteúdo** (20 carrosséis por mês) vira um extra de R$ 59.
  - **Lançamento:** os 30 primeiros ficam com o preço travado por 12 meses. O antigo "preço de fundador" e o plano
    anual saem da primeira versão.
  - **O que você decide junto:** (a) no Luvela MEI a R$ 79 a assistente tem cerca de um terço a menos de uso (umas 200
    conversas com você por mês, em vez de 300); a alternativa é R$ 89 com o uso inteiro; (b) quem passar do número
    recebe aviso, ganha 10% de folga e depois escolhe entre um pacote pequeno (250 mensagens por R$ 19) ou subir de
    degrau, sem nenhuma conversa cortada; (c) se o parceiro mais barato não confirmar as taxas, o Luvela MEI iria a
    R$ 99 com o parceiro reserva.
- [ ] **P2. Me passar os seus custos fixos de verdade** (contador, ferramentas que você já paga, advogado, servidor,
  divulgação). O estudo tem essas linhas em branco e usa exemplos no lugar.
- [ ] **P3. Quanto você precisa tirar por mês** (o pró-labore). Isso diz quantos clientes pagam você, não só as contas.
- [ ] **P4. Levar ao contador** as perguntas do fim do estudo (Simples Anexo III ou V, pró-labore, nota fiscal e os
  impostos sobre as contas em dólar).
- **Para cobrar:** o estudo indica o Asaas (menor taxa fixa; Pix, boleto e cartão; emite a nota). O Pix que se repete
  sozinho (Pix Automático) só poderia ser usado por empresa com 6 meses de CNPJ, pela regra do Banco Central citada no
  estudo; essa eu ainda não conferi na fonte.

## Decisões pequenas que esperam por você (sem pressa)

- **Conversas:** a prévia da última mensagem fica em uma linha com "…", como no WhatsApp. Prefere duas linhas?
- **Termos de Uso e Política de Privacidade:** a linha de aceite no cadastro espera esse texto. Eu preparo os
  rascunhos para o advogado (item 13).
- **Docker Desktop** (opcional): se um dia deixar instalado e aberto, eu testo a imagem do servidor uma vez. É o
  único teste que não deu para rodar aqui.
- **Duas proteções extras, para mais tarde** (precisam de mais desenvolvimento): conferir a duração exata de cada
  áudio antes de mandar para a Deepgram (fecha o último jeito de alguém fazer a Deepgram cobrar mais que o plano) e
  um link de desbloqueio por e-mail (para um ataque de senha não te trancar fora num celular novo; precisa de um
  serviço de envio de e-mail).
