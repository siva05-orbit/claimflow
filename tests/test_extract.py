"""Stage 3 (Extract) tests (PLAN.md Stage 3)."""

from claimflow.adapters import dev_deps
from claimflow.lines.motor import MotorOwnDamageClaim
from claimflow.models.document import Document, DocumentSource
from claimflow.pipeline.nodes import PipelineNodes
from claimflow.segmentation import segment_into_regions


def _body(text: str) -> Document:
    return Document(document_id="body", source=DocumentSource.BODY, mime_type="text/plain",
                    text=text, regions=segment_into_regions(text, prefix="b"))


def _extract(line: str, documents):
    nodes = PipelineNodes(dev_deps([]))
    return nodes.extract({"line_of_business": line, "documents": documents})


def test_undetermined_line_skips_extraction():
    out = _extract("undetermined", [_body("something")])
    assert out["extracted_claim"] is None
    assert "skipped" in out["notes"][0]


def test_motor_extract_returns_line_schema():
    out = _extract("motor", [_body("Policy MOT-99887, vehicle KA01AB1234")])
    assert isinstance(out["extracted_claim"], MotorOwnDamageClaim)


def test_dev_extractor_fills_policy_number_with_resolvable_citation():
    out = _extract("motor", [_body("Policy MOT-99887 for my accident")])
    claim = out["extracted_claim"]
    assert claim.policy_number.value == "MOT-99887"
    assert claim.policy_number.is_missing is False
    # citation resolves back to the body document + a real region
    assert claim.policy_number.citation.document_id == "body"
    assert claim.policy_number.citation.region_id is not None


def test_dev_extractor_fills_vehicle_registration():
    out = _extract("motor", [_body("vehicle KA01AB1234 damaged, policy MOT-99887")])
    claim = out["extracted_claim"]
    assert claim.vehicle_registration_number.value == "KA01AB1234"
    assert claim.policy_number.value == "MOT-99887"


def test_still_missing_required_fields_are_reported():
    out = _extract("motor", [_body("Policy MOT-99887")])
    claim = out["extracted_claim"]
    # claimant_name, loss_date, etc. were not extractable -> still missing
    assert "claimant_name" in claim.missing_required()
    assert "policy_number" not in claim.missing_required()


def test_note_reports_counts():
    out = _extract("motor", [_body("Policy MOT-99887, vehicle KA01AB1234")])
    assert "2 field(s) cited" in out["notes"][0]
