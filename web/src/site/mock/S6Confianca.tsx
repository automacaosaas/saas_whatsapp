import { Check } from 'lucide-react'
import { LazyMotion, MotionConfig, domAnimation } from 'motion/react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { fill } from '../brand'
import { AppearItem } from './Appear'
import { APP_MUTED, PILL_PRIMARY, PILL_SECONDARY, TEXT_LOOK } from './classes'
import { GhostPointer, SceneFrame } from './SceneFrame'
import { IDLE_GHOST_MS, PERSONA, SAVING_MS, S6_STEPS, S6_TEXT } from './scripts'
import { AgentRow, AgentText, ApprovalCardLook, LookButton, OwnerBubble, ReceiptLine } from './ui'
import { useIdleAction, useScene } from './useScene'
import type { Scene, SceneOptions } from './useScene'

/**
 * S6 · Confiança (docs/MIRA_SITE.md, seções 4.8 e 9.8): o cartão de aprovação (N2) do app para um dado de pagamento,
 * com os quatro passos embaixo (as linhas do Runner). A cena espera a pessoa: "Anotar" e "Agora não" funcionam no
 * exemplo (só estado local, nada vai para servidor). Sem toque em 6 s com a cena à vista, o ponteiro fantasma aperta
 * "Anotar" (nunca com menos movimento).
 *
 * É a ilha `confianca` (anexo A.1.2): sem props, com os próprios provedores de movimento.
 */

export type S6Decision = 'waiting' | 'saving' | 'saved' | 'dismissed'
type Ghost = 'idle' | 'moving' | 'pressing'

type StepState = 'pending' | 'done' | 'waiting' | 'after' | 'nothing'

function stepStates(scene: Scene<'ask' | 'reply' | 'end'>, decision: S6Decision): StepState[] {
  const asked = scene.has('ask')
  const carded = scene.has('reply')
  const saved = decision === 'saved'
  return [
    asked ? 'done' : 'pending',
    carded ? 'done' : 'pending',
    saved || decision === 'dismissed' ? 'done' : carded ? 'waiting' : 'pending',
    saved ? 'done' : decision === 'dismissed' ? 'nothing' : carded ? 'after' : 'pending',
  ]
}

function StepChip({ state, waiting }: { state: StepState; waiting: string }) {
  const base = 'inline-flex shrink-0 items-center gap-1 rounded-full px-2 py-1 font-mono text-[12px] uppercase leading-none tracking-[0.06em]'
  if (state === 'done') {
    return (
      <span className={`${base} bg-emerald-50 text-[#065F46]`}>
        <Check size={13} aria-hidden="true" />
        <span className="sr-only">Feito</span>
      </span>
    )
  }
  if (state === 'nothing') return <span className={`${base} bg-slate-100 text-[#5B6B86]`}>Descartado</span>
  if (state === 'pending') return <span className={`${base} text-[#5B6B86]`}>—</span>
  return (
    <span className={`${base} ${state === 'waiting' ? 'bg-amber-50 text-amber-900' : 'border border-dashed border-[#7A7970] text-[#5E5D56]'}`}>
      {waiting}
    </span>
  )
}

export function S6Scene(props: SceneOptions = {}) {
  const [decision, setDecision] = useState<S6Decision>('waiting')
  const [touched, setTouched] = useState(false)
  const [ghost, setGhost] = useState<Ghost>('idle')
  const reset = useCallback(() => {
    setDecision('waiting')
    setTouched(false)
    setGhost('idle')
  }, [])
  const scene = useScene(S6_STEPS, { ...props, onReset: reset })
  const { has } = scene
  const body = useRef<HTMLDivElement>(null)
  const result = useRef<HTMLDivElement>(null)
  const live = scene.hydrated && scene.finished

  const accept = useCallback(() => setDecision('saving'), [])

  useEffect(() => {
    if (decision !== 'saving') return
    const timer = setTimeout(() => setDecision('saved'), SAVING_MS)
    return () => clearTimeout(timer)
  }, [decision])

  // O resultado recebe o foco quando a decisão foi da pessoa (os botões sumiram).
  useEffect(() => {
    if (touched && (decision === 'saved' || decision === 'dismissed')) result.current?.focus({ preventScroll: true })
  }, [decision, touched])

  useIdleAction(live && scene.inView && !scene.reduced && decision === 'waiting' && !touched && ghost === 'idle', IDLE_GHOST_MS, () =>
    setGhost('moving'),
  )
  useEffect(() => {
    if (ghost === 'idle') return
    const timer = setTimeout(
      () => {
        if (ghost === 'moving') setGhost('pressing')
        else {
          setGhost('idle')
          accept()
        }
      },
      ghost === 'moving' ? 700 : 160,
    )
    return () => clearTimeout(timer)
  }, [ghost, accept])

  const decide = (next: 'accept' | 'dismiss') => () => {
    setTouched(true)
    setGhost('idle')
    if (next === 'accept') accept()
    else setDecision('dismissed')
  }

  // A região `status` só fala o que a pessoa fez (o "Anotar" do ponteiro fantasma é demonstração: não fala nada).
  const said =
    decision === 'saved' ? S6_TEXT.receipt : decision === 'dismissed' ? S6_TEXT.nothing : decision === 'saving' ? S6_TEXT.saving : ''
  const status = touched ? said : ''
  const states = stepStates(scene, decision)

  return (
    <div>
      <SceneFrame
        screen={S6_TEXT.screen}
        caption={S6_TEXT.caption}
        status={status}
        time={scene.time}
        playing={scene.playing}
        onReplay={live && !scene.reduced ? scene.replay : null}
        replayLabel="Ver de novo: o cartão"
        bodyRef={body}
        sceneRef={scene.ref}
        overlay={
          ghost !== 'idle' ? <GhostPointer target="accept" pressing={ghost === 'pressing'} container={body} layoutKey={ghost} /> : null
        }
      >
        <ol aria-label="Conversa de exemplo" className="flex flex-col gap-4">
          <AppearItem show={has('ask')}>
            <OwnerBubble who={PERSONA.name}>{S6_TEXT.ask}</OwnerBubble>
          </AppearItem>
          <AppearItem show={has('reply')}>
            <AgentRow>
              <AgentText>{S6_TEXT.reply}</AgentText>
              <div ref={result} tabIndex={-1} className="mt-3 outline-none">
                {decision === 'saved' ? (
                  <ReceiptLine text={S6_TEXT.receipt}>
                    <span aria-hidden="true" className="flex gap-x-3">
                      <span className={TEXT_LOOK}>Corrigir</span>
                      <span className={TEXT_LOOK}>Desfazer</span>
                    </span>
                  </ReceiptLine>
                ) : (
                  <ApprovalCardLook
                    question={S6_TEXT.card.question}
                    detail={S6_TEXT.card.detail}
                    stake={S6_TEXT.card.stake}
                    dismissed={decision === 'dismissed'}
                  >
                    {decision === 'saving' ? (
                      <p className={`flex min-h-11 items-center text-sm font-medium ${APP_MUTED}`}>{S6_TEXT.saving}</p>
                    ) : (
                      <div className="flex flex-wrap items-center gap-2">
                        <LookButton
                          className={`${PILL_PRIMARY} flex-1 sm:flex-none ${ghost === 'pressing' ? 'scale-[.96]' : ''}`}
                          ghost="accept"
                          onClick={live ? decide('accept') : undefined}
                          label={`${S6_TEXT.card.accept} (exemplo)`}
                        >
                          {S6_TEXT.card.accept}
                        </LookButton>
                        <LookButton
                          className={`${PILL_SECONDARY} flex-1 sm:flex-none`}
                          onClick={live ? decide('dismiss') : undefined}
                          label={`${S6_TEXT.card.dismiss} (exemplo)`}
                        >
                          {S6_TEXT.card.dismiss}
                        </LookButton>
                      </div>
                    )}
                  </ApprovalCardLook>
                )}
              </div>
            </AgentRow>
          </AppearItem>
        </ol>
      </SceneFrame>

      <ol aria-label={fill('O que {a nome} faz com um dado de pagamento')} className="mt-5 space-y-2">
        {S6_TEXT.steps.map((step, i) => {
          const state = states[i]
          const title = state === 'nothing' ? S6_TEXT.nothing : step.title
          return (
            <li key={step.title} className="flex min-h-14 items-center gap-3 rounded-2xl bg-white/70 px-3 py-2.5 ring-1 ring-[#CFCEC6]">
              <span
                aria-hidden="true"
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[#CFCEC6] bg-[#F2F1EC] font-mono text-[12px] text-[#26282E]"
              >
                {i + 1}
              </span>
              <span className={`min-w-0 flex-1 text-[15px] ${state === 'pending' ? 'text-[#5E5D56]' : 'text-[#0B1530]'}`}>{title}</span>
              <StepChip state={state} waiting={step.waiting} />
            </li>
          )
        })}
      </ol>
    </div>
  )
}

/** A ilha do 06: a cena S6 e os quatro passos, com os provedores de movimento próprios. */
export function S6Confianca() {
  return (
    <MotionConfig reducedMotion="user">
      <LazyMotion features={domAnimation}>
        <S6Scene />
      </LazyMotion>
    </MotionConfig>
  )
}
