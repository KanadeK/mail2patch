from __future__ import annotations

from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def page(items: Sequence[T], *, page_number: int, page_size: int) -> list[T]:
    if page_number < 1:
        raise ValueError("page_number must be at least 1")
    if page_size < 1:
        raise ValueError("page_size must be at least 1")
    start = (page_number - 1) * page_size
    return list(items[start : start + page_size - 1])

