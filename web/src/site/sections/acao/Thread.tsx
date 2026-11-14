import { useLayoutEffect, useRef, useState } from 'react'
import type { CSSProperties, ReactNode, RefObject } from 'react'
import { Icon } from '../../ui/Icon'
import { ApprovalCard, Bubble, NotaFiscal, PixCard, Receipt } from '../../ui/objects'
import { cx } from '../../ui/tokens'
import type { Row } from './player'
import { DECLINE_LABEL, speakerOf } from './scenes'
import type { PhoneId, Scene, Step } from './scenes'

/**
 * Uma conversa dentro de um celular (spec v2, 3.3 e 3.4): um `<ol>` ancorado embaixo; cada `<li>` começa com quem
 * fala (só para o leitor de tela). A conversa não é uma região viva: o que acontece é dito pelo registro do palco.
 *
 * Movimento: quando uma linha entra (ou o cartão dá lugar ao recibo), a lista inteira desliza até o lugar novo, e as
 * mensagens de cima deslizam junto em vez de pular. Só `transform` e `opacity`: a lista já nasce com a altura nova e
 * um `translateY` que desfaz a diferença, e a transição leva o `translateY` a zero (220 ms). Não é a altura que
 * anima: animar a altura (a linha da grade abrindo) conta como deslocamento de layout a cada quadro, e a cena tocando
 * sozinha estouraria o limite de CLS da página no celular. A linha nova aparece com opacidade; o cartão estala
 * (escala .94 → 1, 260 ms). O que sai (os pontinhos, o cartão) fica por cima, no pé da conversa, e some em 200 ms.
 */

interface LineProps {
  /** `data-msg`: só os passos do roteiro (os pontinhos não). */
  id?: string
  from?: string
  enter: boolean
  /** O cartão: entra estalando. */
  pop?: boolean
  hidden?: boolean
  children: ReactNode
}

const FADE = '[transition:opacity_220ms_var(--ease-ui)]'
const POP = '[transition:opacity_220ms_var(--ease-ui),transform_260ms_var(--ease-pop)]'

/** O navegador precisa ter calculado o estado de partida antes da troca: sem isso não há transição. */
function useEntered<T extends HTMLElement>(enter: boolean): [boolean, RefObject<T | null>] {
  const [entered, setEntered] = useState(!enter)
  const ref = useRef<T | null>(null)
  useLayoutEffect(() => {
    if (entered) return
    void ref.current?.offsetHeight
    setEntered(true)
  }, [entered])
  return [entered, ref]
}

/** Uma linha da conversa: aparece com opacidade (o cartão, estalando). */
function Line({ id, from, enter, pop = false, hidden = false, children }: LineProps) {
  const [entered, ref] = useEntered<HTMLLIElement>(enter)
  return (
    <li
      ref={ref}
      data-msg={id}
      data-from={from}
      aria-hidden={hidden ? true : undefined}
      className={cx(pop ? POP : FADE, entered ? 'opacity-100' : 'opacity-0', pop && !entered && 'scale-[.94]')}
    >
      {children}
    </li>
  )
}

/** O que saiu da conversa (os pontinhos, o cartão depois do toque): fica no pé, por cima, e some em 200 ms. */
function Ghost({ children }: { children: ReactNode }) {
  const [gone, ref] = useEntered<HTMLDivElement>(true)
  return (
    <div
      ref={ref}
      aria-hidden="true"
      className={cx('pointer-events-none absolute bottom-[10px] left-[10px] right-[10px] [transition:opacity_200ms_var(--ease-ui)]', gone ? 'opacity-0' : 'opacity-100')}
    >
      {children}
    </div>
  )
}

/** Os três pontinhos de quem está digitando: um pulo de cada vez, no máximo dois ciclos, e param no chão. */
function TypingDots({ ms }: { ms: number }) {
  const cycles = ms >= 700 ? 2 : 1
  const cycle = Math.round(ms / cycles)
  return (
    <span className="lv-bubble lv-bubble--outro flex items-end gap-1 !py-2">
      {[0, 1, 2].map((dot) => (
        <span
          key={dot}
          className="flex h-4 w-1.5 animate-[bounce_400ms_both] items-end"
          // Começa no chão (meio ciclo adiantado) e termina no chão: ciclos e meio. Cada ponto sai 70 ms depois.
          style={{ animationDuration: `${cycle}ms`, animationDelay: `${dot * 70 - cycle / 2}ms`, animationIterationCount: cycles - 0.5 } as CSSProperties}
        >
          <span className="h-1.5 w-1.5 rounded-full bg-linha-forte" />
        </span>
      ))}
    </span>
  )
}

/** O anel que pulsa uma vez em volta do botão de aceitar (900 ms), quando o cartão fica à espera. */
function AcceptRing() {
  const [on, ref] = useEntered<HTMLSpanElement>(true)
  return (
    <span
      ref={ref}
      aria-hidden="true"
      className={cx(
        'pointer-events-none absolute bottom-[14px] left-[14px] h-[44px] w-[calc(50%-18px)] rounded-full border-2 border-noite',
        '[transition:opacity_900ms_var(--ease-ui)_260ms,transform_900ms_var(--ease-ui)_260ms]',
        on ? 'scale-x-[1.14] scale-y-[1.3] opacity-0' : 'scale-100 opacity-50',
      )}
    />
  )
}

/** O cartão que sai é desenho (sem botões de verdade), com os botões da altura dos de verdade: a troca não pula. */
const CARD_GHOST = '[&_.lv-btn]:min-h-[44px] [&_.lv-btn]:text-[14px]'

export interface ThreadProps {
  phone: PhoneId
  scene: Scene
  rows: readonly Row[]
  /** A conversa anterior está sumindo (200 ms). */
  fading: boolean
  /** A linha que recebe o foco depois do toque (ganha `tabindex="-1"`). */
  focus: string | null
  /** Com menos movimento o cartão nunca tem botões de verdade. */
  onAccept?: () => void
  onDecline?: () => void
}

interface ContentProps {
  step: Step
  phone: PhoneId
  live: boolean
  focusable: boolean
  ghost?: boolean
  onAccept?: () => void
  onDecline?: () => void
}

function Content({ step, phone, live, focusable, ghost = false, onAccept, onDecline }: ContentProps) {
  const focusProps = focusable ? { tabIndex: -1, 'data-acao-focus': '' } : {}
  switch (step.kind) {
    case 'dia':
      return <span className="lv-day-chip mx-auto block w-fit">{step.text}</span>

    case 'arquivo':
      return (
        <Bubble from="eu" decorative={false} className="flex items-center gap-2">
          <Icon name="file-text" size={16} />
          {step.name}
        </Bubble>
      )

    case 'pix':
      return <PixCard size="compact" payee={step.payee} amount={step.amount} decorative={false} />

    case 'recibo':
      return <Receipt text={step.text} undo={step.undo} tone={step.tone} decorative={false} {...focusProps} />

    case 'cartao': {
      const interactive =
        live && onAccept && onDecline
          ? { onAccept, onDecline, acceptName: `${step.accept} (confirmar na cena)`, declineName: `${DECLINE_LABEL} (recusar na cena)` }
          : undefined
      return (
        <span className="relative block">
          <ApprovalCard
            question={step.question}
            detail={step.detail}
            accept={step.accept}
            decline={DECLINE_LABEL}
            interactive={interactive}
            decorative={ghost}
            className={interactive ? undefined : CARD_GHOST}
          />
          {interactive ? <AcceptRing /> : null}
        </span>
      )
    }

    case 'texto': {
      // No celular do cliente, quem escreve à direita é o dono do aparelho; a Luvela chega pela esquerda nos dois.
      const from = step.who === 'outro' && phone === 'cliente' ? 'eu' : 'outro'
      if (step.thumb === 'nota') {
        return (
          <Bubble from={from} decorative={false} className="flex !max-w-[94%] items-start gap-2.5" {...focusProps}>
            <NotaFiscal face="papel" size="thumb" className="mt-0.5 flex-none" />
            <span>{step.text}</span>
          </Bubble>
        )
      }
      return (
        <Bubble from={from} decorative={false} {...focusProps}>
          {step.text}
        </Bubble>
      )
    }
  }
}

/** O `translateY` que a lista tem agora (no meio de uma transição, o ponto em que ela está). */
function currentShift(el: HTMLElement): number {
  const view = el.ownerDocument.defaultView
  const transform = view ? view.getComputedStyle(el).transform : ''
  const match = /matrix\(([^)]+)\)/.exec(transform ?? '')
  const ty = match ? Number(match[1].split(',')[5]) : 0
  return Number.isFinite(ty) ? ty : 0
}

export function Thread({ phone, scene, rows, fading, focus, onAccept, onDecline }: ThreadProps) {
  const list = useRef<HTMLOListElement>(null)
  const last = useRef<{ height: number; width: number; fading: boolean } | null>(null)

  // A lista mudou de altura (entrou uma linha, o cartão virou recibo): ela nasce no lugar de antes e desliza até o novo.
  useLayoutEffect(() => {
    const el = list.current
    if (!el) return
    const now = { height: el.offsetHeight, width: el.offsetWidth, fading }
    const before = last.current
    last.current = now
    // Nada a deslizar no primeiro desenho, na troca de situação (a conversa some e volta) nem quando a tela mudou de
    // largura (o texto quebrou diferente).
    if (!before || before.fading || fading || before.width !== now.width || before.height === now.height) return
    const from = now.height - before.height + currentShift(el)
    el.style.transition = 'none'
    el.style.transform = `translateY(${from}px)`
    void el.offsetHeight
    el.style.transition = ''
    el.style.transform = ''
  })

  const present = rows.filter((row) => !row.leaving)
  const leaving = rows.filter((row) => row.leaving)

  return (
    <div data-acao-thread={phone} className={cx('lv-thread relative overflow-clip transition-opacity duration-200 ease-ui', fading ? 'opacity-0' : 'opacity-100')}>
      <ol ref={list} className="m-0 flex flex-none list-none flex-col gap-1.5 p-0 [transition:transform_220ms_var(--ease-ui)]">
        {present.map((row) => {
          if (row.kind === 'digitando') {
            return (
              <Line key={row.key} enter hidden>
                <TypingDots ms={row.ms} />
              </Line>
            )
          }
          const { step } = row
          return (
            <Line key={row.key} id={step.id} from={step.kind === 'dia' ? 'dia' : step.kind === 'cartao' || step.kind === 'recibo' ? 'luvela' : step.who} enter={row.enter} pop={step.kind === 'cartao'}>
              <span className="sr-only">{speakerOf(scene, step)}: </span>
              <Content step={step} phone={phone} live={row.live} focusable={focus === row.key} onAccept={onAccept} onDecline={onDecline} />
            </Line>
          )
        })}
      </ol>
      {/* O pé da conversa (onde o cartão aparece): quando ele entra na tela, a cena pode tocar sozinha (useScenePlayer). */}
      <span data-acao-foot="" aria-hidden="true" className="pointer-events-none absolute bottom-0 left-0 h-px w-px" />
      {leaving.map((row) => (
        <Ghost key={row.key}>{row.kind === 'digitando' ? <TypingDots ms={row.ms} /> : <Content step={row.step} phone={phone} live={false} focusable={false} ghost />}</Ghost>
      ))}
    </div>
  )
}
