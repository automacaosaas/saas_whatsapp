import type { CSSProperties, ReactNode } from 'react'
import { COLORS, fill } from '../../brand'
import { AGENDA, ETIQUETA_IA, PIX } from '../../data/cenario'
import { Icon } from '../../ui/Icon'
import { PhysicalCard } from '../../ui/PhysicalCard'
import { Pill } from '../../ui/Pill'
import { SectionHeader } from '../../ui/SectionHeader'
import { AgendaPage, Bubble, NotaFiscal, NoticeCard, PixCard } from '../../ui/objects'
import { CRESCENT_PATH, MOON_VIEWBOX } from '../cerebro/moon'
import { ATENDE, AVISO, NOTA_SWITCH, PERFIL, TILES, VITRINE } from './tiles'
import type { TileId } from './tiles'

/** 01: as duas mensagens, uma por cima da outra. Quem pergunta é a cliente (branco); quem responde é a Luvela. */
function Mensagens() {
  return (
    <span className="block w-[236px]">
      <Bubble from="outro" className="-rotate-2">
        {ATENDE.pergunta}
      </Bubble>
      <Bubble from="eu" tag={ETIQUETA_IA} className="relative -mt-1.5 rotate-[1.5deg] shadow-1">
        {ATENDE.resposta}
      </Bubble>
    </span>
  )
}

/** As duas faces trocam no meio do giro (250 ms), quando o papel está de lado; com menos movimento, cruzam em 200 ms. */
const FACE = 'transition-[opacity,visibility] delay-[250ms] duration-0 motion-reduce:delay-0 motion-reduce:!duration-200'

/**
 * 04: a nota impressa e a nota lida, uma no verso da outra. O invólucro gira (rotateY 180°, 500 ms `ease-ui`) quando o
 * azulejo está em `data-nota="lida"`. As duas faces vêm do servidor; a lida fica invisível até o interruptor.
 */
function NotaVira() {
  return (
    <span className="block rotate-3 [perspective:800px]">
      <span className="relative block transition-transform duration-500 ease-ui motion-safe:group-data-[nota=lida]:[transform:rotateY(180deg)]">
        <NotaFiscal face="papel" rotate={0} data-nota-face="papel" className={`${FACE} group-data-[nota=lida]:invisible group-data-[nota=lida]:opacity-0`} />
        <NotaFiscal
          face="lida"
          rotate={0}
          data-nota-face="lida"
          className={`${FACE} invisible absolute inset-0 opacity-0 group-data-[nota=lida]:visible group-data-[nota=lida]:opacity-100 motion-safe:[transform:rotateY(180deg)]`}
        />
      </span>
    </span>
  )
}

/** 06: o perfil da empresa no Google e um post pronto para o Instagram (os dois nomes ficam no texto ao lado). */
function Vitrine() {
  return (
    <span className="relative block h-[200px] w-[260px]" aria-hidden="true" data-object="vitrine">
      <PhysicalCard as="span" material="branco" radius="sm" elevation={2} className="absolute left-0 top-0 flex w-[236px] -rotate-2 items-center gap-2.5 p-3">
        <span className="lv-icon-tile">
          <Icon name="map-pin" />
        </span>
        <span className="block text-left">
          <span className="block text-[14px] font-semibold leading-tight text-noite">{PERFIL.nome}</span>
          <span className="mt-0.5 block whitespace-nowrap text-[12px] leading-tight text-apagado">{PERFIL.estado}</span>
        </span>
      </PhysicalCard>
      <PhysicalCard as="span" material="branco" radius="sm" elevation={2} className="absolute bottom-0 right-0 block w-[112px] rotate-3 p-2">
        <span className="relative grid aspect-square place-items-center rounded-[10px] bg-papel">
          <svg viewBox={MOON_VIEWBOX} width="68" height="68" fill="none" stroke={COLORS.noite} strokeWidth="3.6" strokeLinecap="round" focusable="false">
            <path d={CRESCENT_PATH} />
          </svg>
          <span className="absolute right-1.5 top-1.5 grid h-6 w-6 place-items-center rounded-full bg-branco text-noite shadow-1">
            <Icon name="camera" size={14} />
          </span>
        </span>
        <span className="mt-2 block h-1 w-[82%] rounded-full bg-linha-forte" />
        <span className="mb-0.5 mt-1.5 block h-1 w-[54%] rounded-full bg-linha" />
      </PhysicalCard>
    </span>
  )
}

const OBJECTS: Record<TileId, () => ReactNode> = {
  '01': () => <Mensagens />,
  '02': () => <AgendaPage weekday={AGENDA.diaDaSemana} day={AGENDA.dia} rows={AGENDA.linhas} className="-rotate-3" />,
  '03': () => <PixCard payee={PIX.recebedor} amount={PIX.valor} />,
  '04': () => <NotaVira />,
  '05': () => <NoticeCard title={AVISO.titulo} body={AVISO.motivo} />,
  '06': () => <Vitrine />,
}

/** A órbita pontilhada atrás do palco: uma elipse só, do tamanho que o CSS dá (`--orx`, `--ory`), pontos de 2,2 px. */
function Orbita() {
  return (
    <svg className="vt__orbit" fill="none" stroke={COLORS.noite} strokeWidth={2.2} strokeLinecap="round" strokeDasharray="0 9" aria-hidden="true" focusable="false">
      <ellipse cx="50%" cy="50%" rx="49.6%" ry="48%" />
    </svg>
  )
}

/**
 * Tudo o que ela faz (spec v2, 2.4; refeita em 13/11 como vitrine): as seis tarefas numa lista de rolagem lateral
 * com encaixe (`scroll-snap`), uma tarefa por vez no centro, grande, e as vizinhas espiando dos lados, menores, mais
 * claras e um pouco mais altas, como se os seis objetos andassem numa órbita pontilhada atrás do palco.
 *
 * - O HTML do servidor é a lista pronta: seis `<li>` com o objeto, o número, o título e as duas linhas, a primeira
 *   centrada. Sem JavaScript ela rola para o lado com a barra nativa; as setas, os planetas e o pausar são
 *   `data-js-only`.
 * - O realce `vitrine` (tudo/vitrineClient.ts) lê a rolagem e escreve em cada `<li>` a distância até o centro
 *   (`--d`, com sinal, e `--a`, sem): o CSS tira daí o tamanho, a altura e a luz do objeto e esconde o texto das
 *   vizinhas. O servidor já escreve os valores da posição inicial. Ele também troca a tarefa sozinho (a cada
 *   `VITRINE_DWELL_MS`), arrasta com o mouse e liga as setas, os planetas e o teclado.
 * - Os objetos são desenho (`aria-hidden`); cada tarefa tem uma frase só para o leitor de tela. No 04 essa frase
 *   acompanha o interruptor Papel / Lida (`data-enhance="nota"`, tudo/notaClient.ts).
 * - O objeto inclina para o ponteiro (`data-enhance="tilt"`). Sem luz quente.
 */
export function Tudo() {
  return (
    <section id="tudo" aria-labelledby="tudo-titulo" data-enhance="reveal">
      <div className="secao">
        <div className="wrap">
          <SectionHeader id="tudo" label="O que ela faz" title={['Tudo o que ela faz.', 'Seis tarefas a menos para você.']} />
        </div>
        <div className="vt" data-enhance="vitrine" data-reveal="">
          <Orbita />
          <ul className="vt__track" data-vitrine-track="" tabIndex={0} aria-label={VITRINE.list}>
            {TILES.map((tile, i) => {
              const nota = tile.n === '04'
              const at = { '--d': i, '--a': Math.min(i, 2.5) } as CSSProperties
              return (
                <li key={tile.n} className="vt__slide relative flex flex-col items-center text-center" style={at} data-current={i === 0 ? '' : undefined}>
                  <div
                    className={`vt__obj relative grid w-full place-items-center${nota ? ' vt__obj--nota group' : ''}`}
                    data-enhance={nota ? 'nota' : undefined}
                    data-nota={nota ? 'papel' : undefined}
                  >
                    <div className="vt__float" data-tile={tile.n} data-enhance="tilt">
                      <div className="lv-tile__obj">{OBJECTS[tile.n]()}</div>
                    </div>
                    {nota ? (
                      <div role="group" aria-label={NOTA_SWITCH.group} data-js-only="" className="vt__switch absolute inset-x-0 flex justify-center gap-1.5">
                        <Pill as="button" tone="branco" pressed data-nota-pick="papel" className="px-4 text-[14px]">
                          {NOTA_SWITCH.papel}
                        </Pill>
                        <Pill as="button" tone="branco" pressed={false} data-nota-pick="lida" className="px-4 text-[14px]">
                          {NOTA_SWITCH.lida}
                        </Pill>
                      </div>
                    ) : null}
                  </div>
                  <div className="vt__text w-full">
                    <p className="t-label text-apagado">{tile.n}</p>
                    <h3 className="vt__title mt-2 font-serif text-noite">{tile.title}</h3>
                    <p className="vt__lines mt-2 text-apagado">
                      {tile.lines[0]}
                      <br />
                      {tile.lines[1]}
                    </p>
                    <p className="sr-only" data-tile-alt={tile.n} aria-live={nota ? 'polite' : undefined}>
                      {fill(tile.alt)}
                    </p>
                  </div>
                </li>
              )
            })}
          </ul>
          <div className="wrap vt__bar" data-js-only="">
            <div className="vt__nav">
              <button type="button" className="vt__btn" data-vitrine-step="-1" aria-label={VITRINE.prev}>
                <span />
              </button>
              <div className="vt__pager" role="group" aria-label={VITRINE.pager}>
                {TILES.map((tile, i) => (
                  <button key={tile.n} type="button" className="vt__pg" data-vitrine-go={i} aria-label={tile.title} aria-current={i === 0 ? 'true' : undefined}>
                    <span className="vt__p" />
                    <span className="vt__nm">{tile.short}</span>
                  </button>
                ))}
              </div>
              <button type="button" className="vt__btn vt__btn--next" data-vitrine-step="1" aria-label={VITRINE.next}>
                <span />
              </button>
            </div>
            {/* Os ícones (setas, pausar e continuar) são desenhados pelo CSS, sem SVG. */}
            <button type="button" className="vt__btn vt__btn--auto" data-vitrine-auto="" aria-label={VITRINE.pause}>
              <span />
            </button>
          </div>
        </div>
      </div>
    </section>
  )
}
