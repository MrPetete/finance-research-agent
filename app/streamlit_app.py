"""Streamlit company lookup and research report."""

import logging

import streamlit as st

from src.agents.report_agent import generate_report
from src.orchestrator import analyze_company
from src.tools.sec_ua import SecUserAgentError


st.set_page_config(page_title="Finance Research Agent")
st.title("Finance Research Agent")
st.caption("Look up a company by name or ticker.")


def show_comparisons(analysis):
    contradictions = analysis["contradictions"]
    total = len(contradictions) + len(analysis["verified_facts"])
    if not total:
        st.caption("No comparable figures from distinct sources.")
        return

    st.metric("Prototype risk level", analysis["risk_level"].title())
    st.progress(len(contradictions) / total, text=f"{len(contradictions)} of {total} comparisons flagged")
    if not contradictions:
        return

    sources = {source["source_id"]: source for source in analysis["sources"]}
    st.subheader("Compare conflicting figures")
    for conflict in contradictions:
        context = conflict.get("transaction_id") or conflict["period"]
        with st.expander(f"{conflict['metric']} · {context}", expanded=True):
            st.caption(f"Flagged because {conflict['rule']}.")
            if conflict["synthetic"]:
                st.caption("Includes synthetic test evidence.")
            dates = conflict.get("event_dates", [conflict.get("period")] * len(conflict["values"]))
            columns = st.columns(2)
            for index, (source_id, value, date) in enumerate(
                zip(conflict["source_ids"], conflict["values"], dates)
            ):
                source = sources.get(source_id, {})
                column = columns[index % 2]
                label = " · ".join(filter(None, (source_id, source.get("publisher"), source.get("document_type"))))
                column.metric(label or "Unknown source", f"{value:,} {conflict['unit']}")
                if date:
                    column.caption(date)
                url = source.get("url") or ""
                if url.startswith(("https://", "http://")):
                    column.link_button(f"Open source {source_id}", url)


with st.form("company_lookup"):
    company = st.text_input("Company name or ticker", placeholder="JD.com or JD")
    submitted = st.form_submit_button("Analyze", type="primary")
    show_sample = st.form_submit_button("View JD.com sample")

if show_sample:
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
                report = generate_report(analysis)
        except SecUserAgentError:
            st.warning("Set SEC_UA to your app name and contact email for live filing data. You can still view the JD.com sample.")
        except Exception:
            logging.getLogger(__name__).exception("Company analysis failed")
            st.error("The report could not be generated. Try again in a moment.")
        else:
            st.divider()
            show_comparisons(analysis)
            st.markdown(report)
