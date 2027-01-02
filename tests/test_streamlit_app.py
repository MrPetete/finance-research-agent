from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src import orchestrator
from src.agents import research_agent
from src.tools.sec_ua import SecUserAgentError


@pytest.mark.parametrize("company", ["  JD  ", "jd.com", "JD.com, Inc."])
def test_company_lookup_and_sourced_sample(monkeypatch, company):
    filing_url = "https://www.sec.gov/Archives/edgar/test"

    def collect(**query):
        return ({
            "company": query["company_name"],
            "raw_data": [{
                "source_id": "S01", "metric": "Revenue", "unit": "CNY",
                "value": 1158819000000, "fiscal_year_end": query["fiscal_year_end"],
            }],
            "sources": [{
                "source_id": "S01", "publisher": "SEC EDGAR", "url": filing_url,
                "document_type": "20-F", "filing_date": "2026-04-16", "content_class": "synthetic",
            }],
        }, {"origin": "cache", "retrieved_at_utc": "2026-12-11T19:04:49+00:00"})

    def collect_ownership(**query):
        # An explicit same-day synthetic claim is comparable on both Git baselines.
        rows, sources = [], []
        for form, acc in [("20-F", "0001193125-25-083473"), ("6-K", "0001104659-24-100255")]:
            sid = "html:" + acc
            sources.append({
                "source_id": sid, "accession_number": acc, "origin_id": "synthetic:" + acc,
                "publisher": "Synthetic issuer", "document_type": form,
                "event_date": "2024-09-16", "content_class": "synthetic",
                "url": "https://example.invalid/" + acc,
            })
            rows.append({
                "source_id": sid, "accession_number": acc, "value": 61.5, "unit": "percent",
                "metric": "jd_ownership_pct_of_dada", "event_date": "2024-09-16",
                "transaction_id": "walmart_dada_2024_09", "error": None,
                "excerpt": "[OWNERSHIP] Synthetic holding of 61.5% on September 16, 2024.",
            })
        return ({"company": query["company_name"], "sources": sources, "raw_data": rows},
                {"origin": "cache", "retrieved_at_utc": "2026-12-11T19:04:49+00:00"})

    monkeypatch.setattr(research_agent, "build_ownership_result_cached", collect_ownership)
    monkeypatch.setattr(research_agent, "build_result_cached", collect)
    app_path = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
    app = AppTest.from_file(str(app_path)).run()

    app.button[0].click().run()
    assert app.warning[0].value == "Enter a company name or ticker to start."

    app.text_input[0].set_value("Test Corp")
    app.button[0].click().run()
    assert "No evidence found" in app.markdown[0].value
    assert "risk" not in app.markdown[0].value.lower()

    app.text_input[0].set_value("JD.com, Inc")
    app.button[0].click().run()
    assert "No evidence found" in app.markdown[0].value
    assert "risk" not in app.markdown[0].value.lower()

    app.text_input[0].set_value(company)
    app.button[0].click().run()
    report = app.markdown[0].value
    assert "# JD.com, Inc. — Research Report" in report
    assert "CNY 1,158,819,000,000" in report
    assert "2024-12-31" in report
    assert "S01 · SEC EDGAR · 20-F · filed 2026-04-16" in report
    assert filing_url in report
    assert "html:0001193125-25-083473" in report and "html:0001104659-24-100255" in report
    assert "(synthetic)" in report
    assert "cached (SEC EDGAR)" in report
    assert "2026-12-11T19:04:49+00:00" in report
    assert "JD's ownership of Dada: 61.5%" in report
    assert "jd_ownership_pct_of_dada" not in report and "percent 61.5" not in report
    assert "Week 2" not in report and "**Evidence disagreement risk:** Low" in report
    assert "2024-09-16 (announcement)" in report

    def missing_contact(company):
        raise SecUserAgentError()

    monkeypatch.setattr(orchestrator, "analyze_company", missing_contact)
    app.button[0].click().run()
    assert "Set SEC_UA" in app.warning[0].value

    app.button[1].click().run()
    assert "Sample report" in app.caption[1].value
    assert app.metric[0].value == "CNY 1,309.085 billion"
    assert "sec.gov/" in app.markdown[0].value
    assert not app.exception


@pytest.mark.parametrize("transaction", [False, True])
def test_compares_sources_and_visualizes_risk(monkeypatch, conflicting_research, transaction):
    if transaction:
        for point in conflicting_research["raw_data"]:
            point.pop("fiscal_year_end")
            point["transaction_id"] = "example-acquisition"
        conflicting_research["raw_data"][0]["event_date"] = "2024-12-31"

    monkeypatch.setattr(
        orchestrator, "run_research_with_meta", lambda company: (conflicting_research, None)
    )
    app_path = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
    app = AppTest.from_file(str(app_path)).run()
    app.text_input[0].set_value("Example Company")
    app.button[0].click().run()

    assert not app.exception
    assert [(metric.label, metric.value) for metric in app.metric] == [
        ("Evidence disagreement risk", "High"),
        ("S01 · Example source A", "100 CNY"),
        ("S02 · Example source B", "125 CNY"),
    ]
    assert app.get("progress")[0].proto.text == "1 of 1 comparisons flagged"
    assert [button.proto.url for button in app.get("link_button")] == [
        "https://example.com/a", "https://example.com/b"
    ]
    assert "Includes synthetic test evidence." in [caption.value for caption in app.caption]
    if transaction:
        assert "date unavailable" in app.markdown[0].value


def test_offline_contradiction_example(monkeypatch):
    def no_research(*args, **kwargs):
        pytest.fail("The example must not call a collector")

    monkeypatch.setattr(orchestrator, "run_research_with_meta", no_research)
    path = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
    app = AppTest.from_file(str(path)).run()
    app.text_input[0].set_value("JD")
    next(b for b in app.button if b.label == "Test how conflicts are flagged").click().run()
    assert not app.exception and not app.error
    assert "Synthetic" in app.warning[0].value and "W3-29" in app.warning[0].value
    assert [(m.label, m.value) for m in app.metric] == [
        ("Evidence disagreement risk", "High"), ("Source A", "34%"), ("Source B", "36%")
    ]
    assert "Subsidiary ownership" in app.subheader[0].value
    captions = " ".join(c.value for c in app.caption)
    assert "2 percentage points" in captions and "0.5 percentage points" in captions
    assert "2025-06-10" in captions and "2025-06" in [c.value for c in app.caption]
    assert not app.get("link_button")
    assert "effective date" in app.markdown[0].value
    assert "revenue" not in app.markdown[0].value.lower()
    for amount, status in [(34.5, "Within tolerance"), (34.0, "Exact match"), (34.6, "Conflict flagged")]:
        app.slider[0].set_value(amount).run()
        assert not app.exception and status in app.subheader[0].value
        assert app.metric[2].value == f"{amount:g}%"
    app.button[0].click().run()
    assert not app.slider
    app.button[1].click().run()
    assert not app.warning and not app.expander and app.metric[0].label == "Net revenue"
