import type { SectionId } from '../data/sections'

export interface FioProps {
  /** De que seção é o segmento (o herói tem o ramo que sai do pescoço do robô). */
  section: SectionId | 'inicio'
  /** `segment`: o trecho da seção; `branch-hero`: do pescoço até o fio; `branch-chat`: do fio até a antena. */
  kind?: 'segment' | 'branch-hero' | 'branch-chat'
}

/**
 * Os ramos do fio do nexo (docs/MIRA_SITE.md, seção 7): pontilhados, apagados em `dashed` e acesos em `blue` (as
 * classes `.fio-y`/`.fio-x` do site.css). O trecho de cada seção é só CSS (os pseudo-elementos da `<section>`), então
 * `segment` não desenha nada aqui. Sempre `aria-hidden` e sem eventos de ponteiro.
 *
 * - **branch-hero** (dentro da área do palco, `[data-hero="draw"]`): do pescoço do robô (`--hero-neck-y`) desce até a
 *   linha tracejada embaixo do palco. A partir de 1024 px, segue por ela para a esquerda até a beira do palco, desce
 *   pelo vão entre o texto e o palco até o fim do herói e corre pela borda de baixo dele até a linha da margem, onde
 *   começa o trecho do 01: o fio nunca passa por cima do texto do herói. As medidas (`--fio-down`, do palco até o fim
 *   do herói; `--fio-reach`, da beira do palco até a margem) vêm do realce `enhance/fio.ts`. Acende conforme o herói
 *   sai da tela (`--fio-p`, de 0 a 1, posto pelo realce; com menos movimento, 1), um quarto do caminho por trecho.
 * - **branch-chat** (no invólucro do robô do 09, centrado): do porto do 09 corre para a direita pela linha do rótulo até
 *   o centro (a partir de 1024 px) e desce até a ponta da antena. Acende inteiro (`is-lit`) quando a seção fica ≥ 50%
 *   à vista; no fim, o realce avisa o chat (`site:fio-chegou`) e o robô acorda.
 */
export function Fio({ section, kind = 'segment' }: FioProps) {
  if (kind === 'branch-hero') {
    return (
      // O ramo nasce com o rosto (antes dele, não há pescoço de onde sair): aparece na troca para o robô em SVG.
      <span
        aria-hidden="true"
        data-fio-branch="hero"
        data-fio={section}
        className="pointer-events-none absolute inset-0 opacity-0 transition-opacity duration-500 group-data-[phase=face]/hero:opacity-100 motion-reduce:opacity-100"
      >
        {/* 1 · Pescoço → linha embaixo do palco. */}
        <span className="fio-y absolute bottom-0 left-1/2 top-[var(--hero-neck-y)] -translate-x-1/2" />
        <span className="fio-y fio-on absolute bottom-0 left-1/2 top-[var(--hero-neck-y)] -translate-x-1/2 [clip-path:inset(0_0_calc(100%-clamp(0%,var(--fio-p,0)*400%,100%))_0)]" />
        {/* 2 · Pela linha embaixo do palco, para a esquerda, até 12 px antes da beira (1024 px ou mais). */}
        <span className="fio-x absolute bottom-0 left-[-12px] right-1/2 hidden translate-y-1/2 lg:block" />
        <span className="fio-x fio-on absolute bottom-0 left-[-12px] right-1/2 hidden translate-y-1/2 [clip-path:inset(0_0_0_calc(100%-clamp(0%,(var(--fio-p,0)*4-1)*100%,100%)))] lg:block" />
        {/* 3 · Desce pelo vão entre o texto e o palco até o fim do herói. */}
        <span className="fio-y absolute left-[-12px] top-full hidden h-[var(--fio-down,0px)] -translate-x-1/2 lg:block" />
        <span className="fio-y fio-on absolute left-[-12px] top-full hidden h-[var(--fio-down,0px)] -translate-x-1/2 [clip-path:inset(0_0_calc(100%-clamp(0%,(var(--fio-p,0)*4-2)*100%,100%))_0)] lg:block" />
        {/* 4 · Pela borda de baixo do herói, para a esquerda, até a linha da margem (onde começa o trecho do 01). */}
        <span className="fio-x absolute left-[calc(-1*var(--fio-reach,12px))] top-[calc(100%+var(--fio-down,0px))] hidden w-[calc(var(--fio-reach,12px)-12px)] -translate-y-1/2 lg:block" />
        <span className="fio-x fio-on absolute left-[calc(-1*var(--fio-reach,12px))] top-[calc(100%+var(--fio-down,0px))] hidden w-[calc(var(--fio-reach,12px)-12px)] -translate-y-1/2 [clip-path:inset(0_0_0_calc(100%-clamp(0%,(var(--fio-p,0)*4-3)*100%,100%)))] lg:block" />
      </span>
    )
  }
  if (kind === 'branch-chat') {
    return (
      <span aria-hidden="true" data-fio-branch="chat" data-fio={section} className="group/fio pointer-events-none absolute inset-0">
        {/* Do porto, pela linha do rótulo, até o centro (1024 px ou mais; o contêiner do 09 mede a largura). */}
        <span className="fio-x fio-on absolute right-1/2 top-[-50px] hidden w-[calc(50cqw+20px)] [clip-path:inset(0_100%_0_0)] [transition:clip-path_500ms_cubic-bezier(.22,1,.36,1)] group-[.is-lit]/fio:[clip-path:inset(0_0_0_0)] md:top-[-58px] lg:block motion-reduce:[clip-path:none]" />
        {/* Do rótulo até a ponta da antena. */}
        <span className="fio-y absolute left-1/2 top-[-48px] h-[50px] -translate-x-1/2 md:top-[-56px] md:h-[60px]" />
        <span className="fio-y fio-on absolute left-1/2 top-[-48px] h-[50px] -translate-x-1/2 [clip-path:inset(0_0_100%_0)] [transition:clip-path_350ms_cubic-bezier(.22,1,.36,1)_500ms] group-[.is-lit]/fio:[clip-path:inset(0_0_0_0)] md:top-[-56px] md:h-[60px] motion-reduce:[clip-path:none]" />
      </span>
    )
  }
  return null
}
