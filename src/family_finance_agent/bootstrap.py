from __future__ import annotations

from family_finance_agent.application.use_cases.process_telegram_message import (
    ProcessTelegramMessageUseCase,
)
from family_finance_agent.infrastructure.agents.agno_interpreter import AgnoInterpreter
from family_finance_agent.infrastructure.agents.agno_refiner import AgnoRefiner
from family_finance_agent.infrastructure.finance_api.client import FinanceApiClient
from family_finance_agent.infrastructure.telegram.bot import TelegramPollingBot
from family_finance_agent.shared.config import Settings
from family_finance_agent.shared.llm_provider import configure_llm_provider


def build_bot(settings: Settings) -> TelegramPollingBot:
    configure_llm_provider(settings)

    interpreter = AgnoInterpreter(settings)
    refiner = AgnoRefiner(settings)
    finance_api = FinanceApiClient(settings)

    use_case = ProcessTelegramMessageUseCase(
        interpreter=interpreter,
        finance_api=finance_api,
        refiner=refiner,
    )

    return TelegramPollingBot(
        settings=settings,
        use_case=use_case,
        finance_api=finance_api,
    )
