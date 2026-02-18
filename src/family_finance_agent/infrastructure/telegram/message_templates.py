from __future__ import annotations

from html import escape


def format_start_message() -> str:
    return (
        "<b>Family Finance Agent</b>\n"
        "Pronto para processar suas solicitacoes financeiras.\n\n"
        "<b>Exemplos:</b>\n"
        "- qual o saldo?\n"
        "- listar transacoes\n"
        "- registrar gasto 45 no mercado\n"
        "- food, 12.00, gasto"
    )


def format_processing_message(request_id: str) -> str:
    protocol = escape(request_id)
    return (
        "<b>Sua solicitacao foi recebida</b>\n"
        "Estou processando sua mensagem agora.\n\n"
        f"<b>Protocolo:</b> <code>{protocol}</code>"
    )


def format_unauthorized_message(request_id: str) -> str:
    protocol = escape(request_id)
    return (
        "<b>Acesso nao autorizado</b>\n"
        "Este chat nao esta autorizado para este bot.\n\n"
        f"<b>Protocolo:</b> <code>{protocol}</code>"
    )


def format_error_message(request_id: str) -> str:
    protocol = escape(request_id)
    return (
        "<b>Falha no processamento</b>\n"
        "Nao consegui concluir sua solicitacao agora.\n"
        "Tente novamente em instantes.\n\n"
        f"<b>Protocolo:</b> <code>{protocol}</code>"
    )


def format_response_message(response_text: str, request_id: str) -> str:
    protocol = escape(request_id)
    body = escape((response_text or "").strip() or "Sem conteudo de resposta.")

    return (
        "<b>Resultado</b>\n"
        f"{body}\n\n"
        f"<b>Protocolo:</b> <code>{protocol}</code>"
    )
