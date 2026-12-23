# Session w03 — Stage the separate technical observation service

Model and effort: ChatGPT Astra 6.3, high.

## Goal

Implement the smallest separately operated receiver and automatic outbound path proven by w02 in an isolated staging environment using synthetic records. Demonstrate two independent installations, durable acknowledgement and withdrawal without manual copying.

**Entry check before any change.** This is a proposed session. Require explicit selection by the owner. Require w02 success and written owner approval for the revised privacy boundary, architecture, approved service catalogue, operator, hosting and cost. Require documented legal basis and purpose, rights, contributor authority, terms, location precision, retention and deletion deadlines including backups, residency, access, incident handling, revocation and security review. Require an isolated authorised staging target with no production credentials. Missing any item blocks work before any writes. If any requirement is missing, stop read-only, state what is missing and name the eligible alternative below. Do not start it. A research result grants no approval to change production.

## Read

- `AGENTS.md`, `docs/session-zero/PROGRAMME.md` (especially activation and comparison rules), `docs/session-zero/REVIEW.md` and the applicable probes in `docs/session-zero/PROBES.md`. Check current HEAD, decisions, roadmap and live queue against the reviewed v0.27.0 baseline.
- `docs/session-zero/CONTRIBUTIONS.md`, w01 and w02 contracts and test evidence, `docs/commercial-use.md`, `docs/MASTER_PLAN.md` §§2–3, 4.2, 4.7, 4.9. Decisions 0015, 0036, 0039, 0040 and the explicitly approved superseding decisions.
- `config/defaults/sources.yaml`, `src/subphora/sources/client.py`, `src/subphora/services/auth.py`, `src/subphora/services/backup.py`, `src/subphora/store/wells.py`, `web/src/field/outbox.ts`, `tests/unit/test_auth.py`, `tests/unit/test_backup.py`.

## Build

1. Compare the approved deployment against the disconnected rehearsal. Preserve a network-disabled, private-only installation. Implement the approved opt-in experience and allowlisted outbound projection with a transactional outbox, authenticated encrypted transport, least-privilege per-installation access and no inbound connectivity to home servers. Separate restricted storage and operational identity. Enforce schema limits and contributor rights on the receiver.
2. Persist idempotent revisions and receipts, quarantine doubtful inputs, deduplicate possible aliases, track review decisions and acknowledgements, and mark affected evidence partitions dirty. Make correction and withdrawal take precedence through outages, reordering and restored backups. Enforce bounded retries, expiry, access review and audit without exposing precise locations or secrets. Never let a remote problem block private history.
3. Run the full w02 suite on the implementation with mocks in tests. Separately rehearse on authorised isolated staging with fake organisations and synthetic data, including account change, revocation in flight, service restart, storage exhaustion, corruption recovery and backup expiry. Compare counts and states on both sides and prove that another organisation cannot list, edit, export or infer a record.
4. Write a costed operating guide with controller responsibilities, response deadlines, alerts, emergency stop and safe restore. Test stopping outbound traffic, suppressing affected data, retaining withdrawal acknowledgements and restoring revocation barriers before replay. Provide a readiness decision with residual risks.

Use the simplest approach that meets these checks. Record material alternatives, limitations and the evidence for the choice. Keep private data local, use synthetic or permitted fixtures in tests, and preserve the catalogue, legal, safety and offline guarantees.

## DO NOT BUILD

- No production activation, real data exchange, unapproved host, credentials in cloud sessions, public query interface, shared map release, billing or silent migration.
- No later session, unapproved design change, paid dependency, data acquisition campaign or transfer of owner records.

## Done when

- An isolated demo shows the same private history before and after receiver loss, an automatically accepted permitted revision, visible status, successful withdrawal and no unauthorised disclosure or duplicate after restore. A failed gate disables outbound operation and leaves private mode intact. Present evidence for a separate go-live decision.
- `make check` passes. Report actual results, unresolved checks and reproduction steps in plain Spanish. Preserve `[ChatGPT Astra 6.3]` in the PR and eventual squash title, identify the starting SHA, inherited behaviour and session delta. Review affected downstream prompts for changed facts, paths and prerequisites, log corrections and keep their scope and gates intact.
- **Next eligible work.** Only propose w04 if w03 is reviewed, m02 is complete and independent authorised evaluation evidence and disclosure approval exist. Otherwise stop at staging. If entry is blocked, retain w02 or w01. No automatic live enrolment. Recommend only. Never run or schedule a successor automatically.

Copyright (c) 2026 Almoon-D. All rights reserved.
