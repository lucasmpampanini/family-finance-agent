import pytest

from family_finance_agent.shared.json_utils import extract_json_object


def test_extract_json_from_plain_text() -> None:
    raw = '{"action":"get_balance","payload":{},"confidence":0.9,"reasoning":"ok"}'
    result = extract_json_object(raw)
    assert result["action"] == "get_balance"


def test_extract_json_from_markdown_block() -> None:
    raw = """```json
    {"action":"list_transactions","payload":{"limit":10},"confidence":0.8,"reasoning":"ok"}
    ```"""
    result = extract_json_object(raw)
    assert result["payload"]["limit"] == 10


def test_extract_json_raises_when_invalid() -> None:
    with pytest.raises(ValueError):
        extract_json_object("sem json")
