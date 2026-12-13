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
                "document_type": "20-F", "filing_date": "2026-04-16", "content_class": "real",
            }],
        }, {"origin": "cache", "retrieved_at_utc": "2026-12-11T19:04:49+00:00"})

    monkeypatch.setattr(research_agent, "build_result_cached", collect)
    app_path = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
    app = AppTest.from_file(str(app_path)).run()

    app.button[0].click().run()
    assert app.warning[0].value == "Enter a company name or ticker to start."

    app.text_input[0].set_value("Test Corp")
    app.button[0].click().run()
    assert "No evidence found" in app.markdown[0].value
    assert "risk level" not in app.markdown[0].value.lower()

    app.text_input[0].set_value("JD.com, Inc")
    app.button[0].click().run()
    assert "No evidence found" in app.markdown[0].value
    assert "risk level" not in app.markdown[0].value.lower()

    app.text_input[0].set_value(company)
    app.button[0].click().run()
    report = app.markdown[0].value
    assert "# JD.com, Inc. — Research Report" in report
    assert "CNY 1,158,819,000,000" in report
    assert "2024-12-31" in report
    assert "S01 · SEC EDGAR · 20-F · filed 2026-04-16" in report
    assert filing_url in report
    assert "cached (SEC EDGAR)" in report
    assert "2026-12-11T19:04:49+00:00" in report
    assert "**Prototype risk level:** low" in report

    def missing_contact(company):
        raise SecUserAgentError()

    monkeypatch.setattr(orchestrator, "analyze", missing_contact)
    app.button[0].click().run()
    assert "Set SEC_UA" in app.warning[0].value

    app.button[1].click().run()
    assert "Sample report" in app.caption[1].value
    assert app.metric[0].value == "CNY 1,309.085 billion"
    assert "sec.gov/" in app.markdown[0].value
    assert not app.exception
