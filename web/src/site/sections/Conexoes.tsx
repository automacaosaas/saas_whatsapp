import { NexoDiagram } from './conexoes/NexoDiagram'
import { NEXO_COPY } from './conexoes/nodes'
import { SectionHeader } from './kit/SectionHeader'
import { CONTAINER, NOTE, SECTION } from './kit/tw'

/**
 * 05 · Conexões (docs/MIRA_SITE.md, seção 4.7): tudo o que a empresa conta, liga e manda vira um Cérebro só. Estática;
 * os sinais que correm pelas ligações são do realce `nexo` (sections/conexoes/nexoClient.ts). O que ainda não
 * funciona aparece tracejado e "em breve", e a nota diz o que isso quer dizer.
 */
export function Conexoes() {
  return (
    <section id="conexoes" aria-labelledby="conexoes-titulo" data-enhance="nexo" className={SECTION}>
      <div className={CONTAINER}>
        <SectionHeader
          id="conexoes"
          title="Tudo ligado ao mesmo Cérebro."
          sub="O que você conta, o seu site, seus áudios e suas notas viram uma coisa só: o Cérebro da sua empresa. Para ligar, basta colar o link do site, mandar um áudio ou enviar uma nota."
        />
        <NexoDiagram />
        <p className={`${NOTE} mt-8 text-center lg:mt-10`}>{NEXO_COPY.note}</p>
      </div>
    </section>
  )
}
