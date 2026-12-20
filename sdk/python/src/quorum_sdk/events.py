"""Decoders for every event emitted by the governance and token contracts.

Both contracts publish ``(Symbol(topic), …)`` topics with a struct value.
``decode_event`` maps that XDR to a typed dataclass, or returns ``None`` for
topics this SDK does not recognise — unknown events are silently dropped, never
raised, so a subscription that sees events from multiple contracts stays safe.

Usage::

    from quorum_sdk.events import decode_event, decode_events

    event = decode_event(raw)          # QuorumEvent | None
    if event and event.type == "vote_cast":
        tally(event.proposal_id, event.voting_power)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

from stellar_sdk import Address, scval, xdr

from .models import ProposalStatus, VoteSupport

# ---------------------------------------------------------------------------
# Topic registry
# ---------------------------------------------------------------------------

#: Every event topic string emitted by the governance or token contract.
EVENT_TOPICS: tuple[str, ...] = (
    "proposal_created",
    "vote_cast",
    "proposal_finalized",
    "proposal_queued",
    "proposal_executed",
    "proposal_cancelled",
    "proposal_expired",
    "proposal_vetoed",
    "proposal_action_set",
    "action_executed",
    "transfer",
    "mint",
    "burn",
    "approve",
    "admin_transferred",
    "admin_transfer_proposed",
    "admin_transfer_cancelled",
    "delegated",
    "contract_initialized",
    "contract_paused",
    "contract_unpaused",
    "guardian_changed",
    "deposit_refunded",
    "deposit_forfeited",
    "target_allowlist_updated",
    "proposal_deposit_updated",
    "proposer_cooldown_updated",
    "upgraded",
    "stake",
    "stake_increased",
    "stake_extended",
    "unstake",
)

_TOPIC_SET: frozenset[str] = frozenset(EVENT_TOPICS)

# ---------------------------------------------------------------------------
# Error
# ---------------------------------------------------------------------------


class EventDecodeError(ValueError):
    """A known topic whose value could not be decoded.

    Unknown topics never raise — they return ``None`` from :func:`decode_event`.
    """

    def __init__(self, topic: str, detail: str) -> None:
        super().__init__(f'Cannot decode "{topic}" event: {detail}')
        self.topic = topic

# ---------------------------------------------------------------------------
# Event dataclasses
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DelegatedEvent:
    type: str  # "delegated"
    delegator: str
    delegatee: str


@dataclass(frozen=True)
class ContractInitializedEvent:
    type: str  # "contract_initialized"
    admin: str
    guardian: str
    token: str
    quorum_bps: int
    voting_period: int
    timelock_period: int
    execution_grace_period: int
    proposal_threshold: int


@dataclass(frozen=True)
class ContractPauseEvent:
    type: str  # "contract_paused" | "contract_unpaused"
    caller: str


@dataclass(frozen=True)
class ProposalCreatedEvent:
    type: str  # "proposal_created"
    id: int
    proposer: str
    title: str
    start_ledger: int
    end_ledger: int
    quorum_required: int


@dataclass(frozen=True)
class VoteCastEvent:
    type: str  # "vote_cast"
    proposal_id: int
    voter: str
    support: VoteSupport
    voting_power: int


@dataclass(frozen=True)
class ProposalFinalizedEvent:
    type: str  # "proposal_finalized"
    id: int
    status: ProposalStatus
    for_votes: int
    against_votes: int
    abstain_votes: int


@dataclass(frozen=True)
class ProposalQueuedEvent:
    type: str  # "proposal_queued"
    id: int
    queue_ledger: int


@dataclass(frozen=True)
class ProposalExecutedEvent:
    type: str  # "proposal_executed"
    id: int


@dataclass(frozen=True)
class ProposalCancelledEvent:
    type: str  # "proposal_cancelled"
    id: int
    caller: str


@dataclass(frozen=True)
class ProposalExpiredEvent:
    type: str  # "proposal_expired"
    id: int


@dataclass(frozen=True)
class ProposalVetoedEvent:
    type: str  # "proposal_vetoed"
    id: int
    guardian: str
    reason: str


@dataclass(frozen=True)
class ProposalActionSetEvent:
    type: str  # "proposal_action_set"
    id: int
    target: str
    function: str


@dataclass(frozen=True)
class ActionExecutedEvent:
    type: str  # "action_executed"
    id: int
    index: int
    target: str
    function: str


@dataclass(frozen=True)
class GuardianChangedEvent:
    type: str  # "guardian_changed"
    previous_guardian: str
    new_guardian: str


@dataclass(frozen=True)
class DepositRefundedEvent:
    type: str  # "deposit_refunded"
    id: int
    proposer: str
    amount: int


@dataclass(frozen=True)
class DepositForfeitedEvent:
    type: str  # "deposit_forfeited"
    id: int
    amount: int


@dataclass(frozen=True)
class TargetAllowlistUpdatedEvent:
    type: str  # "target_allowlist_updated"
    admin: str
    target: str
    allowed: bool


@dataclass(frozen=True)
class ProposalDepositUpdatedEvent:
    type: str  # "proposal_deposit_updated"
    amount: int


@dataclass(frozen=True)
class ProposerCooldownUpdatedEvent:
    type: str  # "proposer_cooldown_updated"
    ledgers: int


@dataclass(frozen=True)
class UpgradedEvent:
    type: str  # "upgraded"
    new_wasm_hash: str


@dataclass(frozen=True)
class StakeEvent:
    type: str  # "stake"
    owner: str
    amount: int
    unlock_ledger: int


@dataclass(frozen=True)
class StakeIncreasedEvent:
    type: str  # "stake_increased"
    owner: str
    amount: int
    unlock_ledger: int


@dataclass(frozen=True)
class StakeExtendedEvent:
    type: str  # "stake_extended"
    owner: str
    amount: int
    unlock_ledger: int


@dataclass(frozen=True)
class UnstakeEvent:
    type: str  # "unstake"
    owner: str
    amount: int


@dataclass(frozen=True)
class TransferEvent:
    type: str  # "transfer"
    from_: str  # "from" is a reserved word; callers access raw["from"] directly
    to: str
    amount: int


@dataclass(frozen=True)
class MintEvent:
    type: str  # "mint"
    to: str
    amount: int
    total_supply: int


@dataclass(frozen=True)
class BurnEvent:
    type: str  # "burn"
    from_: str
    amount: int
    total_supply: int


@dataclass(frozen=True)
class ApproveEvent:
    type: str  # "approve"
    owner: str
    spender: str
    amount: int
    expiration_ledger: int


@dataclass(frozen=True)
class AdminTransferredEvent:
    type: str  # "admin_transferred"
    previous_admin: str
    new_admin: str


@dataclass(frozen=True)
class AdminTransferProposedEvent:
    type: str  # "admin_transfer_proposed"
    current_admin: str
    proposed_admin: str


@dataclass(frozen=True)
class AdminTransferCancelledEvent:
    type: str  # "admin_transfer_cancelled"
    admin: str


QuorumEvent = (
    DelegatedEvent
    | ContractInitializedEvent
    | ContractPauseEvent
    | ProposalCreatedEvent
    | VoteCastEvent
    | ProposalFinalizedEvent
    | ProposalQueuedEvent
    | ProposalExecutedEvent
    | ProposalCancelledEvent
    | ProposalExpiredEvent
    | ProposalVetoedEvent
    | ProposalActionSetEvent
    | ActionExecutedEvent
    | GuardianChangedEvent
    | DepositRefundedEvent
    | DepositForfeitedEvent
    | TargetAllowlistUpdatedEvent
    | ProposalDepositUpdatedEvent
    | ProposerCooldownUpdatedEvent
    | UpgradedEvent
    | StakeEvent
    | StakeIncreasedEvent
    | StakeExtendedEvent
    | UnstakeEvent
    | TransferEvent
    | MintEvent
    | BurnEvent
    | ApproveEvent
    | AdminTransferredEvent
    | AdminTransferProposedEvent
    | AdminTransferCancelledEvent
)

# ---------------------------------------------------------------------------
# Raw event shape
# ---------------------------------------------------------------------------


@dataclass
class RawContractEvent:
    """The parts of an RPC event the decoder needs.

    Matches the shape of ``SorobanRpc.GetEventsResponse.events[n]`` so a live
    subscription result can be passed straight through after adapting the two
    fields.
    """

    topic: list[xdr.SCVal]
    value: xdr.SCVal

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _topic_name(topic: list[xdr.SCVal] | None) -> str | None:
    """Return the first topic entry as a string, or None when it is not a symbol."""
    if not topic:
        return None
    head = topic[0]
    if head.type != xdr.SCValType.SCV_SYMBOL:
        return None
    native = scval.to_native(head)
    return native if isinstance(native, str) else None


def _struct(value: xdr.SCVal, topic: str) -> dict[str, Any]:
    """Decode *value* as a struct map, raising EventDecodeError when it is not one."""
    try:
        native = scval.to_native(value)
    except Exception as exc:
        raise EventDecodeError(topic, f"value is not decodable ({exc})") from exc
    if not isinstance(native, dict):
        raise EventDecodeError(topic, "value is not a struct")
    return _unwrap(native)  # type: ignore[return-value]


def _unwrap(value: Any) -> Any:
    """Recursively convert Address objects to their string representation."""
    if isinstance(value, Address):
        return value.address
    if isinstance(value, dict):
        return {k: _unwrap(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_unwrap(item) for item in value]
    return value


def _field(raw: dict[str, Any], key: str, topic: str) -> Any:
    value = raw.get(key)
    if value is None and key not in raw:
        raise EventDecodeError(topic, f'missing field "{key}"')
    return value


def _unit_variant(raw: dict[str, Any], key: str, topic: str) -> str:
    """Decode a one-element enum variant ``['Queued']`` → ``'Queued'``."""
    value = _field(raw, key, topic)
    if isinstance(value, list) and len(value) == 1 and isinstance(value[0], str):
        return value[0]
    if isinstance(value, str):
        return value
    raise EventDecodeError(topic, f'field "{key}" is not a unit enum variant')

# ---------------------------------------------------------------------------
# Public decoder
# ---------------------------------------------------------------------------


def decode_event(event: RawContractEvent) -> QuorumEvent | None:
    """Decode one raw event.

    Returns the typed event dataclass, or ``None`` when the topic is not one
    this SDK knows (including non-symbol topics) — unknown events are silently
    dropped, never raised on.

    Raises :class:`EventDecodeError` when a *known* topic has a malformed value.
    """
    topic = _topic_name(getattr(event, "topic", None))
    if topic is None or topic not in _TOPIC_SET:
        return None

    raw = _struct(event.value, topic)

    if topic == "delegated":
        return DelegatedEvent(
            type="delegated",
            delegator=_field(raw, "delegator", topic),
            delegatee=_field(raw, "delegatee", topic),
        )
    if topic == "contract_initialized":
        return ContractInitializedEvent(
            type="contract_initialized",
            admin=_field(raw, "admin", topic),
            guardian=_field(raw, "guardian", topic),
            token=_field(raw, "token", topic),
            quorum_bps=int(_field(raw, "quorum_bps", topic)),
            voting_period=int(_field(raw, "voting_period", topic)),
            timelock_period=int(_field(raw, "timelock_period", topic)),
            execution_grace_period=int(_field(raw, "execution_grace_period", topic)),
            proposal_threshold=int(_field(raw, "proposal_threshold", topic)),
        )
    if topic in ("contract_paused", "contract_unpaused"):
        return ContractPauseEvent(
            type=topic,
            caller=_field(raw, "caller", topic),
        )
    if topic == "proposal_created":
        return ProposalCreatedEvent(
            type="proposal_created",
            id=int(_field(raw, "id", topic)),
            proposer=_field(raw, "proposer", topic),
            title=_field(raw, "title", topic),
            start_ledger=int(_field(raw, "start_ledger", topic)),
            end_ledger=int(_field(raw, "end_ledger", topic)),
            quorum_required=int(_field(raw, "quorum_required", topic)),
        )
    if topic == "vote_cast":
        return VoteCastEvent(
            type="vote_cast",
            proposal_id=int(_field(raw, "proposal_id", topic)),
            voter=_field(raw, "voter", topic),
            support=int(_field(raw, "support", topic)),  # type: ignore[arg-type]
            voting_power=int(_field(raw, "voting_power", topic)),
        )
    if topic == "proposal_finalized":
        return ProposalFinalizedEvent(
            type="proposal_finalized",
            id=int(_field(raw, "id", topic)),
            status=_unit_variant(raw, "status", topic),  # type: ignore[arg-type]
            for_votes=int(_field(raw, "for_votes", topic)),
            against_votes=int(_field(raw, "against_votes", topic)),
            abstain_votes=int(_field(raw, "abstain_votes", topic)),
        )
    if topic == "proposal_queued":
        return ProposalQueuedEvent(
            type="proposal_queued",
            id=int(_field(raw, "id", topic)),
            queue_ledger=int(_field(raw, "queue_ledger", topic)),
        )
    if topic == "proposal_executed":
        return ProposalExecutedEvent(
            type="proposal_executed",
            id=int(_field(raw, "id", topic)),
        )
    if topic == "proposal_cancelled":
        return ProposalCancelledEvent(
            type="proposal_cancelled",
            id=int(_field(raw, "id", topic)),
            caller=_field(raw, "caller", topic),
        )
    if topic == "proposal_expired":
        return ProposalExpiredEvent(
            type="proposal_expired",
            id=int(_field(raw, "id", topic)),
        )
    if topic == "proposal_vetoed":
        return ProposalVetoedEvent(
            type="proposal_vetoed",
            id=int(_field(raw, "id", topic)),
            guardian=_field(raw, "guardian", topic),
            reason=_field(raw, "reason", topic),
        )
    if topic == "proposal_action_set":
        return ProposalActionSetEvent(
            type="proposal_action_set",
            id=int(_field(raw, "id", topic)),
            target=_field(raw, "target", topic),
            function=_field(raw, "function", topic),
        )
    if topic == "action_executed":
        return ActionExecutedEvent(
            type="action_executed",
            id=int(_field(raw, "id", topic)),
            index=int(_field(raw, "index", topic)),
            target=_field(raw, "target", topic),
            function=_field(raw, "function", topic),
        )
    if topic == "guardian_changed":
        return GuardianChangedEvent(
            type="guardian_changed",
            previous_guardian=_field(raw, "previous_guardian", topic),
            new_guardian=_field(raw, "new_guardian", topic),
        )
    if topic == "deposit_refunded":
        return DepositRefundedEvent(
            type="deposit_refunded",
            id=int(_field(raw, "id", topic)),
            proposer=_field(raw, "proposer", topic),
            amount=int(_field(raw, "amount", topic)),
        )
    if topic == "deposit_forfeited":
        return DepositForfeitedEvent(
            type="deposit_forfeited",
            id=int(_field(raw, "id", topic)),
            amount=int(_field(raw, "amount", topic)),
        )
    if topic == "target_allowlist_updated":
        return TargetAllowlistUpdatedEvent(
            type="target_allowlist_updated",
            admin=_field(raw, "admin", topic),
            target=_field(raw, "target", topic),
            allowed=bool(_field(raw, "allowed", topic)),
        )
    if topic == "proposal_deposit_updated":
        return ProposalDepositUpdatedEvent(
            type="proposal_deposit_updated",
            amount=int(_field(raw, "amount", topic)),
        )
    if topic == "proposer_cooldown_updated":
        return ProposerCooldownUpdatedEvent(
            type="proposer_cooldown_updated",
            ledgers=int(_field(raw, "ledgers", topic)),
        )
    if topic == "upgraded":
        return UpgradedEvent(
            type="upgraded",
            new_wasm_hash=_field(raw, "new_wasm_hash", topic),
        )
    if topic == "stake":
        return StakeEvent(
            type="stake",
            owner=_field(raw, "owner", topic),
            amount=int(_field(raw, "amount", topic)),
            unlock_ledger=int(_field(raw, "unlock_ledger", topic)),
        )
    if topic == "stake_increased":
        return StakeIncreasedEvent(
            type="stake_increased",
            owner=_field(raw, "owner", topic),
            amount=int(_field(raw, "amount", topic)),
            unlock_ledger=int(_field(raw, "unlock_ledger", topic)),
        )
    if topic == "stake_extended":
        return StakeExtendedEvent(
            type="stake_extended",
            owner=_field(raw, "owner", topic),
            amount=int(_field(raw, "amount", topic)),
            unlock_ledger=int(_field(raw, "unlock_ledger", topic)),
        )
    if topic == "unstake":
        return UnstakeEvent(
            type="unstake",
            owner=_field(raw, "owner", topic),
            amount=int(_field(raw, "amount", topic)),
        )
    if topic == "transfer":
        return TransferEvent(
            type="transfer",
            from_=_field(raw, "from", topic),
            to=_field(raw, "to", topic),
            amount=int(_field(raw, "amount", topic)),
        )
    if topic == "mint":
        return MintEvent(
            type="mint",
            to=_field(raw, "to", topic),
            amount=int(_field(raw, "amount", topic)),
            total_supply=int(_field(raw, "total_supply", topic)),
        )
    if topic == "burn":
        return BurnEvent(
            type="burn",
            from_=_field(raw, "from", topic),
            amount=int(_field(raw, "amount", topic)),
            total_supply=int(_field(raw, "total_supply", topic)),
        )
    if topic == "approve":
        return ApproveEvent(
            type="approve",
            owner=_field(raw, "owner", topic),
            spender=_field(raw, "spender", topic),
            amount=int(_field(raw, "amount", topic)),
            expiration_ledger=int(_field(raw, "expiration_ledger", topic)),
        )
    if topic == "admin_transferred":
        return AdminTransferredEvent(
            type="admin_transferred",
            previous_admin=_field(raw, "previous_admin", topic),
            new_admin=_field(raw, "new_admin", topic),
        )
    if topic == "admin_transfer_proposed":
        return AdminTransferProposedEvent(
            type="admin_transfer_proposed",
            current_admin=_field(raw, "current_admin", topic),
            proposed_admin=_field(raw, "proposed_admin", topic),
        )
    if topic == "admin_transfer_cancelled":
        return AdminTransferCancelledEvent(
            type="admin_transfer_cancelled",
            admin=_field(raw, "admin", topic),
        )
    return None  # pragma: no cover — exhausted by the topic registry check above


def decode_events(events: Sequence[RawContractEvent]) -> list[QuorumEvent]:
    """Decode a batch of events, dropping any topic this SDK does not know."""
    result: list[QuorumEvent] = []
    for event in events:
        decoded = decode_event(event)
        if decoded is not None:
            result.append(decoded)
    return result
