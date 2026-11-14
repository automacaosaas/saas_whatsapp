import { useEffect, useRef, useState } from 'react'
import { Icon } from '../../ui/Icon'
import { Phone } from '../../ui/Phone'
import { Pill } from '../../ui/Pill'
import { TwoTone } from '../../ui/TwoTone'
import { createTilt } from '../../ui/bits/TiltedCard/tilt'
import { cx } from '../../ui/tokens'
import { Aura } from './Aura'
import { bringIntoView, stageSpan } from './bring'
import { CustomerScreen } from './CustomerScreen'
import { OwnerScreen } from './OwnerScreen'
import { Picker } from './Picker'
import { SCENES, phoneCaption, phoneLabel } from './scenes'
import type { PhoneId, SceneId } from './scenes'
import { useScenePlayer } from './useScenePlayer'

/**
 * A ilha de "A Luvela em ação" (spec v2, 2.2 e 3): o título, o seletor de situações e o palco com os dois celulares. O
 * visitante faz o papel do dono: a cena toca sozinha até a Luvela pedir o ok (menos de 5 s) e espera o toque em Marcar
 * ou Enviar no celular dele. Sem rede, sem IA, sem guardar nada: os roteiros são dados (scenes.ts).
 *
 * - A escolha e a conversa numa tela só (o layout está no site.css, `.lv-acao`). A partir de 1024 px, duas colunas: à
 *   esquerda o título, as situações em lista e a legenda, centrados na altura dos celulares; à direita os celulares
 *   (`[data-acao-stage]` vira `display: contents` e os filhos dele entram na grade: a ordem do Tab não muda). De 768 a
 *   1023 px, empilhado e justo. Abaixo de 768 px, o baralho: um celular na frente, o outro atrás, e um botão troca; as
 *   situações em duas linhas, com os nomes curtos (Picker.tsx).
 * - O título está DENTRO da ilha (é ele que divide a coluna com as situações). O realce `reveal` da seção põe classes
 *   nele, antes ou depois da hidratação: `suppressHydrationWarning` vale só para este elemento, e as props dele nunca
 *   mudam, então o React nunca mexe nessas classes.
 * - O HTML do servidor é a cena `horario` terminada (`data-state="final"`), já no layout de cada largura; o primeiro
 *   desenho no navegador é igual, então hidratar não mexe em nada (zero deslocamento).
 * - `[data-acao-stage]` leva `data-scene`, `data-state` e `data-acao-front` (o celular da frente no baralho).
 * - Os aparelhos são o mesmo HTML em toda largura: 262 × 540, e 300 × 620 numa janela de 1280 × 950 ou mais (site.css):
 *   numa janela mais baixa os menores deixam o título, as situações, os aparelhos e a legenda numa tela só.
 * - Escolher uma situação ou pedir para ver de novo traz o palco para a tela (bring.ts): a cena toca onde o visitante
 *   vê. Um toque no seletor antes de a ilha carregar não se perde (`data-pending-pick`, que o main.ts anota).
 * - A subida na rolagem lê `--p`, que o realce `scrub` escreve no invólucro da ilha (Acao.tsx).
 * - Sem JavaScript: a conversa terminada; no celular, os dois aparelhos empilhados (o `<noscript>` do site.html).
 */

/*
 * As classes dos celulares (o desenho de cada largura está no site.css, bloco "A Luvela em ação"):
 * - `lv-acao__col`: a coluna de um celular. No baralho (< 768 px) fica absoluta no meio do palco, e a da frente
 *   (`data-deck="front"`) sobe com a rolagem; lado a lado (≥ 768 px), a do dono fica por cima.
 * - `lv-acao__tilt`: o aparelho dentro da coluna. No baralho, o lugar da frente ou o de trás (420 ms; a ordem troca no
 *   meio); lado a lado, cada um no seu ângulo, e na rolagem sobem e se endireitam (`--p` de 0 a 1).
 * - `lv-acao__cap`: o rótulo embaixo de cada celular (≥ 768 px; no baralho o botão de trocar faz esse papel). Aparece
 *   no fim da subida.
 */

export function AcaoStage() {
  const head = useRef<HTMLElement>(null)
  const picker = useRef<HTMLDivElement>(null)
  const box = useRef<HTMLDivElement>(null)
  const deck = useRef<HTMLDivElement>(null)
  const hint = useRef<HTMLDivElement>(null)
  const stage = useRef<HTMLDivElement>(null)
  const { state, view, reduced, pick, replay, accept, decline } = useScenePlayer(box)
  const { scene } = view

  // Depois de uma escolha (toque ou teclado), o palco vem para a tela: a cena toca onde o visitante vê.
  const bringing = useRef<() => void>(() => undefined)
  const show = () => {
    bringing.current()
    const measure = () => stageSpan({ head: head.current, pick: picker.current, box: box.current, deck: deck.current, hint: hint.current })
    bringing.current = bringIntoView(measure, stage.current?.ownerDocument.defaultView, reduced)
  }
  const pickAndShow = (id: SceneId) => {
    pick(id)
    show()
  }
  const replayAndShow = () => {
    replay()
    show()
  }
  useEffect(() => () => bringing.current(), [])

  // Um toque no seletor antes de a ilha carregar (main.ts anota em `data-pending-pick`): a situação escolhida toca.
  const pendingRead = useRef(false)
  useEffect(() => {
    if (pendingRead.current) return
    pendingRead.current = true
    const island = stage.current?.closest<HTMLElement>('[data-island]')
    const id = island?.dataset.pendingPick
    if (!island || !id) return
    delete island.dataset.pendingPick
    if (Object.hasOwn(SCENES, id)) pickAndShow(id as SceneId)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- só na montagem
  }, [])

  // O baralho segue a cena; o visitante manda enquanto a cena não trouxer outro aparelho para a frente.
  const deckKey = `${state.scene}:${state.phase}:${view.front}`
  const [chosen, setChosen] = useState<{ key: string; front: PhoneId } | null>(null)
  const front = chosen?.key === deckKey ? chosen.front : view.front
  const bring = (phone: PhoneId) => {
    if (phone !== front) setChosen({ key: deckKey, front: phone })
  }

  // Depois do toque, o foco vai para o recibo (ou para a resposta ao "Agora não"); nunca quando o cartão aparece.
  const focused = useRef<string | null>(null)
  useEffect(() => {
    if (!view.focus) {
      focused.current = null
      return
    }
    if (focused.current === view.focus) return
    focused.current = view.focus
    const root = stage.current
    const doc = root?.ownerDocument
    if (!root || !doc) return
    // Só se o foco estava no cartão (ele some com o botão) ou no celular do dono: quem já foi para outro lugar fica lá.
    const active = doc.activeElement
    const stayed = !active || active === doc.body || Boolean(root.querySelector('[data-phone="dono"]')?.contains(active))
    if (stayed) root.querySelector<HTMLElement>('[data-acao-focus]')?.focus({ preventScroll: true })
  }, [view.focus])

  // O reflexo do vidro acompanha o ponteiro fino (só o reflexo: os celulares não inclinam).
  useEffect(() => {
    const el = box.current
    if (!el || reduced || typeof window.matchMedia !== 'function') return
    if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches) return
    const tilt = createTilt(el, { mode: 'glare' })
    return () => tilt.destroy()
  }, [reduced])

  // Com menos movimento não há cena tocando: nem botões no cartão, nem repetir.
  const canReplay = !reduced && (state.phase === 'final' || state.phase === 'done' || state.phase === 'declined')
  const threads = { scene, fading: view.fading, focus: view.focus }

  return (
    <div className="lv-acao">
      <header ref={head} className="lv-acao__head" data-reveal="" suppressHydrationWarning>
        <TwoTone as="h2" id="acao-titulo" first="A Luvela em ação." second="Escolha uma situação." tone="claro" size="h2" />
      </header>
      <Picker ref={picker} current={state.scene} onPick={pickAndShow} />
      <div ref={stage} data-acao-stage="" data-scene={state.scene} data-state={state.phase} data-acao-front={front} className="lv-acao__stage">
        <div ref={box} className="lv-acao__box">
          <Aura />
          <div data-phone="cliente" data-deck={front === 'cliente' ? 'front' : 'back'} onFocusCapture={() => bring('cliente')} className="lv-acao__col">
            <div className="lv-acao__tilt">
              <Phone size="sm" finish="grafite" time={scene.horas.cliente} label={phoneLabel(scene, 'cliente')} screen="conversa">
                <CustomerScreen rows={view.threads.cliente} {...threads} />
              </Phone>
            </div>
            <p className="lv-acao__cap t-mono text-apagado" aria-hidden="true">
              {phoneCaption(scene, 'cliente')}
            </p>
          </div>
          <div
            data-phone="dono"
            data-deck={front === 'dono' ? 'front' : 'back'}
            onFocusCapture={() => bring('dono')}
            className="lv-acao__col"
          >
            <div className="lv-acao__tilt">
              <Phone size="sm" finish="titanio" time={scene.horas.dono} label={phoneLabel(scene, 'dono')} screen="app">
                <OwnerScreen rows={view.threads.dono} {...threads} onAccept={reduced ? undefined : accept} onDecline={reduced ? undefined : decline} />
              </Phone>
            </div>
            <p className="lv-acao__cap t-mono text-apagado" aria-hidden="true">
              {phoneCaption(scene, 'dono')}
            </p>
          </div>
        </div>

        <div ref={deck} role="group" aria-label="Qual celular ver" data-js-only="" className="lv-acao__deck">
          <Pill as="button" tone="branco" pressed={front === 'cliente'} onClick={() => bring('cliente')}>
            {scene.outro.papel}
          </Pill>
          <Pill as="button" tone="branco" pressed={front === 'dono'} onClick={() => bring('dono')}>
            Você
          </Pill>
        </div>

        <div ref={hint} className="lv-acao__hint">
          <p role="status" className="t-mono min-h-[17px] text-apagado">
            {view.caption}
          </p>
          <button
            type="button"
            data-acao-replay=""
            data-js-only=""
            aria-label="Ver a cena de novo"
            onClick={replayAndShow}
            className={cx('lv-acao__replay transition-opacity duration-200 ease-ui motion-reduce:hidden', canReplay ? 'opacity-100' : 'invisible opacity-0')}
          >
            <span className="grid h-7 w-7 place-items-center rounded-full bg-branco text-noite shadow-1">
              <Icon name="rotate-ccw" size={14} strokeWidth={2} />
            </span>
          </button>
        </div>

        <div role="log" aria-live="polite" className="sr-only">
          {view.log.map((line, index) => (
            <p key={index}>{line}</p>
          ))}
        </div>
      </div>
    </div>
  )
}
