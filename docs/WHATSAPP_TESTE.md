# WhatsApp no número de teste da Meta

> Para o Luiz. Escrito em 13/11/2026, quando o app da Luvela na Meta ganhou o número de teste, e revisto no mesmo dia
> depois da revisão independente. Aqui está o que ficou pronto, como fazer o primeiro teste com o seu celular, quais
> chaves ligam o envio de verdade e o que ainda é de mentira. Regra de sempre: token, segredo e token de verificação vão
> **só no `.env`**, nunca no chat nem em print. **Comece pelo passo "Antes de tudo"**, logo depois da seção 1.

## 1. O que ficou pronto

- **Um endereço para a Meta avisar a Luvela:** `/webhooks/whatsapp`. É um endereço novo; o antigo `/webhook` (o robô de
  lembretes da primeira versão) **não** é o que vai no painel da Meta.
- **O robô de lembretes antigo não manda mais nada sozinho.** Ele fica desligado, a não ser que alguém ligue
  `LEGACY_REMINDER_BOT_ENABLED` no `.env`. Para este teste, deixe desligado.
- **Cada mensagem vai para a empresa certa.** A Luvela descobre a empresa pelo número que recebeu a mensagem (o "ID do
  número de telefone" da Meta), nunca pelo texto. Uma empresa nunca vê nem responde a mensagem de outra; os testes
  provam isso.
- **A assinatura da Meta é conferida** quando o segredo do app (`WHATSAPP_APP_SECRET`) está no `.env`, e sempre em
  produção. A mesma mensagem que chega duas vezes é guardada uma vez só. Quem erra o token de verificação 20 vezes
  fica 10 minutos recebendo "espere" (429), e avisos demais num minuto também esperam (a Meta manda de novo depois).
- **Se algo falhar no meio,** a mensagem do cliente é tentada de novo: algumas vezes logo em seguida e, se ainda não
  der, no próximo aviso da Meta. Ela não se perde e não vira duas.
- **Texto e áudio do cliente** entram na conversa daquela empresa. O áudio vira texto com a transcrição que a Luvela já
  tem; o arquivo de áudio não fica guardado. O que o cliente escreve é tratado como dado, nunca como ordem.
- **Áudios que a Luvela não ouve:** os longos (mais de uns dois minutos) e, depois de 8 áudios no mesmo dia, os
  seguintes daquela conversa. A conversa mostra o motivo, por exemplo "Não preparei resposta: já ouvi 8 áudios dessa
  conversa hoje".
- **A Luvela prepara a resposta e espera o seu ok.** A resposta aparece como um cartão no chat, numa conversa chamada
  "WhatsApp · cliente final NNNN" (os 4 últimos números do cliente), e chega um aviso no Início. Nada sai sozinho. O
  cartão mostra o texto do jeito exato que o cliente vai receber, com as mesmas quebras de linha. A Luvela começa a
  resposta dizendo que é uma IA, e continua dizendo até o WhatsApp confirmar que uma resposta com essa frase foi
  entregue ao cliente (a simulada não conta).
- **Quando você aprova,** a resposta sai pelo número da empresa: simulada (padrão) ou de verdade, só se todas as chaves
  da seção 6 estiverem ligadas. No modo simulado, o próprio cartão já avisa antes: "Modo simulado: ao enviar, nada sai
  de verdade." O recibo diz o que aconteceu de verdade. "Agora não" não manda nada.
- **Janela de 24 horas:** texto livre só até 24 horas depois da última mensagem do cliente. O cartão diz até quando:
  "Dá para responder por aqui até sáb., 18:00." (por exemplo). Passado o prazo, ele diz "A janela de 24 horas fechou:
  responda pelo celular." Depois disso o WhatsApp só aceita um modelo aprovado pela Meta.
- **Contadores:** mensagens recebidas, enviadas, simuladas, entregues, lidas, com falha, cobradas e grátis, por empresa
  e por dia; e os **clientes atendidos no mês** (quantos telefones diferentes receberam pelo menos uma mensagem da
  Luvela com a entrega confirmada pelo WhatsApp).

## Antes de tudo: atualizar o banco e a tela

Faça isto **uma vez**, antes dos scripts da seção 2 e antes de ligar qualquer coisa. No PowerShell, na pasta do
projeto:

1. Pare os dois servidores, se estiverem rodando: a Luvela (porta 8000) e a porta só da Meta (porta 8010). Em cada
   terminal, aperte `Ctrl+C`.
2. Atualize o banco:

   ```powershell
   .\.venv\Scripts\python.exe -m alembic upgrade head
   ```

   Por quê: sem isso, os scripts respondem "O banco ainda não está na versão mais nova..." e a porta só da Meta (8010)
   fica fechada.

3. Monte a tela de novo:

   ```powershell
   npm --prefix web run build
   ```

   Por quê: sem isso, o cartão mostra "Posso fazer isso?" no lugar da resposta para o cliente.

Depois siga para a seção 2. Os servidores voltam a ser ligados na seção 4.

## 2. Ligar o número de teste à sua empresa

O número de teste é um só, então ele fica ligado a **uma** empresa por vez. Rode na pasta do projeto, no PowerShell:

1. Descubra o número da sua empresa (o "workspace id"):

   ```powershell
   .\.venv\Scripts\python.exe scripts\whatsapp_bind_test_number.py --list
   ```

2. Ligue o número de teste a ela (troque `1` pelo número que apareceu). Sem `--phone-number-id`, o script usa o
   `WHATSAPP_PHONE_NUMBER_ID` do `.env`:

   ```powershell
   .\.venv\Scripts\python.exe scripts\whatsapp_bind_test_number.py --workspace-id 1 --dry-run
   .\.venv\Scripts\python.exe scripts\whatsapp_bind_test_number.py --workspace-id 1
   ```

   O `--dry-run` mostra o que vai acontecer sem gravar nada. O script mostra o nome da empresa, o plano e o número
   mascarado; ele nunca mostra o token, o segredo do app nem o token de verificação.

3. Atenção ao plano: no **Grátis** a Luvela não prepara respostas para clientes (a mensagem chega, mas sem cartão). Use
   uma empresa no Pro ou no Studio. O script avisa quando o plano não serve.

Para desligar: `--workspace-id 1 --unbind`. Para passar o número para outra empresa: `--workspace-id 2 --move` (o
histórico da empresa antiga fica com ela).

## 3. Proteger o webhook antes de abrir para a internet

No `.env` (só lá), **antes** de abrir o túnel da seção 4:

- `WHATSAPP_APP_SECRET`: a "Chave secreta do app" (painel da Meta, Configurações do app > Básico). Sem ela, qualquer
  pessoa que descobrir o endereço do túnel consegue inventar mensagens de clientes (e gastar a IA da sua empresa).
- `WHATSAPP_REQUIRE_SIGNATURE` igual a `true`.
- `WHATSAPP_VERIFY_TOKEN`: uma frase longa e aleatória, inventada por você (30 caracteres ou mais). Nunca `change-me`:
  com ele, a Luvela recusa a verificação.

Depois de mudar o `.env`, reinicie a Luvela e a porta só da Meta (seção 4). Sem o segredo, a porta só da Meta fica
fechada e o terminal dela mostra "started CLOSED: WHATSAPP_APP_SECRET is empty": é o sinal de que falta o passo acima.

Cuidado com o terminal: a Meta manda o token de verificação no endereço do pedido de verificação. A porta só da Meta
não registra os acessos justamente por isso. Se um dia o túnel apontar para a Luvela inteira (não faça), a linha
`GET /webhooks/whatsapp?...` do terminal mostra esse endereço inteiro: não mande print nem cópia dela para ninguém. Se
mandou, troque o token no `.env` e no painel.

## 4. Um endereço público com HTTPS

A Meta só avisa um endereço público com HTTPS e certificado válido: ela **não aceita certificado autoassinado**. O seu
computador não tem isso sozinho, então o teste usa um túnel.

O túnel **não** aponta para a Luvela inteira. Ele aponta para uma porta separada, que só tem o endereço da Meta
(`/webhooks/whatsapp`). Quem descobrir o endereço do túnel não vê o login, a API nem mais nada: recebe "não
encontrado". Essa porta só abre com o `WHATSAPP_APP_SECRET` preenchido (seção 3) e confere a assinatura da Meta em
todo aviso; sem o segredo, ela responde "fechado" (503) até para a Meta.

1. Deixe a Luvela de sempre rodando na porta 8000 (é nela que você vê o cartão, e é dela que sai o envio):

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app
   ```

2. Em outro terminal, suba a porta só da Meta, na 8010:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.webhook_only:app --port 8010 --no-access-log
   ```

3. Abra o túnel para a porta **8010**. Três caminhos:

| Caminho | Como | Bom para |
|---|---|---|
| **Cloudflare Tunnel** (`cloudflared`, grátis) | `cloudflared tunnel --url http://127.0.0.1:8010` mostra um endereço `https://...trycloudflare.com` | o primeiro teste; o endereço muda cada vez que você abre o túnel |
| **ngrok** | `ngrok http 8010` mostra um endereço `https://...ngrok-free.app` | a mesma coisa, com conta no ngrok |
| **O servidor da luvela.com.br** | publicar a Luvela lá, atrás do HTTPS do site | quando for ficar ligado de vez; hoje o servidor só tem IPv6 e **não sabemos ainda se a Meta alcança endereço só IPv6** |

Para o primeiro teste, o túnel é o mais simples. Quando o endereço do túnel mudar, troque também no painel da Meta.
Feche o túnel quando terminar o teste.

## 5. No painel da Meta e o primeiro teste

Em **WhatsApp > Configuração da API**: cadastre o seu celular em **"Para"** (a lista de destinatários do número de
teste) e confirme com o código que chega nele. O número de teste só conversa com celulares dessa lista. Muitos números
do Brasil chegam na Meta **sem o nono dígito**: cadastre o seu celular também sem o 9 depois do DDD (por exemplo, além
de 11 9XXXX-XXXX, cadastre 11 XXXX-XXXX).

### Onde isso fica no painel novo da Meta (conferido em 14/11/2026)

O app da Luvela usa o painel novo da Meta, o de "Casos de uso". Em **Casos de uso > Personalizar** (caso "Conectar no
WhatsApp"), no menu da esquerda:

- **Etapa 1. Experimente:** o número de teste, o botão **Gerar token**, a lista "Para" e a lista **"Verifique webhooks
  de teste"**, que mostra o que a Meta recebeu.
- **Etapa 2. Configuração da produção > Configurar webhooks:** os campos **URL de callback** e **Verificar token**.

Para a mensagem do cliente chegar na Luvela são **duas inscrições**, e as duas são necessárias:

1. **O endereço do app:** a URL de callback `https://<endereço do túnel>/webhooks/whatsapp` (com `/webhooks/whatsapp`,
   não `/webhook`, que é o robô antigo de lembretes), o token de verificação (o mesmo `WHATSAPP_VERIFY_TOKEN` do
   `.env`) e o campo **`messages`** assinado. Dá para fazer no painel (Etapa 2) ou pela API da Meta. Em 14/11 eu fiz
   pela API, com um script que lê as chaves do `.env` e não mostra nenhuma. Como o endereço do túnel muda cada vez
   que ele abre, esta inscrição é refeita a cada teste.
2. **A conta do WhatsApp avisar o app.** Num app novo, a conta de teste vem avisando só um app interno da Meta (o que
   alimenta a lista "Verifique webhooks de teste"). Sem esta segunda inscrição, o seu "oi" **aparece no painel da
   Meta e não chega na Luvela**: foi exatamente o que aconteceu em 14/11. Ela é feita pela API, com um token de
   acesso válido (o do botão "Gerar token"), uma vez só por conta. Eu faço; você só gera o token e cola no `.env`.

O aviso amarelo do painel ("Os apps só poderão receber webhooks de teste enviados do painel de apps enquanto o app
não for publicado") **não impediu o teste**: com as duas inscrições, a mensagem de verdade mandada para o número de
teste chegou com o app ainda sem publicar.

O teste:

1. Com a Luvela rodando, a porta só da Meta rodando e o túnel aberto, mande **"oi"** do seu celular para o número de
   teste.
2. No chat da Luvela aparece a conversa **"WhatsApp · cliente final NNNN"** com o cartão da resposta, e no Início
   aparece o aviso "Um cliente espera sua resposta no WhatsApp". O cartão diz até quando dá para responder por aqui.
3. Toque em **Enviar** no cartão. Com o envio simulado (o padrão), o cartão já avisa "Modo simulado: ao enviar, nada sai
   de verdade." e o recibo diz **"Modo simulado: a resposta para cliente final NNNN não saiu de verdade."** Nada chega
   no seu celular, e isso é o certo nesse modo.
4. Mande também um áudio curto: ele vira texto no cartão. Para isso precisa de `DEEPGRAM_API_KEY` no `.env` e do
   `WHATSAPP_ACCESS_TOKEN`, porque a Luvela baixa o áudio da Meta (é só leitura, vale também no modo simulado). Cada
   áudio tem o custo do Deepgram, na parte "atendimentos" da empresa.

Se nada aparecer, olhe o terminal da porta só da Meta:

- nenhuma linha "whatsapp webhook received": a Meta não chegou (endereço errado, túnel fechado ou campo `messages` sem
  assinar);
- a mensagem aparece na lista "Verifique webhooks de teste" do painel da Meta, mas não há linha "whatsapp webhook
  received": falta a segunda inscrição, a da conta do WhatsApp (veja "duas inscrições", acima). Depois de feita, mande
  outra mensagem: a Meta não reenvia as antigas;
- "refused reason=app_secret_missing": a porta está fechada, falta o `WHATSAPP_APP_SECRET` no `.env`;
- "refused reason=invalid_signature": o `WHATSAPP_APP_SECRET` não é o do app;
- "whatsapp event for an unknown number": o número não está ligado a nenhuma empresa (seção 2). **Exceção:** o botão
  "Testar" do painel de webhook da Meta manda um exemplo com um número inventado, então essa linha aparece sempre que
  você usa o "Testar". É o esperado para o exemplo e não quer dizer que o seu número está desligado. O teste que vale é
  mandar "oi" do seu celular;
- a conversa aparece com a frase "Não preparei resposta: ...": o motivo está nela (plano Grátis, limite do dia, IA fora
  do ar, áudio que não deu para ouvir);
- o cartão mostra "Posso fazer isso?" no lugar da resposta: falta montar a tela de novo (passo "Antes de tudo").

## 6. As chaves do envio de verdade

A resposta só sai de verdade com **tudo** isto no `.env`:

- `WHATSAPP_MOCK_MODE` igual a `false`
- `WHATSAPP_REAL_SEND_ENABLED` igual a `true`
- `WHATSAPP_REQUIRE_SIGNATURE` igual a `true` (a assinatura da Meta conferida) e `WHATSAPP_APP_SECRET` preenchido
- `WHATSAPP_VERIFY_TOKEN` com um valor seu (não `change-me`)
- `WHATSAPP_API_VERSION` em `v26.0` ou mais nova
- `WHATSAPP_ACCESS_TOKEN` preenchido
- `WHATSAPP_PHONE_NUMBER_ID` igual ao número ligado à empresa (seção 2). O token do `.env` só vale para esse número:
  outra empresa, com outro número, nunca usa esse token.

O que o cartão responde quando falta alguma:

- com `WHATSAPP_MOCK_MODE` ligado (o padrão), o recibo diz "Modo simulado" e nada sai;
- faltou **qualquer outra** chave da lista, o cartão responde "O WhatsApp desta empresa não está ligado para envio." e
  nada sai.

**Depois de mudar o `.env`, reinicie as duas: a Luvela da porta 8000 e a porta só da Meta (8010)** (`Ctrl+C` no
terminal de cada uma e os comandos da seção 4 de novo). Cada uma só lê o `.env` quando começa. A porta 8010 é quem faz
o cartão (e decide se ele avisa "Modo simulado"); a 8000 é quem envia. Se só uma for reiniciada, as duas ficam com
chaves diferentes: nada sai errado, mas todo cartão novo termina em "Não deu" ou sai só simulado.

Com tudo ligado, o recibo diz "Resposta enviada para cliente final NNNN pelo número de teste." e a resposta chega no
seu celular. Mesmo com tudo ligado, **nada sai sem o seu "Enviar"**. Se depois o WhatsApp avisar que a mensagem não foi
entregue, o cartão muda para "Não deu: A resposta para cliente final NNNN não foi entregue pelo WhatsApp. Responda pelo
celular." e aparece um aviso na conversa.

Se a Meta não responder a tempo, o cartão diz "Esse envio ficou sem confirmação. Confira no seu celular antes de mandar
de novo.": a mensagem pode ter chegado; confira antes de tentar outra vez.

### Quando o envio não dá

- O cartão muda para "Não deu: A resposta para cliente final NNNN não foi entregue pelo WhatsApp. Responda pelo
  celular." um ou dois segundos depois do envio: a Meta aceitou a mensagem e depois recusou a entrega. **Foi o que
  aconteceu no teste de 14/11/2026**, com o código 130497 ("a conta está impedida de mandar mensagens para usuários
  deste país"). Perguntei à Meta o motivo e ela respondeu: o cadastro da empresa está **bloqueado para envio** porque
  faltam Razão social, País e Site nas informações da empresa (Meta Business Suite > Configurações > Informações da
  empresa) e porque a empresa não está verificada. A conta de teste também estava sem forma de pagamento, o que só
  bloqueia conversas que a empresa começa. Enquanto isso não for resolvido, nenhum envio de verdade chega, nem o
  "Olá, Mundo" do painel. Receber mensagens e preparar respostas funciona normalmente.
- O cartão diz "Não consegui enviar pelo WhatsApp. Responda pelo celular." e o terminal da porta 8000 mostra "refused
  status=401": **o token venceu**. Gere outro (veja "O token vence", abaixo), cole no `.env` e reinicie as duas portas
  (8000 e 8010).
- O cartão diz "O WhatsApp recusou o envio: no número de teste, só recebe quem está na lista de destinatários. Responda
  pelo celular.": o seu celular não está na lista **"Para"** do jeito que o WhatsApp usa. Muitos números do Brasil
  chegam na Meta sem o nono dígito: cadastre o número também **sem o 9 depois do DDD** (seção 5).
- O cartão diz "Modo simulado: ao enviar, nada sai de verdade.": o `WHATSAPP_MOCK_MODE` ainda está ligado ou falta
  outra chave da lista acima. Se você já mudou o `.env`, falta reiniciar as duas portas (8000 e 8010). Esse aviso é
  de quando o cartão foi feito, e a Luvela respeita o que ele disse: um cartão feito no modo simulado nunca manda de
  verdade.
- O cartão diz "Este cartão dizia que nada sairia de verdade, e agora sairia. Responda pelo celular.": ele foi feito
  com o envio simulado e a porta 8000 já está com o envio de verdade. Nada saiu. Confira se a porta só da Meta (8010)
  também foi reiniciada depois da mudança no `.env`: é ela que faz o cartão. Depois mande outra mensagem do celular:
  o cartão novo já vale.
- O cartão diz "Essa resposta sairia sem eu avisar o cliente de que sou uma IA. Responda pelo celular.": a primeira
  mensagem que o cliente recebe da Luvela sempre diz que ela é uma IA. Isso aparece quando a resposta anterior, que
  se apresentava, deixou de valer como entregue, ou quando o número da empresa mudou depois de o cartão ser feito.
  Nada saiu. O cartão da próxima mensagem do cliente já vem com a frase.

Enquanto um cartão estiver em "Não deu" e o cliente sem resposta, o aviso "Um cliente espera sua resposta no WhatsApp"
continua no Início, até a janela de 24 horas fechar. Se o envio ficou sem confirmação, o aviso diz "Um envio ficou sem
confirmação. Confira no seu celular se a resposta chegou." O aviso some quando você fecha no X ou apaga a conversa
daquele cliente; uma mensagem nova dele, ou outra resposta que não chegue, abre um aviso novo.

### O token vence

O token que o painel da Meta mostra (botão "Gerar token", na Etapa 1) é **temporário**: o de 13/11 durou cerca de uma
hora e meia. Para
testar por mais tempo, gere um **token permanente de usuário do sistema** (Configurações do negócio > Usuários do
sistema), com as permissões `business_management`, `whatsapp_business_messaging` e `whatsapp_business_management`, e
cole só no `.env`.

### Depois de 24 horas

Se o cliente escreveu há mais de 24 horas, o WhatsApp não aceita texto livre: só um modelo aprovado. O cartão já avisa
"A janela de 24 horas fechou: responda pelo celular." No número de teste, o único modelo pronto é o `hello_world`. A
Luvela recusa o envio e pede para responder pelo celular (ainda não há cartão para mandar um modelo).

## 7. Ver os contadores

```powershell
.\.venv\Scripts\python.exe scripts\whatsapp_usage.py --workspace-id 1 --include-test
```

Mostra, no mês de agora (fuso de São Paulo), as mensagens recebidas, enviadas de verdade, simuladas, entregues, lidas,
com falha, cobradas e grátis, e os clientes atendidos no mês. Use `--month 2026-11` para outro mês. O script não mostra
telefones nem textos.

Sem `--include-test`, **só "Clientes atendidos"** deixa o número de teste de fora; os contadores de mensagens contam tudo,
com ou sem ele. Um cliente só conta como atendido quando o WhatsApp confirma a entrega de uma resposta que saiu de
verdade (simulada não conta).

## 8. O que ainda é de mentira ou falta

- **Conectar o WhatsApp do dono com um botão** (Embedded Signup): falta. Hoje o número é ligado pelo script.
- **Token por empresa, guardado em cofre:** falta. Hoje há um token só, no `.env`, e ele só vale para o número que o
  `.env` nomeia.
- **Inscrever o app em cada conta do WhatsApp, sozinho:** falta. Hoje a segunda inscrição (seção 5) foi feita à mão,
  pela API. Quando cada dono conectar o próprio número, a Luvela precisa fazer essa inscrição na hora e conferir, ao
  ligar, se ela continua valendo: sem ela, as mensagens dos clientes daquele dono não chegam e nada avisa.
- **Perguntar à Meta por que um envio falhou:** falta na tela. Hoje o cartão diz só "não foi entregue". A Meta tem um
  diagnóstico oficial ("saúde" do número, da conta e da empresa) que diz o motivo; em 14/11 eu consultei à mão.
- **Publicar o app na Meta:** não foi preciso para receber mensagens no número de teste. Quando for a hora, a Meta
  pede pelo menos uma política de privacidade num endereço público, um ícone de 1024 × 1024 e a categoria do app
  (talvez também os termos de uso). Pela documentação dela, a verificação da empresa não é exigida para publicar um
  app que só usa a conta da própria empresa; a lista certa aparece na tela "Publicar" do painel.
- **Parceiro (Gupshup ou Bird):** falta.
- **Modelos da Meta:** o envio de modelo existe no código, mas não tem cartão nem tela.
- **Editar o rascunho antes de enviar:** falta. Hoje é enviar como está ou "Agora não" e responder pelo celular.
- **A tela Conversas** continua com dados de exemplo; a conversa real aparece no chat, no cartão.
- **Mostrar a entrega na tela** ("entregue", "lida"): falta. Hoje ela só entra nos contadores; na tela aparece apenas
  quando a mensagem **não** foi entregue.
- **"SAIR" (descadastro), passar para uma pessoa, eco das mensagens que o dono manda pelo celular:** faltam.
- **Separar mensagens de risco** (reclamação, alguém em perigo) para um cuidado a mais: falta.
- **Apagar as mensagens de um cliente quando ele pedir, e um prazo para apagar as antigas:** falta.
- **Um teto por mês para o custo do atendimento a clientes:** falta.
- **A Luvela responder sozinha** (sem o seu ok): não existe, de propósito.
- **Nova tentativa do envio** quando a Meta pede para esperar (código 130429): falta. A mensagem que chega do cliente
  já é tentada de novo quando algo falha (seção 1); a resposta que sai, ainda não: o cartão avisa e você responde pelo
  celular.
- **Imagens, documentos e figurinhas do cliente:** são guardados sem conteúdo e não ganham resposta pronta.
- **Página de Privacidade e Termos:** precisam ser revistos antes de qualquer cliente de verdade (agora a Luvela guarda
  as mensagens dos clientes de cada empresa).
- **Preço, régua de planos, pagamento:** fora desta etapa.
- **Envio de verdade:** desligado por padrão. Tudo nos testes automáticos usa uma Meta de mentira.

## 9. Para repetir o teste ao vivo (o que funcionou em 14/11/2026)

O teste de 14/11 passou em tudo o que depende da Luvela: o texto e o **áudio** do seu celular chegaram, o áudio virou
texto em cerca de 1 segundo, a resposta ficou pronta em uns 20 segundos no total e esperou o seu "Enviar". O envio de
verdade saiu e a Meta aceitou, mas não entregou (seção 6, "Quando o envio não dá"): isso espera a verificação da sua
empresa na Meta. Para repetir, nesta ordem (eu faço; você só gera o token e manda as mensagens):

1. **Token novo:** no painel da Meta, Etapa 1, "Gerar token"; colar no `.env`, na linha `WHATSAPP_ACCESS_TOKEN=`. Ele
   dura cerca de uma hora e meia.
2. **Ligar as duas portas** (a Luvela na 8000 e a porta só da Meta na 8010) e conferir a porta por dentro:
   `python scripts/whatsapp_check_port.py .`
3. **Abrir o túnel** para a 8010 (`cloudflared tunnel --url http://127.0.0.1:8010`) e conferir por fora:
   `python scripts/whatsapp_check_port.py . https://<endereço do túnel>`
4. **Dizer o endereço à Meta** (a primeira inscrição; muda a cada túnel):
   `python scripts/whatsapp_meta.py assinar https://<endereço do túnel>/webhooks/whatsapp`
5. **Conferir a segunda inscrição** (a da conta; fica valendo de um teste para o outro):
   `python scripts/whatsapp_meta.py conta`. Se o nosso app não estiver na lista: `conta-assinar`.
6. **Acompanhar o teste** sem ver texto nem telefone: `python scripts/whatsapp_watch_test.py app.db`. Aí você manda a
   mensagem e toca em "Enviar".
7. **Se um envio de verdade for recusado,** perguntar o motivo à Meta: `python scripts/whatsapp_meta.py saude`.
8. **Ao terminar:** `python scripts/whatsapp_meta.py desligar` (tira o endereço do túnel da Meta: um endereço de túnel
   abandonado pode um dia ser de outra pessoa), fechar o túnel e parar a porta 8010.

Os scripts leem as chaves do `.env` e não mostram nenhuma. Os dois números que não são segredo (`WHATSAPP_APP_ID` e
`WHATSAPP_WABA_ID`) também ficam no `.env`.

Um detalhe do áudio para acertar depois: o transcritor escreveu "1 áudio" e "1 retorno" onde você disse "um áudio" e
"um retorno".
