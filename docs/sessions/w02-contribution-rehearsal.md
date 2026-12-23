# Session w02 — Rehearse consent, retries and withdrawal across installations

Model and effort: ChatGPT Astra 6.3, high.

## Goal

Prove a single private entry can cause exactly one authorised technical contribution to reach a separate store under failures. Use isolated synthetic installations and an in-process fake receiver only.

**Entry check before any change.** This is a proposed session. Require explicit selection by the owner. Require reviewed w01, tested restore and account isolation, and explicit approval for a disconnected protocol rehearsal. No live credentials, real records or network are needed. If privacy boundaries are unresolved, stop. If any requirement is missing, stop read-only, state what is missing and name the eligible alternative below. Do not start it. A research result grants no approval to change production.

## Read

- `AGENTS.md`, `docs/session-zero/PROGRAMME.md` (especially activation and comparison rules), `docs/session-zero/REVIEW.md` and the applicable probes in `docs/session-zero/PROBES.md`. Check current HEAD, decisions, roadmap and live queue against the reviewed v0.27.0 baseline.
- `docs/session-zero/CONTRIBUTIONS.md` including every acceptance example, `docs/MASTER_PLAN.md` §§2–3, 4.7, 4.9. Decisions 0036, 0039, 0040, 0043, 0044 and the w01 history contract.
- `src/subphora/services/wells.py`, `src/subphora/store/wells.py`, `src/subphora/api/auth.py`, `web/src/field/db.ts`, `web/src/field/outbox.ts`, `tests/unit/test_auth.py`, `tests/unit/test_wells.py`, `web/e2e/wells.spec.ts`.

## Build

1. Write a versioned minimal schema and state diagram for local save, authorisation, queue, send, receipt, quarantine, acceptance, correction, withdrawal and expiry. Compare w01's private-only save to two independent mock senders and a disconnected durable test receiver. Include an explicit prospective one-time choice, historical-import scope, per-entry private exception, changed terms and revocation. Test both initial refusal and no prompt on subsequent eligible saves.
2. Project only permitted technical fields. Use an opaque stable contribution id distinct from local and account ids, source revision, policy reference and minimal provenance. Deny extras on both sides. Inspect captured synthetic payloads, logs, receipts, backups and failures for planted names, notes, identifiers, files and precision outside the grant. Keep account identity outside the technical body.
3. Exercise transaction and crash boundaries. Persist private save and authorised outbox together, check grants again before send and store before receipt. Simulate lost ACK, retry, duplicate delivery, conflicting version, concurrent correction, missing predecessor, withdrawal before delayed insert, offline revoke, restore and delayed replay. Ensure private save succeeds when the receiver is unavailable. Test tenant isolation and credential expiry abstractly without secrets.
4. Route valid eligible data automatically. Retain doubtful values locally while quarantined. Test valid dry, unknown, duplicate public aliases, implausible locations, conversion errors, conflicting tests and source concentration. Provide comprehensible Spanish receipts and pending states, a deletion/retention matrix and an operating decision checklist. Validate the effects of revocation on pending data and downstream eligibility.

Use the simplest approach that meets these checks. Record material alternatives, limitations and the evidence for the choice. Keep private data local, use synthetic or permitted fixtures in tests, and preserve the catalogue, legal, safety and offline guarantees.

## DO NOT BUILD

- No production endpoint, actual send, background service, shared map, auth redesign or enrolment. No irreversible schema migration.
- No later session, unapproved design change, paid dependency, data acquisition campaign or transfer of owner records.

## Done when

- One test command shows zero payloads for all private and legacy saves, one effective record after retries, no cross-tenant read or change, and no resurrection after withdrawal. Include rejected cases, controller decisions and estimated running costs. Delete only disposable rehearsal stores on rollback.
- `make check` passes. Report actual results, unresolved checks and reproduction steps in plain Spanish. Preserve `[ChatGPT Astra 6.3]` in the PR and eventual squash title, identify the starting SHA, inherited behaviour and session delta. Review affected downstream prompts for changed facts, paths and prerequisites, log corrections and keep their scope and gates intact.
- **Next eligible work.** w03 stays blocked until separately authorised governance and operations exist. With no approval end at the private product. With isolation or restore defects return to w01. The map work is unaffected. Recommend only. Never run or schedule a successor automatically.

Copyright (c) 2026 Almoon-D. All rights reserved.
