"""Time JD research to Markdown. Uses real SEC requests and isolated caches."""
import json
import os
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter, sleep

from dotenv import load_dotenv

from src.agents.report_agent import generate_report
from src.orchestrator import analyze_company


def measure(mode):
    os.environ['EDGAR_CACHE_MODE'] = mode
    start = perf_counter()
    state = analyze_company('JD')
    report = generate_report(state)
    elapsed = perf_counter() - start
    meta = state['evidence']
    origin = 'live' if mode == 'refresh' else 'cache'
    if meta['origin'] != origin or meta['coverage'] != {'revenue_available': True, 'ownership_usable': 2}:
        raise RuntimeError(f"{mode}: incomplete or incorrect provenance: {meta['coverage']}")
    if (len(state['verified_facts']) != 1 or state['verified_facts'][0]['values'] != [63.2, 63.2]
            or state['contradictions'] or state['risk_level'] != 'low'
            or '1,158,819,000,000' not in report or '63.2' not in report
            or len(state['sources']) != 3 or any(s['url'] not in report for s in state['sources'])):
        raise RuntimeError(f'{mode}: unexpected JD result')
    stamps = {k: v['retrieved_at_utc'] for k, v in meta['by_source'].items()}
    return elapsed, (state['raw_data'], state['sources'], stamps)


def main():
    load_dotenv()
    timings = {'refresh': [], 'offline': []}
    with TemporaryDirectory() as tmp:
        os.environ['EDGAR_CACHE_DIR'] = str(Path(tmp) / 'edgar')
        os.environ['OWNERSHIP_CACHE_DIR'] = str(Path(tmp) / 'ownership')
        for i in range(3):
            if i:
                sleep(1)
            live, snapshot = measure('refresh')
            timings['refresh'].append(live)
            for _ in range(5):
                cached, replay = measure('offline')
                if snapshot != replay:
                    raise RuntimeError('Replay changed evidence or timestamps')
                timings['offline'].append(cached)
    print(json.dumps({mode: {'seconds': samples, 'median_s': median(samples),
                             'mean_s': sum(samples) / len(samples)}
                      for mode, samples in timings.items()}, indent=2))


if __name__ == '__main__':
    main()
