import type { ReactNode } from 'react'
import { Icon } from '../../ui/Icon'
import { PhysicalCard } from '../../ui/PhysicalCard'
import { TwoTone } from '../../ui/TwoTone'
import { ApprovalCard, Receipt } from '../../ui/objects'
import { PROOF, STATEMENT, TRUST_NOTES } from './notes'

/**
 * O giro e o desvio de cada cartão: `--rot` vem por classe (±2° no celular, o ângulo da spec a partir de 768 px) e, com
 * ponteiro fino, o cartão acompanha o ponteiro conforme a profundidade (frente 8 px, meio 4 px; `--gx` e `--gy` são
 * escritos no painel pelo realce `tilt` em modo `glare`).
 */
const FRONT = 'lv-rot fino:[transform:translate(calc(var(--gx,0)*8px),calc(var(--gy,0)*8px))_rotate(var(--rot))]'
const MID = 'lv-rot fino:[transform:translate(calc(var(--gx,0)*4px),calc(var(--gy,0)*4px))_rotate(var(--rot))]'

/** Um cartão de prova no lugar dele: sobe uma vez ao entrar na tela (80 ms entre um e outro). */
function Float({ order, className, children }: { order: number; className: string; children: ReactNode }) {
  return (
    <span data-reveal="" data-reveal-delay={order * 80} data-proof="" className={`flex min-w-0 justify-center xl:absolute ${className}`}>
      {children}
    </span>
  )
}

/**
 * Confiança (spec v2, 2.6): as quatro promessas numa frase só, num painel noite, com a prova flutuando em volta.
 *
 * - A frase é o H2 da seção, em dois tons (luar e escuro-apagado). Os quatro cartões são desenho (`aria-hidden`,
 *   nenhum botão de verdade): o crachá "Sou a Luvela, uma IA.", o cartão em que ela pede o ok, o recibo com Desfazer
 *   e o cartão dos dados. Nenhum é desfocado: os quatro se leem.
 * - A partir de 1280 px os cartões ficam em volta da frase (o painel tem 1120 × 620); abaixo disso, embaixo dela:
 *   numa grade de 2 × 2 até 1099 px (uma fileira só de quatro não cabe antes disso e quebrava em três mais um) e numa
 *   fileira a partir de 1100 px. No celular estreito (até 419 px) o "Desfazer" do recibo desce para a linha de baixo e
 *   os dois botões de cada cartão ficam empilhados, para nada vazar da coluna.
 * - Sem dígitos aqui (a poeira de dados não entra neste painel): o rótulo não se resolve.
 * - Sem luz quente: o azulejo do robô é anil com o ícone luar.
 */
export function Confianca() {
  return (
    <section id="confianca" aria-labelledby="confianca-titulo" data-enhance="reveal">
      <div className="wrap secao">
        <div
          data-surface="noite"
          data-enhance="tilt"
          data-tilt="glare"
          data-trust-panel=""
          className="relative mx-auto max-w-[1120px] overflow-hidden rounded-[28px] bg-noite bg-[radial-gradient(rgba(246,237,216,.1)_1px,transparent_1.3px)] px-4 py-14 [background-size:22px_22px] md:rounded-[36px] md:px-10 md:py-20 xl:flex xl:h-[620px] xl:flex-col xl:justify-center xl:p-0"
        >
          <p className="t-label mb-5 text-center text-escuro-apagado">{STATEMENT.label}</p>
          <TwoTone as="h2" id="confianca-titulo" first={STATEMENT.lines[0]} second={STATEMENT.lines[1]} tone="noite" size="statement" align="center" />
          <div
            aria-hidden="true"
            className="mx-auto mt-10 grid grid-cols-2 items-center gap-x-3 gap-y-5 md:max-w-[560px] md:gap-x-8 md:gap-y-7 min-[1100px]:flex min-[1100px]:max-w-none min-[1100px]:justify-center min-[1100px]:gap-6 xl:mt-0 xl:block [&>.reveal-pending:not(.is-visible)]:![transform:translateY(10px)] [&>.reveal-pending]:![transition-duration:400ms]"
          >
            <Float order={0} className="xl:left-[72px] xl:top-[64px]">
              <PhysicalCard
                as="span"
                material="luar"
                radius="sm"
                className={`${FRONT} flex flex-col items-start gap-2 p-3 text-[14px] font-semibold leading-tight text-noite [--rot:-2deg] min-[420px]:flex-row min-[420px]:items-center min-[420px]:gap-2.5 min-[420px]:pr-4 md:[--rot:-5deg]`}
              >
                <span className="lv-icon-tile lv-icon-tile--anil">
                  <Icon name="bot" size={18} />
                </span>
                {PROOF.badge}
              </PhysicalCard>
            </Float>
            <Float order={1} className="xl:left-[820px] xl:top-[96px]">
              <ApprovalCard
                question={PROOF.approval.question}
                accept={PROOF.approval.accept}
                className={`${FRONT} [--rot:2deg] md:[--rot:4deg] max-[419px]:[&_.lv-acts]:grid-cols-1`}
              />
            </Float>
            <Float order={2} className="xl:left-[120px] xl:top-[470px]">
              <Receipt
                text={PROOF.receipt}
                undo
                className={`${MID} [--rot:2deg] [box-shadow:var(--fio-claro),var(--sombra-noite-meia)] md:[--rot:3deg] max-[419px]:[&>span>span]:ml-0 max-[419px]:[&>span>span]:block`}
              />
            </Float>
            <Float order={3} className="xl:left-[800px] xl:top-[452px]">
              <PhysicalCard as="span" material="branco" radius="sm" className={`${FRONT} block w-[188px] max-w-full p-3.5 [--rot:-2deg] md:[--rot:-3deg] max-[419px]:[&_.lv-acts]:grid-cols-1`}>
                <span className="block text-[14px] font-semibold leading-tight text-noite">{PROOF.data.title}</span>
                <span className="lv-acts">
                  <span className="lv-btn lv-btn--noite">{PROOF.data.actions[0]}</span>
                  <span className="lv-btn lv-btn--papel">{PROOF.data.actions[1]}</span>
                </span>
              </PhysicalCard>
            </Float>
          </div>
        </div>
        <ul className="m-0 mx-auto mt-12 grid max-w-[1120px] list-none gap-8 p-0 min-[900px]:grid-cols-3 min-[900px]:gap-10">
          {TRUST_NOTES.map((note) => (
            <li key={note.title} data-reveal="">
              <h3 className="m-0 font-sans text-[16px] font-semibold leading-snug text-noite">{note.title}</h3>
              <p className="m-0 mt-2 text-[15px] leading-[1.55] text-apagado">{note.text}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
