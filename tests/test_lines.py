"""Line-of-business registry + profile tests (PLAN.md multi-line scope)."""

from claimflow.lines import LINE_REGISTRY, get_profile, known_lines
from claimflow.models.base_claim import BaseClaim


def test_all_four_lines_registered():
    assert set(known_lines()) == {"motor", "health", "property", "life"}


def test_get_profile_unknown_returns_none():
    assert get_profile("marine") is None
    assert get_profile(None) is None
    assert get_profile("") is None


def test_each_profile_is_wellformed():
    for line_id, profile in LINE_REGISTRY.items():
        assert profile.id == line_id
        assert issubclass(profile.schema, BaseClaim)
        assert len(profile.duplicate_key) >= 2
        assert profile.checklist["documents"]          # non-empty checklist
        assert profile.routing_rules["rules"]          # non-empty routing


def test_duplicate_keys_are_line_specific():
    assert get_profile("motor").duplicate_key == ("policy_number", "loss_date", "vehicle_registration_number")
    assert get_profile("health").duplicate_key == ("policy_number", "admission_date", "patient_name")
    assert get_profile("property").duplicate_key == ("policy_number", "loss_date", "risk_address")
    assert get_profile("life").duplicate_key == ("policy_number", "event_type", "life_assured_name")


def test_high_stakes_and_required_are_subsets_of_schema_fields():
    for profile in LINE_REGISTRY.values():
        field_names = set(profile.schema.model_fields)
        assert profile.schema.HIGH_STAKES_FIELDS <= field_names
        assert profile.schema.REQUIRED_FIELDS <= field_names


def test_bare_claim_reports_all_required_missing():
    for profile in LINE_REGISTRY.values():
        claim = profile.schema()
        assert set(claim.missing_required()) == set(profile.schema.REQUIRED_FIELDS)
