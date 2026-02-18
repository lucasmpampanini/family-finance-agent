from __future__ import annotations

import logging

from family_finance_agent.domain.entities import ApiAction, TelegramMessageContext
from family_finance_agent.domain.ports import (
    CommandInterpreterPort,
    FinanceApiPort,
    ResponseRefinerPort,
)
from family_finance_agent.shared.audit import audit_log

logger = logging.getLogger(__name__)


MIN_INTERPRETATION_CONFIDENCE = 0.45


class ProcessTelegramMessageUseCase:
    def __init__(
        self,
        interpreter: CommandInterpreterPort,
        finance_api: FinanceApiPort,
        refiner: ResponseRefinerPort,
    ) -> None:
        self._interpreter = interpreter
        self._finance_api = finance_api
        self._refiner = refiner

    async def execute(self, context: TelegramMessageContext) -> str:
        audit_log(
            "use_case.started",
            context.request_id,
            chat_id=context.chat_id,
            user_id=context.user_id,
            username=context.username,
            message=context.text,
        )

        command = await self._interpreter.interpret(context)
        logger.info(
            "Mensagem interpretada",
            extra={
                "action": command.action.value,
                "confidence": command.confidence,
                "chat_id": context.chat_id,
            },
        )
        audit_log(
            "agent.interpreter.parsed_command",
            context.request_id,
            action=command.action.value,
            confidence=command.confidence,
            payload=command.payload,
            reasoning=command.reasoning,
        )

        if command.action == ApiAction.UNKNOWN or command.confidence < MIN_INTERPRETATION_CONFIDENCE:
            if "requires more credits" in command.reasoning.lower() or "max_tokens" in command.reasoning.lower():
                audit_log(
                    "use_case.completed_without_api",
                    context.request_id,
                    reason="llm_credit_or_token_limit",
                    action=command.action.value,
                    confidence=command.confidence,
                    reasoning=command.reasoning,
                )
                return (
                    "Nao foi possivel interpretar agora por limite de creditos/tokens no provedor LLM. "
                    "Ajuste o saldo/limite da chave no OpenRouter e tente novamente."
                )
            audit_log(
                "use_case.completed_without_api",
                context.request_id,
                reason="unknown_or_low_confidence",
                action=command.action.value,
                confidence=command.confidence,
            )
            return (
                "Nao consegui entender totalmente. Tente algo como: "
                "'qual meu saldo?', 'listar transacoes', "
                "'listar despesas de janeiro de 2026', "
                "'listar entradas de 01/01/2026 a 31/01/2026', "
                "'registrar gasto 35 no transporte' ou "
                "'food, 12.00, gasto'."
            )

        try:
            api_response = await self._finance_api.execute(
                command.action.value,
                command.payload,
                context.request_id,
            )
        except Exception as exc:  # pragma: no cover
            logger.exception("Falha ao consultar API")
            audit_log(
                "api.call_failed",
                context.request_id,
                action=command.action.value,
                payload=command.payload,
                error=str(exc),
            )
            return f"Nao consegui consultar sua API local agora. Erro: {exc}"

        try:
            result = await self._refiner.refine(context, command, api_response)
            audit_log(
                "use_case.completed",
                context.request_id,
                action=command.action.value,
                response=result,
            )
            return result
        except Exception:  # pragma: no cover
            logger.exception("Falha no refinamento, enviando fallback")
            audit_log(
                "agent.refiner.failed_fallback",
                context.request_id,
                action=command.action.value,
                fallback_response=api_response,
            )
            return str(api_response)
