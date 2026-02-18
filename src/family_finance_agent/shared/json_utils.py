from __future__ import annotations

import json
import re
from typing import Any


_JSON_BLOCK = re.compile(r"```(?:json)?\\s*(.*?)\\s*```", re.DOTALL | re.IGNORECASE)


def extract_json_object(raw: str) -> dict[str, Any]:
    content = raw.strip()
    if not content:
        raise ValueError("Resposta vazia do agente")

    block = _JSON_BLOCK.search(content)
    if block:
        content = block.group(1).strip()

    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start == -1 or end == -1 or end < start:
            raise ValueError("Nao foi possivel encontrar JSON na resposta")
        value = json.loads(content[start : end + 1])

    if not isinstance(value, dict):
        raise ValueError("JSON retornado pelo agente nao e um objeto")

    return value
