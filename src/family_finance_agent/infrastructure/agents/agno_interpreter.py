from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from agno.agent import Agent
from agno.models.openai import OpenAIChat

from family_finance_agent.domain.entities import ApiAction, InterpretedCommand, TelegramMessageContext
from family_finance_agent.infrastructure.finance_api.action_specs import (
    ACTION_SPECS,
    build_actions_prompt_block,
)
from family_finance_agent.infrastructure.agents.transaction_shortcut_parser import (
    try_parse_transaction_list_shortcut,
    try_parse_transaction_shortcut,
)
from family_finance_agent.shared.audit import audit_log
from family_finance_agent.shared.config import Settings
from family_finance_agent.shared.json_utils import extract_json_object
from family_finance_agent.shared.llm_provider import build_openai_chat_kwargs

logger = logging.getLogger(__name__)


SHORTCUT_EXAMPLES_BLOCK = (
    "Exemplos de interpretacao para transacoes:\\n"
    "Mensagem: food, 12.00, gasto\\n"
    "JSON: {"
    '"action":"create_transaction",'
    '"payload":{"amount":12.0,"type":"DEBIT","category":"FOOD","description":"gasto"},'
    '"confidence":0.98,"reasoning":"atalho de transacao"}\\n'
    "Mensagem: food, 12.00, gasto, almoco\\n"
    "JSON: {"
    '"action":"create_transaction",'
    '"payload":{"amount":12.0,"type":"DEBIT","category":"FOOD","description":"almoco"},'
    '"confidence":0.98,"reasoning":"atalho de transacao"}\\n'
    "Mensagem: salario, 3500, entrada\\n"
    "JSON: {"
    '"action":"create_transaction",'
    '"payload":{"amount":3500.0,"type":"CREDIT","category":"SALARY","description":"entrada"},'
    '"confidence":0.98,"reasoning":"atalho de transacao"}\\n'
)

LISTING_EXAMPLES_BLOCK = (
    "Exemplos de filtros para listagem de transacoes:\\n"
    "Mensagem: listar despesas de janeiro de 2026\\n"
    "JSON: {"
    '"action":"list_transactions",'
    '"payload":{"type":"DEBIT","month":1,"year":2026},'
    '"confidence":0.97,"reasoning":"filtro por mes"}\\n'
    "Mensagem: listar entradas de 01/01/2026 a 31/01/2026\\n"
    "JSON: {"
    '"action":"list_transactions",'
    '"payload":{"type":"CREDIT","start_date":"2026-01-01","end_date":"2026-01-31"},'
    '"confidence":0.97,"reasoning":"filtro por faixa de datas"}\\n'
    "Mensagem: extrato de fevereiro\\n"
    "JSON: {"
    '"action":"list_transactions",'
    '"payload":{"month":2,"year":2026},'
    '"confidence":0.90,"reasoning":"filtro por mes atual/ano informado ou atual"}\\n'
)


class AgnoInterpreter:
    def __init__(self, settings: Settings) -> None:
        self._actions_prompt_block = build_actions_prompt_block()
        self._agent = Agent(
            model=OpenAIChat(**build_openai_chat_kwargs(settings)),
            markdown=False,
            instructions=[
                "Voce interpreta mensagens para uma API financeira familiar.",
                "Retorne APENAS um JSON valido.",
                "Campos obrigatorios: action, payload, confidence, reasoning.",
                f"Acoes validas: {', '.join(sorted(ACTION_SPECS.keys()))}, unknown.",
                "NUNCA crie rotas/URLs, sempre escolha uma action valida.",
                "NUNCA retorne campos route, path, url ou endpoint no payload.",
                "Se faltar informacao para criar recursos, use action unknown.",
                "Para action create_transaction, NUNCA omita description.",
                "Se a mensagem vier em formato curto com virgulas, interprete como atalho de transacao.",
                "Para list_transactions voce pode usar payload com: limit, month, year, start_date, end_date, type, category.",
                "Quando usuario pedir gastos/despesas/debitos use type=DEBIT.",
                "Quando usuario pedir entradas/receitas/creditos use type=CREDIT.",
                "Para faixa de datas, use start_date e end_date em YYYY-MM-DD.",
                "Para type use CREDIT ou DEBIT.",
                "Para category use SALARY, FREELANCE, INVESTMENT, FOOD, TRANSPORT, HEALTH, "
                "EDUCATION, ENTERTAINMENT, UTILITIES, RENT, OTHER.",
            ],
        )

    async def interpret(self, context: TelegramMessageContext) -> InterpretedCommand:
        shortcut_command = try_parse_transaction_shortcut(context.text)
        if shortcut_command is not None:
            audit_log(
                "agent.interpreter.rule_based_match",
                context.request_id,
                action=shortcut_command.action.value,
                payload=shortcut_command.payload,
                confidence=shortcut_command.confidence,
                reasoning=shortcut_command.reasoning,
            )
            return shortcut_command

        list_shortcut_command = try_parse_transaction_list_shortcut(context.text)
        if list_shortcut_command is not None:
            audit_log(
                "agent.interpreter.rule_based_match",
                context.request_id,
                action=list_shortcut_command.action.value,
                payload=list_shortcut_command.payload,
                confidence=list_shortcut_command.confidence,
                reasoning=list_shortcut_command.reasoning,
            )
            return list_shortcut_command

        prompt = (
            "Converta a mensagem em acao de API.\\n"
            f"{self._actions_prompt_block}\\n"
            f"{SHORTCUT_EXAMPLES_BLOCK}\\n"
            f"{LISTING_EXAMPLES_BLOCK}\\n"
            "Mensagem: "
            f"{context.text}\\n"
            "Retorne JSON no formato: "
            '{"action":"unknown","payload":{},"confidence":0.0,"reasoning":"..."}'
        )
        audit_log(
            "agent.interpreter.called",
            context.request_id,
            model=getattr(getattr(self._agent, "model", None), "id", None),
            prompt=prompt,
            message=context.text,
        )

        try:
            raw = await asyncio.to_thread(self._run_agent, prompt)
            audit_log("agent.interpreter.raw_response", context.request_id, raw_response=raw)
        except Exception as exc:
            audit_log(
                "agent.interpreter.failed",
                context.request_id,
                error=str(exc),
                prompt=prompt,
            )
            return InterpretedCommand(
                action=ApiAction.UNKNOWN,
                payload={},
                confidence=0.0,
                reasoning=f"model_call_failed: {exc}",
            )

        try:
            data = extract_json_object(raw)
        except Exception as exc:
            audit_log(
                "agent.interpreter.invalid_json_fallback",
                context.request_id,
                error=str(exc),
                raw_response=raw,
            )
            return InterpretedCommand(
                action=ApiAction.UNKNOWN,
                payload={},
                confidence=0.0,
                reasoning=f"invalid_json_response: {raw}",
            )

        action_value = str(data.get("action", "unknown"))
        payload = data.get("payload") or {}
        confidence = float(data.get("confidence", 0.0))
        reasoning = str(data.get("reasoning", ""))

        try:
            action = ApiAction(action_value)
        except ValueError:
            logger.warning("Acao invalida retornada pelo interpretador: %s", action_value)
            action = ApiAction.UNKNOWN

        if not isinstance(payload, dict):
            payload = {}

        return InterpretedCommand(
            action=action,
            payload=payload,
            confidence=max(0.0, min(confidence, 1.0)),
            reasoning=reasoning,
        )

    def _run_agent(self, prompt: str) -> str:
        result = self._agent.run(prompt)

        if isinstance(result, str):
            return result

        content = getattr(result, "content", None)
        if isinstance(content, str):
            return content

        if content is not None:
            return str(content)

        return json.dumps({"action": "unknown", "payload": {}, "confidence": 0.0, "reasoning": "empty"})
