import type { CSSProperties } from 'react'
import { RobotFace } from '../../../components/robot/RobotFace'
import { ROBOT_SIZE } from '../../../components/robot/geometry'
import { tipCircle } from '../../../components/robot/look'
import { PhysicalCard } from '../../ui/PhysicalCard'
import { Pill } from '../../ui/Pill'
import { SiteLogo } from '../../ui/SiteLogo'
import { HELLO } from './copy'

/** Onde fica a ponta da antena dentro do rosto (em % do desenho): a âncora da luz desta tela. */
const TIP = tipCircle('dots')
const TIP_AT: CSSProperties = { left: `${(TIP.x / ROBOT_SIZE) * 100}%`, top: `${(TIP.y / ROBOT_SIZE) * 100}%` }

/** As variáveis de movimento, calculadas de `--p` (0 fechado, 1 aberto): `--t` é a aba, `--u` é o cartão. */
const VARS = '[--t:clamp(0,calc(var(--p)/.45),1)] [--u:clamp(0,calc((var(--p)_-_.3)/.7),1)]'

const TRIANGLE_DOWN = '[clip-path:polygon(0_0,100%_0,50%_100%)]'
const TRIANGLE_UP = '[clip-path:polygon(50%_0,100%_100%,0_100%)]'
const ONE_SIDE = '[backface-visibility:hidden] [-webkit-backface-visibility:hidden]'

/**
 * O envelope (spec v2, 2.9): o objeto que fecha a página. Um envelope noite que abre com a rolagem e de onde sai um
 * cartão papel com o rosto da Luvela e a frase dela. Tudo em CSS, decoração (`aria-hidden`): a frase é repetida em
 * texto de verdade pela seção.
 *
 * Camadas, de trás para a frente: a sombra no chão; o fundo; a aba aberta (o avesso anil, atrás do cartão); o cartão;
 * o bolso com o corte em V; a aba fechada (noite, com o símbolo luar na ponta, só enquanto está fechado).
 *
 * Movimento: `data-scrub="open"` no corpo do envelope (`[data-envelope]`; a caixa em volta, `[data-envelope-box]`, só
 * reserva o espaço para onde o cartão sobe): enhance/scrub.ts escreve `--p` de 0 a 1 enquanto o topo do envelope vai
 * de 85% a 40% da janela. A aba é uma só, desenhada duas vezes (a frente e o avesso), e cada face se esconde quando fica de
 * costas: de 0 a 0,45 ela gira 180° na dobra; de 0,3 a 1 o cartão sobe. Só `transform`. O servidor escreve `--p:1`
 * (aberto): é o que fica sem JavaScript e com menos movimento.
 *
 * A luz: a ponta da antena do rosto (urucum) é a única luz quente desta tela; a âncora `data-light="comecar"` marca
 * o lugar dela (o desenho do robô não é editado aqui). O realce `face` (faceClient.ts) dá a piscadela quando o cartão
 * termina de sair.
 */
export function Envelope() {
  return (
    <div data-envelope-box="" aria-hidden="true" className="relative mx-auto h-[330px] w-[300px] md:h-[460px] md:w-[440px]">
      {/* A sombra no chão. */}
      <span className="absolute -bottom-2.5 left-[10%] h-[22px] w-[80%] rounded-[50%] bg-[rgba(11,21,48,.28)] blur-[18px]" />
      <div
        data-envelope=""
        data-enhance="scrub face"
        data-scrub="open"
        style={{ '--p': 1 } as CSSProperties}
        className={`absolute inset-x-0 bottom-0 h-[206px] [perspective:900px] md:h-[300px] ${VARS}`}
      >
        {/* O fundo do envelope. */}
        <span className="absolute inset-0 rounded-b-[14px] bg-noite [box-shadow:inset_0_0_0_1px_rgba(246,237,216,.06),var(--borda-noite)]" />
        {/* A aba aberta: o avesso do papel, para cima, atrás do cartão. */}
        <span
          data-envelope-flap="aberta"
          className={`absolute inset-x-0 bottom-full h-[52%] origin-bottom bg-anil [transform:rotateX(calc(180deg_-_var(--t)*180deg))] ${TRIANGLE_UP} ${ONE_SIDE}`}
        />
        {/* O cartão que sai. */}
        <PhysicalCard
          material="papel"
          thickness={2}
          elevation={3}
          radius="sm"
          data-envelope-card=""
          className="absolute -top-3 left-5 flex h-[172px] w-[260px] flex-col items-center justify-center gap-2 [transform:translateY(calc(18%_-_var(--u)*76%))] md:-top-3.5 md:left-[30px] md:h-[250px] md:w-[380px] md:gap-3"
        >
          <span className="relative block h-[72px] w-[72px] md:h-24 md:w-24">
            <RobotFace size={96} variant="dots" state="idle" className="h-full w-full" />
            <span data-light="comecar" style={TIP_AT} className="absolute h-0.5 w-0.5 -translate-x-1/2 -translate-y-1/2" />
          </span>
          <Pill tone="branco" size="sm" className="text-[13px] md:min-h-[36px] md:px-3.5 md:text-[14px]">
            {HELLO}
          </Pill>
        </PhysicalCard>
        {/* O bolso da frente, com o corte em V e as dobras. */}
        <span className="absolute inset-0 rounded-b-[14px] bg-[linear-gradient(160deg,#14215A,#0B1530_60%)] [clip-path:polygon(0_0,50%_46%,100%_0,100%_100%,0_100%)]">
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" fill="none" stroke="rgba(246,237,216,.08)" className="absolute inset-0 h-full w-full" focusable="false">
            <path d="M0 100L50 46L100 100" vectorEffect="non-scaling-stroke" />
            <path d="M0 0L50 46L100 0" stroke="rgba(246,237,216,.16)" vectorEffect="non-scaling-stroke" />
          </svg>
        </span>
        {/* A aba fechada: a frente do papel, com o símbolo na ponta. Some de costas (aos 90° do giro). */}
        <span
          data-envelope-flap="fechada"
          className={`absolute inset-x-0 top-0 grid h-[52%] origin-top place-items-center bg-[linear-gradient(180deg,#14215A,#0B1530)] pt-[14%] [transform:rotateX(calc(var(--t)*-180deg))] ${TRIANGLE_DOWN} ${ONE_SIDE}`}
        >
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" fill="none" stroke="rgba(246,237,216,.2)" className="absolute inset-0 h-full w-full" focusable="false">
            <path d="M0 0L50 100L100 0" vectorEffect="non-scaling-stroke" />
          </svg>
          <SiteLogo variant="symbol-small" tone="luar" height={18} />
        </span>
      </div>
    </div>
  )
}
