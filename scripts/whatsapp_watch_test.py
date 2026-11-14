"""Acompanha um teste inteiro do WhatsApp sem mostrar texto nem telefone: espera a mensagem do cliente chegar, o
cartão nascer, o dono tocar em "Enviar" e os avisos de entrega da Meta. Só lê o banco (modo somente leitura).

    python scripts/whatsapp_watch_test.py app.db [segundos, padrão 1200]
"""
import json
import re
import sqlite3
import sys
import time


def connect(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
    db.row_factory = sqlite3.Row
    return db


def mask(text: str) -> str:
    return re.sub(r"\d{4,}", lambda m: "*" * len(m.group(0)), text)


def top(db: sqlite3.Connection, table: str) -> int:
    return db.execute(f"SELECT COALESCE(MAX(rowid), 0) FROM {table}").fetchone()[0]


def newest_card(db: sqlite3.Connection, after: int):
    return db.execute(
        "SELECT rowid AS rid, * FROM mira_actions WHERE rowid > ? AND type = 'whatsapp_reply' ORDER BY rowid DESC LIMIT 1", (after,)
    ).fetchone()


def main() -> int:
    path = sys.argv[1]
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 1200
    db = connect(path)
    base = {t: top(db, t) for t in ("whatsapp_events", "customer_messages", "mira_actions")}
    db.close()
    print("vigiando a partir de", base, flush=True)
    started = time.time()
    stage, stamp, card_rid = "esperando a mensagem", None, None
    while time.time() - started < limit:
        time.sleep(2)
        try:
            db = connect(path)
            if stage == "esperando a mensagem" and top(db, "whatsapp_events") > base["whatsapp_events"]:
                stage, stamp = "esperando o cartão", time.time()
                print(time.strftime("%H:%M:%S"), "chegou a mensagem do cliente", flush=True)
            if stage == "esperando o cartão":
                card = newest_card(db, base["mira_actions"])
                if card is not None:
                    stage, card_rid = "esperando o Enviar", card["rid"]
                    print(time.strftime("%H:%M:%S"), "o cartão nasceu; esperando o toque em Enviar", flush=True)
                elif time.time() - stamp > 90:
                    print("a mensagem chegou, mas nenhum cartão nasceu em 90 segundos")
                    db.close()
                    break
            if stage == "esperando o Enviar":
                card = db.execute("SELECT status FROM mira_actions WHERE rowid = ?", (card_rid,)).fetchone()
                if card["status"] != "pending":
                    stage, stamp = "esperando a entrega", time.time()
                    print(time.strftime("%H:%M:%S"), "o cartão mudou para", card["status"], "; esperando a Meta dizer se entregou", flush=True)
            if stage == "esperando a entrega" and time.time() - stamp > 45:
                db.close()
                break
            db.close()
        except sqlite3.Error:
            continue
    db = connect(path)
    print("== parou em:", stage)
    if card_rid is not None:
        card = db.execute("SELECT * FROM mira_actions WHERE rowid = ?", (card_rid,)).fetchone()
        out = {"status": card["status"]}
        keys = card.keys()
        if "payload" in keys and card["payload"]:
            payload = json.loads(card["payload"]) if isinstance(card["payload"], str) else card["payload"]
            text = str(payload.get("text") or "")
            out["simulado"] = payload.get("simulated")
            out["texto_caracteres"] = len(text)
            out["vezes_que_diz_Sou_a_Luvela"] = text.count("Sou a Luvela")
            out["vezes_que_diz_assistente_virtual"] = text.lower().count("assistente virtual")
        if "result" in keys and card["result"]:
            result = json.loads(card["result"]) if isinstance(card["result"], str) else card["result"]
            out["result"] = {k: (v if isinstance(v, (int, float, bool)) else mask(str(v))[:220]) for k, v in dict(result).items()}
        if "receipt" in keys and card["receipt"]:
            out["recibo"] = mask(str(card["receipt"]))[:220]
        print("cartão:", json.dumps(out, ensure_ascii=False, default=str))
    cols = [r["name"] for r in db.execute("PRAGMA table_info(customer_messages)")]
    pick = [c for c in ("id", "direction", "sender", "status", "kind", "error_code") if c in cols]
    for row in db.execute(f"SELECT {', '.join(pick)}, LENGTH(COALESCE(text, '')) AS n FROM customer_messages WHERE rowid > ? ORDER BY rowid", (base["customer_messages"],)):
        print("mensagem:", {c: row[c] for c in pick}, "| texto com", row["n"], "caracteres")
    ecols = [r["name"] for r in db.execute("PRAGMA table_info(whatsapp_events)")]
    epick = [c for c in ("id", "state", "kind", "attempts", "error") if c in ecols]
    for row in db.execute(f"SELECT {', '.join(epick)}, payload FROM whatsapp_events WHERE rowid > ? ORDER BY rowid", (base["whatsapp_events"],)):
        kind = ""
        try:
            payload = json.loads(row["payload"]) if isinstance(row["payload"], str) else (row["payload"] or {})
            kind = str(payload.get("type") or "")
        except (ValueError, AttributeError):
            pass
        print("aviso da Meta:", {c: row[c] for c in epick}, "| tipo:", kind)
    db.close()
    print("FIM")
    return 0 if stage == "esperando a entrega" else 3


if __name__ == "__main__":
    sys.exit(main())
