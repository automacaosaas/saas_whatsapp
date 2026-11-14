import { COLORS } from '../../brand'
import { Icon } from '../../ui/Icon'
import { SYMBOL_SMALL } from '../../ui/brandSvg'
import { Thread } from './Thread'
import type { ThreadProps } from './Thread'

const [SYMBOL_W, SYMBOL_H] = SYMBOL_SMALL.box
const SYMBOL_PX = 15

/**
 * A tela do dono (spec v2, 4.6): o app da Luvela. Cabeçalho com o símbolo em uma cor, a conversa (onde aparecem o
 * cartão que pede o ok e os recibos) e a caixa de escrever com o microfone e a lua de uso. Cabeçalho e caixa são
 * desenho (`aria-hidden`); os únicos controles de verdade são os dois botões do cartão.
 *
 * O símbolo é o arquivo desenhado da marca (ui/brandSvg.ts), em noite. Vem direto de lá, e não de `<SiteLogo>`, para
 * a ilha carregar só o corte pequeno do símbolo.
 */
export function OwnerScreen(props: Omit<ThreadProps, 'phone'>) {
  return (
    <>
      <div className="lv-screen-head" aria-hidden="true">
        <span className="lv-icon-tile lv-icon-tile--branco">
          <svg
            width={Math.round(((SYMBOL_PX * SYMBOL_W) / SYMBOL_H) * 100) / 100}
            height={SYMBOL_PX}
            viewBox={`0 0 ${SYMBOL_W} ${SYMBOL_H}`}
            fill={COLORS.noite}
            focusable="false"
            data-logo="symbol-small"
          >
            {SYMBOL_SMALL.paths.map((d, index) => (
              <path key={index} d={d} />
            ))}
          </svg>
        </span>
        <span>
          <span className="lv-screen-head__name !text-[15px]">Luvela</span>
          <span className="lv-screen-head__sub">IA</span>
        </span>
      </div>
      <Thread phone="dono" {...props} />
      <div className="lv-screen-bar lv-screen-bar--app" aria-hidden="true">
        <span className="lv-field">Escreva para a Luvela…</span>
        <span className="lv-usage-moon" />
        <span className="lv-round">
          <Icon name="mic" size={16} />
        </span>
      </div>
    </>
  )
}
