# Mira: um único contêiner com a API (FastAPI) e o painel web já construído.
#   docker compose up --build                     sobe o app (a última etapa deste arquivo é a imagem padrão)
#   docker build --target test -t mira-test . && docker run --rm mira-test
#                                                 roda a suíte de testes no mesmo Python e com as mesmas dependências

# 1) Painel: o Vite gera web/dist.
FROM node:24-slim AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# 2) Base: Python, dependências e código. O app e os testes saem daqui.
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN useradd --create-home --uid 10001 mira

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
# Os relatórios de operação (scripts/cost_report.py: custo de IA por empresa e uso do cache).
COPY scripts ./scripts
COPY --from=web /app/web/dist ./web/dist

# 3) Testes (só com --target test): a base mais o que a suíte lê além de app/ (evals/, pytest.ini, web/src, o
# Dockerfile e os exemplos da raiz; o .dockerignore deixa de fora segredos, bancos e arquivos de dono) e o git, que os
# testes de scripts/sprint_cycle.py usam. Sem chave de IA nem de voz (modo demonstração); cada teste cria o próprio
# banco, e o DATABASE_URL aponta para um arquivo que nenhum teste deve criar.
FROM base AS test
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/* && chown mira /app
COPY --chown=mira . .
USER mira
ENV ANTHROPIC_API_KEY= \
    DEEPGRAM_API_KEY= \
    DATABASE_URL=sqlite:////tmp/mira-test-guard.db
ENTRYPOINT ["python", "-m", "pytest", "-p", "no:cacheprovider"]
CMD ["-q"]

# 4) App: a imagem padrão (docker build . e docker compose).
FROM base AS app

ENV DATABASE_URL=sqlite:////data/app.db \
    FILES_DIR=/data/files

# Roda sem root; o SQLite padrão e os arquivos das notas fiscais (FILES_DIR) ficam em /data (monte um volume ali; com
# PostgreSQL via DATABASE_URL, as notas continuam no volume).
RUN mkdir -p /data/files && chown -R mira /data

USER mira
EXPOSE 8000

# O X-Forwarded-For só vale quando a conexão vem de um IP de FORWARDED_ALLOW_IPS (padrão: só a própria máquina).
# Atrás de um proxy, defina essa variável com o IP dele (vários, separados por vírgula). Nunca use "*": qualquer
# cliente poderia inventar o próprio IP e escapar do limite de tentativas de login.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips=\"${FORWARDED_ALLOW_IPS:-127.0.0.1}\""]
