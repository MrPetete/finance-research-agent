"""Verification Agent — cross-checks facts, detects contradictions."""


def run_verification(data: dict) -> dict:
    """Cross-verify collected data and flag contradictions.

    Args:
        data: Output from run_research() with keys: company, sources, raw_data

    Returns:
        dict with keys: verified_facts (list), contradictions (list)

    Rule-based logic (P3):
    - Two figures are comparable when metric, period (fiscal_year_end or event_date), and unit match.
    - A contradiction is flagged when values differ by more than 10%.
    - Different periods or metrics are not comparable.
    - One source only has nothing to compare.
    """
    raw_data = data.get("raw_data") or []
    contradictions = []
    verified_facts = []

    # two sources sharing an ID would make citations point at the wrong filing
    ids = [s.get("source_id") for s in data.get("sources") or [] if isinstance(s, dict)]
    if len(ids) != len(set(ids)):
        raise ValueError(f"duplicate source_id in sources: {sorted(i for i in set(ids) if ids.count(i) > 1)}")
    synthetic_ids = {s.get("source_id") for s in data.get("sources") or []
                     if isinstance(s, dict) and s.get("content_class") == "synthetic"}

    # Group by (metric, period_type, period, unit)
    groups = {}
    for item in raw_data:
        if not isinstance(item, dict) or item.get("value") is None or item.get("error"):
            continue
        metric = item.get("metric")
        unit = item.get("unit")
        # a fiscal year and an event on the same date are different kinds of period
        if item.get("fiscal_year_end"):
            period_type, period = "fiscal_year", item["fiscal_year_end"]
        else:
            period_type, period = "event", item.get("event_date")
        if not all([metric, unit, period]):
            continue
        groups.setdefault((metric, period_type, period, unit), []).append(item)

    # Check each group
    for (metric, period_type, period, unit), items in groups.items():
        if len(items) < 2:
            continue
        
        # Hans edge case: require distinct filing sources (by origin_id or source_id)
        origin_ids = []
        for item in items:
            sid = item.get("source_id")
            source = next((s for s in data.get("sources") or [] if s.get("source_id") == sid), None)
            if source:
                origin_ids.append(source.get("origin_id") or sid)
            else:
                origin_ids.append(sid)
        if len(set(origin_ids)) < 2:
            continue
        
        values = [item["value"] for item in items]
        min_v, max_v = min(values), max(values)
        
        # Metric-specific tolerance (Hans 2026-12-16)
        if unit == "percent" and "ownership" in metric.lower():
            # Ownership percentages: 0.5 percentage-point absolute tolerance
            diff = abs(max_v - min_v)
            is_contradiction = diff > 0.5
            rule = "values differ by more than 0.5 percentage points"
        else:
            # Everything else: 10% relative tolerance
            if max_v == 0:
                continue
            diff_pct = abs(max_v - min_v) / max_v
            is_contradiction = diff_pct > 0.10
            rule = "values differ by more than 10%"
        
        if is_contradiction:
            contradictions.append({
                "metric": metric,
                "period": period,
                "period_type": period_type,
                "unit": unit,
                "values": values,
                "source_ids": [item.get("source_id") for item in items],
                "synthetic": any(item.get("source_id") in synthetic_ids for item in items),
                "rule": rule,
            })
        else:
            # Agreement: values within tolerance
            verified_facts.append({
                "metric": metric,
                "period": period,
                "period_type": period_type,
                "unit": unit,
                "values": values,
                "source_ids": [item.get("source_id") for item in items],
                "source_count": len(items),
                "agreement": True,
            })

    return {
        "verified_facts": verified_facts,
        "contradictions": contradictions,
    }
