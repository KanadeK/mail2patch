from __future__ import annotations

import hashlib
import json
from datetime import datetime

from mail2patch.domain.models import AuditEvent

GENESIS_HASH = "0" * 64


def _event_digest(
    *,
    sequence: int,
    timestamp: datetime,
    action: str,
    actor: str,
    case_id: str | None,
    proposal_id: str | None,
    details: dict[str, str],
    previous_hash: str,
) -> str:
    payload = {
        "action": action,
        "actor": actor,
        "case_id": case_id,
        "details": details,
        "previous_hash": previous_hash,
        "proposal_id": proposal_id,
        "sequence": sequence,
        "timestamp": timestamp.isoformat(),
    }
    serialized = json.dumps(
        payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    ).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


def make_audit_event(
    *,
    sequence: int,
    timestamp: datetime,
    action: str,
    actor: str,
    details: dict[str, str],
    case_id: str | None = None,
    proposal_id: str | None = None,
    previous_hash: str = GENESIS_HASH,
) -> AuditEvent:
    digest = _event_digest(
        sequence=sequence,
        timestamp=timestamp,
        action=action,
        actor=actor,
        case_id=case_id,
        proposal_id=proposal_id,
        details=details,
        previous_hash=previous_hash,
    )
    return AuditEvent(
        sequence=sequence,
        timestamp=timestamp,
        action=action,
        actor=actor,
        case_id=case_id,
        proposal_id=proposal_id,
        details=details,
        previous_hash=previous_hash,
        digest=digest,
    )


def verify_audit_chain(events: tuple[AuditEvent, ...]) -> tuple[str, ...]:
    problems: list[str] = []
    expected_previous = GENESIS_HASH
    for expected_sequence, event in enumerate(events, start=1):
        if event.sequence != expected_sequence:
            problems.append(
                f"event {event.sequence} sequence mismatch; expected {expected_sequence}"
            )
        if event.previous_hash != expected_previous:
            problems.append(f"event {event.sequence} previous hash mismatch")
        expected_digest = _event_digest(
            sequence=event.sequence,
            timestamp=event.timestamp,
            action=event.action,
            actor=event.actor,
            case_id=event.case_id,
            proposal_id=event.proposal_id,
            details=event.details,
            previous_hash=event.previous_hash,
        )
        if event.digest != expected_digest:
            problems.append(f"event {event.sequence} digest mismatch")
        expected_previous = event.digest
    return tuple(problems)
