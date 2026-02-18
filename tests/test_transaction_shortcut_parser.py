from family_finance_agent.domain.entities import ApiAction
from family_finance_agent.infrastructure.agents.transaction_shortcut_parser import (
    try_parse_transaction_list_shortcut,
    try_parse_transaction_shortcut,
)


def test_parse_food_amount_gasto_shortcut() -> None:
    command = try_parse_transaction_shortcut("food, 12.00, gasto")

    assert command is not None
    assert command.action == ApiAction.CREATE_TRANSACTION
    assert command.payload["category"] == "FOOD"
    assert command.payload["amount"] == 12.0
    assert command.payload["type"] == "DEBIT"
    assert command.payload["description"] == "gasto"


def test_parse_shortcut_with_explicit_description() -> None:
    command = try_parse_transaction_shortcut("food, 12.00, gasto, almoco")

    assert command is not None
    assert command.payload["description"] == "almoco"


def test_parse_credit_shortcut() -> None:
    command = try_parse_transaction_shortcut("salario, 3500, entrada")

    assert command is not None
    assert command.payload["category"] == "SALARY"
    assert command.payload["type"] == "CREDIT"


def test_parse_returns_none_for_non_transaction_message() -> None:
    command = try_parse_transaction_shortcut("saldo")

    assert command is None


def test_parse_list_expenses_by_month() -> None:
    command = try_parse_transaction_list_shortcut("listar despesas de janeiro de 2026")

    assert command is not None
    assert command.action == ApiAction.LIST_TRANSACTIONS
    assert command.payload["type"] == "DEBIT"
    assert command.payload["month"] == 1
    assert command.payload["year"] == 2026


def test_parse_list_entries_by_date_range() -> None:
    command = try_parse_transaction_list_shortcut(
        "listar entradas de 01/01/2026 a 31/01/2026"
    )

    assert command is not None
    assert command.action == ApiAction.LIST_TRANSACTIONS
    assert command.payload["type"] == "CREDIT"
    assert command.payload["start_date"] == "2026-01-01"
    assert command.payload["end_date"] == "2026-01-31"
