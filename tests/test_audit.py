from family_finance_agent.shared.audit import _sanitize


def test_sanitize_truncates_large_strings() -> None:
    value = "x" * 5001
    sanitized = _sanitize(value, depth=0)
    assert isinstance(sanitized, str)
    assert "truncated" in sanitized


def test_sanitize_limits_collection_size() -> None:
    many_items = list(range(60))
    sanitized = _sanitize(many_items, depth=0)
    assert isinstance(sanitized, list)
    assert len(sanitized) == 51
    assert str(sanitized[-1]).startswith("<truncated_items:")
