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
            unit = c.get("unit", "")
            values = c.get("values", [])
            source_ids = c.get("source_ids", [])
            rule = c.get("rule", "")
            
            # Hans Dec 16: transaction-based contradictions show dates, not "(unknown)"
            if c.get("transaction_id"):
                event_dates = c.get("event_dates", [])
                date_str = f"({', '.join(date or 'date unavailable' for date in event_dates)})"
            else:
                period = c.get("period", "unknown")
                date_str = f"({period})"
            
            report.append(
                f"- **{metric}** {date_str}: {unit} {', '.join(str(v) for v in values)} "
                f"from sources {', '.join(source_ids)}  \n"
                f"  Rule: {rule}" + ("  \n  *Synthetic test data, not a real finding.*" if c.get("synthetic") else "")
            )
    
    # Hans issue 3: show verified facts (agreements)
    verified_facts = data.get("verified_facts") or []
    if verified_facts:
        report.append("## Verified facts")
        sources = {s["source_id"]: s for s in data.get("sources", []) if isinstance(s, dict)}
        for vf in verified_facts:
            metric = vf.get("metric", "unknown")
            unit = vf.get("unit", "")
            values = vf.get("values", [])
            source_ids = vf.get("source_ids", [])
            if len(set(values)) == 1:
                label = "exact match"
            else:
                label = "agreement within tolerance"
            
            # Hans Dec 16: transaction-based groups show each date with its source
            if vf.get("transaction_id"):
                event_dates = vf.get("event_dates", [])
                report.append(f"- **{metric}**: {unit} {', '.join(str(v) for v in values)} — {label}")
                for sid, edate in zip(source_ids, event_dates):
                    s = sources.get(sid)
                    if s:
                        c = " · ".join(v for k in ("publisher", "document_type") if (v := s.get(k)))
                        # Hans: add "(announcement)" to 6-K dates
                        edate = edate or "date unavailable"
                        if s.get("document_type") == "6-K" and edate != "date unavailable":
                            edate += " (announcement)"
                        # Hans issue 2: retain filing links
                        report.append(f"  - [{c}]({s['url']}) — {edate}")
            else:
                # Period-based: show period once, then citations
                period = vf.get("period", "unknown")
                citations = []
                for sid in source_ids:
                    s = sources.get(sid)
                    if s:
                        c = " · ".join(v for k in ("source_id", "publisher", "document_type") if (v := s.get(k)))
                        if s.get("filing_date"):
                            c += f" · filed {s['filing_date']}"
                        citations.append(f"[{c}]({s['url']})")
                report.append(
                    f"- **{metric}** ({period}): {unit} {', '.join(str(v) for v in values)} — {label}  \n"
                    + "".join(f"  {cit}  \n" for cit in citations)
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
    return "\n\n".join(report) + "\n"
