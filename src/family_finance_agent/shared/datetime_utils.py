from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo


DEFAULT_TIMEZONE = "America/Sao_Paulo"


def localize_datetimes_in_data(value: Any, timezone_name: str) -> Any:
    if isinstance(value, dict):
        return {k: localize_datetimes_in_data(v, timezone_name) for k, v in value.items()}

    if isinstance(value, list):
        return [localize_datetimes_in_data(item, timezone_name) for item in value]

    if isinstance(value, tuple):
        return tuple(localize_datetimes_in_data(item, timezone_name) for item in value)

    if isinstance(value, str):
        localized = _convert_iso_datetime_string(value, timezone_name)
        return localized if localized is not None else value

    return value


def _convert_iso_datetime_string(raw: str, timezone_name: str) -> str | None:
    text = raw.strip()
    if "T" not in text:
        return None

    normalized = text
    if normalized.endswith("Z"):
        normalized = f"{normalized[:-1]}+00:00"

    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    tz = _safe_zoneinfo(timezone_name)
    local_dt = dt.astimezone(tz)
    return f"{local_dt.strftime('%d/%m/%Y %H:%M')} ({tz.key})"


def _safe_zoneinfo(timezone_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(timezone_name)
    except Exception:
        return ZoneInfo(DEFAULT_TIMEZONE)
