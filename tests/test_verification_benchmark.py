"""Check benchmark integrity independently of verifier predictions."""
import json

from collections import Counter
from pathlib import Path

import pytest

from benchmarks.evaluate import classify, score


def test_verification_benchmark_v1():
    path = Path(__file__).resolve().parents[1] / 'benchmarks' / 'verification_v1.json'
    cases = json.loads(path.read_text(encoding='utf-8'))
    assert [c['id'] for c in cases] == [f'W3-{i:02}' for i in range(1, 31)]
    assert Counter(c['expected'] for c in cases) == {
        'agreement': 10, 'contradiction': 7, 'not_comparable': 13,
    }
    assert Counter(c['category'] for c in cases) == {
        'exact': 5, 'conflict': 6, 'tolerance': 4, 'period': 3,
        'unit_or_metric': 3, 'origin': 3, 'incomplete': 3, 'transaction': 3,
    }
    assert len({json.dumps(c['input'], sort_keys=True) for c in cases}) == len(cases)
    for case in cases:
        data = case['input']
        assert case['reason'].strip() and len(data['raw_data']) == 2
        ids = [s['source_id'] for s in data['sources']]
        assert len(set(ids)) == len(ids)
        assert set(ids) == {r['source_id'] for r in data['raw_data']}
        for source in data['sources']:
            if case['id'] == 'W3-28':
                assert source['content_class'] == 'real'
                assert source['url'].startswith('https://www.sec.gov/Archives/')
            else:
                assert source['content_class'] == 'synthetic'


def test_scoring_distinguishes_false_flags_misses_and_abstentions():
    c, a, n = 'contradiction', 'agreement', 'not_comparable'
    result = score([(c, c), (a, c), (c, n), (c, a), (a, n), (n, n)])
    assert result['counts'] == {'tp': 1, 'fp': 1, 'fn': 2, 'tn': 2}
    assert result['precision'] == 0.5
    assert result['recall'] == pytest.approx(1 / 3)
    assert result['f1'] == pytest.approx(0.4)
    assert result['accuracy'] == pytest.approx(2 / 6)
    assert result['matrix'][a][n] == 1
    assert score([(a, a)])['precision'] is None


def test_classify_pair():
    for flags, facts, label in [(1, 0, 'contradiction'), (0, 1, 'agreement'), (0, 0, 'not_comparable')]:
        assert classify({'contradictions': [{}] * flags, 'verified_facts': [{}] * facts}) == label
    for flags, facts in [(1, 1), (2, 0), (0, 2)]:
        with pytest.raises(ValueError):
            classify({'contradictions': [{}] * flags, 'verified_facts': [{}] * facts})
