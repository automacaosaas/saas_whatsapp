/**
 * As perguntas do 08 (docs/MIRA_SITE.md, seção 4.10). Modelos com marcadores: passam por `fill()` na hora de mostrar.
 */

export interface FaqItem {
  readonly q: string
  readonly a: string
  /** Âncora do conteúdo (links de outras partes da página). */
  readonly id?: string
}

/** Modelos com marcadores: passam por `fill()` na hora de mostrar. */
export const FAQ: readonly FaqItem[] = [
  {
    q: '{A nome} é uma pessoa?',
    a: 'Não. {A nome} é uma inteligência artificial e diz isso sempre que perguntam. As decisões importantes continuam com você.',
  },
  {
    q: 'Preciso entender de tecnologia?',
    a: 'Não. Você conversa por texto ou áudio, como numa troca de mensagens. Não tem planilha nem configuração para montar.',
  },
  {
    q: 'O que {a nome} faz sem perguntar?',
    a: 'Só o que é seu e tem volta: anotar no Cérebro, marcar um lembrete ou uma conta a pagar com o que você disse. Tudo aparece com recibo e Desfazer. Dado de pagamento, apagar uma informação e o que você não disse com essas palavras viram um cartão, e você decide.',
  },
  {
    q: 'E se {ela} entender errado?',
    a: 'Toque em Corrigir ou em Desfazer no recibo. Você também pode responder “não foi isso”, e {ela} ajusta.',
  },
  {
    q: 'Funciona no WhatsApp?',
    a: 'Ainda não. O atendimento pelo WhatsApp Business está em breve. Hoje você conversa com {a nome} pelo app, no celular ou no computador.',
  },
  {
    q: '{A nome} cobra os meus clientes?',
    a: 'Ainda não. Cobranças por Pix e boleto estão em breve, e cada uma vai esperar o seu ok. Dinheiro, {a nome} não move.',
  },
  {
    q: 'Tem aplicativo para o celular?',
    a: 'Tem. Abra o site no celular e escolha “Instalar app” ou “Adicionar à tela de início” no menu do navegador. Ele abre como um app, sem passar pela loja.',
    id: 'instalar',
  },
  {
    q: 'Meus dados ficam seguros?',
    a: 'Seguimos a LGPD. Em Privacidade e segurança, você baixa ou apaga seus dados quando quiser.',
  },
  {
    q: 'Quanto custa?',
    a: 'Você começa grátis. O Pro custa R$ 97 por mês e o Studio, R$ 197. A assinatura pelo app chega em breve.',
  },
]
