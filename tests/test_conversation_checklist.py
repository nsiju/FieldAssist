from src.conversation_checklist import generate_conversation_checklist
from src.data_loader import load_fieldassist_data


def test_declining_outlet_checklist_is_specific():
    data = load_fieldassist_data("data")
    checklist = generate_conversation_checklist("OA0006", data)

    assert len(checklist) <= 5
    combined = " ".join(point["prompt"] for point in checklist)
    assert "₹1,161,000" in combined
    assert "₹372,000" in combined
    assert "led to this change" in combined
    assert any(point["id"] == "decline_recovery" for point in checklist)
    assert any(point["id"] == "category_premium" for point in checklist)


def test_explicit_zero_outlet_has_restart_questions():
    data = load_fieldassist_data("data")
    checklist = generate_conversation_checklist("OA0038", data)

    combined = " ".join(point["prompt"] for point in checklist)
    assert "₹0" in combined
    assert "2026-07" in combined
    assert any(point["id"] == "restart_order" for point in checklist)
    assert any(point["id"] == "category_mobile" for point in checklist)


def test_no_billing_history_is_not_described_as_zero():
    data = load_fieldassist_data("data")
    checklist = generate_conversation_checklist("OA0443", data)

    combined = " ".join(point["prompt"] for point in checklist)
    assert "No billing is recorded" in combined
    assert "confirmed zero" not in combined.lower()
    assert any(point["id"] == "restart_relationship" for point in checklist)
    assert any(point["id"] == "status_check" for point in checklist)


def test_checklist_differs_by_category_and_profile():
    data = load_fieldassist_data("data")
    premium = generate_conversation_checklist("OA0006", data)
    mobile = generate_conversation_checklist("OA0038", data)
    general = generate_conversation_checklist("OA0443", data)

    assert any(point["id"] == "category_premium" for point in premium)
    assert any(point["id"] == "category_mobile" for point in mobile)
    assert any(point["id"] == "category_general" for point in general)

    ids = {
        tuple(point["id"] for point in profile)
        for profile in (premium, mobile, general)
    }
    assert len(ids) == 3


def test_checklist_never_exceeds_five_unique_points():
    data = load_fieldassist_data("data")
    for outlet_code in ("OA0006", "OA0016", "OA0038", "OA0443", "OA0101"):
        checklist = generate_conversation_checklist(outlet_code, data)
        assert 1 <= len(checklist) <= 5
        assert len({point["id"] for point in checklist}) == len(checklist)
