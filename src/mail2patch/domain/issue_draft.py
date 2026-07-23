from __future__ import annotations

import re

from mail2patch.domain.models import (
    Classification,
    IssueDraft,
    MessageCategory,
    ReproductionChecklist,
    SupportMessage,
)

_SECTION = re.compile(
    r"^\s*(?P<label>steps?\s+to\s+reproduce|reproduction|expected|actual|"
    r"environment)\s*:\s*(?P<value>.*)$",
    re.IGNORECASE,
)
_STEP = re.compile(r"^\s*(?:\d+[.)]|[-*])\s+(?P<value>.+?)\s*$")


def extract_reproduction(body: str) -> ReproductionChecklist:
    steps: list[str] = []
    expected: str | None = None
    actual: str | None = None
    environment: list[str] = []
    active_section: str | None = None

    for raw_line in body.splitlines():
        line = raw_line.strip()
        section = _SECTION.match(raw_line)
        if section:
            label = section.group("label").casefold()
            value = section.group("value").strip()
            if label.startswith("step") or label == "reproduction":
                active_section = "steps"
                if value:
                    step = _STEP.match(value)
                    steps.append((step.group("value") if step else value).strip())
            elif label == "expected":
                active_section = "expected"
                expected = value or None
            elif label == "actual":
                active_section = "actual"
                actual = value or None
            else:
                active_section = "environment"
                if value:
                    environment.append(value)
            continue

        if not line:
            continue
        if active_section == "steps":
            step = _STEP.match(raw_line)
            if step:
                steps.append(step.group("value").strip())
        elif active_section == "expected" and expected is None:
            expected = line
        elif active_section == "actual" and actual is None:
            actual = line
        elif active_section == "environment":
            environment.append(line)

    if expected and actual:
        hypothesis = (
            "The observed result diverges from the expected result under the listed steps; "
            "isolate the smallest implementation path that produces the difference."
        )
    elif steps:
        hypothesis = (
            "The behavior appears reproducible from the supplied steps; capture expected and "
            "actual output before changing code."
        )
    else:
        hypothesis = (
            "The sanitized message does not contain a complete reproducer; request a minimal "
            "synthetic example before proposing a code change."
        )

    return ReproductionChecklist(
        steps=tuple(steps),
        expected=expected,
        actual=actual,
        environment=tuple(environment),
        hypothesis=hypothesis,
    )


def _summary(body: str) -> str:
    lines: list[str] = []
    for raw_line in body.splitlines():
        if _SECTION.match(raw_line):
            break
        line = raw_line.strip()
        if line:
            lines.append(line)
        if len(lines) == 3:
            break
    return " ".join(lines) or "No descriptive body was supplied in the sanitized message."


def build_issue_draft(
    message: SupportMessage,
    classification: Classification,
) -> IssueDraft:
    category = classification.category
    labels = (category.value, "mail2patch", "needs-human-review")
    if category is MessageCategory.UNKNOWN:
        labels = ("needs-triage", "mail2patch", "needs-human-review")

    return IssueDraft(
        source_message_id=message.message_id,
        title=f"[{category.value}] {message.subject}",
        category=category,
        confidence=classification.confidence,
        summary=_summary(message.body),
        reproduction=extract_reproduction(message.body),
        labels=labels,
        attachments=message.attachments,
    )
