from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping

from agno.agent import Agent
from agno.models.openai import OpenAIChat

from family_finance_agent.domain.entities import InterpretedCommand, TelegramMessageContext
from family_finance_agent.shared.audit import audit_log
from family_finance_agent.shared.config import Settings
from family_finance_agent.shared.datetime_utils import localize_datetimes_in_data
from family_finance_agent.shared.llm_provider import build_openai_chat_kwargs


class AgnoRefiner:
    def __init__(self, settings: Settings) -> None:
        self._display_timezone = settings.display_timezone
        self._agent = Agent(
            model=OpenAIChat(**build_openai_chat_kwargs(settings)),
            markdown=False,
            instructions=[
                "Voce transforma resultados de API em resposta curta para Telegram.",
                "Sempre responda em portugues brasileiro.",
                "Sempre use horario de Sao Paulo (America/Sao_Paulo) quando mencionar datas/horas.",
                "Nao invente campos nem valores.",
                "Se houver erro, explique de forma objetiva e sugira um proximo passo.",
            ],
        )

    async def refine(
        self,
        context: TelegramMessageContext,
        command: InterpretedCommand,
        api_response: Mapping[str, object],
    ) -> str:
        localized_api_response = localize_datetimes_in_data(
            dict(api_response),
            self._display_timezone,
        )
        prompt = (
            f"Mensagem original: {context.text}\\n"
            f"Acao executada: {command.action.value}\\n"
            f"Timezone obrigatoria para exibicao: {self._display_timezone}\\n"
            f"Payload enviado: {json.dumps(command.payload, ensure_ascii=True)}\\n"
            f"Resposta da API: {json.dumps(localized_api_response, ensure_ascii=True)}\\n"
            "Responda para o usuario em ate 8 linhas, com linguagem simples e objetiva."
        )
        audit_log(
            "agent.refiner.called",
            context.request_id,
            model=getattr(getattr(self._agent, "model", None), "id", None),
            prompt=prompt,
            action=command.action.value,
            api_response=localized_api_response,
        )

        try:
            response = await asyncio.to_thread(self._run_agent, prompt)
        except Exception as exc:
            audit_log(
                "agent.refiner.failed",
                context.request_id,
                error=str(exc),
                prompt=prompt,
            )
            raise

        audit_log("agent.refiner.response", context.request_id, response=response)
        return response

    def _run_agent(self, prompt: str) -> str:
        result = self._agent.run(prompt)
        if isinstance(result, str):
            return result

        content = getattr(result, "content", None)
        if isinstance(content, str):
            return content

        return str(content) if content is not None else "Nao consegui gerar resposta refinada."
