# web — interface do Nexo

Painel do dono da empresa: cadastro e login, tela inicial com o agente, chat com propostas para aprovar,
conectores com níveis de permissão, cérebro da empresa em camadas, automações e planos.

## O que vem do backend (FastAPI, rotas `/api`)

- conta, login e sessão (cookie httpOnly);
- cérebro, conectores, automações e conversas com o agente, salvos no banco;
- o agente: com `ANTHROPIC_API_KEY` no `.env` ele usa o Claude; sem chave, responde em modo demonstração.

A tela **Conversas** (clientes no WhatsApp) ainda é demonstração local, até o WhatsApp oficial ser ligado.

## Rodar localmente

Na raiz do projeto:

```bash
.venv/Scripts/python.exe -m alembic upgrade head
```

```bash
.venv/Scripts/python.exe -m uvicorn app.main:app --port 8000
```

Em outro terminal:

```bash
npm --prefix web run dev
```

Abra `http://localhost:5173`. O Vite repassa `/api` para o backend na porta 8000.

Nome do produto e preço do Pro ficam em `src/config.ts`.
