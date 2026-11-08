# web — interface do Nexo

Protótipo navegável do produto: cadastro, tela inicial com o agente, conversas em tela de celular
(com "assumir controle"), conectores com níveis de permissão, cérebro da empresa em camadas,
automações e planos.

Hoje os dados ficam no navegador (`src/lib/store.tsx`) e o agente é simulado (`src/lib/agent.ts`).
Os próximos passos trocam essas duas peças pela API do backend FastAPI e pelo agente real.

```bash
npm install
npm run dev
```

Nome do produto e preço do Pro ficam em `src/config.ts`.
