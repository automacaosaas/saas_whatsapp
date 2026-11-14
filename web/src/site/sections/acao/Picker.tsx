import type { Ref } from 'react'
import { Pill } from '../../ui/Pill'
import { SCENE_LIST } from './scenes'
import type { SceneId } from './scenes'

export interface PickerProps {
  current: SceneId
  onPick: (scene: SceneId) => void
  ref?: Ref<HTMLDivElement>
}

/**
 * O nome curto de cada situação, só no celular (abaixo de 768 px): as cinco cabem em duas linhas. O nome inteiro
 * continua sendo o nome acessível do botão (e contém o curto: quem fala "Pix" acha "Cobrança no Pix").
 */
const SHORT_PICK: Record<SceneId, string> = {
  horario: 'Horário',
  pix: 'Pix',
  nota: 'Nota fiscal',
  lembrete: 'Lembrete',
  sumiu: 'Cliente sumiu',
}

/**
 * O seletor de situações (spec v2, 3.2): cinco botões de ligar (`aria-pressed`) num grupo "Situações". A partir de
 * 1024 px é uma lista na coluna da esquerda; de 768 a 1023 px, uma ou duas linhas centradas; no celular, duas linhas
 * com os nomes curtos (nunca uma rolagem escondida). O desenho de cada largura está no site.css (`.lv-acao__pick`).
 * Escolher a que já está apertada toca a cena de novo. Sem JavaScript ele some (`data-js-only`): não existe controle
 * que não faz nada.
 */
export function Picker({ current, onPick, ref }: PickerProps) {
  return (
    <div ref={ref} role="group" aria-label="Situações" data-js-only="" className="lv-acao__pick">
      {SCENE_LIST.map((scene) => {
        const short = SHORT_PICK[scene.id]
        return (
          <Pill key={scene.id} as="button" tone="branco" pressed={scene.id === current} data-scene-pick={scene.id} onClick={() => onPick(scene.id)}>
            {short === scene.pick ? (
              scene.pick
            ) : (
              <>
                <span className="md:hidden" aria-hidden="true">
                  {short}
                </span>
                <span className="max-md:sr-only">{scene.pick}</span>
              </>
            )}
          </Pill>
        )
      })}
    </div>
  )
}
