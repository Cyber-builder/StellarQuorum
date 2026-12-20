# Troubleshooting Guide

Common errors when integrating with Quorum contracts and SDK, and how to resolve them.

This guide covers on-chain contract errors (`Error(Contract, #N)`) and common wallet/RPC failures. For governance concepts, see [faq.md](./faq.md). For the full API surface, see the [governance README](../contracts/governance/README.md) and [token README](../contracts/token/README.md).

---

## How to read contract errors

Soroban contract failures surface as `Error(Contract, #N)` (or an equivalent decoded message in the SDK). The number is the error variant's numeric code.

- **Governance contract** errors use `GovernanceError` codes (1–39).
- **Token contract** errors use `TokenError` codes (1–14).

When a transaction fails in simulation or submission, capture the error code, the contract being invoked, and the function name. The tables below map each code to its typical cause and fix.

---

## GovernanceError (governance contract)

| Code | Name | Typical cause | What to do |
| ---: | --- | --- | --- |
| 1 | `AlreadyInitialized` | `initialize()` was called again. | Initialization is one-time. Use `get_config()` to confirm the contract is already configured; do not re-initialize. |
| 2 | `Unauthorized` | The caller is not allowed to perform this action (wrong admin/guardian/proposer, or missing required auth). | Ensure the correct address signed (`require_auth`) and that you are calling the right role-gated function (e.g. only admin can `unpause`/`update_config`/allowlist targets; only guardian can `veto`; only proposer can `set_proposal_action`/`cancel`; only current guardian can `update_guardian`). |
| 3 | `ProposalNotFound` | Proposal id does not exist (0, out of range, or wrong network/contract). | Check `get_proposal_count()` and the id you passed. Confirm you are pointed at the correct governance contract/network. |
| 4 | `VotingNotActive` | Action requires an `Active` proposal in the right window/state (e.g. voting/finalizing when not active, or finalizing too early). | Read the proposal via `get_proposal()` / `get_proposal_phase()`. Finalize only after `end_ledger`; vote only while the proposal is active and not finalized/cancelled/vetoed/executed. |
| 5 | `AlreadyVoted` | A vote was rejected as a repeat in a context where re-voting is not allowed. | `vote()` allows changing a vote during the open voting window; this error indicates a voting-path rejection for an already-recorded vote outside the allowed change window. Check the proposal phase and your existing vote with `get_vote()`. |
| 6 | `QuorumNotReached` | Quorum threshold was not met (legacy/semantic code; finalization reports outcome via status). | Check `get_quorum_progress()` / proposal tallies vs `quorum_required`. Increase participation or delegate voting power before the window closes. |
| 7 | `ProposalNotPassed` | The proposal is not in the required `Queued`/passed state for this action (e.g. execute/veto/mark_expired on a non-queued proposal). | Check `get_proposal(id).status` and `get_proposal_phase(id)`. `execute`, `veto`, and `mark_expired` require `Queued` (and `veto` only before timelock ends). |
| 8 | `AlreadyExecuted` | Proposal was already executed. | No action needed; the proposal is final. Query proposal status/events. |
| 9 | `BelowProposalThreshold` | Proposer's live token balance is below `proposal_threshold` (or cosponsor combined balance is insufficient). | Check `get_config().proposal_threshold` and the proposer's current token balance. Acquire/delegate tokens as appropriate, or have the admin lower the threshold. |
| 10 | `InvalidVoteChoice` | `support` is not one of `0` (Against), `1` (For), `2` (Abstain). | Pass a valid `support` value. |
| 11 | `VotingPeriodEnded` | The action is only allowed while voting is still open, but `end_ledger` has passed. | For voting, the window is closed. For `set_proposal_action`, actions must be added before voting opens/ends as required (see code: cannot add after voting has ended; also cannot add after voting starts). Create a new proposal if needed. |
| 12 | `TimelockNotExpired` | `execute()` or `mark_expired()` was called too early relative to the timelock/grace rules. | Wait until `queue_ledger` has passed for execution. For `mark_expired()`, it is only valid after the execution grace period has actually elapsed. Check proposal `queue_ledger` and config/grace period. |
| 13 | `Overflow` | Arithmetic overflow while computing totals/deadlines/weights. | Inspect inputs for extreme values. This usually indicates invalid configuration or corrupted/unexpected state; do not retry blindly. |
| 14 | `NoVotingPower` | Voter had zero effective voting power at the proposal snapshot. | Voting power is based on balance/delegation at the proposal `snapshot_ledger`, not current balance. Tokens acquired after proposal creation do not count. Delegate before the snapshot (i.e., before proposal creation for that proposal) or vote on proposals created after you hold power. Use `get_voting_power(proposal_id, voter)` to preview. |
| 15 | `ExecutionExpired` | Queued proposal was not executed within `execution_grace_period` after timelock. | The proposal can no longer be executed. Call `mark_expired()` (after unpause) to record `Expired` status. Create a new proposal if the action is still needed. |
| 16 | `ContractPaused` | Contract is paused and the called function is blocked by pause. | Wait for admin `unpause()`. See [ADR 002](./adr/002-pause-semantics.md) for what pause blocks and what remains available. |
| 17 | `InvalidQuorumBps` | `quorum_bps` is above 10000. | Use a basis-point value in `1..=10000` (500 = 5%). |
| 18 | `NotInitialized` | Contract config was not found (contract not initialized). | Initialize the contract once with valid parameters, or verify you are using the correct contract address. |
| 19 | `EmptyTitle` | Proposal title is empty. | Provide a non-empty title (1–200 bytes). |
| 20 | `TitleTooLong` | Proposal title exceeds 200 bytes. | Shorten the title. |
| 21 | `DescriptionTooLong` | Description exceeds 10,000 bytes. | Shorten the description or move detail to `metadata_uri`. |
| 22 | `MinimumQuorumRequired` | `quorum_bps` is below the minimum (0). | Use `quorum_bps >= 1`. This prevents a single vote from carrying a proposal. |
| 23 | `MinimumTimelockRequired` | `timelock_period` is 0. | Use a timelock of at least 1 ledger (production should use a meaningful delay, e.g. ~48h). |
| 24 | `EmptyVetoReason` | Guardian veto reason is empty. | Provide a non-empty reason string. |
| 25 | `VetoReasonTooLong` | Veto reason exceeds 1,000 bytes. | Shorten the reason; include a link to a full incident write-up. |
| 26 | `VetoWindowClosed` | Guardian tried to veto after the timelock window ended (`queue_ledger` reached/passed). | Veto is only possible while queued and before `queue_ledger`. If the window is missed, the proposal may proceed to execution unless other controls apply. |
| 27 | `TargetNotAllowed` | Proposal action target contract is not on the allowlist (at action-attach time or execution time). | Ask admin to `allow_target(target)` for the intended contract, then re-attach/execute as appropriate. Also ensure the target was not disallowed after attachment. |
| 28 | `InvalidCosponsors` | Cosponsor list is invalid (e.g. duplicate/self/invalid shape as enforced by contract). | Pass a valid cosponsor list: unique addresses, not the proposer, and meeting the contract's validation rules. |
| 29 | `InvalidAmount` | Amount argument is invalid (e.g. negative deposit). | Pass a non-negative amount (deposit/cooldown/config values must satisfy validation). |
| 30 | `InsufficientDeposit` | Proposer does not have enough balance for the required proposal deposit. | Check `get_config().proposal_deposit` and token balance/allowance context. Fund the proposer with enough tokens before opening the proposal. |
| 31 | `NotExecutable` | Proposal kind cannot be executed (e.g. signaling proposal). | Signaling proposals are non-executable by design. Do not call `execute()` on them. |
| 32 | `ProposalNotCancellable` | Cancel was attempted when not allowed (not active/open for cancellation). | Only the proposer can cancel, and only while the proposal is `Active` and the voting window has not ended. Check status/`end_ledger`. |
| 33 | `ProposerOnCooldown` | Proposer opened a proposal too soon after their previous one. | Wait until the cooldown window (in ledgers) has passed. Check `get_config().proposer_cooldown` and the proposer's last proposal timing. |
| 34 | `VotingNotStarted` | Vote attempted before `start_ledger`. | Wait for the proposal's `start_ledger`. Use `get_proposal_phase()` to confirm the proposal is in the active voting window. |
| 35 | `TooManyActions` | Proposal already has the maximum number of actions (10). | Remove/replace by creating a new proposal (actions cannot be removed); keep proposals within the action limit. |
| 36 | `ActionFailed` | A proposal action call failed during execution; the whole execute transaction is rolled back. | Inspect the target contract/function/args, target allowlist, and target contract state/authorization expectations. Simulate the action call independently. The proposal remains `Queued` after rollback. |
| 37 | `TokenDelegationFailed` | The token contract rejected delegation (non-overflow failure). | Check token contract state, auth, and delegation support. Retry with valid addresses; investigate token contract error/logs. |
| 38 | `ActionAddedAfterVotingStarted` | `set_proposal_action()` was called at/after `start_ledger`. | Actions must be attached before voting opens (`start_ledger`). Create a new proposal if you need different actions. |
| 39 | `InvalidVotingPeriod` | `update_config()` supplied a voting period below the minimum. | Use a voting period >= the contract minimum (`MIN_VOTING_PERIOD`, 100 ledgers). |

## TokenError (QUORUM token contract)

| Code | Name | Typical cause | What to do |
| ---: | --- | --- | --- |
| 1 | `AlreadyInitialized` | `initialize()` called more than once. | Do not re-initialize. Read token metadata/config via token getters. |
| 2 | `Unauthorized` | Caller is not authorized (missing auth or wrong admin/owner/spender). | Ensure the correct address signed. For admin-only token actions, use the token admin; for burns/transfers/allowances, ensure owner/spender authorization is present. |
| 3 | `InsufficientBalance` | Transfer/burn/stake amount exceeds available balance. | Check balance and account for locked/staked amounts where relevant. Reduce the amount. |
| 4 | `InsufficientAllowance` | `transfer_from`/burn-from path exceeds approved allowance. | Increase allowance (`approve`) or use a smaller amount. Confirm allowance has not expired. |
| 5 | `InvalidAmount` | Amount is zero/negative or otherwise invalid for the operation. | Pass a positive amount where required. |
| 6 | `Overflow` | Arithmetic overflow in balance/supply/checkpoint math. | Use valid amounts within token supply bounds; investigate unexpected large values. |
| 7 | `InvalidExpiration` | Allowance expiration is invalid (e.g. in the past relative to contract rules). | Set an expiration ledger in the future (or per token API expectations). |
| 8 | `InvalidSupply` | Supply value/operation is invalid (e.g. mint would violate supply constraints). | Check max/initial supply constraints and mint parameters. |
| 9 | `InvalidDecimals` | Decimals exceed supported precision. | Use a supported decimals value (token enforces a maximum). |
| 10 | `InvalidDuration` | Stake/lock duration is outside allowed bounds. | Use a lock duration within the token's min/max lock window. |
| 11 | `AlreadyStaked` | Attempted to stake when an active stake/lock already exists (per contract rules). | Unstake/resolve the existing lock before staking again, if allowed. |
| 12 | `NotStaked` | Unstake/lock operation attempted with no active stake. | Stake first, or verify the correct account. |
| 13 | `LockNotExpired` | Unstake attempted before unlock ledger. | Wait until `unlock_ledger` has passed. |
| 14 | `NotInitialized` | Token function requiring initialization was called before setup. | Initialize the token contract first, or verify the token address. |

---

## Wallet / RPC troubleshooting

These are common off-chain failures seen by frontends and SDK users.

| Symptom | Typical cause | What to do |
| --- | --- | --- |
| Wallet shows wrong account/network | Freighter is connected to a different network or account than the app expects. | Switch Freighter to the expected network (Testnet/Mainnet) and account. Confirm the app's configured `networkPassphrase`/RPC URL matches. |
| `NOT_INSTALLED` / wallet not found | Freighter extension/API not available. | Install/enable Freighter and reload. Use the SDK's `@quorum/sdk/freighter` entry point and handle `FreighterErrorCode.NOT_INSTALLED`. |
| `LOCKED` / `ACCESS_DENIED` / `SIGNING_REJECTED` | User did not grant access or rejected signing. | Prompt the user to unlock Freighter, grant access, and retry signing. |
| Simulation fails with `Error(Contract, #...)` | Contract rejected the call (see tables above). | Decode the code and follow the matching row. Re-simulate after fixing inputs/state. |
| `TRY_AGAIN_LATER` / transient RPC errors | RPC node is overloaded or temporarily unavailable. | Retry with backoff. Consider using a more reliable RPC endpoint. Avoid tight polling loops. |
| "Archived" / missing ledger entries / historical state unavailable | RPC is not serving the required historical ledger/state. | Use an RPC/provider with the needed history retention, or query a current state path. For snapshot-based reads (`get_past_votes`, proposal snapshot power), ensure the RPC can serve the relevant historical ledger. |
| Transaction fee too low / resource limits | Network fee/resources insufficient for simulation footprint. | Rebuild using fresh simulation (`prepareTransaction` / SDK build flow), then re-sign. Use `estimateFees()` before signing to display expected cost. |
| Stale proposal state in UI | Proposal advanced on-chain but UI cached old data. | Re-fetch `get_proposal()`, `get_proposal_phase()`, and tallies. Use events/indexer updates where available. |

## Related docs

- [Governance contract README](../contracts/governance/README.md)
- [Token contract README](../contracts/token/README.md)
- [FAQ](./faq.md)
- [ADR 002: Pause Semantics](./adr/002-pause-semantics.md)
- [Incident response runbook](./incident-response.md)
- [SDK README](../sdk/README.md)
