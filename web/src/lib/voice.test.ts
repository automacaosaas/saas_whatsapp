// A voz por dentro: o formato que cada navegador grava, os erros na voz da Luvela, gravar e parar o microfone, o limite
// de tempo, o app indo para o fundo, o nível da voz, o envio ao servidor e o "Corrigir" indo para a caixa certa.
import { renderHook, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mockApi } from '../test/api'
import { domError, FakeRecorder, FakeStream, hidePage, installMedia, removeMedia, showPage } from '../test/media'
import { api } from './api'
import {
  canRecord,
  correctInComposer,
  formatClock,
  introSeen,
  markIntroSeen,
  pickAudioType,
  registerComposer,
  spanText,
  startRecording,
  toVoiceError,
  useMicPermission,
  VoiceError,
  voiceCopy,
} from './voice'

beforeEach(() => {
  localStorage.clear()
})

afterEach(() => {
  removeMedia()
  showPage()
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('o formato que este navegador grava', () => {
  it('prefere WebM/Opus e cai para MP4 no Safari antigo', () => {
    installMedia({ types: ['audio/webm;codecs=opus', 'audio/mp4'] })
    expect(pickAudioType()).toBe('audio/webm;codecs=opus')

    installMedia({ types: ['audio/mp4'] })
    expect(pickAudioType()).toBe('audio/mp4')

    installMedia({ types: ['audio/ogg;codecs=opus'] })
    expect(pickAudioType()).toBe('audio/ogg;codecs=opus')
  })

  it('sem MediaRecorder, ou sem formato de áudio, não grava', () => {
    installMedia({ types: ['video/webm'] })
    expect(pickAudioType()).toBeNull()
    expect(canRecord()).toBe(false)

    vi.unstubAllGlobals()
    expect(pickAudioType()).toBeNull()
  })

  it('só mostra o microfone quando dá para gravar de verdade', () => {
    expect(canRecord()).toBe(false) // o jsdom não tem microfone

    installMedia()
    expect(canRecord()).toBe(true)

    // A política do servidor bloqueando o microfone para a própria página (o Chrome conta).
    Object.defineProperty(document, 'featurePolicy', {
      configurable: true,
      value: { allowsFeature: (feature: string) => feature !== 'microphone' },
    })
    expect(canRecord()).toBe(false)
    Reflect.deleteProperty(document, 'featurePolicy')
  })
})

describe('erros do navegador na voz da Luvela', () => {
  it.each([
    ['NotAllowedError', voiceCopy.denied],
    ['SecurityError', voiceCopy.denied],
    ['NotFoundError', voiceCopy.noDevice],
    ['OverconstrainedError', voiceCopy.noDevice],
    ['NotReadableError', voiceCopy.busyDevice],
    ['AbortError', voiceCopy.busyDevice],
    ['NotSupportedError', voiceCopy.unsupported],
    ['QualquerOutro', voiceCopy.failed],
  ])('%s', (name, message) => {
    expect(toVoiceError(domError(name)).message).toBe(message)
  })

  it('a frase de permissão negada não culpa o dono e oferece escrever', () => {
    expect(voiceCopy.denied).toContain('configurações do navegador')
    expect(voiceCopy.denied).toContain('escrever pra mim')
  })

  it('um VoiceError passa como está', () => {
    const error = new VoiceError('background')
    expect(toVoiceError(error)).toBe(error)
  })
})

describe('gravar', () => {
  it('pede só o áudio, grava leve no formato escolhido e desliga o microfone ao terminar', async () => {
    const media = installMedia()

    const recorder = await startRecording({ maxSeconds: 60 })

    expect(media.getUserMedia).toHaveBeenCalledExactlyOnceWith({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    })
    const [rec] = FakeRecorder.instances
    expect(rec.options).toEqual({ mimeType: 'audio/webm;codecs=opus', audioBitsPerSecond: 32_000 })
    expect(rec.start).toHaveBeenCalledOnce()

    const recording = await recorder.finish()

    expect(recording.blob.type).toBe('audio/webm;codecs=opus')
    expect(recording.blob.size).toBeGreaterThan(0)
    expect(media.streams[0].tracks.every((track) => track.stopped)).toBe(true)
  })

  it('a duração é a do relógio, com uma casa decimal', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'Date'] })
    installMedia()
    const recorder = await startRecording({ maxSeconds: 60 })

    vi.advanceTimersByTime(7_340)
    expect(recorder.elapsed()).toBeCloseTo(7.34)
    const finishing = recorder.finish()
    await vi.runAllTimersAsync()

    expect((await finishing).seconds).toBe(7.3)
  })

  it('cancelar desliga o microfone e joga o áudio fora', async () => {
    const media = installMedia()
    const recorder = await startRecording({ maxSeconds: 60 })

    recorder.cancel()

    expect(media.streams[0].tracks[0].stop).toHaveBeenCalled()
    await expect(recorder.finish()).rejects.toBeInstanceOf(VoiceError)
  })

  it('no limite de tempo para sozinho, desliga o microfone e ainda entrega o áudio', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
    const media = installMedia()
    const onLimit = vi.fn()
    const recorder = await startRecording({ maxSeconds: 60, onLimit })

    vi.advanceTimersByTime(59_999)
    expect(onLimit).not.toHaveBeenCalled()
    vi.advanceTimersByTime(1)

    expect(onLimit).toHaveBeenCalledOnce()
    expect(media.streams[0].tracks[0].stopped).toBe(true)
    const finishing = recorder.finish()
    await vi.runAllTimersAsync()
    expect((await finishing).seconds).toBe(60)
  })

  it('o app indo para o fundo para a gravação e não envia nada', async () => {
    const media = installMedia()
    const onInterrupt = vi.fn()
    const recorder = await startRecording({ maxSeconds: 60, onInterrupt })

    hidePage()

    expect(onInterrupt).toHaveBeenCalledExactlyOnceWith(new VoiceError('background'))
    expect(onInterrupt.mock.calls[0][0].message).toBe(voiceCopy.background)
    expect(media.streams[0].tracks[0].stopped).toBe(true)
    await expect(recorder.finish()).rejects.toBeInstanceOf(VoiceError)
  })

  it('o microfone caindo no meio (fone, ligação) também para', async () => {
    const media = installMedia()
    const onInterrupt = vi.fn()
    await startRecording({ maxSeconds: 60, onInterrupt })

    media.streams[0].tracks[0].end()

    expect(onInterrupt.mock.calls[0][0].message).toBe(voiceCopy.interrupted)
  })

  it('permissão negada vira a frase da Luvela e não deixa microfone ligado', async () => {
    installMedia({ getUserMedia: () => Promise.reject(domError('NotAllowedError')) })

    await expect(startRecording({ maxSeconds: 60 })).rejects.toThrow(voiceCopy.denied)
    expect(FakeRecorder.instances).toHaveLength(0)
  })

  it('navegador sem gravação diz que não dá, sem pedir o microfone', async () => {
    const media = installMedia({ types: [] })

    await expect(startRecording({ maxSeconds: 60 })).rejects.toThrow(voiceCopy.unsupported)
    expect(media.getUserMedia).not.toHaveBeenCalled()
  })

  it('sem nível pedido (menos movimento), nem cria o contexto de áudio', async () => {
    installMedia()
    const AudioContext = vi.fn()
    vi.stubGlobal('AudioContext', AudioContext)

    const recorder = await startRecording({ maxSeconds: 60 })
    recorder.cancel()

    expect(AudioContext).not.toHaveBeenCalled()
  })

  it('mede o nível da voz pelo AnalyserNode e fecha o contexto no fim', async () => {
    installMedia()
    const frames: FrameRequestCallback[] = []
    vi.stubGlobal('requestAnimationFrame', (callback: FrameRequestCallback) => frames.push(callback))
    vi.stubGlobal('cancelAnimationFrame', vi.fn())
    const close = vi.fn(() => Promise.resolve())
    const connect = vi.fn()
    class FakeAudioContext {
      createAnalyser() {
        return {
          fftSize: 0,
          getByteTimeDomainData(samples: Uint8Array) {
            samples.forEach((_, i) => (samples[i] = i % 2 ? 160 : 96)) // uma voz em volume médio
          },
        }
      }
      createMediaStreamSource() {
        return { connect }
      }
      resume() {
        return Promise.resolve()
      }
      close = close
    }
    vi.stubGlobal('AudioContext', FakeAudioContext)
    const levels: number[] = []

    const recorder = await startRecording({ maxSeconds: 60, onLevel: (level) => levels.push(level) })
    frames.shift()?.(1000)
    frames.shift()?.(1100)

    expect(connect).toHaveBeenCalledOnce()
    expect(levels.length).toBe(2)
    expect(levels.every((level) => level > 0 && level <= 1)).toBe(true)
    expect(levels[1]).toBeGreaterThan(levels[0]) // suavizado: sobe aos poucos
    recorder.cancel()
    expect(close).toHaveBeenCalled()
  })

  it('o contexto de áudio nasce antes de esperar a permissão (o iPhone exige o toque)', async () => {
    const order: string[] = []
    installMedia({
      getUserMedia: async () => {
        order.push('getUserMedia')
        return new FakeStream()
      },
    })
    vi.stubGlobal('requestAnimationFrame', vi.fn())
    vi.stubGlobal(
      'AudioContext',
      class {
        constructor() {
          order.push('AudioContext')
        }
        createAnalyser() {
          return { fftSize: 0, getByteTimeDomainData() {} }
        }
        createMediaStreamSource() {
          return { connect() {} }
        }
        close() {
          return Promise.resolve()
        }
      },
    )

    const recorder = await startRecording({ maxSeconds: 60, onLevel: () => undefined })
    recorder.cancel()

    expect(order).toEqual(['AudioContext', 'getUserMedia'])
  })
})

describe('mandar para o servidor', () => {
  it('o áudio vai cru, com o tipo dele e a duração, e volta o texto', async () => {
    mockApi({
      'POST /api/voice/transcriptions': {
        body: { text: 'Me lembra de pagar o freelancer', durationSeconds: 4.2, language: 'pt-BR', confident: true },
      },
    })
    const audio = new Blob(['áudio'], { type: 'audio/webm;codecs=opus' })

    const result = await api.transcribe(audio, 4.25)

    expect(result.text).toBe('Me lembra de pagar o freelancer')
    const fetch = vi.mocked(globalThis.fetch)
    const [url, init] = fetch.mock.calls[0]
    expect(url).toBe('/api/voice/transcriptions?seconds=4.3')
    expect(init).toMatchObject({ method: 'POST', credentials: 'same-origin', body: audio })
    expect(init?.headers).toEqual({ 'Content-Type': 'audio/webm;codecs=opus' })
  })
})

describe('textos e relógio', () => {
  it('relógio como no WhatsApp', () => {
    expect([0, 7, 59.9, 60, 75].map(formatClock)).toEqual(['0:00', '0:07', '0:59', '1:00', '1:15'])
  })

  it('limite dito por extenso', () => {
    expect([60, 120, 45].map(spanText)).toEqual(['1 minuto', '2 minutos', '45 segundos'])
    expect(voiceCopy.full(60)).toBe('Cheguei a 1 minuto, o máximo de um áudio. Toque em Enviar ou em Cancelar.')
  })

  it('a frase antes do pedido do navegador aparece uma vez por aparelho', () => {
    expect(introSeen()).toBe(false)
    markIntroSeen()
    expect(introSeen()).toBe(true)
  })

  it('sem armazenamento no aparelho, a frase só volta a aparecer', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('bloqueado')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('bloqueado')
    })

    expect(() => markIntroSeen()).not.toThrow()
    expect(introSeen()).toBe(false)
  })
})

describe('"Corrigir" vai para a caixa da mesma conversa', () => {
  function subtree() {
    const root = document.createElement('section')
    const bubble = document.createElement('p')
    const composer = document.createElement('div')
    root.append(bubble, composer)
    document.body.append(root)
    return { root, bubble, composer }
  }

  it('a caixa mais perto do balão recebe o texto', () => {
    const page = subtree()
    const panel = subtree()
    const pageFill = vi.fn()
    const panelFill = vi.fn()
    const off = [
      registerComposer({ element: () => page.composer, fill: pageFill }),
      registerComposer({ element: () => panel.composer, fill: panelFill }),
    ]

    expect(correctInComposer('anota que sábado abre às 9h', page.bubble)).toBe(true)
    expect(pageFill).toHaveBeenCalledExactlyOnceWith('anota que sábado abre às 9h')
    expect(panelFill).not.toHaveBeenCalled()

    correctInComposer('outro', panel.bubble)
    expect(panelFill).toHaveBeenCalledExactlyOnceWith('outro')

    off.forEach((unsubscribe) => unsubscribe())
    page.root.remove()
    panel.root.remove()
  })

  it('sem nenhuma caixa na tela, não acontece nada', () => {
    expect(correctInComposer('oi', null)).toBe(false)
  })
})

describe('a permissão do microfone', () => {
  it('um navegador que recusa perguntar pelo microfone na hora não derruba a caixa', async () => {
    Object.defineProperty(navigator, 'permissions', {
      configurable: true,
      value: {
        query: () => {
          throw new TypeError("'microphone' (value of 'name' member of PermissionDescriptor) is not a valid value")
        },
      },
    })

    const { result } = renderHook(() => useMicPermission(true))

    await waitFor(() => expect(result.current).toBe('unknown'))
  })

  it('quando o navegador conta, a caixa sabe que a permissão já foi dada', async () => {
    installMedia({ permission: 'granted' })

    const { result } = renderHook(() => useMicPermission(true))

    await waitFor(() => expect(result.current).toBe('granted'))
  })
})
