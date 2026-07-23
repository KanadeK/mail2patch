from __future__ import annotations


def may_open_admin_console(role: str) -> bool:
    return role == "admin"

