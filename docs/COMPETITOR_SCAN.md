# Public repository sample scan

Scan date: 2026-07-23 UTC+8  
Method: authenticated GitHub CLI repository search plus README/metadata review.

## Naming result

Queries for exact `Mail2Patch` and exact `mail2patch` returned no repositories.
`KanadeK/mail2patch` did not exist at scan time. The project therefore keeps the
name **Mail2Patch** and slug **mail2patch**.

Broader queries included `email-to-issue`, `support-email`,
`email github issues`, `support ticket automation`, `issue triage automation`,
`mail issue tracker`, and `email bug report`.

## Most relevant sampled repositories

Stars and timestamps are point-in-time metadata, not quality rankings.

| Repository | Stars | Last push | Main capability | Overlap and boundary |
| --- | ---: | --- | --- | --- |
| [18F/email-to-github-issues](https://github.com/18F/email-to-github-issues) | 5 | 2014-11-24 | Mandrill inbound webhook opens GitHub issues | Direct mail-to-issue overlap; archived, network-first, and explicitly lacks sender validation. No redaction, reproduction, tested patch, or approval gate. |
| [obalais/gitlab-issue-by-mail](https://github.com/obalais/gitlab-issue-by-mail) | 16 | 2018-10-24 | Polls IMAP and creates GitLab issues | Direct ingestion overlap; deliberately stops after issue creation and lists attachment/tests as unfinished. |
| [chatwoot/chatwoot](https://github.com/chatwoot/chatwoot) | 34,686 | 2026-07-23 | Full omnichannel customer-support platform | Handles email and automation at helpdesk scale. Mail2Patch is not a helpdesk and instead targets developer evidence and approval-gated patches. |
| [helpyio/helpy](https://github.com/helpyio/helpy) | 2,482 | 2023-03-08 | Helpdesk, knowledge base, forums, email tickets | Ticket intake overlap; broader customer portal and ticket management, not repository diagnosis or patch verification. |
| [abhinavxd/libredesk](https://github.com/abhinavxd/libredesk) | 2,651 | 2026-07-22 | Self-hosted omnichannel support desk | Local ownership and email overlap; optimized for agent conversations rather than reproducible software changes. |
| [IBM/smart-email-support](https://github.com/IBM/smart-email-support) | 21 | 2021-05-26 | Automated support-email analysis | Classification overlap; archived and response-oriented, without a Git/test/approval evidence chain. |
| [kaymen99/langgraph-email-automation](https://github.com/kaymen99/langgraph-email-automation) | 260 | 2025-02-13 | Agent-based Gmail categorization and reply drafting | Classification and FastAPI overlap; requires external AI/Gmail credentials and drafts replies rather than deterministic offline patches. |
| [MathBueno/support-ticket-automation](https://github.com/MathBueno/support-ticket-automation) | 0 | 2026-04-10 | Flask webhook classification and logging | Ticket categorization/logging overlap; a simulated webhook pipeline with no mail parser, Git evidence, or enforced approval transition. |
| [Harshakiran08/it-support-ticket-automation](https://github.com/Harshakiran08/it-support-ticket-automation) | 1 | 2026-03-10 | CSV validation, routing, SLA, reports | Deterministic local processing overlap; works on tabular tickets and does not generate software-maintenance artifacts. |
| [timotheeguerin/tsp-triager](https://github.com/timotheeguerin/tsp-triager) | 1 | 2026-06-30 | Fetches GitHub bugs, extracts and verifies reproducers | Strong reproduction-verification overlap; domain-specific to TypeSpec and starts from GitHub issues, not private mail. Patch approval is not its product boundary. |
| [rob-derosa/pii-detection](https://github.com/rob-derosa/pii-detection) | 22 | 2023-03-05 | Flags PII in GitHub issues/PRs via Azure | Privacy overlap; detects after content reaches GitHub and requires an online cognitive service, while Mail2Patch redacts locally before export. |

## Differentiation decision

No sampled active project overlaps more than roughly 70% of the intended MVP.
Mail2Patch will not compete with full helpdesks or automated reply agents. Its
scope is deliberately:

1. local parsing and deterministic redaction before persistence;
2. structured issue and reproduction evidence;
3. isolated, test-backed candidate patches for a bounded repository;
4. a persisted human approval state checked again at the push/PR boundary; and
5. a tamper-evident audit trail.

This is an evidence-based sample, not a claim that no similar project exists.

