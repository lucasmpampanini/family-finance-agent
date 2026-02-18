from __future__ import annotations

import asyncio
import logging
import uuid

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from family_finance_agent.application.use_cases.process_telegram_message import (
    ProcessTelegramMessageUseCase,
)
from family_finance_agent.domain.entities import TelegramMessageContext
from family_finance_agent.domain.ports import FinanceApiPort
from family_finance_agent.shared.audit import audit_log
from family_finance_agent.shared.config import Settings
from family_finance_agent.infrastructure.telegram.message_templates import (
    format_error_message,
    format_processing_message,
    format_response_message,
    format_start_message,
    format_unauthorized_message,
)

logger = logging.getLogger(__name__)


class TelegramPollingBot:
    def __init__(
        self,
        settings: Settings,
        use_case: ProcessTelegramMessageUseCase,
        finance_api: FinanceApiPort,
    ) -> None:
        self._settings = settings
        self._use_case = use_case
        self._finance_api = finance_api
        self._app = Application.builder().token(settings.telegram_bot_token).build()

        self._app.add_handler(CommandHandler("start", self._handle_start))
        self._app.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self._handle_text_message)
        )

    def run(self) -> None:
        try:
            self._app.run_polling(drop_pending_updates=True)
        finally:
            asyncio.run(self._finance_api.close())

    async def _handle_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if update.effective_chat is None:
            return

        if not self._is_allowed_chat(update.effective_chat.id):
            await update.effective_chat.send_message("Este chat nao esta autorizado para este bot.")
            return

        await update.effective_chat.send_message(
            format_start_message(),
            parse_mode=ParseMode.HTML,
        )

    async def _handle_text_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if update.effective_chat is None or update.effective_message is None:
            return

        chat_id = update.effective_chat.id
        request_id = str(uuid.uuid4())
        if not self._is_allowed_chat(chat_id):
            msg = format_unauthorized_message(request_id)
            await update.effective_chat.send_message(msg, parse_mode=ParseMode.HTML)
            audit_log(
                "telegram.message.unauthorized_chat",
                request_id,
                chat_id=chat_id,
                text=update.effective_message.text or "",
            )
            return

        user = update.effective_user
        msg = update.effective_message
        text = msg.text or ""

        use_case_context = TelegramMessageContext(
            request_id=request_id,
            chat_id=chat_id,
            user_id=user.id if user else None,
            username=user.username if user else None,
            text=text,
        )

        logger.info("Recebida mensagem do Telegram", extra={"chat_id": chat_id})
        audit_log(
            "telegram.message.received",
            request_id,
            chat_id=chat_id,
            user_id=use_case_context.user_id,
            username=use_case_context.username,
            text=text,
        )

        processing_msg = format_processing_message(request_id)
        await update.effective_chat.send_message(
            processing_msg,
            parse_mode=ParseMode.HTML,
        )
        audit_log(
            "telegram.message.processing_ack_sent",
            request_id,
            chat_id=chat_id,
            text=processing_msg,
        )

        try:
            response_text = await self._use_case.execute(use_case_context)
        except Exception as exc:  # pragma: no cover
            logger.exception("Falha inesperada ao processar mensagem")
            audit_log(
                "telegram.message.processing_failed",
                request_id,
                chat_id=chat_id,
                error=str(exc),
            )
            response_text = format_error_message(request_id)
            await update.effective_chat.send_message(response_text, parse_mode=ParseMode.HTML)
            audit_log(
                "telegram.message.response_sent",
                request_id,
                chat_id=chat_id,
                response=response_text,
            )
            return

        final_message = format_response_message(response_text, request_id)
        await update.effective_chat.send_message(
            final_message,
            parse_mode=ParseMode.HTML,
        )
        audit_log(
            "telegram.message.response_sent",
            request_id,
            chat_id=chat_id,
            response=final_message,
        )

    def _is_allowed_chat(self, chat_id: int) -> bool:
        allowed = self._settings.allowed_chat_ids
        if not allowed:
            return True
        return chat_id in allowed
