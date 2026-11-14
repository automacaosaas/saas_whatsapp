/*
 * decode: o texto que se resolve de 0s e 1s ("poeira de dados", spec v2 4.7).
 *
 * Feito à moda do "Decrypted Text" do React Bits (https://reactbits.dev/text-animations/decrypted-text), de David Haz,
 * licença MIT + Commons Clause (ui/bits/LICENSE-react-bits.md). Trazido em 12/11/2026 como comportamento, não como
 * componente: sequencial, a partir do começo, caracteres "01", uma vez. Sem React e sem a biblioteca `motion`; o
 * código abaixo foi escrito para este site (a regra de rede do trabalho não deixou baixar a fonte original, então
 * nenhuma linha dela está aqui). O cabeçalho fica para dar o crédito da ideia.
 */

export interface DecodeOptions {
  /** Quanto dura (ms). Padrão 350 (os rótulos); os fatos do Cérebro usam 600 e o "Me contar", 900. */
  ms?: number
  /** Os caracteres do embaralho. Padrão "01": no site, sempre "01". */
  chars?: string
  /** De quanto em quanto tempo os dígitos ainda não resolvidos trocam (ms). Calmo: 70. */
  tickMs?: number
}

const DEFAULTS = { ms: 350, chars: '01', tickMs: 70 } as const

/** Um dígito estável para a posição `index` no passo `step` (sem sorteio: o mesmo quadro dá o mesmo texto). */
function glyph(chars: string, index: number, step: number): string {
  const mixed = (Math.imul(index + 1, 2654435761) ^ Math.imul(step + 1, 40503)) >>> 0
  return chars[mixed % chars.length]
}

/**
 * O texto no instante `progress` (0 a 1), em duas partes: o começo, que já é o texto de verdade, e o resto, ainda em
 * dígitos. Espaços ficam espaços.
 */
export function decodeParts(text: string, progress: number, step: number, chars: string = DEFAULTS.chars): [string, string] {
  const letters = Array.from(text)
  const revealed = Math.floor(Math.min(1, Math.max(0, progress)) * letters.length)
  const rest = letters.slice(revealed).map((letter, index) => (/\s/.test(letter) ? letter : glyph(chars, revealed + index, step)))
  return [letters.slice(0, revealed).join(''), rest.join('')]
}

/** O texto inteiro no instante `progress`: o começo resolvido seguido dos dígitos. */
export function decodeFrame(text: string, progress: number, step: number, chars: string = DEFAULTS.chars): string {
  return decodeParts(text, progress, step, chars).join('')
}

/** O atributo do pedaço ainda em dígitos: o CSS do site o desenha na mono (site.css, `[data-decode-rest]`). */
export const DECODE_REST_ATTR = 'data-decode-rest'

/**
 * Resolve o texto de `el` a partir de 0s e 1s, uma vez, e devolve a função que cancela.
 *
 *   Antes:   <span data-decode>Cérebro</span>
 *   Durante: <span data-decode><span class="sr-only">Cérebro</span><span aria-hidden="true">Cér<span
 *            data-decode-rest>0110</span></span></span> (os dígitos num pedaço próprio, para o CSS desenhá-los na mono)
 *   Depois:  exatamente a marcação de antes (os mesmos nós voltam para o lugar).
 *
 * - O texto de verdade fica no DOM o tempo todo (o leitor de tela nunca ouve dígitos; os dígitos são `aria-hidden`).
 * - As palavras mantêm a forma (espaços ficam espaços); em fonte mono a largura não muda. Quem usa em texto de largura
 *   variável trava a altura da linha enquanto roda (o Cérebro faz isso).
 * - Sem `requestAnimationFrame` (servidor, navegador muito antigo) ou com o elemento vazio: não faz nada.
 * - Cancelar (ou chamar de novo no mesmo elemento) devolve a marcação original na hora. Nunca em laço.
 */
export function decode(el: HTMLElement, opts: DecodeOptions = {}): () => void {
  const ms = Math.max(0, opts.ms ?? DEFAULTS.ms)
  const chars = opts.chars && opts.chars.length ? opts.chars : DEFAULTS.chars
  const tickMs = Math.max(16, opts.tickMs ?? DEFAULTS.tickMs)
  const text = el.textContent ?? ''
  const view = el.ownerDocument.defaultView
  if (!text.trim() || !view || typeof view.requestAnimationFrame !== 'function' || ms === 0) return () => undefined

  // Já rodando neste elemento: termina o anterior antes (a marcação original volta) e começa do zero.
  running.get(el)?.()

  const doc = el.ownerDocument
  const kept = Array.from(el.childNodes)
  const real = doc.createElement('span')
  real.className = 'sr-only'
  real.textContent = text
  const digits = doc.createElement('span')
  digits.setAttribute('aria-hidden', 'true')
  // O que já se resolveu (um nó de texto) e o que ainda é dígito (um pedaço próprio).
  const head = doc.createTextNode('')
  const rest = doc.createElement('span')
  rest.setAttribute(DECODE_REST_ATTR, '')
  digits.append(head, rest)
  const paint = (progress: number, step: number) => {
    const [resolved, coded] = decodeParts(text, progress, step, chars)
    if (head.data !== resolved) head.data = resolved
    if (rest.textContent !== coded) rest.textContent = coded
  }
  paint(0, 0)
  el.replaceChildren(real, digits)

  let frame = 0
  let start: number | null = null
  let done = false

  const restore = () => {
    if (done) return
    done = true
    view.cancelAnimationFrame(frame)
    el.replaceChildren(...kept)
    running.delete(el)
  }

  const tick = (now: number) => {
    if (done) return
    if (start === null) start = now
    const elapsed = now - start
    if (elapsed >= ms) {
      restore()
      return
    }
    paint(elapsed / ms, Math.floor(elapsed / tickMs))
    frame = view.requestAnimationFrame(tick)
  }

  frame = view.requestAnimationFrame(tick)
  running.set(el, restore)
  return restore
}

/** O que está rodando, por elemento (para um segundo `decode` no mesmo elemento não empilhar). */
const running = new WeakMap<HTMLElement, () => void>()
