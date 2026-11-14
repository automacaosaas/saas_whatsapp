import { afterEach, describe, expect, it, vi } from 'vitest'
import { onOpenDocumentUpload, onOpenMira, openDocumentUpload, openMira } from './events'

// Cada teste desliga o que ligou: os ouvintes moram no módulo, que vale para o arquivo inteiro.
const stops: (() => void)[] = []
const listen = (stop: () => void) => {
  stops.push(stop)
  return stop
}

afterEach(() => {
  stops.splice(0).forEach((stop) => stop())
})

describe('abrir a Luvela de qualquer tela', () => {
  it('sem ninguém escutando (o painel não está na tela), diz que ninguém atendeu', () => {
    expect(openMira({ screen: 'conexoes' })).toBe(false)
  })

  it('quem escuta recebe o contexto da tela na hora, antes de o pedido voltar', () => {
    const order: string[] = []
    listen(onOpenMira((context) => order.push(`painel: ${context?.screen}`)))

    const answered = openMira({ screen: 'conexoes', entityType: 'connector', entityId: 'whatsapp' })
    order.push('voltou')

    expect(answered).toBe(true)
    expect(order).toEqual(['painel: conexoes', 'voltou'])
  })

  it('sem contexto, o ouvinte recebe nada (o painel usa a tela aberta)', () => {
    const listener = vi.fn()
    listen(onOpenMira(listener))

    openMira()

    expect(listener).toHaveBeenCalledExactlyOnceWith(undefined)
  })

  it('depois de parar de escutar, nada chega; parar de novo não quebra', () => {
    const listener = vi.fn()
    const stop = listen(onOpenMira(listener))

    stop()
    stop()

    expect(openMira({ screen: 'cerebro' })).toBe(false)
    expect(listener).not.toHaveBeenCalled()
  })

  it('cada inscrição é uma: a mesma função inscrita duas vezes ouve duas vezes e sai uma de cada vez', () => {
    const listener = vi.fn()
    const first = listen(onOpenMira(listener))
    listen(onOpenMira(listener))

    openMira({ screen: 'rotinas' })
    first()
    openMira({ screen: 'rotinas' })

    expect(listener).toHaveBeenCalledTimes(3)
  })

  it('um ouvinte com defeito não cala os outros, e o erro dele aparece no fim', () => {
    const broken = new Error('painel quebrou')
    const later = vi.fn()
    listen(
      onOpenMira(() => {
        throw broken
      }),
    )
    listen(onOpenMira(later))

    expect(() => openMira({ screen: 'planos' })).toThrow(broken)
    expect(later).toHaveBeenCalledExactlyOnceWith({ screen: 'planos' })
  })

  it('quem sai no meio não é chamado, e quem entra no meio só ouve o próximo pedido', () => {
    const late = vi.fn()
    const leaving = vi.fn()
    let stopLeaving = () => {}
    listen(
      onOpenMira(() => {
        stopLeaving()
        listen(onOpenMira(late))
      }),
    )
    stopLeaving = listen(onOpenMira(leaving))

    openMira({ screen: 'inicio' })
    expect(leaving).not.toHaveBeenCalled()
    expect(late).not.toHaveBeenCalled()

    openMira({ screen: 'chat' })
    expect(late).toHaveBeenCalledExactlyOnceWith({ screen: 'chat' })
  })
})

describe('enviar uma nota ou recibo de qualquer tela', () => {
  it('chama quem cuida do envio, na hora, e diz se alguém atendeu', () => {
    expect(openDocumentUpload()).toBe(false)

    const pick = vi.fn()
    listen(onOpenDocumentUpload(pick))

    expect(openDocumentUpload()).toBe(true)
    expect(pick).toHaveBeenCalledExactlyOnceWith()
  })

  it('os dois pedidos não se misturam', () => {
    const mira = vi.fn()
    const upload = vi.fn()
    listen(onOpenMira(mira))
    listen(onOpenDocumentUpload(upload))

    openDocumentUpload()
    expect(mira).not.toHaveBeenCalled()

    openMira({ screen: 'cerebro' })
    expect(upload).toHaveBeenCalledTimes(1)
  })
})
