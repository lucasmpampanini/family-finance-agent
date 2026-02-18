from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date, datetime
from typing import Any

import httpx

from family_finance_agent.shared.audit import audit_log
from family_finance_agent.shared.config import Settings

from .action_specs import ACTION_SPECS, RouteSpec

TRANSACTION_TYPES = {"CREDIT", "DEBIT"}
TRANSACTION_CATEGORIES = {
    "SALARY",
    "FREELANCE",
    "INVESTMENT",
    "FOOD",
    "TRANSPORT",
    "HEALTH",
    "EDUCATION",
    "ENTERTAINMENT",
    "UTILITIES",
    "RENT",
    "OTHER",
}
RECURRING_FREQUENCIES = {"DAILY", "WEEKLY", "MONTHLY"}
FAMILY_ROLES = {"ADMIN", "MEMBER"}
TIME_HHMM_PATTERN = re.compile(r"^([0-1]?[0-9]|2[0-3]):[0-5][0-9]$")


class FinanceApiClient:
    def __init__(self, settings: Settings) -> None:
        self._base_url = self._normalize_base_url(settings.finance_api_base_url)
        self._email = settings.finance_api_email
        self._password = settings.finance_api_password
        self._client = httpx.AsyncClient(timeout=settings.finance_api_timeout_seconds)
        self._access_token: str | None = None

    async def execute(
        self,
        action: str,
        payload: Mapping[str, Any],
        request_id: str,
    ) -> dict[str, Any]:
        route = ACTION_SPECS.get(action)
        payload_data = self._normalize_payload_values(dict(payload))

        if route is None:
            audit_log(
                "api.route_not_found",
                request_id,
                action=action,
                payload=payload_data,
            )
            return {
                "ok": False,
                "error": f"Acao nao mapeada: {action}",
                "hint": "Use apenas actions definidas em infrastructure/finance_api/action_specs.py",
            }

        validation_error = self._validate_payload(action, route, payload_data)
        if validation_error:
            audit_log(
                "api.payload_invalid",
                request_id,
                action=action,
                payload=payload_data,
                details=validation_error,
            )
            return {
                "ok": False,
                "error": "payload_invalido",
                "details": validation_error,
            }

        try:
            resolved_path, request_payload = self._resolve_path_and_payload(route, payload_data)
        except ValueError as exc:
            audit_log(
                "api.path_resolution_failed",
                request_id,
                action=action,
                payload=payload_data,
                error=str(exc),
            )
            return {
                "ok": False,
                "error": str(exc),
            }

        api_request_payload = dict(request_payload)
        list_tx_filters: dict[str, Any] = {}
        if action == "list_transactions":
            api_request_payload, list_tx_filters = self._prepare_list_transactions_request(
                request_payload
            )

        response = await self._request(
            route=route,
            path=resolved_path,
            payload=api_request_payload,
            retry_on_unauthorized=True,
            request_id=request_id,
            action=action,
        )
        normalized = self._normalize_response(response)
        if action == "list_transactions":
            normalized = self._apply_list_transactions_filters(normalized, list_tx_filters)

        if action == "login_user" and normalized.get("ok"):
            data = normalized.get("data")
            if isinstance(data, dict):
                token = data.get("access_token")
                if isinstance(token, str) and token.strip():
                    self._access_token = token

        audit_log(
            "api.call.completed",
            request_id,
            action=action,
            method=route.method,
            path=resolved_path,
            payload=api_request_payload,
            local_filters_applied=list_tx_filters,
            response=normalized,
        )
        return normalized

    async def close(self) -> None:
        await self._client.aclose()

    async def _request(
        self,
        route: RouteSpec,
        path: str,
        payload: dict[str, Any],
        retry_on_unauthorized: bool,
        request_id: str,
        action: str,
    ) -> httpx.Response:
        headers: dict[str, str] = {}
        if route.auth_required:
            token = await self._get_access_token(request_id=request_id)
            headers["Authorization"] = f"Bearer {token}"

        url = f"{self._base_url}{path}"
        kwargs: dict[str, Any] = {"headers": headers}
        method = route.method.upper()

        if method == "GET":
            kwargs["params"] = payload
        elif method in {"POST", "PUT", "PATCH"}:
            kwargs["json"] = payload
        elif method == "DELETE" and payload:
            kwargs["params"] = payload

        audit_log(
            "api.call.started",
            request_id,
            action=action,
            method=route.method,
            path=path,
            payload=payload,
        )
        try:
            response = await self._client.request(route.method, url, **kwargs)
        except Exception as exc:
            audit_log(
                "api.call.exception",
                request_id,
                action=action,
                method=route.method,
                path=path,
                error=str(exc),
            )
            raise

        if response.status_code == 401 and route.auth_required and retry_on_unauthorized:
            audit_log(
                "api.call.unauthorized_retry",
                request_id,
                action=action,
                method=route.method,
                path=path,
            )
            await self._login(force=True, request_id=request_id)
            return await self._request(
                route=route,
                path=path,
                payload=payload,
                retry_on_unauthorized=False,
                request_id=request_id,
                action=action,
            )

        return response

    async def _get_access_token(self, request_id: str) -> str:
        if self._access_token:
            return self._access_token
        return await self._login(force=False, request_id=request_id)

    async def _login(self, force: bool, request_id: str) -> str:
        if self._access_token and not force:
            return self._access_token

        url = f"{self._base_url}/api/auth/login"
        audit_log("api.auth.login.started", request_id, path="/api/auth/login")
        response = await self._client.post(
            url,
            json={"email": self._email, "password": self._password},
        )

        if response.is_error:
            audit_log(
                "api.auth.login.failed",
                request_id,
                status_code=response.status_code,
                body=response.text,
            )
            raise RuntimeError(
                f"Falha no login da API ({response.status_code}): {response.text}"
            )

        body = response.json()
        token = body.get("access_token")
        if not token:
            audit_log("api.auth.login.missing_token", request_id, body=body)
            raise RuntimeError("Login retornou sem access_token")

        self._access_token = token
        audit_log("api.auth.login.completed", request_id, status_code=response.status_code)
        return token

    @staticmethod
    def _resolve_path_and_payload(route: RouteSpec, payload: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        path = route.path
        request_payload = dict(payload)

        for field in route.path_fields:
            if field not in request_payload:
                raise ValueError(f"Campo obrigatorio ausente para path: {field}")
            raw_value = request_payload.pop(field)
            if raw_value is None or str(raw_value).strip() == "":
                raise ValueError(f"Campo de path invalido: {field}")
            path = path.replace(f"{{{field}}}", str(raw_value))

        return path, request_payload

    def _validate_payload(
        self,
        action: str,
        route: RouteSpec,
        payload: dict[str, Any],
    ) -> dict[str, Any] | None:
        missing = [field for field in route.required_fields if field not in payload]
        if missing:
            return {
                "reason": "missing_required_fields",
                "missing_fields": missing,
            }

        if route.allowed_fields:
            extra_fields = sorted(set(payload) - set(route.allowed_fields))
            if extra_fields:
                return {
                    "reason": "unsupported_fields",
                    "unsupported_fields": extra_fields,
                    "allowed_fields": list(route.allowed_fields),
                }
        elif payload:
            return {
                "reason": "unsupported_fields",
                "unsupported_fields": sorted(payload.keys()),
                "allowed_fields": [],
            }

        if action == "update_user":
            editable_fields = {
                "email",
                "username",
                "password",
                "first_name",
                "last_name",
                "is_active",
                "family_code",
            }
            if not any(field in payload for field in editable_fields):
                return {
                    "reason": "empty_update",
                    "details": "Envie ao menos um campo para atualizar o usuario",
                }

        if action in {"create_transaction", "create_monthly_projection", "create_recurring_transaction"}:
            if not self._is_positive_number(payload.get("amount")):
                return {
                    "reason": "invalid_amount",
                    "details": "amount deve ser um numero positivo",
                }

        if action in {"create_transaction", "create_monthly_projection", "create_recurring_transaction"}:
            tx_type = str(payload.get("type", "")).upper()
            if tx_type not in TRANSACTION_TYPES:
                return {
                    "reason": "invalid_type",
                    "allowed": sorted(TRANSACTION_TYPES),
                }

        if "category" in payload and payload["category"] is not None:
            category = str(payload["category"]).upper()
            if category not in TRANSACTION_CATEGORIES:
                return {
                    "reason": "invalid_category",
                    "allowed": sorted(TRANSACTION_CATEGORIES),
                }

        if action == "list_transactions":
            if "type" in payload:
                tx_type = str(payload.get("type", "")).upper()
                if tx_type not in TRANSACTION_TYPES:
                    return {
                        "reason": "invalid_type",
                        "allowed": sorted(TRANSACTION_TYPES),
                    }

            if "month" in payload:
                month = payload.get("month")
                if not self._is_integer(month) or not (1 <= int(month) <= 12):
                    return {
                        "reason": "invalid_month",
                        "details": "month deve ser inteiro entre 1 e 12",
                    }

            if "year" in payload:
                year = payload.get("year")
                if not self._is_integer(year) or not (2000 <= int(year) <= 2100):
                    return {
                        "reason": "invalid_year",
                        "details": "year deve ser inteiro entre 2000 e 2100",
                    }

            start_date = payload.get("start_date")
            end_date = payload.get("end_date")
            if (start_date is None) != (end_date is None):
                return {
                    "reason": "invalid_date_range",
                    "details": "Informe start_date e end_date juntos",
                }

            if start_date is not None and end_date is not None:
                parsed_start = self._parse_date_string(str(start_date))
                parsed_end = self._parse_date_string(str(end_date))
                if parsed_start is None or parsed_end is None:
                    return {
                        "reason": "invalid_date_format",
                        "details": "Use datas no formato YYYY-MM-DD ou DD/MM/YYYY",
                    }
                if parsed_start > parsed_end:
                    return {
                        "reason": "invalid_date_range",
                        "details": "start_date deve ser menor ou igual a end_date",
                    }

        if action == "create_recurring_transaction":
            frequency = str(payload.get("frequency", "")).upper()
            if frequency not in RECURRING_FREQUENCIES:
                return {
                    "reason": "invalid_frequency",
                    "allowed": sorted(RECURRING_FREQUENCIES),
                }

            execution_time = str(payload.get("execution_time", ""))
            if not TIME_HHMM_PATTERN.match(execution_time):
                return {
                    "reason": "invalid_execution_time",
                    "details": "execution_time deve estar no formato HH:MM",
                }

        if action == "update_family_member_role":
            role = str(payload.get("role", "")).upper()
            if role not in FAMILY_ROLES:
                return {
                    "reason": "invalid_role",
                    "allowed": sorted(FAMILY_ROLES),
                }

        if action in {"create_monthly_projection", "list_monthly_projections"}:
            month = payload.get("month")
            year = payload.get("year")
            if month is None or not self._is_integer(month) or not (1 <= int(month) <= 12):
                return {
                    "reason": "invalid_month",
                    "details": "month deve ser inteiro entre 1 e 12",
                }
            if year is None or not self._is_integer(year) or not (2000 <= int(year) <= 2100):
                return {
                    "reason": "invalid_year",
                    "details": "year deve ser inteiro entre 2000 e 2100",
                }

        return None

    @staticmethod
    def _is_integer(value: Any) -> bool:
        if isinstance(value, bool):
            return False
        if isinstance(value, int):
            return True
        if isinstance(value, str) and value.strip().isdigit():
            return True
        return False

    @staticmethod
    def _is_positive_number(value: Any) -> bool:
        if isinstance(value, bool):
            return False
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return False
        return numeric > 0

    @staticmethod
    def _normalize_base_url(base_url: str) -> str:
        normalized = base_url.rstrip("/")
        if normalized.endswith("/api"):
            return normalized[:-4]
        return normalized

    @staticmethod
    def _normalize_response(response: httpx.Response) -> dict[str, Any]:
        content_type = response.headers.get("content-type", "")
        body: Any

        if "application/json" in content_type:
            body = response.json()
        else:
            body = response.text

        if response.is_error:
            if isinstance(body, dict):
                detail = body.get("detail") or body
            else:
                detail = body

            return {
                "ok": False,
                "status_code": response.status_code,
                "error": detail,
            }

        return {
            "ok": True,
            "status_code": response.status_code,
            "data": body,
        }

    @staticmethod
    def _prepare_list_transactions_request(
        payload: dict[str, Any],
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        api_payload: dict[str, Any] = {}
        if "limit" in payload:
            api_payload["limit"] = payload["limit"]

        local_filters: dict[str, Any] = {}
        for key in ("month", "year", "start_date", "end_date", "type", "category"):
            if key not in payload:
                continue
            value = payload.get(key)
            if value is None:
                continue
            local_filters[key] = value

        return api_payload, local_filters

    def _apply_list_transactions_filters(
        self,
        normalized: dict[str, Any],
        filters: dict[str, Any],
    ) -> dict[str, Any]:
        if not filters:
            return normalized

        if not normalized.get("ok"):
            return normalized

        data = normalized.get("data")
        if not isinstance(data, dict):
            return normalized

        raw_transactions = data.get("transactions")
        if not isinstance(raw_transactions, list):
            return normalized

        filtered_transactions = [
            tx
            for tx in raw_transactions
            if isinstance(tx, dict) and self._transaction_matches_filters(tx, filters)
        ]

        updated_data = dict(data)
        updated_data["transactions"] = filtered_transactions
        updated_data["total"] = len(filtered_transactions)

        updated_response = dict(normalized)
        updated_response["data"] = updated_data
        return updated_response

    def _transaction_matches_filters(self, tx: dict[str, Any], filters: dict[str, Any]) -> bool:
        tx_type_filter = filters.get("type")
        if tx_type_filter is not None:
            tx_type = str(tx.get("type", "")).upper()
            if tx_type != str(tx_type_filter).upper():
                return False

        category_filter = filters.get("category")
        if category_filter is not None:
            tx_category = tx.get("category")
            if tx_category is None:
                return False
            if str(tx_category).upper() != str(category_filter).upper():
                return False

        tx_date = self._extract_transaction_date(tx.get("created_at"))
        if tx_date is None and any(
            key in filters for key in ("month", "year", "start_date", "end_date")
        ):
            return False

        if "month" in filters and tx_date is not None:
            if tx_date.month != int(filters["month"]):
                return False

        if "year" in filters and tx_date is not None:
            if tx_date.year != int(filters["year"]):
                return False

        if "start_date" in filters and "end_date" in filters and tx_date is not None:
            start_date = self._parse_date_string(str(filters["start_date"]))
            end_date = self._parse_date_string(str(filters["end_date"]))
            if start_date is None or end_date is None:
                return False
            if not (start_date <= tx_date <= end_date):
                return False

        return True

    def _extract_transaction_date(self, raw: Any) -> date | None:
        if not isinstance(raw, str):
            return None

        text = raw.strip()
        if not text:
            return None

        normalized = text[:-1] + "+00:00" if text.endswith("Z") else text
        try:
            parsed = datetime.fromisoformat(normalized)
        except ValueError:
            return None

        return parsed.date()

    @staticmethod
    def _parse_date_string(raw: str) -> date | None:
        text = raw.strip()
        if not text:
            return None

        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
            try:
                return datetime.strptime(text, fmt).date()
            except ValueError:
                continue

        return None

    @staticmethod
    def _normalize_payload_values(payload: dict[str, Any]) -> dict[str, Any]:
        normalized = dict(payload)

        upper_fields = {"type", "category", "frequency", "role"}
        for key in upper_fields:
            value = normalized.get(key)
            if isinstance(value, str):
                normalized[key] = value.upper()

        bool_fields = {"active_only", "is_active"}
        for key in bool_fields:
            value = normalized.get(key)
            if isinstance(value, str):
                lowered = value.strip().lower()
                if lowered in {"true", "1", "yes"}:
                    normalized[key] = True
                elif lowered in {"false", "0", "no"}:
                    normalized[key] = False

        int_fields = {
            "user_id",
            "target_user_id",
            "transaction_id",
            "recurring_id",
            "entry_id",
            "month",
            "year",
            "limit",
            "skip",
            "start_month",
            "start_year",
            "end_month",
            "end_year",
        }
        for key in int_fields:
            value = normalized.get(key)
            if isinstance(value, str) and value.strip().isdigit():
                normalized[key] = int(value.strip())

        for key in ("start_date", "end_date"):
            value = normalized.get(key)
            if not isinstance(value, str):
                continue
            parsed = FinanceApiClient._parse_date_string(value)
            if parsed is not None:
                normalized[key] = parsed.isoformat()

        return normalized
