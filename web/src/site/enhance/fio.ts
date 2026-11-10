import type { Enhancer } from './types'

/**
 * O fio do nexo (docs/MIRA_SITE.md, seção 7): acende os portos, os trechos e os dois ramos conforme a rolagem. A raiz é
 * o `<main>` (a página inteira). O desenho é CSS (site.css e ui/Fio.tsx); aqui só entram as classes e as medidas.
 *
 * - **Portos** (`[data-port]`, das seções e dos capítulos do 03): acesos quando passam de 70% da altura da tela
 *   (apagam de novo se a pessoa volta para cima).
 * - **Trechos das seções**: onde houver `animation-timeline: view()` (1024 px ou mais), o CSS acende contínuo sozinho;
 *   sem isso (e abaixo de 1024 px), a seção ganha `fio-lit` quando o topo dela passa de 70% da tela (`is-lit` fica só
 *   para os portos: numa seção, cada capítulo acende o seu).
 * - **Ramo do herói**: as medidas até a linha da margem (`--fio-reach`, `--fio-down`) e o aceso (`--fio-p`, de 0 a 1)
 *   conforme o herói sai da tela. Só lê `scrollY` na rolagem; o layout é medido no começo e quando a página muda de
 *   tamanho.
 * - **Ramo do chat**: com o 09 ≥ 50% à vista, acende inteiro (`is-lit`); quando a luz chega na antena, avisa o chat
 *   (`site:fio-chegou` no `#comecar`): o robô pisca e a luz da antena pulsa.
 * - **Menos movimento**: tudo aceso e parado, sem o aviso.
 */
export const FIO_EVENT = 'site:fio-chegou'
/** O topo passa desta fração da altura da tela: aceso. */
const LINE = 0.7
/** Quanto do herói sair da tela para o ramo acender inteiro. */
const HERO_SPAN = 0.55
/** O ramo do chat leva 500 ms pela linha do rótulo e 350 ms até a antena (ui/Fio.tsx). */
const CHAT_ARRIVE_MS = 850

const enhance: Enhancer = (root, ctx) => {
  const doc = root.ownerDocument
  const win = doc.defaultView
  const cleanups: (() => void)[] = []
  const ports = Array.from(root.querySelectorAll<HTMLElement>('[data-port]'))
  const sections = Array.from(root.querySelectorAll<HTMLElement>(':scope > section')).slice(1)
  const heroBranch = root.querySelector<HTMLElement>('[data-fio-branch="hero"]')
  const chatBranch = root.querySelector<HTMLElement>('[data-fio-branch="chat"]')
  const chatSection = chatBranch?.closest<HTMLElement>('section') ?? null
  const hero = heroBranch?.closest<HTMLElement>('section') ?? null

  const litClass = (el: Element) => (el.tagName === 'SECTION' ? 'fio-lit' : 'is-lit')
  const watched = [...ports, ...sections]

  /** Os observadores das seções e do chat: só a partir da primeira rolagem. */
  const start = () => {
    // ---------- portos e trechos: acesos depois da linha dos 70% ----------
    const line = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          const passed = entry.isIntersecting || entry.boundingClientRect.top < 0
          // Um elemento ainda não desenhado (seção longe da tela) vem com tudo zerado: fica como está.
          if (!entry.isIntersecting && entry.boundingClientRect.height === 0) continue
          entry.target.classList.toggle(litClass(entry.target), passed)
        }
      },
      { rootMargin: `0px 0px -${Math.round((1 - LINE) * 100)}% 0px` },
    )
    for (const el of watched) line.observe(el)
    cleanups.push(() => line.disconnect())

    startChat()
  }

  /**
   * O ramo do herói, já no começo: as medidas até a linha da margem (uma leitura do layout, na folga depois do load)
   * deixam o fio inteiro desde a primeira tela; o aceso acompanha a rolagem (`track`) ou fica inteiro (menos
   * movimento).
   */
  const startHero = (track: boolean) => {
    if (win && heroBranch && hero) {
      const draw = heroBranch.parentElement
      const grid = hero.firstElementChild as HTMLElement | null
      let heroTop = 0
      let heroHeight = 1
      let frame = 0
      const measure = () => {
        const scrollY = win.scrollY
        const heroRect = hero.getBoundingClientRect()
        heroTop = heroRect.top + scrollY
        heroHeight = Math.max(1, heroRect.height)
        if (draw && grid) {
          const drawRect = draw.getBoundingClientRect()
          // A linha da margem fica 20 px antes do começo do conteúdo (o mesmo lugar dos trechos das seções).
          const railX = grid.getBoundingClientRect().left - 20
          heroBranch.style.setProperty('--fio-reach', `${Math.max(12, Math.round(drawRect.left - railX))}px`)
          heroBranch.style.setProperty('--fio-down', `${Math.max(0, Math.round(heroRect.bottom - drawRect.bottom))}px`)
        }
        update()
      }
      const update = () => {
        frame = 0
        const p = track ? (win.scrollY - heroTop) / (heroHeight * HERO_SPAN) : 1
        heroBranch.style.setProperty('--fio-p', String(Math.min(1, Math.max(0, p)).toFixed(3)))
      }
      if (track) {
        const onScroll = () => {
          if (!frame) frame = win.requestAnimationFrame(update)
        }
        win.addEventListener('scroll', onScroll, { passive: true })
        cleanups.push(() => {
          win.removeEventListener('scroll', onScroll)
          if (frame) win.cancelAnimationFrame(frame)
        })
      }
      if (typeof ResizeObserver === 'function') {
        const resize = new ResizeObserver(() => measure())
        resize.observe(hero)
        cleanups.push(() => resize.disconnect())
      } else {
        measure()
      }
      cleanups.push(() => {
        for (const name of ['--fio-p', '--fio-reach', '--fio-down']) heroBranch.style.removeProperty(name)
      })
    }
  }

  /** O ramo do chat. */
  const startChat = () => {
    if (chatBranch && chatSection) {
      let timer: ReturnType<typeof setTimeout> | undefined
      // "≥ 50% à vista": metade da seção, ou (numa tela baixa, onde ela não cabe pela metade) metade da tela.
      const halfInView = (e: IntersectionObserverEntry) =>
        e.isIntersecting && (e.intersectionRatio >= 0.5 || (e.rootBounds !== null && e.intersectionRect.height >= e.rootBounds.height * 0.5))
      const chat = new IntersectionObserver(
        (entries) => {
          if (!entries.some(halfInView)) return
          chat.disconnect()
          chatBranch.classList.add('is-lit')
          timer = setTimeout(() => chatSection.dispatchEvent(new CustomEvent(FIO_EVENT)), CHAT_ARRIVE_MS)
        },
        { threshold: [0, 0.2, 0.35, 0.5] },
      )
      chat.observe(chatSection)
      cleanups.push(() => {
        chat.disconnect()
        if (timer !== undefined) clearTimeout(timer)
        chatBranch.classList.remove('is-lit')
      })
    }
  }

  // Menos movimento (ou um navegador sem IntersectionObserver): tudo aceso e parado, com o ramo do herói medido.
  if (ctx.motion === 'reduced' || !win || typeof IntersectionObserver !== 'function') {
    for (const el of watched) el.classList.add(litClass(el))
    chatBranch?.classList.add('is-lit')
    heroBranch?.style.setProperty('--fio-p', '1')
    startHero(false)
    return () => {
      for (const cleanup of cleanups.splice(0)) cleanup()
      for (const el of watched) el.classList.remove(litClass(el))
      heroBranch?.style.removeProperty('--fio-p')
      chatBranch?.classList.remove('is-lit')
    }
  }

  // No topo da página, só o ramo do herói (as medidas); os observadores nascem na primeira rolagem (a carga fica leve).
  startHero(true)
  let started = false
  const go = () => {
    if (started) return
    started = true
    win.removeEventListener('scroll', go)
    start()
  }
  if (win.scrollY > 0 || win.location.hash.length > 1) go()
  else {
    win.addEventListener('scroll', go, { passive: true })
    cleanups.push(() => win.removeEventListener('scroll', go))
  }

  return () => {
    for (const cleanup of cleanups.splice(0)) cleanup()
    for (const el of watched) el.classList.remove(litClass(el))
  }
}

export default enhance
