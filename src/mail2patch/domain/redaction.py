from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass

from mail2patch.domain.models import RedactionFinding, RedactionResult


@dataclass(frozen=True)
class _Pattern:
    kind: str
    regex: re.Pattern[str]
    value_group: str | int = 0
    prefix_group: str | None = None


_PATTERNS = (
    _Pattern(
        "SECRET",
        re.compile(
            r"(?i)(?P<prefix>\b(?:api[_-]?key|token|password|passwd|secret)"
            r"\s*[:=]\s*)[\"']?(?P<value>[^\s\"'`,;]{4,})"
        ),
        value_group="value",
        prefix_group="prefix",
    ),
    _Pattern(
        "TOKEN",
        re.compile(r"(?i)(?P<prefix>\bBearer\s+)(?P<value>[A-Za-z0-9._~+/=-]{8,})"),
        value_group="value",
        prefix_group="prefix",
    ),
    _Pattern("PATH", re.compile(r"(?i)\b[A-Z]:\\Users\\[^\\\s]+")),
    _Pattern("PATH", re.compile(r"(?<![\w/])/home/[^/\s]+")),
    _Pattern(
        "EMAIL",
        re.compile(r"(?i)(?<![\w.+-])[\w.+-]+@(?:[\w-]+\.)+[A-Z]{2,63}(?![\w-])"),
    ),
    _Pattern(
        "IPV4",
        re.compile(
            r"(?<!\d)(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}"
            r"(?:25[0-5]|2[0-4]\d|1?\d?\d)(?!\d)"
        ),
    ),
    _Pattern("PHONE", re.compile(r"(?<!\w)\+?\d(?:[\d ().-]{8,}\d)(?!\w)")),
)


class Redactor:
    """Deterministic local redaction with stable markers per unique value."""

    def __init__(self) -> None:
        self._markers: dict[tuple[str, str], str] = {}
        self._kind_counts: Counter[str] = Counter()
        self._occurrences: Counter[str] = Counter()

    def redact(self, text: str) -> RedactionResult:
        self._reset()
        redacted = self._redact_text(text)
        return RedactionResult(text=redacted, findings=self._findings())

    def redact_fields(
        self, fields: Mapping[str, str]
    ) -> tuple[dict[str, str], tuple[RedactionFinding, ...]]:
        self._reset()
        redacted = {name: self._redact_text(value) for name, value in fields.items()}
        return redacted, self._findings()

    def _reset(self) -> None:
        self._markers.clear()
        self._kind_counts.clear()
        self._occurrences.clear()

    def _marker(self, kind: str, value: str) -> str:
        key = (kind, value.casefold() if kind == "EMAIL" else value)
        marker = self._markers.get(key)
        if marker is None:
            self._kind_counts[kind] += 1
            marker = f"[REDACTED_{kind}_{self._kind_counts[kind]}]"
            self._markers[key] = marker
        self._occurrences[marker] += 1
        return marker

    def _redact_text(self, text: str) -> str:
        result = text
        for spec in _PATTERNS:

            def replace(match: re.Match[str], pattern: _Pattern = spec) -> str:
                value = match.group(pattern.value_group)
                marker = self._marker(pattern.kind, value)
                if pattern.prefix_group is None:
                    return marker
                return f"{match.group(pattern.prefix_group)}{marker}"

            result = spec.regex.sub(replace, result)
        return result

    def _findings(self) -> tuple[RedactionFinding, ...]:
        ordered = sorted(
            (
                RedactionFinding(
                    kind=marker.removeprefix("[REDACTED_").rsplit("_", 1)[0],
                    marker=marker,
                    occurrences=count,
                )
                for marker, count in self._occurrences.items()
            ),
            key=lambda finding: finding.marker,
        )
        return tuple(ordered)
