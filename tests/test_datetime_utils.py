from family_finance_agent.shared.datetime_utils import localize_datetimes_in_data


def test_localize_datetime_to_sao_paulo() -> None:
    data = {"updated_at": "2026-02-17T22:42:00+00:00"}

    localized = localize_datetimes_in_data(data, "America/Sao_Paulo")

    assert localized["updated_at"].startswith("17/02/2026 19:42")
    assert "America/Sao_Paulo" in localized["updated_at"]


def test_localize_nested_datetimes() -> None:
    data = {
        "data": {
            "items": [
                {"created_at": "2026-02-17T00:00:00Z"},
                {"description": "ok"},
            ]
        }
    }

    localized = localize_datetimes_in_data(data, "America/Sao_Paulo")

    first_date = localized["data"]["items"][0]["created_at"]
    assert "America/Sao_Paulo" in first_date
    assert localized["data"]["items"][1]["description"] == "ok"
