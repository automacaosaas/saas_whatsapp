# WHATSAPP_REAL_SETUP

## Objetivo

Este guia prepara o projeto `saas_whatsapp` para uma validacao futura com WhatsApp Cloud API sem ativar producao agora.

O foco desta etapa e:

- manter o MVP funcional em modo mock;
- deixar variaveis e checklist claros;
- reduzir risco de erro operacional quando a validacao real comecar.

Para preparacao especifica de staging sem deploy, consulte tambem `docs/STAGING_SETUP.md`.
Para o pacote de deploy staging, consulte tambem `docs/STAGING_DEPLOYMENT.md`.

## Diferenca entre modo mock e modo real

### Modo mock

Use `WHATSAPP_MOCK_MODE=true`.

Nesse modo:

- nenhum envio real vai para a Meta;
- o sistema retorna payload mock no `WhatsAppService`;
- o fluxo local continua util para testes de webhook, parser, confirmacao, listagem e cancelamento.

### Modo real

Use `WHATSAPP_MOCK_MODE=false`.

Nesse modo:

- o projeto espera credenciais reais da Cloud API;
- o envio usa `WHATSAPP_ACCESS_TOKEN` e `WHATSAPP_PHONE_NUMBER_ID`;
- se faltar credencial, o `WhatsAppService` falha com erro claro e nao faz fallback silencioso para mock.

## Variaveis necessarias

- `WHATSAPP_MOCK_MODE`
- `WHATSAPP_VERIFY_TOKEN`
- `WHATSAPP_ACCESS_TOKEN`
- `WHATSAPP_PHONE_NUMBER_ID`
- `WHATSAPP_API_VERSION`
- `WHATSAPP_TEMPLATE_REMINDER_NAME`
- `WHATSAPP_TEMPLATE_LANGUAGE`
- `WHATSAPP_CUSTOMER_SERVICE_WINDOW_HOURS`
- `WHATSAPP_ALLOW_FREEFORM_OUTSIDE_WINDOW`
- `APP_BASE_URL`

### Exemplo seguro para desenvolvimento local

```env
WHATSAPP_MOCK_MODE=true
WHATSAPP_VERIFY_TOKEN=change-me
WHATSAPP_ACCESS_TOKEN=
WHATSAPP_PHONE_NUMBER_ID=
WHATSAPP_API_VERSION=v20.0
WHATSAPP_TEMPLATE_REMINDER_NAME=
WHATSAPP_TEMPLATE_LANGUAGE=pt_BR
WHATSAPP_CUSTOMER_SERVICE_WINDOW_HOURS=24
WHATSAPP_ALLOW_FREEFORM_OUTSIDE_WINDOW=false
APP_BASE_URL=
```

## Janela de atendimento e templates

O projeto agora decide entre texto livre e template antes de cada envio outbound.

### Regra atual

- se houver mensagem inbound recente do mesmo usuario dentro da janela configurada, o envio segue como texto livre;
- se a janela estiver fechada e `WHATSAPP_ALLOW_FREEFORM_OUTSIDE_WINDOW=true`, o sistema ainda permite texto livre de forma explicita;
- se a janela estiver fechada e existir `WHATSAPP_TEMPLATE_REMINDER_NAME`, o sistema usa template;
- se a janela estiver fechada e nao houver template configurado, o envio falha de forma controlada.

### Fonte da janela

- a janela usa o `created_at` do log inbound mais recente em `message_logs`;
- o padrao atual e `24` horas via `WHATSAPP_CUSTOMER_SERVICE_WINDOW_HOURS`;
- o scheduler e o principal ponto afetado, porque ele pode disparar muito depois da ultima conversa.

### Template de lembrete

O fluxo atual assume um template aprovado para lembrete com nome configurado em `WHATSAPP_TEMPLATE_REMINDER_NAME`.

- o metodo `send_template_message()` envia payload Cloud API no formato `type=template`;
- o scheduler passa `components` com um parametro de corpo contendo a descricao do lembrete;
- em modo mock, nenhum request HTTP e feito e o retorno informa que o envio teria usado `message_type=template`.

## Outbox e retry controlado

- lembretes do scheduler agora passam por outbox persistente;
- o retry atual e controlado no mesmo processo do scheduler;
- o backoff local segue 1, 5 e 15 minutos, respeitando `max_attempts`;
- `sending` antiga agora entra em recuperacao conservadora via `OUTBOX_SENDING_STALE_AFTER_MINUTES`;
- `provider_message_id` da Meta agora e usado para correlacionar status callbacks com a outbox;
- callbacks podem chegar duplicados ou fora de ordem, e a correlacao local trata isso de forma conservadora;
- ainda nao existe worker dedicado, lock distribuido ou reconciliacao completa com status callbacks.

## Checklist de configuracao na Meta

1. Criar ou reutilizar um app no painel da Meta.
2. Adicionar o produto WhatsApp Business Platform.
3. Obter um `phone number id`.
4. Obter um `access token`.
5. Definir um `verify token` proprio para o webhook.
6. Configurar o webhook apontando para `https://<url-publica>/webhook`.
7. Assinar eventos de mensagens.
8. Confirmar que `GET /webhook` responde corretamente ao desafio da Meta.
9. Testar recebimento e envio com numero de teste antes de qualquer uso controlado.

## Checklist de webhook

- confirmar que a URL publica usa HTTPS;
- confirmar que o endpoint publico termina em `/webhook`;
- confirmar que `WHATSAPP_VERIFY_TOKEN` local bate com o valor configurado na Meta;
- validar `GET /webhook` antes de testar `POST /webhook`;
- registrar evidencias de teste com logs e `message_logs`.

## Rollback rapido para modo mock

Se o ambiente precisar voltar imediatamente para modo seguro:

- definir `WHATSAPP_MOCK_MODE=true`;
- definir `WHATSAPP_REAL_SEND_ENABLED=false`;
- reiniciar a aplicacao;
- validar `GET /health`;
- validar um payload mockado local.

## Relacao com o deploy de staging

Este guia cobre a preparacao funcional do canal WhatsApp real.

O guia `docs/STAGING_DEPLOYMENT.md` cobre:

- requisitos comuns de ambiente;
- ordem de migrations e startup;
- checklist de variaveis;
- anti-acidente;
- rollback operacional.

## Checklist de teste local com URL publica

### Exemplo com ngrok

1. Subir a API local:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

2. Expor a porta local:

```powershell
ngrok http 8000
```

3. Copiar a URL HTTPS publica.
4. Configurar essa URL na Meta com sufixo `/webhook`.
5. Testar `GET /webhook` com o desafio da Meta.
6. Testar recebimento de mensagem de texto com numero de teste.
7. Validar logs locais e `message_logs`.

## Como voltar para modo mock

Se algo falhar ou a validacao real terminar:

```env
WHATSAPP_MOCK_MODE=true
WHATSAPP_ACCESS_TOKEN=
WHATSAPP_PHONE_NUMBER_ID=
```

Depois reinicie a API local.

## Erros comuns

### `Invalid verify token`

- `WHATSAPP_VERIFY_TOKEN` local nao bate com a configuracao da Meta.

### Erro de credenciais ausentes

- `WHATSAPP_MOCK_MODE=false` sem `WHATSAPP_ACCESS_TOKEN` ou `WHATSAPP_PHONE_NUMBER_ID`.

### Webhook nao recebe eventos

- URL publica incorreta;
- evento de mensagens nao assinado;
- tunel publico expirou;
- HTTPS publico indisponivel.

### Envio falha mas modo mock funciona

- token invalido;
- `phone number id` incorreto;
- regra da Meta bloqueando o envio;
- janela de atendimento fechada sem template configurado;
- template nao aprovado ou incompatibilidade entre o template real e os `components` enviados.

## Riscos

- credenciais nao podem ir para Git;
- producao exige HTTPS publico;
- validacao de assinatura do webhook ainda esta pendente;
- callbacks de status ainda nao estao tratados em detalhe;
- a Meta pode aplicar rate limits e restricoes de janela;
- mensagens fora da janela podem exigir template aprovado;
- qualquer validacao real deve evitar envio indevido para usuarios reais;
- LGPD e consentimento continuam obrigatorios antes de producao.

## Assinatura do webhook

Em ambiente local, o padrao continua sendo:

```env
WHATSAPP_REQUIRE_SIGNATURE=false
WHATSAPP_APP_SECRET=
```

Em ambiente real ou staging, o recomendado passa a ser:

```env
WHATSAPP_REQUIRE_SIGNATURE=true
WHATSAPP_APP_SECRET=<secret-local-ou-secret-manager>
```

### Como funciona

- o `GET /webhook` continua validando `hub.mode`, `hub.verify_token` e `hub.challenge`;
- o `POST /webhook` usa o corpo bruto da requisicao para validar `X-Hub-Signature-256` com HMAC SHA-256;
- se a assinatura estiver ausente ou invalida quando exigida, o payload nao e processado.

### Callback URL e verify token

- configurar a callback URL publica terminando em `/webhook`;
- configurar na Meta o mesmo valor usado em `WHATSAPP_VERIFY_TOKEN`;
- testar primeiro a verificacao do `GET /webhook`.

### Se a Meta nao verificar o webhook

- revisar `WHATSAPP_VERIFY_TOKEN`;
- confirmar que a URL publica usa HTTPS;
- confirmar que a URL realmente aponta para `/webhook`;
- verificar se o challenge esta sendo devolvido exatamente como recebido.

### Se o POST real falhar por assinatura

- confirmar que `WHATSAPP_REQUIRE_SIGNATURE=true` so em ambiente preparado;
- conferir `WHATSAPP_APP_SECRET` local;
- validar se o proxy ou gateway nao altera o corpo bruto da requisicao;
- manter segredos fora do Git.

## Envio real controlado

Para validar envio real de forma segura:

```env
WHATSAPP_MOCK_MODE=false
WHATSAPP_REAL_SEND_ENABLED=true
WHATSAPP_ACCESS_TOKEN=<token-local-ou-secret-manager>
WHATSAPP_PHONE_NUMBER_ID=<phone-number-id>
WHATSAPP_API_VERSION=v20.0
WHATSAPP_TEMPLATE_REMINDER_NAME=<template-aprovado-para-lembrete>
WHATSAPP_TEMPLATE_LANGUAGE=pt_BR
WHATSAPP_CUSTOMER_SERVICE_WINDOW_HOURS=24
WHATSAPP_ALLOW_FREEFORM_OUTSIDE_WINDOW=false
```

### Checklist antes do primeiro envio

- usar ambiente local ou staging controlado;
- usar numero de teste da Meta;
- confirmar que tokens nao estao no Git;
- confirmar que logs nao exibem token;
- confirmar webhook verificado;
- confirmar assinatura ativada se o ambiente for publico;
- confirmar destinatario autorizado para teste.
- confirmar que o template configurado existe e esta aprovado na Meta.

### Como voltar ao modo seguro

```env
WHATSAPP_MOCK_MODE=true
WHATSAPP_REAL_SEND_ENABLED=false
WHATSAPP_ACCESS_TOKEN=
WHATSAPP_PHONE_NUMBER_ID=
```

### Erros comuns no envio real

- token invalido;
- `phone number id` incorreto;
- versao da API desatualizada;
- destinatario nao habilitado;
- limite da janela de atendimento sem template configurado;
- template inexistente, nao aprovado ou com components incompatÃ­veis;
- rate limit;
- erro `401`, `403`, `400` ou `500` da Meta.

### Nota sobre versao da API

O projeto continua usando `WHATSAPP_API_VERSION` configuravel. O valor em `.env.example` deve ser conferido na documentacao oficial da Meta antes de qualquer teste real.

Consulte tambem docs/REAL_TRAFFIC_CHECKPOINT.md antes do primeiro envio real.

O primeiro envio real deve ser apenas um teste controlado com numero autorizado e checklist completo.


## Status callbacks da Meta

Nesta sprint o webhook passa a reconhecer `entry[].changes[].value.statuses[]` como callbacks de status da Cloud API.

### Status observados

- `sent`;
- `delivered`;
- `read`;
- `failed`;
- status desconhecido continua sendo registrado sem quebrar o webhook.

### Como chegam no webhook

- os callbacks chegam no mesmo `POST /webhook`;
- `messages[]` continua representando inbound do usuario;
- `statuses[]` representa atualizacao de entrega de mensagem enviada pela empresa;
- se o payload trouxer ambos, o projeto processa os dois fluxos separadamente.

### O que esta fase faz

- registra callback de status para observabilidade;
- nao cria retry automatico;
- nao faz reenvio;
- nao depende de trafego real nos testes.

### Como testar manualmente

```powershell
$body = @{
  object = 'whatsapp_business_account'
  entry = @(
    @{
      changes = @(
        @{
          value = @{
            statuses = @(
              @{
                id = 'wamid-status-test-1'
                status = 'delivered'
                recipient_id = '5511999999999'
                timestamp = '1718123456'
              }
            )
          }
        }
      )
    }
  )
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/webhook' -ContentType 'application/json' -Body $body
```

### Assinatura e status callbacks

- se `WHATSAPP_REQUIRE_SIGNATURE=true`, callbacks de status seguem a mesma validacao de assinatura;
- assinatura invalida bloqueia o processamento e retorna `403`;
- callback de status nao deve ser processado com assinatura invalida.
