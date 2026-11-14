/**
 * As perguntas (spec v2, 2.8), no presente. Modelos com marcadores (`{A nome}`, `{pro}`, `{studio}`): `faqItems()`
 * devolve o texto pronto. Oito no build do app; sete na vitrine (a do aplicativo fala de instalar o app, que a vitrine
 * ainda não tem). Os preços vêm do catálogo.
 */
import { fill } from '../../brand'
import type { SiteMode } from '../../brand'
import { IDENTIDADE_IA } from '../../data/cenario'
import { paidPrices } from '../planos/cards'
import type { PlansCatalog } from '../planos/cards'

export interface FaqItem {
  readonly q: string
  readonly a: string
  /** Âncora da pergunta (o rodapé aponta para `#instalar`). */
  readonly id?: string
  /** Só no build do app. */
  readonly appOnly?: boolean
}

export const FAQ: readonly FaqItem[] = [
  {
    q: '{A nome} é uma pessoa?',
    a: 'Não. {A nome} é uma inteligência artificial e diz isso logo na primeira mensagem, para você e para os seus clientes. As decisões importantes continuam com você.',
  },
  {
    q: 'Preciso entender de tecnologia?',
    a: 'Não. Você conversa por texto ou áudio, como numa troca de mensagens. Não tem planilha nem configuração para montar.',
  },
  {
    q: 'O que ela faz sem perguntar?',
    a: 'Só o que é seu e tem volta: anotar no Cérebro ou marcar um lembrete com o que você disse. Tudo aparece com recibo e Desfazer. Mensagem para cliente, cobrança e conta a pagar viram um cartão, e você decide com um toque.',
  },
  {
    q: 'Ela atende os meus clientes no WhatsApp?',
    a: `Atende, no WhatsApp da sua empresa. Ela se apresenta como ${IDENTIDADE_IA}, responde com o que está no Cérebro e te chama quando o assunto pede.`,
  },
  {
    q: 'Ela mexe no meu dinheiro?',
    a: 'Não. Ela prepara a cobrança no Pix e envia com o seu ok. O pagamento cai direto na sua conta.',
  },
  {
    q: 'Tem aplicativo para o celular?',
    a: 'Tem. Abra o site no celular e escolha “Instalar app” ou “Adicionar à tela de início” no menu do navegador. Ele abre como um app, sem passar pela loja.',
    id: 'instalar',
    appOnly: true,
  },
  {
    q: 'Meus dados ficam seguros?',
    a: 'Seguimos a LGPD. Em Privacidade e segurança, você baixa ou apaga seus dados quando quiser.',
  },
  {
    q: 'Quanto custa?',
    a: 'Você começa grátis. O Pro custa {pro} por mês e o Studio, {studio}.',
  },
]

/** As perguntas do build, com o nome e os preços no lugar. */
export function faqItems(mode: SiteMode, catalog?: PlansCatalog): FaqItem[] {
  const prices = paidPrices(catalog)
  const ready = (text: string) => fill(text.replace('{pro}', prices.pro).replace('{studio}', prices.studio))
  return FAQ.filter((item) => mode === 'app' || !item.appOnly).map((item) => ({ ...item, q: ready(item.q), a: ready(item.a) }))
}
