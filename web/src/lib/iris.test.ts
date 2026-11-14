import { describe, expect, it } from 'vitest'
import { clockText, elapsedText, irisText, noticeCount } from './iris'

describe('o estado da Íris em palavras (o texto da região de status)', () => {
  it('repouso e "tem algo para você" dizem o que o botão faz', () => {
    expect(irisText('idle')).toBe('Falar com a Luvela')
    expect(irisText('attention', { count: 2 })).toBe('Falar com a Luvela · 2 avisos')
    expect(irisText('attention', { count: 1 })).toBe('Falar com a Luvela · 1 aviso')
    expect(irisText('attention')).toBe('Falar com a Luvela')
  })

  it('ouvindo mostra o tempo do áudio', () => {
    expect(irisText('listening', { seconds: 7 })).toBe('Gravando áudio · 0:07')
    expect(irisText('listening', { seconds: 60 })).toBe('Gravando áudio · 1:00')
  })

  it('pensando usa o modo de trabalho e só mostra o tempo depois de 8 s', () => {
    expect(irisText('thinking', { mode: 'Pensando a fundo', seconds: 3 })).toBe('Pensando a fundo…')
    expect(irisText('thinking', { mode: 'Pensando a fundo', seconds: 12 })).toBe('Pensando a fundo… · 12 s')
    expect(irisText('thinking', { mode: 'Preparando um exemplo' })).toBe('Preparando um exemplo…')
  })

  it('agindo diz a tarefa; feito diz o que ficou pronto; não deu pergunta se tenta de novo', () => {
    expect(irisText('acting', { task: 'Guardando a nota…' })).toBe('Guardando a nota…')
    expect(irisText('done', { result: 'lembrete marcado para sexta, 9h' })).toBe('Pronto: lembrete marcado para sexta, 9h')
    expect(irisText('done')).toBe('Pronto')
    expect(irisText('error')).toBe('Não consegui agora. Tento de novo?')
  })

  it('tempos e contagens', () => {
    expect(elapsedText(12)).toBe('12 s')
    expect(elapsedText(75)).toBe('1 min 15 s')
    expect(elapsedText(120)).toBe('2 min')
    expect(clockText(-3)).toBe('0:00')
    expect(noticeCount(3)).toBe('3 avisos')
  })
})
