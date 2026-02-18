from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from family_finance_agent.domain.entities import InterpretedCommand, TelegramMessageContext


class CommandInterpreterPort(Protocol):
    async def interpret(self, context: TelegramMessageContext) -> InterpretedCommand:
        ...


class FinanceApiPort(Protocol):
    async def execute(
        self,
        action: str,
        payload: Mapping[str, Any],
        request_id: str,
    ) -> dict[str, Any]:
        ...

    async def close(self) -> None:
        ...


class ResponseRefinerPort(Protocol):
    async def refine(
        self,
        context: TelegramMessageContext,
        command: InterpretedCommand,
        api_response: Mapping[str, Any],
    ) -> str:
        ...
