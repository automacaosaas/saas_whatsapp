/*
 * A voz do dono: gravar no navegador (MediaRecorder), medir o nível da voz (AnalyserNode), desligar o microfone no fim e
 * dizer na voz da Luvela o que deu errado. O áudio só existe na memória até virar texto no servidor; nada fica guardado
 * no aparelho. A Web Speech API não serve aqui: não funciona na Luvela instalada no iPhone e, no Chrome, manda o áudio
 * para o Google (docs/research/03-voz-e-assistente-flutuante.md).
 */
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { api, ApiError, OFFLINE_MESSAGE } from './api'
import type { Transcription } from './types'

/** Do melhor para o pior: WebM/Opus (Chrome, Firefox, Safari 18.4+), MP4/AAC (Safari antigo) e OGG/Opus. */
export const AUDIO_TYPES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus'] as const
/** Fala é leve: 32 kbit/s deixa 1 minuto em uns 240 KB, rápido até no 4G fraco. */
const BITS_PER_SECOND = 32_000
/** Menos que isso foi um toque sem querer (ou "segurar" como no WhatsApp): não vale mandar para o servidor. */
export const MIN_SECONDS = 0.5
/** O aviso de que a gravação está acabando. */
export const WARN_BEFORE_END_SECONDS = 10
const INTRO_KEY = 'mira-voice-intro-v1'

/** "1 minuto", "2 minutos", "45 segundos". */
export function spanText(seconds: number) {
  if (seconds % 60 === 0) return seconds === 60 ? '1 minuto' : `${seconds / 60} minutos`
  return `${seconds} segundos`
}

/** 7 → "0:07"; 75 → "1:15". */
export function formatClock(seconds: number) {
  const whole = Math.max(0, Math.floor(seconds))
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`
}

/** O que a Luvela diz em cada momento da gravação (sem culpar o dono quando o aparelho pede a permissão de novo). */
export const voiceCopy = {
  intro: 'Posso usar o microfone? Eu transformo o que você fala em texto e não guardo o áudio.',
  denied: 'Sem o microfone eu não consigo te ouvir. Dá para liberar nas configurações do navegador, ou é só escrever pra mim.',
  noDevice: 'Não achei um microfone neste aparelho. Pode escrever pra mim?',
  busyDevice: 'Outro app está usando o microfone agora. Fecha ele e tenta de novo, ou escreve pra mim?',
  unsupported: 'Este navegador não deixa eu gravar áudio. Pode escrever pra mim?',
  failed: 'Não consegui abrir o microfone agora. Tenta de novo ou escreve pra mim?',
  interrupted: 'O microfone parou no meio da gravação. Tenta de novo?',
  background: 'Parei de gravar porque a Luvela saiu da tela. Nada foi enviado.',
  tooShort: 'Foi rapidinho e eu não peguei nada. Toque no microfone, fale e depois toque em Enviar.',
  starting: 'Abrindo o microfone…',
  recording: 'Gravando áudio. Toque em Enviar quando terminar.',
  almost: (seconds: number) => `Faltam ${seconds} segundos.`,
  full: (max: number) => `Cheguei a ${spanText(max)}, o máximo de um áudio. Toque em Enviar ou em Cancelar.`,
  /** A mesma coisa, curta, embaixo do tempo (o leitor de tela já ouviu a frase inteira). */
  fullHint: (max: number) => `O máximo é ${spanText(max)}. Toque em Enviar ou em Cancelar.`,
  sending: 'Entendendo o áudio…',
  discarded: 'Áudio descartado.',
  check: 'Confira o que eu entendi e envie quando estiver certo.',
  waitBusy: 'Seu áudio virou texto. Envie quando eu terminar de responder.',
  correct: 'Corrija o que eu entendi errado e envie de novo.',
}

// ---------- o que o navegador sabe fazer ----------

/** O primeiro formato que este navegador grava, ou `null` (sem MediaRecorder, nada grava). */
export function pickAudioType(): string | null {
  if (typeof MediaRecorder === 'undefined' || typeof MediaRecorder.isTypeSupported !== 'function') return null
  return AUDIO_TYPES.find((type) => MediaRecorder.isTypeSupported(type)) ?? null
}

type PolicyDocument = Document & { featurePolicy?: { allowsFeature?: (feature: string) => boolean } }

/** Dá para gravar aqui? Sem isso, o botão do microfone nem aparece (um botão que não funciona confunde). */
export function canRecord(): boolean {
  if (typeof navigator === 'undefined' || typeof navigator.mediaDevices?.getUserMedia !== 'function') return false
  // O servidor pode bloquear o microfone para a própria página (Permissions-Policy); o Chrome conta isso aqui.
  const policy = (document as PolicyDocument).featurePolicy
  if (typeof policy?.allowsFeature === 'function' && !policy.allowsFeature('microphone')) return false
  return pickAudioType() !== null
}

export type VoiceErrorKind =
  | 'denied'
  | 'noDevice'
  | 'busyDevice'
  | 'unsupported'
  | 'failed'
  | 'interrupted'
  | 'background'
  | 'tooShort'

/** Um problema com o microfone, já com a frase da Luvela. */
export class VoiceError extends Error {
  kind: VoiceErrorKind
  constructor(kind: VoiceErrorKind) {
    super(voiceCopy[kind])
    this.kind = kind
  }
}

/** Os erros do navegador (getUserMedia, MediaRecorder) na voz da Luvela. */
export function toVoiceError(error: unknown): VoiceError {
  if (error instanceof VoiceError) return error
  const name = error instanceof Error || error instanceof DOMException ? error.name : ''
  switch (name) {
    case 'NotAllowedError':
    case 'PermissionDeniedError':
    case 'SecurityError':
      return new VoiceError('denied')
    case 'NotFoundError':
    case 'DevicesNotFoundError':
    case 'OverconstrainedError':
      return new VoiceError('noDevice')
    case 'NotReadableError':
    case 'TrackStartError':
    case 'AbortError':
      return new VoiceError('busyDevice')
    case 'NotSupportedError':
    case 'TypeError':
      return new VoiceError('unsupported')
    default:
      return new VoiceError('failed')
  }
}

// ---------- gravar ----------

export interface Recording {
  blob: Blob
  /** Quanto durou, em segundos, com uma casa decimal. */
  seconds: number
}

export interface Recorder {
  /** Segundos desde o começo; para de contar quando a gravação para. */
  elapsed: () => number
  /** Para de gravar (se ainda grava) e entrega o áudio. O microfone já foi desligado. */
  finish: () => Promise<Recording>
  /** Para tudo e joga o áudio fora. */
  cancel: () => void
}

export interface RecordOptions {
  maxSeconds: number
  /** O volume da voz, de 0 a 1, para a animação. Sem ele (menos movimento), nada é medido. */
  onLevel?: (level: number) => void
  /** Chegou ao máximo: a gravação já parou e o microfone desligou; `finish` entrega o áudio. */
  onLimit?: () => void
  /** Parou sozinha (o app saiu da tela, o microfone caiu): o áudio foi jogado fora. */
  onInterrupt?: (error: VoiceError) => void
}

type AudioContextClass = typeof AudioContext

function audioContextClass(): AudioContextClass | null {
  // O Safari antigo só conhece o nome com prefixo; o jsdom (testes) não tem nenhum dos dois.
  const scope = globalThis as unknown as { AudioContext?: AudioContextClass; webkitAudioContext?: AudioContextClass }
  return scope.AudioContext ?? scope.webkitAudioContext ?? null
}

function measure(context: AudioContext, stream: MediaStream, onLevel: (level: number) => void): () => void {
  let frame = 0
  let smooth = 0
  let last = 0
  try {
    const analyser = context.createAnalyser()
    analyser.fftSize = 512
    context.createMediaStreamSource(stream).connect(analyser)
    const samples = new Uint8Array(analyser.fftSize)
    void context.resume?.().catch(() => undefined)
    const tick = (now: number) => {
      // Uns 15 quadros por segundo bastam para a voz "mexer" a Íris.
      if (now - last >= 66) {
        last = now
        analyser.getByteTimeDomainData(samples)
        let sum = 0
        for (const value of samples) sum += ((value - 128) / 128) ** 2
        const level = Math.min(1, Math.sqrt(sum / samples.length) * 4)
        smooth = smooth * 0.6 + level * 0.4
        onLevel(smooth)
      }
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
  } catch {
    // Sem nível não tem problema: a gravação segue, a Íris só fica parada.
  }
  return () => cancelAnimationFrame(frame)
}

/**
 * Pede o microfone e começa a gravar. Chame dentro do toque do dono: o iPhone só libera o áudio assim. Rejeita com um
 * VoiceError (permissão negada, sem microfone, navegador sem gravação...).
 */
export async function startRecording({ maxSeconds, onLevel, onLimit, onInterrupt }: RecordOptions): Promise<Recorder> {
  const type = pickAudioType()
  if (type === null || typeof navigator.mediaDevices?.getUserMedia !== 'function') throw new VoiceError('unsupported')
  // O contexto de áudio nasce ainda dentro do toque (antes de esperar a permissão), senão o iPhone o deixa mudo.
  const Context = onLevel ? audioContextClass() : null
  let context: AudioContext | null = null
  try {
    context = Context ? new Context() : null
  } catch {
    context = null
  }

  let stream: MediaStream
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    })
  } catch (error) {
    void context?.close().catch(() => undefined)
    throw toVoiceError(error)
  }

  let recorder: MediaRecorder
  try {
    recorder = new MediaRecorder(stream, { mimeType: type, audioBitsPerSecond: BITS_PER_SECOND })
  } catch {
    stream.getTracks().forEach((track) => track.stop())
    void context?.close().catch(() => undefined)
    throw new VoiceError('unsupported')
  }

  const chunks: Blob[] = []
  let state: 'recording' | 'stopped' | 'done' = 'recording'
  const startedAt = Date.now()
  let stoppedAt: number | null = null
  let limitTimer: ReturnType<typeof setTimeout> | undefined = undefined
  let stopMeasuring: () => void = () => undefined
  let resolveStopped: () => void = () => undefined
  const stopped = new Promise<void>((resolve) => {
    resolveStopped = resolve
  })

  const elapsed = () => ((stoppedAt ?? Date.now()) - startedAt) / 1000

  const release = () => {
    stoppedAt ??= Date.now()
    clearTimeout(limitTimer)
    stopMeasuring()
    document.removeEventListener('visibilitychange', onVisibility)
    window.removeEventListener('pagehide', onPageHide)
    // A trilha desligada apaga o indicador de microfone do sistema: o dono vê que parou de ouvir.
    stream.getTracks().forEach((track) => {
      track.removeEventListener('ended', onTrackEnded)
      track.stop()
    })
    void context?.close().catch(() => undefined)
    context = null
  }

  const halt = () => {
    if (recorder.state !== 'inactive') {
      try {
        recorder.stop()
      } catch {
        resolveStopped()
      }
    } else resolveStopped()
    release()
  }

  const abort = (error?: VoiceError) => {
    if (state === 'done') return
    state = 'done'
    recorder.ondataavailable = null
    chunks.length = 0
    halt()
    if (error) onInterrupt?.(error)
  }

  const onVisibility = () => {
    if (document.visibilityState === 'hidden') abort(new VoiceError('background'))
  }
  const onPageHide = () => abort(new VoiceError('background'))
  const onTrackEnded = () => abort(new VoiceError('interrupted'))

  recorder.ondataavailable = (event: BlobEvent) => {
    if (event.data && event.data.size > 0) chunks.push(event.data)
  }
  recorder.onstop = () => resolveStopped()
  recorder.onerror = () => abort(new VoiceError('interrupted'))
  document.addEventListener('visibilitychange', onVisibility)
  window.addEventListener('pagehide', onPageHide)
  stream.getTracks().forEach((track) => track.addEventListener('ended', onTrackEnded))
  limitTimer = setTimeout(() => {
    if (state !== 'recording') return
    state = 'stopped'
    halt()
    onLimit?.()
  }, maxSeconds * 1000)
  if (context && onLevel) stopMeasuring = measure(context, stream, onLevel)

  try {
    recorder.start()
  } catch {
    abort()
    throw new VoiceError('unsupported')
  }

  return {
    elapsed,
    cancel: () => abort(),
    finish: async () => {
      if (state === 'done') throw new VoiceError('interrupted')
      if (state === 'recording') {
        state = 'stopped'
        halt()
      }
      // O último pedaço chega antes do "stop"; se o navegador se perder, segue com o que já tem.
      await Promise.race([stopped, new Promise((resolve) => setTimeout(resolve, 2000))])
      state = 'done'
      const blob = new Blob(chunks, { type: recorder.mimeType || type })
      chunks.length = 0
      return { blob, seconds: Math.round(elapsed() * 10) / 10 }
    },
  }
}

// ---------- permissão e primeira vez ----------

/** O dono já viu a frase da Luvela antes do pedido do navegador neste aparelho? */
export function introSeen(): boolean {
  try {
    return localStorage.getItem(INTRO_KEY) === '1'
  } catch {
    return false
  }
}

export function markIntroSeen() {
  try {
    localStorage.setItem(INTRO_KEY, '1')
  } catch {
    /* sem armazenamento: a frase volta a aparecer, sem problema */
  }
}

export type MicPermission = 'granted' | 'denied' | 'prompt' | 'unknown'

/** O estado da permissão do microfone, quando o navegador conta (o Firefox, por exemplo, não conta). */
export function useMicPermission(enabled: boolean): MicPermission {
  const [permission, setPermission] = useState<MicPermission>('unknown')
  useEffect(() => {
    if (!enabled || typeof navigator === 'undefined' || !navigator.permissions?.query) return
    let alive = true
    let status: PermissionStatus | null = null
    const update = () => {
      if (alive && status) setPermission(status.state as MicPermission)
    }
    // Alguns navegadores não conhecem o nome "microphone" e recusam na hora (às vezes sem nem devolver a promessa).
    Promise.resolve()
      .then(() => navigator.permissions.query({ name: 'microphone' as PermissionName }))
      .then((result) => {
        status = result
        update()
        result.addEventListener?.('change', update)
      })
      .catch(() => undefined)
    return () => {
      alive = false
      status?.removeEventListener?.('change', update)
    }
  }, [enabled])
  return permission
}

// ---------- a gravação na caixa de mensagem ----------

export type VoicePhase = 'idle' | 'intro' | 'starting' | 'recording' | 'full' | 'sending'

export interface VoiceProblem {
  message: string
  /** O áudio ficou guardado na memória para tentar de novo (falha do servidor ou da internet). */
  retry: boolean
}

interface UseVoiceOptions {
  enabled: boolean
  maxSeconds: number
  /** O texto que voltou do servidor. Quem usa decide: enviar direto ou pôr na caixa para conferir. */
  onText: (transcription: Transcription) => void
  /** O volume da voz (0 a 1). Sem ele, nada é medido: é o caso de quem pede menos movimento. */
  onLevel?: (level: number) => void
}

// Falhas que passam: o servidor ou a internet. As outras (formato, tamanho, limite do mês) não melhoram repetindo.
const RETRY_STATUSES = new Set([0, 500, 502, 504])

const asApiError = (error: unknown) =>
  error instanceof ApiError ? error : new ApiError(0, error instanceof Error && error.message ? error.message : OFFLINE_MESSAGE)

/**
 * Tocar no microfone, gravar, cancelar e enviar: a máquina de estados da caixa. A primeira vez neste aparelho (sem a
 * permissão já dada), a Luvela explica antes do pedido do navegador. Desmontar no meio desliga o microfone.
 */
export function useVoice({ enabled, maxSeconds, onText, onLevel }: UseVoiceOptions) {
  const [phase, setPhase] = useState<VoicePhase>('idle')
  const [seconds, setSeconds] = useState(0)
  const [problem, setProblem] = useState<VoiceProblem | null>(null)
  const [announcement, setAnnouncement] = useState('')
  const permission = useMicPermission(enabled)
  const recorder = useRef<Recorder | null>(null)
  const kept = useRef<Recording | null>(null)
  // Cada gravação ou envio tem um número: uma resposta atrasada de algo já cancelado não muda nada.
  const run = useRef(0)
  const latest = useRef({ onText, onLevel, maxSeconds })
  // Antes de pintar: um toque logo depois de o limite chegar do servidor já grava com o limite certo.
  useLayoutEffect(() => {
    latest.current = { onText, onLevel, maxSeconds }
  })

  // Enquanto grava, o relógio anda (e avisa uma vez quando faltam 10 segundos).
  useEffect(() => {
    if (phase !== 'recording') return
    let warned = false
    const id = setInterval(() => {
      const elapsed = recorder.current?.elapsed() ?? 0
      setSeconds(Math.floor(elapsed))
      const left = Math.ceil(latest.current.maxSeconds - elapsed)
      if (!warned && left <= WARN_BEFORE_END_SECONDS && left > 0) {
        warned = true
        setAnnouncement(voiceCopy.almost(WARN_BEFORE_END_SECONDS))
      }
    }, 250)
    return () => clearInterval(id)
  }, [phase])

  // Saiu da tela no meio (trocou de página, fechou o painel): o microfone desliga e nada é enviado.
  useEffect(
    () => () => {
      run.current += 1
      recorder.current?.cancel()
      recorder.current = null
    },
    [],
  )

  const fail = useCallback((message: string, retry = false) => {
    setPhase('idle')
    setProblem({ message, retry })
    setAnnouncement(message)
  }, [])

  const upload = useCallback(
    (recording: Recording, id: number) => {
      api.transcribe(recording.blob, recording.seconds).then(
        (transcription) => {
          if (id !== run.current) return
          kept.current = null
          setPhase('idle')
          setAnnouncement('')
          latest.current.onText(transcription)
        },
        (error: unknown) => {
          if (id !== run.current) return
          const failure = asApiError(error)
          const retry = RETRY_STATUSES.has(failure.status)
          kept.current = retry ? recording : null
          fail(failure.message, retry)
        },
      )
    },
    [fail],
  )

  const begin = useCallback(() => {
    const id = ++run.current
    kept.current = null
    setProblem(null)
    setSeconds(0)
    setPhase('starting')
    setAnnouncement(voiceCopy.starting)
    const level = latest.current.onLevel
    startRecording({
      maxSeconds: latest.current.maxSeconds,
      onLevel: level ? (value) => latest.current.onLevel?.(value) : undefined,
      onLimit: () => {
        if (id !== run.current) return
        setSeconds(latest.current.maxSeconds)
        setPhase('full')
        setAnnouncement(voiceCopy.full(latest.current.maxSeconds))
      },
      onInterrupt: (error) => {
        if (id !== run.current) return
        recorder.current = null
        fail(error.message)
      },
    }).then(
      (started) => {
        if (id !== run.current) {
          started.cancel()
          return
        }
        recorder.current = started
        setPhase('recording')
        setAnnouncement(voiceCopy.recording)
      },
      (error: unknown) => {
        if (id === run.current) fail(toVoiceError(error).message)
      },
    )
  }, [fail])

  const send = useCallback(() => {
    const active = recorder.current
    if (!active) return
    recorder.current = null
    const id = ++run.current
    setPhase('sending')
    setAnnouncement(voiceCopy.sending)
    active.finish().then(
      (recording) => {
        if (id !== run.current) return
        setSeconds(Math.floor(recording.seconds))
        if (recording.seconds < MIN_SECONDS || recording.blob.size === 0) {
          fail(voiceCopy.tooShort)
          return
        }
        upload(recording, id)
      },
      (error: unknown) => {
        if (id === run.current) fail(toVoiceError(error).message)
      },
    )
  }, [fail, upload])

  const cancel = useCallback(() => {
    run.current += 1
    recorder.current?.cancel()
    recorder.current = null
    kept.current = null
    setProblem(null)
    setPhase('idle')
    setAnnouncement(voiceCopy.discarded)
  }, [])

  const retry = useCallback(() => {
    const recording = kept.current
    if (!recording) return
    const id = ++run.current
    setProblem(null)
    setSeconds(Math.floor(recording.seconds))
    setPhase('sending')
    setAnnouncement(voiceCopy.sending)
    upload(recording, id)
  }, [upload])

  const dismiss = useCallback(() => {
    kept.current = null
    setProblem(null)
  }, [])

  const allow = useCallback(() => {
    markIntroSeen()
    begin()
  }, [begin])

  const notNow = useCallback(() => setPhase('idle'), [])

  /** O botão do microfone: começa (ou explica antes, na primeira vez) e, gravando, envia. */
  const tap = useCallback(() => {
    if (phase === 'recording' || phase === 'full') send()
    else if (phase === 'intro') allow()
    else if (phase === 'idle') {
      if (!introSeen() && permission !== 'granted') {
        setProblem(null)
        setPhase('intro')
      } else begin()
    }
  }, [phase, permission, send, allow, begin])

  return { phase, seconds, problem, announcement, tap, allow, notNow, send, cancel, retry, dismiss }
}

// ---------- "Corrigir": o texto de um áudio volta para a caixa ----------

interface Composer {
  element: () => Element | null
  fill: (text: string) => void
}

const composers = new Set<Composer>()

/** A caixa de mensagem se inscreve para receber o "Corrigir". Devolve a função que desinscreve. */
export function registerComposer(composer: Composer): () => void {
  composers.add(composer)
  return () => {
    composers.delete(composer)
  }
}

function depth(node: Node | null): number {
  let count = 0
  for (let current = node; current; current = current.parentNode) count += 1
  return count
}

/** Quão perto, na página, dois elementos estão: a profundidade do ancestral comum mais próximo. */
function closeness(a: Node, b: Node): number {
  const ancestors = new Set<Node>()
  for (let current: Node | null = a; current; current = current.parentNode) ancestors.add(current)
  for (let current: Node | null = b; current; current = current.parentNode) {
    if (ancestors.has(current)) return depth(current)
  }
  return 0
}

/**
 * Põe o texto de um áudio de volta na caixa para o dono corrigir. Vai para a caixa da mesma conversa (a mais perto de
 * `from` na página: o painel da Luvela e a página de Rotinas, por exemplo, podem ter uma caixa cada). `false`: nenhuma.
 */
export function correctInComposer(text: string, from: Element | null): boolean {
  let best: Composer | null = null
  let bestScore = -1
  for (const composer of composers) {
    const element = composer.element()
    const score = from && element ? closeness(from, element) : 0
    if (score >= bestScore) {
      best = composer
      bestScore = score
    }
  }
  best?.fill(text)
  return best !== null
}
