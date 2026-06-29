# USER_PHRASES_CATALOG

## Objetivo

Este catálogo organiza frases reais que usuários podem mandar pelo WhatsApp para criar, revisar ou pedir ajuda com lembretes.

O foco é linguagem brasileira cotidiana, incluindo pessoas mais velhas, usuários com pouca familiaridade digital e mensagens curtas enviadas no impulso.

## Como ler este catálogo

- `supported_now: true`: caso já coberto pelo parser atual e elegível para teste automatizado.
- `supported_now: false`: caso ainda não coberto; serve como backlog vivo para as próximas sprints.

## Categorias

### A. Frases simples com data e hora

Essas frases já têm informação suficiente para salvar um lembrete quando o parser conseguir interpretar data, dia da semana e horário.

Exemplos:

- `Me lembre amanhã às 9h de tomar o remédio`
- `Hoje às 18h pagar conta de luz`
- `Tenho consulta segunda às 14h`
- `Me avise dia 10 às 8h para pagar a conta`
- `Quarta às 7h exame de sangue`

### B. Frases sem horário, que precisam de esclarecimento

Essas frases geralmente já têm o assunto, mas ainda faltam data, hora ou ambos.

Exemplos:

- `Me lembre de tomar o remédio`
- `Tenho médico amanhã`
- `Preciso pagar a conta de luz`
- `Me lembra de ligar para minha filha`
- `Consulta dia 12`

### C. Frases com linguagem natural brasileira

Esses casos são muito comuns no uso real, mas ainda exigem evolução do parser para entender referências vagas e expressões informais.

Exemplos:

- `Me lembra amanhã cedo de tomar remédio`
- `Me lembre amanhã de manhã de tomar o remédio`
- `Me avise hoje à noite de ligar para minha filha`
- `Sexta que vem tenho médico`
- `Daqui a duas horas me lembra de beber água`
- `Daqui 30 minutos me lembra de olhar o forno`
- `Depois do almoço me lembra do remédio`

Suporte já adicionado nesta sprint:

- `amanhã cedo` → `08:00`
- `amanhã de manhã` → `08:00`
- `hoje à noite` / `hoje de noite` → `19:00`
- `daqui a duas horas` / `daqui 2 horas`
- `daqui a 30 minutos` / `daqui 30 minutos`
- `sexta que vem` / `segunda que vem` / `terça que vem`
- `semana que vem` sem dia específico continua ambíguo e pede esclarecimento

### D. Frases recorrentes futuras

São pedidos de repetição periódica. Fazem sentido para o produto, mas não devem ser implementados nesta sprint.

Exemplos:

- `Toda segunda às 7h me lembra de caminhar`
- `Todo dia às 8h me lembra do remédio`
- `Toda sexta me lembra de comprar frutas`
- `Todo mês dia 5 pagar aluguel`

### E. Frases de cancelamento futuras

São comandos para apagar ou parar lembretes já existentes.

Exemplos:

- `Cancela o lembrete do remédio`
- `Apaga minha consulta de amanhã`
- `Não precisa mais me lembrar da conta`
- `Cancela o lembrete das 18h`

### F. Frases de listagem futuras

São perguntas para consultar lembretes já marcados.

Exemplos:

- `Quais são meus lembretes?`
- `O que tenho marcado para amanhã?`
- `Me mostra meus lembretes`
- `Tem alguma coisa para hoje?`

### G. Frases confusas ou ambíguas

Representam mensagens reais que dependem de contexto conversacional ou confirmação explícita.

Exemplos:

- `Me lembra disso amanhã`
- `Aquele negócio da consulta`
- `Não deixa eu esquecer`
- `Me avisa mais tarde`
- `Depois eu vejo, mas me lembra`

## Observações de produto

- Muitas pessoas não falam em formato rígido de agenda.
- O usuário pode misturar assunto, tempo e intenção na mesma frase.
- Referências como `cedo`, `mais tarde`, `depois do almoço` e `sexta que vem` são valiosas para o produto, mas ainda não estão prontas para o parser atual.
- Cancelamento, listagem, recorrência e múltiplos turnos devem usar este catálogo como base de regressão nas próximas sprints.

## Fonte operacional desta sprint

Os casos estruturados desta documentação foram espelhados em `app/tests/fixtures/reminder_phrases.json`.


## Atualizacao Sprint 2.3.1 - Complemento vs novo lembrete

### Frases tratadas como complemento seguro

- `amanha`
- `as 8h`
- `amanha as 8h`
- `no medico` -> nao completa horario; pede horario novamente
- `tomar o remedio` -> nao completa data; pede data novamente

### Frases tratadas como novo lembrete claro

- `me lembre sexta as 9h de pagar conta`
- `me avise amanha as 7h de tomar o remedio`
- `novo lembrete para segunda as 8h`

### Regra de seguranca desta sprint

Se houver ambiguidade, o sistema prefere manter o pendente atual e pedir o campo faltante de novo, em vez de criar um lembrete novo por engano.


## Atualizacao Sprint 2.3.2 - Respostas em confirmacao

### Positivas aceitas

- `sim`
- `s`
- `pode`
- `isso`
- `confirmo`
- `ok`
- `beleza`
- `ta bom`
- `certo`

### Negativas aceitas

- `nao`
- `n`
- `cancela`
- `cancelar`
- `nao precisa`
- `deixa`
- `deixa pra la`

### Ambiguas em confirmacao

- `talvez`
- `depois vejo`
- `hmm`

Essas respostas nao salvam nem cancelam. O sistema repete a orientacao para responder `sim` ou `nao`.


## Atualizacao Sprint 2.4 - Frases de listagem suportadas

### Frases aceitas nesta sprint

- `quais sao meus lembretes?`
- `meus lembretes`
- `me mostra meus lembretes`
- `listar lembretes`
- `tenho algum lembrete?`
- `o que tenho marcado?`
- `o que eu tenho marcado?`
- `me mostra o que tenho marcado`

### Regra de retorno

A listagem mostra apenas lembretes futuros `scheduled`, em ordem crescente e limitada aos 10 proximos.


## Atualizacao Sprint 2.5 - Frases de cancelamento suportadas

### Frases aceitas nesta sprint

- `cancela o 1`
- `cancelar 2`
- `apaga o 3`
- `remove 1`
- `excluir 2`

### Regra de uso

Essas frases so funcionam depois de uma listagem recente de lembretes.

## Atualizacao Sprint 2.6 - Cancelamento natural suportado

### Frases suportadas nesta sprint

- `cancela o lembrete do remedio`
- `cancela o remedio`
- `cancelar remedio`
- `apaga a consulta`
- `remove conta de luz`
- `excluir consulta`
- `nao precisa mais me lembrar do remedio`

### Regra de seguranca

- o cancelamento automatico so acontece quando existe exatamente 1 match futuro `scheduled` do proprio usuario.

## Atualizacao Sprint 2.7 - Escolha de candidato por numero

### Frases suportadas nesta sprint

- `1`
- `o 1`
- `numero 1`
- `primeiro`
- `segundo`
- `terceiro`

### Regra

- essas respostas so cancelam lembrete quando existe sessao recente de listagem ou de desambiguacao de cancelamento.
