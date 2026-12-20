"""Tests for quorum_sdk.events — parity with sdk/test/events.test.ts.

The shared fixture at sdk/test/fixtures/events.json contains one entry per
event topic.  Each entry stores pre-encoded XDR and the expected decoded
dict so the TS and Python decoders stay byte-for-byte compatible.
"""

import json
from dataclasses import asdict
from pathlib import Path

import pytest
from stellar_sdk import scval, xdr

from quorum_sdk.events import (
    EVENT_TOPICS,
    EventDecodeError,
    RawContractEvent,
    decode_event,
    decode_events,
)

FIXTURE_PATH = Path(__file__).resolve().parents[2] / "test/fixtures/events.json"
FIXTURE = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
VOTER = FIXTURE["voter"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _raw(topic_xdr: str, value_xdr: str) -> RawContractEvent:
    return RawContractEvent(
        topic=[xdr.SCVal.from_xdr(topic_xdr)],
        value=xdr.SCVal.from_xdr(value_xdr),
    )


def _normalise(d: dict) -> dict:
    """Make a decoded dataclass dict comparable to the fixture expected dict.

    The dataclasses use ``from_`` for fields whose contract name is ``from``
    (a Python keyword).  Map it back for comparison.
    """
    out = {}
    for k, v in d.items():
        out["from" if k == "from_" else k] = v
    return out


# ---------------------------------------------------------------------------
# Parametrised: every topic in the shared fixture decodes correctly
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("entry", FIXTURE["events"], ids=[e["topic"] for e in FIXTURE["events"]])
def test_decode_event_matches_fixture(entry):
    raw = _raw(entry["topic_xdr"], entry["value_xdr"])
    result = decode_event(raw)
    assert result is not None, f"decode_event returned None for topic {entry['topic']!r}"
    decoded = _normalise(asdict(result))
    assert decoded == entry["expected"]


# ---------------------------------------------------------------------------
# Coverage: every EVENT_TOPICS entry has a fixture row
# ---------------------------------------------------------------------------

def test_fixture_covers_every_declared_topic():
    fixture_topics = {e["topic"] for e in FIXTURE["events"]}
    assert fixture_topics == set(EVENT_TOPICS), (
        f"Topics in fixture but not EVENT_TOPICS: {fixture_topics - set(EVENT_TOPICS)}\n"
        f"Topics in EVENT_TOPICS but not fixture: {set(EVENT_TOPICS) - fixture_topics}"
    )


# ---------------------------------------------------------------------------
# Unknown / non-symbol topics — mirroring the TS "unknown events" suite
# ---------------------------------------------------------------------------

def _sym(s: str) -> xdr.SCVal:
    return scval.to_symbol(s)


def _u64(n: int) -> xdr.SCVal:
    return scval.to_uint64(n)


def _struct(fields: dict) -> xdr.SCVal:
    entries = sorted(fields.items())
    return xdr.SCVal(
        xdr.SCValType.SCV_MAP,
        map=xdr.SCMap([xdr.SCMapEntry(_sym(k), v) for k, v in entries]),
    )


def test_unknown_topic_returns_none():
    raw = RawContractEvent(
        topic=[_sym("something_else")],
        value=_struct({"id": _u64(1)}),
    )
    assert decode_event(raw) is None


def test_non_symbol_first_topic_returns_none():
    raw = RawContractEvent(
        topic=[_u64(1)],
        value=_struct({"id": _u64(1)}),
    )
    assert decode_event(raw) is None


def test_empty_topic_list_returns_none():
    raw = RawContractEvent(
        topic=[],
        value=_struct({"id": _u64(1)}),
    )
    assert decode_event(raw) is None


def test_decode_events_drops_unknown_and_keeps_known():
    known = RawContractEvent(
        topic=[_sym("proposal_executed")],
        value=_struct({"id": _u64(2)}),
    )
    unknown = RawContractEvent(
        topic=[_sym("random_topic")],
        value=_struct({"id": _u64(3)}),
    )
    results = decode_events([unknown, known, unknown])
    assert len(results) == 1
    assert results[0].type == "proposal_executed"  # type: ignore[union-attr]


# ---------------------------------------------------------------------------
# Malformed payloads for known topics — mirroring the TS "malformed" suite
# ---------------------------------------------------------------------------

def test_non_struct_value_raises_event_decode_error():
    raw = RawContractEvent(
        topic=[_sym("proposal_executed")],
        value=scval.to_int32(5),
    )
    with pytest.raises(EventDecodeError):
        decode_event(raw)


def test_missing_field_raises_event_decode_error():
    raw = RawContractEvent(
        topic=[_sym("proposal_executed")],
        value=_struct({"other": _u64(1)}),
    )
    with pytest.raises(EventDecodeError, match='missing field "id"'):
        decode_event(raw)


def test_event_decode_error_exposes_topic():
    raw = RawContractEvent(
        topic=[_sym("vote_cast")],
        value=_struct({"proposal_id": _u64(1)}),
    )
    with pytest.raises(EventDecodeError) as exc_info:
        decode_event(raw)
    assert exc_info.value.topic == "vote_cast"
