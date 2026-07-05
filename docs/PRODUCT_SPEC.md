# PRODUCT_SPEC

## Nome do projeto

`saas_whatsapp`

## Proposta do produto

O produto Ã© um assistente de lembretes pelo WhatsApp. A ideia Ã© permitir que uma pessoa envie uma mensagem simples, como se estivesse falando com alguÃ©m, e receba um lembrete no dia e horÃ¡rio certos.

## PÃºblico-alvo

- pessoas mais velhas que jÃ¡ usam WhatsApp no dia a dia;
- usuÃ¡rios com baixa familiaridade com aplicativos de agenda;
- familiares e cuidadores que querem um canal simples para lembretes;
- qualquer pessoa que prefira mandar mensagem em vez de configurar um app complexo.

## Problema que resolve

Hoje muita gente esquece remÃ©dios, contas, consultas e tarefas simples porque:

- nÃ£o usa agenda digital;
- acha apps de produtividade complicados;
- jÃ¡ estÃ¡ acostumada a usar sÃ³ o WhatsApp.

O `saas_whatsapp` tenta resolver isso usando um canal que o usuÃ¡rio jÃ¡ conhece.

## Fluxo principal do usuÃ¡rio

1. O usuÃ¡rio envia uma mensagem no WhatsApp.
2. O sistema interpreta a mensagem.
3. Se a mensagem estiver incompleta, o bot pede mais detalhes.
4. Se a mensagem estiver clara, o sistema salva o lembrete.
5. O usuÃ¡rio recebe uma confirmaÃ§Ã£o.
6. No horÃ¡rio agendado, o bot envia o lembrete.

## Exemplos de mensagens que o usuÃ¡rio pode enviar

- `Me lembre amanhÃ£ Ã s 9h de tomar o remÃ©dio`
- `Hoje Ã s 18h pagar conta`
- `Tenho consulta mÃ©dica segunda Ã s 14h`
- `Me avise dia 10 Ã s 8h para pagar a conta de luz`
- `Me lembre de ligar para minha filha`

## Resposta esperada do bot

### Quando o lembrete foi entendido

Exemplo:

`Combinado. Vou te lembrar em 28/06/2026 Ã s 09:00 de: tomar o remÃ©dio.`

### Quando falta informaÃ§Ã£o

Exemplos:

- `Claro. Qual horÃ¡rio vocÃª quer que eu te lembre?`
- `Claro. Para qual dia devo marcar esse lembrete?`
- `Claro. O que vocÃª quer que eu te lembre?`

### Quando chegar a hora

Exemplo:

`OlÃ¡! Passando para lembrar: tomar o remÃ©dio.`

## Funcionalidades do MVP

- endpoint de saÃºde da aplicaÃ§Ã£o;
- verificaÃ§Ã£o do webhook da Meta;
- recebimento de mensagem de texto via webhook;
- parser simples em portuguÃªs para alguns formatos;
- criaÃ§Ã£o de usuÃ¡rio no banco;
- criaÃ§Ã£o de lembrete no banco;
- registro de logs inbound/outbound;
- confirmaÃ§Ã£o por texto;
- scheduler para processar lembretes vencidos;
- integraÃ§Ã£o com WhatsApp em modo mock ou via Cloud API.

## Funcionalidades futuras

- confirmaÃ§Ã£o antes de salvar quando houver ambiguidade;
- fluxo conversacional com memÃ³ria de contexto;
- listar lembretes;
- cancelar/apagar lembretes;
- suporte a lembretes recorrentes;
- transcriÃ§Ã£o de Ã¡udio;
- OCR de imagem;
- webhook com validaÃ§Ã£o de assinatura;
- integraÃ§Ã£o real de produÃ§Ã£o com observabilidade e retries;
- exclusÃ£o de dados e fluxos de LGPD.

## LimitaÃ§Ãµes atuais

- o parser cobre apenas alguns padrÃµes bÃ¡sicos;
- o MVP nÃ£o mantÃ©m contexto entre vÃ¡rias mensagens do mesmo usuÃ¡rio;
- o bot ainda nÃ£o lista nem cancela lembretes;
- Ã¡udio e imagem ainda nÃ£o foram implementados;
- o scheduler roda dentro do mesmo processo da API;
- o modo mais seguro para produÃ§Ã£o ainda nÃ£o estÃ¡ pronto;
- a maior parte da validaÃ§Ã£o atual usa fluxo mock, nÃ£o nÃºmero real da Meta.

## Catálogo de linguagem real do usuário

### Frases que o parser atual já entende melhor

- `Me lembre amanhã às 9h de tomar o remédio`
- `Hoje às 18h pagar conta de luz`
- `Tenho consulta segunda às 14h`
- `Me avise dia 10 às 8h para pagar a conta`
- `Quarta às 7h exame de sangue`

### Frases reais que ainda servem como backlog

- `Me lembra amanhã cedo de tomar remédio`
- `Me avisa hoje à noite`
- `Daqui a duas horas me lembra de beber água`
- `Depois do almoço me lembra do remédio`
- `Me lembra disso amanhã`
- `Quais são meus lembretes?`
- `Cancela o lembrete do remédio`

Esses exemplos refletem o jeito real como o usuário fala e orientam as próximas sprints de parser, confirmação e múltiplos turnos.

## Atualização Sprint 2.2 — Confirmação antes de salvar

Agora o produto não salva imediatamente um lembrete claro. O fluxo padrão passou a ser:

1. entender a frase;
2. criar um lembrete pendente com expiração curta;
3. perguntar `Posso salvar? Responda sim ou não.`;
4. salvar de fato apenas após confirmação positiva.

Respostas simples aceitas nesta sprint:

- confirmação: `sim`, `s`, `pode`, `isso`, `confirmo`, `ok`;
- negação: `não`, `nao`, `n`, `cancela`, `cancelar`, `não precisa`.


## Atualizacao Sprint 2.3 - Conversa curta para completar o lembrete

O MVP agora consegue manter um lembrete pendente por usuario e completar o que falta em turnos simples.

### Exemplos agora suportados

- `Me lembre de tomar o remedio` -> bot pergunta dia e horario.
- `Tenho consulta amanha` -> bot pergunta o horario.
- `Me lembre as 9h de tomar o remedio` -> bot pergunta o dia.
- resposta complementar valida -> bot pergunta confirmacao final.
- `sim` salva.
- `nao` cancela.


## Atualizacao Sprint 2.3.1 - Complemento mais seguro

Quando existe um pendente incompleto, a proxima mensagem do usuario passa a ser tratada primeiro como tentativa de completar o que falta.

### Regras novas

- se a resposta traz exatamente o campo faltante, o pendente e atualizado;
- se a resposta nao traz o campo faltante, o bot nao cria novo lembrete automaticamente;
- se a resposta comeca com intencao forte de novo lembrete, o pendente anterior pode ser substituido;
- em caso ambiguo, o bot prefere manter o pendente atual e pedir de novo a informacao faltante.


## Atualizacao Sprint 2.3.2 - Confirmacao mais previsivel

Quando o lembrete ja esta em `awaiting_confirmation`, respostas ambiguas nao salvam nem cancelam.

### Regras novas

- respostas positivas curtas continuam confirmando;
- respostas negativas curtas continuam cancelando;
- resposta ambigua repete a orientacao de `sim` ou `nao`;
- tentativa de editar durante confirmacao recebe fallback explicito;
- novo lembrete claro continua podendo substituir o pendente anterior.


## Atualizacao Sprint 2.4 - Listar lembretes

O MVP agora responde a pedidos simples de listagem de lembretes ja salvos.

### Comportamento

- lista apenas `Reminder` definitivos com status `scheduled` e data futura;
- ordena por `remind_at` crescente;
- limita a resposta aos 10 proximos lembretes;
- nao mostra IDs internos;
- se nao houver lembretes futuros, responde com mensagem clara;
- `PendingReminder` nao entra na listagem.


## Atualizacao Sprint 2.5 - Cancelar lembrete salvo

O MVP agora permite cancelar um lembrete futuro salvo usando o numero da ultima listagem recente.

### Regras novas

- cancelamento funciona por numero da ultima lista exibida;
- o lembrete nao e apagado fisicamente, apenas muda para `cancelled`;
- so cancela lembretes `scheduled`;
- se nao houver listagem recente, o bot pede para listar primeiro.

## Atualizacao Voice 0 - Ligacao como diferencial futuro

O MVP atual continua centrado em mensagens de WhatsApp. Ligacao passa a existir apenas como direcao formal de produto e roadmap.

### Posicionamento atual

- o canal funcional do MVP atual e `whatsapp_message`;
- ligacao ainda nao esta implementada;
- primeiro o produto consolida mensagem, confirmacao, listagem e cancelamento;
- depois valida mock de ligacao e provedor real.

### Diferencial futuro

O produto deve permitir que o usuario escolha receber lembretes por:

- mensagem;
- ligacao;
- WhatsApp calling, se houver suporte viavel;
- mensagem e ligacao.

### Exemplos futuros de linguagem do usuario

- `me liga amanha as 8h para tomar o remedio`
- `me lembre por ligacao da consulta`
- `me avisa por mensagem e ligacao`

### Regra de produto prevista

- nenhuma ligacao deve ocorrer sem consentimento explicito;
- ligacao deve ter fallback para mensagem se falhar;
- o usuario deve poder desativar o canal de ligacao.

## Atualizacao Sprint 2.6 - Cancelamento natural conservador

O MVP agora aceita cancelamento por linguagem natural simples sem depender sempre do numero da listagem.

### Regras novas

- se existir exatamente 1 lembrete futuro `scheduled` com correspondencia forte pelo termo informado, o lembrete e cancelado;
- se nao existir correspondencia, nada e cancelado;
- se existir mais de 1 correspondencia, nada e cancelado e o usuario e orientado a pedir `meus lembretes` e cancelar por numero;
- o cancelamento continua restrito ao proprio usuario;
- lembretes `sent`, `failed` e `cancelled` ficam fora da busca.

### Exemplos agora suportados

- `cancela o lembrete do remedio`
- `cancela o remedio`
- `cancelar remedio`
- `apaga a consulta`
- `remove conta de luz`
- `excluir consulta`
- `nao precisa mais me lembrar do remedio`

## Atualizacao Sprint 2.7 - Desambiguacao de cancelamento natural

Quando o cancelamento natural encontra mais de 1 lembrete futuro parecido, o bot agora mostra uma lista numerada de candidatos e espera a escolha do usuario.

### Regras novas

- multiplos matches nao cancelam automaticamente;
- o bot mostra ate 5 candidatos mais proximos;
- a escolha pode ser feita por numero simples, como `1`, `o 1`, `numero 1` ou `primeiro`;
- a sessao de escolha expira em 30 minutos;
- se o numero for invalido, nada e cancelado;
- se o lembrete deixar de estar `scheduled`, nada e cancelado.

## Atualizacao Domain 0 - Visao de eventos

A nova visao estrategica do produto e: "alguem cria um evento para alguem ser avisado".

Essa visao amplia o MVP atual sem descartar o fluxo pessoal. O produto deve evoluir de lembrete individual para uma camada de eventos, destinatarios, regras de notificacao, status de resposta e escalacao.

### Uso pessoal

- usuario cria lembrete para si mesmo;
- continua sendo o fluxo do MVP atual;
- futuramente se encaixa como `Workspace personal`, `Contact self`, `Event personal_reminder` e `NotificationRecipient target`.

### Uso clinica

- recepcao ou empresa cria evento para paciente/cliente;
- paciente recebe lembrete;
- paciente confirma, cancela ou pede remarcacao;
- equipe acompanha status;
- recepcao pode ser avisada se nao houver resposta.

### Uso cuidador/familia

- responsavel cria evento para outra pessoa;
- pessoa recebe lembrete;
- cuidador ou familiar pode ser avisado se nao houver resposta.

### Nicho inicial recomendado

O nicho inicial recomendado e clinicas, consultorios e pequenos negocios de atendimento agendado.

Tese do produto:

- a recepcao cria o compromisso;
- o paciente recebe aviso pelo WhatsApp;
- o paciente pode confirmar, cancelar ou pedir remarcacao;
- a equipe acompanha status;
- se nao houver resposta, a recepcao pode ser avisada.

### MVP atual

O MVP atual continua centrado no lembrete pessoal pelo WhatsApp. Ele ja cobre criacao com confirmacao, multiplos turnos, listagem, cancelamento, scheduler, outbox, retry/backoff e preparacao para WhatsApp real.

### Evolucao futura

A evolucao futura deve introduzir `Workspace`, `Contact`, `Event`, `NotificationRecipient`, `ReminderRule`, `ReminderJob`, `EscalationRule`, `AuditLog` e `ConsentLog` em paralelo ao fluxo atual, preservando compatibilidade com `Reminder` ate o novo modelo estar validado.

## AI-guided automation as differentiator

O diferencial estrategico futuro do produto e permitir que usuarios criem automacoes em linguagem natural, sem precisar montar fluxos, blocos, botoes e condicoes manualmente.

Exemplo:

`Todo paciente que marcar consulta deve receber confirmacao 24 horas antes. Se nao responder ate 4 horas antes, avise a recepcao.`

No futuro, essa frase deve virar um plano controlado envolvendo `Event`, `ReminderRule`, `NotificationRecipient`, `EscalationRule`, `MessageTemplate`, status de CRM e logs.

Essa visao expande a frase central do produto:

- visao atual: `alguem cria um evento para alguem ser avisado`;
- visao expandida: `alguem descreve uma regra em linguagem natural, e o sistema cria eventos e automacoes para as pessoas certas serem avisadas`.

Regra importante: a IA nao envia mensagem diretamente pela Meta. A IA interpreta ou planeja; o motor de automacao executa, registra, controla consentimento e usa o provider correto.
