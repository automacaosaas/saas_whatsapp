/** O texto da etiqueta: as cenas são sempre "A Luvela em ação" (nunca "exemplo", "simulação" ou "demonstração"). */
export const SCENE_TAG = 'A Luvela em ação'

/**
 * A etiqueta mono das cenas fora da seção "A Luvela em ação" (o cartão do Cérebro usa). Sem props. Dentro de um
 * `[data-reveal]`, ela se resolve de 0s e 1s uma vez (`data-decode`, spec v2 4.7).
 */
export function SceneTag() {
  return (
    <p className="t-label lv-tag">
      <span data-decode="">{SCENE_TAG}</span>
    </p>
  )
}
