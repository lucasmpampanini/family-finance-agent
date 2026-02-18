from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from family_finance_agent.domain.entities import ApiAction, InterpretedCommand

AMOUNT_PATTERN = re.compile(r"(?<!\d)(\d+(?:[.,]\d{1,2})?)(?!\d)")
WORD_PATTERN = re.compile(r"[a-zA-Z]+")
DATE_RANGE_PATTERN = re.compile(
    r"(\d{1,4}[/-]\d{1,2}[/-]\d{1,4})\s*(?:a|ate|até|-)\s*(\d{1,4}[/-]\d{1,2}[/-]\d{1,4})",
    re.IGNORECASE,
)
NUMERIC_MONTH_YEAR_PATTERN = re.compile(r"\b(0?[1-9]|1[0-2])[/-](20\d{2})\b")
YEAR_PATTERN = re.compile(r"\b(20\d{2})\b")

CATEGORY_ALIASES = {
    "food": "FOOD",
    "comida": "FOOD",
    "mercado": "FOOD",
    "alimentacao": "FOOD",
    "restaurante": "FOOD",
    "lanchonete": "FOOD",
    "lanche": "FOOD",
    "transport": "TRANSPORT",
    "transporte": "TRANSPORT",
    "uber": "TRANSPORT",
    "combustivel": "TRANSPORT",
    "gasolina": "TRANSPORT",
    "health": "HEALTH",
    "saude": "HEALTH",
    "farmacia": "HEALTH",
    "medico": "HEALTH",
    "education": "EDUCATION",
    "educacao": "EDUCATION",
    "escola": "EDUCATION",
    "curso": "EDUCATION",
    "faculdade": "EDUCATION",
    "entertainment": "ENTERTAINMENT",
    "lazer": "ENTERTAINMENT",
    "cinema": "ENTERTAINMENT",
    "streaming": "ENTERTAINMENT",
    "utilities": "UTILITIES",
    "conta": "UTILITIES",
    "luz": "UTILITIES",
    "agua": "UTILITIES",
    "internet": "UTILITIES",
    "energia": "UTILITIES",
    "rent": "RENT",
    "aluguel": "RENT",
    "salary": "SALARY",
    "salario": "SALARY",
    "freelance": "FREELANCE",
    "freela": "FREELANCE",
    "investment": "INVESTMENT",
    "investimento": "INVESTMENT",
    "other": "OTHER",
    "outro": "OTHER",
    "outros": "OTHER",
}

DEBIT_HINTS = {
    "gasto",
    "gastos",
    "despesa",
    "despesas",
    "debito",
    "debitos",
    "debit",
    "saida",
    "saidas",
    "paguei",
    "pagar",
    "compra",
    "comprei",
    "gastei",
}

CREDIT_HINTS = {
    "receita",
    "receitas",
    "credito",
    "creditos",
    "credit",
    "entrada",
    "entradas",
    "ganho",
    "ganhei",
    "recebi",
    "salario",
    "freelance",
    "investimento",
}

CREDIT_CATEGORIES = {"SALARY", "FREELANCE", "INVESTMENT"}
MONTH_NAME_TO_NUMBER = {
    "janeiro": 1,
    "fevereiro": 2,
    "marco": 3,
    "abril": 4,
    "maio": 5,
    "junho": 6,
    "julho": 7,
    "agosto": 8,
    "setembro": 9,
    "outubro": 10,
    "novembro": 11,
    "dezembro": 12,
}
LIST_VERB_HINTS = {
    "listar",
    "liste",
    "mostrar",
    "mostra",
    "mostrar",
    "mostre",
    "ver",
    "exibir",
}
LIST_TOPIC_HINTS = {
    "transacao",
    "transacoes",
    "extrato",
    "historico",
    "movimentacao",
    "movimentacoes",
    "gastos",
    "despesas",
    "entradas",
    "receitas",
    "debitos",
    "creditos",
}



def try_parse_transaction_shortcut(text: str) -> InterpretedCommand | None:
    raw_text = text.strip()
    if not raw_text:
        return None

    normalized_text = _normalize(raw_text)
    raw_parts = [part.strip() for part in raw_text.split(",") if part.strip()]
    if not raw_parts:
        raw_parts = [raw_text]
    normalized_parts = [_normalize(part) for part in raw_parts]

    amount, amount_part_index = _find_amount(raw_parts, raw_text)
    if amount is None:
        return None

    category, category_part_index = _find_category(normalized_parts, normalized_text)
    tx_type, type_part_index, type_hint = _find_transaction_type(
        normalized_parts,
        normalized_text,
        category,
        raw_text,
    )

    if tx_type is None:
        return None

    description = _build_description(
        raw_parts=raw_parts,
        normalized_parts=normalized_parts,
        amount_part_index=amount_part_index,
        category_part_index=category_part_index,
        type_part_index=type_part_index,
        tx_type_hint=type_hint,
        tx_type=tx_type,
    )

    payload: dict[str, Any] = {
        "amount": amount,
        "type": tx_type,
        "description": description,
    }

    if category is not None:
        payload["category"] = category

    return InterpretedCommand(
        action=ApiAction.CREATE_TRANSACTION,
        payload=payload,
        confidence=0.98,
        reasoning="rule_based_transaction_shortcut",
    )



def try_parse_transaction_list_shortcut(text: str) -> InterpretedCommand | None:
    raw_text = text.strip()
    if not raw_text:
        return None

    normalized_text = _normalize(raw_text)
    words = set(_extract_words(normalized_text))

    has_list_intent = bool(words.intersection(LIST_VERB_HINTS)) or bool(
        words.intersection(LIST_TOPIC_HINTS)
    )
    has_type_hint = bool(words.intersection(DEBIT_HINTS.union(CREDIT_HINTS)))

    if not has_list_intent and not has_type_hint:
        return None

    payload: dict[str, Any] = {}

    tx_type = _infer_type_from_words(words)
    if tx_type is not None:
        payload["type"] = tx_type

    start_date, end_date = _extract_date_range(raw_text)
    if start_date is not None and end_date is not None:
        payload["start_date"] = start_date.isoformat()
        payload["end_date"] = end_date.isoformat()

    month, year = _extract_month_and_year(normalized_text)
    if month is not None:
        payload["month"] = month
    if year is not None:
        payload["year"] = year

    if "mes passado" in normalized_text:
        month, year = _previous_month_year()
        payload["month"] = month
        payload["year"] = year

    if "este mes" in normalized_text or "mes atual" in normalized_text or "nesse mes" in normalized_text:
        month, year = _current_month_year()
        payload["month"] = month
        payload["year"] = year

    if "month" in payload and "year" not in payload:
        _, current_year = _current_month_year()
        payload["year"] = current_year

    if not payload and has_list_intent:
        payload["limit"] = 100

    if not payload:
        return None

    return InterpretedCommand(
        action=ApiAction.LIST_TRANSACTIONS,
        payload=payload,
        confidence=0.95,
        reasoning="rule_based_transaction_list_shortcut",
    )



def _find_amount(parts: list[str], full_text: str) -> tuple[float | None, int | None]:
    for index, part in enumerate(parts):
        match = AMOUNT_PATTERN.search(part)
        if match:
            return _to_amount(match.group(1)), index

    match = AMOUNT_PATTERN.search(full_text)
    if not match:
        return None, None

    return _to_amount(match.group(1)), None



def _find_category(
    normalized_parts: list[str],
    normalized_text: str,
) -> tuple[str | None, int | None]:
    for index, part in enumerate(normalized_parts):
        if part in CATEGORY_ALIASES:
            return CATEGORY_ALIASES[part], index

    words = _extract_words(normalized_text)
    for word in words:
        mapped = CATEGORY_ALIASES.get(word)
        if mapped:
            return mapped, None

    return None, None



def _find_transaction_type(
    normalized_parts: list[str],
    normalized_text: str,
    category: str | None,
    raw_text: str,
) -> tuple[str | None, int | None, str | None]:
    for index, part in enumerate(normalized_parts):
        words = _extract_words(part)
        for word in words:
            if word in CREDIT_HINTS:
                return "CREDIT", index, word
            if word in DEBIT_HINTS:
                return "DEBIT", index, word

    words = _extract_words(normalized_text)
    for word in words:
        if word in CREDIT_HINTS:
            return "CREDIT", None, word
        if word in DEBIT_HINTS:
            return "DEBIT", None, word

    if category in CREDIT_CATEGORIES:
        return "CREDIT", None, None

    if category is not None:
        return "DEBIT", None, None

    if "," in raw_text:
        return "DEBIT", None, None

    return None, None, None



def _build_description(
    raw_parts: list[str],
    normalized_parts: list[str],
    amount_part_index: int | None,
    category_part_index: int | None,
    type_part_index: int | None,
    tx_type_hint: str | None,
    tx_type: str,
) -> str:
    candidates: list[str] = []

    for index, part in enumerate(raw_parts):
        normalized = normalized_parts[index]

        if amount_part_index is not None and index == amount_part_index:
            continue
        if category_part_index is not None and index == category_part_index and normalized in CATEGORY_ALIASES:
            continue
        if type_part_index is not None and index == type_part_index and _is_type_only_segment(normalized):
            continue

        cleaned = part.strip()
        if cleaned:
            candidates.append(cleaned)

    if candidates:
        return " | ".join(candidates)[:500]

    if tx_type_hint:
        return tx_type_hint[:500]

    if tx_type == "CREDIT":
        return "receita"

    return "gasto"



def _is_type_only_segment(normalized: str) -> bool:
    words = _extract_words(normalized)
    if not words:
        return False
    return all((word in DEBIT_HINTS or word in CREDIT_HINTS) for word in words)



def _infer_type_from_words(words: set[str]) -> str | None:
    if words.intersection(CREDIT_HINTS):
        return "CREDIT"
    if words.intersection(DEBIT_HINTS):
        return "DEBIT"
    return None



def _extract_date_range(raw_text: str) -> tuple[date | None, date | None]:
    match = DATE_RANGE_PATTERN.search(raw_text)
    if not match:
        return None, None

    start = _parse_date_token(match.group(1))
    end = _parse_date_token(match.group(2))
    if start is None or end is None:
        return None, None

    return start, end



def _extract_month_and_year(normalized_text: str) -> tuple[int | None, int | None]:
    numeric_match = NUMERIC_MONTH_YEAR_PATTERN.search(normalized_text)
    if numeric_match:
        return int(numeric_match.group(1)), int(numeric_match.group(2))

    words = _extract_words(normalized_text)
    found_month: int | None = None
    for word in words:
        month = MONTH_NAME_TO_NUMBER.get(word)
        if month is not None:
            found_month = month
            break

    if found_month is None:
        return None, None

    year_match = YEAR_PATTERN.search(normalized_text)
    year = int(year_match.group(1)) if year_match else None
    return found_month, year



def _current_month_year() -> tuple[int, int]:
    now = datetime.now(ZoneInfo("America/Sao_Paulo"))
    return now.month, now.year



def _previous_month_year() -> tuple[int, int]:
    month, year = _current_month_year()
    if month == 1:
        return 12, year - 1
    return month - 1, year



def _parse_date_token(raw: str) -> date | None:
    text = raw.strip()
    if not text:
        return None

    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    return None



def _to_amount(raw: str) -> float:
    return float(raw.replace(",", "."))



def _extract_words(text: str) -> list[str]:
    return [word.lower() for word in WORD_PATTERN.findall(text)]



def _normalize(text: str) -> str:
    lowered = text.strip().lower()
    normalized = unicodedata.normalize("NFD", lowered)
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
