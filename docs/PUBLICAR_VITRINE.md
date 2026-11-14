# Publicar o site em luvela.com.br

> Para o Luiz. Reescrito em 14/11/2026, quando o servidor ganhou o endereço público `201.77.147.11` e você pediu
> para mandar o site. O que vai ao ar é a **versão C**, no modo vitrine; os ajustes que você ainda vai me passar
> entram depois, como atualização. Todo comando com `sudo` é você quem digita, com a sua senha. O resto eu faço,
> assim que a minha chave estiver liberada no servidor.

## Como está (14/11/2026, 18h10)

- [x] **Passo 1 · a minha chave:** feito. (O usuário `luis` não tinha pasta pessoal no servidor; criamos com `sudo`.)
- [x] **Passo 3 · a pasta e o nginx:** feito por você, numa linha só, às 18h06.
- [x] **Passo 4 · o envio:** feito e conferido. O servidor entrega o site pelos dois endereços (o interno e o
  público), com as regras de segurança, e os 320 arquivos são idênticos aos deste computador. Abri o site do servidor
  num navegador de teste em quatro tamanhos de tela: nenhum pedido falhou, nada foi bloqueado, nada sai para fora.
- [ ] **Passo 2 · o domínio no Registro.br:** **falta.** Sem ele ninguém chega ao site pelo nome. Está com o Gleber
  (pedido feito em 14/11).
- [ ] **Passo 5 · o cadeado:** depois do passo 2. O certbot já está instalado no servidor.
- [ ] **Passo 6 · conferir no celular, no 4G:** por último.

O que está no servidor é a versão C da tarde de 14/11. A rodada D entra depois, como atualização (só o passo 4).

## O que vai ao ar

O site de apresentação da Luvela, sozinho, numa pasta de arquivos prontos. Ele não tem cadastro, não guarda nada de
quem visita, não usa cookie e não conversa com nenhum outro servidor. No lugar de "Criar conta" e de "Assinar", ele
diz **Abre em breve**. Serve para `https://luvela.com.br` já mostrar a Luvela enquanto o app não abre.

A pasta fica em `tmp/publicar/site`, dentro do projeto. Quem monta sou eu, a partir da versão C, e confiro antes de
enviar: abro a pasta neste computador com os mesmos cabeçalhos de segurança do servidor e rodo a checagem de layout
nos nove tamanhos de tela.

## O que já sabemos

| | |
|---|---|
| Servidor | um Debian **separado** do servidor da loja, com nginx |
| Endereço na rede interna | `10.0.100.140` |
| Endereço público (IPv4) | `201.77.147.11` (desde 14/11) |
| Endereço público (IPv6) | `2804:2b44:ffff:bebe::140` |
| Servidor da loja | `10.0.100.80` e `201.77.147.2`. **Não entra neste roteiro. Nunca rode nada daqui nele.** |
| Seu usuário no servidor | `luis` (para os comandos de administrador, `sudo` com a sua senha) |
| Domínio | `luvela.com.br`, no Registro.br (hoje sem nenhum endereço apontado) |

Conferido em 14/11, daqui do seu computador: o endereço público novo responde nas portas 22 e 80 e é o mesmo servidor
do endereço interno (a identidade dele é a mesma). Quem pede o site pelo nome `luvela.com.br` já recebe a Luvela; quem
chega só pelo número do endereço ainda vê a página padrão "Welcome to nginx", e isso é o esperado. A porta 443 (a do
cadeado) ainda não tem nada: ela entra no passo 5. O servidor não tem firewall próprio ligado.

## Três regras

1. **Confira em qual servidor você está** antes de qualquer `sudo`. O comando `hostname -I` tem de mostrar
   `10.0.100.140`. Se mostrar `10.0.100.80`, você está na loja: saia (`exit`) e não rode nada.
2. **Sempre `sudo nginx -t` antes de recarregar o nginx.** Se ele não disser `test is successful`, não recarregue: o
   nginx continua funcionando com a configuração antiga, e você me manda a mensagem de erro.
3. **Teste de fora.** Abrir o site de dentro da sua rede não prova que o mundo enxerga. Use o celular no 4G, com o
   Wi-Fi desligado.

---

## Passo 1 · Liberar a minha chave no servidor (você, uma vez só)

Hoje o servidor recusa a minha chave. Sem ela eu não consigo enviar os arquivos. No terminal do seu computador, cole
esta linha inteira e, quando pedir, digite a senha do usuário `luis` no servidor:

```bash
ssh luis@10.0.100.140 "mkdir -p ~/.ssh && chmod 700 ~/.ssh && echo 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOTVDlZ4gmlX5x0c8bsaUjwa2gH74rfrnkxeDq92Qp3I luvela-site-10.0.100.140 (uso do Claude, criada em 2026-11-12)' >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys && echo CHAVE-LIBERADA"
```

Se aparecer `CHAVE-LIBERADA`, deu certo: me avise. A linha só acrescenta a minha chave pública na lista de chaves
aceitas do usuário `luis`. Ela não é segredo e não dá acesso de administrador: o `sudo` continua pedindo a sua senha.

**Se o servidor recusar a sua senha** (em 12/11 recusou), mande ao Gleber o trecho entre aspas simples da linha acima
(de `ssh-ed25519` até o parêntese final) e peça para ele acrescentar em `/home/luis/.ssh/authorized_keys`.

## Passo 2 · Apontar o domínio (o Gleber, no Registro.br)

O domínio está na conta do Gleber no Registro.br até ele transferir para o seu CNPJ, então é ele quem cria os
registros (você mandou esta tabela para ele em 14/11). No painel do Registro.br, na zona DNS do `luvela.com.br`, são
quatro registros:

| Nome | Tipo | Valor |
|---|---|---|
| `luvela.com.br` | A | `201.77.147.11` |
| `www.luvela.com.br` | A | `201.77.147.11` |
| `luvela.com.br` | AAAA | `2804:2b44:ffff:bebe::140` |
| `www.luvela.com.br` | AAAA | `2804:2b44:ffff:bebe::140` |

Pode levar de alguns minutos a algumas horas para valer. Eu confiro daqui. **O passo 5 (o cadeado) só funciona depois
disso.**

## Passo 3 · Preparar o servidor (você, com sudo, uma vez só)

Depois do passo 1, eu deixo na sua pasta pessoal do servidor o arquivo `nginx-luvela.conf` (o bloco do nginx, já
pronto) e te aviso. Aí você entra no servidor:

```bash
ssh luis@10.0.100.140
```

Confira que é o servidor certo (tem de mostrar `10.0.100.140`):

```bash
hostname -I
```

Crie a pasta do site e deixe o usuário `luis` como dono dela. Assim eu consigo atualizar o site sem precisar da sua
senha a cada ajuste. **Precisa de sudo:**

```bash
sudo mkdir -p /srv/luvela/site
```

```bash
sudo chown -R luis:luis /srv/luvela
```

Ponha o bloco do nginx no lugar e ligue o site. **Precisa de sudo:**

```bash
sudo cp ~/nginx-luvela.conf /etc/nginx/sites-available/luvela.com.br
```

```bash
sudo ln -s /etc/nginx/sites-available/luvela.com.br /etc/nginx/sites-enabled/luvela.com.br
```

Teste a configuração:

```bash
sudo nginx -t
```

Só se a resposta terminar em `test is successful`, recarregue:

```bash
sudo systemctl reload nginx
```

Se o `nginx -t` reclamar, **não recarregue**. Copie a mensagem e me mande.

## Passo 4 · Enviar o site (eu, sem sudo)

Com a pasta criada, eu copio `tmp/publicar/site` para `/srv/luvela/site` e confiro daqui, pelo endereço interno, se o
servidor entrega a página com os cabeçalhos certos. A versão anterior fica guardada ao lado, em
`/srv/luvela/site-anterior`, para voltar atrás se precisar.

Neste ponto, com o passo 2 já valendo, `http://luvela.com.br` (ainda sem o cadeado) abre no celular no 4G.

## Passo 5 · O cadeado (HTTPS) com o certbot (você, com sudo)

Só depois de o passo 2 ter valido e de o site abrir em `http://`. O certbot já está instalado no servidor (conferi em
14/11), então é um comando só. No servidor, **precisa de sudo:**

```bash
sudo certbot --nginx -d luvela.com.br -d www.luvela.com.br
```

O certbot pergunta um e-mail (para avisos de vencimento) e pede para aceitar os termos; quando perguntar sobre
redirecionar o `http` para `https`, aceite. Ele mesmo edita o bloco do nginx e recarrega. O certificado é gratuito e
renova sozinho.

Confira a configuração e a renovação. **Precisa de sudo:**

```bash
sudo nginx -t
```

```bash
sudo certbot renew --dry-run
```

O primeiro tem de dizer `test is successful`; o segundo, que a simulação de renovação deu certo.

## Passo 6 · Conferir de fora (você, no celular)

No celular, **com o Wi-Fi desligado (4G ou 5G)**:

1. Abra `https://luvela.com.br`. Tem de aparecer o cadeado, o planeta com os cartões em órbita e o título "Sua
   empresa em órbita. A Luvela no centro."
2. Embaixo do título diz **Abre em breve**; **Ver a Luvela em ação** desce até os dois celulares.
3. Role até o fim: o planeta se põe no horizonte, no amanhecer, e aparece "Pode deixar, eu fico de olho."
4. Abra também `https://www.luvela.com.br` e `http://luvela.com.br` (este tem de pular sozinho para o `https`).
5. Não pode existir "Entrar", "Criar conta" nem "Assinar" em lugar nenhum.

Eu confiro os cabeçalhos daqui e marco o item no `docs/PROXIMOS_PASSOS_LUIZ.md`.

## Para atualizar o site depois

Só o passo 4, que é meu: você me passa os ajustes, eu monto a pasta de novo, confiro e envio. Não precisa mexer no
nginx nem usar `sudo`.

## Para tirar o site do ar

No servidor, **precisa de sudo:**

```bash
sudo rm /etc/nginx/sites-enabled/luvela.com.br
```

```bash
sudo nginx -t
```

```bash
sudo systemctl reload nginx
```

Isso só desliga o endereço; os arquivos continuam em `/srv/luvela/site`.

## Se algo der errado

| O que você vê | O que costuma ser |
|---|---|
| `nginx -t` dá erro | o arquivo do bloco não foi copiado inteiro. Não recarregue; me mande a mensagem |
| O site não abre em lugar nenhum | o DNS ainda não está valendo (passo 2), ou a porta 80 ou a 443 não está liberada para fora no provedor |
| O certbot diz que não conseguiu conferir o domínio | algum dos quatro registros do passo 2 ainda não está valendo, ou a porta 80 está fechada para fora |
| A página abre sem estilo ou sem o planeta | o bloco do nginx foi alterado à mão; me avise, eu envio o arquivo de novo |
| Aparece a página "Welcome to nginx" | o comando `ln -s` do passo 3 não foi feito, ou o nginx não foi recarregado |

## O que este roteiro não faz

- Não instala o app (o painel, o cadastro, a IA). Quando o app for para este servidor, é outro roteiro; uma coisa já
  fica anotada para esse dia: rodar `alembic upgrade head` antes de subir o código novo, testando antes numa cópia do
  banco.
- Não mexe no servidor da loja (`10.0.100.80`).
- Não liga o HSTS (a regra que obriga o navegador a usar sempre `https`). Só depois de uma semana com o cadeado
  funcionando, e comigo junto. Ele não entra antes porque, se o certificado falhar com o HSTS ligado, o navegador de
  quem já visitou se recusa a abrir o site.

## Para quem cuida do código

- A pasta é montada por `tools/publicar.mjs`, que mora com a versão C do site. Ele parte do build final, deixa a
  página sempre no modo vitrine, tira o script de dentro do HTML (a regra `script-src 'self'` não deixa rodar script
  escrito na página), põe título, descrição e ícones de verdade, tira o que é de bastidor e gera as cópias `.gz`.
- O mesmo script escreve `tmp/publicar/nginx-luvela.conf` e `tmp/publicar/cabecalhos.json`, da mesma lista de
  cabeçalhos. `scripts/serve_publicar.py` (porta 8174) lê o segundo e serve a pasta como o nginx vai servir.
- A regra de segurança da versão C tem uma permissão a mais que a da vitrine antiga: `media-src 'self'`, para o
  vídeo do planeta respirando. Os arquivos não levam hash no nome, então nada fica guardado "para sempre": página,
  estilo e scripts sempre conferem se mudaram; imagens, quadros, fontes e vídeo valem um dia.
- A vitrine antiga (`npm --prefix web run build:vitrine`, `web/dist-vitrine`) não vai mais ao ar: ela ainda mostra
  os preços antigos.
