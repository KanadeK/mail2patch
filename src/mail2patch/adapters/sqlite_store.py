from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from mail2patch.domain.audit import GENESIS_HASH, make_audit_event
from mail2patch.domain.models import AuditEvent, CaseRecord, PatchProposal


class StoreError(RuntimeError):
    """Base persistence error."""


class RecordNotFoundError(StoreError):
    """Raised when a requested case or proposal is absent."""


class RecordConflictError(StoreError):
    """Raised when a stable identifier is already present."""


class SQLiteStore:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path.expanduser().resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS cases (
                    case_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS proposals (
                    proposal_id TEXT PRIMARY KEY,
                    case_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    FOREIGN KEY(case_id) REFERENCES cases(case_id)
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    sequence INTEGER PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                """
            )

    def save_case(self, record: CaseRecord) -> None:
        try:
            with self._connection() as connection:
                connection.execute(
                    "INSERT INTO cases(case_id, payload) VALUES (?, ?)",
                    (record.case_id, record.model_dump_json()),
                )
        except sqlite3.IntegrityError as error:
            raise RecordConflictError(f"case already exists: {record.case_id}") from error

    def get_case(self, case_id: str) -> CaseRecord:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT payload FROM cases WHERE case_id = ?", (case_id,)
            ).fetchone()
        if row is None:
            raise RecordNotFoundError(f"case not found: {case_id}")
        return CaseRecord.model_validate_json(row[0])

    def list_cases(self) -> tuple[CaseRecord, ...]:
        with self._connection() as connection:
            rows = connection.execute("SELECT payload FROM cases ORDER BY case_id").fetchall()
        return tuple(CaseRecord.model_validate_json(row[0]) for row in rows)

    def save_proposal(self, proposal: PatchProposal) -> None:
        try:
            with self._connection() as connection:
                connection.execute(
                    "INSERT INTO proposals(proposal_id, case_id, payload) VALUES (?, ?, ?)",
                    (
                        proposal.proposal_id,
                        proposal.case_id,
                        proposal.model_dump_json(),
                    ),
                )
        except sqlite3.IntegrityError as error:
            raise RecordConflictError(f"proposal already exists: {proposal.proposal_id}") from error

    def update_proposal(self, proposal: PatchProposal) -> None:
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE proposals SET payload = ? WHERE proposal_id = ?",
                (proposal.model_dump_json(), proposal.proposal_id),
            )
        if cursor.rowcount != 1:
            raise RecordNotFoundError(f"proposal not found: {proposal.proposal_id}")

    def get_proposal(self, proposal_id: str) -> PatchProposal:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT payload FROM proposals WHERE proposal_id = ?",
                (proposal_id,),
            ).fetchone()
        if row is None:
            raise RecordNotFoundError(f"proposal not found: {proposal_id}")
        return PatchProposal.model_validate_json(row[0])

    def list_proposals(self) -> tuple[PatchProposal, ...]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT payload FROM proposals ORDER BY proposal_id"
            ).fetchall()
        return tuple(PatchProposal.model_validate_json(row[0]) for row in rows)

    def append_audit(
        self,
        *,
        timestamp: datetime,
        action: str,
        actor: str,
        details: dict[str, str],
        case_id: str | None = None,
        proposal_id: str | None = None,
    ) -> AuditEvent:
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT sequence, payload FROM audit_events ORDER BY sequence DESC LIMIT 1"
            ).fetchone()
            if row is None:
                sequence = 1
                previous_hash = GENESIS_HASH
            else:
                previous = AuditEvent.model_validate_json(row[1])
                sequence = int(row[0]) + 1
                previous_hash = previous.digest
            event = make_audit_event(
                sequence=sequence,
                timestamp=timestamp,
                action=action,
                actor=actor,
                case_id=case_id,
                proposal_id=proposal_id,
                details=details,
                previous_hash=previous_hash,
            )
            connection.execute(
                "INSERT INTO audit_events(sequence, payload) VALUES (?, ?)",
                (event.sequence, event.model_dump_json()),
            )
        return event

    def list_audit(self) -> tuple[AuditEvent, ...]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT payload FROM audit_events ORDER BY sequence"
            ).fetchall()
        return tuple(AuditEvent.model_validate_json(row[0]) for row in rows)
