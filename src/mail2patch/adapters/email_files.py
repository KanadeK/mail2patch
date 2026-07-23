from __future__ import annotations

import hashlib
import mailbox
import re
from dataclasses import dataclass
from datetime import datetime
from email import policy
from email.message import EmailMessage, Message
from email.parser import BytesParser
from email.utils import getaddresses, parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path

from mail2patch.domain.identifiers import stable_id
from mail2patch.domain.models import AttachmentMetadata, SupportMessage
from mail2patch.domain.redaction import Redactor


class MailParseError(ValueError):
    """Raised when a mail source cannot be decoded safely."""


@dataclass(frozen=True)
class MailLimits:
    max_source_bytes: int = 5_000_000
    max_attachment_bytes: int = 10_000_000
    max_messages: int = 100
    max_body_chars: int = 1_000_000


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        clean = data.strip()
        if clean:
            self.parts.append(clean)

    def text(self) -> str:
        return "\n".join(self.parts)


def _clean_filename(value: str | None, fallback: str) -> str:
    candidate = (value or fallback).replace("\\", "/").rsplit("/", 1)[-1]
    candidate = re.sub(r"[\x00-\x1f\x7f]", "", candidate).strip()
    return candidate[:255] or fallback


def _decode_text(part: Message) -> str:
    if isinstance(part, EmailMessage):
        try:
            content = part.get_content()
            if isinstance(content, str):
                return content
        except (LookupError, UnicodeError):
            pass
    raw_payload = part.get_payload(decode=True)
    payload = raw_payload if isinstance(raw_payload, bytes) else b""
    charset = part.get_content_charset() or "utf-8"
    try:
        return payload.decode(charset, errors="replace")
    except LookupError:
        return payload.decode("utf-8", errors="replace")


def _body_from_message(message: EmailMessage) -> str:
    plain_parts: list[str] = []
    html_parts: list[str] = []
    for part in message.walk():
        if part.is_multipart() or part.get_filename():
            continue
        disposition = part.get_content_disposition()
        if disposition == "attachment":
            continue
        content_type = part.get_content_type()
        if content_type == "text/plain":
            plain_parts.append(_decode_text(part))
        elif content_type == "text/html":
            html_parts.append(_decode_text(part))

    if plain_parts:
        return "\n".join(plain_parts).strip()
    if html_parts:
        extractor = _HTMLTextExtractor()
        extractor.feed("\n".join(html_parts))
        return extractor.text().strip()
    return ""


def _sent_at(message: EmailMessage) -> datetime | None:
    value = message.get("Date")
    if not value:
        return None
    try:
        return parsedate_to_datetime(str(value))
    except (TypeError, ValueError):
        return None


def _attachment_parts(message: EmailMessage, limits: MailLimits) -> list[tuple[str, str, int, str]]:
    attachments: list[tuple[str, str, int, str]] = []
    for index, part in enumerate(message.walk(), start=1):
        if part.is_multipart():
            continue
        filename = part.get_filename()
        if part.get_content_disposition() != "attachment" and filename is None:
            continue
        raw_payload = part.get_payload(decode=True)
        payload = raw_payload if isinstance(raw_payload, bytes) else b""
        if len(payload) > limits.max_attachment_bytes:
            raise MailParseError(f"attachment {index} exceeds {limits.max_attachment_bytes} bytes")
        attachments.append(
            (
                _clean_filename(filename, f"attachment-{index}.bin"),
                part.get_content_type(),
                len(payload),
                hashlib.sha256(payload).hexdigest(),
            )
        )
    return attachments


def parse_message_bytes(
    data: bytes,
    *,
    source_name: str,
    limits: MailLimits | None = None,
) -> SupportMessage:
    active_limits = limits or MailLimits()
    if len(data) > active_limits.max_source_bytes:
        raise MailParseError(f"mail source exceeds {active_limits.max_source_bytes} bytes")
    try:
        parsed = BytesParser(policy=policy.default).parsebytes(data)
    except Exception as error:
        raise MailParseError(f"unable to parse {source_name}: {error}") from error
    if not isinstance(parsed, EmailMessage):
        raise MailParseError(f"parser did not return an EmailMessage for {source_name}")

    subject = str(parsed.get("Subject") or "(no subject)").strip()
    sender_addresses = [address for _, address in getaddresses(parsed.get_all("From", []))]
    recipient_addresses = [
        address for _, address in getaddresses(parsed.get_all("To", []) + parsed.get_all("Cc", []))
    ]
    body = _body_from_message(parsed)
    if len(body) > active_limits.max_body_chars:
        raise MailParseError(f"decoded body exceeds {active_limits.max_body_chars} characters")
    raw_attachments = _attachment_parts(parsed, active_limits)

    fields: dict[str, str] = {
        "subject": subject,
        "sender": sender_addresses[0] if sender_addresses else "",
        "body": body,
    }
    for index, recipient in enumerate(recipient_addresses):
        fields[f"recipient-{index}"] = recipient
    for index, attachment in enumerate(raw_attachments):
        fields[f"attachment-{index}"] = attachment[0]

    redacted, findings = Redactor().redact_fields(fields)
    attachments = tuple(
        AttachmentMetadata(
            filename=redacted[f"attachment-{index}"],
            content_type=content_type,
            size_bytes=size,
            sha256=digest,
        )
        for index, (_, content_type, size, digest) in enumerate(raw_attachments)
    )
    clean_source = _clean_filename(source_name, "message.eml")
    message_id = stable_id(
        "msg",
        clean_source,
        redacted["subject"],
        redacted["sender"],
        redacted["body"],
    )
    return SupportMessage(
        message_id=message_id,
        source_name=clean_source,
        subject=redacted["subject"],
        sender=redacted["sender"],
        recipients=tuple(
            redacted[f"recipient-{index}"] for index in range(len(recipient_addresses))
        ),
        sent_at=_sent_at(parsed),
        body=redacted["body"],
        attachments=attachments,
        redaction_count=sum(finding.occurrences for finding in findings),
    )


def parse_mail_path(
    path: Path,
    *,
    limits: MailLimits | None = None,
) -> tuple[SupportMessage, ...]:
    active_limits = limits or MailLimits()
    resolved = path.expanduser().resolve()
    if not resolved.is_file():
        raise MailParseError(f"mail source does not exist: {resolved}")
    suffix = resolved.suffix.casefold()
    if suffix == ".eml":
        return (
            parse_message_bytes(
                resolved.read_bytes(),
                source_name=resolved.name,
                limits=active_limits,
            ),
        )
    if suffix != ".mbox":
        raise MailParseError("supported mail extensions are .eml and .mbox")

    messages: list[SupportMessage] = []
    source = mailbox.mbox(resolved, create=False)
    try:
        for index, message in enumerate(source, start=1):
            if index > active_limits.max_messages:
                raise MailParseError(f"mbox exceeds the {active_limits.max_messages} message limit")
            messages.append(
                parse_message_bytes(
                    message.as_bytes(policy=policy.default),
                    source_name=f"{resolved.name}#{index}",
                    limits=active_limits,
                )
            )
    finally:
        source.close()
    return tuple(messages)
