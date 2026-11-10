"""Os números do site de apresentação (docs/MIRA_SITE.md, seção 10 e anexo A.3.8).

    python scripts/site_metrics.py plans [--write]
        Gera web/src/site/data/plans.json de plans.catalog() (só imports, sem banco). Sem --write, só mostra.
    python scripts/site_metrics.py check
        Confere web/src/site/data/metrics.json (campos e regras de exibição) e se o plans.json bate com o servidor.
        Sai com 1 quando algo não passa.
    python scripts/site_metrics.py latency --database-url <url> [--days 30 | --since AAAA-MM-DD] [--task owner_chat]
                                           [--json] [--write]
        Lê SÓ números agregados do banco indicado: a mediana e o p90 do tempo de resposta da IA por tarefa (tabela
        ai_usage, chamadas que deram certo, de alguém esperando), quantos pedidos foram medidos e quantos áudios foram
        transcritos (só a contagem de mensagens "por voz"). Nunca lê conteúdo, nome, e-mail, empresa ou id.
        Com --write, grava esse resumo, com a data, no bloco "aiUsage" do metrics.json. O que aparece no site continua
        sendo decidido por uma pessoa (a lista "metrics" do mesmo arquivo, com data, amostras e método).

O banco vem só de --database-url ou da variável DATABASE_URL do ambiente: o script nunca lê o .env por conta própria
e nunca cria um banco (um SQLite que não existe é erro; ele abre só para leitura). A URL nunca é impressa (pode ter
senha).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sqlite3
import statistics
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
DATA_DIR = REPO / "web" / "src" / "site" / "data"
PLANS_FILE = DATA_DIR / "plans.json"
METRICS_FILE = DATA_DIR / "metrics.json"

METRICS_VERSION = 1
METRIC_KINDS = ("medicao", "fato")
METRIC_SOURCES = ("manual", "ai_usage")
METRIC_PLANS = ("free", "pro", "studio")
# A partir de quantas amostras a palavra "média" pode aparecer (seção 10).
MIN_SAMPLES_FOR_AVERAGE = 10
DEFAULT_WINDOW_DAYS = 30
# O que o bloco "aiUsage" pode ter: só números, datas e nomes de tarefa (nada que identifique alguém).
AI_USAGE_KEYS = {
    "generatedOn",
    "since",
    "windowDays",
    "source",
    "filters",
    "measuredRequests",
    "tasks",
    "voiceTranscriptions",
}
AI_USAGE_TASK_KEYS = {"task", "requests", "medianMs", "p90Ms"}
TASK_NAME = re.compile(r"^[a-z][a-z0-9_]{0,39}$")


def dump_json(data: Any) -> str:
    """O formato dos arquivos de dados do site: UTF-8 legível, 2 espaços e quebra de linha no fim."""
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


# ---------- plans.json ----------


def plans_catalog() -> dict:
    """O catálogo do servidor (preços, franquias, assinatura aberta). Importa o app só aqui."""
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from app.services.business.plans import catalog

    return catalog()


def plans_problems(path: Path | None = None) -> list[str]:
    path = path or PLANS_FILE
    expected = dump_json(plans_catalog())
    try:
        current = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return [f"{path.name} não existe: rode `python scripts/site_metrics.py plans --write`"]
    if current.replace("\r\n", "\n") != expected:
        return [f"{path.name} não bate com plans.catalog(): rode `python scripts/site_metrics.py plans --write`"]
    return []


# ---------- metrics.json ----------


def _text(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _valid_date(value: Any) -> bool:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def metric_problems(metric: Any) -> list[str]:
    """As mesmas regras de web/src/site/data/metrics.ts (metricProblems): vazio = pode aparecer no site."""
    if not isinstance(metric, dict):
        return ["não é um objeto"]
    fields = ("id", "label", "display", "description", "method")
    problems = [f"{field} vazio" for field in fields if not _text(metric.get(field))]
    kind = metric.get("kind")
    if kind not in METRIC_KINDS:
        problems.append("kind inválido")
    if metric.get("source") not in METRIC_SOURCES:
        problems.append("source inválido")
    if "plan" in metric and metric["plan"] not in METRIC_PLANS:
        problems.append("plano inválido")
    samples = metric.get("samples")
    if kind == "medicao":
        if not _valid_date(metric.get("measuredOn")):
            problems.append("medição sem data válida")
        if not isinstance(samples, int) or isinstance(samples, bool) or samples < 1:
            problems.append("medição sem amostras")
    if kind == "fato" and ("measuredOn" in metric or "samples" in metric):
        problems.append("fato não leva data nem amostras")
    display = metric.get("display") if isinstance(metric.get("display"), str) else ""
    if metric.get("approx") and not display.startswith("~"):
        problems.append('aproximado precisa começar com "~"')
    counted = samples if isinstance(samples, int) else 0
    if re.search(r"\bm[ée]dia\b", display, re.IGNORECASE) and counted < MIN_SAMPLES_FOR_AVERAGE:
        problems.append('"média" só com 10 amostras ou mais')
    description = metric.get("description") if isinstance(metric.get("description"), str) else ""
    if re.search(r"%|\bvezes\b|\d\s*x\b", f"{display} {description}", re.IGNORECASE):
        problems.append('sem porcentagem nem "x vezes"')
    return problems


def ai_usage_problems(block: Any) -> list[str]:
    """O resumo do banco no metrics.json: só as chaves esperadas, só números e nomes de tarefa."""
    if not isinstance(block, dict):
        return ["aiUsage não é um objeto"]
    problems = [f"aiUsage: chave inesperada {key}" for key in sorted(set(block) - AI_USAGE_KEYS)]
    if not _valid_date(block.get("generatedOn")) or not _valid_date(block.get("since")):
        problems.append("aiUsage: datas inválidas")
    for field in ("windowDays", "measuredRequests", "voiceTranscriptions"):
        value = block.get(field)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            problems.append(f"aiUsage: {field} precisa ser um número inteiro")
    tasks = block.get("tasks")
    if not isinstance(tasks, list):
        return [*problems, "aiUsage: tasks precisa ser uma lista"]
    for item in tasks:
        if not isinstance(item, dict) or set(item) != AI_USAGE_TASK_KEYS:
            problems.append("aiUsage: tarefa com campos inesperados")
            continue
        if not isinstance(item["task"], str) or not TASK_NAME.match(item["task"]):
            problems.append("aiUsage: nome de tarefa inválido")
        for field in ("requests", "medianMs", "p90Ms"):
            if not isinstance(item[field], int) or isinstance(item[field], bool) or item[field] < 0:
                problems.append(f"aiUsage: {field} precisa ser um número inteiro")
    return problems


def metrics_file_problems(path: Path | None = None) -> list[str]:
    path = path or METRICS_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"{path.name} ilegível: {exc}"]
    valid = isinstance(data, dict) and data.get("version") == METRICS_VERSION and isinstance(data.get("metrics"), list)
    if not valid:
        return [f"{path.name}: precisa de version {METRICS_VERSION} e da lista metrics"]
    problems: list[str] = []
    ids: set[str] = set()
    for metric in data["metrics"]:
        name = metric.get("id", "?") if isinstance(metric, dict) else "?"
        if name in ids:
            problems.append(f"{name}: id repetido")
        ids.add(name)
        problems += [f"{name}: {problem}" for problem in metric_problems(metric)]
    if "aiUsage" in data:
        problems += ai_usage_problems(data["aiUsage"])
    return problems


# ---------- latency (só agregados) ----------


class MetricsError(Exception):
    """Erro para a pessoa que rodou o script (sem a URL do banco, que pode ter senha)."""


def _engine(database_url: str):
    from sqlalchemy import create_engine
    from sqlalchemy.engine import make_url

    url = make_url(database_url)
    if url.get_backend_name() == "sqlite":
        database = url.database or ""
        if database in ("", ":memory:") or database.startswith("file:"):
            raise MetricsError("SQLite: indique o arquivo do banco (sqlite:///caminho/do/banco.db).")
        path = Path(database).expanduser().resolve()
        if not path.is_file():
            raise MetricsError("O banco SQLite indicado não existe (o script nunca cria um banco).")
        uri = f"{path.as_uri()}?mode=ro"
        return create_engine("sqlite://", creator=lambda: sqlite3.connect(uri, uri=True))
    return create_engine(url)


def percentile(values: list[int], fraction: float) -> int:
    """Percentil pelo posto mais próximo (o p90 é um valor que existe na amostra)."""
    ordered = sorted(values)
    rank = max(1, math.ceil(fraction * len(ordered)))
    return ordered[rank - 1]


def latency_report(
    database_url: str,
    *,
    since: date | None = None,
    days: int = DEFAULT_WINDOW_DAYS,
    task: str | None = None,
    today: date | None = None,
) -> dict:
    """O resumo agregado: por tarefa, quantos pedidos, a mediana e o p90 (ms); e quantos áudios foram transcritos."""
    from sqlalchemy import MetaData, Table, and_, func, inspect, select

    today = today or datetime.now(timezone.utc).date()
    start = since or (today - timedelta(days=days))
    if start > today:
        raise MetricsError("A data de início fica no futuro.")
    if task is not None and not TASK_NAME.match(task):
        raise MetricsError("Nome de tarefa inválido.")
    engine = _engine(database_url)
    try:
        tables = set(inspect(engine).get_table_names())
        if "ai_usage" not in tables:
            raise MetricsError("O banco não tem a tabela ai_usage.")
        metadata = MetaData()
        usage = Table("ai_usage", metadata, autoload_with=engine)
        start_at = datetime(start.year, start.month, start.day, tzinfo=timezone.utc)
        bound_start = start_at.replace(tzinfo=None) if engine.dialect.name == "sqlite" else start_at
        conditions = [usage.c.created_at >= bound_start, usage.c.outcome == "ok", usage.c.latency_ms.is_not(None)]
        filters: dict[str, Any] = {"outcome": "ok"}
        # Só quem esperava a resposta (nada de lotes, tarefas de fundo ou avaliações), quando o banco já sabe disso.
        if "origin" in usage.c:
            conditions.append(usage.c.origin == "request")
            filters["origin"] = "request"
        if "batch" in usage.c:
            conditions.append(usage.c.batch.is_(False))
            filters["batch"] = False
        if task:
            conditions.append(usage.c.task == task)
            filters["task"] = task
        by_task: dict[str, list[int]] = {}
        voice = 0
        with engine.connect() as conn:
            if engine.dialect.name == "postgresql":
                conn.exec_driver_sql("SET TRANSACTION READ ONLY")
            for name, latency in conn.execute(select(usage.c.task, usage.c.latency_ms).where(and_(*conditions))):
                if isinstance(latency, int) and latency >= 0 and isinstance(name, str) and TASK_NAME.match(name):
                    by_task.setdefault(name, []).append(latency)
            if "agent_messages" in tables:
                messages = Table("agent_messages", metadata, autoload_with=engine)
                if "via" in messages.c:
                    voice = conn.execute(
                        select(func.count()).where(messages.c.via == "voice", messages.c.created_at >= bound_start)
                    ).scalar_one()
    finally:
        engine.dispose()
    rows = [
        {
            "task": name,
            "requests": len(values),
            "medianMs": round(statistics.median(values)),
            "p90Ms": percentile(values, 0.9),
        }
        for name, values in sorted(by_task.items(), key=lambda item: (-len(item[1]), item[0]))
    ]
    return {
        "generatedOn": today.isoformat(),
        "since": start.isoformat(),
        "windowDays": (today - start).days,
        "source": "ai_usage",
        "filters": filters,
        "measuredRequests": sum(row["requests"] for row in rows),
        "tasks": rows,
        "voiceTranscriptions": int(voice),
    }


def write_ai_usage(report: dict, path: Path | None = None) -> None:
    """Grava o resumo no bloco "aiUsage" do metrics.json; a lista "metrics" (o que o site mostra) fica como está."""
    path = path or METRICS_FILE
    data = json.loads(path.read_text(encoding="utf-8"))
    problems = ai_usage_problems(report)
    if problems:
        raise MetricsError("; ".join(problems))
    data["aiUsage"] = report
    path.write_text(dump_json(data), encoding="utf-8", newline="\n")


def format_report(report: dict) -> str:
    lines = [
        f"Tempo de resposta da IA de {report['since']} a {report['generatedOn']} ({report['windowDays']} dias)",
        f"Pedidos medidos: {report['measuredRequests']}  ·  áudios transcritos: {report['voiceTranscriptions']}",
    ]
    if not report["tasks"]:
        lines.append("Nenhuma chamada medida nesse período.")
    for row in report["tasks"]:
        lines.append(
            f"  {row['task']:<24} {row['requests']:>6} pedidos  ·  mediana {row['medianMs'] / 1000:.1f} s"
            f"  ·  p90 {row['p90Ms'] / 1000:.1f} s"
        )
    lines.append("Antes de levar um número para o site: data, amostras e método (docs/MIRA_SITE.md, seção 10).")
    return "\n".join(lines)


# ---------- linha de comando ----------


def _parse_date(value: str) -> date:
    if not _valid_date(value):
        raise argparse.ArgumentTypeError("use AAAA-MM-DD")
    return date.fromisoformat(value)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Números do site de apresentação.")
    commands = parser.add_subparsers(dest="command", required=True)
    plans = commands.add_parser("plans", help="gera o plans.json a partir de plans.catalog()")
    plans.add_argument("--write", action="store_true", help="grava em web/src/site/data/plans.json")
    commands.add_parser("check", help="confere metrics.json e plans.json")
    latency = commands.add_parser("latency", help="mediana e p90 do tempo de resposta (só agregados)")
    latency.add_argument("--database-url", default=None, help="URL do banco (padrão: a variável DATABASE_URL)")
    window = latency.add_mutually_exclusive_group()
    window.add_argument("--days", type=int, default=DEFAULT_WINDOW_DAYS, help="últimos N dias (padrão: 30)")
    window.add_argument("--since", type=_parse_date, default=None, help="desde AAAA-MM-DD")
    latency.add_argument("--task", default=None, help="só uma tarefa (por exemplo, owner_chat)")
    latency.add_argument("--json", action="store_true", help="imprime o resumo em JSON")
    latency.add_argument("--write", action="store_true", help='grava o resumo no bloco "aiUsage" do metrics.json')
    latency.add_argument("--metrics-file", type=Path, default=None, help=argparse.SUPPRESS)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "plans":
        text = dump_json(plans_catalog())
        if args.write:
            PLANS_FILE.write_text(text, encoding="utf-8", newline="\n")
            print(f"Gravado: {PLANS_FILE.relative_to(REPO).as_posix()}")
        else:
            sys.stdout.write(text)
        return 0
    if args.command == "check":
        problems = metrics_file_problems() + plans_problems()
        for problem in problems:
            print(f"- {problem}")
        print("Tudo certo." if not problems else f"{len(problems)} problema(s).")
        return 1 if problems else 0
    # latency
    database_url = args.database_url or os.environ.get("DATABASE_URL")
    if not database_url:
        print("Indique o banco: --database-url <url> (ou a variável DATABASE_URL).", file=sys.stderr)
        return 2
    if args.days is not None and args.days < 1:
        print("--days precisa ser 1 ou mais.", file=sys.stderr)
        return 2
    try:
        report = latency_report(database_url, since=args.since, days=args.days, task=args.task)
        if args.write:
            write_ai_usage(report, args.metrics_file)
    except MetricsError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(dump_json(report) if args.json else format_report(report), end="" if args.json else "\n")
    if args.write:
        print(f"Resumo gravado em {(args.metrics_file or METRICS_FILE).name} (bloco aiUsage).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
