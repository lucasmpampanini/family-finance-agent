# Family Finance Agent (Telegram + Agno + API Local)

Base de projeto em Python para rodar localmente em Linux e:

1. Receber mensagens do Telegram.
2. Interpretar a intenção com Agno (agente 1).
3. Consultar a API local de finanças.
4. Refinar a resposta com Agno (agente 2) e enviar de volta no Telegram.

## Arquitetura

Projeto organizado em camadas para manutenção simples:

- `domain`: entidades e contratos (ports).
- `application`: casos de uso e orquestração.
- `infrastructure`: integrações externas (Telegram, Agno, HTTP API).
- `shared`: configuração, logging e utilitários.

```text
src/family_finance_agent
├── application
│   └── use_cases
├── domain
├── infrastructure
│   ├── agents
│   ├── finance_api
│   └── telegram
└── shared
```

## Fluxo

1. Telegram entrega mensagem para o bot.
2. `ProcessTelegramMessageUseCase` chama `AgnoInterpreter`.
3. O interpretador retorna uma ação de domínio + payload.
4. `FinanceApiClient` executa a rota correspondente na API local.
5. `AgnoRefiner` transforma resposta da API em texto natural.
6. Bot responde no Telegram.

Atalho de transacao suportado (sem depender do LLM):

- `food, 12.00, gasto`
- `food, 12.00, gasto, almoco`

Filtros de listagem suportados:

- `listar despesas de janeiro de 2026`
- `listar entradas de 01/01/2026 a 31/01/2026`
- `extrato deste mes`

## Ações e Rotas Oficiais

O bot usa apenas actions mapeadas no catálogo oficial:

- `src/family_finance_agent/infrastructure/finance_api/action_specs.py`

Esse catálogo segue o seu doc da API (`/api/auth`, `/api/users`, `/api/families`, `/api/finance`) e o cliente bloqueia actions/fields fora desse contrato antes de chamar a API.

Exemplos:

- `get_balance` -> `GET /api/finance/balance`
- `list_transactions` -> `GET /api/finance/transactions`
- `create_transaction` -> `POST /api/finance/transactions`
- `list_monthly_projections` -> `GET /api/finance/monthly-projections`
- `create_monthly_projection` -> `POST /api/finance/monthly-projections`

## Configuração

1. Copie variáveis:

```bash
cp .env.example .env
```

2. Instale dependências:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

3. Rode:

```bash
python3 -m family_finance_agent.main
```

## Requisitos

- Python 3.10+
- Token de bot do Telegram
- Chave de modelo (`OPENROUTER_API_KEY` se usar OpenRouter)
- API local disponível (`FINANCE_API_BASE_URL`)

## Usando OpenRouter

No `.env`, deixe:

- `LLM_PROVIDER=openrouter`
- `OPENROUTER_API_KEY=<sua-chave>`
- `AGNO_MODEL=<modelo_no_openrouter>` (ex.: `openai/gpt-4.1-mini`)
- `AGNO_MAX_TOKENS=1024` (evita requisições com tokens altos demais)
- `DISPLAY_TIMEZONE=America/Sao_Paulo` (todas as datas/horas exibidas ao usuario)

Se preferir OpenAI direto, troque para `LLM_PROVIDER=openai` e preencha `OPENAI_API_KEY`.

## Auditoria e Protocolo

- Ao receber uma mensagem, o bot responde imediatamente:
  - `Sua solicitacao esta sendo processada. Protocolo: <uuid>`
- Esse `uuid` e o `request_id` de auditoria.
- O log de auditoria fica em:
  - `logs/audit.log` (ou valor configurado em `AUDIT_LOG_FILE`)

Eventos auditados:

- Mensagem recebida do Telegram
- Prompt/resposta do agente interpretador
- Endpoint da API chamado, payload e resposta
- Prompt/resposta do agente refinador
- Mensagem final enviada ao Telegram

Para buscar um protocolo especifico:

```bash
rg "<uuid>" logs/audit.log
```

## Testes

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Próximos incrementos recomendados

- Persistir contexto por usuário/chat (Redis/SQLite).
- Adicionar autenticação por usuário Telegram -> usuário da API.
- Adicionar testes de integração com mocks HTTP.
- Observabilidade (tracing + métricas).
