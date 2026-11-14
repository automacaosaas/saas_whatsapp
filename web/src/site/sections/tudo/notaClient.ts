import type { Enhancer } from '../../enhance/types'
import { NOTA_ALT } from './tiles'
import type { NotaFace } from './tiles'

/**
 * O interruptor Papel / Lida da nota fiscal (spec v2, 2.4; realce `nota`), sem React. A raiz é o azulejo 04
 * (`[data-enhance="nota"]`, com `data-nota="papel|lida"`): o CSS gira o papel quando o atributo muda. Aqui só o estado:
 *
 * - cada botão (`[data-nota-pick]`) é um `aria-pressed`: apertar um solta o outro e troca `data-nota` na raiz;
 * - a frase do leitor de tela (`[data-tile-alt="04"]`, uma região educada) passa a descrever a face à mostra;
 * - desligar devolve o papel (o que o servidor desenhou).
 */
const isFace = (value: string | undefined): value is NotaFace => value === 'papel' || value === 'lida'

const enhance: Enhancer = (root) => {
  const buttons = Array.from(root.querySelectorAll<HTMLButtonElement>('button[data-nota-pick]'))
  if (!buttons.length) return () => undefined
  const alt = root.closest('li')?.querySelector<HTMLElement>('[data-tile-alt]') ?? null

  const show = (face: NotaFace, announce: boolean) => {
    root.dataset.nota = face
    for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.notaPick === face))
    if (alt && (announce || alt.textContent !== NOTA_ALT[face])) alt.textContent = NOTA_ALT[face]
  }

  const onClick = (event: Event) => {
    const face = (event.currentTarget as HTMLElement).dataset.notaPick
    if (isFace(face) && root.dataset.nota !== face) show(face, true)
  }
  for (const button of buttons) button.addEventListener('click', onClick)

  return () => {
    for (const button of buttons) button.removeEventListener('click', onClick)
    show('papel', false)
  }
}

export default enhance
