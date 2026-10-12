# RISKS_AND_DECISIONS

## Inbound A3 — decisões e riscos do processing claim

Decisões:

- `InboundEvent` é a unidade canônica de claim;
- `InboundMessage.processing_state` não é usado como ownership do worker do
  envelope;
- claim inbound não reutiliza owner/token/lease de preparation ou dispatch;
- owner sem token e fence nunca autoriza mutação;
- database time é autoridade para lease e expiry;
- reclaim sempre gera token/fence novos e invalida stale worker;
- processamento é at-least-once, não exactly-once;
- efeitos futuros exigem idempotency key persistente e reconciliação;
- caller controla commit/rollback e nenhuma rede ocorre dentro da transação;
- bundle legado parcial falha fechado e não recebe ownership inferido;
- **schema gap bloqueador: sim**;
- próxima sprint é Inbound A4 — processing claim schema foundation;
- produção permanece não autorizada.

Riscos pendentes:

- `0019` não persiste owner, token, lease, fence, last attempt, max attempts ou
  processing version no evento;
- fairness e starvation precisam ser provadas com PostgreSQL real;
- efeito externo unknown nunca poderá ser repetido cegamente;
- ordering causal depende de provider sequence e projeção futura de conversa;
- policies de backoff/max attempts precisam ser versionadas na implementação;
- endpoint authenticity/account resolution ainda não existe;
- Conversation, Inbox, read cursor, notifications e SLA permanecem ausentes;
- Domain 14L continua independente e não foi iniciada.

## Inbound A2 — decisões e riscos dos services de persistência

Decisões:

- services recebem somente DTOs já validados e nunca payload bruto;
- identidade externa confiável continua sendo a única chave de deduplicação;
- precheck melhora o caminho comum, mas a unique constraint é a autoridade sob
  concorrência;
- `ON CONFLICT DO NOTHING` seguido de reconciliação distingue reentrega de
  conflito sem rollback global;
- o primeiro `received_at` é preservado e uma reentrega posterior não o altera;
- associação de mensagem exige o evento no mesmo escopo composto;
- erros públicos contêm apenas reason code e não encadeiam parâmetros SQL;
- `no_autoflush` evita persistir estado pendente não relacionado do caller;
- savepoint SQLite exige transação externa materializada para rollback correto;
- caller continua sendo o único responsável por commit/rollback;
- recebida/persistida não significa lida ou atendida;
- produção permanece não autorizada.

Riscos pendentes:

- authenticity e account resolution ainda não alimentam esses DTOs;
- claim, lease, retry, ordering e dead-letter de processamento pertencem às
  próximas sprints inbound;
- referências de payload/conteúdo ainda dependem de política de storage e
  retenção LGPD;
- endpoint futuro precisa confirmar o provider somente após commit durável;
- `Conversation`, read cursor, Inbox, notificações e atendimento permanecem
  ausentes;
- Domain 14L continua independente e não foi iniciada.

## Inbound A1 — decisões e riscos da fundação persistente

Decisões:

- `InboundEvent` é o envelope durável e `InboundMessage` é a materialização de
  domínio; nenhum dos dois substitui o outro;
- deduplicação usa IDs externos confiáveis, nunca texto ou hash frágil;
- mensagem repete workspace/environment/provider/account e usa FK composta para
  impedir referência cruzada;
- `Conversation` não foi antecipada sem seu agregado e contrato próprios;
- `MessageLog` permanece legado e não recebeu backfill;
- payload e conteúdo brutos ficam fora das novas tabelas; somente referências e
  fingerprints minimizados são permitidos;
- recebimento não cria estado de leitura ou atendimento;
- falhas de constraint permanecem fail-closed;
- Domain 14L não depende desta migration e segue independente;
- produção permanece não autorizada.

Riscos pendentes:

- contrato oficial de authenticity, ack, retry e ordering do provider;
- proteção, normalização e futura modelagem multicanal da identidade do sender;
- política de retenção/LGPD para referências de payload e conteúdo;
- services A2 ainda precisam garantir queries tenant-scoped e `no_autoflush`;
- claim, lease, retry e concorrência de processamento pertencem à A3;
- `Conversation`, read cursor e atendimento só entram na Fase B.

## Domain 14K.1 — decisões e riscos da expansão inbound/AI

Decisões:

- `MessageLog` não será usado como source of truth da futura plataforma inbound;
- evento recebido, mensagem, conversa e processamento são contratos separados;
- processamento interno é at-least-once com efeitos idempotentes;
- falha de IA não pode perder nem marcar como atendida mensagem persistida;
- estados da Inbox são dimensões ortogonais, não um enum monolítico;
- notificação interna é domínio separado de `NotificationRecipient` de eventos;
- SLA humano não é cumprido por saudação automática;
- configuração ausente, inválida, expirada ou inconsistente resulta em humano;
- roteamento e handoff são determinísticos e usam version/generation fences;
- AI Orchestrator produz propostas; Workflow Engine autoriza efeitos;
- texto/comprovante do cliente não confirma liquidação financeira;
- toda resposta futura passa pelo pipeline outbound existente;
- gaps inbound não bloqueiam a retomada da Domain 14L.

Riscos pendentes:

- contrato oficial inbound do provider, ack, retry e ordering ainda exige
  validação antes de endpoint real;
- `Contact.phone` pode ser insuficiente para identidades multicanal;
- retenção, legal hold e exclusão LGPD variam por segmento e base legal;
- volume, particionamento, busca e storage protegido de mídia estão abertos;
- SLA exige calendário, feriados e pausas versionados;
- RBAC atual não cobre departamentos nem segregação financeira/fiscal;
- AI confidence, avaliação e fallback precisam de gates próprios;
- workflow com outcome externo unknown exigirá reconciliação e nunca retry cego;
- automação financeira/fiscal depende de revisão jurídica, segurança e fontes
  autoritativas;
- duas trilhas paralelas exigem commits/migrations isolados para evitar
  acoplamento entre inbound e dispatch;
- reparo do encoding de `docs/PROJECT_MAP.md` continua separado.

## Domain 14K — decisões e riscos da invocation boundary

Decisões:

- `in_flight` é reserva local persistente e não prova chamada ao provider;
- a mesma claim e attempt atravessam a operação;
- CAS repete ownership, lease, outcome e freshness da decisão;
- caller é o único responsável por commit/rollback;
- rede futura só pode começar após commit confirmado;
- zero rows, stale fence e estados incompatíveis falham fechado.

Riscos restantes:

- crash após commit `in_flight` e antes do socket permanece ambíguo e exige
  reconciliação futura, nunca retry cego;
- lease pode expirar durante a futura chamada, sem invalidar outcome exato;
- `provider_invoked_at` possui nome legado mais forte que sua semântica pré-rede;
- concorrência PostgreSQL ampliada ainda pertence à Domain 14L;
- outcome recorder, adapter, HTTP e produção permanecem ausentes;
- reparo do encoding de `docs/PROJECT_MAP.md` continua separado.

## Domain 14J — decisões e riscos de concorrência do claim

Decisões:

- PostgreSQL database time é a autoridade para expiração;
- somente `active/not_started` expirada pode ser reclamada;
- a attempt antiga é encerrada por CAS e a nova nasce na mesma transação;
- rollback preserva o ownership anterior;
- lock tenant-scoped da outbox e índice de unresolved impedem ownership duplo;
- stale token, zero rows e estados incompatíveis falham fechado;
- nenhuma operação altera provider outcome para `in_flight`.

Riscos restantes:

- a transição fenced `not_started -> in_flight` ainda não existe;
- claim expirando entre revalidation e reserva futura exige fence final;
- starvation sob volume extremo ainda requer observabilidade operacional;
- `lost/in_flight/unknown` exigem reconciliation futura e nunca retry cego;
- provider, HTTP, dispatcher e produção permanecem ausentes;
- reparo do encoding de `docs/PROJECT_MAP.md` continua separado.

## Domain 14I — decisões e riscos do claim operacional

Decisões:

- aquisição bloqueia a outbox por workspace/environment e usa `SKIP LOCKED` em
  PostgreSQL;
- a mesma attempt e token seguem pela revalidation; não existe segundo claim;
- validate não escreve; renew/release usam CAS e database time;
- caller controla root transaction, commit e rollback;
- attempt unresolved nunca é reciclada; somente `active/not_started` expirada é
  encerrada e substituída antes de qualquer invocação;
- `not_started -> in_flight` permanece fora do service.

Riscos restantes:

- matriz PostgreSQL ainda precisa ampliar races de acquire/renew/release;
- a troca de ownership após lease `not_started` expirada existe; recovery de
  `lost/in_flight/unknown` ainda não;
- `lost/in_flight/unknown` exige reconciliação futura;
- invocation boundary e outcome recorder ainda não existem;
- provider, HTTP, dispatcher e produção continuam ausentes;
- colisão global de UUID é pré-checada, mas constraints seguem como defesa final;
- reparo de encoding de `docs/PROJECT_MAP.md` continua separado.

## Domain 14H — decisões e riscos do boundary operacional

Decisões:

- operational claim é adquirido antes da revalidation e não é recriado após
  `passed`;
- `not_started -> in_flight` é CAS fenced e commitado antes de rede;
- `in_flight` significa invocação possivelmente iniciada, não aceitação;
- adapter não acessa banco nem decide retry;
- outcome recorder aceita response da attempt exata mesmo após lease expirar;
- `unknown` ou crash `in_flight` permanece unresolved e bloqueia resend;
- transições históricas monotônicas ficam em CAS de service; constraints 0018
  cobrem bundles e combinações de linha;
- schema gap bloqueador: não.

Riscos restantes:

- claim service, invocation boundary e outcome recorder ainda não existem;
- crash após commit `in_flight` e antes do socket pode exigir reconciliação mesmo
  quando nenhuma mensagem saiu;
- provider sem idempotency real impede garantia exactly-once;
- unknown sem provider message id pode não correlacionar callback automaticamente;
- callback/reconciliation audit detalhado pode exigir schema futuro, mas não
  bloqueia a próxima foundation;
- TTL, lease, network timeout e minimum margin exigem calibração;
- provider adapter, HTTP, callback real, dispatcher e produção seguem ausentes;
- `docs/PROJECT_MAP.md` tem encoding legado inválido e deve ser reparado em
  sprint separada.

## Domain 14G — decisões e riscos da integração send-time

Decisões:

- loaders, evaluator e recorder são compostos sem copiar regras de domínio;
- carga e decisão compartilham contexto, `evaluated_at` e attempt identity;
- a continuação exige uma segunda validação fenced, separada da persistência;
- o gate final usa database time e row lock PostgreSQL, sem autoflush ou write;
- `passed` expirado, stale owner/token, lease expirada, outbox terminal e
  provider outcome diferente de `not_started` falham fechado;
- rollback permanece integral e controlado pelo caller;
- nenhum provider, HTTP ou side effect externo ocorre no pipeline 14G.

Riscos restantes:

- ainda não existe aquisição/renovação/release operacional do dispatch claim;
- `continuation_eligible` ainda não possui transição atômica para `in_flight`;
- não se pode manter row lock/transação aberta durante futuro HTTP;
- crash após provider receber e antes do outcome persistir continua exigindo
  política explícita de `unknown` e reconciliação;
- TTLs e lock timeouts exigem calibração antes de staging operacional;
- provider adapter, callback, dispatcher e produção continuam ausentes.

## Domain 14F — decisões e riscos da revalidation fenced

Decisões:

- avaliação pura e persistência fenced são responsabilidades separadas;
- decisão é inseparável da workspace, outbox e `OutboundDispatchAttempt` que a
  originaram;
- owner, token, attempt identity, lease, provider outcome e ausência de decisão
  são revalidados no write final;
- zero rows nunca é sucesso e decisão anterior nunca é sobrescrita;
- `passed` usa freshness mínima e não permanece válido além da lease;
- caller controla a transação e nenhuma rede ocorre sob row lock;
- auditoria guarda somente decision, reason codes, timestamps e retryable.

Riscos restantes:

- as source ports operacionais ainda precisam de composição autoritativa;
- a integração loaders -> service precisa de safety dedicado na Domain 14G;
- ainda não existe aquisição/renovação/release operacional do dispatch claim;
- existe TOCTOU residual entre o futuro commit da decisão e provider HTTP;
- outcome `unknown` continua exigindo reconciliação, sem retry automático;
- TTL de 5 s e lease exigem calibração antes de qualquer produção;
- dispatcher, adapter, HTTP, callbacks e produção continuam ausentes.

## Domain 14E — decisões e riscos dos loaders send-time

Decisões:

- evidências atuais chegam por source ports injetadas; loaders não inventam
  policy, opt-out, consent, readiness, kill switch ou rate state;
- toda source recebe binding completo de workspace/outbox/attempt e
  `evaluated_at` UTC explícito;
- loaders operam sob `Session.no_autoflush` e detectam mutação da unit of work;
- `blocked > indeterminate > passed`; stale, missing e unavailable nunca passam;
- bundle expira no menor `valid_until` e não pode autorizar retry futuro;
- PII, dispatch token e provider references são excluídos de `repr` e reasons;
- provider network e credential resolution permanecem fora dos loaders.

Riscos restantes:

- source implementations operacionais ainda precisam ser conectadas a stores
  autoritativos sem criar provider client disfarçado;
- a futura revalidation precisa verificar ownership/lease e persistir decisão
  por compare-and-set fenced;
- parâmetros de TTL exigem calibração operacional antes de produção;
- não existe dispatcher, adapter, HTTP, callback/reconciliation ou envio;
- outcome `unknown` continua bloqueando retry automático até reconciliação.

## Domain 14D — decisões e riscos do schema de dispatch

Decisões:

- claim de dispatch é persistido em `OutboundDispatchAttempt`, não reutiliza o
  claim de preparation e não sobrescreve histórico na outbox;
- attempt e provider request identity são únicas e fornecidas pelo chamador;
- claim `active` ou `lost` é não resolvido e impede segundo claim da outbox;
- `lost` só representa provider `in_flight` ou `unknown`;
- claim `released` nunca aceita outcome `in_flight` ou `unknown`;
- invocação do provider exige decisão `passed` ainda fresca no schema;
- reasons persistidos são códigos sanitizados; não há destination, conteúdo,
  credential, header, URL ou provider payload na nova tabela;
- rows legadas não recebem backfill; ausência de attempt falha fechado no futuro
  dispatcher;
- `outbound_messages.attempt_count` permanece contador legado e não é
  reinterpretado automaticamente.

Riscos restantes:

- imutabilidade após insert e compare-and-set fenced dependem do futuro service;
- reconciliação de `unknown` e callback binding ainda não estão implementados;
- TTL, lease e decision budget ainda exigem calibração operacional;
- o fluxo legado de scheduler/outbox permanece funcional e não usa a fundação;
- loaders send-time, revalidation service, dispatcher, provider/HTTP e produção
  continuam ausentes e não autorizados.

## Domain 14C — decisões e riscos send-time

Decisões:

- outbox congelada não autoriza envio;
- compliance, destination e provider capability são revalidados por tentativa;
- `blocked > indeterminate > passed`; stale/missing/unavailable nunca passa;
- resultado expira no menor `valid_until` e não pode ser reutilizado no retry;
- claim da outbox precisa owner/token/lease/attempt e finalização fenced;
- nenhuma transação de banco permanece aberta durante provider HTTP;
- resposta externa ambígua não é tratada como falha segura para resend;
- raw evidence, PII e credentials não serão persistidos como autorização.

Riscos e gaps:

- `status="sending"` + `updated_at` permite recovery sem ownership explícito;
- schema 0017 não possui dispatch token/lease/attempt fence;
- `attempt_count` atual não distingue revalidation de provider send;
- `provider_message_id` não está ligado a uma attempt identity futura;
- existe TOCTOU residual inevitável entre commit do fence e HTTP;
- valores finais de TTL/lease/decision budget dependem de benchmark;
- produção, dispatcher, provider adapter e HTTP continuam não autorizados.

## Domain 14B — decisões e riscos dos preparation loaders

Decisões:

- loader não consulta provider e não conhece credentials;
- source autoritativa é uma port explícita, recebe Session/scope/timestamp e é
  executada sob `no_autoflush`;
- o loader não contém fallback `ready` nem policy sintética;
- source record só vira guard evidence após scope, binding e shape seguros;
- evidence completa blocked/unknown pode seguir ao guard; ausência de DTO
  seguro faz o resolver retornar `None`;
- alteração da unit of work pela source é detectada e falha fechado;
- nenhum estado de preparation autoriza o envio futuro.

Riscos restantes:

- implementações concretas das source ports e stores operacionais ainda
  dependem de decisão de configuração/infraestrutura;
- source que viola o contrato pode sujar a Session antes de ser detectada; a
  orquestração deve manter rollback fail-closed, como já ocorre na Transaction B;
- a corrida temporal do teste PostgreSQL legado foi corrigida separadamente em
  `7a078e9`: o teste controla os fences inicial/final sem sleep e preserva o
  contrato fail-closed (`lease_expired` no inicio; `ownership_lost` no final);
- send-time revalidation, collector, dispatcher, provider adapter e produção
  permanecem ausentes e não autorizados.

## Domain 14A — decisões e riscos dos evidence loaders

Decisões:

- loader carrega evidência autoritativa; service não inventa policy/readiness;
- dados relativamente estáveis podem ser usados na preparação;
- compliance e estado operacional volátil exigem revalidação send-time;
- preparation usa banco/configuração/materialização fresca, sem provider/HTTP;
- eventual coleta de provider ocorre por componente explícito fora da
  Transaction B e sem credentials nos DTOs;
- cache exige tenant/environment scope, versão, timestamps e invalidação;
- ausência, stale, conflito e indisponibilidade são `indeterminate`;
- negação explícita fresca é `blocked`; ambos falham fechado;
- schema gap bloqueador: não.

Riscos restantes:

- source ports e loaders concretos ainda não existem;
- stores operacionais de account/route/template, switch, feature e rate ainda
  precisam de escolha operacional antes de produção;
- TTLs v1 precisam de calibração por métricas sem ampliação silenciosa;
- auditoria persistente sanitizada de evidence lineage pode exigir schema futuro;
- send-time orchestration, collector, dispatcher, adapter, HTTP e produção
  continuam ausentes e não autorizados.

## Domain 13Z — decisões e riscos da integração dos guards

Decisões:

- guards executam antes de qualquer rendering ou expansão de PII;
- evidence resolver é obrigatório e não possui fallback sintético de produção;
- o mesmo `evaluated_at` UTC do banco vincula context, evidence e resultados;
- `blocked` é definitivo para a tentativa de preparation; `indeterminate` é
  rollback retryable;
- resultados de preparation não são autorização send-time.

Riscos restantes:

- ainda não existe loader/cache autoritativo de evidence;
- freshness send-time e compliance revalidation ainda não são orquestradas;
- dispatcher, provider adapter, HTTP, fencing/heartbeat e produção continuam
  ausentes e não autorizados.

## Domain 13Y — decisões e riscos da ProviderCapabilityGuard foundation

Decisões:

- guard puro, sem Session, banco, cache, clock interno, rede ou estado mutável;
- evidence é injetada e vinculada ao mesmo workspace/environment/binding;
- catálogo v1 aceita somente Meta/WhatsApp/template em development e staging;
- capability, account, route, template, switches, feature e rate são tri-state;
- freshness varia por grupo e phase, sem grace period;
- rate limited bloqueia com retryable; o guard não escolhe delay nem altera attempts;
- references opacas não aparecem em resultado, reason, erro ou `repr`;
- não existe teste PostgreSQL específico para lógica pura; a suíte completa é gate.

Riscos restantes:

- loaders tenant-scoped das evidências ainda não existem;
- os dois guards continuam fora do pipeline de preparation;
- integração deve preservar rollback e `evaluated_at` único na Domain 13Z;
- send-time compliance, dispatcher, provider adapter e HTTP permanecem ausentes;
- produção continua não autorizada.

## Domain 13X — decisões e riscos da DestinationGuard foundation

Decisões:

- guard puro, sem Session, banco, clock interno, rede ou estado mutável;
- policy evidence é injetada e vinculada ao mesmo workspace/destination/channel/environment;
- production permanece bloqueada;
- evidence ausente, inválida, future, stale ou unavailable é indeterminate;
- negação explícita e mismatch conhecido são blocked;
- destination nunca aparece no resultado, reason, erro ou `repr`;
- não existe teste PostgreSQL específico para lógica pura; a suíte completa é gate.

Riscos restantes:

- resolver/loader tenant-scoped de policy evidence ainda não existe;
- DestinationGuard ainda não participa do pipeline de preparation;
- ProviderCapabilityGuard ainda não existe;
- send-time compliance, dispatcher, provider adapter e HTTP permanecem ausentes;
- produção continua não autorizada.

## Domain 13W — decisões e riscos dos guards

Decisões:

- preparation-time prova estrutura; send-time prova permissão/operação atual;
- `passed` da preparação nunca autoriza envio;
- destination vem do recipient na preparação e a outbox preserva a intenção
  imutável; no envio ambas devem continuar iguais;
- mismatch nunca redireciona ou repara silenciosamente;
- readiness, capability, kill switch, flags e rate state são evidências
  versionadas com freshness, não estado eterno persistido na outbox;
- decisões comuns seguem `blocked > indeterminate > passed`;
- PII e referências opacas ficam fora de telemetria e resultados;
- schema gap bloqueador: não.

Riscos restantes:

- os dois guards ainda não estão implementados nem integrados;
- loaders/resolvers de evidência operacional tenant-scoped ainda não existem;
- auditoria persistente sanitizada de decisões pode ser necessária antes de produção;
- send-time compliance, dispatcher, provider adapter, HTTP e produção continuam ausentes;
- políticas de freshness deverão ser calibradas sem ampliação silenciosa.

## Estado da auditoria

- o fluxo principal de texto estÃ¡ funcional em modo mock;
- a base tem testes automatizados para parser, service e smoke flow da API;
- nÃ£o foram encontrados bugs crÃ­ticos bloqueando o fluxo mock jÃ¡ coberto pelos testes;
- hÃ¡ riscos tÃ©cnicos e de produto que precisam ser tratados antes de produÃ§Ã£o.

## Riscos tÃ©cnicos

- **Bootstrap de banco duplicado:** a aplicaÃ§Ã£o usa `create_all()` no startup e tambÃ©m mantÃ©m Alembic, o que pode causar drift de schema ao longo do tempo.
- **Scheduler em processo:** o APScheduler roda dentro da prÃ³pria API; em mÃºltiplas instÃ¢ncias isso pode duplicar envios.
- **Retry outbound ainda sem worker dedicado:** a idempotÃªncia inbound ficou protegida em aplicaÃ§Ã£o e banco, e o outbound agora tem retry controlado no scheduler, mas ainda sem lock distribuÃ­do, fila externa ou reconciliaÃ§Ã£o completa.
- **TransaÃ§Ã£o ainda parcial entre banco e envio externo:** inbound e lembrete agora ficam consistentes entre si, mas o envio outbound continua necessariamente fora da transaÃ§Ã£o do banco.
- **Cobertura de teste concentrada no caminho feliz:** o projeto estÃ¡ bem coberto para o fluxo mock principal, mas ainda pouco coberto para erros reais de rede e payloads inesperados.
- **Versionamento recente:** o repositorio Git local e o GitHub privado ja estao conectados, mas ainda exigem disciplina para nao versionar segredos antes do staging.
- **Artefatos locais no workspace:** `.venv/`, `.pytest_cache/` e `app.db` existem na raiz e podem confundir onboarding ou automaÃ§Ã£o.

## Riscos de produto

- **Fluxo multi-turno ainda heuristico:** respostas muito livres ainda podem cair em ambiguidade.
- **Contexto conversacional ainda simples:** o MVP segue limitado a um pendente ativo por usuario.
- **Listagem e cancelamento dependem de historico recente:** a experiencia ainda pode falhar em casos muito ambiguos.
- **Parser ainda limitado:** frases mais naturais ou menos estruturadas podem falhar.

## Riscos com WhatsApp

- **Assinatura ainda depende de disciplina operacional:** a validacao existe, mas precisa ficar obrigatoria fora do local.
- **Modo mock pode mascarar problemas reais:** o desenvolvimento local nÃ£o exercita erros de autenticaÃ§Ã£o, rate limit ou payload real da Cloud API.
- **Retry ainda simples:** falhas temporÃ¡rias agora entram em retry controlado, mas ainda sem classificaÃ§Ã£o de erro permanente, jitter ou worker dedicado.
- **Sem reconciliaÃ§Ã£o completa de status:** o MVP jÃ¡ ignora duplicatas inbound, mas ainda nÃ£o reconcilia entrega, erro, retry e status detalhados da Meta.

## Riscos de privacidade / LGPD

- **Dados pessoais persistidos:** nÃºmero de telefone, nome e texto original da mensagem ficam salvos.
- **Raw payload armazenado:** `message_logs.raw_payload` pode guardar mais dados do que o estritamente necessÃ¡rio.
- **Sem consentimento explÃ­cito implementado:** ainda nÃ£o existe fluxo de aceite do usuÃ¡rio.
- **Sem exclusÃ£o de dados:** o projeto ainda nÃ£o tem rotina de apagar lembretes, logs e dados pessoais sob solicitaÃ§Ã£o.
- **Sem polÃ­tica de retenÃ§Ã£o:** nÃ£o hÃ¡ prazo definido para manter logs e lembretes antigos.

## DecisÃµes tÃ©cnicas jÃ¡ tomadas

- usar **Python + FastAPI** como base da API;
- usar **SQLAlchemy** para persistÃªncia;
- usar **SQLite** por padrÃ£o no desenvolvimento local;
- preparar **PostgreSQL** para produÃ§Ã£o;
- usar **APScheduler** para o MVP;
- normalizar `datetime` em **UTC** no armazenamento;
- usar **America/Sao_Paulo** como timezone padrÃ£o de negÃ³cio;
- separar responsabilidades em **api / services / repositories / models / schemas / utils**;
- concentrar integraÃ§Ã£o com WhatsApp em um serviÃ§o dedicado;
- permitir **modo mock** de envio sem token real.
- considerar **Alembic como fonte oficial do schema**;
- manter `create_all()` apenas como conveniÃªncia controlada por `DB_AUTO_CREATE_TABLES`.
- aplicar idempotÃªncia inbound em **duas camadas**: checagem prÃ©via em aplicaÃ§Ã£o e Ã­ndice Ãºnico no banco por `direction + whatsapp_message_id`.
- registrar contexto operacional mÃ­nimo no outbound com `source`, `kind`, `event`, `error`, `reminder_id` e `whatsapp_message_id` em logs e `message_logs.raw_payload`.

## DecisÃµes ainda pendentes

- como guardar contexto conversacional entre mensagens?
- a identificaÃ§Ã£o do lembrete serÃ¡ por id, Ã­ndice, texto ou combinaÃ§Ã£o?
- o scheduler seguirÃ¡ em processo ou migrarÃ¡ para worker separado?
- como serÃ¡ feita a retenÃ§Ã£o e exclusÃ£o de dados para LGPD?
- o projeto continuarÃ¡ com ids inteiros ou migrarÃ¡ para UUID futuramente?

## Pontos que precisam de validaÃ§Ã£o antes de produÃ§Ã£o

- payload real do webhook da Meta em ambiente de teste;
- envio real via Cloud API com `WHATSAPP_ACCESS_TOKEN` e `WHATSAPP_PHONE_NUMBER_ID`;
- assinatura e autenticaÃ§Ã£o do webhook;
- comportamento com duplicatas inbound jÃ¡ estÃ¡ coberto; ainda falta validar status, retries e reentregas outbound;
- estratÃ©gia de outbox/retry automÃ¡tico para outbound;
- comportamento com mÃºltiplas instÃ¢ncias da API;
- migraÃ§Ã£o e operaÃ§Ã£o em PostgreSQL;
- polÃ­tica de logs sensÃ­veis;
- consentimento, retenÃ§Ã£o e exclusÃ£o de dados;
- observabilidade mÃ­nima: logs, alertas e rastreio de falhas.

## Atualização Sprint 2.2 — Decisões e riscos

- o MVP agora exige confirmação antes de salvar lembrete claro;
- cada usuário pode ter apenas um `pending_reminder` ativo por vez;
- um novo lembrete claro substitui o pendente anterior;
- confirmação continua limitada a respostas simples; ainda não há edição nem múltiplos turnos completos.


## Atualizacao Sprint 2.3 - Decisoes e riscos

- o MVP agora usa `PendingReminder` tambem para lembretes incompletos;
- os estados conversacionais ficam limitados a quatro valores simples em `state`;
- continua existindo no maximo um pendente ativo por usuario;
- a deduplicacao continua ancorada em `whatsapp_message_id` inbound;
- risco restante: respostas livres muito ambiguas ainda podem ser tratadas como novo lembrete em vez de complemento.


## Atualizacao Sprint 2.3.1 - Decisoes e riscos

- decisao adotada: pendente incompleto tem prioridade sobre interpretacao de novo lembrete;
- excecao adotada: so ha substituicao automatica quando a mensagem comeca com intencao forte, como `me lembre` ou `me avise`;
- risco restante: respostas muito curtas ainda dependem de heuristica de data/hora e podem exigir repeticao do usuario.


## Atualizacao Sprint 2.3.2 - Decisoes e riscos

- `awaiting_confirmation` agora trata respostas ambiguas como nao-decisao;
- o sistema mantem o pendente ativo ate receber confirmacao ou cancelamento claro;
- edicao de pendente continua fora de escopo e recebe fallback;
- risco restante: usuarios podem esperar edicao inline quando respondem `nao, as 10h`.


## Atualizacao Sprint 2.5 - Decisoes e riscos

- a ultima listagem recente fica ancorada em `MessageLog.raw_payload` com `listed_reminder_ids`;
- a sessao de cancelamento expira em 30 minutos;
- cancelamento segue protegido por usuario, status atual do reminder e idempotencia do webhook;
- risco restante: o usuario ainda depende de listar antes de cancelar.

## Atualizacao Voice 0 - Decisao e riscos de ligacao

- decisao atual: ligacao e um diferencial estrategico, mas ainda nao esta implementada;
- o canal oficial do MVP permanece WhatsApp por mensagem;
- implementacao de voz so entra depois de consolidar o fluxo atual e validar WhatsApp real.

### Riscos tecnicos e de privacidade

- custo operacional por ligacao pode inviabilizar o canal em larga escala;
- chamadas outbound exigem cuidado maior com consentimento e LGPD;
- fallback entre voz e mensagem aumenta a complexidade operacional;
- callbacks de status de chamadas podem variar bastante entre provedores;
- regras de disponibilidade e permissao podem mudar por pais ou por provedor;
- ligacao excessiva pode gerar incomodo e risco de abuso percebido;
- idosos podem se beneficiar do canal, mas tambem exigem politicas claras de frequencia e opt-out.

## Atualizacao Sprint 2.6 - Decisoes e riscos

- decisao adotada: cancelamento natural so ocorre com exatamente 1 match futuro `scheduled` do proprio usuario;
- casos ambiguos continuam sem cancelamento automatico;
- a busca atual e simples, baseada em substring normalizada de `title` e `description`.

### Riscos restantes

- termos muito genericos como `consulta` podem produzir ambiguidade frequente;
- a busca ainda nao considera sinonimos nem fuzzy matching;
- frases mais livres de cancelamento ainda dependem de backlog futuro.

## Atualizacao Sprint 2.7 - Decisoes e riscos

- a sessao de desambiguacao fica registrada em outbound log com `candidate_reminder_ids` no `raw_payload`;
- a ordem mostrada ao usuario passa a ser a mesma ordem usada para mapear numero para `reminder_id`;
- o sistema continua sem expor IDs internos.

### Riscos restantes

- frases muito vagas ainda podem gerar lista com varios candidatos;
- a sessao depende do historico recente de outbound logs;
- a escolha numerica fora de contexto continua exigindo orientacao adicional ao usuario.

## Atualizacao WhatsApp Real 0 - Decisoes e riscos

- decisao atual: o MVP continua oficialmente em modo mock ate validacao controlada da Cloud API;
- nenhuma credencial real deve ser versionada;
- qualquer teste real deve usar numero de teste e URL publica controlada.

### Riscos adicionais

- credenciais expostas em `.env` local ou logs;
- webhook publico mal configurado ou exposto sem endurecimento;
- regras da Meta para janela de atendimento e templates;
- custo operacional e rate limit;
- envio indevido para usuarios reais;
- LGPD e consentimento antes de trafego real.

## Atualizacao WhatsApp Real 1 - Decisoes e riscos

- decisao atual: assinatura pode ficar desativada no local, mas deve ser exigida em staging ou ambiente real;
- a validacao usa o corpo bruto da requisicao para evitar divergencia entre payload recebido e payload parseado;
- nenhum secret ou assinatura completa deve aparecer em logs.

### Riscos adicionais

- endpoint publico sem assinatura em ambiente real;
- `WHATSAPP_APP_SECRET` e tokens fora de secret manager;
- proxies ou middlewares alterando o corpo bruto e quebrando a assinatura.

## Atualizacao WhatsApp Real 2 - Decisoes e riscos

- decisao adotada: envio real agora exige `WHATSAPP_MOCK_MODE=false` e `WHATSAPP_REAL_SEND_ENABLED=true` ao mesmo tempo;
- a versao da API continua configuravel por `WHATSAPP_API_VERSION`, sem hardcode adicional no fluxo;
- erros HTTP, timeout e falhas de transporte agora recebem mensagens controladas sem expor token.

### Riscos adicionais

- envio acidental se a trava for habilitada fora de ambiente controlado;
- token exposto em `.env` local fora de secret manager;
- versao da API desatualizada na configuracao;
- custo e bloqueios por mensagens fora da janela de atendimento;
- ausencia de retry/backoff real ainda pode causar perda de envio em falhas temporarias.


## Atualizacao WhatsApp Real 3 - Decisoes e riscos

- decisao adotada: a janela de atendimento usa o ultimo `message_logs` inbound do usuario como referencia;
- decisao adotada: texto livre continua sendo o padrao dentro da janela;
- decisao adotada: fora da janela, o sistema usa `WHATSAPP_TEMPLATE_REMINDER_NAME` quando configurado;
- decisao adotada: `WHATSAPP_ALLOW_FREEFORM_OUTSIDE_WINDOW` existe apenas como escape controlado para validacao.

### Riscos adicionais

- o template aprovado na Meta pode nao bater com os `components` enviados pelo MVP;
- usuarios sem historico inbound recente dependem de template para receber lembrete outbound;
- ainda nao existe conciliacao automatica entre erro da Meta e nova tentativa futura;
- a janela baseada em log local exige relogio e persistencia coerentes entre instancias.


## Atualizacao WhatsApp Real Checkpoint 0 - Decisao de parada antes de trafego real

- decisao adotada: o projeto nao deve iniciar trafego real sem checkpoint, ambiente controlado, credenciais seguras e plano de callbacks e status;
- decisao adotada: modo mock continua sendo o padrao operacional ate a fase de teste real controlado;
- decisao adotada: checklist e revisao de risco passam a ser pre-condicao para qualquer envio real.

### Riscos reforcados

- envio acidental por configuracao indevida de WHATSAPP_REAL_SEND_ENABLED;
- segredo exposto em .env, log ou ambiente compartilhado;
- template ausente ou nao aprovado quando a janela estiver fechada;
- callback nao registrado, impedindo conciliacao minima de status;
- ausencia de retry ou outbox em falhas temporarias;
- pendencias de LGPD e consentimento antes de trafego real.


## Atualizacao WhatsApp Real 4 - Status callbacks da Meta

- decisao adotada: status callbacks serao observados primeiro, sem retry automatico;
- decisao adotada: o webhook registra status sem responder ao usuario;
- decisao adotada: callbacks nao criam `Reminder`, `PendingReminder` ou `User` novo por si so.

### Riscos adicionais

- status duplicado pode chegar mais de uma vez;
- status pode chegar fora de ordem;
- callback pode nao ter correlacao perfeita com outbound local;
- o schema atual ainda nao modela estado completo de entrega.

## Atualizacao WhatsApp Real 5A - Outbox/retry foundation

- decisao adotada: a outbox passa a ser usada primeiro para lembretes disparados pelo scheduler;
- decisao adotada: nao implementar retry automatico ate a fundacao estar coberta por testes;
- decisao adotada: respostas imediatas do webhook continuam fora da outbox nesta etapa.
- decisao adotada: a fundacao de outbox deve ser consolidada antes de qualquer worker de retry.

### Riscos adicionais

- envio duplicado se o `idempotency_key` nao for estavel;
- status callback pode chegar fora de ordem em relacao ao estado local da outbox;
- outbox `sent` pode receber callback `failed` posterior;
- scheduler concorrente em multiplas instancias ainda exige coordenacao futura.

## Atualizacao WhatsApp Real 5B - Retry worker e backoff

- decisao adotada: o retry fica exposto em metodo chamavel e testavel, sem Celery, Redis ou fila externa;
- decisao adotada: o scheduler atual chama o processamento de retries elegiveis no mesmo processo;
- decisao adotada: o backoff inicial e deterministico em 1, 5 e 15 minutos;
- decisao adotada: o limite continua sendo `max_attempts`, com padrao `3`;
- decisao adotada: reminder `failed` continua compativel com retry nesta fase;
- decisao adotada: reminder `cancelled` ou `sent` encerra a outbox em `cancelled`;
- decisao adotada: `sent`, `sending` e `cancelled` nunca entram em retry.

### Riscos adicionais

- multiplas instancias ainda podem competir sem lock transacional dedicado;
- se o provider aceitar o envio e a persistencia local falhar depois, ainda existe risco de duplicidade futura;
- mensagens podem ficar presas em `sending` se o processo morrer entre o commit de `sending` e a gravacao do resultado final;
- erros permanentes ainda usam a mesma politica simples de retry, sem classificacao por tipo de falha;
- callback `failed` ainda pode chegar depois de uma outbox local `sent`, exigindo reconciliacao futura.

## Atualizacao WhatsApp Real 5B.1 - Recuperacao de outbox presa em `sending`

- decisao adotada: `sending` antiga passa por recuperacao conservadora antes do retry normal;
- decisao adotada: a deteccao usa `updated_at` e `OUTBOX_SENDING_STALE_AFTER_MINUTES`;
- decisao adotada: a recuperacao nao chama envio nem cria outbox nova;
- decisao adotada: `attempt_count` nao e incrementado na recuperacao, porque a tentativa ja foi contabilizada ao marcar `sending`;
- decisao adotada: o fluxo reaproveita o backoff existente para definir `next_attempt_at`.

### Riscos adicionais

- o provider pode ter recebido a mensagem antes da queda do processo;
- um retry posterior ainda pode duplicar a mensagem em casos de confirmacao perdida;
- sem callback correlacionado, a recuperacao continua sendo heuristica e conservadora.

## Atualizacao WhatsApp Real 5C - Correlacionar status callbacks com outbox

- decisao adotada: callbacks atualizam metadados de entrega da outbox por `provider_message_id`;
- decisao adotada: `delivery_status` fica em `OutboundMessage.raw_payload`;
- decisao adotada: callbacks fora de ordem nao regridem `delivery_status`;
- decisao adotada: callback `failed` nao dispara retry automatico agressivo;
- decisao adotada: outbox `cancelled` preserva o status local e recebe apenas historico/metadados.

### Riscos adicionais

- callback orfao continua possivel quando o `provider_message_id` nao bate com nenhuma outbox local;
- callback pode chegar sem `provider_message_id`, impedindo correlacao;
- callback `failed` pode chegar depois de `sent`, `delivered` ou `read`;
- callbacks duplicados e fora de ordem continuam sendo caracteristica normal da plataforma;
- sem reconciliacao completa com o provider, ainda existe risco de estado local incompleto.

## Atualizacao WhatsApp Real 6A - Preparacao de staging sem deploy

- decisao adotada: staging deve ser preparado antes de qualquer trafego real;
- decisao adotada: assinatura deve ser obrigatoria em URL publica;
- decisao adotada: envio real continua protegido por `WHATSAPP_REAL_SEND_ENABLED`;
- decisao adotada: `.env.example` permanece seguro, com mock ligado e tokens vazios.

### Riscos adicionais

- segredo exposto por configuracao manual incorreta;
- envio acidental se `WHATSAPP_REAL_SEND_ENABLED=true` ficar ligado fora da janela controlada;
- URL publica recebendo payload invalido ou assinatura ausente;
- template nao aprovado no momento do teste;
- falta de rollback claro para modo mock apos tentativa de validacao.

## Atualizacao WhatsApp Real 6B - Pacote de deploy staging

- decisao adotada: staging deve usar banco separado de local e producao;
- decisao adotada: segredos ficam fora do Git e fora de exemplos committed;
- decisao adotada: `WHATSAPP_REAL_SEND_ENABLED=false` continua padrao em staging;
- decisao adotada: deploy real so acontece depois de escolher plataforma explicitamente;
- decisao adotada: Docker e Compose atuais seguem como base local, nao como padrao definitivo de plataforma.

### Riscos adicionais

- migration executada no banco errado;
- token real colocado em ambiente inseguro;
- webhook publico exposto sem assinatura;
- scheduler disparar envio inesperado por configuracao incorreta;
- rollback nao testado no provider final.

## Atualizacao WhatsApp Real 6C - Deploy staging no Render

- decisao adotada: o primeiro staging sera no Render;
- decisao adotada: o runtime recomendado e Python nativo;
- decisao adotada: segredos ficam somente no dashboard/env vars do Render;
- decisao adotada: `WHATSAPP_REAL_SEND_ENABLED=false` permanece padrao;
- decisao adotada: nao criar `render.yaml` nesta fase para evitar blueprint operacional antes da revisao manual.

### Riscos adicionais

- migration executada contra banco errado;
- variavel obrigatoria ausente no dashboard;
- app publico sem `WHATSAPP_REQUIRE_SIGNATURE=true`;
- auto deploy com configuracao insegura;
- scheduler disparar envio se flags forem configuradas incorretamente.

## Atualizacao Domain 0 - Event Engine

- decisao adotada: nao refazer o projeto do zero;
- decisao adotada: preservar o fluxo pessoal atual;
- decisao adotada: implementar a nova arquitetura em paralelo e por compatibilidade;
- decisao adotada: nao apagar nem renomear `Reminder` agora;
- decisao adotada: o nicho inicial recomendado e clinicas, consultorios e pequenos negocios de atendimento agendado;
- decisao adotada: cuidadores e familia entram como expansao posterior.

### Riscos adicionais

- criar muitas tabelas de uma vez e aumentar retrabalho;
- quebrar o fluxo atual de lembrete pessoal;
- misturar logica de clinica no fluxo pessoal antes de existir workspace/contact;
- falhar em LGPD e consentimento em contexto de pacientes;
- implementar multi-tenant com isolamento fraco;
- migrar dados existentes antes de validar o modelo futuro;
- duplicar outbox/job sem idempotencia equivalente.

## Atualizacao Handoff 0 - Continuidade entre contas Codex

- decisao adotada: documentacao de handoff passa a ser parte oficial do projeto;
- decisao adotada: toda transicao de conta ou sessao Codex deve comecar por `docs/AI_HANDOFF.md`;
- decisao adotada: nenhuma conta nova Codex deve comecar implementando sem validar estado local;
- decisao adotada: `docs/CODEX_PLAYBOOK.md` define o procedimento operacional padrao para novas sprints.

### Riscos adicionais

- nova sessao Codex ignorar contexto existente;
- documentacao de handoff ficar desatualizada;
- multiplas contas alterarem o mesmo repositorio sem `git pull`;
- conflito entre branches;
- implementacao grande sem checkpoint;
- commit ou push sem validar segredos.

## Atualizacao Strategy 1 - AI Automation Differentiator

- decisao adotada: IA sera camada de interpretacao e planejamento, nao camada direta de envio;
- decisao adotada: o motor de automacao executa, registra, controla consentimento e escolhe o provider;
- decisao adotada: acoes criticas devem exigir confirmacao humana antes de ativar ou enviar;
- decisao adotada: CRM inteligente sera incremental e orientado por `Workspace`, `Contact`, `Event` e memoria de contato;
- decisao adotada: foco inicial continua em clinicas, consultorios e pequenos negocios de atendimento agendado;
- decisao adotada: o uso pessoal atual continua preservado como compatibilidade.

### Riscos adicionais

- produto ficar amplo demais antes do core estar estavel;
- IA criar automacoes erradas ou ambiguas;
- envio indevido via WhatsApp se uma automacao for ativada sem revisao;
- campanhas sem consentimento;
- tratamento inadequado de dados sensiveis de pacientes;
- custo alto de IA em operacao recorrente;
- complexidade de CRM antes de workspace/contact/event estarem consolidados;
- expectativa do usuario de que a IA faca tudo automaticamente, mesmo quando revisao humana e necessaria.

## Atualizacao Domain 1A - Workspace e Contact foundation

- decisao adotada: `Workspace`, `WorkspaceMember` e `Contact` entram como fundacao paralela ao fluxo atual;
- decisao adotada: `Reminder`, `PendingReminder`, webhook, scheduler e outbox nao foram alterados;
- decisao adotada: `Contact` ainda nao participa do fluxo de lembretes pessoais;
- decisao adotada: `WorkspaceMember` usa roles simples, sem RBAC completo;
- decisao adotada: Domain 1B deve tratar backfill idempotente para usuarios existentes.

### Riscos adicionais

- tabelas novas ainda nao tem dados para usuarios existentes ate o backfill;
- modelagem de `Contact` pode precisar evoluir para LGPD, consentimento e multi-canal;
- roles simples nao resolvem permissao real de clinica;
- risco de acoplar fluxo pessoal ao novo dominio cedo demais;
- futuras migracoes devem preservar compatibilidade com `Reminder` ate o Event Engine estar validado.

## Atualizacao Domain 1B - Backfill pessoal

- decisao adotada: backfill pessoal fica em service interno, sem comando externo dedicado nesta etapa;
- decisao adotada: nenhuma migration nova foi criada, pois `0006_workspace_contact_foundation` ja contem as tabelas necessarias;
- decisao adotada: cada usuario passa a poder ter base pessoal formada por `Workspace`, `WorkspaceMember` e `Contact self`;
- decisao adotada: `Reminder` continua sem `workspace_id` obrigatorio e sem dependencia do novo dominio;
- decisao adotada: webhook, parser, scheduler, outbox e WhatsApp real nao foram alterados.

### Riscos adicionais

- o backfill ainda precisa ser exposto por comando operacional em sprint futura, se for usado fora de testes;
- identificacao de workspace pessoal reaproveita membership, contact self ou nome padronizado, o que e suficiente agora mas pode ser formalizado em service dedicado;
- usuarios com dados historicos inconsistentes podem exigir reconciliacao manual futura;
- Domain 1C deve evitar duplicar regras de criacao ja usadas pelo backfill.

## Atualizacao Domain 2A - Compatibility Layer entre Reminder e futuro Event

- decisao adotada: `Reminder` pode ser lido como `LegacyEventView` sem criar tabela `Event`;
- decisao adotada: a identidade de origem usa `source_type="reminder"` e `source_id`;
- decisao adotada: `workspace_id` e `contact_id` permanecem `None` para lembretes legados nesta camada;
- decisao adotada: a camada e read-only e nao altera webhook, parser, scheduler, outbox ou WhatsApp real;
- decisao adotada: nenhuma migration nova foi criada.

### Riscos adicionais

- o futuro `Event` ainda precisa de desenho formal antes de qualquer migration;
- campos de `LegacyEventView` podem precisar de ajuste quando `Event` real existir;
- a camada nao resolve multi-tenant completo nem destinatarios multiplos;
- qualquer acoplamento prematuro do fluxo principal ao adapter pode criar retrabalho.

## Atualizacao Domain 2B - Event model design document

- decisao adotada: o design formal de `Event` fica documentado antes de qualquer migration;
- decisao adotada: `Event` deve nascer em paralelo ao fluxo legado;
- decisao adotada: `workspace_id` deve ser obrigatorio no futuro `Event`;
- decisao adotada: `primary_contact_id` pode ser opcional no inicio ou obrigatorio por fluxo especifico;
- decisao adotada: `Reminder` nao deve ser removido nem migrado nesta fase;
- decisao adotada: scheduler e outbox nao devem ser alterados na primeira migration de `Event`;
- decisao adotada: clinica, CRM, IA e campanhas nao devem entrar junto com a fundacao de `Event`.

### Riscos adicionais

- primeira migration de `Event` crescer demais e misturar responsabilidades;
- status de `Event` ficar complexo antes de haver fluxo real validado;
- multi-tenant fraco se `workspace_id` nao for aplicado de forma consistente;
- acoplamento indevido entre `Event` e WhatsApp;
- dados sensiveis de pacientes exigirem LGPD, consentimento e retencao antes de uso real;
- futuras automacoes por IA criarem eventos ou regras ambiguas sem revisao humana.

## Atualizacao Domain 2C - Event model foundation

- decisao adotada: `Event` passa a existir como model/tabela, mas ainda fora do fluxo legado;
- decisao adotada: `workspace_id` e obrigatorio para garantir contexto operacional desde o inicio;
- decisao adotada: `primary_contact_id` e opcional nesta fundacao;
- decisao adotada: `created_by_user_id` e opcional nesta fundacao para reduzir acoplamento inicial;
- decisao adotada: `type` e `status` usam strings com check constraints simples;
- decisao adotada: `source_type` e `source_id` sao opcionais e nao criam vinculo automatico com `Reminder`;
- decisao adotada: webhook, parser, scheduler, outbox e WhatsApp real continuam preservados.

### Riscos adicionais

- constraints por string exigem disciplina nos services futuros;
- `Event` ainda nao tem service dedicado nem regras de negocio;
- `source_type/source_id` podem apontar para origem inexistente se usados sem validacao futura;
- FKs existem, mas isolamento multi-tenant ainda dependera dos services e consultas futuras;
- proxima sprint deve evitar conectar `Event` ao fluxo legado cedo demais.

## Atualizacao Domain 2D - EventService foundation

- decisao adotada: `EventService` opera `Event` internamente, sem endpoints e sem fluxo legado;
- decisao adotada: buscas operacionais devem preferir `workspace_id`;
- decisao adotada: `primary_contact_id`, quando informado, deve pertencer ao mesmo workspace;
- decisao adotada: `type` e `status` sao validados no service antes de persistir;
- decisao adotada: `source_type/source_id` continuam apenas rastreabilidade, sem vinculo automatico com `Reminder`;
- decisao adotada: nenhuma migration nova foi criada.

### Riscos adicionais

- ainda nao ha autorizacao/RBAC real para decidir quem pode operar eventos em cada workspace;
- `EventService` ainda nao tem regras de negocio de clinica, CRM ou automacao;
- validacao de origem (`source_type/source_id`) continua propositalmente fraca ate existir desenho de migracao;
- conectar esse service ao webhook cedo demais pode acoplar o fluxo legado ao dominio novo.

## Atualizacao Domain 2E - Event compatibility and safety tests

- decisao adotada: `Event` permanece paralelo ao fluxo legado e nao e criado por `Reminder`, `PendingReminder`, webhook ou scheduler;
- decisao adotada: `source_type="reminder"` e `source_id` em `Event` sao apenas rastreabilidade e nao acionam outbox ou mudanca de status;
- decisao adotada: `ReminderEventCompatibilityService` continua read-only e nao cria registros em `events`;
- decisao adotada: nenhuma migration nova foi criada nesta sprint.

### Riscos adicionais

- `Event` ainda nao possui destinatarios, regras de notificacao ou jobs proprios;
- ainda nao ha fluxo operacional real usando `Event`;
- futuras sprints precisam manter testes de seguranca antes de conectar `Event` ao scheduler/outbox;
- `NotificationRecipient` deve ser desenhado antes de qualquer envio baseado em `Event`.
## Atualizacao Domain 3A - NotificationRecipient design document

- decisao adotada: `NotificationRecipient` deve representar quem recebe notificacoes de um `Event`, separado do proprio `Event`;
- decisao adotada: recipients devem respeitar `workspace_id` e validar consistencia entre `Event` e `Contact`;
- decisao adotada: recipients nao devem chamar WhatsApp/Meta diretamente e nao devem criar outbox por conta propria;
- decisao adotada: `Reminder` legado nao deve passar a exigir `NotificationRecipient`;
- decisao adotada: nenhuma migration ou implementacao funcional foi criada nesta sprint.

### Riscos adicionais

- misturar contatos entre workspaces pode causar vazamento multi-tenant;
- enviar mensagem para destinatario errado aumenta risco operacional e LGPD;
- IA pode propor recipients/regras inadequados sem revisao humana;
- implementar recipients antes de regras/jobs pode criar acoplamento prematuro;
- futura migration deve manter scheduler/outbox e fluxo legado preservados.
## Atualizacao Domain 3B - NotificationRecipient model foundation

- decisao adotada: `NotificationRecipient` nasce como tabela paralela ao fluxo legado;
- decisao adotada: `workspace_id` e `event_id` sao obrigatorios;
- decisao adotada: `contact_id` permanece opcional nesta fundacao;
- decisao adotada: `role`, `channel`, `status` e `response_status` usam strings com check constraints simples;
- decisao adotada: recipients nao chamam provider, nao criam outbox e nao alteram scheduler;
- decisao adotada: `Reminder` legado nao exige nem cria `NotificationRecipient`.

### Riscos adicionais

- validacao cross-table completa entre `Event`, `Contact` e `Workspace` ainda deve ficar em service futuro;
- `destination` ainda nao tem validacao de formato nem consentimento associado;
- futuros jobs/regras precisam preservar idempotencia da outbox;
- conectar recipients ao scheduler cedo demais pode duplicar envio;
- Domain 3C deve criar service minimo antes de qualquer integracao operacional.
## Atualizacao Domain 3C - NotificationRecipientService foundation

- decisao adotada: `NotificationRecipientService` centraliza operacoes internas de recipients;
- decisao adotada: criacao valida que `Event` pertence ao workspace informado;
- decisao adotada: `Contact`, quando informado, deve pertencer ao mesmo workspace;
- decisao adotada: operacoes operacionais usam `workspace_id` para evitar acesso cruzado;
- decisao adotada: service nao cria outbox, nao chama provider, nao altera scheduler e nao interpreta respostas;
- decisao adotada: nenhuma migration nova foi criada nesta sprint.

### Riscos adicionais

- ainda nao ha RBAC/autorizacao real para definir quem pode operar recipients dentro de um workspace;
- `destination` continua sem validacao de formato e sem consentimento formal associado;
- `status` e `response_status` ainda sao atualizacoes simples, sem workflow de negocio;
- qualquer integracao futura com scheduler/outbox deve ser precedida por safety tests adicionais.
## Atualizacao Domain 3D - NotificationRecipient compatibility and safety tests

- decisao adotada: recipients continuam sem acionar envio, outbox ou provider;
- decisao adotada: `destination` nao equivale a consentimento nem a permissao de envio;
- decisao adotada: scheduler atual continua restrito a `Reminder` legado;
- decisao adotada: webhook/parser continuam independentes de `NotificationRecipient`;
- decisao adotada: updates de `Event` nao propagam mudancas automaticas para recipients;
- decisao adotada: nenhuma migration nova foi criada nesta sprint.

### Riscos adicionais

- futuras regras de notificacao podem duplicar envio se ignorarem idempotencia da outbox;
- consentimento e canal permitido ainda nao estao modelados de forma completa;
- `NotificationRecipient` ainda nao tem workflow operacional real;
- `ReminderRule` deve ser desenhado antes de qualquer integracao de recipients ao scheduler;
- ambientes multi-workspace continuam exigindo validacao rigorosa em services futuros.
## Atualizacao Domain 4A - ReminderRule design document

- decisao adotada: `ReminderRule` sera regra, nao envio;
- decisao adotada: rule nao chamara Meta/WhatsApp diretamente;
- decisao adotada: rule nao criara outbox diretamente;
- decisao adotada: rule nao sera processada pelo scheduler legado;
- decisao adotada: rule deve respeitar `workspace_id`, consentimento, opt-out e templates aprovados;
- decisao adotada: IA pode propor regras, mas nao executar acoes criticas sem confirmacao humana;
- decisao adotada: nenhuma migration ou codigo funcional foi criado nesta sprint.

### Riscos adicionais

- rule futura pode gerar envio duplicado se `ReminderJob` nao tiver idempotencia clara;
- regra por role pode resolver recipient errado se workspace/role forem mal filtrados;
- template inadequado pode violar politicas da Meta ou LGPD;
- timezone incorreto pode gerar aviso no horario errado;
- conectar rule ao scheduler antes de jobs e safety tests pode quebrar o fluxo legado;
- consentimento e opt-out precisam ser validados antes de qualquer execucao real.
## Atualizacao Domain 4B - ReminderRule model foundation

- decisao adotada: `ReminderRule` nasce como tabela paralela ao fluxo legado;
- decisao adotada: `workspace_id` e `event_id` sao obrigatorios;
- decisao adotada: `notification_recipient_id` permanece opcional nesta fundacao;
- decisao adotada: `type`, `status` e `channel` usam strings com check constraints simples;
- decisao adotada: rule nao chama provider, nao cria outbox, nao cria `ReminderJob` e nao altera scheduler;
- decisao adotada: `Reminder` legado nao exige nem cria `ReminderRule`.

### Riscos adicionais

- validacao cross-table completa entre `Event`, `NotificationRecipient` e `Workspace` ainda deve ficar em service futuro;
- `condition` continua texto simples opcional, sem DSL ou validacao de negocio;
- futuros jobs/regras precisam preservar idempotencia da outbox;
- conectar rules ao scheduler cedo demais pode duplicar envio;
- Domain 4C deve criar service minimo antes de qualquer integracao operacional.
## Atualizacao Domain 4C - ReminderRuleService foundation

- decisao adotada: `ReminderRuleService` centraliza operacoes internas de rules;
- decisao adotada: criacao valida que `Event` pertence ao workspace informado;
- decisao adotada: `NotificationRecipient`, quando informado, deve pertencer ao mesmo workspace e event;
- decisao adotada: operacoes operacionais usam `workspace_id` para evitar acesso cruzado;
- decisao adotada: service nao cria outbox, nao chama provider, nao cria `ReminderJob` e nao interpreta respostas;
- decisao adotada: nenhuma migration nova foi criada nesta sprint.

### Riscos adicionais

- ainda nao ha RBAC/autorizacao real para definir quem pode operar rules dentro de um workspace;
- `condition` continua texto simples e nao deve virar DSL sem design proprio;
- `template_key` nao e aprovacao de template e nao substitui consentimento;
- qualquer integracao futura com scheduler/outbox deve ser precedida por safety tests adicionais;
- Domain 4D deve reforcar compatibilidade antes do design de `ReminderJob`.
## Atualizacao Domain 4D - ReminderRule compatibility and safety tests

- decisao adotada: `ReminderRule` continua sendo definicao de regra, nao execucao;
- decisao adotada: `ReminderRuleService` nao cria outbox, provider call, `ReminderJob`, `Reminder` ou `PendingReminder`;
- decisao adotada: scheduler legado continua ignorando rules mesmo quando evento/offset indicariam vencimento;
- decisao adotada: webhook e parser continuam independentes de rules;
- decisao adotada: `channel`, `template_key`, `requires_response` e `max_attempts` nao autorizam envio nem substituem consentimento;
- decisao adotada: nenhuma migration nova foi criada nesta sprint.

### Riscos adicionais

- `ReminderJob` futuro pode duplicar envio se nao nascer com idempotencia clara;
- scheduler futuro precisa de lock/concorrencia antes de multi-instancia;
- `template_key` ainda precisa ser validado contra templates aprovados antes de trafego real;
- regras por role ou condicao complexa exigem design proprio para evitar contato errado;
- consentimento, opt-out e janela do WhatsApp continuam pre-condicoes antes de execucao real.
## Atualizacao Domain 5A - ReminderJob design document

- decisao adotada: `ReminderJob` sera execucao concreta, nao provider, nao rule e nao outbox;
- decisao adotada: job nao chamara Meta/WhatsApp diretamente;
- decisao adotada: scheduler futuro deve processar jobs, nao rules;
- decisao adotada: criacao de outbox futura deve ser idempotente por job;
- decisao adotada: `idempotency_key` deve incluir workspace, event, rule, recipient e `scheduled_for`;
- decisao adotada: lock e concorrencia sao obrigatorios antes de scheduler multi-instancia;
- decisao adotada: consentimento, opt-out e template aprovado devem ser verificados antes de envio real;
- decisao adotada: nenhuma migration ou codigo funcional foi criado nesta sprint.

### Riscos adicionais

- model futuro de `ReminderJob` pode crescer demais se misturar consentimento, template guard e provider;
- sem unique constraint em `idempotency_key`, jobs duplicados podem gerar envio duplicado;
- sem lock atomico, dois workers podem processar o mesmo job;
- sem guardrails de opt-out/template, job pode gerar envio indevido;
- conectar jobs ao scheduler antes de safety tests pode quebrar o fluxo legado;
- mensagens de clinica precisam minimizar dados sensiveis antes de trafego real.
## Atualizacao Domain 5B - ReminderJob model foundation

- decisao adotada: `ReminderJob` nasce como tabela paralela ao fluxo legado;
- decisao adotada: `workspace_id`, `event_id`, `notification_recipient_id` e `reminder_rule_id` sao obrigatorios;
- decisao adotada: `outbound_message_id` e opcional e nao cria outbox automaticamente;
- decisao adotada: `idempotency_key` e obrigatoria e unica para reduzir risco de duplicidade;
- decisao adotada: `status` e `channel` usam strings com check constraints simples;
- decisao adotada: lock fields existem, mas nao implementam lock real;
- decisao adotada: retry/backoff fields existem, mas nao implementam retry real;
- decisao adotada: flags de consentimento/template/opt-out sao metadados e nao validacoes reais nesta sprint.

### Riscos adicionais

- validacao cross-table completa entre job, event, recipient, rule e workspace ainda deve ficar em service futuro;
- unique `idempotency_key` protege duplicidade por chave, mas a geracao segura da chave ainda deve ser centralizada;
- scheduler futuro precisa de lock atomico antes de processar jobs;
- outbox futura precisa continuar idempotente por job;
- consentimento, opt-out e template aprovado ainda precisam de guards proprios antes de trafego real.
## Atualizacao Domain 5C - ReminderJobService foundation

- decisao adotada: `ReminderJobService` centraliza operacoes internas de jobs;
- decisao adotada: criacao valida que `Event`, `NotificationRecipient` e `ReminderRule` pertencem ao mesmo workspace;
- decisao adotada: recipient e rule devem pertencer ao mesmo event do job;
- decisao adotada: rule vinculada a recipient especifico deve bater com o recipient do job;
- decisao adotada: `idempotency_key` deterministica passa a ser gerada pelo service quando ausente;
- decisao adotada: listagem de due jobs nao processa, nao bloqueia e nao cria outbox;
- decisao adotada: lock/retry metadata continuam sem execucao real;
- decisao adotada: nenhuma migration nova foi criada nesta sprint.

### Riscos adicionais

- lock real atomico ainda nao foi implementado e deve aguardar sprint propria;
- processamento de due jobs ainda nao existe e nao deve ser conectado ao scheduler sem safety tests;
- outbox futura deve continuar idempotente por job;
- consentimento, opt-out e template aprovado ainda precisam de guards proprios antes de trafego real;
- autorizacao/RBAC para operar jobs em workspace ainda nao existe.
## Atualizacao Domain 5D - ReminderJob compatibility and safety tests

- decisao adotada: safety tests devem proteger `ReminderJob` antes de qualquer integracao com scheduler/outbox;
- decisao adotada: criar/listar/atualizar job nao pode criar `OutboundMessage`;
- decisao adotada: scheduler legado deve ignorar `ReminderJob`;
- decisao adotada: `channel="whatsapp"` nao e autorizacao de envio;
- decisao adotada: `template_key` nao e prova de template aprovado;
- decisao adotada: `requires_consent`, `requires_opt_out_check` e `requires_template_approval` sao metadados ate existirem guards reais;
- decisao adotada: lock metadata nao substitui lock atomico multi-instancia;
- decisao adotada: retry/backoff metadata nao executa retry;
- decisao adotada: `Reminder` continua sendo o fluxo real atual.

### Riscos adicionais

- conectar `ReminderJob` ao scheduler antes de `ConsentLog`, `OptOutGuard` e `TemplateGuard` pode permitir envio indevido;
- lock real ainda precisa ser desenhado antes de multi-instancia;
- retry real ainda precisa de politica de backoff, limite e idempotencia de outbox;
- mensagens de clinica exigem politica LGPD e minimizacao de dados;
- RBAC/autorizacao por workspace ainda precisa ser definido antes de painel multi-tenant.

Proxima etapa recomendada: `Domain 6A - Delivery Guardrails design document`.

## Atualizacao Domain 6A - Delivery Guardrails design document

- decisao adotada: `DeliveryGuardrails` deve existir antes de conectar `ReminderJob` ao outbox;
- decisao adotada: nenhum job pode criar outbox sem decisao explicita de elegibilidade;
- decisao adotada: `ConsentLog` futuro deve ter escopo por workspace/contact/channel/destination;
- decisao adotada: opt-out ativo prevalece sobre consentimento;
- decisao adotada: `template_key` nao comprova template aprovado;
- decisao adotada: `channel="whatsapp"` nao autoriza envio;
- decisao adotada: canal permitido nao substitui consentimento nem ignora opt-out;
- decisao adotada: provider Meta/WhatsApp so pode ser chamado depois de outbox e guardrails;
- decisao adotada: IA, parser, scheduler e job nao podem chamar provider diretamente;
- decisao adotada: clinicas exigem minimizacao de dados e auditoria antes de trafego real.

### Riscos adicionais

- implementar scheduler de jobs antes dos guardrails pode permitir envio indevido;
- implementar outbox por job sem `DeliveryEligibility` pode gerar duplicidade ou envio para contato errado;
- consentimento sem escopo pode vazar autorizacao entre workspaces/destinations;
- opt-out ignorado aumenta risco legal e de bloqueio pela Meta;
- mensagens clinicas com dados sensiveis podem violar LGPD;
- logs de auditoria nao podem armazenar tokens ou dados sensiveis desnecessarios.

Proxima etapa recomendada: `Domain 6B - ConsentLog model foundation`.

## Atualizacao Domain 6B - ConsentLog model foundation

- decisao adotada: `ConsentLog` registra consentimento de forma auditavel, mas nao decide entrega;
- decisao adotada: escopo minimo e `workspace/contact/channel/destination`;
- decisao adotada: historico multiplo deve ser permitido para preservar trilha auditavel;
- decisao adotada: `granted`, `revoked`, `expired` e `unknown` sao estados armazenados, nao autorizacao operacional nesta sprint;
- decisao adotada: revogacao/expiracao sao persistidas, mas interpretacao fica para service/guardrails futuros;
- decisao adotada: `ConsentLog` nao substitui `OptOutGuard` nem `TemplateGuard`;
- decisao adotada: `ConsentLog` nao cria `OutboundMessage` nem chama provider;
- decisao adotada: `ConsentLog` nao altera `ReminderJob`, scheduler, webhook/parser ou `Reminder` legado.

### Riscos adicionais

- service futuro deve escolher corretamente o registro mais recente sem apagar historico;
- consentimento concedido nao pode ignorar opt-out ativo;
- `unknown` nao deve autorizar envio real no futuro;
- metadata nao deve armazenar payload bruto sensivel ou dados clinicos desnecessarios;
- RBAC por workspace ainda precisa existir antes de painel multi-tenant.

Proxima etapa recomendada: `Domain 6C - ConsentLogService foundation`.

## Atualizacao Domain 6C - ConsentLogService foundation

- decisao adotada: `ConsentLogService` registra fatos de consentimento, mas nao autoriza entrega;
- decisao adotada: concessoes e revogacoes sao append-only;
- decisao adotada: revogacao sem concessao previa e valida como fato auditavel;
- decisao adotada: estado resolvido pode ser `granted`, `revoked`, `expired` ou `unknown`;
- decisao adotada: revogacao prevalece quando ocorre no mesmo horario efetivo de uma concessao;
- decisao adotada: consultas devem respeitar isolamento por workspace;
- decisao adotada: `ConsentLogService` nao cria `OutboundMessage`, nao cria `ReminderJob`, nao chama provider e nao altera fluxo legado.

### Riscos adicionais

- `granted` ainda nao pode ser usado como liberacao operacional sem `OptOutGuard`, `TemplateGuard`, `ChannelPolicy` e `DeliveryGuard`;
- ausencia de consentimento deve continuar sendo tratada com cautela ate existir politica de elegibilidade;
- metadata de consentimento deve evitar payload bruto, dados sensiveis e dados clinicos desnecessarios;
- RBAC por workspace ainda precisa existir antes de painel multi-tenant;
- proximas sprints devem impedir acoplamento acidental entre consentimento e envio real.

Proxima etapa recomendada: `Domain 6D - ConsentLog compatibility and safety tests`.

## Atualizacao Domain 6D - ConsentLog compatibility and safety tests

- decisao adotada: safety tests tratam `ConsentLog` como auditoria isolada, sem autorizacao de envio;
- decisao adotada: grant, revoke, expired e unknown nao podem criar outbox, alterar job ou chamar provider;
- decisao adotada: expiracao e resolvida em leitura e nao deve atualizar o historico;
- decisao adotada: revogacao prevalece no mesmo escopo, inclusive em empate de horario;
- decisao adotada: isolamento por workspace/contact/channel/destination/consent_type continua obrigatorio.

### Riscos adicionais

- opt-out ativo ainda nao existe e deve prevalecer sobre qualquer grant futuro;
- template approval, channel policy, delivery eligibility e delivery guard continuam pendentes;
- RBAC por workspace ainda precisa ser definido antes de interface multi-tenant;
- consentimento isolado nao torna o produto compativel com LGPD nem pronto para trafego real;
- metadata deve permanecer minimizada, sem payloads brutos, dados clinicos ou credenciais.

Proxima etapa recomendada: `Domain 7A - Opt-out domain and guard design`.

## Atualizacao Domain 7A - Opt-out domain and guard design

- decisao adotada: `OptOutLog` sera a fonte auditavel append-only para opt-out e reentrada;
- decisao adotada: opt-out vigente prevalece sobre consentimento concedido;
- decisao adotada: reentrada nao recria consentimento nem ignora bloqueio global ainda vigente;
- decisao adotada: service opera historico e guard decide bloqueio, sem side effects;
- decisao adotada: escopo inclui workspace/contact/channel/destination/scope e evita vazamento multi-tenant.

### Riscos adicionais

- `OptOutLog`, service e guard ainda nao existem;
- webhook ainda nao interpreta pedidos de saida ou reentrada;
- Delivery Eligibility, TemplateGuard, ChannelPolicy e RBAC seguem pendentes;
- retencao, politica interna e revisao juridica ainda sao necessarias;
- nenhum fluxo atual deve ser tratado como pronto para LGPD ou producao.

Proxima etapa recomendada: `Domain 7B - OptOutLog model foundation`.

## Atualizacao Domain 7B - OptOutLog model foundation

- decisao adotada: `effective_at` e obrigatorio; fallback para `captured_at` pertencera ao service;
- decisao adotada: canais seguem o conjunto existente `whatsapp`, `sms`, `email`, `voice`, `in_app`;
- decisao adotada: historico nao possui unique constraint por escopo;
- decisao adotada: indices priorizam isolamento por workspace e consulta exata de scope;
- decisao adotada: relacionamentos nao usam cascade destrutivo.

### Riscos adicionais

- FKs simples nao garantem que contact pertence ao workspace informado; a 7C deve validar isso;
- model nao resolve precedencia `all`, empate temporal ou estado atual;
- nenhum opt-out bloqueia entrega ate existirem service, safety tests, guard e Delivery Eligibility;
- webhook, RBAC, TemplateGuard, ChannelPolicy e revisao juridica continuam pendentes.

Proxima etapa recomendada: `Domain 7C - OptOutService foundation`.

## Atualizacao Domain 7C - OptOutService foundation

- decisao adotada: `OptOutService` aceita datetime naive como UTC, seguindo `to_utc()` do projeto;
- decisao adotada: `effective_at` pode ser anterior a `captured_at`, para representar efeito retroativo auditavel;
- decisao adotada: empate de `effective_at` favorece `opted_out`, independentemente do ID;
- decisao adotada: `all` e tratado como escopo exato ate existir `OptOutGuard`;
- decisao adotada: metadata precisa ser dicionario e reason/source_reference tem limites explicitos.

## Atualizacao Domain 7D - Opt-out compatibility and safety tests

- decisao confirmada: `OptOutService` continua apenas historica e nao contem metodos de autorizacao ou bloqueio de entrega;
- decisao confirmada: reentrada nao modifica `ConsentLog` e nao cria permissao de envio;
- decisao confirmada: `scope="all"` continua exato ate uma politica explicita no futuro `OptOutGuard`;
- decisao confirmada: empate temporal continua seguro, favorecendo `opted_out`.

### Riscos adicionais

- nenhum opt-out bloqueia entrega automaticamente enquanto `OptOutGuard` e `DeliveryEligibility` nao existirem;
- jobs, outbox e callbacks ainda nao reavaliam opt-out;
- captura por webhook, comandos de usuario, idempotencia propria, RBAC e revisao juridica/LGPD permanecem pendentes.

## Atualizacao Domain 8A - Template approval and Template Guard design

- decisao adotada: o catalogo futuro se chamara `MessageTemplate`, sem acoplamento a um provider comercial;
- decisao adotada: `template_key` e referencia logica, nao prova de aprovacao ou autorizacao;
- decisao adotada: status interno e status do provider serao separados e ambos precisarao ser compativeis;
- decisao adotada: workspace, canal, provider, idioma, versao, ambiente e conta externa sao parte do contexto de seguranca;
- decisao adotada: estado unknown ou stale falha de forma conservadora; nenhuma chamada externa ocorrera na avaliacao normal.

### Riscos adicionais

- ainda nao existe catalogo persistente, service, guard, renderer ou sincronizacao;
- templates reais, status de provider, variaveis e contas externas nao foram verificados;
- jobs/outbox ainda nao reavaliam aprovacao e retries nao tem politica de snapshot;
- Channel Policy, Delivery Eligibility, RBAC, retencao e revisao juridica/LGPD continuam pendentes.

Proxima etapa recomendada: `Domain 8B - MessageTemplate model foundation`.

## Atualizacao Domain 8B - MessageTemplate model foundation

- decisao adotada: `workspace_id` e obrigatorio; templates globais continuam adiados;
- decisao adotada: `provider_account_reference` e obrigatoria e participa da unicidade para evitar semantica divergente de `NULL` entre bancos;
- decisao adotada: `provider_template_id` e `provider_template_name` sao opcionais e nao sao identidades globais;
- decisao adotada: category e purpose usam os valores consolidados da 8A nesta fundacao;
- decisao adotada: validade temporal e validada, mas timestamps nao sao derivados automaticamente de status;
- decisao adotada: indices priorizam consultas tenant-scoped e evitam indexar todos os campos.

### Riscos adicionais

- listas de provider, category e purpose exigirao migration se forem ampliadas;
- o model nao valida combinacoes semanticas entre canal/provider/category/purpose;
- estado externo pode estar stale e `active + approved` continua sem autorizar entrega;
- service, guard, renderer, sincronizacao, RBAC, snapshots de job e Delivery Eligibility continuam pendentes.

Proxima etapa recomendada: `Domain 8C - MessageTemplateService foundation`.

## Atualizacao Domain 8C - MessageTemplateService foundation

- decisao adotada: `MessageTemplateService` e um catalogo interno e mantem `commit` sob controle do chamador;
- decisao adotada: a identidade logica e validada antes do `flush`; a constraint da tabela continua a protecao final contra concorrencia;
- decisao adotada: `internal_status` e `provider_status` sao fatos independentes, e `active + approved` nao significa elegibilidade de entrega;
- decisao adotada: status do provider sao somente registros observados por outro componente futuro; o service nao consulta Meta nem outro provider;
- decisao adotada: nova versao exige numero explicito e nao arquiva/ativa a versao anterior automaticamente.

Riscos pendentes: provider status pode ficar desatualizado, nao ha renderer/guard/Channel Policy/Delivery Eligibility, jobs ainda nao fixam snapshot de versao e concorrencia de versoes requer estrategia futura. O drift historico do `alembic check` permanece limitado aos quatro indices legados de `users`, `reminders`, `pending_reminders` e `message_logs`; nao foi alterado nesta sprint. Proxima etapa recomendada: `Domain 8D - Template compatibility and safety tests`.

## Atualizacao Domain 8D - Template compatibility and safety tests

- decisao confirmada: catalogo de templates permanece isolado do fluxo legado, rules, jobs, outbox, consentimento e opt-out;
- decisao confirmada: `active`, `approved` e `active + approved` nao representam autorizacao operacional;
- decisao confirmada: estado externo registrado localmente nao equivale a consulta ou freshness de provider;
- decisao confirmada: `template_key` continua apenas referencia logica, sem FK ou selecao automatica de versao.

Riscos pendentes: `TemplateGuard`, renderer, sincronizacao Meta, snapshot em jobs, Channel Policy, Delivery Eligibility e RBAC ainda nao existem. O provider status pode ficar desatualizado e producao permanece nao autorizada. O drift historico do Alembic continua fora deste dominio. Proxima etapa recomendada: `Domain 8E - TemplateGuard foundation`.

## Atualizacao Domain 8E - TemplateGuard foundation

- decisao adotada: `eligible` significa somente compatibilidade do template; nao e autorizacao completa de entrega;
- decisao adotada: versao, identidade tenant-scoped e freshness de provider sao obrigatorias e nao possuem fallback;
- decisao adotada: freshness e responsabilidade explicita do chamador via `provider_status_max_age`, sem default global silencioso;
- decisao adotada: variaveis sao verificadas apenas por nomes e obrigatoriedade, sem renderer ou validacao completa de tipos;
- decisao adotada: o guard nao le consentimento ou opt-out e nao escreve no catalogo.

Riscos pendentes: guard ainda nao esta integrado a jobs/outbox, provider status pode estar stale, freshness precisa configuracao por ambiente e rules/jobs nao guardam snapshot de versao. Consent Guard, OptOutGuard, Channel Policy, Delivery Eligibility, RBAC e producao continuam pendentes; o drift historico do Alembic permanece fora deste dominio. Proxima etapa recomendada: `Domain 8F - TemplateGuard compatibility and safety tests`.

## Atualizacao Domain 8F - TemplateGuard compatibility and safety tests

- decisao confirmada: `TemplateGuard` continua estritamente read-only e template-level, inclusive para `eligible`;
- decisao confirmada: `ineligible` nao cancela jobs, pausa rules nem altera outbox; `indeterminate` nao se converte em aprovacao;
- decisao confirmada: identidade exata, precedencia, freshness, validade e variaveis foram consolidados por testes deterministas;
- decisao confirmada: `details` permanece minimizado e nao inclui valores, conteudo, metadata, credenciais ou dados de contato;
- decisao confirmada: guard nao consulta ConsentLog/OptOutLog, nao chama provider e nao renderiza.

Riscos pendentes: guard ainda nao compoe jobs/outbox, provider status pode ficar stale, freshness exige configuracao por ambiente e rules/jobs nao possuem snapshot seguro. Renderer, sincronizacao Meta, ConsentGuard, OptOutGuard, Channel Policy, Delivery Eligibility, Delivery Guard, RBAC e producao continuam pendentes. O drift historico do Alembic segue limitado aos quatro indices legados e nao foi alterado. Proxima etapa recomendada: `Domain 9A - OptOutGuard foundation`.

## Atualizacao Domain 9A - OptOutGuard foundation

- decisao adotada: o guard interpreta somente opt-out vigente no scope solicitado e no scope `all`, sem decidir entrega completa;
- decisao adotada: qualquer `opted_out` aplicavel bloqueia mesmo que o outro scope esteja `resubscribed`;
- decisao adotada: reentrada afeta somente seu proprio scope; `all` e scope especifico nao se removem mutuamente;
- decisao adotada: ausencia normal de fatos e `not_blocked`, enquanto estado interno inesperado e `indeterminate`;
- decisao adotada: o guard delega tempo, `as_of`, isolamento e desempate ao `OptOutService`, sem escrever dados.

Riscos pendentes: OptOutGuard ainda nao esta integrado a webhook, scheduler, jobs ou outbox; comandos de opt-out nao sao interpretados; ConsentGuard, Channel Policy, Delivery Eligibility, Delivery Guard, RBAC e revisao juridica/LGPD continuam pendentes. `not_blocked` nao autoriza producao. O drift historico do Alembic permanece fora deste dominio. Proxima etapa recomendada: `Domain 9B - OptOutGuard compatibility and safety tests`.

## Atualizacao Domain 9B - OptOutGuard compatibility and safety tests

- decisao confirmada: os testes consolidam que qualquer `opted_out` aplicavel vence reentrada em outro scope;
- decisao confirmada: reentrada, ausencia de historico e `indeterminate` nao alteram records nem artefatos de entrega;
- decisao confirmada: o guard continua isolado de consentimento, templates, jobs, outbox, webhook e provider;
- decisao confirmada: resultado nao expoe destination, historico, metadata, reason livre ou credenciais.

Riscos pendentes: OptOutGuard ainda nao bloqueia operacao real, webhook nao recebe comandos de opt-out e jobs/outbox nao reavaliam guardrails. ConsentGuard, Channel Policy, Delivery Eligibility, Delivery Guard, RBAC, retencao e revisao juridica/LGPD continuam pendentes. Producao segue nao autorizada; o drift historico do Alembic continua limitado aos quatro indices legados. Proxima etapa recomendada: `Domain 10A - ConsentGuard foundation`.

## Atualizacao Domain 10A - ConsentGuard foundation

- decisao adotada: somente `granted` satisfaz o consentimento solicitado; `unknown` e conservadoramente `not_satisfied`;
- decisao adotada: `revoked` e `expired` nao produzem mutacao, cancelamento ou renovacao;
- decisao adotada: contexto e tipo sao exatos, sem fallback, heranca ou inferencia entre tipos;
- decisao adotada: expiracao, `as_of`, isolamento e empate por revogacao permanecem centralizados no `ConsentLogService`;
- decisao adotada: `satisfied` e somente consent-level, nunca autorizacao completa de entrega.

Riscos pendentes: ConsentGuard ainda nao esta integrado a jobs/outbox; OptOutGuard e TemplateGuard ainda nao compoem decisao; webhook nao captura consentimento operacionalmente; Channel Policy, Delivery Eligibility, Delivery Guard, RBAC, renderer e sincronizacao de provider continuam pendentes. Producao segue nao autorizada e o drift historico do Alembic permanece limitado aos quatro indices legados. Proxima etapa recomendada: `Domain 10B - ConsentGuard compatibility and safety tests`.

## Atualizacao Domain 10B - ConsentGuard compatibility and safety tests

- decisao confirmada: `satisfied` permanece uma resposta exclusiva ao consentimento exato, sem permissao de entrega;
- decisao confirmada: `not_satisfied` e `indeterminate` nao cancelam, pausam ou alteram artefatos operacionais;
- decisao confirmada: tipo, channel, destination, contact e workspace nao possuem fallback;
- decisao confirmada: a fronteira `as_of >= expires_at` e o empate por revogacao sao delegados ao `ConsentLogService`;
- decisao confirmada: os testes comprovam ausencia de escrita e de composicao com OptOutGuard ou TemplateGuard.

Riscos pendentes: ConsentGuard ainda nao compoe jobs/outbox, webhook nao captura consentimento operacionalmente e a idempotencia desse futuro fluxo precisa validacao integrada. Channel Policy, Delivery Eligibility, Delivery Guard, renderer, sincronizacao de provider, RBAC e revisao juridica/LGPD permanecem pendentes. Producao continua nao autorizada; o drift historico do Alembic segue limitado aos quatro indices legados. Proxima etapa recomendada: `Domain 11A - Channel Policy design`.

## Atualizacao Domain 11A - Channel Policy design

- decisao adotada: a futura entidade sera `ChannelPolicyRule`, isolada por workspace e sem politica global silenciosa;
- decisao adotada: channel e environment sao exatos; purpose e recipient role usam somente wildcard explicito `all`;
- decisao adotada: ausencia de regra retorna `not_allowed`, para evitar habilitacao acidental;
- decisao adotada: regras ativas e vigentes usam maior especificidade e `deny` vence empate;
- decisao adotada: provider, destination, preferencias individuais, quiet hours e frequencia permanecem fora desta politica.

Riscos pendentes: default deny exigira configuracao cuidadosa antes de qualquer integracao; regras genericas, ambientes errados e conflitos podem ampliar ou bloquear permissoes. Model, service, guard, Delivery Eligibility, Delivery Guard, RBAC, cache/invalidation, provider capability e revisao juridica/LGPD continuam pendentes. Producao segue nao autorizada e o drift historico do Alembic permanece limitado aos quatro indices legados. Proxima etapa recomendada: `Domain 11B - ChannelPolicyRule model foundation`.

## Atualizacao Domain 11B - ChannelPolicyRule model foundation

- decisao adotada: `ChannelPolicyRule` e tenant-scoped e referencia `Workspace` sem cascade destrutivo;
- decisao adotada: channel, purpose, recipient role, environment, effect e status usam dominios fechados e explicitos;
- decisao adotada: `effective_from` e `effective_until` sao opcionais, inclusivos e precisam formar periodo coerente quando ambos existem;
- decisao adotada: nao ha unique constraint nesta fundacao, preservando historico e conflitos auditaveis e evitando dependencia da semantica de `NULL` entre SQLite e PostgreSQL;
- decisao adotada: duplicata exata sera tratada futuramente pelo service dentro de transacao, sem apagar registros existentes;
- decisao adotada: nenhuma regra default ou seed foi criada; persistir `allow` nao autoriza entrega.

Riscos pendentes: ate o service existir, chamadas diretas ao ORM podem gravar duplicatas exatas; conflitos exigirao resolucao deterministica pelo futuro guard; RBAC, cache/invalidation, provider capability, Delivery Eligibility, Delivery Guard e revisao juridica/LGPD continuam pendentes. Nao ha integracao com jobs/outbox nem autorizacao de producao. O drift historico do Alembic segue limitado aos quatro indices legados. Proxima etapa recomendada: `Domain 11C - ChannelPolicyService foundation`.

## Atualizacao Domain 11C - ChannelPolicyService foundation

- decisao adotada: duplicata exata inclui workspace, dimensoes, effect, status, vigencia, source, reason e metadata, excluindo apenas identificador e timestamps tecnicos;
- decisao adotada: o pre-filtro de duplicata e tenant-scoped e compara metadata em Python para evitar igualdade JSON divergente entre bancos;
- decisao adotada: conflitos intencionais, allow/deny opostos, sobreposicoes, reasons e metadata diferentes permanecem validos;
- decisao adotada: a ordem de candidatas e neutra e deterministica, sem codificar especificidade ou regra vencedora;
- decisao adotada: qualquer transicao de status explicita e permitida; somente regra `draft` pode alterar vigencia;
- decisao adotada: alteracoes semanticas de dimensoes, effect, source, reason ou metadata exigem nova regra.

Riscos pendentes: sem unique constraint, transacoes simultaneas ainda podem inserir a mesma regra antes de uma futura estrategia de concorrencia; guard ainda nao resolve conflitos nem torna default deny operacional. Nao ha endpoint/UI, RBAC, cache, Delivery Eligibility, Delivery Guard, provider capability ou integracao com jobs/outbox. O drift historico do Alembic continua limitado aos quatro indices legados e producao segue nao autorizada. Proxima etapa recomendada: `Domain 11D - ChannelPolicyService compatibility and safety tests`.

## Atualizacao Domain 11D - ChannelPolicyService compatibility and safety tests

- decisao confirmada: allow e deny permanecem somente dados de catalogo; nenhuma operacao altera reminder, rule, job, outbox, template, consentimento ou opt-out;
- decisao confirmada: consultas e candidatas sao read-only, deterministicas e nao aplicam default deny operacional;
- decisao confirmada: metadata usa igualdade estrutural para duplicata, enquanto listas permanecem sensiveis a ordem;
- decisao confirmada: rollback e commit continuam sob controle do chamador; o service so usa flush;
- decisao confirmada: alteracao de vigencia exige `draft`; dimensoes semanticas nao possuem update generico;
- decisao confirmada: webhook, parser, scheduler, guards e provider permanecem fora do dominio.

Riscos pendentes: a ausencia de unique constraint ainda deixa janela de corrida entre transacoes simultaneas; `ChannelPolicyGuard` ainda nao resolve conflitos, especificidade ou default deny. Endpoint/UI, RBAC, cache, Delivery Eligibility, Delivery Guard, provider capability, quiet hours, frequencia e integracao operacional continuam pendentes. O drift historico do Alembic segue limitado aos quatro indices conhecidos e producao permanece nao autorizada. Proxima etapa recomendada: `Domain 11E - ChannelPolicyGuard foundation`.

## Atualizacao Domain 11E - ChannelPolicyGuard foundation

- decisao adotada: default deny e somente `not_allowed/no_matching_policy` em memoria; nao cria regra nem bloqueia artefatos;
- decisao adotada: a precedencia e `exact/exact > exact/all > all/exact > all/all`, independente da ordem do banco;
- decisao adotada: no maior nivel de especificidade, qualquer `deny` vence `allow`;
- decisao adotada: regras menos especificas sao descartadas antes de resolver efeito;
- decisao adotada: duplicatas equivalentes usam o menor ID elegivel como representante deterministico;
- decisao adotada: candidato estruturalmente inesperado resulta em `indeterminate`, nunca em permissao;
- decisao adotada: `allowed` representa apenas Channel Policy e nao e autorizacao de entrega.

Riscos pendentes: o guard ainda nao esta integrado a jobs, outbox ou outros guards; Delivery Eligibility e Delivery Guard nao existem. A ausencia de unique constraint preserva uma janela de concorrencia no catalogo. Endpoint/UI, RBAC, cache/invalidation, provider capability, quiet hours e frequencia continuam pendentes. O drift historico do Alembic segue limitado aos quatro indices conhecidos e producao permanece nao autorizada. Proxima etapa recomendada: `Domain 11F - ChannelPolicyGuard compatibility and safety tests`.

## Atualizacao Domain 11F - ChannelPolicyGuard compatibility and safety tests

- decisao confirmada: default deny e uma resposta read-only, sem regra deny persistida ou bloqueio operacional;
- decisao confirmada: `allowed` continua somente channel-policy-level e nao permite entrega completa;
- decisao confirmada: `not_allowed` nao cancela job, pausa rule ou altera outbox;
- decisao confirmada: `indeterminate` e fail-closed e nunca se converte em allow;
- decisao confirmada: ranking e conflito sao independentes de ordem, ID e niveis inferiores;
- decisao confirmada: candidatos inconsistentes, dados administrativos e informacoes de outro workspace nao vazam no resultado.

Riscos pendentes: Channel Policy ainda nao esta integrado a jobs, outbox, template, consentimento ou opt-out; Delivery Eligibility e Delivery Guard nao existem. A ausencia de unique constraint preserva uma janela de concorrencia no catalogo. Endpoint/UI, RBAC, cache/invalidation, provider capability, quiet hours e frequencia continuam pendentes. O drift historico do Alembic segue limitado aos quatro indices conhecidos e producao permanece nao autorizada. Proxima etapa recomendada: `Domain 12A - Delivery Eligibility design`.

## Atualizacao Domain 12A - Delivery Eligibility design

- decisao adotada: o futuro componente se chamara `DeliveryEligibilityService` e sera read-only;
- decisao adotada: os quatro guards serao obrigatorios e receberao contextos derivados de uma unica entrada canonica;
- decisao adotada: `evaluated_at` sera resolvido uma vez, exigira timezone e sera compartilhado por toda a avaliacao;
- decisao adotada: somente quatro resultados positivos produzem `eligible`;
- decisao adotada: bloqueio explicito produz `not_eligible` mesmo com outro guard indeterminado;
- decisao adotada: retornos normais nao terao short-circuit e reasons serao completas, ordenadas e imutaveis;
- decisao adotada: entrada invalida falha antes dos guards; resultado divergente nunca produz elegibilidade;
- decisao adotada: falhas inesperadas nao serao escondidas por `except Exception` e a ausencia de resultado nao autoriza entrega;
- decisao adotada: o resultado nao expora destination, dados pessoais, metadata, conteudo ou historicos.

Riscos pendentes: os guards nao compartilham hoje uma taxonomia tipada de excecoes; o mesmo instante nao garante snapshot consistente em todos os niveis de isolamento; Delivery Guard e controles operacionais continuam ausentes. Nenhuma integracao com jobs, outbox ou provider e autorizada nesta etapa. Proxima etapa recomendada: `Domain 12B - DeliveryEligibility foundation`.

## Atualizacao Domain 12A.1 - Purpose, Consent and Opt-Out Mapping Decision

- decisao adotada: `appointment_reminder -> reminder/reminder`;
- decisao adotada: `appointment_confirmation -> confirmation/transactional`;
- decisao adotada: `reschedule -> transactional/transactional`;
- decisao adotada: `follow_up` operacional ou assistencial ligado a continuidade existente -> `support/transactional`;
- decisao adotada: `marketing_campaign -> marketing/marketing` para toda finalidade comercial ou promocional;
- decisao adotada: `authentication` permanece bloqueado, sem consent type, opt-out scope ou fallback de elegibilidade;
- decisao adotada: purpose desconhecido, ambiguo, nao aprovado ou incompleto e erro de validacao, nao `eligible` nem `indeterminate` silencioso;
- decisao adotada: a matriz so deriva ConsentGuard e OptOutGuard; Channel Policy e Template Guard continuam obrigatorios para uma futura elegibilidade positiva.

Riscos residuais: `follow_up` pode requerer subtipos futuros; autenticacao continua sem politica propria; marketing, autenticacao e dados clinicos podem exigir revisao juridica; e a Domain 12B deve implementar a matriz de modo deterministico e fail-closed. Producao nao e autorizada.

## Atualizacao Domain 12B - DeliveryEligibility foundation

- decisao adotada: `DeliveryEligibilityService` recebe um unico contexto canonico e constroi os quatro subcontextos internamente;
- decisao adotada: OptOut, Consent, Channel Policy e Template sao obrigatorios e avaliados nessa ordem, sem short-circuit em retornos normais;
- decisao adotada: todos compartilham um unico instante UTC e o mesmo workspace nas dimensoes aplicaveis;
- decisao adotada: somente quatro positivos produzem `eligible`; qualquer negativo explicito produz `not_eligible` e prevalece sobre indeterminate;
- decisao adotada: reasons e summaries sao imutaveis, ordenados e minimizados, sem destination, variables ou resultados completos;
- decisao adotada: contrato de guard invalido produz `indeterminate` salvo quando outro guard ja fornece bloqueio explicito;
- decisao adotada: excecoes inesperadas sao propagadas e nao convertidas silenciosamente;
- decisao adotada: os quatro guards devem ser construidos pelo chamador sobre a mesma sessao e transacao read-only;
- decisao adotada: eligibility nao cria job, outbox, lock, mensagem ou autorizacao operacional.

Riscos residuais: o instante comum nao garante snapshot transacional forte; PostgreSQL ainda precisa validacao; `follow_up` depende de classificacao correta pelo chamador; `authentication` segue bloqueado; e nao existe integracao com jobs, outbox, provider ou Delivery Guard. Producao permanece nao autorizada. Proxima etapa recomendada: `Domain 12C - DeliveryEligibility compatibility and safety tests`.

## Atualizacao Domain 12C - DeliveryEligibility compatibility and safety tests

- evidencia testada: o service permanece read-only com os quatro guards obrigatorios reais;
- evidencia testada: retornos normais avaliam todos os guards e bloqueio explicito prevalece sobre `indeterminate`;
- evidencia testada: workspace, contact, channel, destination, consent type e opt-out scope nao possuem fallback entre tenants ou dimensoes;
- evidencia testada: nenhuma avaliacao cria ou altera job, outbox, logs, regras, templates, consentimento ou opt-out;
- evidencia testada: nao ha flush, commit, rollback, chamada externa, provider, scheduler, webhook ou endpoint novo;
- evidencia testada: resultado permanece minimizado, imutavel e sem destination, variables ou objetos ORM completos;
- evidencia testada: excecoes inesperadas continuam propagadas e `authentication` permanece erro de validacao.

Riscos residuais: o mesmo instante UTC nao oferece snapshot transacional forte; PostgreSQL ainda precisa validacao; `follow_up` depende da classificacao do chamador; `authentication` segue bloqueado; eligibility nao autoriza entrega; Delivery Guard ainda nao existe; e jobs, outbox e provider seguem desconectados. Proxima etapa recomendada: `Domain 13A - Delivery Guard design`.

## Atualizacao Domain 13A - Delivery Guard design

- decisao adotada: o componente oficial sera `DeliveryGuard`, alinhado aos guards existentes, com API conceitual unica `evaluate(context)`;
- decisao adotada: o guard sera estritamente read-only e nao executara flush, commit, rollback, claim, lock, retry, outbox ou provider;
- decisao adotada: `passed` apenas permite tentar a futura transacao e nunca autoriza envio;
- decisao adotada: eligibility sera evidence imutavel produzida na mesma operacao, nunca booleano fornecido externamente;
- decisao adotada: eligibility stale, divergente ou sem binding suficiente nao produz positivo;
- decisao adotada: qualquer bloqueio explicito vence `indeterminate`, preservando diagnostico completo;
- decisao adotada: verificar ausencia de lock nao equivale a adquirir lock;
- decisao adotada: verificar ausencia de outbox nao garante idempotencia nem impede corrida;
- decisao adotada: dependencia obrigatoria ausente falha de forma fechada;
- decisao adotada: claim, lease e criacao idempotente de outbox pertencem a futura preparacao transacional;
- decisao adotada: um unico instante logico nao garante snapshot forte;
- decisao adotada: producao continua nao autorizada.

Bloqueadores encontrados: `ReminderJob` possui tentativas opcionais; lock sem expiracao ou lease; `OutboundMessage` nao possui workspace/job reverso; as chaves idempotentes de job e outbox nao possuem contrato comum; environment, destination e provider route nao formam snapshot operacional no job/outbox; provider capability, delivery windows, frequencia e rate limits nao existem para o dominio novo.

Riscos residuais: TOCTOU, concorrencia multi-instancia, ausencia de snapshot PostgreSQL validado, outbox duplicada, lock preso, tentativa ambigua, route/destination incorretas, vazamento cross-tenant e habilitacao acidental de producao. Proxima etapa recomendada: `Domain 13A.1 - Delivery preparation schema and binding decision`, antes de qualquer implementacao do core.

## Atualizacao Domain 13A.1 - Delivery preparation schema and binding decision

- decisao adotada: `OutboundMessage.reminder_job_id` sera o vinculo canonico e `ReminderJob.outbound_message_id` sera deprecado em fases;
- decisao adotada: um job tera zero ou uma outbox, protegida por `UNIQUE(reminder_job_id)`;
- decisao adotada: outbox de job tera workspace e FK composta para impedir mismatch tenant/job;
- decisao adotada: dual-write permanente e proibido; durante transicao, o campo antigo e somente derivado/read-only;
- decisao adotada: job e outbox mantem idempotency keys distintas; unique do FK fornece a garantia principal;
- decisao adotada: lease completa usa owner, acquisition time, expiration e token obrigatorio;
- decisao adotada: tentativa do job e incrementada em novo claim e nao se mistura com dispatch retry;
- decisao adotada: null em attempts nao significa zero ou ilimitado;
- decisao adotada: environment pertence ao job e ao snapshot da outbox; runtime nao sobrescreve;
- decisao adotada: provider route e destination sao snapshots imutaveis da outbox;
- decisao adotada: eligibility e evidence interna da mesma operacao e usa freshness configuravel sem default permissivo;
- decisao adotada: legado permanece com reverse link nulo e campos atuais; backfill nao infere workspace por user;
- decisao adotada: producao continua nao autorizada.

Riscos residuais: migration e backfill ainda nao existem; dados locais podem conter links, attempts ou locks inconsistentes; composite FK, unique conflict e claim concorrente precisam de PostgreSQL; `user_id` e `phone_number` exigem transicao cuidadosa; destination validation e provider capability continuam ausentes; TOCTOU permanece ate a orquestracao transacional.

Proxima etapa: `Domain 13B - Delivery preparation schema foundation`, com GPT-5.6 Sol e Reasoning Extra High.

## Atualizacao Domain 13B - Delivery preparation schema foundation

Decisoes implementadas:

- `OutboundMessage.reminder_job_id` e a fonte canonica e possui unique;
- `(workspace_id, reminder_job_id)` usa FK composta contra `ReminderJob`;
- o link legado permanece view-only e sem dual-write;
- `user_id` e `phone_number` sao nullable somente para permitir o novo dominio generico;
- lease estrutural preserva metadata legado, mas exige token/expiracao coerentes quando completa;
- attempts de job e outbox continuam separados;
- environment nao possui default e route permanece snapshot da outbox;
- backfill nao infere workspace por user, environment pelo runtime ou route por configuracao;
- downgrade falha quando dados do novo dominio nao cabem no schema legado.

Riscos restantes: snapshot completo ainda depende do futuro service para registros de job; par de lock legado nao e claim; PostgreSQL e concorrencia nao foram validados; a dual-FK temporaria aumenta complexidade; claim, recovery, DeliveryGuard, DestinationGuard e ProviderCapabilityGuard nao existem. Producao continua nao autorizada.

Proxima etapa: `Domain 13C - Delivery preparation schema compatibility and safety tests`.

## Atualizacao Domain 13C - Delivery preparation schema compatibility and safety

Garantias comprovadas em SQLite:

- uma outbox por job e multiplos `NULL` legados;
- binding composto tenant-scoped e rejeicao cross-workspace;
- rollback preserva a outbox vencedora e permite reutilizar a sessao;
- relacionamentos ORM nao sao ambiguos e o link legado e view-only;
- nenhuma sincronizacao automatica entre as duas FKs;
- backfill e downgrade falham de forma fechada;
- lease, attempts, environment e snapshots obedecem as constraints atuais;
- legado nao cria job/outbox automaticamente e nenhum provider foi ativado.

Limites confirmados:

- o banco nao impede toda divergencia entre link legado e canonico;
- environment de job e outbox pode divergir;
- snapshot completo ainda depende do futuro service;
- SQLite nao comprova insert concorrente, isolamento, row locks, deadlocks ou claim multi-worker;
- PostgreSQL nao foi executado neste ambiente, embora cinco testes opt-in tenham sido implementados.

Decisao: nao iniciar claim, lease service ou preparacao transacional enquanto a suite PostgreSQL isolada nao passar. Producao continua nao autorizada. Proxima etapa: `Domain 13C.1 - PostgreSQL delivery preparation safety validation`.

## Atualizacao Domain 13C.1 - Decisoes apos PostgreSQL

Decisoes:

- escapar `%` apenas na fronteira do `ConfigParser`, sem decode ou reconstrucao manual da URL;
- manter `search_path` por URL nos testes isolados;
- ampliar somente a tabela tecnica `alembic_version` no PostgreSQL, pois revision IDs versionados excedem 32 caracteres;
- manter a semantica do backfill de `0004`, escolhendo funcoes equivalentes por dialeto;
- considerar somente operacoes do relatorio `FAILED: New upgrade operations detected` ao avaliar drift, ignorando logs informativos de sequences;
- preservar models e migration `0015`.

Garantias comprovadas: cinco testes PostgreSQL passaram duas vezes, a corrida produziu uma unica outbox, a FK composta rejeitou cross-workspace, os ciclos de migration passaram e nenhum drift novo foi detectado.

Riscos restantes: claim e lease operacional ainda nao existem; recovery, fencing, heartbeat e ownership precisam de design; divergencias transitivas de snapshots dependem do futuro service; os quatro indices historicos continuam no `alembic check`; producao permanece nao autorizada. Proxima sprint recomendada: `Domain 13D - Claim and lease service design`.

## Atualizacao Domain 13D - Claim and lease service design

Decisoes:

- `ReminderJobClaimService` administra somente ownership e nao faz commit;
- PostgreSQL usa clock do banco, update condicional individual e batch `FOR UPDATE SKIP LOCKED`;
- SQLite e compatibilidade single-worker e limita batch a um;
- somente `pending` due/unlocked e `locked` com lease completa expirada sao claimable;
- claim/reclaim incrementa attempt; renewal/release nao;
- lease recomendada 60s, faixa 15-120s, ownership total maximo 300s;
- `locked_by` e ID tecnico; `lock_token` e UUID v4 de ownership, nao fencing monotonico;
- renewal e release exigem workspace, environment, owner, token e lease ativa;
- heartbeat e chamada explicita do orquestrador; falha exige cancelamento cooperativo;
- lease expirada e reclaimable sem limpeza previa; sweeper e somente observabilidade;
- token antigo afeta zero rows e nao pode persistir resultado;
- outbox canonica/link legado bloqueiam claim e dual-FK divergente falha de forma fechada;
- eligibility e DeliveryGuard ocorrem depois do claim e continuam read-only;
- provider nunca e chamado pelo worker de preparacao.

Riscos restantes: implementacao e testes concorrentes do claim ainda nao existem; UUID nao fence efeito externo; heartbeat/recovery dependem do orquestrador; ultima tentativa expirada exige workflow; fairness entre workspaces e externa; SQLite nao prova multi-worker; dual-FK permanece; Transacao B e DeliveryGuard ainda nao existem; producao segue nao autorizada.

Proxima sprint: `Domain 13E - Claim and lease service foundation`.

## Atualizacao Domain 13E - ClaimService implementado

Decisoes implementadas:

- `lock_token` e UUID v4 de ownership, nunca apresentado como fencing monotonico;
- PostgreSQL e a referencia concorrente e usa clock do banco;
- claim individual usa update condicional; batch usa `FOR UPDATE SKIP LOCKED`;
- SQLite e somente funcional single-worker e limita batch a um;
- tenant e environment participam de todas as operacoes;
- claim/reclaim incrementa attempt; renewal/release/validate nao;
- service faz flush sem commit/rollback;
- outbox canonica/link legado bloqueiam; divergencia dual-FK falha fechado;
- nenhum guard, eligibility, scheduler, outbox ou provider integra o service;
- producao continua nao autorizada.

Garantias testadas: `65 passed` SQLite, `5 passed` PostgreSQL duas vezes, regressao PostgreSQL `5 passed`, suite normal `1408 passed, 10 skipped` e suite com PostgreSQL `1418 passed`.

Riscos restantes:

- concorrencia pesada e starvation ainda nao validadas;
- race renewal/reclaim e stale worker real ficam na 13F;
- UUID nao ordena efeitos externos;
- heartbeat e recovery nao existem;
- attempts exhausted apos crash exigem workflow futuro;
- Transacao B, DeliveryGuard, scheduler e dispatcher nao existem;
- dual-FK permanece transitiva;
- producao nao autorizada.

Proxima sprint: `Domain 13F - Claim and lease PostgreSQL concurrency safety`.

## Atualizacao Domain 13F - Garantias e limites concorrentes

Garantias observadas em PostgreSQL 16:

- update condicional impede dois owners comprometidos para o mesmo job;
- `SKIP LOCKED` distribui batches e pula rows bloqueados;
- attempts refletem somente claims/reclaims comprometidos;
- rollback nao deixa lease, token ou attempt fantasma;
- stale token nao renova nem libera ownership novo;
- workspace e environment permanecem nos predicates;
- outbox e estados ambiguos continuam fail-closed;
- nenhuma outbox ou chamada externa e produzida pelo ClaimService.

Decisoes preservadas:

- `lock_token` UUID v4 e ownership token, nao fencing monotonico;
- PostgreSQL e a referencia concorrente;
- SQLite continua single-worker funcional;
- excecao de lock/timeout e propagada para rollback pelo chamador;
- service continua sem commit interno.

Riscos restantes:

- execucoes finitas nao provam ausencia de starvation de longo prazo;
- heartbeat e recovery ativo ainda nao existem;
- token aleatorio nao ordena efeitos externos;
- preparation transaction precisa revalidar token atomicamente;
- DeliveryGuard, scheduler, dispatcher e provider nao estao integrados;
- producao continua nao autorizada.

Proxima sprint: `Domain 13G - Delivery preparation transaction design`.

## Atualizacao Domain 13G - Decisoes da preparacao transacional

Decisoes:

- `DeliveryPreparationService` exige claim previo e nao adquire ownership;
- PostgreSQL usa `READ COMMITTED` com row lock do job;
- owner e token sao obrigatorios, com token autoritativo;
- lease deve estar ativa no inicio e no update final;
- o update final usa um instante atual do banco, nao apenas o instante fixo da
  transacao;
- eligibility, DeliveryGuard e snapshot compartilham um `evaluated_at`;
- insert de outbox e finalizacao do job ficam em savepoint;
- service faz `flush`, nunca `commit`;
- outbox canonica usa `OutboundMessage.reminder_job_id`;
- link legado nunca recebe dual-write;
- conflito unique consistente pode ser reconciliado como `AlreadyPrepared`;
- conflito inconsistente, dual-FK ou snapshot divergente falham fechado;
- bloqueio explicito finaliza `skipped`; indeterminate faz rollback;
- dispatch deve revalidar condicoes dinamicas antes do provider.

Riscos:

- a lease pode se aproximar da expiracao durante guards; margem minima ainda
  requer benchmark e configuracao aprovada;
- UUID v4 nao fornece fencing monotonico para efeitos externos;
- TOCTOU permanece entre preparation e dispatch;
- `DeliveryGuard` ainda nao existe;
- nao ha status dedicado para indeterminate nem `prepared_at`;
- template version/fingerprint nao estao explicitos na outbox;
- purpose e provider route ainda nao possuem resolucao canonica completa;
- destination nullable exige validacao fail-closed;
- deadlock, timeout e connection loss exigem classificacao do orquestrador;
- starvation, heartbeat, recovery, dispatcher e producao permanecem pendentes.

Proxima sprint: `Domain 13H - DeliveryGuard foundation`.

## Atualizacao Domain 13H - DeliveryGuard foundation

Decisoes:

- `passed` permite apenas tentar preparation;
- blocked explicito vence indeterminate;
- resultado malformed ou binding incompleto nunca passa;
- eligibility e guard preservam o mesmo `evaluated_at`;
- freshness maxima e obrigatoria e injetada;
- queries partem de workspace + job;
- production e bloqueada por reason code estavel;
- lease ativa observada nao substitui owner/token autoritativos;
- destination e route sao somente bindings estruturais nesta foundation;
- excecao inesperada propaga;
- guard nao faz add, delete, flush, commit ou rollback.

Riscos restantes:

- safety adversarial e PostgreSQL especifico ainda pendentes;
- TOCTOU entre guard e preparation;
- DestinationGuard e ProviderCapabilityGuard inexistentes;
- route presente nao prova capability externa;
- production gate ainda nao possui workflow de autorizacao;
- heartbeat, starvation e fencing monotonico pendentes;
- preparation, send-time revalidation e dispatcher inexistentes.

Proxima sprint: `Domain 13I - DeliveryGuard safety`.

## Atualizacao Domain 13I - Safety do DeliveryGuard

Decisoes e garantias:

- nenhum falso `passed` foi encontrado;
- blocked explicito vence indeterminate e reasons seguem ordem canonica;
- freshness e binding do mesmo `evaluated_at` sao requisitos independentes;
- `no_autoflush` protege mudancas pendentes do chamador;
- o guard nao chama `add`, `delete`, `flush`, `commit` ou `rollback`;
- resultados nao expoem destination, telefone, route, owner, token ou conteudo;
- consultas PostgreSQL nao usam row locks e respeitam `READ COMMITTED`;
- production continua bloqueada;
- nenhum defeito de producao exigiu correcao.

Riscos restantes:

- preparation transaction ainda inexistente;
- concorrencia e ownership final da preparation ainda nao validados;
- destination e provider route possuem somente binding estrutural;
- DestinationGuard e ProviderCapabilityGuard inexistentes;
- TOCTOU exige send-time revalidation;
- heartbeat e fencing monotonico ausentes;
- dispatcher e provider ainda nao fazem parte do dominio novo;
- producao permanece nao autorizada.

Proxima sprint: `Domain 13J - Delivery preparation transaction foundation`.

## Decisoes Domain 13J - Preparation transacional

- PostgreSQL usa `READ COMMITTED`, row lock do job e dois
  `clock_timestamp()`: um para avaliacao e outro para ownership final;
- writes usam savepoint; SQLite materializa o `BEGIN` externo antes dele;
- o chamador controla commit e rollback global;
- `OutboundMessage.reminder_job_id` e o unico binding canonico novo;
- idempotency usa SHA-256 e `AlreadyPrepared` exige outbox consistente;
- zero rows no update final produz `ownership_lost` e reverte a outbox;
- blocked produz `skipped`; indeterminate nunca vira estado terminal;
- nenhum provider e chamado e producao continua bloqueada.

Riscos restantes:

- concorrencia da preparation ainda sera ampliada na 13K;
- resolver de contexto e snapshot builder concreto ainda nao estao integrados;
- ausencia de `prepared_at`, status dedicado de indeterminate e fingerprint de
  template na outbox;
- DestinationGuard e ProviderCapabilityGuard ausentes;
- TOCTOU exige send-time revalidation;
- heartbeat, fencing monotonico e dispatcher ausentes.

## Atualizacao Domain 13K - Decisoes e riscos concorrentes

Decisoes validadas:

- `ReminderJob` e o primeiro row lock da preparation;
- a API publica serializa workers antes do insert da outbox;
- a unique por `reminder_job_id` permanece defesa estrutural adicional;
- conflito consistente pode reconciliar como `AlreadyPrepared`;
- conflito inconsistente e dual-FK divergente falham fechado;
- update final revalida owner, token, environment e lease no clock do banco;
- zero rows, indeterminate e ownership lost exigem rollback integral;
- somente ClaimService incrementa attempts;
- erros de lock ou infraestrutura nao viram sucesso de dominio.

Riscos restantes:

- resolver operacional e snapshot builder continuam abstratos;
- `prepared_at`, status de indeterminate e fingerprint de template ausentes;
- DestinationGuard e ProviderCapabilityGuard ausentes;
- nao existe heartbeat nem fencing monotonico;
- TOCTOU permanece ate a send-time revalidation;
- dispatcher e producao continuam fora de escopo e nao autorizados.

## Atualizacao Domain 13L - Sources of truth e migration decision

Decisoes:

- destination canonica vem de `NotificationRecipient.destination`; contact e
  somente cross-check por canal, nunca fallback;
- purpose deve ser binding imutavel futuro do `ReminderJob`; nao e inferido por
  event, rule ou template;
- template deve ser vinculada por ID exato, tenant-scoped, com version,
  language e content fingerprint preservados na outbox;
- provider route precisa de fonte/binding tenant-scoped por workspace,
  environment, channel, provider e account; credentials permanecem fora;
- eligibility e DeliveryGuard consomem o mesmo contexto e `evaluated_at`;
- snapshot persiste apenas PII necessaria; destination/body/components nao
  entram em exceptions, reasons ou logs comuns;
- `AlreadyPrepared` compara todos os bindings imutaveis, nao apenas job ID;
- send-time revalidation continua obrigatoria.

Decisao de migration: **sim, existe schema gap bloqueador**. A proxima sprint e
`Domain 13M - Delivery preparation snapshot schema foundation`. Nenhuma
migration foi criada na Domain 13L.

Riscos restantes: jobs legados sem binding, route incorreta/cross-tenant,
fingerprint ausente, destination sem normalizacao versionada, PII na outbox,
TOCTOU, DestinationGuard, ProviderCapabilityGuard, heartbeat, fencing
monotonico, dispatcher e producao nao autorizada.

## Atualizacao Domain 13M - Integridade persistente

Decisoes:

- nenhuma inferencia ou backfill semantico;
- campos novos nullable e sem defaults para compatibilidade legada;
- jobs sem bundle completo permanecem fail-closed para preparation concreta;
- purpose do job exclui `authentication` e valores desconhecidos;
- template usa FK composta tenant-scoped e delete restrito, sem cascade;
- route e bundle denormalizado provider/account/key no job, com environment
  explicito e sem secrets;
- outbox preserva template ID/version/fingerprint completos juntos;
- fingerprint e opaco; migration nao calcula valor;
- destination/body/PII nao foram ampliados nesta sprint;
- producao continua nao autorizada.

Riscos restantes: enforcement de imutabilidade no service futuro, jobs legados
sem binding, recipient role/normalization/provider template ID ausentes,
DestinationGuard, ProviderCapabilityGuard, TOCTOU, send-time revalidation,
heartbeat, fencing monotonico e dispatcher.

## Domain 13V — decisões e riscos residuais

Decisões:

- rendering ocorre somente após eligibility e delivery guard positivos;
- resolver stateful compartilha a `Session`; demais estágios permanecem puros;
- snapshot copia components/fingerprint do builder sem recálculo;
- `AlreadyPrepared` não re-renderiza e falha fechado em divergência;
- nenhum envio/provider/HTTP é permitido nesta fundação.

Riscos restantes: ausência de DestinationGuard e ProviderCapabilityGuard,
revalidation send-time, heartbeat/fencing, dispatcher e autorização de produção.

## Decisoes Domain 13U - Components e rendered fingerprint

Decisoes:

- builder puro, frozen e sem acesso a infraestrutura;
- header textual opcional, body obrigatorio e buttons proibidos na v1;
- ordem/positions divergentes falham fechado, sem reorder silencioso;
- texto renderizado deve chegar NFC e nao recebe segunda normalizacao;
- JSON canonico usa UTF-8, keys ordenadas, separators compactos e arrays semanticos;
- hash inclui identity provider-facing, versoes, content fingerprint e components;
- internal/workspace/job IDs e dados operacionais ficam fora do hash;
- values, IDs provider-facing e fingerprints permanecem fora de repr/errors/logs;
- nenhuma integracao com snapshot/outbox/provider foi antecipada.

Riscos restantes: integrar o resultado sem mutacao ou duplicacao de PII,
comparar o bundle completo em `AlreadyPrepared`, definir retention dos components,
revalidar capabilities no send-time e impedir qualquer re-render em retry.

## Domain 13S - Decisoes e riscos do VariableResolver

Decisoes:

- registry explicito substitui introspeccao, `getattr` e nomes dinamicos;
- schema vazio e valido e custa zero queries; schema nao vazio e estrito;
- Contact e Event exigem ID mais workspace; nao ha fallback cross-tenant;
- strings sao normalizadas em NFC, limitadas e rejeitam controles/bidi;
- `evaluated_at` deve coincidir com o contexto e nao usa relogio interno;
- timezone vem somente do Event e deve ser IANA valida;
- resolver nao grava, nao controla transacao e nao emite logs com valores;
- erros de infraestrutura propagam; erros de dominio sao sanitizados.

Riscos restantes: o resolver ainda nao esta integrado ao pipeline; renderer e
component builder ainda nao existem; o limite agregado de texto precisara ser
revalidado apos rendering; PII renderizada exigira controles de snapshot e
observabilidade; dispatcher e producao permanecem nao autorizados.

## Domain 13T - Decisoes e riscos do TemplateRenderer

Decisoes:

- renderer proprio substitui engines genericas e executa uma unica passagem;
- definition e resultado usam DTOs frozen; dict livre e ORM sao proibidos;
- `pt_BR` e `restricted-components-v1` sao valores exatos, sem fallback;
- string/date/time possuem formatters explicitos; conversao generica e proibida;
- braces inseridas por values nunca sao reprocessadas;
- LF e permitido, CR/NUL/tab/bidi/surrogates invalidos falham fechado;
- content fingerprint nao e recalculado; rendered fingerprint pertence ao builder;
- conteudo, PII e fingerprints ficam fora de representacoes e logs;
- renderer nao acessa infraestrutura nem altera transacao/outbox.

Riscos restantes: o component builder ainda nao existe; components renderizados
nao sao persistidos; o fingerprint renderizado ainda nao e calculado; controls
de PII persistida e integracao transacional seguem pendentes; provider,
dispatcher e producao continuam nao autorizados.

## Domain 13R - Decisoes e riscos do schema de rendering

Decisoes:

- todos os sete bindings sao nullable, sem default e sem backfill;
- `restricted-components-v1` e a unica rendering version reconhecida nesta fase;
- `whatsapp-e164-v1` e a unica normalization version reconhecida nesta fase;
- recipient role da outbox aceita apenas papeis concretos e rejeita `all`;
- provider template ID nao pode ser blank quando presente;
- rendering version e rendered fingerprint sao atomicos;
- o banco valida comprimento 64 do fingerprint, nao semantica hexadecimal/SHA;
- legado all-null permanece valido, mas componentes futuros devem falhar
  fechado quando bindings obrigatorios estiverem ausentes;
- nenhuma integracao funcional ou producao foi autorizada.

Riscos restantes:

- resolver, renderer e component builder ainda nao existem;
- validacao semantica do fingerprint e canonicalizacao ainda sao futuras;
- JSON de components continua amplo ate existir builder estrito;
- PII minima futura nos components ainda exige retention/redaction policy;
- DestinationGuard, ProviderCapabilityGuard e send-time revalidation faltam;
- dispatcher, provider e producao continuam proibidos.

## Domain 13Q - Decisoes e riscos de rendering

Decisoes:

- VariableResolver separado do ContextResolver, mesma Session e read-only;
- allowlist explicita, sem reflection ou metadata;
- renderer proprio restrito, puro e deterministico;
- placeholders `{{name}}`, required na v1, sem expressions/loops/filters;
- NFC, controles/limites validados e nenhum escape JSON/HTTP no renderer;
- timezone do Event e language da MessageTemplate, sem fallback;
- role usada como controle, nao como texto; normalization version no recipient;
- preparation congela components; dispatcher nunca re-renderiza;
- template content fingerprint e rendered components fingerprint separados;
- identity + components na outbox, sem variables duplicadas/raw payload;
- schema gap bloqueador; proxima sprint 13R cria somente foundation.

Riscos restantes:

- JSON atual aceita shapes amplos ate existir validacao estrita;
- PII necessaria ficara em components e exige retention policy;
- registros legados sem versions/fingerprints falharao fechado;
- DestinationGuard, ProviderCapabilityGuard e send-time revalidation ainda nao
  existem;
- dispatcher, provider e production continuam nao autorizados.

## Domain 13P - Decisoes e riscos da integracao

Decisoes:

- composition root explicito em modulo dedicado;
- nenhuma dependencia opcional ou fallback silencioso no construtor principal;
- mesma Session para resolver, eligibility, DeliveryGuard e service;
- SnapshotBuilder sem Session;
- mesmo `evaluated_at` autoritativo em todos os componentes;
- `AlreadyPrepared` resolve contexto canonico e compara bindings imutaveis;
- divergencia falha fechado, sem segunda outbox ou reparo automatico;
- savepoint da conexao evita flush de mudancas externas pendentes;
- destination, account, route, seed e fingerprint ficam fora de repr/errors;
- variables nao vazias permanecem fail-closed;
- nenhuma chamada externa e producao nao autorizada.

Riscos restantes: rendering deterministico, recipient role, normalization
version, provider template ID, DestinationGuard, ProviderCapabilityGuard,
TOCTOU/send-time revalidation, heartbeat, fencing monotonico, dispatcher e
operacao de producao.

## Atualizacao Domain 13N - Context resolution fail-closed

Decisoes:

- nenhum fallback ou heuristica;
- destination vem somente do recipient;
- Contact e apenas cross-check por canal;
- template e carregada pelo ID exato tenant-scoped;
- purpose e route vem somente do job;
- cinco queries projetam colunas e ignoram estado dirty da identity map;
- `Session.no_autoflush`, sem segundo SELECT do job ou locks adicionais;
- destination, account, fingerprint, variables e IDs externos ficam fora do
  `repr`; errors/reasons nao carregam PII;
- erros de infraestrutura propagam;
- producao permanece nao autorizada.

Riscos restantes: SnapshotBuilder e integracao concreta, normalization
version/provider template ID no snapshot, DestinationGuard,
ProviderCapabilityGuard, TOCTOU/send-time revalidation, heartbeat, fencing
monotonico e dispatcher.

## Atualizacao Domain 13O - Builder puro e snapshot minimizado

Decisoes:

- builder frozen, sem Session, queries, clock, UUID, environment ou rede;
- eligibility positiva e guard passed sao precondicoes, nunca reexecutados;
- `evaluated_at` e compartilhado por igualdade de instante aware;
- fingerprint e copiado da template validada, sem recalculo;
- idempotency usa SHA-256 UTF-8 com namespace/version `delivery:v1`;
- seed, destination, account, route e conteudo potencial ficam fora do repr;
- legacy IDs/phone/raw payload permanecem nulos;
- variables nao vazias falham fechado ate existir rendering canonico;
- integracao concreta continua deliberadamente pendente;
- producao continua nao autorizada.

Riscos restantes: integration safety e AlreadyPrepared completo, recipient
role, normalization version, provider template ID, rendering de variables,
DestinationGuard, ProviderCapabilityGuard, TOCTOU/send-time revalidation,
heartbeat, fencing monotonico e dispatcher.

## Inbound A4 - Decisões e riscos do schema de processing claim

Decisões:

- `InboundEvent` é a unidade canônica de claim, nunca `InboundMessage` ou
  `MessageLog`;
- owner, token, lease e fence pertencem ao processamento inbound e não reutilizam
  claims outbound;
- database time será autoridade do futuro service; a A4 apenas persiste a base;
- novos campos são nullable, sem defaults e sem backfill semântico;
- all-null preserva linhas `0019`, mas não constitui claim válido para a A5;
- bundle inicializado parcialmente falha fechado;
- attempt zero exige fence zero/sem histórico; attempt positivo exige fence
  positivo e `last_attempt_at`;
- índices de seleção e lease são tenant/environment-scoped;
- caller futuro continuará responsável por commit/rollback;
- a garantia permanece at-least-once; efeitos exatamente uma vez não são
  prometidos e dependerão de idempotência/reconciliação.

Riscos restantes: acquire/renew/release/reclaim ainda não existem; bundles
all-null legados exigem inicialização atômica no service; database time e
`SKIP LOCKED` ainda precisam implementação e safety PostgreSQL concorrente;
fairness, poison events, efeitos idempotentes e reconciliação permanecem futuros.
Domain 14L segue preservada e produção não autorizada.
