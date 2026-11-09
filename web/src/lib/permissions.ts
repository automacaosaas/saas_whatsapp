import type { PermissionLevel } from './types'

export const permissionLabels: Record<PermissionLevel, { label: string; hint: string }> = {
  read: { label: 'Só ler', hint: 'Eu aprendo, mas não faço nada nessa ferramenta.' },
  suggest: { label: 'Sugerir', hint: 'Eu escrevo rascunhos. Você envia.' },
  approve: { label: 'Agir com aprovação', hint: 'Eu preparo tudo e espero seu ok nas ações importantes.' },
  auto: { label: 'Agir sozinha', hint: 'Eu cuido de tudo e você acompanha pelo histórico.' },
}
