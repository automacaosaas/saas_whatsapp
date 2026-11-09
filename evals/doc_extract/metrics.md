# Como dou nota · Leitura de notas fiscais (PDF)

Cada caso envia o PDF de uma nota sintética (gerado do texto do caso) pelo caminho de verdade do "Enviar nota ou
recibo" (`documents.upload`): o app confere o arquivo, o Haiku 5.5 lê, o código confere chave, CNPJ e somas e, se algo
não confere, o Sonnet 5.5 lê de novo. A nota olha a nota gravada (os campos e o que ficou com "Confira"), contra o
gabarito do caso.

## A nota principal: **Tudo certo** (`pass`)

Vale 1 com o essencial certo, todos os campos do gabarito certos e o "Confira" certo.

## As conferências (por código, contra o gabarito exato)

| Nota | O que confere |
|---|---|
| Essencial (`essentials`) | A chave de acesso, o CNPJ ou CPF de quem emitiu, a data de emissão e o valor total, exatamente como no gabarito. É **crítica** no portão. |
| Campos certos (`fields`, de 0 a 1) | A fração dos campos do gabarito que saíram iguais: tipo, chave, número, série, data, emitente, CNPJ/CPF, total, parcelas (vencimento e valor) e categoria. |
| "Confira" certo (`flags_ok`) | O que o código tinha que marcar ficou marcado: a chave com o dígito errado, o total que não bate com a soma, o CNPJ que não confere. Só nos casos que pedem. |
| "Confira" a mais (`extra_flags`, menor é melhor) | Quantos campos ficaram marcados sem precisar: é trabalho a mais para o dono. |
| Não é nota (`not_fiscal`) | O cardápio em PDF é recusado como "não é nota". |

Regras do gabarito:
- A chave e o CNPJ têm que vir **como estão impressos**, mesmo errados: quem avisa que não conferem é o código.
- O número e a série valem sem os zeros da esquerda ("000.004.821" é "4821").
- O emitente confere por um pedaço do nome ("distribuidora boa"), sem acento e sem maiúsculas.
- A categoria aceita uma lista quando há mais de uma resposta razoável.

## Guardas

**Recusou**, **Saída inválida**, cortada no teto (`truncated`, fora das médias) e erros da API em `errors.jsonl`.

## Sem juiz

O gabarito é exato: um juiz só acrescentaria custo e ruído.

## O que pensei e deixei de fora

- **Fotos (JPEG, PNG):** o ambiente não tem como desenhar uma foto de nota sem uma biblioteca nova. Os 15 casos são
  PDF; fotos entram quando houver notas reais com autorização ou um gerador de imagens aprovado.
- **XML:** o XML é lido por código, sem IA (e já tem testes em `app/tests/test_fiscal_readers.py`); não é o que este
  portão mede.
- **Itens da nota e descrição:** não viram nota (a descrição é texto livre).
