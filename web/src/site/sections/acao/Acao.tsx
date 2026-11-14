import type { CSSProperties } from 'react'
import { Island } from '../../Island'

/**
 * "A Luvela em ação" (spec v2, 2.2 e 3): a folha clara que sobe por cima do herói. O título ("A Luvela em ação." /
 * "Escolha uma situação."), o seletor e os dois celulares são a ilha `acao` (sections/acao/AcaoStage.tsx), a única
 * parte da página em que o React roda no navegador: o título divide a coluna com as situações a partir de 1024 px, por
 * isso mora dentro dela (o HTML do servidor já traz tudo, com o `id` que a `<section>` cita).
 *
 * O invólucro da ilha é `data-scrub="rise"`: o realce `scrub` escreve `--p` (0 a 1) pela rolagem e os celulares sobem
 * e se endireitam lendo `--p`. O servidor escreve o descanso (`--p:1`): sem JavaScript e com menos movimento, os
 * celulares já estão no lugar. Sem luz quente nesta seção.
 */
export function Acao() {
  return (
    <section id="acao" aria-labelledby="acao-titulo" data-enhance="reveal" className="overflow-x-clip">
      <div className="wrap secao">
        <div data-enhance="scrub" data-scrub="rise" style={{ '--p': 1 } as CSSProperties}>
          <Island name="acao" />
        </div>
      </div>
    </section>
  )
}
