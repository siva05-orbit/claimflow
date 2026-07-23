"""Stage 1 (Decompose) tests: body segmentation, attachment OCR, region
addressability, and basic thread grouping (PLAN.md Stage 1)."""

from datetime import datetime, timedelta, timezone

from claimflow.adapters import dev_deps
from claimflow.models.document import DocumentSource
from claimflow.models.envelope import Attachment, RawMessage
from claimflow.pipeline.deps import PipelineDeps
from claimflow.pipeline.nodes import PipelineNodes


def _msg(message_id="m1", thread_id="t1", body="line one\n\nline two", attachments=None,
         received_at=None):
    return RawMessage(
        message_id=message_id,
        thread_id=thread_id,
        body_text=body,
        attachments=attachments or [],
        received_at=received_at or datetime(2026, 1, 1, tzinfo=timezone.utc),
        raw_bytes=f"raw-{message_id}".encode(),
    )


def _decompose(state, messages):
    nodes = PipelineNodes(dev_deps(messages))
    return nodes.decompose(state)


def test_body_becomes_a_document_with_regions():
    msg = _msg(body="Policy MOT-123\nCar KA01AB1234 damaged")
    result = _decompose({"message_id": "m1", "thread_id": "t1"}, [msg])

    docs = result["documents"]
    body = docs[0]
    assert body.source == DocumentSource.BODY
    assert len(body.regions) == 2
    # char offsets resolve back to the exact source text
    r = body.regions[0]
    assert msg.body_text[r.char_start:r.char_end] == r.text == "Policy MOT-123"


def test_blank_lines_do_not_produce_regions():
    msg = _msg(body="one\n\n\ntwo")
    result = _decompose({"message_id": "m1", "thread_id": "t1"}, [msg])
    assert len(result["documents"][0].regions) == 2


def test_text_attachment_is_ocrd_into_regions():
    att = Attachment(filename="estimate.txt", mime_type="text/plain",
                     content=b"Repair estimate\nTotal 45000")
    msg = _msg(attachments=[att])
    result = _decompose({"message_id": "m1", "thread_id": "t1"}, [msg])

    docs = result["documents"]
    assert len(docs) == 2
    attach_doc = docs[1]
    assert attach_doc.source == DocumentSource.ATTACHMENT
    assert attach_doc.filename == "estimate.txt"
    assert [r.text for r in attach_doc.regions] == ["Repair estimate", "Total 45000"]


def test_region_addresses_are_unique_within_a_document():
    att = Attachment(filename="a.txt", mime_type="text/plain", content=b"x\ny\nz")
    msg = _msg(attachments=[att])
    result = _decompose({"message_id": "m1", "thread_id": "t1"}, [msg])
    for doc in result["documents"]:
        ids = [r.region_id for r in doc.regions]
        assert len(ids) == len(set(ids))


def test_binary_attachment_yields_no_regions_but_is_not_dropped():
    # PNG magic bytes -> sniffed as image/png -> dev OCR can't read it (honest)
    att = Attachment(filename="photo.png", mime_type="application/octet-stream",
                     content=b"\x89PNG\r\n\x1a\n\x00\x00")
    msg = _msg(attachments=[att])
    result = _decompose({"message_id": "m1", "thread_id": "t1"}, [msg])

    attach_doc = result["documents"][1]
    assert attach_doc.mime_type == "image/png"   # sniffed, not the declared type
    assert attach_doc.regions == []


def test_thread_grouping_picks_latest_message_as_primary():
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    old = _msg(message_id="old", body="old body", received_at=base)
    new = _msg(message_id="new", body="newest body", received_at=base + timedelta(days=1))
    # state message_id not in thread -> fall back to latest
    nodes = PipelineNodes(dev_deps([old, new]))
    result = nodes.decompose({"message_id": "missing", "thread_id": "t1"})
    assert result["documents"][0].text == "newest body"
