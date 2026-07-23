from __future__ import annotations

from fixture_app.pagination import page


def test_second_page_contains_the_full_window() -> None:
    items = ["alpha", "bravo", "charlie", "delta", "echo"]

    assert page(items, page_number=2, page_size=2) == ["charlie", "delta"]

