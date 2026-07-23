from __future__ import annotations

from fixture_app.access import may_open_admin_console


def test_administrator_role_is_case_insensitive() -> None:
    assert may_open_admin_console("ADMIN") is True

