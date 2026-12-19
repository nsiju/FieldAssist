from datetime import date

from src.conversation_checklist import generate_conversation_checklist
from src.data_loader import load_fieldassist_data
from src.visit_repository import RecordedVisit, VisitRepository


def test_bdm_selection_checklist_record_followup_workflow(tmp_path):
    data = load_fieldassist_data("data")
    bdm_code = "BDM004"
    bdm = data.bdms[data.bdms["BDM Code"] == bdm_code].iloc[0]
    territory = bdm["Territory Normalized"]
    outlets = data.outlets[data.outlets["Territory"] == territory]
    selected_outlet = "OA0038"

    assert selected_outlet in set(outlets["Outlet Code"])
    checklist = generate_conversation_checklist(selected_outlet, data)
    completed = [point["id"] for point in checklist if point["id"] in {"zero_billing", "restart_order"}]

    repository = VisitRepository(tmp_path / "workflow.db")
    visit = RecordedVisit(
        visit_id="FA-WORKFLOW-001",
        submission_key="workflow-key-001",
        bdm_code=bdm_code,
        outlet_code=selected_outlet,
        recorded_at="2026-12-19T14:35:00",
        completed_checklist_items=completed,
        checklist_responses={"zero_billing": "Demand has slowed"},
        business_challenges="Lower customer demand",
        owner_feedback="Owner will review a smaller order",
        agreed_actions="Call next week",
        next_order_details="Voluntary discussion only",
        next_order_units=5,
        next_order_value=310000,
        follow_up_date="2026-12-26",
    )

    assert repository.insert_visit(visit) is True
    assert repository.insert_visit(visit) is False

    retrieved = repository.get_visits_for_bdm(bdm_code)
    assert len(retrieved) == 1
    assert retrieved[0].outlet_code == selected_outlet
    assert retrieved[0].completed_checklist_items == completed

    pending = repository.get_pending_followups(bdm_code, date(2026, 12, 19))
    assert len(pending) == 1
    assert pending[0].follow_up_date == "2026-12-26"


def test_manual_trace_oa0006_from_csv_to_recorded_visit(tmp_path):
    data = load_fieldassist_data("data")
    billing = data.billing[
        (data.billing["Outlet Code"] == "OA0006")
    ].sort_values("Month Parsed")
    assert billing.iloc[-1]["Month"] == "2026-06"
    assert int(billing.iloc[-1]["Value"]) == 372000
    assert int(billing.iloc[-2]["Value"]) == 1161000

    from src.prioritisation import build_outlet_recommendation
    from src.conversation_checklist import generate_conversation_checklist

    recommendation = build_outlet_recommendation("OA0006", data)
    assert recommendation["priority_level"] == "Medium"
    assert recommendation["recent_billing_performance"]["month_over_month_change_pct"] == -67.95865633074936

    checklist = generate_conversation_checklist("OA0006", data)
    assert len(checklist) <= 5
    assert any(point["id"] == "decline_causes" for point in checklist)

    repository = VisitRepository(tmp_path / "oa0006.db")
    visit = RecordedVisit(
        visit_id="FA-OA0006-AUDIT",
        submission_key="oa0006-audit-key",
        bdm_code="BDM009",
        outlet_code="OA0006",
        recorded_at="2026-12-19T15:00:00",
        completed_checklist_items=["decline_causes"],
        checklist_responses={"decline_causes": "Owner reported lower demand"},
        business_challenges="Lower demand",
        owner_feedback="Owner will review stock",
        agreed_actions="Call back and discuss a recovery order",
        next_order_details="",
        next_order_units=None,
        next_order_value=None,
        follow_up_date="2026-12-26",
    )
    assert repository.insert_visit(visit) is True
    assert repository.get_visits_for_outlet("OA0006")[0].visit_id == "FA-OA0006-AUDIT"
