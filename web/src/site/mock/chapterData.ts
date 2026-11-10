/**
 * Os cinco capítulos do 03 · Como funciona (docs/MIRA_SITE.md, seção 4.5), todos na clínica da Paula (exemplo).
 * Modelos com marcadores: passam por `fill()`. As fichas de prova vêm de metrics.ts (somem se o número sumir).
 */
import type { ComponentType } from 'react'
import { LEARNING_COPY, LEARNING_FEATURES } from '../data/features'
import { proofChip } from '../metrics'
import type { ProofChip } from '../metrics'
import { S1Conversa } from './S1Conversa'
import { S2Voz } from './S2Voz'
import { S3Cerebro } from './S3Cerebro'
import { S4Notas } from './S4Notas'
import { S5DeOlho } from './S5DeOlho'
import { S4_TEXT } from './scripts'

export interface Chapter {
  readonly id: string
  readonly n: string
  readonly label: string
  readonly title: string
  readonly text: string
  readonly proof: ProofChip | null
  readonly badge: string | null
  readonly Scene: ComponentType
}

const BRAIN_TEXT =
  'Mande o link do seu site e, com o seu ok, {ela} lê. Cada informação vai para o Cérebro com a origem: do site, da conversa ou de uma nota. Você confere, corrige ou apaga quando quiser. O que {ela} ainda não sabe, {ela} pergunta.'
const WATCH_TEXT =
  '{Ela} confere a sua empresa e avisa numa lista curta, com uma ação por aviso: o lembrete na hora marcada, a conta a pagar, a proposta que espera o seu ok.'

export const CHAPTERS: readonly Chapter[] = [
  {
    id: 'conversa',
    n: '1/5',
    label: 'Conversa',
    title: 'Peça como pediria a alguém de confiança.',
    text: 'Escreva do seu jeito, sem formulário. {A nome} entende o pedido, faz na hora o que é só seu, como anotar e marcar um lembrete, e mostra o recibo com Desfazer.',
    proof: proofChip('resposta'),
    badge: null,
    Scene: S1Conversa,
  },
  {
    id: 'voz',
    n: '2/5',
    label: 'Voz',
    title: 'Sem tempo de digitar? Mande um áudio.',
    text: 'Grave entre um cliente e outro. {A nome} entende português, mostra o que entendeu e marca a mensagem como “por voz”. Se algo saiu diferente, é só tocar em Corrigir.',
    proof: proofChip('audio'),
    badge: null,
    Scene: S2Voz,
  },
  {
    id: 'cerebro',
    n: '3/5',
    label: 'Cérebro',
    title: 'Quanto mais você conta, mais {ela} sabe.',
    text: LEARNING_FEATURES.nightly ? `${BRAIN_TEXT} ${LEARNING_COPY.nightly}` : BRAIN_TEXT,
    proof: null,
    badge: null,
    Scene: S3Cerebro,
  },
  {
    id: 'notas',
    n: '4/5',
    label: 'Notas',
    title: 'As notas do mês, prontas para o contador.',
    text: 'Mande o XML, a foto ou o PDF da nota. O XML de NF-e, NFC-e e NFS-e é lido na hora; foto e PDF, com IA. Você confere, e {a nome} monta o pacote com os arquivos e uma planilha.',
    proof: null,
    badge: S4_TEXT.badge,
    Scene: S4Notas,
  },
  {
    id: 'de-olho',
    n: '5/5',
    label: 'De olho',
    title: '{A nome} fica de olho e te avisa.',
    text: LEARNING_FEATURES.weekly ? `${WATCH_TEXT} ${LEARNING_COPY.weekly}` : WATCH_TEXT,
    proof: null,
    badge: null,
    Scene: S5DeOlho,
  },
]
