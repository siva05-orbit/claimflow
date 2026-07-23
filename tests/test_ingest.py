"""Stage 0 (Ingest) tests: raw archive with content hash, and dedupe on
message-id + content hash (PLAN.md Stage 0)."""

from claimflow.adapters import dev_deps
from claimflow.adapters.storage_memory import InMemoryStorage
from claimflow.hashing import sha256_hex
from claimflow.models.envelope import RawMessage
from claimflow.pipeline import build_graph


def _msg(message_id="m1", thread_id="t1", raw=b"hello-world") -> RawMessage:
    return RawMessage(message_id=message_id, thread_id=thread_id, raw_bytes=raw)


def _run(graph, msg):
    return graph.invoke({"message_id": msg.message_id, "thread_id": msg.thread_id})


def test_new_message_is_archived_with_content_hash():
    msg = _msg(raw=b"a claim email")
    graph = build_graph(dev_deps([msg]))
    result = _run(graph, msg)

    assert result["is_duplicate"] is False
    ref = result["envelope_ref"]
    assert ref.content_hash == sha256_hex(b"a claim email")
    assert ref.message_id == "m1"


def test_redelivered_same_message_id_is_deduped():
    msg = _msg()
    graph = build_graph(dev_deps([msg]))
    _run(graph, msg)               # first delivery archives
    result = _run(graph, msg)      # second delivery is a duplicate

    assert result["is_duplicate"] is True
    notes = " ".join(result["notes"])
    assert "duplicate" in notes
    # deduped run must NOT proceed to decompose
    assert "stage1 decompose" not in notes


def test_dedupe_matches_on_content_hash_across_message_ids():
    # same bytes re-sent under a different message-id is still a duplicate
    a = _msg(message_id="a", raw=b"identical body")
    b = _msg(message_id="b", raw=b"identical body")
    graph = build_graph(dev_deps([a, b]))
    _run(graph, a)
    result = _run(graph, b)

    assert result["is_duplicate"] is True


def test_storage_is_write_once_content_addressed():
    storage = InMemoryStorage()
    ref1 = storage.archive(b"same", {"message_id": "x"})
    ref2 = storage.archive(b"same", {"message_id": "y"})
    # identical content -> identical storage key (WORM, content-addressed)
    assert ref1.storage_key == ref2.storage_key
    assert storage.get(ref1) == b"same"
