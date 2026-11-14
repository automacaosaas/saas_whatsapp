import { MOON_DISC, formatUnits, litPath, rimOpacity, rimWidth, visibleFraction } from '../lib/moon'

/**
 * A lua do mês desenhada (lib/moon.ts): o disco (o mês inteiro), o contorno da lua nova (some até 35%) e a parte cheia,
 * que cresce como as fases da lua. As cores vêm do CSS (`moon-*` em index.css): cinza até 79%, tinta noite com
 * `strong`. Qualquer uso desenha pelo menos o fio (um crescente fino que dá para ver neste tamanho); daí em diante a
 * área cheia é o uso. Sempre `aria-hidden`: quem fala o valor é o botão (o nome) ou o medidor em volta (`role="meter"`).
 * Nunca abaixo de 16 px (regra da marca) e nunca com o ponto de luz do símbolo: é medidor, não logo.
 */
export function Moon({ p, size, strong }: { p: number; size: number; strong: boolean }) {
  const width = (rimWidth(size) * 100) / size
  const rim = rimOpacity(p)
  const lit = litPath(visibleFraction(p, size))
  return (
    <svg
      viewBox="0 0 100 100"
      width={size}
      height={size}
      aria-hidden="true"
      focusable="false"
      className="block shrink-0"
      // O uso que a lua mostra agora (com três casas: o uso ínfimo é 0,004, desenhado como o fio).
      data-moon={Number(p.toFixed(3))}
    >
      <path className="moon-disc" d={MOON_DISC} />
      {rim > 0 && (
        <circle
          className="moon-rim"
          cx="50"
          cy="50"
          r={formatUnits(50 - width / 2)}
          fill="none"
          strokeWidth={formatUnits(width)}
          strokeOpacity={rim < 1 ? formatUnits(rim) : undefined}
        />
      )}
      {lit && <path className={strong ? 'moon-lit is-strong' : 'moon-lit'} d={lit} />}
    </svg>
  )
}
