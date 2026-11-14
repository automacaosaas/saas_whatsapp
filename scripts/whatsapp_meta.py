"""Conversa com a Meta sobre o WhatsApp da Luvela, pela API oficial, sem mostrar nenhuma chave.

Para que serve (os passos de docs/WHATSAPP_TESTE.md que não têm botão no painel novo da Meta):

    python scripts/whatsapp_meta.py ver             as inscrições do app (endereço de retorno e campos)
    python scripts/whatsapp_meta.py assinar <url>   diz à Meta o endereço de retorno e assina o campo "messages"
    python scripts/whatsapp_meta.py desligar        tira o endereço de retorno (ao fechar o túnel)
    python scripts/whatsapp_meta.py conta           quais apps a conta do WhatsApp avisa
    python scripts/whatsapp_meta.py conta-assinar   põe o nosso app na lista de avisos da conta (uma vez por conta)
    python scripts/whatsapp_meta.py saude           a Meta deixa enviar? Se não, por quê (número, conta, empresa, app)

As chaves saem do .env do projeto e só viajam dentro dos pedidos para graph.facebook.com, no cabeçalho ou no corpo,
nunca no endereço: WHATSAPP_APP_SECRET e WHATSAPP_VERIFY_TOKEN (inscrições do app), WHATSAPP_ACCESS_TOKEN (conta e
saúde; é o token temporário do painel, que vence em cerca de uma hora e meia). Os números que não são segredo também
ficam no .env: WHATSAPP_APP_ID, WHATSAPP_WABA_ID (a "Identificação da conta de mensagens" do painel) e
WHATSAPP_PHONE_NUMBER_ID. Nada do que este script imprime leva chave, e números longos saem mascarados.

Lembretes de 14/11/2026: são DUAS inscrições (a do app e a da conta). Sem a da conta, a mensagem do cliente aparece
no painel da Meta e não chega na Luvela. E, antes de culpar a Luvela por um envio recusado, rode "saude".
"""

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GRAPH = "https://graph.facebook.com/v26.0"
CALLBACK_PATH = "/webhooks/whatsapp"


def env_value(name: str) -> str:
    path = ROOT / ".env"
    if not path.exists():
        return ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip()
    return ""


class Meta:
    def __init__(self) -> None:
        self.hidden: list[str] = []

    def secret(self, name: str) -> str:
        value = env_value(name)
        if not value:
            raise SystemExit(f"Falta {name} no .env.")
        self.hidden.append(value)
        return value

    def clean(self, text: str) -> str:
        for value in self.hidden:
            text = text.replace(value, "[oculto]")
        return re.sub(r"\d{6,}", lambda match: "*" * len(match.group(0)), text)

    def call(
        self, method: str, node: str, token: str, *, fields: dict | None = None, query: dict | None = None
    ) -> tuple[int, dict]:
        url = f"{GRAPH}/{node}" + ("?" + urllib.parse.urlencode(query) if query else "")
        data = urllib.parse.urlencode(fields).encode() if fields is not None else None
        headers = {"Authorization": "Bearer " + token, "User-Agent": "luvela-whatsapp-meta"}
        request = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                return response.status, json.loads(response.read().decode("utf-8", "replace") or "{}")
        except urllib.error.HTTPError as error:
            raw = error.read().decode("utf-8", "replace")
            try:
                return error.code, json.loads(raw)
            except ValueError:
                return error.code, {"error": {"message": raw[:300]}}
        except Exception as error:  # noqa: BLE001 - o script só relata
            return 0, {"error": {"message": type(error).__name__}}

    def failed(self, status: int, body: dict) -> bool:
        if "error" not in body:
            return False
        err = body["error"]
        print(f"resposta {status} | ERRO tipo={err.get('type')} código={err.get('code')} sub={err.get('error_subcode')}")
        print("   " + self.clean(str(err.get("message", "")))[:500])
        if err.get("code") == 190:
            print("   O token de acesso venceu: gere outro no painel (Etapa 1, Gerar token) e cole no .env.")
        return True


def app_subscriptions(meta: Meta, mode: str, callback: str | None) -> int:
    app_id = env_value("WHATSAPP_APP_ID") or sys.exit("Falta WHATSAPP_APP_ID no .env.")
    secret = meta.secret("WHATSAPP_APP_SECRET")
    token = f"{app_id}|{secret}"
    meta.hidden.append(token)
    node = f"{app_id}/subscriptions"
    if mode == "assinar":
        if not callback or not callback.startswith("https://") or not callback.endswith(CALLBACK_PATH):
            sys.exit(f"O endereço precisa começar com https:// e terminar em {CALLBACK_PATH}. Nada foi enviado.")
        fields = {
            "object": "whatsapp_business_account",
            "callback_url": callback,
            "verify_token": meta.secret("WHATSAPP_VERIFY_TOKEN"),
            "fields": "messages",
        }
        status, body = meta.call("POST", node, token, fields=fields)
        if meta.failed(status, body):
            return 1
        print(f"resposta {status} | a Meta verificou o endereço e assinou 'messages': {bool(body.get('success'))}")
    elif mode == "desligar":
        status, body = meta.call("DELETE", node, token, query={"object": "whatsapp_business_account"})
        if meta.failed(status, body):
            return 1
        print(f"resposta {status} | endereço de retorno removido: {bool(body.get('success'))}")
    status, body = meta.call("GET", node, token)
    if meta.failed(status, body):
        return 1
    rows = body.get("data", [])
    print(f"inscrições do app: {len(rows)}")
    for row in rows:
        names = [field.get("name") for field in row.get("fields", [])]
        print(f"   objeto={row.get('object')} ativo={row.get('active')} campos={names} endereço={row.get('callback_url')}")
    return 0


def account_subscriptions(meta: Meta, subscribe: bool) -> int:
    app_id = env_value("WHATSAPP_APP_ID")
    waba_id = env_value("WHATSAPP_WABA_ID") or sys.exit("Falta WHATSAPP_WABA_ID no .env.")
    token = meta.secret("WHATSAPP_ACCESS_TOKEN")
    node = f"{waba_id}/subscribed_apps"
    if subscribe:
        status, body = meta.call("POST", node, token, fields={})
        if meta.failed(status, body):
            return 1
        print(f"resposta {status} | app inscrito na conta: {bool(body.get('success'))}")
    status, body = meta.call("GET", node, token)
    if meta.failed(status, body):
        return 1
    apps = [row.get("whatsapp_business_api_data") or {} for row in body.get("data", [])]
    print(f"apps que a conta avisa: {len(apps)}")
    ours = False
    for app in apps:
        mine = bool(app_id) and str(app.get("id")) == app_id
        ours = ours or mine
        print(f"   {app.get('name')} | é o nosso: {'sim' if mine else 'não'}")
    if not ours:
        print("   O nosso app NÃO está na lista: as mensagens dos clientes não chegam. Rode 'conta-assinar'.")
    return 0


def health(meta: Meta) -> int:
    phone_id = env_value("WHATSAPP_PHONE_NUMBER_ID") or sys.exit("Falta WHATSAPP_PHONE_NUMBER_ID no .env.")
    token = meta.secret("WHATSAPP_ACCESS_TOKEN")
    status, body = meta.call("GET", phone_id, token, query={"fields": "health_status,quality_rating,messaging_limit_tier"})
    if meta.failed(status, body):
        return 1
    report = body.get("health_status") or {}
    print(f"pode enviar (geral): {report.get('can_send_message')}")
    print(f"qualidade: {body.get('quality_rating')} | limite: {body.get('messaging_limit_tier')}")
    for entity in report.get("entities", []):
        print(f"   {entity.get('entity_type')}: {entity.get('can_send_message')}")
        for error in entity.get("errors", []):
            description = str(error.get("error_description", ""))
            if "SIP" in description:  # chamadas de voz: não é assunto da Luvela
                continue
            print("      - " + meta.clean(description))
            print("        o que a Meta sugere: " + meta.clean(str(error.get("possible_solution", ""))))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Inscrições e saúde do WhatsApp da Luvela na Meta, sem mostrar chaves.")
    parser.add_argument("acao", choices=["ver", "assinar", "desligar", "conta", "conta-assinar", "saude"])
    parser.add_argument("endereco", nargs="?", help=f"só para 'assinar': https://<túnel>{CALLBACK_PATH}")
    args = parser.parse_args()
    meta = Meta()
    if args.acao in ("ver", "assinar", "desligar"):
        return app_subscriptions(meta, args.acao, args.endereco)
    if args.acao in ("conta", "conta-assinar"):
        return account_subscriptions(meta, args.acao == "conta-assinar")
    return health(meta)


if __name__ == "__main__":
    sys.exit(main())
