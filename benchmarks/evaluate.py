"""Run from the repo root with py -m benchmarks.evaluate."""
import json
import platform
from pathlib import Path
from statistics import median
from timeit import repeat

from src.agents.verification_agent import run_verification

LABELS = ('contradiction', 'agreement', 'not_comparable')
DATA = Path(__file__).with_name('verification_v1.json')


def classify(result):
    flags, facts = result['contradictions'], result['verified_facts']
    if not isinstance(flags, list) or not isinstance(facts, list) or len(flags) + len(facts) > 1:
        raise ValueError('Expected at most one decision per pair')
    if flags:
        return 'contradiction'
    return 'agreement' if facts else 'not_comparable'


def score(pairs):
    matrix = {label: dict.fromkeys(LABELS, 0) for label in LABELS}
    for expected, predicted in pairs:
        matrix[expected][predicted] += 1
    total = sum(sum(row.values()) for row in matrix.values())
    if not total:
        raise ValueError('No cases to score')
    positive = matrix['contradiction']
    tp = positive['contradiction']
    fn = sum(positive.values()) - tp
    fp = sum(row['contradiction'] for row in matrix.values()) - tp
    return {
        'matrix': matrix,
        'counts': {'tp': tp, 'fp': fp, 'fn': fn, 'tn': total - tp - fp - fn},
        'precision': tp / (tp + fp) if tp + fp else None,
        'recall': tp / (tp + fn) if tp + fn else None,
        'f1': 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None,
        'accuracy': sum(matrix[label][label] for label in LABELS) / total,
    }


def main():
    cases = json.loads(DATA.read_text(encoding='utf-8'))
    if [case['id'] for case in cases] != [f'W3-{i:02}' for i in range(1, 31)]:
        raise ValueError('Incomplete or reordered v1 dataset')
    rows = []
    for case in cases:
        predicted = classify(run_verification(case['input']))
        rows.append({'id': case['id'], 'category': case['category'],
                     'expected': case['expected'], 'predicted': predicted})
    metrics = score((row['expected'], row['predicted']) for row in rows)

    def verify_batch():
        for case in cases:
            run_verification(case['input'])

    repeats, batches = 7, 100
    seconds = median(repeat(verify_batch, repeat=repeats, number=batches)) / batches
    result = {'dataset': DATA.name, 'python': platform.python_version(), **metrics,
              'verifier_only': {'repeats': repeats, 'batches_per_repeat': batches,
                                'median_batch_ms': seconds * 1000,
                                'us_per_pair': seconds * 1e6 / len(rows)}, 'cases': rows}
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
