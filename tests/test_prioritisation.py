import pandas as pd
import pytest
from dataclasses import replace

from src.data_loader import load_fieldassist_data
from src.prioritisation import (
    HISTORICAL_REFERENCE_DATE,
    build_outlet_recommendation,
    rank_outlets_for_bdm,
)


def test_rank_oa0006_decline_recommendation():
    data = load_fieldassist_data("data")
    recommendation = build_outlet_recommendation("OA0006", data)

    assert recommendation["outlet_code"] == "OA0006"
    assert recommendation["recent_billing_performance"]["latest_value"] == 372000
    assert recommendation["recent_billing_performance"]["month_over_month_change_pct"] == pytest.approx(-67.96, abs=0.01)
    assert any("declined" in reason for reason in recommendation["recommendation_reasons"])
    assert recommendation["priority_level"] in {"Medium", "High"}


def test_rank_oa0038_explicit_zero():
    data = load_fieldassist_data("data")
    recommendation = build_outlet_recommendation("OA0038", data)

    assert recommendation["recent_billing_performance"]["status"] == "confirmed_zero"
    assert recommendation["recent_billing_performance"]["latest_value"] == 0
    assert any("zero billing" in reason for reason in recommendation["recommendation_reasons"])
    assert "zero" in recommendation["suggested_business_action"].lower()


def test_missing_billing_is_not_silently_zero():
    data = load_fieldassist_data("data")
    recommendation = build_outlet_recommendation("OA0443", data)

    assert recommendation["recent_billing_performance"]["status"] == "no_history"
    assert recommendation["recent_billing_performance"]["latest_value"] is None
    assert recommendation["priority_level"] == "Low"
    assert any("No billing records" in reason for reason in recommendation["recommendation_reasons"])


def test_rank_bdm_is_explainable_and_sorted():
    data = load_fieldassist_data("data")
    recommendations = rank_outlets_for_bdm("BDM004", data)

    assert recommendations
    assert all(item["priority_score"] >= 0 for item in recommendations)
    scores = [item["priority_score"] for item in recommendations]
    assert scores == sorted(scores, reverse=True)
    territory = data.bdms.loc[data.bdms["BDM Code"] == "BDM004", "Territory Normalized"].iloc[0]
    assert all(
        data.outlets.loc[data.outlets["Outlet Code"] == item["outlet_code"], "Territory"].iloc[0]
        == territory
        for item in recommendations
    )


def test_unknown_outlet_and_bdm_are_rejected():
    data = load_fieldassist_data("data")
    with pytest.raises(KeyError):
        build_outlet_recommendation("NOT-A-OUTLET", data)
    with pytest.raises(KeyError):
        rank_outlets_for_bdm("NOT-A-BDM", data)


def test_duplicate_billing_record_is_rejected():
    data = load_fieldassist_data("data")
    duplicate = pd.concat(
        [data.billing, data.billing[data.billing["Outlet Code"] == "OA0006"].head(1)],
        ignore_index=True,
    )
    duplicate_data = replace(data, billing=duplicate)

    with pytest.raises(ValueError):
        build_outlet_recommendation("OA0006", duplicate_data)


def test_missing_intermediate_month_does_not_create_mom_recommendation():
    data = load_fieldassist_data("data")
    recommendation = build_outlet_recommendation("OA0098", data)

    assert recommendation["recent_billing_performance"]["month_over_month_change_pct"] is None
    assert not any(
        "month-on-month" in reason.lower()
        for reason in recommendation["recommendation_reasons"]
    )
