"""Streamlit company lookup and research report."""

from base64 import b64encode
import json
import logging
import os
import re
from html import escape
from math import isfinite
from pathlib import Path

import streamlit as st

from src.agents import insights
from src.agents.report_agent import RISK_LABEL, follow_up_section, generate_report, metric_label
from src.agents.risk_agent import run_risk_analysis
from src.agents.verification_agent import run_verification
from src.report_pdf import report_pdf
from src.orchestrator import analyze_company, lookup_message
from src.tools.sec_ua import SecUserAgentError


st.set_page_config(page_title="Finance Research Agent", layout="wide")
ASSETS = Path(__file__).resolve().parent
st.html(ASSETS / "workspace.css")
review_mode = "SEC_REVIEW_DIR" in os.environ
mode = "Offline SEC snapshot" if review_mode else ("Offline cache" if os.getenv("EDGAR_CACHE_MODE") == "offline" else "SEC EDGAR")
st.html(f"""<div class="mast"><div class="brand">
<span class="docmark" aria-hidden="true"></span>Finance Research Agent</div><div class="mode">{mode}</div></div>""")


def select_company(symbol):
    st.session_state.query = symbol


def show_evidence(analysis):
    sources = {s["source_id"]: s for s in analysis["sources"]}
    evidence = analysis.get("evidence") or {}
    outcomes = {}
    for fact in analysis["verified_facts"]:
        label = "Exact match" if len(set(fact["values"])) == 1 else "Within tolerance"
        outcomes.update({sid: label for sid in fact["source_ids"]})
    for conflict in analysis["contradictions"]:
        outcomes.update({sid: "Conflict" for sid in conflict["source_ids"]})
    rows = []
    for row in analysis["raw_data"]:
        sid, value = row.get("source_id"), row.get("value")
        if sid not in sources or row.get("error") or type(value) not in (int, float) or not isfinite(value):
            continue
        source = sources[sid]
        meta = evidence.get("by_source", {}).get(sid, evidence)
        origin = {"cache": "Cached", "live": "Live"}.get(meta.get("origin"), "Retrieved")
        stamp = meta.get("retrieved_at_utc") or source.get("retrieved_at") or "Date unavailable"
        period = row.get("fiscal_year_end") or row.get("event_date") or row.get("period") or "Undated"
        if source.get("document_type") == "6-K" and row.get("event_date"):
            period += " (announcement)"
        name = escape(" · ".join(filter(None, (source.get("publisher"), source.get("document_type")))) or sid)
        url = source.get("url") or ""
        if url.startswith("https://www.sec.gov/"):
            name = f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{name} ↗</a>'
        if source.get("content_class") == "synthetic":
            name += " (synthetic)"
        figure = f"{value:,}%" if row["unit"] == "percent" else f'{escape(row["unit"])} {value:,}'
        status = outcomes.get(sid, "Single filing" if row["metric"] == "Revenue" else "Not compared")
        rows.append(f'<tr><th scope="row">{escape(metric_label(row["metric"]))}<small>{escape(period)}</small></th>'
                    f'<td>{figure}<small>{status}</small></td><td>{name}<small>{escape(sid)}</small></td>'
                    f'<td>{origin}<small>{escape(stamp.replace("T", " ").replace("+00:00", " UTC"))}</small></td></tr>')
    if rows:
        st.html('<div class="evidence"><table><caption>Filing evidence</caption><thead><tr><th>Metric &amp; date</th>'
                '<th>Reported value</th><th>Source</th><th>Retrieval</th></tr></thead><tbody>' + ''.join(rows) + '</tbody></table></div>')


def show_summary(analysis, report):
    listing = analysis.get("lookup") or {}
    identity = f"{listing['ticker']} · CIK {listing['cik']}" if listing else ""
    rows = [r for r in analysis.get("raw_data", []) if r.get("metric") == "Revenue"
            and not r.get("error") and r.get("fiscal_year_end") and r.get("unit") == "CNY"
            and type(r.get("value")) in (int, float) and isfinite(r["value"]) and r["value"] >= 0]
    cited = {s["source_id"]: s for s in analysis.get("sources", []) if s.get("url")}
    rows = sorted((r for r in rows if r.get("source_id") in cited), key=lambda r: r["fiscal_year_end"])
    if not rows:
        show_comparisons(analysis)
        st.markdown(report)
        return
    synthetic = any(s.get("content_class") == "synthetic" for s in cited.values())
    if synthetic:
        identity += " · Synthetic data"
    st.html(f'<div class="brief-head"><h1>{escape(analysis["company"])}</h1><span>{escape(identity)}</span></div>')
    with st.container(key="results"):
        left, right = st.columns([1.55, 1], gap="large")
        with left:
            maximum = max(r["value"] for r in rows) or 1
            bars = []
            for row in rows:
                amount = row["value"]
                width = 100 * amount / maximum
                value = f"{amount / 1e9:,.3f} billion" if amount >= 1e9 else f"{amount:,}"
                url = cited[row["source_id"]]["url"]
                period = f'Year ended {escape(row["fiscal_year_end"])}'
                if url.startswith("https://www.sec.gov/"):
                    period = (f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer" '
                              f'aria-label="Open SEC filing for {period}">{period}</a>')
                bar = (f'<div class="track" aria-hidden="true"><span style="width:{width:.3f}%"></span></div>'
                       if len(rows) > 1 and len({r["fiscal_year_end"] for r in rows}) == len(rows) else '')
                bars.append(f'<div><div class="period"><span>{period}</span><b>CNY {value}</b></div>{bar}</div>')
            # Reuse the report's validated change instead of calculating a second rate.
            rate = re.search(r"\*\*Revenue YoY: ([+−-]?[0-9,.]+%)\*\*", report)
            trend = f'<div class="trend"><b>{rate[1]}</b> year over year</div>' if rate else ''
            note = 'One fiscal period available. No annual change calculated.' if len(rows) == 1 else 'See the report for fiscal periods and filing references.'
            if rate and 'same filing' in report:
                note = 'One filing, two fiscal years. This measures change, not independent confirmation.'
            st.html(f'<div class="section-head"><strong>Annual revenue</strong></div><div class="ledger">{"".join(bars)}</div>{trend}<div class="note">{note}</div>')
        with right:
            with st.container(key=analysis.get("risk_level", "unknown")):
                show_comparisons(analysis)
            for fact in analysis.get("verified_facts", []):
                if fact.get("metric") == "jd_ownership_pct_of_dada" and fact.get("values"):
                    values = list(dict.fromkeys(fact["values"]))
                    figures = ' and '.join(f'{v}%' for v in values)
                    status = 'Exact match' if len(values) == 1 else 'Within tolerance'
                    st.html(f'<strong>JD’s ownership of Dada: {escape(figures)}</strong><div class="note">{status} across the two historical filings.</div>')
            if not analysis.get("verified_facts") and not analysis.get("contradictions"):
                st.html('<strong>Independent verification unavailable</strong><div class="note">Check another source for the same fiscal period and currency.</div>')
    show_evidence(analysis)
    with st.expander("Full report and filing citations", icon=":material/description:"):
        st.markdown(report)
    with st.container(horizontal=True):
        st.download_button("Download PDF", lambda: report_pdf(report), file_name="research-report.pdf",
                           mime="application/pdf", icon=":material/download:", on_click="ignore")
        st.download_button("Markdown (.md)", report, file_name="research-report.md", mime="text/markdown",
                           icon=":material/description:", on_click="ignore")
    actions = report.partition("## Recommended follow-up actions\n\n")[2]
    if actions:
        with st.container(key="checks"):
            st.subheader("Recommended follow-up actions")
            st.markdown(actions)


def show_comparisons(analysis):
    contradictions = analysis["contradictions"]
    total = len(contradictions) + len(analysis["verified_facts"])
    if not total:
        st.caption("No comparable figures from distinct sources.")
        return

    st.metric(RISK_LABEL, analysis["risk_level"].title())
    st.caption("This measures source disagreement, not investment risk.")
    st.progress(len(contradictions) / total, text=f"{len(contradictions)} of {total} comparisons flagged")
    if not contradictions:
        return

    sources = {source["source_id"]: source for source in analysis["sources"]}
    st.subheader("Compare conflicting figures")
    for conflict in contradictions:
        context = conflict.get("transaction_id") or conflict["period"]
        title = metric_label(conflict["metric"])
        with st.expander(f"{title} · {context}", expanded=True):
            values = conflict["values"]
            if conflict["unit"] == "percent":
                gap = max(values) - min(values)
                st.caption(f"Difference: {gap:g} percentage points. Flagged because {conflict['rule']}.")
            else:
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
                if label == source_id:
                    label = f"Source {source_id}"
                figure = f"{value:,}%" if conflict["unit"] == "percent" else f"{value:,} {conflict['unit']}"
                column.metric(label or "Unknown source", figure)
                if date:
                    column.caption(date)
                url = source.get("url") or ""
                if url.startswith(("https://", "http://")):
                    column.link_button(f"Open source {source_id}", url)


if st.session_state.get("demo"):
    back = "Back to report" if "lookup_result" in st.session_state else "Back to search"
    if st.button(back, icon=":material/arrow_back:"):
        st.session_state.query = st.session_state.pop("query_before_demo", "")
        st.session_state.demo = False
        st.rerun()
    path = Path(__file__).resolve().parents[1] / "benchmarks" / "verification_v1.json"
    try:
        cases = json.loads(path.read_text(encoding="utf-8"))
        data = next(case["input"] for case in cases if case["id"] == "W3-29")
        if not all(s["content_class"] == "synthetic" for s in data["sources"]):
            raise ValueError("Expected synthetic sources")
        a, b = data["raw_data"]
        st.warning("Synthetic demo · W3-29. Two fictional sources describe the same acquisition. No company data changes.")
        with st.container(key="experiment"):
            st.html('<strong>When do the sources disagree?</strong><div class="note">Source A stays at 34%. Move Source B to 34% for a match, 34.5% for the cutoff or 36% for a conflict.</div>')
            b["value"] = st.slider("Source B ownership", 32.0, 37.0, float(b["value"]), 0.1, format="%.1f%%")
        verified = run_verification(data)
        risks = run_risk_analysis(verified)
    except (OSError, ValueError, KeyError, TypeError, StopIteration):
        st.error("Example unavailable. Check that benchmarks/verification_v1.json contains W3-29.")
    else:
        gap = abs(a["value"] - b["value"])
        flagged = bool(verified["contradictions"])
        verdict = "Conflict flagged" if flagged else ("Within tolerance" if gap else "Exact match")
        with st.container(key="disagree" if flagged else "agree"):
            st.subheader(f"Subsidiary ownership · {verdict}")
            st.caption(f"Difference: {gap:g} percentage points. Only gaps above 0.5 percentage points trigger a flag.")
            risk, first, second = st.columns(3)
            risk.metric(RISK_LABEL, risks["risk_level"].title())
            risk.caption("Not investment risk")
            for col, row in [(first, a), (second, b)]:
                col.metric(f"Source {row['source_id']}", f"{row['value']:g}%")
                col.caption(row["event_date"])
        if flagged:
            st.markdown(follow_up_section(verified))
        elif gap:
            st.caption("Both figures are retained. The verifier does not average them.")
    st.stop()


with st.container(key="desk"):
    intro = st.empty()
    with st.form("company_lookup", border=False):
        field, action = st.columns([5, 1])
        company = field.text_input("Company name or ticker", key="query", icon=":material/search:",
                                   placeholder="Company name or ticker", label_visibility="collapsed")
        submitted = action.form_submit_button("Analyze", type="primary", width="stretch")
    if review_mode:
        with st.container(key="issuers", horizontal=True, gap="small"):
            for name, ticker in [("JD.com", "JD"), ("Alibaba", "BABA"), ("Baidu", "BIDU")]:
                if st.button(f"{name} · {ticker}", on_click=select_company, args=(ticker,)):
                    company, submitted = ticker, True
    with st.container(key="examples", horizontal=True):
        show_sample = not review_mode and st.button("JD filing · FY2025 only", icon=":material/history:")
        has_report = "lookup_result" in st.session_state
        if st.button("Test how conflicts are flagged", icon=":material/tune:"):
            st.session_state.demo = True
            st.session_state.query_before_demo = company
            st.rerun()
    if not (submitted or show_sample or has_report):
        art = b64encode((ASSETS / "filings.svg").read_bytes()).decode("ascii")
        intro.html(f'<div class="intro"><h1>Research a company</h1><p>Compare financial figures, spot disagreements and trace each claim to its original filing.</p><img class="art" alt="" src="data:image/svg+xml;base64,{art}"></div>')
if not has_report and not submitted:
    st.caption("Search other tickers for company details only. The conflict demo uses fictional figures." if review_mode else "Enter JD for the full report. The FY2025 shortcut shows one figure. The conflict demo uses fictional figures.")

if submitted or show_sample:
    st.session_state.pop("lookup_result", None)
    st.session_state.pop("research_plan", None)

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
                if not analysis.get("lookup", {}).get("analysis_supported", True):
                    st.info(lookup_message(analysis["lookup"]))
                    st.stop()
                report = generate_report(analysis)
        except SecUserAgentError:
            st.warning("Set SEC_UA to your app name and contact email for live filing data. You can still open the FY2025 filing above.")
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
    show_summary(analysis, report)
    items = insights.prepare(analysis)
    if items:
        with st.container(key="aiInsights"):
            st.html("<strong>Optional · Prioritize the next checks</strong>")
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
