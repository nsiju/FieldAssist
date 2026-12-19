from dataclasses import dataclass
from pathlib import Path
import re
from typing import Iterable

import pandas as pd


class DataValidationError(ValueError):
    pass


@dataclass(frozen=True)
class FieldAssistData:
    bdms: pd.DataFrame
    outlets: pd.DataFrame
    billing: pd.DataFrame
    visits: pd.DataFrame
    territory_aliases: dict[str, str]


TERRITORY_ALIASES: dict[str, str] = {
    "chennai": "Chennai",
    "madras": "Chennai",
    "madurai": "Madurai",
    "mdu": "Madurai",
    "karur": "Karur",
    "tirupur": "Tirupur",
    "tiruppur": "Tirupur",
    "vellore": "Vellore",
    "thanjavur": "Thanjavur",
    "tanjore": "Thanjavur",
    "dindigul": "Dindigul",
    "coimbatore": "Coimbatore",
    "cbe": "Coimbatore",
    "trichy": "Trichy",
    "tiruchirappalli": "Trichy",
    "tirunelveli": "Tirunelveli",
    "nellai": "Tirunelveli",
    "erode": "Erode",
    "salem": "Salem",
}


def normalize_text(value: object) -> str:
    if pd.isna(value):
        return ""
    return re.sub(r"[^a-z]", "", str(value).strip().lower())


def parse_mixed_dates(series: pd.Series) -> pd.Series:
    parsed = pd.to_datetime(series, format="mixed", dayfirst=True, errors="coerce")
    return parsed


def canonical_territory(value: object) -> str:
    normalized = normalize_text(value)
    return TERRITORY_ALIASES.get(normalized, str(value).strip() if not pd.isna(value) else "")


def _require_columns(frame: pd.DataFrame, required: Iterable[str], source: str) -> None:
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise DataValidationError(f"{source} is missing required columns: {missing}")


def load_fieldassist_data(data_dir: str | Path) -> FieldAssistData:
    data_path = Path(data_dir)
    required_files = ("bdms.csv", "outlets.csv", "billing-monthly.csv", "visit-log.csv")
    missing_files = [name for name in required_files if not (data_path / name).is_file()]
    if missing_files:
        raise DataValidationError(f"Missing data files: {missing_files}")

    bdms = pd.read_csv(data_path / "bdms.csv", dtype={"BDM Code": "string", "Phone": "string"})
    outlets = pd.read_csv(
        data_path / "outlets.csv",
        dtype={"Outlet Code": "string", "Phone": "string", "Latitude": "float64", "Longitude": "float64"},
    )
    billing = pd.read_csv(data_path / "billing-monthly.csv", dtype={"Outlet Code": "string"})
    visits = pd.read_csv(
        data_path / "visit-log.csv",
        dtype={"Visit ID": "string", "BDM Code": "string", "Outlet Code": "string"},
    )

    _require_columns(bdms, ("BDM Code", "Name", "Territory"), "bdms.csv")
    _require_columns(outlets, ("Outlet Code", "Outlet Name", "Type", "Town", "Status"), "outlets.csv")
    _require_columns(billing, ("Outlet Code", "Month", "Units", "Value"), "billing-monthly.csv")
    _require_columns(visits, ("Visit ID", "BDM Code", "Outlet Code", "Visit Date"), "visit-log.csv")

    bdms = bdms.copy()
    outlets = outlets.copy()
    billing = billing.copy()
    visits = visits.copy()

    bdms["BDM Code"] = bdms["BDM Code"].str.strip()
    outlets["Outlet Code"] = outlets["Outlet Code"].str.strip()
    billing["Outlet Code"] = billing["Outlet Code"].str.strip()
    visits["Visit ID"] = visits["Visit ID"].str.strip()
    visits["BDM Code"] = visits["BDM Code"].str.strip()
    visits["Outlet Code"] = visits["Outlet Code"].str.strip()

    bdms["Joined Parsed"] = parse_mixed_dates(bdms["Joined"])
    outlets["Onboarded Parsed"] = parse_mixed_dates(outlets["Onboarded"])
    billing["Month Parsed"] = pd.to_datetime(billing["Month"], format="%Y-%m", errors="coerce")
    visits["Visit Date Parsed"] = parse_mixed_dates(visits["Visit Date"])

    outlets["Status Normalized"] = outlets["Status"].map(normalize_status)
    outlets["Territory"] = outlets["Town"].map(canonical_territory)
    bdms["Territory Normalized"] = bdms["Territory"].map(canonical_territory)

    validate_fieldassist_data(bdms, outlets, billing, visits)
    return FieldAssistData(
        bdms=bdms,
        outlets=outlets,
        billing=billing,
        visits=visits,
        territory_aliases=dict(TERRITORY_ALIASES),
    )


def normalize_status(value: object) -> str:
    if pd.isna(value):
        return "unknown"
    normalized = str(value).strip().lower()
    return normalized if normalized in {"active", "inactive", "dormant", "hold"} else "unknown"


def validate_fieldassist_data(
    bdms: pd.DataFrame,
    outlets: pd.DataFrame,
    billing: pd.DataFrame,
    visits: pd.DataFrame,
) -> None:
    if bdms["BDM Code"].isna().any() or bdms["BDM Code"].duplicated().any():
        raise DataValidationError("BDM Code must be non-null and unique")
    if outlets["Outlet Code"].isna().any() or outlets["Outlet Code"].duplicated().any():
        raise DataValidationError("Outlet Code must be non-null and unique")
    if visits["Visit ID"].isna().any() or visits["Visit ID"].duplicated().any():
        raise DataValidationError("Visit ID must be non-null and unique")
    if billing.duplicated(["Outlet Code", "Month"]).any():
        raise DataValidationError("Billing has duplicate Outlet Code/Month records")

    unknown_bdm = set(visits["BDM Code"].dropna()) - set(bdms["BDM Code"].dropna())
    unknown_visit_outlets = set(visits["Outlet Code"].dropna()) - set(outlets["Outlet Code"].dropna())
    unknown_billing_outlets = set(billing["Outlet Code"].dropna()) - set(outlets["Outlet Code"].dropna())
    if unknown_bdm:
        raise DataValidationError(f"Visits contain unknown BDM codes: {sorted(unknown_bdm)[:10]}")
    if unknown_visit_outlets:
        raise DataValidationError(
            f"Visits contain unknown outlet codes: {sorted(unknown_visit_outlets)[:10]}"
        )
    if unknown_billing_outlets:
        raise DataValidationError(
            f"Billing contains unknown outlet codes: {sorted(unknown_billing_outlets)[:10]}"
        )

    if billing["Month Parsed"].isna().any():
        raise DataValidationError("Billing contains invalid or missing Month values")
    if visits["Visit Date Parsed"].isna().any():
        raise DataValidationError("Visit log contains invalid or missing Visit Date values")

    if not pd.to_numeric(billing["Units"], errors="coerce").ge(0).fillna(False).all():
        raise DataValidationError("Billing Units must be non-negative")
    if not pd.to_numeric(billing["Value"], errors="coerce").ge(0).fillna(False).all():
        raise DataValidationError("Billing Value must be non-negative")


def build_analysis_summary(data: FieldAssistData) -> dict:
    bdms = data.bdms
    outlets = data.outlets
    billing = data.billing
    visits = data.visits

    territory_matches = outlets["Territory"].isin(bdms["Territory Normalized"].tolist())
    visit_dates = visits["Visit Date Parsed"]
    month_counts = billing.groupby("Month", dropna=False).size().sort_index()

    zero_billing = int(billing["Value"].eq(0).sum())
    no_billing_outlets = int(len(set(outlets["Outlet Code"]) - set(billing["Outlet Code"])))

    return {
        "record_counts": {
            "bdms": len(bdms),
            "outlets": len(outlets),
            "billing_rows": len(billing),
            "visit_rows": len(visits),
        },
        "unique_entities": {
            "bdms": int(bdms["BDM Code"].nunique()),
            "outlets": int(outlets["Outlet Code"].nunique()),
            "billing_outlets": int(billing["Outlet Code"].nunique()),
            "visit_outlets": int(visits["Outlet Code"].nunique()),
            "visit_ids": int(visits["Visit ID"].nunique()),
        },
        "missing_values": {
            name: frame.isna().sum().to_dict()
            for name, frame in (
                ("bdms", bdms),
                ("outlets", outlets),
                ("billing", billing),
                ("visits", visits),
            )
        },
        "billing_range": {
            "start": str(billing["Month Parsed"].min().date()),
            "end": str(billing["Month Parsed"].max().date()),
            "months": int(billing["Month Parsed"].nunique()),
            "rows_by_month": {str(key): int(value) for key, value in month_counts.items()},
        },
        "visit_range": {
            "start": str(visit_dates.min().date()),
            "end": str(visit_dates.max().date()),
        },
        "outlet_categories": outlets["Type"].value_counts(dropna=False).to_dict(),
        "outlet_statuses": outlets["Status Normalized"].value_counts(dropna=False).to_dict(),
        "territory_mapped_outlets": int(territory_matches.sum()),
        "total_outlets": len(outlets),
        "confirmed_zero_billing_rows": zero_billing,
        "outlets_with_no_billing_rows": no_billing_outlets,
    }


if __name__ == "__main__":
    import json

    loaded = load_fieldassist_data("data")
    print(json.dumps(build_analysis_summary(loaded), indent=2, default=str))
