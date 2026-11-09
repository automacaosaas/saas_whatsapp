// Microfone, MediaRecorder e Web Audio de mentira, para os testes da voz (o jsdom não tem nenhum deles).
import { vi } from 'vitest'

type Listener = () => void

/** A trilha do microfone. `stop` desligado apaga o indicador do sistema; `end()` é o sistema derrubando o microfone. */
export class FakeTrack {
  readonly kind = 'audio'
  stopped = false
  private listeners = new Map<string, Set<Listener>>()
  stop = vi.fn(() => {
    this.stopped = true
  })
  addEventListener(type: string, listener: Listener) {
    if (!this.listeners.has(type)) this.listeners.set(type, new Set())
    this.listeners.get(type)?.add(listener)
  }
  removeEventListener(type: string, listener: Listener) {
    this.listeners.get(type)?.delete(listener)
  }
  end() {
    this.listeners.get('ended')?.forEach((listener) => listener())
  }
}

export class FakeStream {
  readonly tracks = [new FakeTrack()]
  getTracks() {
    return this.tracks
  }
  getAudioTracks() {
    return this.tracks
  }
}

export class FakeRecorder {
  static instances: FakeRecorder[] = []
  static supported = new Set<string>(['audio/webm;codecs=opus', 'audio/webm'])
  static isTypeSupported(type: string) {
    return FakeRecorder.supported.has(type)
  }

  state: 'inactive' | 'recording' = 'inactive'
  readonly stream: FakeStream
  readonly options: { mimeType: string; audioBitsPerSecond?: number }
  readonly mimeType: string
  ondataavailable: ((event: { data: Blob }) => void) | null = null
  onstop: (() => void) | null = null
  onerror: (() => void) | null = null
  /** O que o "navegador" entrega ao parar. */
  data: Blob

  constructor(stream: FakeStream, options: { mimeType: string; audioBitsPerSecond?: number }) {
    this.stream = stream
    this.options = options
    this.mimeType = options.mimeType
    this.data = new Blob(['áudio de teste'], { type: options.mimeType })
    FakeRecorder.instances.push(this)
  }

  start = vi.fn(() => {
    this.state = 'recording'
  })

  stop = vi.fn(() => {
    this.state = 'inactive'
    // Como no navegador: o último pedaço e o "stop" chegam depois, nessa ordem.
    queueMicrotask(() => {
      this.ondataavailable?.({ data: this.data })
      this.onstop?.()
    })
  })
}

export interface MediaOptions {
  /** O que o getUserMedia faz (padrão: entrega um microfone que funciona). */
  getUserMedia?: () => Promise<FakeStream>
  /** O que a permissão diz no navegador (padrão: o navegador não conta, como o Firefox). */
  permission?: 'granted' | 'denied' | 'prompt'
  /** Formatos que este "navegador" grava. */
  types?: string[]
}

/** Liga o microfone de mentira. Desfaça com `removeMedia()` (e `vi.unstubAllGlobals()`). */
export function installMedia({ getUserMedia, permission, types }: MediaOptions = {}) {
  FakeRecorder.instances = []
  FakeRecorder.supported = new Set(types ?? ['audio/webm;codecs=opus', 'audio/webm'])
  const streams: FakeStream[] = []
  const gum = vi.fn(
    getUserMedia ??
      (async () => {
        const stream = new FakeStream()
        streams.push(stream)
        return stream
      }),
  )
  vi.stubGlobal('MediaRecorder', FakeRecorder)
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: gum } })
  if (permission) {
    const status = { state: permission, addEventListener: vi.fn(), removeEventListener: vi.fn() }
    Object.defineProperty(navigator, 'permissions', {
      configurable: true,
      value: { query: vi.fn(async () => status) },
    })
  }
  return { getUserMedia: gum, streams, recorders: FakeRecorder.instances }
}

export function removeMedia() {
  Reflect.deleteProperty(navigator, 'mediaDevices')
  Reflect.deleteProperty(navigator, 'permissions')
  FakeRecorder.instances = []
}

/** Um erro do navegador, como o getUserMedia entrega (NotAllowedError, NotFoundError...). */
export const domError = (name: string) => new DOMException('erro do navegador', name)

/** A página saiu da tela (o app foi para o fundo, outra aba). */
export function hidePage() {
  Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'hidden' })
  document.dispatchEvent(new Event('visibilitychange'))
}

export function showPage() {
  Reflect.deleteProperty(document, 'visibilityState')
}
