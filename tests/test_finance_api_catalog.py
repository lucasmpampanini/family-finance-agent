import asyncio

import pytest

from family_finance_agent.infrastructure.finance_api.action_specs import ACTION_SPECS
from family_finance_agent.infrastructure.finance_api.client import FinanceApiClient
from family_finance_agent.shared.config import Settings


@pytest.fixture
def finance_client() -> FinanceApiClient:
    settings = Settings(
        TELEGRAM_BOT_TOKEN="dummy",
        FINANCE_API_BASE_URL="http://localhost:8000/api",
        FINANCE_API_EMAIL="john@example.com",
        FINANCE_API_PASSWORD="secret",
    )
    client = FinanceApiClient(settings)
    try:
        yield client
    finally:
        asyncio.run(client.close())


def test_action_specs_follow_documented_paths() -> None:
    assert ACTION_SPECS["get_balance"].path == "/api/finance/balance"
    assert ACTION_SPECS["list_transactions"].path == "/api/finance/transactions"
    assert ACTION_SPECS["create_transaction"].path == "/api/finance/transactions"
    assert ACTION_SPECS["create_family"].path == "/api/families/"
    assert ACTION_SPECS["update_user"].path == "/api/users/{user_id}"


def test_client_normalizes_base_url_when_api_suffix_is_present(finance_client: FinanceApiClient) -> None:
    assert finance_client._base_url == "http://localhost:8000"


def test_validate_payload_rejects_unsupported_fields(finance_client: FinanceApiClient) -> None:
    action = "create_transaction"
    route = ACTION_SPECS[action]
    payload = {
        "amount": 100,
        "type": "CREDIT",
        "description": "salario",
        "invalid_field": "x",
    }

    error = finance_client._validate_payload(action, route, payload)
    assert error is not None
    assert error["reason"] == "unsupported_fields"


def test_validate_payload_rejects_fields_for_actions_without_payload(
    finance_client: FinanceApiClient,
) -> None:
    action = "get_balance"
    route = ACTION_SPECS[action]

    error = finance_client._validate_payload(action, route, {"route": "/api/inventada"})
    assert error is not None
    assert error["reason"] == "unsupported_fields"


def test_resolve_path_removes_path_parameter(finance_client: FinanceApiClient) -> None:
    route = ACTION_SPECS["delete_transaction"]
    path, body = finance_client._resolve_path_and_payload(route, {"transaction_id": 99})

    assert path == "/api/finance/transactions/99"
    assert body == {}


def test_validate_payload_requires_path_id(finance_client: FinanceApiClient) -> None:
    action = "delete_transaction"
    route = ACTION_SPECS[action]

    error = finance_client._validate_payload(action, route, {})
    assert error is not None
    assert error["reason"] == "missing_required_fields"
    assert "transaction_id" in error["missing_fields"]


def test_execute_rejects_unmapped_action(finance_client: FinanceApiClient) -> None:
    result = asyncio.run(finance_client.execute("rota_inexistente", {}, request_id="req-1"))
    assert result["ok"] is False
    assert "Acao nao mapeada" in str(result["error"])


def test_validate_list_transactions_date_range_requires_both_dates(
    finance_client: FinanceApiClient,
) -> None:
    action = "list_transactions"
    route = ACTION_SPECS[action]

    error = finance_client._validate_payload(action, route, {"start_date": "2026-01-01"})
    assert error is not None
    assert error["reason"] == "invalid_date_range"


def test_apply_list_transaction_filters_by_type_and_month(finance_client: FinanceApiClient) -> None:
    response = {
        "ok": True,
        "status_code": 200,
        "data": {
            "transactions": [
                {
                    "id": 1,
                    "type": "DEBIT",
                    "amount": 10,
                    "created_at": "2026-01-10T03:00:00+00:00",
                },
                {
                    "id": 2,
                    "type": "CREDIT",
                    "amount": 20,
                    "created_at": "2026-01-11T03:00:00+00:00",
                },
                {
                    "id": 3,
                    "type": "DEBIT",
                    "amount": 30,
                    "created_at": "2026-02-11T03:00:00+00:00",
                },
            ],
            "total": 3,
        },
    }

    filtered = finance_client._apply_list_transactions_filters(
        response,
        {"type": "DEBIT", "month": 1, "year": 2026},
    )

    transactions = filtered["data"]["transactions"]
    assert len(transactions) == 1
    assert transactions[0]["id"] == 1
    assert filtered["data"]["total"] == 1


def test_normalize_payload_values_converts_dates(finance_client: FinanceApiClient) -> None:
    normalized = finance_client._normalize_payload_values({"start_date": "01/02/2026"})
    assert normalized["start_date"] == "2026-02-01"
