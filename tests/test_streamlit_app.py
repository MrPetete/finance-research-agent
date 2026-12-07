from pathlib import Path

from streamlit.testing.v1 import AppTest

from src import orchestrator


def test_company_lookup_and_sourced_sample(monkeypatch):
    calls = []

    def analyze(company):
        calls.append(company)
        return "## Test report"

    monkeypatch.setattr(orchestrator, "analyze", analyze)
    app_path = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
    app = AppTest.from_file(str(app_path)).run()

    app.button[0].click().run()
    assert app.warning[0].value == "Enter a company name or ticker to start."
    assert calls == []

    app.text_input[0].set_value("  JD  ")
    app.button[0].click().run()
    assert "placeholder" in app.info[0].value
    assert app.markdown[0].value == "## Test report"
    assert calls == ["JD"]

    app.button[1].click().run()
    assert "Sample report" in app.caption[1].value
    assert app.metric[0].value == "CNY 1,309.085 billion"
    assert "sec.gov/" in app.markdown[0].value
    assert calls == ["JD"]
    assert not app.exception
