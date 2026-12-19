import sys
import uuid
from pathlib import Path
from datetime import date, datetime

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.data_loader import FieldAssistData, load_fieldassist_data
from src.conversation_checklist import generate_conversation_checklist
from src.visit_repository import RecordedVisit, VisitRepository, VisitValidationError
from src.outlet_analysis import (
    build_billing_comparison,
    build_business_insights,
    get_billing_timeline,
    get_historical_visits,
    get_outlet_billing,
)
from src.prioritisation import build_outlet_recommendation, rank_outlets_for_bdm


st.set_page_config(
    page_title="FieldAssist",
    page_icon="FA",
    layout="wide",
    initial_sidebar_state="expanded",
)


st.markdown(
    """
    <style>
    :block-container {padding-top: 1.25rem; padding-bottom: 3rem;}
    [data-testid="stSidebar"] {border-right: 1px solid #e5e7eb;}
    [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e5e7eb;
        border-radius: 12px;
        padding: 14px;
    }
    .fa-card {
        background: #ffffff;
        border: 1px solid #e5e7eb;
        border-left: 5px solid #64748b;
        border-radius: 12px;
        padding: 14px 16px;
        margin-bottom: 10px;
    }
    .fa-card.high {border-left-color: #dc2626;}
    .fa-card.medium {border-left-color: #d97706;}
    .fa-card.low {border-left-color: #16a34a;}
    .fa-name {font-size: 1.05rem; font-weight: 700; color: #111827;}
    .fa-meta {color: #64748b; font-size: 0.88rem;}
    .fa-action {color: #1e293b; font-size: 0.92rem; margin-top: 8px;}
    .fa-reason {font-size: 0.9rem; margin: 3px 0;}
    .fa-badge {
        display: inline-block;
        border-radius: 999px;
        padding: 3px 8px;
        font-size: 0.78rem;
        font-weight: 700;
        background: #f1f5f9;
        color: #334155;
    }
    @media (max-width: 640px) {
        .block-container {padding-left: 0.8rem; padding-right: 0.8rem;}
        [data-testid="stHorizontalBlock"] {flex-direction: column;}
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_data() -> FieldAssistData:
    return load_fieldassist_data(ROOT / "data")


@st.cache_data(ttl=300)
def get_recommendations(bdm_code: str) -> list[dict]:
    return rank_outlets_for_bdm(bdm_code, get_data())


@st.cache_resource
def get_visit_repository() -> VisitRepository:
    return VisitRepository(ROOT / "data" / "fieldassist.db")


data = get_data()
visit_repository = get_visit_repository()


def format_currency(value: float | None) -> str:
    if value is None:
        return "No record"
    return f"₹{value:,.0f}"


def format_month_value(row: pd.Series) -> str:
    if pd.isna(row["Value"]):
        return "Missing"
    if float(row["Value"]) == 0:
        return "Confirmed zero"
    return format_currency(float(row["Value"]))


with st.sidebar:
    st.markdown("## FieldAssist")
    st.caption("Smart BDM Field Assistant")

    bdm_options = data.bdms.sort_values("Name")
    bdm_labels = {
        f"{row['Name']} ({row['BDM Code']})": str(row["BDM Code"])
        for _, row in bdm_options.iterrows()
    }
    if "bdm_label" not in st.session_state:
        st.session_state["bdm_label"] = next(iter(bdm_labels))

    selected_label = st.selectbox(
        "Select BDM",
        options=list(bdm_labels),
        key="bdm_label",
    )
    bdm_code = bdm_labels[selected_label]
    bdm = data.bdms[data.bdms["BDM Code"] == bdm_code].iloc[0]
    st.markdown(f"**Territory:** {bdm['Territory Normalized']}")
    st.caption("Outlets are mapped using normalized outlet town and BDM territory.")

    st.divider()
    st.caption("Historical reference date")
    st.markdown("**31 Jul 2026**")


recommendations = get_recommendations(bdm_code)

st.title(f"Good to plan, {bdm['Name'].split()[0]}")
st.caption(f"{bdm['Territory Normalized']} territory • {len(recommendations)} mapped outlets")

priority_counts = {
    level: sum(1 for item in recommendations if item["priority_level"] == level)
    for level in ("High", "Medium", "Low")
}
metric1, metric2, metric3 = st.columns(3)
metric1.metric("High priority", priority_counts["High"])
metric2.metric("Medium priority", priority_counts["Medium"])
metric3.metric("Territory outlets", len(recommendations))

tab_home, tab_profile, tab_followups = st.tabs(["Priority list", "Outlet profile", "Follow-ups"])

with tab_home:
    st.subheader("Outlets that need attention")

    search_col, filter_col = st.columns([2, 1])
    with search_col:
        search = st.text_input(
            "Search outlet",
            placeholder="Name or outlet code",
            key="outlet_search",
        )
    with filter_col:
        priority_filter = st.multiselect(
            "Priority",
            options=["High", "Medium", "Low"],
            default=["High", "Medium"],
        )

    filtered = recommendations
    if priority_filter:
        filtered = [item for item in filtered if item["priority_level"] in priority_filter]
    if search.strip():
        needle = search.strip().lower()
        filtered = [
            item
            for item in filtered
            if needle in str(item["outlet_code"]).lower()
            or needle in str(item["outlet_name"] or "").lower()
        ]

    if not filtered:
        st.info("No outlets match the current search and priority filters.")
    else:
        st.caption(f"Showing {len(filtered)} outlets")
        for item in filtered:
            level = item["priority_level"].lower()
            name = item["outlet_name"] or "Name unavailable"
            latest = item["recent_billing_performance"]["latest_value"]
            latest_month = item["recent_billing_performance"]["latest_billing_month"]
            change = item["recent_billing_performance"]["month_over_month_change_pct"]
            change_text = "—"
            if change is not None:
                change_text = f"{change:+.1f}% MoM"

            st.markdown(
                f"""
                <div class="fa-card {level}">
                    <div class="fa-name">{name} <span class="fa-badge">{item['priority_level']} · {item['priority_score']}</span></div>
                    <div class="fa-meta">{item['outlet_code']} · {item['town']} · {item['category']} · {item['status']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            detail1, detail2, detail3 = st.columns([1, 1, 3])
            with detail1:
                st.metric(
                    "Latest billing",
                    format_currency(latest),
                    latest_month or "No record",
                )
            with detail2:
                st.metric("MoM change", change_text)
            with detail3:
                for reason in item["recommendation_reasons"][:3]:
                    st.markdown(f"<div class='fa-reason'>• {reason}</div>", unsafe_allow_html=True)
                st.markdown(f"<div class='fa-action'><b>Suggested action:</b> {item['suggested_business_action']}</div>", unsafe_allow_html=True)

            if st.button(
                "Select for outlet profile",
                key=f"profile_{item['outlet_code']}",
                use_container_width=True,
            ):
                st.session_state["selected_outlet_code"] = item["outlet_code"]
                st.session_state["profile_tab"] = True
                st.caption("Selected. Open the Outlet profile tab.")

with tab_profile:
    relevant_codes = [str(code) for code in data.outlets[
        data.outlets["Territory"] == bdm["Territory Normalized"]
    ]["Outlet Code"].tolist()]

    if "selected_outlet_code" not in st.session_state or st.session_state["selected_outlet_code"] not in relevant_codes:
        st.session_state["selected_outlet_code"] = relevant_codes[0] if relevant_codes else None

    selected_code = st.selectbox(
        "Choose outlet",
        options=relevant_codes,
        index=relevant_codes.index(st.session_state["selected_outlet_code"])
        if st.session_state["selected_outlet_code"] in relevant_codes
        else 0,
        format_func=lambda code: (
            f"{code} — "
            f"{data.outlets.loc[data.outlets['Outlet Code'] == code, 'Outlet Name'].iloc[0]}"
            if pd.notna(data.outlets.loc[data.outlets['Outlet Code'] == code, 'Outlet Name'].iloc[0])
            else code
        ),
    )
    st.session_state["selected_outlet_code"] = selected_code

    if selected_code:
        recommendation = build_outlet_recommendation(selected_code, data)
        outlet = data.outlets[data.outlets["Outlet Code"] == selected_code].iloc[0]

        st.subheader(recommendation["outlet_name"] or "Outlet name unavailable")
        st.caption(
            f"{selected_code} • {recommendation['town']} • "
            f"{recommendation['category']} • Status: {recommendation['status']}"
        )

        profile1, profile2, profile3 = st.columns(3)
        profile1.metric("Priority", f"{recommendation['priority_level']} ({recommendation['priority_score']})")
        profile2.metric(
            "Latest billing",
            format_currency(recommendation["recent_billing_performance"]["latest_value"]),
        )
        last_visit = recommendation["last_recorded_visit"]
        profile3.metric(
            "Last recorded visit",
            last_visit["date"] if last_visit else "No history",
        )

        st.markdown("#### Why this outlet needs attention")
        for reason in recommendation["recommendation_reasons"]:
            st.markdown(f"- {reason}")
        st.info(recommendation["suggested_business_action"])

        st.markdown("#### Conversation checklist")
        checklist = generate_conversation_checklist(selected_code, data)
        completed_count = sum(
            1
            for point in checklist
            if st.session_state.get(f"checklist_complete_{bdm_code}_{selected_code}_{point['id']}", False)
        )
        st.caption(f"{completed_count} of {len(checklist)} discussion points completed")

        for point in checklist:
            checkbox_key = f"checklist_complete_{bdm_code}_{selected_code}_{point['id']}"
            response_key = f"checklist_response_{bdm_code}_{selected_code}_{point['id']}"
            completed = st.checkbox(
                point["prompt"],
                key=checkbox_key,
            )
            if completed:
                st.text_area(
                    point["response_label"],
                    key=response_key,
                    placeholder="Record the owner's response or agreed detail",
                    height=70,
                )
            elif response_key in st.session_state:
                st.text_area(
                    point["response_label"],
                    key=response_key,
                    placeholder="Record the owner's response or agreed detail",
                    height=70,
                )

        st.markdown("#### Record this visit")
        st.caption(
            "This is a manual BDM-recorded outcome. It does not verify physical presence."
        )

        submission_key_session = f"visit_submission_key_{bdm_code}_{selected_code}"
        if submission_key_session not in st.session_state:
            st.session_state[submission_key_session] = str(uuid.uuid4())
        submission_key = st.session_state[submission_key_session]

        confirmation_key = f"visit_confirmation_{bdm_code}_{selected_code}"
        if st.session_state.get(confirmation_key):
            st.success(st.session_state.pop(confirmation_key))

        with st.form(key=f"record_visit_{bdm_code}_{selected_code}", clear_on_submit=False):
            st.markdown(
                f"**BDM:** {bdm['Name']} ({bdm_code})  \n"
                f"**Outlet:** {recommendation['outlet_name'] or 'Name unavailable'} ({selected_code})"
            )

            challenges = st.text_area(
                "Business challenges identified",
                placeholder="Only record challenges raised during the conversation",
                height=90,
            )
            owner_feedback = st.text_area(
                "Shop owner's feedback",
                placeholder="Record the owner's own feedback",
                height=90,
            )
            agreed_actions = st.text_area(
                "Agreed actions",
                placeholder="What was specifically agreed?",
                height=90,
            )

            st.markdown("**Optional next order details**")
            include_order = st.checkbox("Add voluntarily provided next-order details")
            next_order_details = ""
            next_order_units = None
            next_order_value = None
            if include_order:
                next_order_details = st.text_area(
                    "Order details",
                    placeholder="Model mix, timing or other details provided by the owner",
                    height=70,
                )
                unit_col, value_col = st.columns(2)
                with unit_col:
                    units_input = st.number_input(
                        "Next order units",
                        min_value=0,
                        step=1,
                        value=0,
                    )
                    if units_input > 0:
                        next_order_units = int(units_input)
                with value_col:
                    value_input = st.number_input(
                        "Next order value (₹)",
                        min_value=0.0,
                        step=1000.0,
                        value=0.0,
                    )
                    if value_input > 0:
                        next_order_value = float(value_input)

            add_follow_up = st.checkbox("Set a follow-up date")
            follow_up_date = None
            if add_follow_up:
                follow_up_date = st.date_input(
                    "Follow-up date",
                    min_value=datetime.now().date(),
                    value=datetime.now().date(),
                )

            submitted = st.form_submit_button(
                "Save visit outcome",
                use_container_width=True,
            )

            if submitted:
                if not agreed_actions.strip():
                    st.error("Agreed actions are required before saving.")
                else:
                    completed_items = [
                        point["id"]
                        for point in checklist
                        if st.session_state.get(
                            f"checklist_complete_{bdm_code}_{selected_code}_{point['id']}",
                            False,
                        )
                    ]
                    checklist_responses = {
                        point["id"]: str(
                            st.session_state.get(
                                f"checklist_response_{bdm_code}_{selected_code}_{point['id']}",
                                "",
                            )
                        ).strip()
                        for point in checklist
                        if str(
                            st.session_state.get(
                                f"checklist_response_{bdm_code}_{selected_code}_{point['id']}",
                                "",
                            )
                        ).strip()
                    }

                    visit_id = f"FA-{uuid.uuid4().hex[:12].upper()}"
                    recorded_at = datetime.now().isoformat(timespec="seconds")
                    visit = RecordedVisit(
                        visit_id=visit_id,
                        submission_key=submission_key,
                        bdm_code=bdm_code,
                        outlet_code=selected_code,
                        recorded_at=recorded_at,
                        completed_checklist_items=completed_items,
                        checklist_responses=checklist_responses,
                        business_challenges=challenges,
                        owner_feedback=owner_feedback,
                        agreed_actions=agreed_actions,
                        next_order_details=next_order_details,
                        next_order_units=next_order_units,
                        next_order_value=next_order_value,
                        follow_up_date=(
                            follow_up_date.isoformat()
                            if follow_up_date is not None
                            else None
                        ),
                    )
                    try:
                        inserted = visit_repository.insert_visit(visit)
                    except VisitValidationError as exc:
                        st.error(str(exc))
                        inserted = False

                    if inserted:
                        st.session_state[confirmation_key] = (
                            f"Visit outcome saved successfully as {visit_id} "
                            f"at {recorded_at}. Physical presence is not claimed."
                        )
                        st.session_state[submission_key_session] = str(uuid.uuid4())
                        st.rerun()
                    else:
                        if visit_repository.submission_key_exists(submission_key):
                            st.warning("This submission was already saved.")
                        else:
                            st.error("The visit could not be saved.")

        st.markdown("#### Billing trend")
        billing = get_outlet_billing(selected_code, data)
        if billing.empty:
            st.warning(
                "No billing records are available in the supplied extract. "
                "No missing month is being shown as confirmed zero."
            )
        else:
            timeline_records = get_billing_timeline(selected_code, data)

            fig = go.Figure()
            fig.add_trace(
                go.Scatter(
                    x=timeline_records["Month Parsed"],
                    y=timeline_records["Chart Value"],
                    mode="lines+markers",
                    name="Billing",
                    line={"color": "#2563eb", "width": 3},
                    marker={"size": 9},
                    hovertemplate="%{x|%b %Y}<br>₹%{y:,.0f}<extra></extra>",
                )
            )
            zeros = timeline_records[timeline_records["Status"] == "confirmed_zero"]
            if not zeros.empty:
                fig.add_trace(
                    go.Scatter(
                        x=zeros["Month Parsed"],
                        y=zeros["Value"],
                        mode="markers",
                        name="Confirmed zero",
                        marker={"size": 12, "color": "#dc2626", "symbol": "circle-open"},
                        hovertemplate="%{x|%b %Y}<br>Confirmed zero billing<extra></extra>",
                    )
                )

            fig.update_layout(
                height=320,
                margin={"l": 10, "r": 10, "t": 20, "b": 20},
                legend={"orientation": "h", "y": -0.25},
                hovermode="x",
            )
            fig.update_yaxes(title="Billing value", rangemode="tozero", tickprefix="₹")
            fig.update_xaxes(title=None, tickformat="%b\n%Y")
            st.plotly_chart(fig, use_container_width=True)

            comparison = build_billing_comparison(selected_code, data)
            st.markdown("#### Month-on-month comparison")
            display_comparison = comparison.copy()
            display_comparison["Value"] = display_comparison["Value"].map(format_currency)
            display_comparison["Change"] = display_comparison["Change"].map(
                lambda value: "—" if pd.isna(value) else format_currency(float(value))
            )
            display_comparison["Change pct"] = display_comparison["Change pct"].map(
                lambda value: "—" if pd.isna(value) else f"{value:+.1f}%"
            )
            st.dataframe(
                display_comparison,
                use_container_width=True,
                hide_index=True,
            )

        st.markdown("#### Business insights")
        for insight in build_business_insights(selected_code, data):
            st.markdown(f"- {insight}")

        st.markdown("#### Historical visits")
        visits = get_historical_visits(selected_code, data)
        if visits.empty:
            st.info("No historical visit record exists for this outlet.")
        else:
            recent_visits = visits.head(5).copy()
            for _, visit in recent_visits.iterrows():
                purpose = visit["Purpose"] if pd.notna(visit["Purpose"]) else "Purpose not recorded"
                remark = visit["Remarks"] if pd.notna(visit["Remarks"]) else "No remark recorded"
                date_text = visit["Visit Date Parsed"].strftime("%d %b %Y")
                st.markdown(
                    f"""
                    <div class="fa-card">
                        <div class="fa-name">{date_text}</div>
                        <div class="fa-meta">{purpose} · {visit['BDM Name']} ({visit['BDM Code']})</div>
                        <div class="fa-action">{remark}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        st.caption(
            "Historical records are not independently verified physical presence."
        )

with tab_followups:
    st.subheader("Pending follow-ups")
    st.caption("Actions recorded manually by the BDM, not independent visit verification.")

    pending = visit_repository.get_pending_followups(bdm_code)
    if not pending:
        st.info("No upcoming follow-up dates are recorded for this BDM.")
    else:
        today = datetime.now().date()
        for visit in pending:
            outlet_row = data.outlets[data.outlets["Outlet Code"] == visit.outlet_code]
            outlet_name = (
                outlet_row.iloc[0]["Outlet Name"]
                if not outlet_row.empty and pd.notna(outlet_row.iloc[0]["Outlet Name"])
                else "Outlet name unavailable"
            )
            follow_up = date.fromisoformat(visit.follow_up_date)
            days = (follow_up - today).days
            when = "Due today" if days == 0 else f"Due in {days} days" if days > 0 else f"{abs(days)} days overdue"
            st.markdown(
                f"""
                <div class="fa-card">
                    <div class="fa-name">{outlet_name} · {follow_up.strftime("%d %b %Y")}</div>
                    <div class="fa-meta">{visit.outlet_code} · {when} · {visit.visit_id}</div>
                    <div class="fa-action"><b>Agreed action:</b> {visit.agreed_actions}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("#### Recently recorded visits")
    recent_visits = visit_repository.get_visits_for_bdm(bdm_code)
    if not recent_visits:
        st.info("No newly recorded visits are stored for this BDM.")
    else:
        for visit in recent_visits[:10]:
            outlet_row = data.outlets[data.outlets["Outlet Code"] == visit.outlet_code]
            outlet_name = (
                outlet_row.iloc[0]["Outlet Name"]
                if not outlet_row.empty and pd.notna(outlet_row.iloc[0]["Outlet Name"])
                else "Outlet name unavailable"
            )
            recorded = datetime.fromisoformat(visit.recorded_at)
            st.markdown(
                f"""
                <div class="fa-card">
                    <div class="fa-name">{outlet_name}</div>
                    <div class="fa-meta">{visit.outlet_code} · Recorded {recorded.strftime("%d %b %Y %H:%M")} · {visit.visit_id}</div>
                    <div class="fa-action"><b>Challenges:</b> {visit.business_challenges or "Not recorded"}</div>
                    <div class="fa-action"><b>Owner feedback:</b> {visit.owner_feedback or "Not recorded"}</div>
                    <div class="fa-action"><b>Agreed actions:</b> {visit.agreed_actions}</div>
                    <div class="fa-action"><b>Completed discussions:</b> {", ".join(visit.completed_checklist_items) or "None recorded"}</div>
                    <div class="fa-action"><b>Next order:</b> {visit.next_order_details or "Not volunteered"}"""
                f"""
                    {" · Units: " + str(visit.next_order_units) if visit.next_order_units is not None else ""}
                    {" · Value: ₹" + format(f"{visit.next_order_value:,.0f}") if visit.next_order_value is not None else ""}
                    </div>
                    <div class="fa-meta">Newly recorded visit — separate from historical CSV visits</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
