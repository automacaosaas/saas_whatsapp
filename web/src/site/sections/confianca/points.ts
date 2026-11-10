/**
 * Os seis pontos do 06 · Confiança (docs/MIRA_SITE.md, seção 4.8) e o sétimo, da rede de ramos, que só entra quando
 * ela valer para os clientes (data/features.ts). Modelos com marcadores: passam por `fill()`.
 */
import { LEARNING_COPY } from '../../data/features'

export interface TrustPoint {
  readonly title: string
  readonly text: string
}

export const TRUST_POINTS: readonly TrustPoint[] = [
  {
    title: 'É uma IA, e diz isso.',
    text: 'Nunca se passa por pessoa. Se alguém perguntar, {a nome} responde que é uma IA.',
  },
  {
    title: 'Pergunta antes do que é sensível.',
    text: 'Dado de pagamento, apagar uma informação ou algo que você não disse com essas palavras vira um cartão. Você decide.',
  },
  {
    title: 'Tudo tem recibo.',
    text: 'O que {a nome} fez aparece na conversa, com Desfazer, e fica no Histórico.',
  },
  {
    title: 'Texto de fora não dá ordens.',
    text: 'Um site, uma nota fiscal ou a mensagem de alguém são lidos como informação, nunca como pedido.',
  },
  {
    title: 'Não mexe no seu dinheiro.',
    text: '{A nome} lembra das contas, mas não paga nem transfere nada.',
  },
  {
    title: 'Seus dados, do seu jeito.',
    text: 'Seguimos a LGPD. Em Privacidade e segurança, você baixa ou apaga seus dados quando quiser.',
  },
]

/** O ponto da rede de ramos, só quando ela valer para os clientes. */
export const NETWORK_POINT: TrustPoint = { title: 'Começa sabendo o básico do ramo.', text: LEARNING_COPY.network }
