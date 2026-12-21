"""Current-contract acceptance probes; ALL evidence here is SYNTHETIC.
No application implementation is replaced. These tests exercise the actual
combined collector and HTML cache under the approved transaction_id contract.
Run with ../run_review.py so network/dotenv are blocked before project imports.
"""
import copy
import json
import pytest
from src.tools import html_extractor as hx
from src.tools import ownership_collector as oc
from src.tools import ownership_cache as cache

TID = 'walmart_dada_2024_09'
JD = ("In September 2024, we acquired the Dada ordinary shares held by Walmart, "
      "and our ownership in Dada increased to 63.2% of Dada's issued and outstanding ordinary shares.")
DADA = ("Dada Nexus Limited is the Company. On September 16, 2024, JD.com "
        "beneficially owned approximately 63.2% of the Company's total ordinary shares "
        "immediately after buying Dada shares from Walmart.")


def collect(monkeypatch, filing=None, replacement=None):
    texts = {hx.FILINGS['S01']['url']: JD, hx.FILINGS['S02']['url']: DADA}
    if filing:
        texts[hx.FILINGS[filing]['url']] = replacement
    monkeypatch.setattr(hx, 'fetch_text', lambda url: texts[url])
    monkeypatch.setattr(oc.time, 'sleep', lambda *a: None)
    return oc.build_result(content_class='synthetic')


BAD = [
    ('wrong_holder_after_jd_name', 'S02',
     "Dada Nexus Limited is the Company. On September 16, 2024, JD.com announced that Walmart "
     "beneficially owned approximately 63.2% of the Company's total ordinary shares after a transaction."),
    ('wrong_company_alias_not_in_denylist', 'S02',
     "Baidu Inc. is the Company in this passage, not Dada. On September 16, 2024, JD.com "
     "beneficially owned approximately 63.2% of the Company's total ordinary shares after buying Baidu shares from Walmart."),
    ('unsupported_preferred_share_basis', 'S01', JD.replace('ordinary shares', 'preferred shares')),
    ('dada_missing_transaction', 'S02',
     "Dada Nexus Limited is the Company. On September 16, 2024, JD.com "
     "beneficially owned approximately 63.2% of the Company's total ordinary shares."),
    ('year_end_borrows_nearby_event', 'S02',
     "Dada Nexus Limited is the Company. As of December 31, 2024, JD.com "
     "beneficially owned approximately 63.4% of the Company's total ordinary shares. "
     "In September 2024, Walmart sold Dada shares."),
]


@pytest.mark.parametrize('case,filing,text', BAD, ids=[x[0] for x in BAD])
def test_unqualified_claim_does_not_get_transaction_identity(monkeypatch, case, filing, text):
    raw = collect(monkeypatch, filing, text)['raw_data'][0 if filing == 'S01' else 1]
    assert raw['value'] is None and raw['error'], raw
    assert not raw.get('transaction_id'), raw


@pytest.mark.parametrize('extra', [
    'In a separate market discussion, Meituan is a competitor.',
    'An unrelated section discusses voting rights for board elections.',
], ids=['unrelated_competitor', 'unrelated_voting_rights'])
def test_valid_claim_is_not_poisoned_by_unrelated_sentence(monkeypatch, extra):
    raw = collect(monkeypatch, 'S01', JD + ' ' + extra)['raw_data'][0]
    assert raw['value'] == 63.2 and raw['error'] is None, raw
    assert raw['event_date'] == '2024-09' and raw['transaction_id'] == TID


def test_approved_month_day_contract_positive_control(monkeypatch):
    result = collect(monkeypatch)
    assert [r['value'] for r in result['raw_data']] == [63.2, 63.2]
    assert [r['event_date'] for r in result['raw_data']] == ['2024-09', '2024-09-16']
    assert all(r['transaction_id'] == TID and r['error'] is None for r in result['raw_data'])
    assert all(s['content_class'] == 'synthetic' for s in result['sources'])


def test_unrelated_day_does_not_upgrade_month_precision(monkeypatch):
    text = JD + ' On September 16, 2024, we released an unrelated logistics survey.'
    raw = collect(monkeypatch, 'S01', text)['raw_data'][0]
    assert raw['value'] == 63.2 and raw['error'] is None, raw
    assert raw['event_date'] == '2024-09', raw


@pytest.fixture
def snapshot(monkeypatch, tmp_path):
    result = collect(monkeypatch)
    monkeypatch.setenv('OWNERSHIP_CACHE_DIR', str(tmp_path))
    monkeypatch.setattr(oc, 'build_result', lambda *a, **kw: copy.deepcopy(result))
    got, meta = cache.build_result_cached(content_class='synthetic', mode='refresh')
    path = cache.Path(meta['cache_path'])
    assert path.exists(), 'Positive fixture must really create a cache entry before testing mutations'
    assert got == result
    return result, path, meta


def test_cache_rejects_non_filing_source_id(snapshot):
    _, path, _ = snapshot
    env = json.loads(path.read_text())
    env['result']['sources'][0]['source_id'] = 'S01'
    env['result']['raw_data'][0]['source_id'] = 'S01'
    path.write_text(json.dumps(env))
    with pytest.raises(cache.CacheMiss):
        cache.build_result_cached(content_class='synthetic', mode='offline')


@pytest.mark.parametrize('mutation', ['absent', 'wrong'])
def test_cache_requires_expected_transaction_id(snapshot, mutation):
    _, path, _ = snapshot
    env = json.loads(path.read_text())
    raw = env['result']['raw_data'][0]
    if mutation == 'absent':
        raw.pop('transaction_id')
    else:
        raw['transaction_id'] = 'unrelated_transaction'
    path.write_text(json.dumps(env))
    with pytest.raises(cache.CacheMiss):
        cache.build_result_cached(content_class='synthetic', mode='offline')


def test_month_day_snapshot_replays_unchanged(snapshot, monkeypatch):
    original, _, initial_meta = snapshot
    def forbidden(*a, **kw):
        pytest.fail('Cache hit/offline must not collect')
    monkeypatch.setattr(oc, 'build_result', forbidden)
    for mode in ['auto', 'offline']:
        replay, meta = cache.build_result_cached(content_class='synthetic', mode=mode)
        assert replay == original
        assert meta['origin'] == 'cache'
        assert meta['retrieved_at_utc'] == initial_meta['retrieved_at_utc']
        assert meta['filings'] == initial_meta['filings']
