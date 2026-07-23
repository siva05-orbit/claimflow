"""Demo entry point: build the ClaimFlow pipeline graph and run a synthetic
email through it.

    uv run main.py

Uses the in-memory dev adapters (no Gmail / cloud / OCR / LLM needed). Shows
Stage 0 ingest for real (archive + content hash), then re-runs the same
message to show dedupe short-circuiting the pipeline.
"""

from claimflow.adapters import dev_deps
from claimflow.models.envelope import RawMessage
from claimflow.pipeline import build_graph


def _synthetic_message() -> RawMessage:
    raw = (
        b"From: driver@example.com\r\n"
        b"Subject: Accident claim - KA01AB1234\r\n\r\n"
        b"My car was damaged yesterday. Policy MOT-99887. Estimate attached.\r\n"
    )
    return RawMessage(
        message_id="demo-1",
        thread_id="thread-1",
        sender="driver@example.com",
        subject="Accident claim - KA01AB1234",
        body_text="My vehicle KA01AB1234 had an accident yesterday. Policy MOT-99887. Repair estimate attached.",
        raw_bytes=raw,
    )


def main() -> None:
    message = _synthetic_message()
    deps = dev_deps([message])
    graph = build_graph(deps)

    print("Compiled ClaimFlow pipeline graph (mermaid):\n")
    print(graph.get_graph().draw_mermaid())

    print("\n=== First run (new email) ===")
    result = graph.invoke({"message_id": message.message_id, "thread_id": message.thread_id})
    print(f"archived at: {result['envelope_ref'].storage_key}")
    for note in result.get("notes", []):
        print(f"  - {note}")

    claim = result.get("extracted_claim")
    if claim is not None:
        print("\nExtracted (cited) fields:")
        for name, field in claim._cited_fields().items():
            if not field.is_missing:
                print(f"  {name} = {field.value!r}  cite=({field.citation.document_id}:{field.citation.region_id})")

    routing = result.get("routing")
    if routing is not None:
        print(f"\nRouted to: {routing.department_name}  (severity: {routing.severity})")
    ack = result.get("acknowledgement")
    if ack is not None:
        print(f"\nDrafted acknowledgement (sent={ack.sent}):")
        for line in ack.body_text.splitlines():
            print(f"  {line}")

    print("\n=== Second run (same email -> dedupe) ===")
    result = graph.invoke({"message_id": message.message_id, "thread_id": message.thread_id})
    print(f"is_duplicate: {result['is_duplicate']}")
    for note in result.get("notes", []):
        print(f"  - {note}")


if __name__ == "__main__":
    main()
