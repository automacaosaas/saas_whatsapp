// Funções que rodam dentro da página (page.evaluate). Cada uma é autocontida: o Playwright manda só o texto da função,
// então nada aqui pode usar variáveis ou funções de fora dela.

export type LayoutKind = 'horizontal-scroll' | 'small-target' | 'obscured' | 'clipped-text'

export interface LayoutProblem {
  kind: LayoutKind
  target: string
  detail: string
}

/**
 * Os problemas de layout da tela como ela está agora:
 * - rolagem horizontal da página (scrollWidth do documento maior que a largura da janela), com os culpados;
 * - alvos de toque menores que 44 × 44 px (o ::before/::after invisível que aumenta a área conta; links e botões
 *   inline no meio de um texto ficam de fora);
 * - texto ou controle escondido sob a barra de abas fixa ou o botão flutuante da Luvela mesmo com a tela rolada até o
 *   fim;
 * - texto cortado (ou vazando) em botões e títulos.
 */
export function layoutProbe(): LayoutProblem[] {
  const problems: LayoutProblem[] = []
  const root = document.documentElement
  const vw = root.clientWidth
  const vh = window.innerHeight
  const INTERACTIVE =
    'a[href], button, input:not([type="hidden"]), select, textarea, summary, [role="button"], [role="link"], [role="tab"], [role="switch"], [role="checkbox"], [role="radio"], [role="menuitem"], [role="option"], [tabindex]:not([tabindex="-1"])'

  const short = (text: string, max: number) => {
    const clean = text.replace(/\s+/g, ' ').trim()
    return clean.length > max ? `${clean.slice(0, max - 1)}…` : clean
  }

  const describe = (el: Element): string => {
    const tag = el.tagName.toLowerCase()
    const id = el.id && !/[«»:]/.test(el.id) ? `#${el.id}` : ''
    const role = el.getAttribute('role') ? `[role="${el.getAttribute('role')}"]` : ''
    const href = tag === 'a' ? `[href="${el.getAttribute('href')}"]` : ''
    const label = el.getAttribute('aria-label')
    const text = el instanceof HTMLElement ? el.innerText || el.textContent || '' : el.textContent || ''
    let out = `${tag}${id}${role}${href}`
    if (label) out += `[aria-label="${short(label, 60)}"]`
    else if (text.trim()) out += ` "${short(text, 50)}"`
    const ctx = el.parentElement?.closest('[role="dialog"], [role="complementary"], nav, aside, header, section, main')
    if (ctx) {
      const name = ctx.getAttribute('aria-label')
      const heading = ctx.querySelector('h1, h2, h3')
      const ctxName = name ? `[aria-label="${short(name, 40)}"]` : heading ? ` "${short(heading.textContent || '', 30)}"` : ''
      out += ` (em ${ctx.tagName.toLowerCase()}${ctx.getAttribute('role') ? `[role="${ctx.getAttribute('role')}"]` : ''}${ctxName})`
    }
    return out
  }

  const visuallyHidden = (el: Element) => {
    const s = getComputedStyle(el)
    if (s.clip && s.clip !== 'auto' && /rect\(0(px)?,?\s*0(px)?,?\s*0(px)?,?\s*0(px)?\)/.test(s.clip)) return true
    if (s.clipPath && s.clipPath.startsWith('inset(50%')) return true
    const r = el.getBoundingClientRect()
    return r.width <= 1 && r.height <= 1 && s.overflow === 'hidden'
  }

  const hidden = (el: Element) => {
    for (let n: Element | null = el; n; n = n.parentElement) {
      if (n.hasAttribute('inert') || n.getAttribute('aria-hidden') === 'true' || (n as HTMLElement).hidden) return true
      const s = getComputedStyle(n)
      if (s.display === 'none' || s.opacity === '0') return true
      if (n === el && s.visibility === 'hidden') return true
      if (visuallyHidden(n)) return true
    }
    return false
  }

  const rendered = (el: Element) => {
    const r = el.getBoundingClientRect()
    return r.width > 0 && r.height > 0
  }

  // ---------- rolagem horizontal ----------
  const scroller = document.scrollingElement || root
  if (scroller.scrollWidth > scroller.clientWidth + 1) {
    const culprits: Element[] = []
    for (const el of Array.from(document.body.querySelectorAll('*'))) {
      const r = el.getBoundingClientRect()
      if (!r.width || !r.height || (r.right <= vw + 1 && r.left >= -1)) continue
      let contained = false
      for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
        const s = getComputedStyle(p)
        if (s.overflowX !== 'visible' || s.position === 'fixed') {
          contained = true
          break
        }
      }
      if (!contained && !culprits.some((c) => c.contains(el))) culprits.push(el)
    }
    problems.push({
      kind: 'horizontal-scroll',
      target: culprits.slice(0, 4).map(describe).join(' | ') || 'html',
      detail: `a página rola para o lado: scrollWidth ${scroller.scrollWidth}px > largura ${scroller.clientWidth}px`,
    })
  }

  // ---------- alvos de toque ----------
  // O retângulo do elemento somado ao ::before/::after absoluto que aumenta a área de toque (padrão do app).
  const targetBox = (el: Element) => {
    const r = el.getBoundingClientRect()
    let left = r.left
    let top = r.top
    let right = r.right
    let bottom = r.bottom
    if (getComputedStyle(el).position !== 'static') {
      for (const pseudo of ['::before', '::after']) {
        const p = getComputedStyle(el, pseudo)
        if (p.content === 'none' || p.content === 'normal' || p.position !== 'absolute' || p.display === 'none') continue
        const px = (v: string) => (v.endsWith('px') ? parseFloat(v) : NaN)
        const [t, rt, b, l] = [px(p.top), px(p.right), px(p.bottom), px(p.left)]
        if (!Number.isNaN(t)) top = Math.min(top, r.top + t)
        if (!Number.isNaN(b)) bottom = Math.max(bottom, r.bottom - b)
        if (!Number.isNaN(l)) left = Math.min(left, r.left + l)
        if (!Number.isNaN(rt)) right = Math.max(right, r.right - rt)
      }
    }
    // Campo com um <label> visível em volta: o rótulo também aceita o toque.
    if (el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement || el instanceof HTMLSelectElement) {
      for (const label of Array.from(el.labels ?? [])) {
        if (hidden(label)) continue
        const lr = label.getBoundingClientRect()
        if (lr.width && lr.height && label.contains(el)) {
          left = Math.min(left, lr.left)
          top = Math.min(top, lr.top)
          right = Math.max(right, lr.right)
          bottom = Math.max(bottom, lr.bottom)
        }
      }
    }
    return { width: right - left, height: bottom - top }
  }

  // Link ou botão no meio de uma frase (a regra dos 44 px não vale para eles).
  const inlineInText = (el: Element) => {
    const display = getComputedStyle(el).display
    if (display !== 'inline' && display !== 'inline-block') return false
    const parent = el.parentElement
    if (!parent) return false
    return Array.from(parent.childNodes).some((n) => n.nodeType === Node.TEXT_NODE && (n.textContent || '').trim().length > 1)
  }

  const seenTargets = new Set<Element>()
  for (const el of Array.from(document.querySelectorAll(INTERACTIVE))) {
    if (seenTargets.has(el) || !rendered(el) || hidden(el)) continue
    seenTargets.add(el)
    if (el.matches('[disabled], [aria-disabled="true"]') || inlineInText(el)) continue
    // Um campo dentro de um <label> que já é alvo: conta o maior dos dois.
    const box = targetBox(el)
    if (box.width < 43.5 || box.height < 43.5) {
      problems.push({ kind: 'small-target', target: describe(el), detail: `${Math.round(box.width)} × ${Math.round(box.height)} px` })
    }
  }

  // ---------- escondido sob a barra de abas ou o botão flutuante da Luvela ----------
  const obstacles: { el: Element; name: string }[] = []
  for (const nav of Array.from(document.querySelectorAll('nav'))) {
    if (getComputedStyle(nav).position === 'fixed' && rendered(nav) && !hidden(nav)) obstacles.push({ el: nav, name: 'a barra de abas' })
  }
  // O botão flutuante é achado pelo nome que a pessoa ouve ("Falar com a Luvela", "Falar com a Luvela · 2 avisos").
  // Se o nome mudar e este seletor ficar para trás, a checagem deixa de medir o botão sem avisar: por isso a suíte
  // confere, nas telas em que ele flutua, que `floatingButtonCount()` acha exatamente um (support/audit.ts).
  for (const button of Array.from(document.querySelectorAll('button[aria-label^="Falar com a Luvela"]'))) {
    if (rendered(button) && !hidden(button)) obstacles.push({ el: button, name: 'o botão da Luvela' })
  }
  if (obstacles.length) {
    const scrollers = [document.scrollingElement || root].concat(
      Array.from(document.querySelectorAll('*')).filter((el) => {
        const s = getComputedStyle(el)
        return /(auto|scroll)/.test(s.overflowY) && el.scrollHeight > el.clientHeight + 1
      }),
    )
    const saved = scrollers.map((s) => s.scrollTop)
    for (const s of scrollers) s.scrollTo({ top: s.scrollHeight, behavior: 'instant' })

    // O pedaço do retângulo que aparece de fato: dentro da janela e de cada ancestral que corta o conteúdo.
    const visibleRect = (el: Element, r: DOMRect) => {
      let left = Math.max(r.left, 0)
      let top = Math.max(r.top, 0)
      let right = Math.min(r.right, vw)
      let bottom = Math.min(r.bottom, vh)
      for (let p = el.parentElement; p; p = p.parentElement) {
        const s = getComputedStyle(p)
        if (s.overflowX === 'visible' && s.overflowY === 'visible') continue
        const pr = p.getBoundingClientRect()
        left = Math.max(left, pr.left)
        top = Math.max(top, pr.top)
        right = Math.min(right, pr.right)
        bottom = Math.min(bottom, pr.bottom)
      }
      return right - left > 0.5 && bottom - top > 0.5 ? { left, top, right, bottom } : null
    }

    const coveredShare = (el: Element, rects: DOMRect[]) => {
      let total = 0
      let covered = 0
      let by = ''
      for (const r of rects) {
        const v = visibleRect(el, r)
        if (!v) continue
        // Amostra de 4 × 3 pontos dentro do pedaço visível: quem está por cima em cada um?
        for (let i = 0; i < 4; i++) {
          for (let j = 0; j < 3; j++) {
            const x = v.left + ((i + 0.5) * (v.right - v.left)) / 4
            const y = v.top + ((j + 0.5) * (v.bottom - v.top)) / 3
            total += 1
            const top = document.elementFromPoint(x, y)
            const hit = top && obstacles.find((o) => o.el === top || o.el.contains(top))
            if (hit) {
              covered += 1
              by = hit.name
            }
          }
        }
      }
      return { share: total ? covered / total : 0, by }
    }

    const reported = new Set<Element>()
    const report = (el: Element, rects: DOMRect[]) => {
      if (reported.has(el)) return
      const { share, by } = coveredShare(el, rects)
      if (share <= 0) return
      reported.add(el)
      problems.push({
        kind: 'obscured',
        target: describe(el),
        detail: `${Math.round(share * 100)}% fica sob ${by} mesmo com a tela rolada até o fim`,
      })
    }

    const insideObstacle = (el: Element) => obstacles.some((o) => o.el === el || o.el.contains(el))
    for (const el of Array.from(document.querySelectorAll(INTERACTIVE))) {
      if (!rendered(el) || hidden(el) || insideObstacle(el)) continue
      report(el, [el.getBoundingClientRect()])
    }
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const parent = node.parentElement
      if (!parent || !(node.textContent || '').trim() || insideObstacle(parent) || hidden(parent)) continue
      const range = document.createRange()
      range.selectNodeContents(node)
      report(parent, Array.from(range.getClientRects()))
    }
    scrollers.forEach((s, i) => s.scrollTo({ top: saved[i], behavior: 'instant' }))
  }

  // ---------- texto cortado em botões e títulos ----------
  const TEXT_HOSTS = 'button, [role="button"], [role="tab"], a.btn-primary, a.btn-secondary, h1, h2, h3, h4, h5, h6'
  for (const host of Array.from(document.querySelectorAll(TEXT_HOSTS))) {
    if (!rendered(host) || hidden(host)) continue
    const walker = document.createTreeWalker(host, NodeFilter.SHOW_TEXT)
    let worst = 0
    let how = ''
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const parent = node.parentElement
      if (!parent || !(node.textContent || '').trim() || hidden(parent)) continue
      // Prévia cortada de propósito (a última mensagem na lista de Conversas): marcada com data-truncate="preview" e
      // cortada com reticências, com o texto inteiro no DOM. Qualquer outro corte continua contando.
      const preview = parent.closest('[data-truncate="preview"]')
      if (preview && host.contains(preview) && getComputedStyle(preview).textOverflow === 'ellipsis') continue
      const range = document.createRange()
      range.selectNodeContents(node)
      for (const r of Array.from(range.getClientRects())) {
        for (let n: Element | null = parent; n; n = n.parentElement) {
          const s = getComputedStyle(n)
          const clipsX = s.overflowX !== 'visible'
          const clipsY = s.overflowY !== 'visible'
          if (clipsX || clipsY || n === host) {
            const box = n.getBoundingClientRect()
            const overX = clipsX || n === host ? Math.max(0, box.left - r.left, r.right - box.right) : 0
            const overY = clipsY || n === host ? Math.max(0, box.top - r.top, r.bottom - box.bottom) : 0
            // Na vertical, a caixa do glifo passa um pouco da linha em fontes com entrelinha justa: só conta acima de 4 px.
            const over = Math.max(overX > 1 ? overX : 0, overY > 4 ? overY : 0)
            if (over > worst) {
              worst = over
              const ellipsis = s.textOverflow === 'ellipsis'
              how = clipsX || clipsY
                ? `${ellipsis ? 'cortado com reticências' : 'cortado'} (${Math.round(over)} px a mais que a caixa${n === host ? '' : ` de <${n.tagName.toLowerCase()}>`})`
                : `vaza ${Math.round(over)} px para fora do ${host.tagName.toLowerCase() === 'button' ? 'botão' : 'elemento'}`
            }
          }
          if (n === host) break
        }
      }
    }
    if (worst > 0) problems.push({ kind: 'clipped-text', target: describe(host), detail: how })
  }

  return problems
}

/** Uma parada do Tab: o que ganhou o foco, se ele aparece e quanto dele fica coberto. */
export interface FocusStop {
  index: number
  target: string
  /** Estilos do elemento (e de quem está em volta) com o foco nele; comparados depois com o foco fora. */
  signature: string
  /** Fração do elemento coberta pela barra de abas ou pelo botão flutuante da Luvela (0 a 1). */
  covered: number
  coveredBy: string
  /** O elemento focado nem aparece (fora da janela ou cortado por um ancestral). */
  offscreen: boolean
  /** O contorno (outline) cai fora da área visível de um ancestral que corta o conteúdo. */
  outlineCut: string
  /** Já tinha passado por aqui: o Tab deu a volta. */
  repeated: boolean
}

/**
 * Chamada depois de cada Tab. Guarda o elemento em window.__focusStops e devolve a assinatura de estilos dele (e do
 * pai, avô e bisavô, e de até 25 descendentes), para comparar com o mesmo elemento sem foco.
 */
export function focusStopProbe(index: number): FocusStop | null {
  const el = document.activeElement
  if (!el || el === document.body || el === document.documentElement) return null
  const w = window as unknown as { __focusStops?: Element[] }
  w.__focusStops = w.__focusStops || []
  const repeated = w.__focusStops.includes(el)
  if (!repeated) w.__focusStops.push(el)

  const short = (text: string, max: number) => {
    const clean = text.replace(/\s+/g, ' ').trim()
    return clean.length > max ? `${clean.slice(0, max - 1)}…` : clean
  }
  const describe = (node: Element): string => {
    const tag = node.tagName.toLowerCase()
    const label = node.getAttribute('aria-label')
    const text = node instanceof HTMLElement ? node.innerText || '' : ''
    const href = tag === 'a' ? `[href="${node.getAttribute('href')}"]` : ''
    const role = node.getAttribute('role') ? `[role="${node.getAttribute('role')}"]` : ''
    return `${tag}${role}${href}${label ? `[aria-label="${short(label, 60)}"]` : text.trim() ? ` "${short(text, 50)}"` : ''}`
  }
  const related = (node: Element) => {
    const list: Element[] = [node]
    for (let p = node.parentElement, i = 0; p && i < 3; p = p.parentElement, i++) list.push(p)
    list.push(...Array.from(node.querySelectorAll('*')).slice(0, 25))
    return list
  }
  const signatureOf = (node: Element) =>
    related(node)
      .map((n) => {
        const s = getComputedStyle(n)
        return [
          s.outlineStyle,
          s.outlineWidth,
          s.outlineColor,
          s.boxShadow,
          s.borderTopColor,
          s.borderBottomColor,
          s.backgroundColor,
          s.color,
          s.textDecorationLine,
        ].join(' ')
      })
      .join('|')

  const r = el.getBoundingClientRect()
  const vw = document.documentElement.clientWidth
  const vh = window.innerHeight
  let left = Math.max(r.left, 0)
  let top = Math.max(r.top, 0)
  let right = Math.min(r.right, vw)
  let bottom = Math.min(r.bottom, vh)
  let outlineCut = ''
  const style = getComputedStyle(el)
  const ringWidth = style.outlineStyle !== 'none' ? parseFloat(style.outlineWidth) || 0 : 0
  const ringOffset = parseFloat(style.outlineOffset) || 0
  for (let p = el.parentElement; p; p = p.parentElement) {
    const s = getComputedStyle(p)
    if (s.overflowX === 'visible' && s.overflowY === 'visible') continue
    const pr = p.getBoundingClientRect()
    left = Math.max(left, pr.left)
    top = Math.max(top, pr.top)
    right = Math.min(right, pr.right)
    bottom = Math.min(bottom, pr.bottom)
    if (ringWidth > 0 && !outlineCut) {
      // O contorno vai da borda interna (o elemento + outline-offset) para fora; some de um lado quando o corte do
      // ancestral chega até essa borda interna.
      const sides = [
        pr.left >= r.left - ringOffset - 0.5 ? 'esquerda' : '',
        pr.right <= r.right + ringOffset + 0.5 ? 'direita' : '',
        pr.top >= r.top - ringOffset - 0.5 ? 'em cima' : '',
        pr.bottom <= r.bottom + ringOffset + 0.5 ? 'embaixo' : '',
      ].filter(Boolean)
      if (sides.length >= 2) outlineCut = `${sides.join(', ')} (cortado por ${describe(p).slice(0, 60)})`
    }
  }
  const offscreen = right - left <= 0.5 || bottom - top <= 0.5

  // Barra de abas fixa e botão flutuante da Luvela: amostra de 4 × 3 pontos do pedaço visível.
  const obstacles: { el: Element; name: string }[] = []
  for (const nav of Array.from(document.querySelectorAll('nav'))) {
    if (getComputedStyle(nav).position === 'fixed') obstacles.push({ el: nav, name: 'a barra de abas' })
  }
  for (const b of Array.from(document.querySelectorAll('button[aria-label^="Falar com a Luvela"]'))) obstacles.push({ el: b, name: 'o botão da Luvela' })
  let covered = 0
  let total = 0
  let coveredBy = ''
  if (!offscreen && !obstacles.some((o) => o.el === el || o.el.contains(el))) {
    for (let i = 0; i < 4; i++) {
      for (let j = 0; j < 3; j++) {
        const x = left + ((i + 0.5) * (right - left)) / 4
        const y = top + ((j + 0.5) * (bottom - top)) / 3
        total += 1
        const hit = document.elementFromPoint(x, y)
        const o = hit && obstacles.find((ob) => ob.el === hit || ob.el.contains(hit))
        if (o) {
          covered += 1
          coveredBy = o.name
        }
      }
    }
  }
  return {
    index,
    target: describe(el),
    signature: signatureOf(el),
    covered: total ? covered / total : 0,
    coveredBy,
    offscreen,
    outlineCut,
    repeated,
  }
}

/** Depois do passeio de Tab, com o foco fora: a mesma assinatura de cada elemento visitado, na mesma ordem. */
export function unfocusedSignatures(): string[] {
  const w = window as unknown as { __focusStops?: Element[] }
  const related = (node: Element) => {
    const list: Element[] = [node]
    for (let p = node.parentElement, i = 0; p && i < 3; p = p.parentElement, i++) list.push(p)
    list.push(...Array.from(node.querySelectorAll('*')).slice(0, 25))
    return list
  }
  return (w.__focusStops || []).map((node) =>
    node.isConnected
      ? related(node)
          .map((n) => {
            const s = getComputedStyle(n)
            return [
              s.outlineStyle,
              s.outlineWidth,
              s.outlineColor,
              s.boxShadow,
              s.borderTopColor,
              s.borderBottomColor,
              s.backgroundColor,
              s.color,
              s.textDecorationLine,
            ].join(' ')
          })
          .join('|')
      : 'gone',
  )
}

/**
 * Espera a tela parar de mexer: as posições dos controles e títulos iguais por 400 ms e nenhuma animação finita
 * (CSS ou Web Animations) rodando. Devolve true quando parou.
 */
export function layoutIsStill(): boolean {
  const w = window as unknown as { __stillSig?: string; __stillSince?: number }
  const nodes = Array.from(document.querySelectorAll('button, a, h1, h2, h3, input, textarea, [role="dialog"], [role="complementary"], li')).slice(0, 400)
  const sig = nodes
    .map((n) => {
      const r = n.getBoundingClientRect()
      return `${Math.round(r.x)},${Math.round(r.y)},${Math.round(r.width)},${Math.round(r.height)}`
    })
    .join(';')
  const running = document
    .getAnimations()
    .some((a) => a.playState === 'running' && a.effect?.getTiming().iterations !== Infinity)
  const now = performance.now()
  if (w.__stillSig !== sig || running) {
    w.__stillSig = sig
    w.__stillSince = now
    return false
  }
  return now - (w.__stillSince ?? now) >= 400
}

/**
 * Quantos botões flutuantes da Luvela as checagens de layout enxergam agora: o MESMO seletor que `layoutProbe` e
 * `focusStopProbe` usam para saber o que pode tapar a tela. Nas telas em que o botão flutua, tem de ser 1.
 */
export function floatingButtonCount(): number {
  return Array.from(document.querySelectorAll('button[aria-label^="Falar com a Luvela"]')).filter((button) => {
    const r = button.getBoundingClientRect()
    return r.width > 0 && r.height > 0
  }).length
}

/** Um nome antigo do produto à vista: onde apareceu e o trecho. */
export interface OldName {
  where: string
  text: string
}

/**
 * A varredura do nome antigo: "Mira" ou "Íris" (palavras inteiras, com maiúscula) no título da aba, no texto da página
 * (o que se lê e o que só o leitor de tela recebe) ou num nome acessível (aria-label, alt, title, placeholder,
 * aria-description, aria-valuetext e o `<title>` de um SVG). Os dados de teste não usam essas palavras (o e-mail da
 * conta de teste começa por "mira-", em minúsculas, e não conta).
 */
export function oldNameProbe(): OldName[] {
  const OLD = /(?<![\p{L}\p{N}])(Mira|Íris)(?![\p{L}\p{N}])/u
  const found: OldName[] = []
  const check = (where: string, text: string | null | undefined) => {
    if (!text) return
    const hit = OLD.exec(text)
    if (hit) found.push({ where, text: text.slice(Math.max(0, hit.index - 40), hit.index + 60).replace(/\s+/g, ' ').trim() })
  }
  check('título da aba', document.title)
  check('texto da página', document.body.innerText)
  for (const attr of ['aria-label', 'alt', 'title', 'placeholder', 'aria-description', 'aria-valuetext', 'aria-roledescription']) {
    for (const el of Array.from(document.querySelectorAll(`[${attr}]`))) check(`${attr} de <${el.tagName.toLowerCase()}>`, el.getAttribute(attr))
  }
  for (const el of Array.from(document.querySelectorAll('svg title, svg desc'))) check('título de um desenho', el.textContent)
  for (const el of Array.from(document.querySelectorAll('input[type="button"], input[type="submit"]'))) check('valor de um botão', (el as HTMLInputElement).value)
  return found
}
