from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ApiAction(str, Enum):
    UNKNOWN = "unknown"
    REGISTER_USER = "register_user"
    LOGIN_USER = "login_user"
    GET_ME = "get_me"
    LIST_USERS = "list_users"
    GET_USER = "get_user"
    UPDATE_USER = "update_user"
    DELETE_USER = "delete_user"
    CREATE_FAMILY = "create_family"
    JOIN_FAMILY = "join_family"
    GET_MY_FAMILY = "get_my_family"
    UPDATE_MY_FAMILY = "update_my_family"
    DELETE_MY_FAMILY = "delete_my_family"
    LIST_FAMILY_MEMBERS = "list_family_members"
    UPDATE_FAMILY_MEMBER_ROLE = "update_family_member_role"
    GET_BALANCE = "get_balance"
    RECALCULATE_BALANCE = "recalculate_balance"
    LIST_TRANSACTIONS = "list_transactions"
    CREATE_TRANSACTION = "create_transaction"
    DELETE_TRANSACTION = "delete_transaction"
    LIST_MONTHLY_PROJECTIONS = "list_monthly_projections"
    LIST_MONTHLY_PROJECTIONS_RANGE = "list_monthly_projections_range"
    CREATE_MONTHLY_PROJECTION = "create_monthly_projection"
    DELETE_MONTHLY_PROJECTION = "delete_monthly_projection"
    LIST_RECURRING_TRANSACTIONS = "list_recurring_transactions"
    CREATE_RECURRING_TRANSACTION = "create_recurring_transaction"
    DELETE_RECURRING_TRANSACTION = "delete_recurring_transaction"


@dataclass(slots=True)
class InterpretedCommand:
    action: ApiAction
    payload: dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0
    reasoning: str = ""


@dataclass(slots=True)
class TelegramMessageContext:
    request_id: str
    chat_id: int
    user_id: int | None
    username: str | None
    text: str
