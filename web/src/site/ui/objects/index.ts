/**
 * Os objetos físicos do site (spec v2, 4.6 e D9): o herói, os celulares e os azulejos usam os mesmos componentes.
 * Todos são componentes simples de servidor, decoração por padrão (`decorative`, `aria-hidden`), com texto de 12 px
 * ou mais. Nomes de terceiros (Pix, WhatsApp…) aparecem escritos, com ícones genéricos: sem logo de ninguém.
 */
export { AgendaPage } from './AgendaPage'
export type { AgendaPageProps, AgendaRow } from './AgendaPage'
export { ApprovalCard } from './ApprovalCard'
export type { ApprovalCardProps, ApprovalInteractive } from './ApprovalCard'
export { Bubble } from './Bubble'
export type { BubbleProps } from './Bubble'
export { GenericQr } from './GenericQr'
export type { GenericQrProps } from './GenericQr'
export { NotaFiscal } from './NotaFiscal'
export type { NotaFiscalProps } from './NotaFiscal'
export { NoticeCard } from './NoticeCard'
export type { NoticeCardProps } from './NoticeCard'
export { PixCard } from './PixCard'
export type { PixCardProps } from './PixCard'
export { Receipt } from './Receipt'
export type { ReceiptProps } from './Receipt'
export { GENERIC_QR_PATH, QR_MODULES, QR_SEED, qrMatrix, qrPath } from './qr'
