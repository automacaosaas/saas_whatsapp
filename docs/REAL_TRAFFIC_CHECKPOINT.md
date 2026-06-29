# REAL_TRAFFIC_CHECKPOINT

## Estado atual do sistema

- o MVP local esta completo para o fluxo conversacional atual;
- `WHATSAPP_MOCK_MODE=true` continua sendo o padrao seguro;
- o webhook real esta preparado para validacao controlada;
- a assinatura do webhook esta preparada e pode ser ativada quando o endpoint estiver publico;
- o envio real esta preparado, mas protegido por `WHATSAPP_REAL_SEND_ENABLED`;
- o envio por template esta preparado;
- a janela de atendimento ja entra na decisao de envio;
- status callbacks da Meta ja sao observados pelo webhook;
- a fundacao de outbox para lembretes do scheduler ja existe;
- retry/backoff controlado agora roda no processo atual do scheduler;
- outbox `sending` antiga agora entra em recuperacao conservadora antes do retry normal;
- a preparacao de staging sem deploy agora esta documentada;
- o pacote de deploy staging agora esta documentado sem escolher plataforma nem executar deploy;
- o primeiro staging foi direcionado para Render, ainda sem trafego real;
- nenhum envio real foi executado nesta etapa.

## Status tecnico

- suite esperada de testes: `158 passed`;
- estado esperado do Alembic: `0005_outbound_messages (head)`;
- a migration atual mais recente e `0005_outbound_messages`.

## O que esta pronto

- criar lembrete;
- completar lembrete incompleto;
- confirmar antes de salvar;
- listar lembretes;
- cancelar por numero;
- cancelar por linguagem natural;
- desambiguar cancelamento natural;
- receber webhook;
- validar challenge em `GET /webhook`;
- validar assinatura quando ativada;
- montar envio real com trava explicita;
- decidir texto livre vs template conforme janela.
- observar status callbacks da Meta;
- persistir outbox com `idempotency_key` unico;
- marcar outbox `sent` e `failed`;
- reutilizar outbox no scheduler para evitar duplicidade.
- reagendar retry com backoff deterministico de 1, 5 e 15 minutos;
- respeitar `max_attempts` na propria outbox;
- encerrar outbox local quando o reminder associado ja estiver `cancelled` ou `sent`.
- recuperar `sending` stale sem reenviar imediatamente.

## O que ainda nao esta pronto para producao

- envio real manual validado com numero de teste;
- worker dedicado;
- lock transacional ou distribuido para multiplas instancias;
- jitter, retry policy avancada ou classificacao de erro permanente;
- correlacao completa entre status callback e outbox;
- deploy staging na plataforma escolhida;
- repositorio Git/GitHub funcional, privado e seguro antes do staging real;
- secret manager;
- monitoramento real;
- politica formal de LGPD e consentimento;
- template aprovado na Meta;
- testes reais com numero de teste;
- fallback por ligacao.

## Checklist antes do primeiro teste real

- confirmar numero de teste da Meta;
- configurar `.env` local sem versionar segredos;
- usar `WHATSAPP_MOCK_MODE=false` apenas no teste controlado;
- usar `WHATSAPP_REAL_SEND_ENABLED=true` apenas durante a janela do teste;
- configurar token real somente localmente;
- configurar `WHATSAPP_PHONE_NUMBER_ID`;
- configurar `WHATSAPP_APP_SECRET`;
- ativar assinatura se o endpoint estiver publico;
- confirmar o webhook com `GET /webhook`;
- confirmar template aprovado se o envio puder ocorrer fora da janela;
- usar apenas destinatario autorizado ou numero de teste;
- revisar logs para garantir que token e secret nao aparecem;
- voltar para o modo seguro depois do teste.

## Proximas frentes separadas

### WhatsApp Real

- WhatsApp Real 5A - Outbox/retry foundation;
- WhatsApp Real 5B - Retry worker e backoff;
- WhatsApp Real 5C - Correlacionar status callbacks com outbox;
- WhatsApp Real 6A - Preparacao de staging sem deploy;
- WhatsApp Real 6B - Pacote de deploy staging;
- WhatsApp Real 6C - Deploy staging no Render;
- WhatsApp Real 7 - Primeiro teste real controlado.

### Voice

- Voice 1 - Modelagem de canal de entrega.

### IA

- IA 0 - Planejamento de parser com IA.

### LGPD e Produto

- LGPD 0 - Consentimento e politica de dados.

## Recomendacao

- nao iniciar trafego real antes de callbacks, checklist de ambiente e credenciais seguras;
- nao implementar outbox antes de entender o fluxo de callbacks e status;
- nao implementar voz antes de estabilizar WhatsApp real;
- manter modo mock como padrao.

## Atualizacao de capacidade - Status callbacks

- o webhook agora esta preparado para receber callbacks de status da Meta;
- a capacidade foi adicionada para observabilidade, sem retry e sem trafego real automatico;
- a recomendacao continua sendo nao iniciar trafego real enquanto callbacks ainda nao forem validados manualmente em ambiente controlado.


## Atualizacao de capacidade - Outbox foundation

- a fundacao de outbox para lembretes do scheduler passa a existir nesta fase;
- a capacidade abriu a base para retry futuro sem alterar o fluxo imediato do webhook;
- a recomendacao continua sendo nao iniciar trafego real sem staging controlado.

## Checkpoint pos-outbox

- o estado esperado do banco local agora e `0005_outbound_messages (head)`;
- o scheduler ja cria ou reutiliza outbox persistente para lembretes vencidos;
- o `idempotency_key` atual do scheduler segue o formato `reminder:{reminder_id}:due`;
- trafego real continua nao recomendado ate existir staging controlado e validacao manual.

## Atualizacao de capacidade - Retry/backoff controlado

- o scheduler agora tambem processa retries elegiveis da outbox no mesmo processo;
- o retry usa backoff deterministico de 1, 5 e 15 minutos;
- o fluxo para automaticamente quando `attempt_count >= max_attempts`;
- `sent`, `sending` e `cancelled` continuam fora de reenvio;
- reminders `cancelled` ou `sent` encerram a outbox localmente sem novo envio;
- trafego real continua nao recomendado sem staging, lock de concorrencia e validacao manual controlada.

## Atualizacao de capacidade - Recuperacao conservadora de `sending`

- outbox `sending` antiga agora pode ser reclassificada para `failed` de forma conservadora;
- a recuperacao usa `OUTBOX_SENDING_STALE_AFTER_MINUTES`, com padrao `15`;
- a rotina nao reenvia nada diretamente;
- o retry posterior continua respeitando backoff e `max_attempts`;
- ainda existe risco de duplicidade se o provider tiver aceitado o envio antes da queda do processo.

## Atualizacao de capacidade - Correlacao callback ↔ outbox

- status callbacks agora tentam localizar a outbox por `provider_message_id`;
- `delivery_status` e `status_history` passam a ser atualizados na `OutboundMessage`;
- callbacks orfaos continuam sendo registrados sem criar outbox nova;
- callbacks fora de ordem nao regridem `delivery_status`;
- trafego real continua nao recomendado sem staging, secret manager e validacao manual controlada.

## Atualizacao de capacidade - Preparacao de staging sem deploy

- staging agora tem guia proprio com variaveis obrigatorias, validacao, seguranca e rollback;
- a recomendacao continua sendo manter `WHATSAPP_REAL_SEND_ENABLED=false` por padrao;
- assinatura obrigatoria em URL publica passa a ser requisito explicito de staging;
- trafego real continua bloqueado ate uma janela manual controlada.

## Atualizacao de capacidade - Pacote de deploy staging

- o projeto agora tem um guia separado para deploy staging com requisitos comuns, variaveis, health check e rollback;
- nenhuma plataforma foi escolhida automaticamente nesta etapa;
- nenhum deploy real, segredo real ou trafego real foi executado;
- o estado esperado do schema continua `0005_outbound_messages (head)`.

## Atualizacao de capacidade - Preparacao de Git e segredos

- o projeto agora tem guia proprio para Git/GitHub seguro antes do staging;
- `.env.example` continua versionavel e sem credenciais reais;
- `.gitignore` cobre `.env`, bancos locais, backups, caches, logs e ambiente virtual;
- o repositorio GitHub privado ja esta conectado e a branch `main` rastreia `origin/main`.

## Atualizacao de capacidade - Deploy staging no Render

- Render foi escolhido como primeiro provider de staging;
- o runtime recomendado e Python nativo;
- o start command recomendado roda `alembic upgrade head` antes de `uvicorn app.main:app`;
- `WHATSAPP_REAL_SEND_ENABLED=false` permanece obrigatorio por padrao;
- nenhum teste real com numero da Meta foi executado nesta fase.
