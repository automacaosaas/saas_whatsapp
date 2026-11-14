/**
 * O aprendizado que ainda não está ligado para os clientes (docs/MIRA_IA_EVOLUCAO.md: a fundação está pronta, as
 * frentes constroem o resto, nada liga em produção sem o ok do Luiz). O site só fala de cada um quando a chave dele for
 * `true`. Quem liga a chave: a frente de evolução da IA, junto com o Luiz, no mesmo dia em que a função passar a valer
 * para os clientes. Na versão 2 do site a página não lê este arquivo: ele fica para o script de métricas e para o dia
 * em que o site voltar a falar do aprendizado (docs/MIRA_SITE.md, anexo, tabela de arquivos).
 */
export const LEARNING_FEATURES = {
  /** A noite: a IA organiza o Cérebro de cada empresa e, de manhã, o dono confere os cartões. */
  nightly: false,
  /** O aviso das segundas com o que a IA aprendeu na semana. */
  weekly: false,
  /** Contagens somadas entre empresas do mesmo ramo, sem dado de nenhuma: empresa nova começa mais esperta. */
  network: false,
} as const

/** As frases que entram quando cada chave ligar (modelos: passe por `fill()`). Na versão 2 nenhuma seção as usa ainda. */
export const LEARNING_COPY = {
  nightly: 'Toda noite, {ela} organiza o Cérebro da sua empresa. De manhã, você confere e decide.',
  weekly: 'Toda segunda, {ela} conta o que aprendeu sobre a sua empresa na semana.',
  network: 'Cada empresa nova já começa sabendo o básico do seu ramo, sem usar dado de nenhuma outra empresa.',
} as const
