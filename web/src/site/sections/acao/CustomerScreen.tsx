import { CABECALHO_IA } from '../../data/cenario'
import { Icon } from '../../ui/Icon'
import { Thread } from './Thread'
import type { ThreadProps } from './Thread'

/**
 * A tela de quem fala com a empresa (spec v2, 4.6): uma conversa de mensagens genérica, nos nossos tons (sem verde,
 * sem "visto", sem marca de ninguém). O cabeçalho diz com quem a pessoa fala: a empresa, pela Luvela, que se
 * apresenta como assistente virtual (IA). Cabeçalho e barra são desenho (`aria-hidden`); só a conversa é lida.
 */
export function CustomerScreen(props: Omit<ThreadProps, 'phone' | 'onAccept' | 'onDecline'>) {
  return (
    <>
      <div className="lv-screen-head lv-screen-head--branco" aria-hidden="true">
        <Icon name="chevron-left" size={18} className="lv-screen-head__back" />
        <span className="lv-avatar">
          <Icon name="store" size={16} />
        </span>
        <span className="min-w-0">
          <span className="lv-screen-head__name truncate">{props.scene.empresa.nome}</span>
          <span className="lv-screen-head__sub truncate">{CABECALHO_IA}</span>
        </span>
      </div>
      <Thread phone="cliente" {...props} />
      <div className="lv-screen-bar" aria-hidden="true">
        <span className="lv-field">Mensagem</span>
        <Icon name="send" size={18} className="mr-1 text-apagado" />
      </div>
    </>
  )
}
