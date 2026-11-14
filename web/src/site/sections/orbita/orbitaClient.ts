import type { Enhancer } from '../../enhance/types'

/**
 * O realce `orbita` (na `<section id="orbita">`, para carregar uma tela antes do palco): liga e desliga o giro de "Na
 * órbita da sua empresa", sem JavaScript por quadro. Quem desenha e anima é o CSS (site.css, bloco "Na órbita": só
 * `transform` e `opacity`, no compositor); aqui só os estados do palco (`[data-orbit-stage]`):
 *
 * - `data-orbit="ready"`: as pílulas recolhidas no planeta, esperando. Só é posto com o palco inteiro fora da tela (no
 *   celular, a versão parada são fileiras: a troca para a órbita acontece onde ninguém vê, sem deslocar nada).
 * - `data-orbit="run"`: o palco entrou na tela (35% à vista): as pílulas saem do planeta uma por vez e o sistema gira.
 * - `data-orbit="spin"`: o palco já estava à vista quando o realce ligou (a página abriu ali), a partir de 768 px: o
 *   sistema começa a girar de onde está, sem a entrada. No celular, as fileiras ficam até o palco sair da tela.
 * - `data-orbit-off`: fora da tela ou com a aba escondida, tudo para. `data-orbit-paused`: o botão pausou o giro.
 *
 * O botão (`data-orbit-toggle`, `aria-pressed`) só aparece quando há giro. Com menos movimento, com economia de dados
 * ou num navegador sem trigonometria no CSS, nada liga: fica a versão parada que o servidor desenhou. Desligar devolve a
 * versão parada.
 */
export const ORBIT_TRIG = 'transform: translate(calc(cos(0deg) * 1px))'
/** A parte do palco à vista para a entrada tocar. */
export const ORBIT_ENTER_RATIO = 0.35
const WIDE = '(min-width: 768px)'

const enhance: Enhancer = (root, ctx) => {
  const doc = root.ownerDocument
  const win = doc.defaultView
  const stage = root.querySelector<HTMLElement>('[data-orbit-stage]')
  const supported = typeof win?.CSS?.supports === 'function' && win.CSS.supports(ORBIT_TRIG) && typeof IntersectionObserver === 'function'
  if (!stage || ctx.motion === 'reduced' || ctx.saveData || !supported) return () => undefined

  const button = stage.querySelector<HTMLButtonElement>('button[data-orbit-toggle]')
  let visible = false

  const off = () => stage.toggleAttribute('data-orbit-off', !visible || doc.visibilityState === 'hidden')
  const start = (state: 'run' | 'spin') => {
    stage.dataset.orbit = state
    if (button) button.hidden = false
  }

  const observer = new IntersectionObserver(
    (entries) => {
      const entry = entries[entries.length - 1]
      visible = entry.isIntersecting
      const state = stage.dataset.orbit
      if (!state) {
        if (!visible) stage.dataset.orbit = 'ready'
        else if (win?.matchMedia?.(WIDE).matches) start('spin')
      } else if (state === 'ready' && visible && entry.intersectionRatio >= ORBIT_ENTER_RATIO) start('run')
      off()
    },
    { threshold: [0, ORBIT_ENTER_RATIO] },
  )
  observer.observe(stage)

  const onToggle = () => {
    const paused = button?.getAttribute('aria-pressed') !== 'true'
    button?.setAttribute('aria-pressed', String(paused))
    stage.toggleAttribute('data-orbit-paused', paused)
  }
  button?.addEventListener('click', onToggle)
  doc.addEventListener('visibilitychange', off)

  return () => {
    observer.disconnect()
    button?.removeEventListener('click', onToggle)
    doc.removeEventListener('visibilitychange', off)
    delete stage.dataset.orbit
    stage.removeAttribute('data-orbit-off')
    stage.removeAttribute('data-orbit-paused')
    if (button) {
      button.hidden = true
      button.setAttribute('aria-pressed', 'false')
    }
  }
}

export default enhance
