"""As avaliações da Luvela (F1.9): `python scripts/run_evals.py --help`.

Antes de carregar o app, este script aponta o banco para um arquivo temporário: as avaliações nunca abrem o app.db
(cada caso cria o próprio banco SQLite, que some no fim). A rodada paga só roda com MIRA_EVALS_PAID=1; o resto é de
graça e não sai para a rede. Com `run ... --batch`, a rodada paga vai em lote (Batch API, metade do preço; a resposta
chega em até 24 h e o tempo de resposta não é medido). O passo a passo está em evals/README.md.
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

from evals.harness.cli import main  # noqa: E402 - depois de proteger o banco

if __name__ == "__main__":
    raise SystemExit(main())
