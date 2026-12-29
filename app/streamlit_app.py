"""Streamlit company lookup and research report."""

import json
import logging
import os
from pathlib import Path

import streamlit as st

from src.agents import insights
from src.agents.report_agent import RISK_LABEL, follow_up_section, generate_report, metric_label
from src.agents.risk_agent import run_risk_analysis
from src.agents.verification_agent import run_verification
from src.orchestrator import analyze_company, lookup_message
from src.tools.sec_ua import SecUserAgentError


st.set_page_config(page_title="Finance Research Agent")
st.title("Finance Research Agent")
review_mode = "SEC_REVIEW_DIR" in os.environ
if review_mode:
    st.caption("Offline SEC snapshot · JD.com (JD), Alibaba (BABA) and Baidu (BIDU). Other listings are lookup only.")
else:
    st.caption("Enter JD for the filing report, or choose an example below.")


def show_comparisons(analysis, *, example=False):
    contradictions = analysis["contradictions"]
    total = len(contradictions) + len(analysis["verified_facts"])
    if not total:
        st.caption("No comparable figures from distinct sources.")
        return

    st.metric(RISK_LABEL, analysis["risk_level"].title())
    if not example:
        st.caption("This measures how often sources disagree, not investment risk.")
    st.progress(len(contradictions) / total, text=f"{len(contradictions)} of {total} comparisons flagged")
    if not contradictions:
        return

    sources = {source["source_id"]: source for source in analysis["sources"]}
    if not example:
        st.subheader("Compare conflicting figures")
    for conflict in contradictions:
        context = conflict.get("transaction_id") or conflict["period"]
        title = metric_label(conflict["metric"])
        with st.expander(title if example else f"{title} · {context}", expanded=True):
            values = conflict["values"]
            if conflict["unit"] == "percent":
                gap = max(values) - min(values)
                st.caption(f"Difference: {gap:g} percentage points. Flagged because {conflict['rule']}.")
            else:
                st.caption(f"Flagged because {conflict['rule']}.")
            if conflict["synthetic"] and not example:
                st.caption("Includes synthetic test evidence.")
            dates = conflict.get("event_dates", [conflict.get("period")] * len(conflict["values"]))
            columns = st.columns(2)
            for index, (source_id, value, date) in enumerate(
                zip(conflict["source_ids"], conflict["values"], dates)
            ):
                source = sources.get(source_id, {})
                column = columns[index % 2]
                label = " · ".join(filter(None, (source_id, source.get("publisher"), source.get("document_type"))))
                if label == source_id:
                    label = f"Source {source_id}"
                figure = f"{value:,}%" if conflict["unit"] == "percent" else f"{value:,} {conflict['unit']}"
                column.metric(label or "Unknown source", figure)
                if date:
                    column.caption(date)
                url = source.get("url") or ""
                if url.startswith(("https://", "http://")):
                    column.link_button(f"Open source {source_id}", url)


with st.form("company_lookup"):
    company = st.text_input("Company name or ticker", placeholder="JD, BABA or BIDU" if review_mode else "JD.com or JD")
    lookup, sample, example = st.columns([1, 1.5, 2])
    submitted = lookup.form_submit_button("Analyze", type="primary")
    show_sample = sample.form_submit_button("View JD.com sample")
    show_example = example.form_submit_button("View contradiction example")

if submitted or show_example or show_sample:
    st.session_state.pop("lookup_result", None)
    st.session_state.pop("research_plan", None)

if show_example:
    path = Path(__file__).resolve().parents[1] / "benchmarks" / "verification_v1.json"
    try:
        cases = json.loads(path.read_text(encoding="utf-8"))
        data = next(case["input"] for case in cases if case["id"] == "W3-29")
        if not all(s["content_class"] == "synthetic" for s in data["sources"]):
            raise ValueError("Expected synthetic sources")
        verified = run_verification(data)
        risks = run_risk_analysis(verified)
    except (OSError, ValueError, KeyError, TypeError, StopIteration):
        st.error("Example unavailable. Check that benchmarks/verification_v1.json contains W3-29.")
    else:
        st.warning("Synthetic example W3-29: two invented sources report different stakes in the same acquisition.")
        show_comparisons({**data, **verified, **risks}, example=True)
        st.caption("The flag measures disagreement, not investment risk.")
        st.markdown(follow_up_section(verified))
elif show_sample:
    st.header("JD.com, Inc.")
    st.caption("Sample report · Historical filing · Fiscal year ended December 31, 2025")
    st.metric("Net revenue", "CNY 1,309.085 billion")
    st.markdown(
        "Source S01 · U.S. SEC EDGAR · Form 20-F · Filed April 16, 2026  \n"
        "Extracted from XBRL · "
        "[Open filing 0001193125-26-157870]"
        "(https://www.sec.gov/Archives/edgar/data/1549802/000119312526157870/"
        "0001193125-26-157870-index.htm)"
    )
elif submitted:
    company = company.strip()
    if not company:
        st.warning("Enter a company name or ticker to start.")
    else:
        try:
            with st.spinner("Preparing report…"):
                analysis = analyze_company(company)
                if not analysis.get("lookup", {}).get("analysis_supported", True):
                    st.info(lookup_message(analysis["lookup"]))
                    st.stop()
                report = generate_report(analysis)
        except SecUserAgentError:
            st.warning("Set SEC_UA to your app name and contact email for live filing data. You can still view the JD.com sample.")
        except Exception:
            logging.getLogger(__name__).exception("Company analysis failed")
            if review_mode:
                st.error("Could not validate the offline snapshot. Check the review files and cache settings.")
            else:
                st.error("The report could not be generated. Try again in a moment.")
        else:
            st.session_state.lookup_result = analysis, report

if "lookup_result" in st.session_state:
    analysis, report = st.session_state.lookup_result
    st.divider()
    if review_mode:
        listing = analysis["lookup"]
        st.caption(f"{listing['ticker']} · SEC CIK {listing['cik']} · Cached filing evidence")
    show_comparisons(analysis)
    st.markdown(report)
    items = insights.prepare(analysis)
    if items:
        st.divider()
        st.subheader("AI Research Insights")
        st.caption("Optional online request. Sends selected figures, dates, source IDs and verification "
                   "results to the configured model. API charges may apply. No new filings are fetched.")
        if "research_plan" in st.session_state:
            st.caption("AI selected and ranked the checks. Figures and citations come from the report above.")
            st.markdown(st.session_state.research_plan)
        elif not insights.configured():
            st.info("AI insights are not configured. The filing report is available above.")
        elif st.button("Generate AI Research Insights"):
            try:
                with st.spinner("Prioritizing research checks…"):
                    plan = insights.render(items, insights.request_plan(items))
            except Exception:
                st.warning("Could not generate a validated research plan. Your report is unchanged. Try again later.")
            else:
                st.session_state.research_plan = plan
                st.rerun()