import type { CSSProperties } from 'react'
import { COLORS } from '../../brand'
import { Pill } from '../../ui/Pill'
import { SectionHeader } from '../../ui/SectionHeader'
import { SYMBOL } from '../../ui/brandSvg'
import { ORBIT_PILLS } from './pills'

/** O planeta: o símbolo da Luvela como um planeta pequeno (um disco noite com o crescente luar), desenhado uma vez. */
const PLANET_ID = 'orbita-planeta'

/**
 * Na órbita da sua empresa: um sistema onde tudo gira em torno da Luvela. Embaixo do título, o palco: o planeta da
 * Luvela no meio (o símbolo, em uma cor, sem luz quente) e as onze pílulas em órbitas pontilhadas, vistas de lado.
 *
 * - A partir de 768 px, duas órbitas (5 dentro, 6 fora); no celular, uma órbita só, mais larga que a tela, em volta do
 *   planeta: as pílulas entram por um lado, passam logo abaixo dele e saem pelo outro, e voltam por trás, logo acima.
 * - A frente de cada órbita (o arco de baixo) está mais perto: escala 1, tinta cheia, por cima do planeta. O fundo (o
 *   arco de cima) está mais longe: menor, mais claro, por trás. As pílulas ficam sempre de pé.
 * - As camadas são fixas, sem z-index que muda: o arco de trás das órbitas, o planeta, o arco da frente, as pílulas e,
 *   por cima delas, a metade de cima do planeta (a mesma figura, por `<use>`, cortada ao meio). Uma pílula do fundo só
 *   cruza o planeta pela metade de cima (passa por trás); uma da frente, só pela de baixo (passa na frente).
 * - Movimento (orbitaClient.ts liga; o CSS anima só `transform` e `opacity`, no compositor): ao entrar na tela, as
 *   pílulas saem do planeta uma por vez, na ordem, e vão para a órbita delas; depois o sistema gira devagar. Com
 *   ponteiro fino, o mouse em cima pausa. O botão do canto pausa e retoma. Fora da tela e com a aba escondida, para.
 * - Versão parada (sem JavaScript, com menos movimento, num navegador sem trigonometria no CSS): o mesmo
 *   palco, da mesma altura, com o sistema parado na posição de saída. No celular, onde a órbita passa da tela, as onze
 *   ficam em fileiras dentro do palco.
 * - A lista é uma `<ul>` de onze nomes (não são links nem botões). Órbitas e planeta são decoração.
 */
export function Orbita() {
  return (
    <section id="orbita" aria-labelledby="orbita-titulo" data-enhance="reveal orbita" className="overflow-hidden">
      <div className="wrap secao flex flex-col items-center">
        <SectionHeader
          id="orbita"
          label="O dia a dia"
          title={['Na órbita da sua empresa.', 'Tudo o que gira no seu dia.']}
          sub="Clientes, horários, cobranças, notas: a Luvela acompanha cada coisa e te chama quando precisa."
          align="center"
        />
        <div className="orb" data-orbit-stage="">
          <Rings side="back" />
          <div className="orb__planet" aria-hidden="true" data-orbit-planet="">
            <svg viewBox="0 -13.28 100 100" focusable="false">
              <g id={PLANET_ID}>
                <circle cx="50" cy="36.72" r="50" fill={COLORS.noite} />
                <path d={SYMBOL.paths[0]} fill={COLORS.luar} />
              </g>
            </svg>
          </div>
          <Rings side="front" />
          <ul className="orb__list" data-orbit-pills="">
            {ORBIT_PILLS.map((pill, index) => (
              <li key={pill.name} data-ring={pill.ring} style={{ '--s': +(pill.slot / 360).toFixed(4), '--i': index } as CSSProperties}>
                <span className="orb__x">
                  <span className="orb__y">
                    <Pill tone="branco" icon={pill.icon}>
                      {pill.name}
                    </Pill>
                  </span>
                </span>
              </li>
            ))}
          </ul>
          <div className="orb__planet orb__planet--top" aria-hidden="true">
            <svg viewBox="0 -13.28 100 100" focusable="false">
              <use href={`#${PLANET_ID}`} />
            </svg>
          </div>
          {/* O mesmo botão de pausar da vitrine (o ícone é do CSS: barras, e um triângulo quando está pausado). */}
          <button type="button" className="vt__btn vt__btn--auto orb__toggle" data-orbit-toggle="" aria-pressed="false" aria-label="Pausar a órbita" hidden>
            <span />
          </button>
        </div>
      </div>
    </section>
  )
}

/**
 * Metade das órbitas pontilhadas (o arco de trás, por baixo do planeta, ou o da frente, por cima). As elipses têm o
 * tamanho de verdade em cada largura (o CSS dá `rx` e `ry`; o SVG não escala), então os pontos ficam redondos.
 */
function Rings({ side }: { side: 'back' | 'front' }) {
  return (
    <svg className={`orb__rings orb__rings--${side}`} aria-hidden="true" focusable="false" data-orbit-rings={side}>
      <ellipse className="orb__ring orb__ring--in" cx="50%" cy="50%" rx="240" ry="64" />
      <ellipse className="orb__ring orb__ring--out" cx="50%" cy="50%" rx="480" ry="160" />
    </svg>
  )
}
