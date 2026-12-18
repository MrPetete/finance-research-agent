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

    # Group by (metric, period_type, period, unit) OR (metric, transaction_id, unit)
    groups = {}
    for item in raw_data:
        if not isinstance(item, dict) or item.get("value") is None or item.get("error"):
            continue
        metric = item.get("metric")
        unit = item.get("unit")
        transaction_id = item.get("transaction_id")
        
        if transaction_id:
            # Hans Dec 16: transaction_id groups claims about the same event regardless of date precision
            key = (metric, transaction_id, unit, "transaction")
        else:
            # Original: group by period
            if item.get("fiscal_year_end"):
                period_type, period = "fiscal_year", item["fiscal_year_end"]
            else:
                period_type, period = "event", item.get("event_date")
            if not all([metric, unit, period]):
                continue
            key = (metric, period_type, period, unit, "period")
        groups.setdefault(key, []).append(item)

    # Check each group
    for key, items in groups.items():
        if len(items) < 2:
            continue
        
        # Unpack key based on grouping type
        if key[-1] == "transaction":
            metric, transaction_id, unit, _ = key
            period_type = period = None
        else:
            metric, period_type, period, unit, _ = key
            transaction_id = None
        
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
            c = {
                "metric": metric,
                "unit": unit,
                "values": values,
                "source_ids": [item.get("source_id") for item in items],
                "synthetic": any(item.get("source_id") in synthetic_ids for item in items),
                "rule": rule,
            }
            if transaction_id:
                c["transaction_id"] = transaction_id
                c["event_dates"] = [item.get("event_date") for item in items]
            else:
                c["period"] = period
                c["period_type"] = period_type
            contradictions.append(c)
        else:
            # Agreement: values within tolerance
            vf = {
                "metric": metric,
                "unit": unit,
                "values": values,
                "source_ids": [item.get("source_id") for item in items],
                "source_count": len(items),
                "agreement": True,
            }
            if transaction_id:
                vf["transaction_id"] = transaction_id
                vf["event_dates"] = [item.get("event_date") for item in items]
            else:
                vf["period"] = period
                vf["period_type"] = period_type
            verified_facts.append(vf)

    return {
        "verified_facts": verified_facts,
        "contradictions": contradictions,
    }
