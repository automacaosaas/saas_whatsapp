"""Confere a porta só da Meta (8010) sem mostrar nenhum segredo.

Lê o token de verificação e o segredo do app direto do .env do projeto, usa os dois só para montar os pedidos e imprime
apenas códigos de resposta e sim/não. Uso:

    python scripts/whatsapp_check_port.py . [endereço base, padrão http://127.0.0.1:8010]

Com um endereço público (o do túnel), ele NÃO manda o token certo nem um aviso assinado: só confere que o endereço
chega na porta e que ela recusa quem não é a Meta.
"""
import hashlib
import hmac
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


def env_value(root: Path, name: str) -> str:
    for line in (root / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip()
    return ""


def call(url: str, *, data: bytes | None = None, headers: dict | None = None) -> tuple[int, str]:
    request = urllib.request.Request(url, data=data, headers={"User-Agent": "confere-porta", **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.read(400).decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read(400).decode("utf-8", "replace")
    except Exception as error:  # noqa: BLE001 - a conferência só relata
        return 0, type(error).__name__


def main() -> int:
    root = Path(sys.argv[1])
    base = (sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8010").rstrip("/")
    local = base.startswith("http://127.0.0.1") or base.startswith("http://localhost")
    hook = base + "/webhooks/whatsapp"
    ok = True

    def line(label: str, good: bool, detail: str) -> None:
        nonlocal ok
        ok = ok and good
        print(f"{'ok ' if good else 'FALHOU'}  {label}: {detail}")

    status, _ = call(base + "/")
    line("raiz não mostra nada", status == 404, f"resposta {status}")
    for path in ("/docs", "/api/health", "/login", "/webhook"):
        status, _ = call(base + path)
        line(f"{path} não existe nessa porta", status in (404, 405), f"resposta {status}")

    wrong = urllib.parse.urlencode({"hub.mode": "subscribe", "hub.verify_token": "token-errado-de-proposito", "hub.challenge": "777"})
    status, body = call(hook + "?" + wrong)
    line("verificação com token errado é recusada", status == 403 and "777" not in body, f"resposta {status}")

    body_bytes = json.dumps({"object": "whatsapp_business_account", "entry": []}).encode()
    status, _ = call(hook, data=body_bytes, headers={"Content-Type": "application/json"})
    line("aviso sem assinatura é recusado", status in (401, 403), f"resposta {status}")
    status, _ = call(hook, data=body_bytes, headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=" + "0" * 64})
    line("aviso com assinatura inventada é recusado", status in (401, 403), f"resposta {status}")

    if local:
        token = env_value(root, "WHATSAPP_VERIFY_TOKEN")
        secret = env_value(root, "WHATSAPP_APP_SECRET")
        right = urllib.parse.urlencode({"hub.mode": "subscribe", "hub.verify_token": token, "hub.challenge": "424242"})
        status, body = call(hook + "?" + right)
        line("verificação com o token do .env passa", status == 200 and body.strip() == "424242", f"resposta {status}, devolveu o número de conferência: {'sim' if body.strip() == '424242' else 'não'}")
        signature = "sha256=" + hmac.new(secret.encode(), body_bytes, hashlib.sha256).hexdigest()
        status, _ = call(hook, data=body_bytes, headers={"Content-Type": "application/json", "X-Hub-Signature-256": signature})
        line("aviso vazio assinado com o segredo do .env é aceito", status == 200, f"resposta {status}")
    else:
        print("      (endereço público: não mandei o token certo nem aviso assinado)")

    print("TUDO CERTO" if ok else "TEM FALHA")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
