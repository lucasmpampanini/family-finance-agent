from __future__ import annotations

import json
import logging
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from typing import Any

AUDIT_LOGGER_NAME = "family_finance_agent.audit"
_MAX_STR_LEN = 4000
_MAX_ITEMS = 50
_MAX_DEPTH = 5


def audit_log(event: str, request_id: str, **data: Any) -> None:
    payload: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "request_id": request_id,
    }

    for key, value in data.items():
        payload[key] = _sanitize(value, depth=0)

    logging.getLogger(AUDIT_LOGGER_NAME).info(json.dumps(payload, ensure_ascii=True))


def _sanitize(value: Any, depth: int) -> Any:
    if depth >= _MAX_DEPTH:
        return "<max_depth_reached>"

    if value is None or isinstance(value, (bool, int, float)):
        return value

    if isinstance(value, str):
        if len(value) <= _MAX_STR_LEN:
            return value
        return f"{value[:_MAX_STR_LEN]}...(truncated:{len(value) - _MAX_STR_LEN})"

    if isinstance(value, Mapping):
        result: dict[str, Any] = {}
        for index, (k, v) in enumerate(value.items()):
            if index >= _MAX_ITEMS:
                result["__truncated_items__"] = len(value) - _MAX_ITEMS
                break
            result[str(k)] = _sanitize(v, depth + 1)
        return result

    if isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray, str)):
        items = list(value)
        result = [_sanitize(item, depth + 1) for item in items[:_MAX_ITEMS]]
        if len(items) > _MAX_ITEMS:
            result.append(f"<truncated_items:{len(items) - _MAX_ITEMS}>")
        return result

    return str(value)
