import pandas as pd
import pytest

from src.data_loader import (
    DataValidationError,
    build_analysis_summary,
    canonical_territory,
    load_fieldassist_data,
)


def test_load_supplied_data_and_build_summary():
    data = load_fieldassist_data("data")
    summary = build_analysis_summary(data)

    assert summary["record_counts"] == {
        "bdms": 12,
        "outlets": 820,
        "billing_rows": 2142,
        "visit_rows": 5904,
    }
    assert summary["territory_mapped_outlets"] == 820
    assert summary["billing_range"]["months"] == 6
    assert summary["confirmed_zero_billing_rows"] == 41
    assert summary["outlets_with_no_billing_rows"] == 328


def test_primary_keys_and_join_keys_are_valid():
    data = load_fieldassist_data("data")

    assert not data.bdms["BDM Code"].duplicated().any()
    assert not data.outlets["Outlet Code"].duplicated().any()
    assert not data.visits["Visit ID"].duplicated().any()
    assert not data.billing.duplicated(["Outlet Code", "Month"]).any()
    assert set(data.visits["BDM Code"]).issubset(set(data.bdms["BDM Code"]))
    assert set(data.visits["Outlet Code"]).issubset(set(data.outlets["Outlet Code"]))
    assert set(data.billing["Outlet Code"]).issubset(set(data.outlets["Outlet Code"]))


def test_aliases_and_missing_billing_are_not_mutated():
    data = load_fieldassist_data("data")

    assert canonical_territory("Madras") == "Chennai"
    assert canonical_territory("Mdu") == "Madurai"
    assert canonical_territory("Cbe") == "Coimbatore"
    assert data.billing["Value"].ge(0).all()
    assert len(data.billing) == 2142


def test_duplicate_billing_key_is_rejected(tmp_path):
    bdms = pd.DataFrame({"BDM Code": ["BDM001"], "Name": ["Test"], "Territory": ["Chennai"]})
    outlets = pd.DataFrame(
        {"Outlet Code": ["OA0001"], "Outlet Name": ["Test"], "Type": ["General Trade"], "Town": ["Chennai"], "Status": ["Active"]}
    )
    billing = pd.DataFrame(
        {
            "Outlet Code": ["OA0001", "OA0001"],
            "Month": ["2026-01", "2026-01"],
            "Units": [1, 1],
            "Value": [100, 100],
        }
    )
    visits = pd.DataFrame(
        {"Visit ID": ["V1"], "BDM Code": ["BDM001"], "Outlet Code": ["OA0001"], "Visit Date": ["2026-01-01"]}
    )

    with pytest.raises(DataValidationError):
        from src.data_loader import validate_fieldassist_data

        validate_fieldassist_data(
            bdms.assign(**{"Territory Normalized": ["Chennai"], "Joined Parsed": [pd.Timestamp("2026-01-01")]}),
            outlets.assign(**{"Status Normalized": ["active"], "Territory": ["Chennai"], "Onboarded Parsed": [pd.Timestamp("2026-01-01")]}),
            billing.assign(**{"Month Parsed": pd.to_datetime(billing["Month"])}),
            visits.assign(**{"Visit Date Parsed": pd.to_datetime(visits["Visit Date"], format="%Y-%m-%d")}),
        )
