import json
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterable


class VisitValidationError(ValueError):
    pass


@dataclass(frozen=True)
class RecordedVisit:
    visit_id: str
    submission_key: str
    bdm_code: str
    outlet_code: str
    recorded_at: str
    completed_checklist_items: list[str]
    checklist_responses: dict[str, str]
    business_challenges: str
    owner_feedback: str
    agreed_actions: str
    next_order_details: str
    next_order_units: int | None
    next_order_value: float | None
    follow_up_date: str | None


class VisitRepository:
    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS recorded_visits (
                    visit_id TEXT PRIMARY KEY,
                    submission_key TEXT NOT NULL UNIQUE,
                    bdm_code TEXT NOT NULL,
                    outlet_code TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,
                    completed_checklist_items TEXT NOT NULL,
                    checklist_responses TEXT NOT NULL,
                    business_challenges TEXT NOT NULL,
                    owner_feedback TEXT NOT NULL,
                    agreed_actions TEXT NOT NULL,
                    next_order_details TEXT NOT NULL,
                    next_order_units INTEGER,
                    next_order_value REAL,
                    follow_up_date TEXT
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_recorded_visits_bdm
                ON recorded_visits(bdm_code)
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_recorded_visits_follow_up
                ON recorded_visits(follow_up_date)
                """
            )

    def insert_visit(self, visit: RecordedVisit) -> bool:
        self._validate_visit(visit)
        with self._connect() as connection:
            try:
                connection.execute(
                    """
                    INSERT INTO recorded_visits (
                        visit_id,
                        submission_key,
                        bdm_code,
                        outlet_code,
                        recorded_at,
                        completed_checklist_items,
                        checklist_responses,
                        business_challenges,
                        owner_feedback,
                        agreed_actions,
                        next_order_details,
                        next_order_units,
                        next_order_value,
                        follow_up_date
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        visit.visit_id,
                        visit.submission_key,
                        visit.bdm_code,
                        visit.outlet_code,
                        visit.recorded_at,
                        json.dumps(visit.completed_checklist_items, ensure_ascii=False),
                        json.dumps(visit.checklist_responses, ensure_ascii=False),
                        visit.business_challenges.strip(),
                        visit.owner_feedback.strip(),
                        visit.agreed_actions.strip(),
                        visit.next_order_details.strip(),
                        visit.next_order_units,
                        visit.next_order_value,
                        visit.follow_up_date,
                    ),
                )
                return True
            except sqlite3.IntegrityError:
                return False

    def _validate_visit(self, visit: RecordedVisit) -> None:
        required = {
            "visit_id": visit.visit_id,
            "submission_key": visit.submission_key,
            "bdm_code": visit.bdm_code,
            "outlet_code": visit.outlet_code,
            "recorded_at": visit.recorded_at,
        }
        missing = [name for name, value in required.items() if not str(value).strip()]
        if missing:
            raise VisitValidationError(f"Missing required fields: {', '.join(missing)}")

        try:
            datetime.fromisoformat(visit.recorded_at)
        except ValueError as exc:
            raise VisitValidationError("recorded_at must be an ISO-8601 timestamp") from exc

        if visit.next_order_units is not None and visit.next_order_units < 0:
            raise VisitValidationError("next_order_units cannot be negative")
        if visit.next_order_value is not None and visit.next_order_value < 0:
            raise VisitValidationError("next_order_value cannot be negative")

        if visit.follow_up_date:
            try:
                follow_up = date.fromisoformat(visit.follow_up_date)
                recorded_date = datetime.fromisoformat(visit.recorded_at).date()
            except ValueError as exc:
                raise VisitValidationError("follow_up_date must use ISO YYYY-MM-DD") from exc
            if follow_up < recorded_date:
                raise VisitValidationError("follow_up_date cannot be before the visit date")

    def get_visits_for_bdm(self, bdm_code: str) -> list[RecordedVisit]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM recorded_visits
                WHERE bdm_code = ?
                ORDER BY recorded_at DESC
                """,
                (bdm_code,),
            ).fetchall()
        return [self._row_to_visit(row) for row in rows]

    def get_pending_followups(
        self,
        bdm_code: str,
        reference_date: date | None = None,
    ) -> list[RecordedVisit]:
        del reference_date
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM recorded_visits
                WHERE bdm_code = ?
                  AND follow_up_date IS NOT NULL
                ORDER BY follow_up_date ASC, recorded_at ASC
                """,
                (bdm_code,),
            ).fetchall()
        return [self._row_to_visit(row) for row in rows]

    def get_visits_for_outlet(self, outlet_code: str) -> list[RecordedVisit]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM recorded_visits
                WHERE outlet_code = ?
                ORDER BY recorded_at DESC
                """,
                (outlet_code,),
            ).fetchall()
        return [self._row_to_visit(row) for row in rows]

    def visit_id_exists(self, visit_id: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM recorded_visits WHERE visit_id = ?",
                (visit_id,),
            ).fetchone()
        return row is not None

    def submission_key_exists(self, submission_key: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM recorded_visits WHERE submission_key = ?",
                (submission_key,),
            ).fetchone()
        return row is not None

    @staticmethod
    def _row_to_visit(row: sqlite3.Row) -> RecordedVisit:
        return RecordedVisit(
            visit_id=row["visit_id"],
            submission_key=row["submission_key"],
            bdm_code=row["bdm_code"],
            outlet_code=row["outlet_code"],
            recorded_at=row["recorded_at"],
            completed_checklist_items=json.loads(row["completed_checklist_items"]),
            checklist_responses=json.loads(row["checklist_responses"]),
            business_challenges=row["business_challenges"],
            owner_feedback=row["owner_feedback"],
            agreed_actions=row["agreed_actions"],
            next_order_details=row["next_order_details"],
            next_order_units=row["next_order_units"],
            next_order_value=row["next_order_value"],
            follow_up_date=row["follow_up_date"],
        )
