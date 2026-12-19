import pandas as pd

from src.data_loader import FieldAssistData


def get_outlet_billing(outlet_code: str, data: FieldAssistData) -> pd.DataFrame:
    billing = (
        data.billing[data.billing["Outlet Code"] == outlet_code]
        .drop_duplicates(["Outlet Code", "Month"], keep="first")
        .sort_values("Month Parsed")
        [["Month", "Month Parsed", "Units", "Value"]]
        .copy()
    )
    return billing


def get_billing_timeline(outlet_code: str, data: FieldAssistData) -> pd.DataFrame:
    records = get_outlet_billing(outlet_code, data)
    if records.empty:
        return records

    first_month = records["Month Parsed"].min()
    last_month = records["Month Parsed"].max()
    timeline = pd.DataFrame(
        {
            "Month Parsed": pd.date_range(
                start=first_month,
                end=last_month,
                freq="MS",
            )
        }
    )
    timeline["Month"] = timeline["Month Parsed"].dt.strftime("%Y-%m")
    timeline = timeline.merge(records, on=["Month", "Month Parsed"], how="left")
    timeline["Recorded"] = timeline["Value"].notna()
    timeline["Chart Value"] = timeline["Value"].fillna(float("nan"))
    timeline["Status"] = timeline["Recorded"].map(
        lambda recorded: "recorded" if recorded else "missing"
    )
    timeline.loc[timeline["Recorded"] & (timeline["Value"] == 0), "Status"] = "confirmed_zero"
    return timeline


def get_historical_visits(outlet_code: str, data: FieldAssistData) -> pd.DataFrame:
    visits = data.visits[
        data.visits["Outlet Code"] == outlet_code
    ].copy()
    visits = visits.sort_values("Visit Date Parsed", ascending=False)
    return visits


def build_billing_comparison(outlet_code: str, data: FieldAssistData) -> pd.DataFrame:
    records = get_outlet_billing(outlet_code, data)
    if records.empty:
        return pd.DataFrame(
            columns=["Month", "Units", "Value", "Change", "Change pct", "Status"]
        )

    rows = []
    previous_value = None
    previous_month = None
    for _, row in records.iterrows():
        value = float(row["Value"])
        if previous_value is None or previous_value <= 0 or previous_month is None:
            change = None
            change_pct = None
        else:
            month_gap = (
                (row["Month Parsed"].year - previous_month.year) * 12
                + row["Month Parsed"].month
                - previous_month.month
            )
            if month_gap == 1:
                change = value - previous_value
                change_pct = (change / previous_value) * 100
            else:
                change = None
                change_pct = None
        rows.append(
            {
                "Month": row["Month"],
                "Units": int(row["Units"]),
                "Value": value,
                "Change": change,
                "Change pct": change_pct,
                "Status": "Confirmed zero" if value == 0 else "Recorded",
            }
        )
        previous_value = value
        previous_month = row["Month Parsed"]
    return pd.DataFrame(rows)


def build_business_insights(outlet_code: str, data: FieldAssistData) -> list[str]:
    outlet_rows = data.outlets[data.outlets["Outlet Code"] == outlet_code]
    if outlet_rows.empty:
        return ["Outlet details are unavailable."]

    outlet = outlet_rows.iloc[0]
    billing = get_outlet_billing(outlet_code, data)
    visits = get_historical_visits(outlet_code, data)
    insights = []

    if billing.empty:
        insights.append("No monthly billing history is available. This is missing evidence, not confirmed zero billing.")
    else:
        latest = billing.iloc[-1]
        if float(latest["Value"]) == 0:
            insights.append(
                f"The latest billing extract for {latest['Month']} explicitly records zero billing."
            )
        if len(billing) >= 2:
            previous = billing.iloc[-2]
            prior_value = float(previous["Value"])
            latest_value = float(latest["Value"])
            month_gap = (
                (latest["Month Parsed"].year - previous["Month Parsed"].year) * 12
                + latest["Month Parsed"].month
                - previous["Month Parsed"].month
            )
            if prior_value > 0 and month_gap == 1:
                change_pct = ((latest_value - prior_value) / prior_value) * 100
                if change_pct <= -10:
                    insights.append(
                        f"Billing declined {abs(change_pct):.1f}% in the latest available month."
                    )
                elif change_pct >= 10:
                    insights.append(
                        f"Billing increased {change_pct:.1f}% in the latest available month."
                    )

    status = outlet["Status Normalized"]
    if status in {"inactive", "dormant", "hold"}:
        insights.append(f"The outlet master status is {status}; confirm whether it is currently trading.")
    elif status == "unknown":
        insights.append("Outlet status is missing in the source data; do not assume inactivity.")

    if visits.empty:
        insights.append("No historical visit record is available for this outlet.")
    else:
        latest_visit = visits.iloc[0]
        purpose = latest_visit["Purpose"]
        remark = latest_visit["Remarks"]
        if pd.notna(purpose):
            insights.append(f"The latest recorded purpose was '{purpose}'.")
        if pd.notna(remark):
            insights.append(f"Latest historical remark: '{remark}'.")

    return insights[:5]
