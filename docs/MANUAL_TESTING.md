# MANUAL_TESTING

## Objetivo

Este guia valida manualmente o fluxo de confirmação introduzido na Sprint 2.2.

## Pré-requisitos

- `.env` configurado
- `WHATSAPP_MOCK_MODE=true` para teste local
- banco local acessível

## 1. Aplicar migrations

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

## 2. Subir a API localmente

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

API esperada em `http://127.0.0.1:8000`.

## 3. Mensagem inicial clara

Payload PowerShell:

```powershell
$body = @{
  object = "whatsapp_business_account"
  entry = @(
    @{
      changes = @(
        @{
          value = @{
            contacts = @(
              @{
                wa_id = "5511999999999"
                profile = @{ name = "Maria" }
              }
            )
            messages = @(
              @{
                id = "wamid-manual-001"
                from = "5511999999999"
                type = "text"
                text = @{ body = "Me lembre amanhã cedo de tomar o remédio" }
              }
            )
          }
        }
      )
    }
  )
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/webhook" -ContentType "application/json" -Body $body
```

Resposta HTTP esperada:

```json
{
  "status": "processed",
  "handled": 1,
  "duplicates": 0,
  "ignored": 0,
  "errors": 0
}
```

Comportamento esperado:

- cria `PendingReminder`
- não cria `Reminder`
- grava outbound perguntando confirmação

Mensagem outbound esperada:

`Entendi. Você quer que eu te lembre amanhã às 08:00 de tomar o remédio. Posso salvar? Responda sim ou não.`

## 4. Resposta positiva `sim`

Payload PowerShell:

```powershell
$body = @{
  object = "whatsapp_business_account"
  entry = @(
    @{
      changes = @(
        @{
          value = @{
            contacts = @(
              @{
                wa_id = "5511999999999"
                profile = @{ name = "Maria" }
              }
            )
            messages = @(
              @{
                id = "wamid-manual-002"
                from = "5511999999999"
                type = "text"
                text = @{ body = "sim" }
              }
            )
          }
        }
      )
    }
  )
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/webhook" -ContentType "application/json" -Body $body
```

Comportamento esperado:

- cria `Reminder` definitivo
- marca `PendingReminder` como `confirmed`
- gera outbound final de confirmação

Mensagem outbound esperada:

`Combinado. Vou te lembrar amanhã às 08:00 de tomar o remédio.`

## 5. Resposta negativa `não`

Refaça o passo 3 com novo `id` e depois envie:

```powershell
$body = @{
  object = "whatsapp_business_account"
  entry = @(
    @{
      changes = @(
        @{
          value = @{
            contacts = @(
              @{
                wa_id = "5511999999999"
                profile = @{ name = "Maria" }
              }
            )
            messages = @(
              @{
                id = "wamid-manual-003"
                from = "5511999999999"
                type = "text"
                text = @{ body = "não" }
              }
            )
          }
        }
      )
    }
  )
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/webhook" -ContentType "application/json" -Body $body
```

Comportamento esperado:

- não cria `Reminder`
- marca o `PendingReminder` como `cancelled`
- responde com outbound:

`Tudo bem, não salvei esse lembrete.`

## 6. Teste `sim` sem pendente

Envie `sim` sem antes criar um pendente ativo:

```powershell
$body = @{
  object = "whatsapp_business_account"
  entry = @(
    @{
      changes = @(
        @{
          value = @{
            contacts = @(
              @{
                wa_id = "5511999999999"
                profile = @{ name = "Maria" }
              }
            )
            messages = @(
              @{
                id = "wamid-manual-004"
                from = "5511999999999"
                type = "text"
                text = @{ body = "sim" }
              }
            )
          }
        }
      )
    }
  )
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/webhook" -ContentType "application/json" -Body $body
```

Comportamento esperado:

- não cria `Reminder`
- responde:

`Não há lembrete aguardando confirmação no momento.`

## 7. Teste de payload duplicado

Reenvie exatamente o mesmo payload do passo 3 com o mesmo `id` `wamid-manual-001`.

Comportamento esperado:

- resposta HTTP `200`
- `duplicates` incrementado
- não cria segundo `PendingReminder`
- não gera segundo outbound

## 8. Como inspecionar o banco local

### Ver reminders

```powershell
@'
import sqlite3
conn = sqlite3.connect('app.db')
print(conn.execute("select id, description, status, remind_at from reminders order by id").fetchall())
conn.close()
'@ | .\.venv\Scripts\python.exe -
```

### Ver pending reminders

```powershell
@'
import sqlite3
conn = sqlite3.connect('app.db')
print(conn.execute("select id, user_id, description, status, expires_at from pending_reminders order by id").fetchall())
conn.close()
'@ | .\.venv\Scripts\python.exe -
```

### Ver logs outbound

```powershell
@'
import sqlite3
conn = sqlite3.connect('app.db')
print(conn.execute("select id, direction, content from message_logs where direction='outbound' order by id").fetchall())
conn.close()
'@ | .\.venv\Scripts\python.exe -
```

## 9. Rodar testes automatizados

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## 10. Confirmar revisão Alembic atual

```powershell
.\.venv\Scripts\python.exe -m alembic current
```

## Observações

- este guia não altera o parser nem o scheduler
- o modo mock é suficiente para validar o fluxo de confirmação
- payload duplicado deve continuar sendo ignorado por `whatsapp_message_id`


## 11. Fluxo manual de multiplos turnos

### Caso A - falta data e horario

1. envie `Me lembre de tomar o remedio`;
2. espere a pergunta `Qual dia e horario...`;
3. envie novo payload com `amanha as 8h`;
4. espere a pergunta de confirmacao;
5. envie `sim`;
6. confirme no banco que so agora existe `Reminder`.

### Caso B - falta so horario

1. envie `Tenho consulta amanha`;
2. espere a pergunta de horario;
3. envie `as 14h`;
4. confirme que o bot pergunta `Posso salvar?`.

### Caso C - falta so data

1. envie `Me lembre as 9h de tomar o remedio`;
2. espere a pergunta de data;
3. envie `amanha`;
4. confirme que o bot pergunta `Posso salvar?`.

### Caso D - `sim` com pendente incompleto

- envie `sim` antes de completar o pendente;
- resultado esperado: nenhum `Reminder` novo e mensagem informando que ainda falta informacao.

### Caso E - pendente expirado

- crie um pendente e ajuste `expires_at` no banco para o passado;
- envie o complemento;
- resultado esperado: resposta `Esse lembrete expirou. Pode me enviar de novo?`.


## 12. Validacao manual de ambiguidade

### Pendente esperando horario

1. envie `Tenho consulta amanha`;
2. confirme que o bot pede horario;
3. envie `no medico`;
4. resultado esperado: nenhum novo `Reminder`, nenhum novo `PendingReminder` e nova mensagem pedindo horario.

### Pendente esperando data

1. envie `Me lembre as 9h de tomar o remedio`;
2. confirme que o bot pede data;
3. envie `tomar o remedio`;
4. resultado esperado: o pendente continua ativo e o bot pede a data novamente.

### Novo lembrete claro durante pendente incompleto

1. crie um pendente incompleto com `Me lembre de tomar o remedio`;
2. envie `me lembre sexta as 9h de pagar conta`;
3. resultado esperado: o pendente anterior vira `cancelled` e um novo pendente entra em `awaiting_confirmation`.


## 13. Validacao manual de `awaiting_confirmation`

### Resposta ambigua

1. envie um lembrete claro;
2. espere a pergunta `Posso salvar?`;
3. responda `talvez`;
4. resultado esperado: nenhum `Reminder`, pendente continua ativo e o bot responde `Responda sim para salvar ou nao para cancelar`.

### Resposta positiva alternativa

- responda `beleza` ou `ta bom`;
- resultado esperado: cria `Reminder` e marca o pendente como `confirmed`.

### Resposta negativa alternativa

- responda `deixa pra la`;
- resultado esperado: nao cria `Reminder` e marca o pendente como `cancelled`.

### Tentativa de edicao

- responda `muda para 9h`;
- resultado esperado: o pendente nao muda e o bot informa que ainda nao consegue editar.


## 14. Checkpoint end-to-end do MVP conversacional

Use esta secao como checklist final do estado atual do MVP em modo mock.

### Fluxo A - lembrete claro

1. envie `Me lembre amanha cedo de tomar o remedio`;
2. resultado esperado: cria `PendingReminder`, nao cria `Reminder` direto e pergunta confirmacao;
3. envie `sim`;
4. resultado esperado: cria `Reminder` e marca o pendente como `confirmed`.

### Fluxo B - lembrete incompleto sem data/hora

1. envie `Me lembre de tomar o remedio`;
2. resultado esperado: pergunta dia e horario;
3. envie `amanha as 8h`;
4. resultado esperado: pede confirmacao;
5. envie `sim`;
6. resultado esperado: cria `Reminder`.

### Fluxo C - falta so horario

1. envie `Tenho consulta amanha`;
2. resultado esperado: pergunta horario;
3. envie `as 14h`;
4. resultado esperado: pede confirmacao;
5. envie `sim`;
6. resultado esperado: cria `Reminder`.

### Fluxo D - confirmacao negativa

1. crie qualquer pendente valido;
2. envie `nao`;
3. resultado esperado: `PendingReminder` vira `cancelled` e nenhum `Reminder` e criado.

### Fluxo E - resposta ambigua em confirmacao

1. crie um pendente completo;
2. envie `talvez`;
3. resultado esperado: nao cria `Reminder`, nao cancela o pendente e responde para usar `sim` ou `nao`.

### Fluxo F - duplicidade

1. envie o mesmo payload duas vezes com o mesmo `whatsapp_message_id`;
2. resultado esperado: nao duplica `PendingReminder`, `Reminder` nem outbound;
3. a resposta continua `200` e incrementa `duplicates`.

### Fluxo G - payload invalido

Payload PowerShell sugerido:

```powershell
$body = @{
  object = "whatsapp_business_account"
  entry = @(
    @{
      changes = @(
        @{
          value = @{}
        }
      )
    }
  )
} | ConvertTo-Json -Depth 10

Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/webhook" -ContentType "application/json" -Body $body
```

Resultado esperado:

- HTTP `200`;
- `ignored` maior que `0`;
- nenhum dado indevido criado no banco.


## 15. Fluxo manual de listagem de lembretes

### Sem lembretes futuros

1. envie `meus lembretes`;
2. resultado esperado: `Voce nao tem lembretes futuros salvos.`

### Com lembretes futuros

1. crie dois `Reminder` definitivos no futuro;
2. envie `quais sao meus lembretes?`;
3. resultado esperado: resposta ordenada por data, sem IDs internos.

### Mais de 10 lembretes

1. crie 12 lembretes futuros `scheduled`;
2. envie `o que tenho marcado?`;
3. resultado esperado: apenas os 10 proximos e a frase `Mostrei os 10 proximos lembretes.`

### Listagem com pendente aguardando confirmacao

1. crie um `PendingReminder` em `awaiting_confirmation`;
2. envie `meus lembretes`;
3. resultado esperado: lista os lembretes ja salvos e, ao final, informa que existe um lembrete aguardando confirmacao.


## 16. Fluxo manual de cancelamento por numero

### Cancelar apos listagem

1. envie `meus lembretes`;
2. observe a lista numerada;
3. envie `cancela o 1`;
4. resultado esperado: o primeiro `Reminder` vira `cancelled` e o bot confirma o cancelamento.

### Cancelar sem listagem recente

1. envie `cancela o 1` sem listar antes;
2. resultado esperado: o bot pede para listar primeiro.

### Numero fora da lista

1. liste 2 lembretes;
2. envie `cancela o 3`;
3. resultado esperado: nada e cancelado e o bot pede a lista atualizada.

### Listagem expirada

1. gere uma listagem;
2. deixe passar mais de 30 minutos ou simule expiracao no banco;
3. envie `cancela o 1`;
4. resultado esperado: o bot pede para listar novamente.

## 17. Fluxo manual de cancelamento por linguagem natural

### Exemplo 1 - match unico

1. Crie um lembrete futuro de remedio.
2. Envie:

```powershell
$body = @{
  object = "whatsapp_business_account"
  entry = @(
    @{
      changes = @(
        @{
          value = @{
            contacts = @(@{ wa_id = "5511999999999"; profile = @{ name = "Maria" } })
            messages = @(@{ id = "wamid-natural-1"; from = "5511999999999"; type = "text"; text = @{ body = "cancela o remedio" } })
          }
        }
      )
    }
  )
} | ConvertTo-Json -Depth 10
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/webhook" -ContentType "application/json" -Body $body
```

Esperado: resposta `200`, lembrete marcado como `cancelled` e mensagem `Cancelei o lembrete: ...`.

### Exemplo 2 - sem match

Envie `cancela a consulta` sem existir lembrete futuro correspondente.

Esperado: nenhum cancelamento e orientacao para pedir `meus lembretes`.

### Exemplo 3 - ambiguo

Crie dois lembretes futuros contendo `remedio`.

Envie `cancela o remedio`.

Esperado: nenhum cancelamento e orientacao para listar e cancelar por numero.

## 18. Fluxo manual de desambiguacao no cancelamento natural

1. Crie dois lembretes futuros contendo `remedio`.
2. Envie `cancela o remedio`.
3. Verifique que a resposta lista opcoes numeradas e pergunta qual numero deve ser cancelado.
4. Envie `1`.
5. Verifique que apenas o primeiro candidato foi cancelado.
6. Repita com `o 1`, `numero 1` e `primeiro` para validar as variacoes suportadas.
7. Teste `3` com apenas 2 candidatos e confirme que nada foi cancelado.
8. Expire a sessao ajustando o `created_at` do outbound log para mais de 30 minutos e confirme a resposta de expiracao.
