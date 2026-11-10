"""Vale para todos os testes (o pytest carrega este arquivo antes de qualquer teste e antes de importar o app).

Os testes nunca leem o .env do computador: lá ficam as chaves reais da Anthropic e da Deepgram e os interruptores do
aprendizado ligados. Com MIRA_ENV_FILE vazio, as configurações vêm só dos padrões do código e do que cada teste pedir
(app/core/config.py).
"""

import os

os.environ["MIRA_ENV_FILE"] = ""
