import pandas as pd

from src.data_loader import load_fieldassist_data
from src.outlet_analysis import (
    build_billing_comparison,
    build_business_insights,
    get_historical_visits,
    get_outlet_billing,
)


def test_decline_outlet_billing_and_comparison():
    data = load_fieldassist_data("data")

    billing = get_outlet_billing("OA0006", data)
    comparison = build_billing_comparison("OA0006", data)

    assert len(billing) == 5
    assert comparison.iloc[-1]["Status"] == "Recorded"
    assert comparison.iloc[-1]["Change pct"] is not None
    assert comparison.iloc[-1]["Change pct"] < -60


def test_confirmed_zero_is_distinct_from_missing_billing():
    data = load_fieldassist_data("data")

    oa0038 = get_outlet_billing("OA0038", data)
    oa0443 = get_outlet_billing("OA0443", data)

    assert oa0038.iloc[-1]["Value"] == 0
    assert oa0443.empty
    assert build_business_insights("OA0038", data)[0].startswith("The latest")
    assert any("missing evidence" in insight for insight in build_business_insights("OA0443", data))


def test_historical_visits_are_sorted_newest_first():
    data = load_fieldassist_data("data")
    visits = get_historical_visits("OA0006", data)

    assert not visits.empty
    assert visits["Visit Date Parsed"].is_monotonic_decreasing


def test_comparison_has_safe_zero_denominator_handling():
    data = load_fieldassist_data("data")
    comparison = build_billing_comparison("OA0038", data)

    assert len(comparison) == 5
    assert comparison.iloc[-1]["Value"] == 0
    assert pd.isna(comparison.iloc[-1]["Change pct"]) is False


def test_missing_intermediate_month_is_not_treated_as_mom():
    data = load_fieldassist_data("data")
    comparison = build_billing_comparison("OA0098", data)

    latest = comparison.iloc[-1]
    assert latest["Month"] == "2026-07"
    assert latest["Value"] == 516000
    assert pd.isna(latest["Change"])
    assert pd.isna(latest["Change pct"])
