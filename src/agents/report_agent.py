"""Report Agent — synthesizes all findings into a cited markdown report."""

from datetime import date, timedelta
from decimal import Decimal
from math import isfinite


RISK_LABEL = "Evidence disagreement risk"


def metric_label(metric):
    return {
        "jd_ownership_pct_of_dada": "JD's ownership of Dada",
        "subsidiary_ownership": "Subsidiary ownership",
    }.get(metric, metric)


def format_values(unit, values):
    if unit == "percent":
        return ", ".join(f"{value:,}%" for value in values)
    return f"{unit} {', '.join(f'{value:,}' for value in values)}".strip()


def _supports_ownership(data):
    # The original JD pipeline predates the separate lookup response.
    return (data.get("lookup") or {}).get("ownership_comparison_supported", data.get("company") == "JD.com, Inc.")


def follow_up_section(data, *, single_revenue_origin=False):
    """Return research checks based on findings, not the aggregate risk label."""
    evidence = data.get("evidence") or {}
    coverage = evidence.get("coverage") or {}
    actions = []
    conflicts = {c.get("metric") or "unknown" for c in data.get("contradictions") or []}
    if any("ownership" in metric.lower() for metric in conflicts):
        actions.append("**Ownership conflict:** Check the effective date and the share count used by each source before relying on either percentage.")
    if any("ownership" not in metric.lower() for metric in conflicts):
        actions.append("**Conflicting figures:** Reconcile the reporting period, units and accounting definitions in the flagged sources.")

    ownership = coverage.get("ownership_usable")
    revenue = coverage.get("revenue_available")
    if ownership == 0 and revenue is False:
        actions.append("Check the filing cache and retry online with a valid SEC contact before drawing conclusions.")
    else:
        if ownership == 0 and _supports_ownership(data):
            actions.append("Find ownership disclosures from both parties for the same transaction.")
        elif ownership == 1:
            actions.append("Find a second filing from a different origin covering the same transaction and effective date.")
        elif ownership == 2:
            for fact in data.get("verified_facts") or []:
                if (fact.get("agreement") and fact.get("values") and fact.get("metric") == "jd_ownership_pct_of_dada"
                        and fact["metric"] not in conflicts):
                    if len(set(fact["values"])) == 1:
                        actions.append("Cite both ownership filings for this transaction. Distinguish the announcement date from the transaction month.")
                    else:
                        actions.append("Keep both ownership percentages. Check rounding and share counts before quoting a single figure.")
                    break
        if revenue is False:
            actions.append("Retrieve the annual revenue figure from the issuer's financial statements and confirm the fiscal year and currency.")
        elif revenue and single_revenue_origin and "Revenue" not in conflicts:
            actions.append("Compare the reported figure with an independent revenue source for the same fiscal year and currency.")

    if any(meta.get("origin") == "cache" for meta in (evidence.get("by_source") or {}).values()):
        actions.append("For time-sensitive use, check for newer filings or amendments since the cached retrieval dates above.")
    if not actions:
        return ""
    return "## Recommended follow-up actions\n\n" + "\n".join(f"- {action}" for action in actions)


def _revenue_change(rows, sources, lookup_cik):
    """Compare the two cited annual observations, never two filing dates."""
    missing = "Year-over-year change unavailable: "
    if len(rows) == 1:
        return missing + "only one usable period. A comparable prior fiscal year is required."
    if len(rows) != 2:
        return missing + "expected one observation for each of two consecutive years."
    try:
        prior, current = sorted(rows, key=lambda r: date.fromisoformat(r["fiscal_year_end"]))
        start = date.fromisoformat(prior["fiscal_year_start"])
        end = date.fromisoformat(prior["fiscal_year_end"])
        next_start = date.fromisoformat(current["fiscal_year_start"])
        next_end = date.fromisoformat(current["fiscal_year_end"])
        if (start.replace(year=start.year + 1) != end + timedelta(days=1)
                or next_start != end + timedelta(days=1)
                or next_start.replace(year=next_start.year + 1) != next_end + timedelta(days=1)):
            return missing + "the periods are not consecutive full fiscal years."
    except (KeyError, TypeError, ValueError, OverflowError):
        return missing + "check the fiscal start and end dates."

    a, b = (sources[r["source_id"]] for r in (prior, current))
    cik = str(a.get("cik", ""))
    if not cik.isdigit() or any(str(other).zfill(10) != cik.zfill(10) for other in (b.get("cik"), lookup_cik or cik)):
        return missing + "the filing identifiers do not confirm a single issuer."
    if (a["source_id"] == b["source_id"]
            or a.get("content_class") != b.get("content_class")
            or any(prior.get(k) != current.get(k) for k in ("unit", "scale", "xbrl_tag"))
            or any(s.get("currency", r["unit"]) != r["unit"] or s.get("accession_number") != r.get("accession_number")
                   for r, s in ((prior, a), (current, b)))):
        return missing + "check the issuer, citations, revenue definition, currency and scale."
    base, latest = (Decimal(str(r["value"])) for r in (prior, current))
    if base <= 0:
        return missing + "the prior revenue must be positive."
    delta = latest - base
    rate = f"{delta / base:+.2%}" if delta else "0.00%"
    direction = "increased" if delta > 0 else "decreased" if delta < 0 else "was unchanged"
    change = f" by {current['unit']} {abs(delta):,}" if delta else ""
    label = " (synthetic)" if a.get("content_class") == "synthetic" else ""
    text = (f"**Revenue YoY: {rate}**{label}. Revenue {direction}{change} from "
            f"FY{end.year} [{a['source_id']}]({a['url']}) to FY{next_end.year} [{b['source_id']}]({b['url']}).")
    if a.get("origin_id") and a["origin_id"] == b.get("origin_id"):
        text += " Both years come from the same filing, not independent confirmations."
    return text + "\n\nReview segment results and operating income before drawing conclusions about profitability."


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
    revenue_origins = set()
    revenues = []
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
        if metric == "Revenue":
            if type(point["value"]) not in (int, float) or not isfinite(point["value"]):
                continue
            revenues.append(point)
            revenue_origins.add(source.get("origin_id") or source["source_id"])
        period_label = "fiscal year ended" if point.get("fiscal_year_end") else "event date"
        if metric == "Revenue" and point.get("fiscal_year_start"):
            period_label = f"fiscal year {point['fiscal_year_start']} to"
        if source.get("document_type") == "6-K" and metric == "jd_ownership_pct_of_dada":
            period_label = "announcement date"
        sample_label = " (synthetic)" if source.get("content_class") == "synthetic" else ""
        citation = " · ".join(
            value
            for key in ("source_id", "publisher", "document_type")
            if (value := source.get(key))
        )
        if source.get("filing_date"):
            citation += f" · filed {source['filing_date']}"
        report.append(
            f"- **{metric_label(metric)}: {format_values(point['unit'], [point['value']])}** "
            f"({period_label} {period}){sample_label}  \n"
            f"  [{citation}]({source['url']})"
        )
    
    if revenues:
        lookup_cik = (data.get("lookup") or {}).get("cik")
        report.extend(["## Revenue trend", _revenue_change(revenues, sources, lookup_cik)])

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
                date_str = f"({', '.join('date unavailable' if date is None else str(date) for date in event_dates)})"
            else:
                period = c.get("period", "unknown")
                date_str = f"({period})"
            
            report.append(
                f"- **{metric_label(metric)}** {date_str}: {format_values(unit, values)} "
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
                figures = format_values(unit, values[:1] if len(set(values)) == 1 else values)
                report.append(f"- **{metric_label(metric)}**: {figures} — {label}")
                for sid, edate in zip(source_ids, event_dates):
                    s = sources.get(sid)
                    if s:
                        c = " · ".join(v for k in ("publisher", "document_type") if (v := s.get(k)))
                        # Hans: add "(announcement)" to 6-K dates
                        if not edate:
                            edate = "date unavailable"
                        elif s.get("document_type") == "6-K":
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
                    f"- **{metric_label(metric)}** ({period}): {format_values(unit, values)} — {label}  \n"
                    + "".join(f"  {cit}  \n" for cit in citations)
                )
    
    if len(report) == 2:
        report.append("No evidence found for this lookup.")
        # Hans H1: show warning even when no filing evidence
        evidence = data.get("evidence")
        if evidence and evidence.get("by_source") is not None:
            coverage = evidence.get("coverage", {})
            if coverage.get("ownership_usable", 0) == 0 and not coverage.get("revenue_available", True):
                report.append("⚠️ Evidence unavailable.")
    else:
        # Hans H1: provenance and coverage
        evidence = data.get("evidence")
        if evidence:
            by_source = evidence.get("by_source")
            coverage = evidence.get("coverage", {})
            
            # Provenance display
            if by_source:
                # H1: per-source or shared
                origins = {m["origin"] for m in by_source.values()}
                times = {m["retrieved_at_utc"] for m in by_source.values()}
                if len(origins) == 1 and len(times) == 1 and evidence.get("retrieved_at_utc"):
                    # Shared provenance
                    label = "cached" if list(origins)[0] == "cache" else "live"
                    report.append(
                        f"**Evidence:** {label} (SEC EDGAR), retrieved "
                        f"{evidence['retrieved_at_utc']}"
                    )
                else:
                    # Per-source provenance
                    report.append("**Evidence:**")
                    sources_dict = {s["source_id"]: s for s in data.get("sources", []) if isinstance(s, dict)}
                    raw_data = data.get("raw_data", [])
                    
                    years = {r["source_id"]: r["fiscal_year_end"][:4] for r in revenues
                             if isinstance(r.get("fiscal_year_end"), str) and r["fiscal_year_end"][:4].isdigit()}
                    # Detect publisher duplicates to add metric labels
                    publishers = [sources_dict.get(sid, {}).get("publisher") for sid in by_source.keys()]
                    has_duplicates = len(publishers) != len(set(publishers))
                    
                    for sid, meta in by_source.items():
                        s = sources_dict.get(sid)
                        label = "cached" if meta["origin"] == "cache" else "live"
                        name = s.get("publisher", sid) if s else sid
                        
                        # Add metric label when publisher repeats
                        if len(years) > 1 and sid in years:
                            name = f"{name} (Revenue FY{years[sid]})"
                        elif has_duplicates and s:
                            # Find metric for this source_id
                            metrics = [r.get("metric") for r in raw_data if r.get("source_id") == sid and r.get("metric")]
                            if metrics:
                                metric = metrics[0]
                                # Friendly label for ownership
                                short_label = "Ownership" if "ownership" in metric.lower() else metric
                                name = f"{name} ({short_label})"
                        
                        report.append(f"- {name}: {label}, retrieved {meta['retrieved_at_utc']}")
            else:
                # Legacy flat meta
                label = "cached" if evidence.get("origin") == "cache" else "live"
                report.append(
                    f"**Evidence:** {label} (SEC EDGAR), retrieved "
                    f"{evidence.get('retrieved_at_utc', 'unknown')}"
                )
            
            # Coverage warnings
            ownership_usable = coverage.get("ownership_usable", 0)
            revenue_available = coverage.get("revenue_available", True)
            
            if ownership_usable == 1:
                report.append("⚠️ Only one source available, verification incomplete.")
            elif ownership_usable == 0 and revenue_available:
                if _supports_ownership(data):
                    report.append("⚠️ Ownership evidence unavailable.")
                if len(revenue_origins) == 1 and not (verified_facts or contradictions):
                    report.append("Revenue comes from one issuer filing. No independent verification is available.")
            elif not revenue_available and ownership_usable > 0:
                report.append("⚠️ Revenue unavailable.")

        if evidence is not None and (verified_facts or contradictions):
            report.append(f"**{RISK_LABEL}:** {risk_level.title()}")
    if section := follow_up_section(data, single_revenue_origin=len(revenue_origins) == 1):
        report.append(section)
    return "\n\n".join(report) + "\n"