import { HERO_ID } from '../data/sections'
import { MainCta } from '../ui/MainCta'
import { TwoTone } from '../ui/TwoTone'
import { HeroStage } from './HeroStage'
import { dustVars } from './cardVars'
import { DUST_SIZE_IDS, dustField } from './dust'
import type { DustField } from './dust'

/** O texto do herói (spec v2, 1.1). Final: não muda com o build (só o botão muda, dentro do `MainCta`). */
export const HERO_COPY = {
  title: ['Sua empresa em órbita.', 'A Luvela no centro.'],
  sub: 'A IA que gerencia o dia a dia: atende seus clientes, organiza a agenda, cobra e avisa. Você só confirma.',
} as const

/** O bloco de um campo: do tamanho do campo, centrado no herói. A cor e a máscara vêm do CSS (`.hero__dust-field`). */
function DustBlock({ field }: { field: DustField }) {
  return <span className={`hero__dust-field hero__dust-field--${field.size}`} style={{ width: field.width, height: field.height, marginLeft: -field.width / 2 }} />
}

/**
 * A poeira de dados (spec 1.2 e 4.7): 0s e 1s bem fracos no céu inteiro do herói, parte do quadro parado. Um campo por
 * largura (o CSS mostra um), com um dígito por posição das listas `x` e `y` de um `<text>`: um nó para o campo todo.
 *
 * O campo é a máscara de um bloco luar (hero/digits.ts explica por quê: como texto solto, a poeira virava o LCP no
 * lugar do H1); a imagem de cada campo vem numa variável CSS posta na seção (`dustVars`, hero/cardVars.ts). A lanterna
 * (ponteiro fino, a partir de 1024 px) é um segundo bloco com a MESMA máscara, mais aceso, que só aparece em volta do
 * ponteiro: nenhuma cópia dos dígitos. Tudo `aria-hidden`, e nenhum texto na página.
 */
function Dust() {
  const fields = DUST_SIZE_IDS.map((size) => dustField(size))
  return (
    <>
      <div className="hero__dust" aria-hidden="true">
        {fields.map((field) => (
          <DustBlock key={field.size} field={field} />
        ))}
      </div>
      <div className="hero__lantern" aria-hidden="true">
        {fields
          .filter((field) => field.size !== 'phone')
          .map((field) => (
            <DustBlock key={field.size} field={field} />
          ))}
      </div>
    </>
  )
}

/**
 * O herói (spec v2, seção 1): quatro coisas no céu da noite. O H1 em dois tons, uma linha de apoio, um botão e uma
 * composição (o planeta, as duas órbitas, os cartões). Sem rótulo, sem caixa de pedido, sem legenda, sem estado.
 *
 * O H1 é texto do servidor e nunca é animado (é o LCP). O texto vem sempre antes do palco no DOM e nada o cobre.
 * `data-surface="noite"` troca as sombras, o foco e a pílula de estado para a versão de noite.
 */
export function HeroSection() {
  return (
    <section id={HERO_ID} aria-labelledby={`${HERO_ID}-titulo`} className="hero" data-surface="noite" style={dustVars()}>
      <Dust />
      <div className="hero__copy wrap">
        <TwoTone as="h1" id={`${HERO_ID}-titulo`} first={HERO_COPY.title[0]} second={HERO_COPY.title[1]} tone="noite" size="h1" align="center" />
        <p className="t-sub hero__sub">{HERO_COPY.sub}</p>
        <MainCta place="hero" className="hero__cta" />
      </div>
      <HeroStage />
    </section>
  )
}
