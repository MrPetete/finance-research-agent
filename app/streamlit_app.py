"""Streamlit company lookup and research report."""

import logging

import streamlit as st

from src.orchestrator import analyze
from src.tools.sec_ua import SecUserAgentError


st.set_page_config(page_title="Finance Research Agent")
st.title("Finance Research Agent")
st.caption("Look up a company by name or ticker.")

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
                report = analyze(company)
        except SecUserAgentError:
            st.warning("Set SEC_UA to your app name and contact email for live filing data. You can still view the JD.com sample.")
        except Exception:
            logging.getLogger(__name__).exception("Company analysis failed")
            st.error("The report could not be generated. Try again in a moment.")
        else:
            st.divider()
            st.markdown(report)
