# VOICE_CALLS_ROADMAP

## Visao geral

O produto deve evoluir para suportar lembretes por mensagem, por ligacao ou pelos dois canais.

Nesta etapa, ligacao ainda nao faz parte do MVP funcional. O canal oficial continua sendo WhatsApp por mensagem.

A estrategia prevista e:

1. validar o conceito e os riscos;
2. simular ligacao em modo mock;
3. avaliar provedores reais;
4. integrar um provedor real apenas depois de consolidar o fluxo atual.

## Canais futuros

- `whatsapp_message`
- `phone_call`
- `whatsapp_call`
- `message_and_call`

## Opcoes tecnicas futuras

- WhatsApp Business Calling API;
- Twilio Programmable Voice;
- provedores brasileiros ou LatAm, como Zenvia, TotalVoice ou similares, sujeitos a validacao.

## Regras de produto futuras

- o usuario pode dizer `me lembre por ligacao`;
- o usuario pode dizer `me liga amanha as 8h para tomar o remedio`;
- o usuario pode escolher um canal padrao;
- ligacao deve ter fallback para mensagem se falhar;
- a chamada deve registrar status como `queued`, `calling`, `answered`, `no_answer` e `failed`;
- nenhuma chamada deve ocorrer sem consentimento explicito;
- o usuario deve conseguir desativar ligacao.

## Roadmap em micro-sprints

## Voice 0 - Roadmap e validacao conceitual

**Objetivo:** documentar canais, riscos e decisoes.  
**Status:** esta sprint.

## Voice 1 - Modelagem de canal de entrega

**Objetivo:** adicionar no futuro um campo como `delivery_channel`, sem integrar provedor real.

**Possiveis valores:**

- `whatsapp_message`
- `phone_call`
- `whatsapp_call`
- `message_and_call`

## Voice 2 - Mock de ligacao

**Objetivo:** simular chamada no scheduler sem provedor real.

**Exemplo:**

- quando o lembrete vencer e o canal for `phone_call`, registrar um mock de chamada.

## Voice 3 - Escolha de canal pelo usuario

**Objetivo:** permitir que o parser entenda frases como:

- `me lembre por ligacao`
- `me liga amanha as 8h`
- `me avisa por mensagem e ligacao`

## Voice 4 - Avaliacao de provedores

**Objetivo:** comparar WhatsApp Business Calling API, Twilio Voice e provedores brasileiros.

**Criterios:**

- custo;
- disponibilidade no Brasil;
- chamadas outbound;
- status callbacks;
- gravacao ou nao;
- privacidade;
- complexidade;
- compatibilidade com WhatsApp.

## Voice 5 - Integracao real com provedor escolhido

**Objetivo:** criar um `CallService` real.

Nao iniciar antes de validar custos, permissoes e regras operacionais.

## Voice 6 - Fallback e retry de chamadas

**Objetivo:** se a chamada falhar, enviar mensagem WhatsApp como backup.

## Voice 7 - Preferencias do usuario

**Objetivo:** permitir canal padrao por usuario:

- so mensagem;
- so ligacao;
- mensagem e ligacao.

## Riscos

- custo por ligacao;
- consentimento do usuario;
- LGPD;
- incomodo ou abuso se ligar demais;
- regras da Meta e do WhatsApp;
- disponibilidade por pais;
- necessidade de templates ou mensagens aprovadas;
- status callbacks;
- retries;
- fallback para mensagem;
- acessibilidade para idosos.

## Decisao atual

- o canal oficial do MVP continua sendo WhatsApp por mensagem;
- ligacao e um diferencial planejado;
- a implementacao so deve comecar depois de consolidar criar, listar e cancelar lembretes, e depois de validar o WhatsApp real.
