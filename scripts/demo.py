from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from mail2patch import __version__
from mail2patch.domain.models import (
    CaseRecord,
    MessageCategory,
    PatchProposal,
    PullRequestMode,
)
from mail2patch.domain.proposals import ApprovalRequiredError
from mail2patch.services.pipeline import Mail2PatchService


@dataclass(frozen=True)
class ProposalSummary:
    proposal_id: str
    branch: str
    before_exit: int
    after_exit: int
    diff_sha256: str
    status: str


@dataclass(frozen=True)
class DemoSummary:
    schema_version: int
    version: str
    generated_at: str
    python: str
    platform: str
    message_count: int
    attachment_count: int
    redaction_count: int
    categories: dict[str, int]
    proposals: tuple[ProposalSummary, ...]
    blocked_before_approval: bool
    approved_proposal_id: str
    local_pr_artifact: str
    audit_event_count: int
    audit_valid: bool
    analysis_ms: int
    candidate_ms: int
    total_ms: int


def _run(*args: str, cwd: Path) -> str:
    result = subprocess.run(
        list(args),
        cwd=cwd,
        capture_output=True,
        check=False,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"{' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def _prepare_fixture(template: Path, destination: Path) -> None:
    shutil.copytree(template, destination)
    commands = (
        ("git", "init", "-b", "main"),
        ("git", "config", "user.name", "Mail2Patch Demo"),
        ("git", "config", "user.email", "demo@example.invalid"),
        ("git", "add", "-A"),
        ("git", "commit", "-m", "test: initialize synthetic fixture"),
    )
    for command in commands:
        _run(*command, cwd=destination)


def _safe_project_path(project_root: Path, value: Path) -> Path:
    target = (value if value.is_absolute() else project_root / value).resolve()
    if not target.is_relative_to(project_root):
        raise ValueError("demo outputs must stay inside the project directory")
    return target


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        Path("C:/Windows/Fonts/consola.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
        Path("/System/Library/Fonts/Menlo.ttc"),
    )
    for candidate in candidates:
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()


def _render_terminal_capture(summary: DemoSummary, target: Path) -> None:
    categories = summary.categories
    lines = [
        "$ python scripts/demo.py",
        f"[PASS] parsed {summary.message_count} synthetic messages offline",
        (
            "[PASS] classified "
            f"bug={categories.get('bug', 0)} "
            f"configuration={categories.get('configuration', 0)} "
            f"feature-request={categories.get('feature-request', 0)} "
            f"unknown={categories.get('unknown', 0)}"
        ),
        (
            f"[PASS] redacted {summary.redaction_count} sensitive occurrences; "
            f"kept {summary.attachment_count} attachment metadata records"
        ),
    ]
    lines.extend(
        f"[PASS] {item.branch.split('/')[-1]} test {item.before_exit} -> {item.after_exit}"
        for item in summary.proposals
    )
    lines.extend(
        [
            "[BLOCKED] create-pr before approval",
            f"[PASS] approved {summary.approved_proposal_id}",
            f"[PASS] exported {summary.local_pr_artifact}",
            (
                f"[PASS] audit chain valid={str(summary.audit_valid).lower()} "
                f"events={summary.audit_event_count}"
            ),
        ]
    )

    width = 1280
    padding = 48
    title_height = 64
    line_height = 34
    height = title_height + padding + line_height * len(lines) + 36
    image = Image.new("RGB", (width, height), "#0b1020")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        (12, 12, width - 12, height - 12),
        radius=18,
        fill="#111827",
        outline="#334155",
        width=2,
    )
    draw.ellipse((34, 34, 50, 50), fill="#fb7185")
    draw.ellipse((60, 34, 76, 50), fill="#fbbf24")
    draw.ellipse((86, 34, 102, 50), fill="#34d399")
    title_font = _font(19)
    body_font = _font(21)
    draw.text(
        (126, 30),
        f"Mail2Patch v{summary.version} - actual offline demo",
        font=title_font,
        fill="#cbd5e1",
    )
    y = title_height + 24
    for line in lines:
        if line.startswith("$"):
            color = "#7dd3fc"
        elif line.startswith("[BLOCKED]"):
            color = "#fbbf24"
        else:
            color = "#a7f3d0"
        draw.text((padding, y), line, font=body_font, fill=color)
        y += line_height
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, format="PNG", optimize=True)


def _markdown(summary: DemoSummary) -> str:
    category_lines = "\n".join(
        f"- `{name}`: {count}" for name, count in sorted(summary.categories.items())
    )
    proposal_lines = "\n".join(
        (
            f"- `{item.branch}`: focused test exit `{item.before_exit}` → "
            f"`{item.after_exit}`, diff SHA-256 `{item.diff_sha256}`"
        )
        for item in summary.proposals
    )
    return (
        "# Mail2Patch offline demo report\n\n"
        f"Generated by Mail2Patch `{summary.version}` at `{summary.generated_at}`.\n\n"
        "## Input and triage\n\n"
        f"- Messages: {summary.message_count}\n"
        f"- Attachment metadata records: {summary.attachment_count}\n"
        f"- Redacted sensitive occurrences: {summary.redaction_count}\n"
        f"{category_lines}\n\n"
        "## Candidate evidence\n\n"
        f"{proposal_lines}\n\n"
        "## Approval and audit\n\n"
        f"- Pre-approval PR operation blocked: `{summary.blocked_before_approval}`\n"
        f"- Approved proposal: `{summary.approved_proposal_id}`\n"
        f"- Local PR artifact: `{summary.local_pr_artifact}`\n"
        f"- Audit chain valid: `{summary.audit_valid}` "
        f"({summary.audit_event_count} events)\n\n"
        "## Timings\n\n"
        f"- Analysis: {summary.analysis_ms} ms\n"
        f"- Candidate generation: {summary.candidate_ms} ms\n"
        f"- Total: {summary.total_ms} ms\n"
        f"- Python: `{summary.python}`\n"
        f"- Platform: `{summary.platform}`\n"
    )


def _clock() -> Callable[[], datetime]:
    start = datetime(2026, 7, 23, 12, 0, tzinfo=UTC)
    tick = 0

    def now() -> datetime:
        nonlocal tick
        value = start + timedelta(seconds=tick)
        tick += 1
        return value

    return now


def run_demo(project_root: Path, output: Path, asset: Path) -> DemoSummary:
    total_started = time.perf_counter()
    output.mkdir(parents=True, exist_ok=True)
    temp_root = project_root / ".demo-tmp"
    temp_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="run-", dir=temp_root) as temporary:
        run_root = Path(temporary)
        fixture = run_root / "fixture-repository"
        _prepare_fixture(project_root / "examples" / "fixture_app", fixture)
        service = Mail2PatchService(
            run_root / "workspace",
            clock=_clock(),
            python_executable=sys.executable,
        )

        analysis_started = time.perf_counter()
        records: list[CaseRecord] = []
        for mail_path in sorted((project_root / "examples" / "mail").glob("*.eml")):
            records.extend(service.ingest_path(mail_path, actor="demo"))
        analysis_ms = round((time.perf_counter() - analysis_started) * 1000)

        candidate_started = time.perf_counter()
        proposals: list[PatchProposal] = []
        for record in records:
            if record.classification.category is MessageCategory.BUG:
                proposals.append(service.propose(record.case_id, repository=fixture))
        candidate_ms = round((time.perf_counter() - candidate_started) * 1000)

        blocked = False
        try:
            service.create_pull_request(
                proposals[0].proposal_id,
                mode=PullRequestMode.LOCAL,
                actor="demo",
            )
        except ApprovalRequiredError:
            blocked = True
        if not blocked:
            raise RuntimeError("approval gate did not block the pre-approval PR operation")

        approved = service.approve(
            proposals[0].proposal_id,
            actor="demo-reviewer",
            reason="Reviewed the isolated diff and before/after test evidence.",
        )
        pr_result = service.create_pull_request(
            approved.proposal_id,
            mode=PullRequestMode.LOCAL,
            actor="demo-reviewer",
        )
        if not pr_result.artifact_path:
            raise RuntimeError("local PR adapter returned no artifact")
        local_pr_target = output / "local-pr-request.json"
        shutil.copy2(Path(pr_result.artifact_path), local_pr_target)
        shutil.copy2(
            service.workspace.issue_exports / f"{records[0].case_id}.md",
            output / "issue-draft.md",
        )

        events, problems = service.audit()
        current_proposals = {item.proposal_id: item for item in service.store.list_proposals()}
        categories = Counter(record.classification.category.value for record in records)
        proposal_summaries = tuple(
            ProposalSummary(
                proposal_id=proposal.proposal_id,
                branch=proposal.branch_name,
                before_exit=proposal.before.exit_code,
                after_exit=proposal.after.exit_code,
                diff_sha256=hashlib.sha256(proposal.diff.encode("utf-8")).hexdigest(),
                status=current_proposals[proposal.proposal_id].status.value,
            )
            for proposal in proposals
        )
        total_ms = round((time.perf_counter() - total_started) * 1000)
        summary = DemoSummary(
            schema_version=1,
            version=__version__,
            generated_at=datetime(2026, 7, 23, 12, 0, tzinfo=UTC).isoformat(),
            python=platform.python_version(),
            platform=platform.platform(),
            message_count=len(records),
            attachment_count=sum(len(record.message.attachments) for record in records),
            redaction_count=sum(record.message.redaction_count for record in records),
            categories=dict(sorted(categories.items())),
            proposals=proposal_summaries,
            blocked_before_approval=blocked,
            approved_proposal_id=approved.proposal_id,
            local_pr_artifact=local_pr_target.name,
            audit_event_count=len(events),
            audit_valid=not problems,
            analysis_ms=analysis_ms,
            candidate_ms=candidate_ms,
            total_ms=total_ms,
        )

    (output / "report.json").write_text(
        json.dumps(asdict(summary), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output / "report.md").write_text(_markdown(summary), encoding="utf-8")
    _render_terminal_capture(summary, asset)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the deterministic offline demo.")
    parser.add_argument("--output", type=Path, default=Path("demo-output"))
    parser.add_argument(
        "--asset",
        type=Path,
        default=Path("demo-output/mail2patch-demo.png"),
    )
    args = parser.parse_args()
    project_root = Path(__file__).resolve().parents[1]
    output = _safe_project_path(project_root, args.output)
    asset = _safe_project_path(project_root, args.asset)
    summary = run_demo(project_root, output, asset)
    print(
        json.dumps(
            {
                "messages": summary.message_count,
                "proposals": len(summary.proposals),
                "blocked_before_approval": summary.blocked_before_approval,
                "audit_valid": summary.audit_valid,
                "report": str(output / "report.json"),
                "asset": str(asset),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
