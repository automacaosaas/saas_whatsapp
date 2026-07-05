# AI_AUTOMATION_ARCHITECTURE

## Objetivo

Este documento define a arquitetura conceitual futura para automacoes guiadas por IA.

A regra central e manter a IA desacoplada do envio real: a IA interpreta e planeja; o motor de automacao executa, registra e controla.

## Camadas

### Interface / Chat de comando

Canal onde recepcao, operador, dono do negocio ou usuario descreve uma regra em linguagem natural.

Exemplos:

- WhatsApp;
- painel futuro;
- chat administrativo;
- API interna.

### AI Intent Layer

Interpreta o comando natural e extrai intencao, entidades, restricoes e riscos.

Responsabilidades:

- identificar objetivo operacional;
- detectar destinatarios implicitos;
- identificar regras temporais;
- sinalizar ambiguidades;
- recusar ou pedir confirmacao quando houver risco.

### Automation Planning Layer

Transforma a intencao em plano estruturado.

Responsabilidades:

- propor eventos, regras e templates;
- gerar plano em modo draft;
- destacar efeitos esperados;
- exigir confirmacao humana antes de ativar automacoes criticas.

### Event Engine

Gerencia eventos, destinatarios e regras de notificacao.

Responsabilidades:

- representar compromissos, consultas, retornos e tarefas;
- ligar evento a contatos e workspaces;
- gerar jobs de notificacao;
- manter compatibilidade com o fluxo pessoal atual.

### CRM Memory

Mantem contexto operacional do contato.

Responsabilidades:

- status atual;
- historico relevante;
- preferencias de canal;
- consentimento;
- pendencias e ultimo evento.

### Execution Engine

Executa acoes aprovadas e deterministicas.

Responsabilidades:

- disparar notificacoes;
- criar follow-ups;
- criar escalonamentos;
- atualizar status;
- evitar duplicidade;
- respeitar flags de seguranca.

### Provider Layer

Integra canais externos.

Responsabilidades:

- WhatsApp Cloud API;
- templates;
- status callbacks;
- ligacao futura;
- outros canais futuros.

### Audit / Consent Layer

Registra rastreabilidade.

Responsabilidades:

- consentimento;
- logs de decisao;
- logs de execucao;
- origem da automacao;
- revisao humana;
- trilha LGPD.

## Principios

- IA desacoplada do provider;
- motor deterministico sempre que possivel;
- automacoes em modo draft antes de ativar;
- compatibilidade com fluxo pessoal;
- compatibilidade com clinicas;
- compatibilidade futura com cuidadores;
- nenhum envio real sem flags explicitas;
- nenhuma campanha sem consentimento;
- nenhum dado sensivel sem necessidade clara.

## Relacao com entidades futuras

Entidades previstas:

- `Workspace`;
- `Contact`;
- `Event`;
- `NotificationRecipient`;
- `ReminderRule`;
- `ReminderJob`;
- `MessageTemplate`;
- `InboundMessage`;
- `ResponseIntent`;
- `EscalationRule`;
- `ConsentLog`;
- `AuditLog`.

## Fluxo conceitual

1. Usuario descreve uma regra em linguagem natural.
2. `AI Intent Layer` interpreta a intencao.
3. `Automation Planning Layer` gera um plano em draft.
4. Humano revisa e confirma quando necessario.
5. `Event Engine` cria eventos, destinatarios e regras.
6. `Execution Engine` agenda e executa acoes.
7. `Provider Layer` envia mensagens pelo canal correto.
8. `Audit / Consent Layer` registra decisao, consentimento e resultado.

## Limites nesta fase

Este documento e conceitual.

Ainda nao devem ser implementados:

- IA real;
- CRM real;
- novas tabelas;
- novo parser administrativo;
- envio real baseado em IA;
- painel;
- automacoes persistidas em banco.

