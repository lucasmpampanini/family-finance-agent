from family_finance_agent.infrastructure.telegram.message_templates import (
    format_processing_message,
    format_response_message,
)


def test_processing_message_contains_protocol_code() -> None:
    message = format_processing_message("abc-123")
    assert "<code>abc-123</code>" in message
    assert "<b>Protocolo:</b>" in message


def test_response_message_escapes_html() -> None:
    message = format_response_message("<b>saldo</b>", "id-1")
    assert "&lt;b&gt;saldo&lt;/b&gt;" in message
    assert "<code>id-1</code>" in message
