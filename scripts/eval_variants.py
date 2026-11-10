"""O estudo do conselheiro (evals/ESTUDO_CONSELHEIRO.md): as variantes, o que custam e a comparação.

    python scripts/eval_variants.py list                          # as variantes e as variáveis de cada uma
    python scripts/eval_variants.py plan [--reps 3]               # a estimativa do estudo inteiro (de graça, sem rede)
    python scripts/eval_variants.py estimate customer_reply C3    # a estimativa de uma variante (de graça, sem rede)
    python scripts/eval_variants.py run customer_reply C3 --reps 3 # a rodada paga de uma variante
    python scripts/eval_variants.py report customer_reply         # a comparação das rodadas (de graça, sem rede)

Como o scripts/run_evals.py, este script aponta o banco para um arquivo temporário antes de carregar o app: nada aqui
abre o app.db. A rodada paga é o `run` de sempre das avaliações, com todas as travas dele (MIRA_EVALS_PAID=1, a chave
da Anthropic, a aprovação do Luiz, a estimativa impressa e a confirmação); este script só aplica a receita da variante.
"""

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Sempre um arquivo de proteção, nunca o banco do app (nem o do .env): nada aqui precisa dele.
os.environ["DATABASE_URL"] = "sqlite:///" + (Path(tempfile.gettempdir()) / "mira-evals-guarda.db").as_posix()
os.environ.setdefault("SCHEDULER_ENABLED", "false")

from evals.harness.variants import main  # noqa: E402 - depois de proteger o banco

if __name__ == "__main__":
    raise SystemExit(main())
