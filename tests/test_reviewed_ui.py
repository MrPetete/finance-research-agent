"""Opt-in snapshot UI. Use synthetic caches only, never a developer's private files."""
import hashlib
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src import orchestrator
from src.agents import insights
from tests.tools.test_annual_preview import case  # noqa: F401

APP = str(Path(__file__).resolve().parents[1] / 'app/streamlit_app.py')


def submit(app, name):
    app.text_input[0].set_value(name)
    app.button[0].click().run()
    assert not app.exception
    return '\n'.join(m.value for m in app.markdown)


@pytest.fixture
def reviewed(case, monkeypatch):
    view, _, files = case
    monkeypatch.setenv('SEC_REVIEW_DIR', 'synthetic')
    monkeypatch.setattr(orchestrator, 'reviewed_lookup', lambda name: view(name, own=True))
    monkeypatch.setattr(orchestrator, 'run_research_with_meta', lambda *_: pytest.fail('legacy fallback'))
    monkeypatch.setattr(insights, 'request_plan', lambda *_: pytest.fail('unexpected AI request'))
    return AppTest.from_file(APP, default_timeout=15).run(), files


def test_switching_companies_does_not_mix_evidence(reviewed):
    app, _ = reviewed
    jd = submit(app, 'JD')
    assert '+12.97%' in jd and 'S01' in jd and 'S02' in jd
    assert app.get('progress')[0].proto.text == '0 of 1 comparisons flagged'
    for name, sid, end in [('Alibaba', 'S03', '2025-03-31'), ('BIDU', 'S04', '2025-12-31')]:
        text = submit(app, name)
        assert sid in text and end in text and 'one issuer filing' in text
        assert 'Dada' not in text and 'S01' not in text and not app.metric
    assert not submit(app, 'AAPL') and 'Apple' in app.info[0].value
    assert 'not supported' in app.info[0].value and 'lookup_result' not in app.session_state
    assert not submit(app, 'zzzxxyy') and 'No listing' in app.info[0].value
    assert submit(app, 'JD') == jd


def test_missing_period_and_pending_profile(reviewed):
    app, files = reviewed
    files['S01'].unlink()
    text = submit(app, 'JD')
    assert 'S02' in text and 'prior fiscal year' in text and 'S01' not in text
    files['S03'].unlink()
    assert not submit(app, 'BABA') and 'pending' in app.info[0].value.lower()
    assert 'lookup_result' not in app.session_state


@pytest.mark.parametrize('status', ['ambiguous', 'specify_ticker', 'identity_conflict'])
def test_ambiguous_lookup_never_reports(monkeypatch, status):
    monkeypatch.setenv('SEC_REVIEW_DIR', 'test')
    monkeypatch.setattr(orchestrator, 'reviewed_lookup', lambda name: {
        'lookup': {'status': status, 'analysis_supported': False}, 'meta': None, 'result': {}})
    app = AppTest.from_file(APP, default_timeout=15).run()
    assert not submit(app, 'Example') and 'ticker' in app.info[0].value


def test_invalid_pin_stops_before_analysis(tmp_path, monkeypatch):
    monkeypatch.setenv('SEC_REVIEW_DIR', str(tmp_path))
    monkeypatch.setenv('SEC_REVIEW_SHA256', hashlib.sha256(b'original').hexdigest())
    monkeypatch.setenv('EDGAR_CACHE_MODE', 'offline')
    monkeypatch.setenv('EDGAR_CACHE_DIR', str(tmp_path / 'revenue'))
    (tmp_path / 'SEC_recheck.json').write_text('{}')
    monkeypatch.setattr(orchestrator, 'run_research_with_meta', lambda *_: pytest.fail('legacy fallback'))
    app = AppTest.from_file(APP, default_timeout=15).run()
    assert not submit(app, 'JD') and 'snapshot' in app.error[0].value
    assert str(tmp_path) not in app.error[0].value
