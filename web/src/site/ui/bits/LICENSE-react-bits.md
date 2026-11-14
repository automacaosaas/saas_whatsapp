# React Bits: crédito e licença

As peças desta pasta foram feitas à moda de componentes do **React Bits** (https://reactbits.dev), de David Haz:

| Arquivo | Inspirado em | O que ficou |
|---|---|---|
| `DecryptedText/decode.ts` | Decrypted Text | O texto que se resolve de 0s e 1s, sequencial, uma vez. Sem React, sem `motion`. |
| `TiltedCard/tilt.ts` | Tilted Card e Glare Hover | A mola da inclinação e o reflexo. Sem giroscópio, sem flutuar parado, sem React. |

O céu de dígitos do herói (Letter Glitch) e o brilho do botão (Star Border) são só a ideia: o herói usa o nosso motor
de partículas e, para a poeira de dados e o cartaz, imagens de máscara em CSS (os dígitos recortam um bloco luar; ver
`hero/digits.ts`); o brilho é uma regra de CSS em `site.css` (`.lv-glint`).

**Se uma linha do código original for adotada um dia:** o cabeçalho desse arquivo precisa ser escrito como
`/*! … */` (com o ponto de exclamação), porque o minificador do build apaga os comentários comuns e o aviso de
copyright tem de chegar ao pacote publicado. Hoje nenhum pacote leva aviso, porque nenhuma linha original está aqui.

**Pendente, para uma pessoa conferir uma vez:** comparar o texto da licença abaixo com o arquivo `LICENSE.md` de
https://github.com/DavidHDev/react-bits e acertar o ano e o nome do titular na linha de copyright (nenhum agente deste
trabalho pôde acessar a rede).

**Como entraram (12/11/2026).** O trabalho que criou esta pasta não podia acessar a rede, então a fonte original não foi
baixada: os dois arquivos foram escritos do zero para este site, a partir do comportamento descrito na documentação do
React Bits. Nenhuma linha do código original está aqui. O cabeçalho de cada arquivo dá o crédito da ideia. Se um dia
uma peça for trazida com o código original (do registro `https://reactbits.dev/r/<Nome>-TS-TW.json`), ela vem para
`ui/bits/<Nome>/`, mantém no topo o nome, o endereço, a data e "MIT + Commons Clause, © David Haz", e vale a licença
abaixo.

**O que a licença permite.** Usar as peças dentro do nosso site e do nosso produto, inclusive comercialmente. **O que
ela não permite:** vender ou redistribuir os componentes em si (um pacote ou um produto cujo valor venha deles). O
"React Bits Pro" (pago) não é usado.

## Texto da licença do React Bits (MIT + Commons Clause)

> Atenção: o texto abaixo é o texto padrão da licença MIT e da "Commons Clause" License Condition v1.0, que é como o
> React Bits se licencia. Ele foi reproduzido sem acesso à rede. Antes de publicar código original do React Bits,
> confira com o arquivo `LICENSE.md` do repositório https://github.com/DavidHDev/react-bits (o ano e o nome do titular
> valem os de lá).

### MIT License

Copyright (c) David Haz

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

### "Commons Clause" License Condition v1.0

The Software is provided to you by the Licensor under the License, as defined below, subject to the following
condition.

Without limiting other conditions in the License, the grant of rights under the License will not include, and the
License does not grant to you, the right to Sell the Software.

For purposes of the foregoing, "Sell" means practicing any or all of the rights granted to you under the License to
provide to third parties, for a fee or other consideration (including without limitation fees for hosting or
consulting/ support services related to the Software), a product or service whose value derives, entirely or
substantially, from the functionality of the Software. Any license notice or attribution required by the License must
also include this Commons Clause License Condition notice.

Software: React Bits

License: MIT

Licensor: David Haz
