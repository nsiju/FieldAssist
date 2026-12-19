from datetime import date
from typing import Iterable

import pandas as pd

from src.data_loader import FieldAssistData


HISTORICAL_REFERENCE_DATE = date(2026, 7, 31)

SCORING_RULES = {
    "recent_explicit_zero": 25,
    "month_over_month_decline_30_plus": 25,
    "month_over_month_decline_10_to_29": 15,
    "latest_billing_35_percent_below_average": 15,
    "top_quartile_historical_contribution": 20,
    "median_or_above_historical_contribution": 10,
    "billing_gap_60_plus_days": 20,
    "billing_gap_31_to_60_days": 10,
    "no_billing_history": 10,
    "inactive_dormant_or_hold_status": 15,
    "visit_gap_60_plus_days": 20,
    "visit_gap_31_to_60_days": 10,
    "no_visit_history": 5,
}

HIGH_PRIORITY_MINIMUM = 70
MEDIUM_PRIORITY_MINIMUM = 40


def _month_difference(later: pd.Timestamp, earlier: pd.Timestamp) -> int:
    return (later.year - earlier.year) * 12 + later.month - earlier.month


def _safe_percentage_change(current: float, previous: float) -> float | None:
    if previous <= 0:
        return None
    return ((current - previous) / previous) * 100


def _historical_totals(billing: pd.DataFrame) -> dict[str, float]:
    return billing.groupby("Outlet Code", sort=False)["Value"].sum().to_dict()


def _last_valid_visit(visits: pd.DataFrame, outlet_code: str) -> pd.Timestamp | None:
    outlet_visits = visits[
        (visits["Outlet Code"] == outlet_code)
        & visits["Visit Date Parsed"].notna()
    ].copy()
    if outlet_visits.empty:
        return None
    return outlet_visits["Visit Date Parsed"].max()


def _billing_status(group: pd.DataFrame) -> tuple[str, pd.Timestamp | None, float | None, float | None]:
    if group.empty:
        return "no_history", None, None, None

    latest = group.sort_values("Month Parsed").iloc[-1]
    latest_month = latest["Month Parsed"]
    latest_value = float(latest["Value"])
    latest_units = float(latest["Units"])
    if latest_value == 0:
        return "confirmed_zero", latest_month, latest_value, latest_units
    return "positive", latest_month, latest_value, latest_units


def _suggested_action(reasons: list[str], status: str, visit: pd.Timestamp | None) -> str:
    if status == "confirmed_zero":
        return "Discuss demand, stock availability and reasons for the zero-billing month; agree a minimum next action."

    combined = " ".join(reasons).lower()
    if "explicitly zero" in combined or "confirmed zero" in combined:
        return "Discuss demand, stock availability and reasons for the zero-billing month; agree a minimum next action."
    if "month-on-month decline" in combined:
        return "Review the causes of the billing decline and propose a stock or scheme plan for the next order."
    if "no billing history" in combined:
        return "Verify whether the outlet has stopped purchasing and confirm the appropriate next engagement."
    if "dormant" in combined or "inactive" in combined or "hold" in combined:
        return "Confirm outlet operating status, identify barriers to trade and agree a specific follow-up."
    if "contribution" in combined:
        return "Protect this important outlet by reviewing stock, margin and order requirements."
    if visit is not None:
        return "Use the recent visit context to follow through on previous owner feedback and agreed actions."
    return "Review current demand and agree a clear next-order or follow-up action."


def build_outlet_recommendation(
    outlet_code: str,
    data: FieldAssistData,
    reference_date: date = HISTORICAL_REFERENCE_DATE,
) -> dict:
    if data.billing.duplicated(["Outlet Code", "Month"]).any():
        raise ValueError("Duplicate billing records exist; composite key Outlet Code/Month must be unique")

    outlet_rows = data.outlets[data.outlets["Outlet Code"] == outlet_code]
    if outlet_rows.empty:
        raise KeyError(f"Unknown outlet code: {outlet_code}")
    outlet = outlet_rows.iloc[0]

    billing = data.billing[data.billing["Outlet Code"] == outlet_code].copy()
    billing = billing.sort_values("Month Parsed")
    billing = billing.drop_duplicates(["Outlet Code", "Month"], keep="first")

    total_by_outlet = _historical_totals(
        data.billing.drop_duplicates(["Outlet Code", "Month"], keep="first")
    )
    positive_totals = [value for value in total_by_outlet.values() if value > 0]
    q75 = float(pd.Series(positive_totals).quantile(0.75)) if positive_totals else 0.0
    median = float(pd.Series(positive_totals).median()) if positive_totals else 0.0

    score = 0
    reasons: list[str] = []

    status = outlet["Status Normalized"]
    if status in {"inactive", "dormant", "hold"}:
        score += SCORING_RULES["inactive_dormant_or_hold_status"]
        reasons.append(f"Outlet status is {status}.")

    billing_status, latest_month, latest_value, latest_units = _billing_status(billing)
    recent_change: float | None = None
    previous_value: float | None = None

    if billing_status == "no_history":
        score += SCORING_RULES["no_billing_history"]
        reasons.append("No billing records are available for this outlet in the supplied extract.")
    else:
        assert latest_month is not None
        assert latest_value is not None

        if billing_status == "confirmed_zero":
            score += SCORING_RULES["recent_explicit_zero"]
            reasons.append(
                f"The latest billing record ({latest_month.strftime('%Y-%m')}) explicitly reports zero billing."
            )

        prior_rows = billing[billing["Month Parsed"] < latest_month].sort_values("Month Parsed")
        if not prior_rows.empty:
            previous = prior_rows.iloc[-1]
            month_gap = (
                (latest_month.year - previous["Month Parsed"].year) * 12
                + latest_month.month
                - previous["Month Parsed"].month
            )
            if month_gap == 1:
                previous_value = float(previous["Value"])
                recent_change = _safe_percentage_change(latest_value, previous_value)
            if recent_change is not None:
                if recent_change <= -30:
                    score += SCORING_RULES["month_over_month_decline_30_plus"]
                    reasons.append(
                        f"Billing declined {abs(recent_change):.1f}% from "
                        f"{previous_value:,.0f} to {latest_value:,.0f} month-on-month."
                    )
                elif recent_change <= -10:
                    score += SCORING_RULES["month_over_month_decline_10_to_29"]
                    reasons.append(
                        f"Billing declined {abs(recent_change):.1f}% from "
                        f"{previous_value:,.0f} to {latest_value:,.0f} month-on-month."
                    )

        average_value = float(billing["Value"].mean())
        if latest_value > 0 and average_value > 0:
            average_gap = ((latest_value - average_value) / average_value) * 100
            if average_gap <= -35:
                score += SCORING_RULES["latest_billing_35_percent_below_average"]
                reasons.append(
                    f"Latest billing is {abs(average_gap):.1f}% below the outlet's observed six-month average."
                )

        ref = pd.Timestamp(reference_date)
        gap_days = (ref - latest_month).days
        gap_months = _month_difference(ref.to_period("M").to_timestamp(), latest_month)
        if gap_months >= 2:
            score += SCORING_RULES["billing_gap_60_plus_days"]
            reasons.append(
                f"No billing row is present after {latest_month.strftime('%Y-%m')}; this is not confirmed inactivity."
            )
        elif gap_months == 1:
            score += 0

    historical_total = float(total_by_outlet.get(outlet_code, 0.0))
    if historical_total > 0 and q75 > 0 and historical_total >= q75:
        score += SCORING_RULES["top_quartile_historical_contribution"]
        reasons.append("Historical contribution is in the top quartile among billed outlets.")
    elif historical_total > 0 and median > 0 and historical_total >= median:
        score += SCORING_RULES["median_or_above_historical_contribution"]
        reasons.append("Historical contribution is at or above the median among billed outlets.")

    last_visit = _last_valid_visit(data.visits, outlet_code)
    if last_visit is None:
        score += SCORING_RULES["no_visit_history"]
        reasons.append("No historical visit record is available in the supplied extract.")
    else:
        ref = pd.Timestamp(reference_date)
        visit_gap = max((ref - last_visit).days, 0)
        if visit_gap >= 60:
            score += SCORING_RULES["visit_gap_60_plus_days"]
            reasons.append(f"Last recorded visit was {visit_gap} days before the historical reference date.")
        elif visit_gap >= 31:
            score += SCORING_RULES["visit_gap_31_to_60_days"]
            reasons.append(f"Last recorded visit was {visit_gap} days before the historical reference date.")

    if score >= HIGH_PRIORITY_MINIMUM:
        level = "High"
    elif score >= MEDIUM_PRIORITY_MINIMUM:
        level = "Medium"
    else:
        level = "Low"

    if not reasons:
        reasons.append("No exceptional attention condition was found in the supplied extract.")

    return {
        "outlet_code": outlet_code,
        "outlet_name": None if pd.isna(outlet["Outlet Name"]) else str(outlet["Outlet Name"]),
        "town": str(outlet["Town"]),
        "category": str(outlet["Type"]),
        "status": status,
        "priority_score": score,
        "priority_level": level,
        "recommendation_reasons": reasons,
        "recent_billing_performance": {
            "status": billing_status,
            "latest_billing_month": None if latest_month is None else latest_month.strftime("%Y-%m"),
            "latest_value": latest_value,
            "latest_units": latest_units,
            "month_over_month_change_pct": recent_change,
            "observed_billing_average": (
                float(billing["Value"].mean()) if not billing.empty else None
            ),
            "historical_billing_total": historical_total if historical_total > 0 else 0.0,
        },
        "last_recorded_visit": (
            None
            if last_visit is None
            else {
                "date": last_visit.strftime("%Y-%m-%d"),
                "days_before_reference": max((pd.Timestamp(reference_date) - last_visit).days, 0),
            }
        ),
        "suggested_business_action": _suggested_action(reasons, billing_status, last_visit),
    }


def rank_outlets_for_bdm(
    bdm_code: str,
    data: FieldAssistData,
    reference_date: date = HISTORICAL_REFERENCE_DATE,
) -> list[dict]:
    bdm_rows = data.bdms[data.bdms["BDM Code"] == bdm_code]
    if bdm_rows.empty:
        raise KeyError(f"Unknown BDM code: {bdm_code}")

    territory = str(bdm_rows.iloc[0]["Territory Normalized"])
    relevant = data.outlets[data.outlets["Territory"] == territory]
    recommendations = [
        build_outlet_recommendation(str(outlet_code), data, reference_date)
        for outlet_code in relevant["Outlet Code"].tolist()
    ]
    recommendations.sort(
        key=lambda item: (
            -item["priority_score"],
            item["outlet_code"],
        )
    )
    return recommendations
