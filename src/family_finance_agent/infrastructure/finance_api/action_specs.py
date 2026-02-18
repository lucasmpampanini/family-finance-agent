from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RouteSpec:
    method: str
    path: str
    auth_required: bool = True
    required_fields: tuple[str, ...] = ()
    allowed_fields: tuple[str, ...] = ()
    path_fields: tuple[str, ...] = ()


ACTION_SPECS: dict[str, RouteSpec] = {
    # Auth
    "register_user": RouteSpec(
        method="POST",
        path="/api/auth/register",
        auth_required=False,
        required_fields=("email", "username", "password", "first_name", "last_name"),
        allowed_fields=(
            "email",
            "username",
            "password",
            "first_name",
            "last_name",
            "family_code",
        ),
    ),
    "login_user": RouteSpec(
        method="POST",
        path="/api/auth/login",
        auth_required=False,
        required_fields=("email", "password"),
        allowed_fields=("email", "password"),
    ),
    "get_me": RouteSpec(method="GET", path="/api/auth/me"),

    # Users
    "list_users": RouteSpec(
        method="GET",
        path="/api/users/",
        allowed_fields=("skip", "limit"),
    ),
    "get_user": RouteSpec(
        method="GET",
        path="/api/users/{user_id}",
        required_fields=("user_id",),
        allowed_fields=("user_id",),
        path_fields=("user_id",),
    ),
    "update_user": RouteSpec(
        method="PUT",
        path="/api/users/{user_id}",
        required_fields=("user_id",),
        allowed_fields=(
            "user_id",
            "email",
            "username",
            "password",
            "first_name",
            "last_name",
            "is_active",
            "family_code",
        ),
        path_fields=("user_id",),
    ),
    "delete_user": RouteSpec(
        method="DELETE",
        path="/api/users/{user_id}",
        required_fields=("user_id",),
        allowed_fields=("user_id",),
        path_fields=("user_id",),
    ),

    # Families
    "create_family": RouteSpec(
        method="POST",
        path="/api/families/",
        required_fields=("name",),
        allowed_fields=("name",),
    ),
    "join_family": RouteSpec(
        method="POST",
        path="/api/families/join",
        required_fields=("code",),
        allowed_fields=("code",),
    ),
    "get_my_family": RouteSpec(method="GET", path="/api/families/me"),
    "update_my_family": RouteSpec(
        method="PUT",
        path="/api/families/me",
        required_fields=("name",),
        allowed_fields=("name",),
    ),
    "delete_my_family": RouteSpec(method="DELETE", path="/api/families/me"),
    "list_family_members": RouteSpec(method="GET", path="/api/families/members"),
    "update_family_member_role": RouteSpec(
        method="PUT",
        path="/api/families/members/{target_user_id}",
        required_fields=("target_user_id", "role"),
        allowed_fields=("target_user_id", "role"),
        path_fields=("target_user_id",),
    ),

    # Finance - Transactions
    "create_transaction": RouteSpec(
        method="POST",
        path="/api/finance/transactions",
        required_fields=("amount", "type", "description"),
        allowed_fields=("amount", "type", "description", "category"),
    ),
    "list_transactions": RouteSpec(
        method="GET",
        path="/api/finance/transactions",
        allowed_fields=(
            "limit",
            "month",
            "year",
            "start_date",
            "end_date",
            "type",
            "category",
        ),
    ),
    "delete_transaction": RouteSpec(
        method="DELETE",
        path="/api/finance/transactions/{transaction_id}",
        required_fields=("transaction_id",),
        allowed_fields=("transaction_id",),
        path_fields=("transaction_id",),
    ),

    # Finance - Balance
    "get_balance": RouteSpec(method="GET", path="/api/finance/balance"),
    "recalculate_balance": RouteSpec(
        method="POST",
        path="/api/finance/balance/recalculate",
    ),

    # Finance - Recurring
    "create_recurring_transaction": RouteSpec(
        method="POST",
        path="/api/finance/recurring-transactions",
        required_fields=("amount", "type", "description", "frequency", "execution_time"),
        allowed_fields=(
            "amount",
            "type",
            "description",
            "frequency",
            "execution_time",
            "category",
        ),
    ),
    "list_recurring_transactions": RouteSpec(
        method="GET",
        path="/api/finance/recurring-transactions",
        allowed_fields=("active_only",),
    ),
    "delete_recurring_transaction": RouteSpec(
        method="DELETE",
        path="/api/finance/recurring-transactions/{recurring_id}",
        required_fields=("recurring_id",),
        allowed_fields=("recurring_id",),
        path_fields=("recurring_id",),
    ),

    # Finance - Monthly projections
    "create_monthly_projection": RouteSpec(
        method="POST",
        path="/api/finance/monthly-projections",
        required_fields=("month", "year", "amount", "type", "description"),
        allowed_fields=("month", "year", "amount", "type", "description", "category"),
    ),
    "list_monthly_projections": RouteSpec(
        method="GET",
        path="/api/finance/monthly-projections",
        required_fields=("month", "year"),
        allowed_fields=("month", "year"),
    ),
    "list_monthly_projections_range": RouteSpec(
        method="GET",
        path="/api/finance/monthly-projections/range",
        allowed_fields=("start_month", "start_year", "end_month", "end_year"),
    ),
    "delete_monthly_projection": RouteSpec(
        method="DELETE",
        path="/api/finance/monthly-projections/{entry_id}",
        required_fields=("entry_id",),
        allowed_fields=("entry_id",),
        path_fields=("entry_id",),
    ),
}


def build_actions_prompt_block() -> str:
    lines = ["Acoes permitidas (nao invente novas):"]
    for action, spec in sorted(ACTION_SPECS.items()):
        lines.append(f"- {action}: {spec.method} {spec.path}")
    return "\\n".join(lines)
