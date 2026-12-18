"""Report Agent — synthesizes all findings into a cited markdown report."""


def generate_report(data: dict) -> str:
    """Generate a markdown report with usable filing evidence and citations.
    
    P5: Shows contradictions with both values and their sources.
    """
    company = data.get("company", "Unknown")
    risk_level = data.get("risk_level", "unknown")
    report = [f"# {company} — Research Report", "## Filing evidence"]
    sources = {
        source["source_id"]: source
        for source in data.get("sources", [])
        if isinstance(source, dict) and source.get("source_id")
    }
    for point in data.get("raw_data") or []:
        if not isinstance(point, dict):
            continue
        source = sources.get(point.get("source_id"))
        period = point.get("fiscal_year_end") or point.get("event_date")
        if (
            point.get("value") is None
            or point.get("error")
            or not point.get("unit")
            or not period
            or not source
            or not source.get("url")
        ):
            continue
        metric = point.get("metric", "Reported figure")
        period_label = "fiscal year ended" if point.get("fiscal_year_end") else "event date"
        sample_label = " (synthetic)" if source.get("content_class") == "synthetic" else ""
        citation = " · ".join(
            value
            for key in ("source_id", "publisher", "document_type")
            if (value := source.get(key))
        )
        if source.get("filing_date"):
            citation += f" · filed {source['filing_date']}"
        report.append(
            f"- **{metric}: {point['unit']} {point['value']:,}** "
            f"({period_label} {period}){sample_label}  \n"
            f"  [{citation}]({source['url']})"
        )
    
    # P5: Contradictions section
    contradictions = data.get("contradictions") or []
    if contradictions:
        report.append("## Contradictions")
        for c in contradictions:
            metric = c.get("metric", "unknown")
            period = c.get("period", "unknown")
            unit = c.get("unit", "")
            values = c.get("values", [])
            source_ids = c.get("source_ids", [])
            rule = c.get("rule", "")
            report.append(
                f"- **{metric}** ({period}): {unit} {', '.join(str(v) for v in values)} "
                f"from sources {', '.join(source_ids)}  \n"
                f"  Rule: {rule}" + ("  \n  *Synthetic test data, not a real finding.*" if c.get("synthetic") else "")
            )
    
    if len(report) == 2:
        report.append("No evidence found for this lookup.")
    else:
        evidence = data.get("evidence")
        if evidence:
            label = "cached" if evidence.get("origin") == "cache" else "live"
            report.append(
                f"**Evidence:** {label} (SEC EDGAR), retrieved "
                f"{evidence.get('retrieved_at_utc', 'unknown')}"
            )
        report.append(f"**Prototype risk level:** {risk_level}")
    report.append("*Full report coming in Week 2.*")
    return "\n\n".join(report) + "\n"
