import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

import pytest
from streamlit.testing.v1 import AppTest

from src import orchestrator
from src.agents import insights

ROOT = Path(__file__).resolve().parents[1]
BUTTON = 'Generate AI Research Insights'


@pytest.fixture
def data():
    cases = json.loads((ROOT / 'fixtures/FRA_H1_Report_Fixtures.json').read_text(encoding='utf-8'))['cases']
    # In-memory contract test only: no network or real credentials.
    state = next(c['report_input'] for c in cases if c['name'] == 'mixed_origins')
    for s in state['sources']:
        s['content_class'] = 'real'
    return state


def selection(items):
    return [{'check': item['options'][0], 'sources': item['sources']} for item in items]


def test_only_usable_fields_cross_boundary(data):
    data['raw_data'][0]['excerpt'] = 'DO NOT SEND'
    before = deepcopy(data)
    items = insights.prepare(data)
    assert len(items) == 2
    assert 'DO NOT SEND' not in json.dumps(items)
    assert 'http' not in json.dumps(items)
    text = insights.render(items, selection(items)[::-1])
    assert '61.0%' in text and 'S01' in text and 'agreement' in text.lower()
    assert data == before
    data['raw_data'][1]['error'] = 'failed'
    assert 'agreement' not in json.dumps(insights.prepare(data)).lower()
    assert not insights.prepare({'sources': [], 'raw_data': []})
    data['sources'][0]['content_class'] = 'synthetic'
    assert 'S01' not in json.dumps(insights.prepare(data))


@pytest.mark.parametrize('bad', ['foreign', 'swapped', 'advice', 'extra', 'duplicate', 'empty'])
def test_reject_untrusted_model_output(data, bad):
    items = insights.prepare(data)
    picks = selection(items)
    if bad == 'foreign':
        picks[0]['sources'] = ['invented']
    elif bad == 'swapped':
        picks[0]['sources'] = picks[1]['sources']
    elif bad == 'advice':
        picks[0]['check'] = 'Buy JD at $999'
    elif bad == 'extra':
        picks[0]['claim'] = 'unsupported'
    elif bad == 'duplicate':
        picks[0] = picks[1]
    else:
        picks = []
    with pytest.raises(ValueError):
        insights.render(items, picks)


@pytest.mark.parametrize('fail', [True, False])
def test_opt_in_session_and_failure(data, monkeypatch, fail):
    lookup = Mock(return_value=data)
    request = Mock(side_effect=TimeoutError('private') if fail else selection)
    monkeypatch.setattr(orchestrator, 'analyze_company', lookup)
    monkeypatch.setattr(insights, 'request_plan', request)
    monkeypatch.setattr(insights, 'configured', lambda: True)
    app = AppTest.from_file(str(ROOT / 'app/streamlit_app.py'), default_timeout=12).run()
    app.text_input[0].set_value('JD')
    app.button[0].click().run()
    original = app.markdown[0].value
    request.assert_not_called()
    next(b for b in app.button if b.label == BUTTON).click().run()
    assert not app.exception and app.markdown[0].value == original
    if fail:
        assert app.warning and 'private' not in app.warning[0].value
    else:
        assert 'Prioritized checks' in app.markdown[-1].value
    app.run()
    lookup.assert_called_once()
    request.assert_called_once()
    next(b for b in app.button if b.label == "Test how conflicts are flagged").click().run()
    assert not any(b.label == BUTTON for b in app.button)
    assert 'Prioritized checks' not in str(app.markdown)


def test_missing_key_keeps_report_without_online_button(data, monkeypatch):
    monkeypatch.setattr(insights.settings, 'llm_api_key', '')
    monkeypatch.setattr(orchestrator, 'analyze_company', lambda company: data)
    app = AppTest.from_file(str(ROOT / 'app/streamlit_app.py'), default_timeout=12).run()
    app.text_input[0].set_value('JD')
    app.button[0].click().run()
    assert 'Filing evidence' in app.markdown[0].value and not app.exception
    assert not any(b.label == BUTTON for b in app.button)
    assert 'not configured' in app.info[0].value


def test_sdk_request_contract_offline(data, monkeypatch):
    import httpx

    items = insights.prepare(data)
    monkeypatch.setattr(insights.settings, 'llm_api_key', 'test-only')
    monkeypatch.setattr(insights.settings, 'llm_base_url', 'https://example.invalid')
    monkeypatch.setattr(insights.settings, 'model_smart', 'anthropic/test-model')

    def transport(self, request, **kwargs):
        body = json.loads(request.content)
        assert request.url.path == '/v1/messages'
        assert body['model'] == 'test-model' and 'temperature' not in body
        assert json.loads(body['messages'][0]['content'])['items'] == items
        return httpx.Response(200, request=request, json={
            'id': 'test', 'type': 'message', 'role': 'assistant', 'model': 'test-model',
            'content': [
                {'type': 'thinking', 'thinking': '', 'signature': 'test'},
                {'type': 'text', 'text': '```json\n' + json.dumps(selection(items)) + '\n```'},
            ],
            'stop_reason': 'end_turn', 'usage': {'input_tokens': 0, 'output_tokens': 0},
        })

    monkeypatch.setattr(httpx.Client, 'send', transport)
    assert insights.request_plan(items) == selection(items)
