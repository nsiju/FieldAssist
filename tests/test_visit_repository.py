from datetime import date, datetime

from src.visit_repository import RecordedVisit, VisitRepository, VisitValidationError
import pytest


def make_visit(tmp_path, visit_id="FV-TEST-001", submission_key="submit-001"):
    return RecordedVisit(
        visit_id=visit_id,
        submission_key=submission_key,
        bdm_code="BDM004",
        outlet_code="OA0038",
        recorded_at="2026-12-19T10:30:00",
        completed_checklist_items=["zero_billing", "restart_order"],
        checklist_responses={"zero_billing": "Demand is lower"},
        business_challenges="Customer demand is lower",
        owner_feedback="Owner wants a smaller order",
        agreed_actions="Share scheme and confirm 10 units",
        next_order_details="Voluntary next-order discussion",
        next_order_units=10,
        next_order_value=620000,
        follow_up_date="2026-12-26",
    )


def test_insert_and_retrieve_visit(tmp_path):
    repository = VisitRepository(tmp_path / "visits.db")
    visit = make_visit(tmp_path)

    assert repository.insert_visit(visit) is True
    retrieved = repository.get_visits_for_bdm("BDM004")

    assert len(retrieved) == 1
    assert retrieved[0].visit_id == "FV-TEST-001"
    assert retrieved[0].completed_checklist_items == ["zero_billing", "restart_order"]
    assert retrieved[0].next_order_units == 10


def test_duplicate_visit_id_and_submission_are_rejected(tmp_path):
    repository = VisitRepository(tmp_path / "visits.db")
    first = make_visit(tmp_path)

    assert repository.insert_visit(first) is True
    assert repository.insert_visit(first) is False
    assert repository.insert_visit(make_visit(tmp_path, visit_id="FV-TEST-002", submission_key="submit-001")) is False
    assert repository.get_visits_for_bdm("BDM004")[0].visit_id == "FV-TEST-001"


def test_pending_followups_are_bdm_scoped_and_sorted(tmp_path):
    repository = VisitRepository(tmp_path / "visits.db")
    first = make_visit(tmp_path)
    second = RecordedVisit(
        visit_id="FV-TEST-002",
        submission_key="submit-002",
        bdm_code="BDM004",
        outlet_code="OA0006",
        recorded_at="2026-12-19T11:30:00",
        completed_checklist_items=["decline_recovery"],
        checklist_responses={},
        business_challenges="Margin pressure",
        owner_feedback="Will review stock",
        agreed_actions="Call back",
        next_order_details="",
        next_order_units=None,
        next_order_value=None,
        follow_up_date="2026-12-22",
    )
    repository.insert_visit(first)
    repository.insert_visit(second)

    followups = repository.get_pending_followups("BDM004", date(2026, 12, 19))

    assert [item.follow_up_date for item in followups] == ["2026-12-22", "2026-12-26"]
    assert repository.get_pending_followups("BDM001", date(2026, 12, 19)) == []


def test_persistence_across_repository_instances(tmp_path):
    database = tmp_path / "persist.db"
    first_repository = VisitRepository(database)
    assert first_repository.insert_visit(make_visit(tmp_path)) is True

    reopened_repository = VisitRepository(database)
    assert len(reopened_repository.get_visits_for_bdm("BDM004")) == 1


def test_negative_optional_order_values_are_rejected(tmp_path):
    repository = VisitRepository(tmp_path / "visits.db")
    visit = make_visit(tmp_path)
    invalid = RecordedVisit(
        **{
            **visit.__dict__,
            "next_order_units": -1,
        }
    )
    with pytest.raises(VisitValidationError):
        repository.insert_visit(invalid)


def test_past_followup_date_is_rejected(tmp_path):
    repository = VisitRepository(tmp_path / "visits.db")
    visit = make_visit(tmp_path)
    invalid = RecordedVisit(
        **{
            **visit.__dict__,
            "follow_up_date": "2026-12-18",
        }
    )
    with pytest.raises(VisitValidationError):
        repository.insert_visit(invalid)


def test_overdue_followup_remains_pending(tmp_path):
    repository = VisitRepository(tmp_path / "overdue.db")
    visit = make_visit(tmp_path)
    overdue = RecordedVisit(
        **{
            **visit.__dict__,
            "visit_id": "FV-OVERDUE",
            "submission_key": "submit-overdue",
            "recorded_at": "2026-12-01T10:00:00",
            "follow_up_date": "2026-12-10",
        }
    )
    assert repository.insert_visit(overdue) is True

    pending = repository.get_pending_followups("BDM004", date(2026, 12, 19))
    assert len(pending) == 1
    assert pending[0].follow_up_date == "2026-12-10"
