# AI_AUTOMATION_DIFFERENTIATOR

## Problema do mercado

Grande parte das plataformas de automacao por WhatsApp exige que o usuario aprenda a configurar fluxos, blocos, botoes, condicoes e ramificacoes manualmente.

Esse modelo cria atrito para pequenos negocios, clinicas e recepcoes porque:

- a equipe quer resolver uma operacao, nao aprender uma ferramenta complexa;
- fluxos manuais exigem manutencao constante;
- erros de configuracao podem gerar mensagens incorretas ou duplicadas;
- negocios pequenos raramente tem alguem dedicado a automacao.

## Diferencial do produto

O diferencial futuro do `saas_whatsapp` deve ser a automacao guiada por linguagem natural.

Em vez de montar fluxos manualmente, o usuario conversa com uma IA e descreve o resultado operacional esperado. A plataforma interpreta a intencao e transforma isso em automacoes seguras, auditaveis e controladas.

O sistema deve conseguir criar ou sugerir:

- eventos;
- lembretes;
- regras de confirmacao;
- follow-ups;
- escalonamentos;
- templates de mensagem;
- status de CRM;
- tarefas internas;
- logs e trilha de auditoria.

## Como complementa a visao atual

Visao atual:

> alguem cria um evento para alguem ser avisado.

Visao expandida:

> alguem descreve uma regra em linguagem natural, e o sistema cria eventos e automacoes para as pessoas certas serem avisadas.

A visao expandida nao substitui o MVP atual. Ela fica acima do motor de eventos e usa o fluxo pessoal como compatibilidade inicial.

## Nicho inicial

O nicho inicial continua sendo clinicas, consultorios e pequenos negocios de atendimento agendado.

Exemplos de uso:

- confirmacao de consulta;
- remarcacao;
- paciente sem resposta;
- retorno pos-atendimento;
- recuperacao de paciente sumido;
- lembrete de pagamento;
- campanha de reativacao.

## Arquitetura conceitual

Camadas principais:

- **WhatsApp/Interface:** canal onde usuarios, recepcao ou operadores conversam com o sistema.
- **Backend:** API, autenticacao futura, regras de negocio e persistencia.
- **AI Automation Layer:** interpreta linguagem natural e transforma intencao em plano.
- **Event Engine:** representa eventos, destinatarios, regras e jobs.
- **Automation Engine:** executa regras de confirmacao, follow-up e escalonamento.
- **CRM/Contact Memory:** mantem status, historico, preferencias e pendencias do contato.
- **NotificationService:** prepara mensagens e decide canal de entrega.
- **Provider Layer:** integra com WhatsApp, email, ligacao ou outro canal futuro.
- **Audit/Consent/Logs:** registra rastreabilidade, consentimento, decisao e execucao.

## Regra arquitetural importante

A IA nao deve enviar mensagem diretamente pela API da Meta.

Regras:

- a IA interpreta, planeja ou sugere;
- o motor de automacao executa;
- o banco registra estado, decisao e resultado;
- acoes criticas exigem confirmacao humana;
- envio externo passa pelo provider correto;
- tudo deve ser auditavel.

## Exemplos de comandos em linguagem natural

- `Quando alguem perguntar preco, envie a tabela e depois pergunte se quer agendar.`
- `Todo paciente que marcar consulta recebe confirmacao 24h antes.`
- `Se o paciente nao responder ate 4h antes, avise a recepcao.`
- `Crie uma campanha para clientes que nao voltam ha 30 dias.`
- `Me mostre quem pediu orcamento e nao respondeu.`
- `Todo paciente que cancelar deve entrar em uma lista de remarcacao.`

## CRM inteligente futuro

Estados futuros possiveis:

- novo lead;
- paciente agendado;
- aguardando confirmacao;
- confirmado;
- pediu remarcacao;
- cancelou;
- nao respondeu;
- cliente ou paciente perdido;
- retorno pendente;
- pagamento pendente.

## Memoria do contato

A memoria do contato deve evoluir de forma incremental e controlada.

Dados futuros possiveis:

- historico de conversas;
- ultima interacao;
- ultimo evento;
- status atual;
- interesses;
- pendencias;
- consentimento;
- preferencias de canal.

## Limites e seguranca

Principios obrigatorios:

- nao automatizar tudo sem confirmacao;
- nao enviar campanhas sem consentimento;
- nao inferir dados sensiveis sem necessidade;
- respeitar LGPD;
- manter logs;
- permitir revisao humana;
- evitar spam;
- manter `WHATSAPP_REAL_SEND_ENABLED=false` ate sprint especifica.

## Roadmap futuro

- AI Strategy 0 - documentacao estrategica;
- AI Automation 1 - especificacao declarativa de automacao;
- AI Automation 2 - parser de comandos administrativos;
- AI Automation 3 - criacao de automacoes em modo draft;
- AI Automation 4 - confirmacao humana antes de ativar;
- AI CRM 1 - Contact Memory foundation;
- AI CRM 2 - classificacao simples de status;
- AI CRM 3 - resumo diario;
- AI CRM 4 - campanhas inteligentes;
- AI CRM 5 - dashboard com metricas geradas por IA.

