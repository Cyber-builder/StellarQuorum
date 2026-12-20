# ADR 002: Pause Semantics

**Status:** Accepted

**Date:** 2026-12-17

**Signed-off by:** StellarQuorum maintainers

## Context

The governance contract exposes `pause()` / `unpause()` as a protocol-wide emergency stop (distinct from the per-proposal guardian `veto()`). Issue #419 asked for the intended pause behavior to be written down, but the rationale lived only in code comments and scattered issue threads. As pause interactions with other entry points were discussed (#420, #431 and related), there was no recorded baseline for what pause blocks, what it intentionally leaves available, and how deadlines behave while paused.

This ADR records the semantics implemented by the contract today so future changes have an explicit contract to preserve or amend.

## Decision

`pause()` sets `Config.paused = true` and is an idempotent, protocol-wide stop. `unpause()` clears it. The contract does **not** extend proposal deadlines while paused; ledgers keep advancing.

### Blocked while paused

These entry points return `ContractPaused` (16) when `config.paused` is true:

- `create_proposal()` / `create_cosponsored_proposal()` / `create_conviction_proposal()` / `create_signaling_proposal()` (proposal creation)
- `vote()`
- `finalize()`
- `execute()`
- `set_proposal_action()`
- `mark_expired()`

Rationale: creation, voting, action attachment, finalization, execution, and expiry-state transitions all move governance state forward. Halting them prevents new commitments from being made or enacted during an incident and keeps the proposal set stable while operators assess impact.

### Not blocked while paused

These entry points remain available while paused:

- `cancel()` (proposer-only withdrawal of an active proposal)
- `veto()` (guardian veto of a queued proposal during the timelock window)
- `delegate()` / `undelegate()` (token delegation facade)
- Admin/config setters: `set_proposal_deposit()`, `set_proposer_cooldown()`, `update_config()`, `set_guardian()`, `allow_target()`, `disallow_target()`, `transfer_admin()` / `accept_admin()` / `cancel_admin_transfer()`
- Guardian rotation by the guardian: `update_guardian()`
- `pause()` / `unpause()` themselves (`pause()` is callable by admin or guardian; `unpause()` is admin-only)
- `upgrade()`
- `extend_proposal_ttl()` and read/view functions (`get_*`, `has_voted()`, `has_reached_quorum()`, `is_target_allowed()`, `version()`, etc.)

Rationale: pause is a containment control, not a total freeze. The proposer must still be able to withdraw their own active proposal; the guardian must still be able to veto a queued proposal during the timelock; and admin/guardian key-management must remain possible so operators can recover (rotate keys, adjust allowlist/config, unpause, or upgrade through the normal authorized path). Delegation is a holder right recorded by the token and does not enact proposal state changes. Reads and TTL extension are safe and useful during incident response.

### Who can pause / unpause

- `pause(caller)`: `caller` must authorize and must be the `admin` **or** the `guardian`. Idempotent (returns `Ok(())` when already paused). Emits `contract_paused`.
- `unpause()`: admin only (`config.admin.require_auth()`). Idempotent (returns `Ok(())` when already unpaused). Emits `contract_unpaused`.

The guardian can trigger a pause quickly, but only the admin can resume normal operation. This matches the intent that stopping is low-friction during an incident while resuming requires the admin's explicit decision.

### Deadline behavior

Pausing does **not** extend `start_ledger`, `end_ledger`, `queue_ledger`, or the execution grace window. Ledgers continue to advance while paused.

Consequences:

- An active proposal may pass its `end_ledger` while paused; it cannot be finalized or voted on until unpaused, but once unpaused `finalize()` will evaluate it normally based on recorded votes.
- A queued proposal may pass its timelock and/or its execution grace deadline while paused. If the grace period elapses before execution, the proposal cannot be executed after unpause (`ExecutionExpired`) and can be marked `Expired` via `mark_expired()` once unpaused.
- `mark_expired()` is itself blocked while paused, so the `Expired` status transition is recorded only after unpause (the on-chain status may lag the real deadline until then).

Operators should therefore treat pause as time-sensitive: prolonged pauses can cause otherwise-valid queued proposals to miss their execution window.

## Consequences

- **Positive:** Clear, reviewable baseline for operators, auditors, and integrators; makes pause behavior testable against a written spec; clarifies that pause is not a governance "time-out" that preserves deadlines.
- **Negative / risks:** Because deadlines do not slip, a pause can strand queued proposals past their grace period. Admin/guardian/config actions remain live during pause, which is necessary for recovery but means pause is not a full lockdown. The asymmetry (guardian can pause, only admin can unpause) means a lost admin key can leave the contract paused until admin transfer/recovery is possible.
- **Neutral:** Future changes to pause scope (for example blocking additional entry points or adding deadline extension) should update this ADR (or supersede it with a new one) and the linked docs.

## References

- `contracts/governance/src/lib.rs` (`pause`, `unpause`, and `ContractPaused` checks)
- `contracts/governance/README.md` (Emergency Pause section)
- `docs/incident-response.md`
- Issue #419 (define pause semantics) and related pause-interaction issues (#420, #431)
