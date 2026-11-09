// O nome do app. Preços, franquias e planos vêm do servidor (GET /api/plans, a fonte única): a tela Planos lê de lá.
export const APP_NAME = 'Mira'
// Só para frases curtas fora de Planos (o convite do Studio no Criar). Um teste confere que batem com o servidor
// (app/services/business/plans.py); mudou lá, muda aqui.
export const PRO_PRICE = 'R$ 97'
export const STUDIO_PRICE = 'R$ 197'
