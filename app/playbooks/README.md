# Roteiros por ramo e como eles mudam

Cada pasta aqui é o roteiro de um ramo (formato Agent Skills): `SKILL.md`, `places.yaml` e `evals/evals.json`, todos
com a mesma versão. O formato está em `app/services/business/playbooks.py` e em `generico/places.yaml`.

## De onde vêm as mudanças

Toda semana a Rede Luvela (`app/services/business/rede.py`) soma sinais de uso entre as empresas, sempre com 5 empresas
ou mais por contagem e sem texto, nome, valor ou mensagem de nenhuma delas. Uma análise em lote lê só essas contagens e
escreve **sugestões** na fila da equipe (`playbook_proposals`). Nenhuma IA muda um roteiro: quem muda é a equipe.

Tipos de sugestão: `new_place` (lugar novo), `better_question` (pergunta melhor), `reorder_first_steps` (primeiros
passos), `routine_idea` (rotina para propor) e `demote_place` (baixar a importância de um lugar).

## Do "aceita" até as empresas

1. Ver a fila e o rascunho da mudança:
   `python scripts/rede_mira_report.py fila` e `python scripts/rede_mira_report.py ver <id>`.
2. Aceitar (ou recusar) com uma nota: `python scripts/rede_mira_report.py decidir <id> aceitar --por <quem>`.
   Uma sugestão recusada não volta por 12 semanas.
3. Fazer a mudança no roteiro, com versão nova nos três arquivos (`SKILL.md` em `metadata.version`, `places.yaml` e
   `evals/evals.json`) e um cenário novo de avaliação para ela (caso inventado, nunca de um cliente).
4. Rodar a avaliação paga, com o ok do Luiz, e conferir que a nota não caiu.
5. Marcar como publicada só quando a versão nova já estiver no código:
   `python scripts/rede_mira_report.py decidir <id> publicar --versao <x.y.z> --por <quem>`.
   O código confere que o roteiro do ramo está nessa versão, que ela é mais nova que a da sugestão e, num lugar novo,
   que a chave já existe no roteiro.

As rotinas dos roteiros 0.1.x ainda não têm `id`: a Rede usa um id tirado do título (`rede.routine_id`, por exemplo
"pedir_avaliacao_no_google"). Ao dar `id` às rotinas numa versão nova, use o mesmo valor para não perder o histórico.
