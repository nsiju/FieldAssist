from typing import Iterable

import pandas as pd

from src.data_loader import FieldAssistData
from src.outlet_analysis import get_historical_visits, get_outlet_billing
from src.prioritisation import build_outlet_recommendation


def _add_point(
    points: list[dict],
    point_id: str,
    prompt: str,
    response_label: str,
) -> None:
    if len(points) >= 5:
        return
    if any(point["id"] == point_id for point in points):
        return
    points.append(
        {
            "id": point_id,
            "prompt": prompt,
            "response_label": response_label,
        }
    )


def generate_conversation_checklist(
    outlet_code: str,
    data: FieldAssistData,
) -> list[dict]:
    outlet_rows = data.outlets[data.outlets["Outlet Code"] == outlet_code]
    if outlet_rows.empty:
        return [
            {
                "id": "outlet_details",
                "prompt": "Confirm the outlet name and whether this is the intended shop.",
                "response_label": "Outlet confirmation",
            }
        ]

    outlet = outlet_rows.iloc[0]
    recommendation = build_outlet_recommendation(outlet_code, data)
    billing = get_outlet_billing(outlet_code, data)
    visits = get_historical_visits(outlet_code, data)
    performance = recommendation["recent_billing_performance"]
    category = str(outlet["Type"])
    status = recommendation["status"]
    points: list[dict] = []

    change_pct = performance["month_over_month_change_pct"]
    latest_value = performance["latest_value"]
    latest_month = performance["latest_billing_month"]

    if performance["status"] == "confirmed_zero":
        _add_point(
            points,
            "zero_billing",
            (
                f"The latest extract records ₹0 for {latest_month}. "
                "What has changed in customer demand or the outlet's ability to trade?"
            ),
            "Explanation of the zero-billing month",
        )
        _add_point(
            points,
            "restart_order",
            "What minimum order or practical recovery step would help restart purchasing?",
            "Minimum next order or recovery step",
        )
    elif performance["status"] == "no_history":
        _add_point(
            points,
            "confirm_billing_gap",
            "No billing is recorded in the supplied six-month extract. Are you currently purchasing elsewhere or not trading?",
            "Current purchasing and trading status",
        )
        _add_point(
            points,
            "restart_relationship",
            "What would make an order practical in the coming weeks?",
            "Conditions for restarting the relationship",
        )
    elif change_pct is not None and change_pct <= -10:
        if latest_value is not None:
            prior_row = billing[billing["Month Parsed"] < pd.Period(latest_month, freq="M").to_timestamp()]
            if not prior_row.empty:
                prior_value = float(prior_row.iloc[-1]["Value"])
                previous_month = prior_row.iloc[-1]["Month Parsed"]
                month_gap = (
                    (pd.Period(latest_month, freq="M").year - previous_month.year) * 12
                    + pd.Period(latest_month, freq="M").month
                    - previous_month.month
                )
                if month_gap == 1:
                    _add_point(
                        points,
                        "decline_causes",
                        (
                            f"Billing changed from ₹{prior_value:,.0f} to ₹{latest_value:,.0f} "
                            f"({change_pct:+.1f}% MoM). What led to this change?"
                        ),
                        "Owner's explanation for the change",
                    )
                else:
                    _add_point(
                        points,
                        "decline_causes",
                        "Billing declined between available records, but a missing month prevents a reliable MoM percentage. What led to the change?",
                        "Owner's explanation for the change",
                    )
            else:
                _add_point(
                    points,
                    "decline_causes",
                    f"Latest billing declined by {abs(change_pct):.1f}% MoM. What led to the decline?",
                    "Owner's explanation for the change",
                )

        _add_point(
            points,
            "decline_recovery",
            "Which stock, scheme, margin or business challenge should we address to recover order activity?",
            "Agreed recovery action",
        )

    if status in {"inactive", "dormant", "hold"}:
        _add_point(
            points,
            "status_check",
            f"The outlet master status is '{status}'. Is the shop currently operating and open to purchasing?",
            "Confirmed operating status",
        )

    if visits.empty:
        _add_point(
            points,
            "no_visit_history",
            "There is no historical visit record for this outlet. Ask what the owner needs to build regular engagement.",
            "Owner's engagement needs",
        )
    else:
        latest_visit = visits.iloc[0]
        purpose = latest_visit["Purpose"]
        remark = latest_visit["Remarks"]

        if pd.notna(remark) and str(remark).strip():
            remark_text = str(remark).strip()
            _add_point(
                points,
                "follow_up_remark",
                f"The latest recorded remark was '{remark_text}'. What progress or response has occurred since then?",
                "Follow-up result",
            )
        elif pd.notna(purpose) and str(purpose).strip():
            purpose_text = str(purpose).strip()
            _add_point(
                points,
                "follow_up_purpose",
                f"The latest historical visit purpose was '{purpose_text}'. Which agreed action should be reviewed today?",
                "Latest follow-up review",
            )

    category_prompt = {
        "Premium Reseller": (
            "category_premium",
            "For this Premium Reseller, review model mix, margin expectations and display or visibility needs.",
            "Premium reseller needs",
        ),
        "Mobile Specialist": (
            "category_mobile",
            "For this Mobile Specialist, review handset demand, fast-moving models and stock depth.",
            "Mobile specialist needs",
        ),
        "General Trade": (
            "category_general",
            "For this General Trade outlet, review local customer demand, price points and order size.",
            "General trade needs",
        ),
        "Multi-Yard": (
            "category_multi",
            "For this Multi-Yard outlet, review product category performance and the next practical order mix.",
            "Multi-yard needs",
        ),
    }.get(category)
    if category_prompt:
        _add_point(points, *category_prompt)

    if len(points) < 5:
        _add_point(
            points,
            "next_action",
            "Confirm the single next action, owner responsibility and follow-up date.",
            "Next action and follow-up date",
        )

    return points[:5]
