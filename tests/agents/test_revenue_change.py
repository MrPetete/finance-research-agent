"""Hans's synthetic W3 responses are report inputs only, never live collector data."""
import json
from copy import deepcopy
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src import orchestrator
from src.agents.insights import prepare
from src.agents.report_agent import generate_report
from src.agents.risk_agent import run_risk_analysis
from src.agents.verification_agent import run_verification

ROOT = Path(__file__).resolve().parents[2]


def sample(name='JD'):
    fixture = json.loads((ROOT / 'tests/fixtures/w3' / f'{name}.json').read_text(encoding='utf-8'))
    data = fixture['result']
    verified = run_verification(data)
    return {**data, **verified, **run_risk_analysis(verified),
            'lookup': fixture['lookup'], 'evidence': fixture['meta']}


def test_jd_uses_observation_dates_not_shared_filing_date():
    data = sample()
    data['raw_data'].reverse()
    before = deepcopy(data)
    report = generate_report(data)
    assert data == before
    assert '+12.97%' in report and '150,266,000,000' in report
    assert 'FY2024 [S01]' in report and 'FY2025 [S02]' in report
    assert 'same filing' in report and 'synthetic' in report.lower()
    assert 'operating income' in report
    for year, sid in [(2024, 'S01'), (2025, 'S02')]:
        stamp = data['evidence']['by_source'][sid]['retrieved_at_utc']
        assert f'(Revenue FY{year}): cached, retrieved {stamp}' in report
    assert not data['contradictions'] and len(data['verified_facts']) == 1
    assert data['verified_facts'][0]['metric'] == 'jd_ownership_pct_of_dada'
    assert not prepare(data)


@pytest.mark.parametrize('name,start,end', [
    ('JD_FY25_only', '2025-01-01', '2025-12-31'),
    ('BABA', '2024-04-01', '2025-03-31'),
    ('BIDU', '2025-01-01', '2025-12-31'),
])
def test_single_period_keeps_available_evidence(name, start, end):
    data = sample(name)
    report = generate_report(data)
    assert start in report and end in report and 'prior fiscal year' in report
    assert 'YoY:' not in report and data['sources'][0]['url'] in report
    if name == 'JD_FY25_only':
        assert '63.2%' in report and 'S02' in report and 'S01' not in report
    else:
        assert 'one issuer filing' in report and 'Evidence disagreement risk' not in report


@pytest.mark.parametrize('field,value', [
    ('unit', 'USD'), ('scale', 'millions'), ('fiscal_year_start', '2025-04-01'),
    ('fiscal_year_end', 'bad date'), ('fiscal_year_start', None),
    ('xbrl_tag', 'OtherRevenue'), ('error', 'failed'), ('value', None),
])
def test_incompatible_or_failed_rows_never_produce_growth(field, value):
    data = sample()
    data['raw_data'][1][field] = value
    report = generate_report(data)
    assert 'YoY:' not in report and 'Year-over-year change unavailable' in report


@pytest.mark.parametrize('issue', ['issuer', 'zero', 'duplicate', 'mixed', 'gap'])
def test_unsafe_pair_is_not_reported(issue):
    data = sample()
    prior, current = data['raw_data'][:2]
    if issue == 'issuer':
        data['sources'][0]['cik'] = '9999999'
    elif issue == 'zero':
        prior['value'] = 0
    elif issue == 'duplicate':
        data['raw_data'].append(prior.copy())
    elif issue == 'mixed':
        data['sources'][0]['content_class'] = 'real'
    else:
        current.update(fiscal_year_start='2026-01-01', fiscal_year_end='2026-12-31')
    report = generate_report(data)
    assert 'YoY:' not in report and 'Year-over-year change unavailable' in report


@pytest.mark.parametrize('amount,rate', [(80, '-20.00%'), (100, '0.00%'), (0, '-100.00%')])
def test_non_calendar_year_uses_raw_values(amount, rate):
    data = sample()
    data['raw_data'][0].update(value=100, fiscal_year_start='2023-04-01', fiscal_year_end='2024-03-31')
    data['raw_data'][1].update(value=amount, fiscal_year_start='2024-04-01', fiscal_year_end='2025-03-31')
    assert f'YoY: {rate}' in generate_report(data)


@pytest.mark.parametrize('change', ['identity', 'unmatched', 'missing', 'nan'])
def test_invalid_issuer_or_evidence_never_produces_growth(change):
    data = sample()
    if change == 'identity':
        data['lookup']['cik'] = '0000320193'
    elif change == 'unmatched':
        data['sources'][1]['accession_number'] = 'other-filing'
    elif change == 'missing':
        data['sources'][1].pop('url')
    else:
        data['raw_data'][1]['value'] = float('nan')
    assert 'YoY:' not in generate_report(data)


def test_streamlit_combined_report_without_network(monkeypatch):
    data = sample()
    monkeypatch.setattr(orchestrator, 'run_research_with_meta', lambda company: (data, data['evidence']))
    app = AppTest.from_file(str(ROOT / 'app/streamlit_app.py'), default_timeout=12).run()
    app.text_input[0].set_value('JD')
    app.button[0].click().run()
    assert not app.exception and '+12.97%' in app.markdown[0].value
    assert app.get('progress')[0].proto.text == '0 of 1 comparisons flagged'
    assert not any(b.label == 'Generate AI Research Insights' for b in app.button)
