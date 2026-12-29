"""Opt-in offline adapter for reviewers. Does not register aliases with the app."""
from dataclasses import dataclass
import re

from src.tools.company_directory import CompanyDirectory, Match, baba_registrant


@dataclass(frozen=True)
class Lookup:
    identity: Match
    status: str
    ticker: str | None = None


# This eligibility list controls analysis only. The directory can identify any listing.
_WINDOWS = {
    "JD": ("0001549802", "jdcominc"),
    "BABA": ("0001577552", None),
    "BIDU": ("0001329099", "baiduinc"),
}


def _legal_name(text):
    # Ignore presentation punctuation only. Other words must still agree.
    return re.sub(r"[\s.,]", "", text.casefold())


def identify(directory: CompanyDirectory, company, ticker=None):
    """Fail closed on ambiguous identity, conflicting hints and ticker reassignments."""
    found = directory.resolve(company)
    if not found.cik:
        return Lookup(found, found.status)
    if ticker is not None:
        hint = directory.resolve_ticker(ticker)
        candidates = {r.ticker for r in found.listings}
        if hint.cik != found.cik or candidates.isdisjoint(r.ticker for r in hint.listings):
            return Lookup(found, "identity_conflict")
        found = hint
    symbols = {r.ticker for r in found.listings}
    known = symbols.intersection(_WINDOWS)
    if not known:
        return Lookup(found, "directory_only")
    if len(symbols) != 1:
        return Lookup(found, "specify_ticker")
    symbol, = known
    exact = directory.resolve_ticker(symbol)
    expected_cik, title = _WINDOWS[symbol]
    def matches(name):
        if symbol == "BABA":
            return baba_registrant(name)
        return _legal_name(name) == title

    if (exact.cik != expected_cik or found.cik != expected_cik
            or any(not matches(row.name) for row in exact.listings)):
        return Lookup(found, "identity_conflict")
    return Lookup(found, "jd_offline" if symbol == "JD" else "candidate_only", symbol)


def replay(directory: CompanyDirectory, company, ticker=None, *,
           allow_candidates=False, content_class="real"):
    """Returns (decision, existing (result, meta) pair or None). No live fallback.

    Call only within the app's configured offline environment. Lookup alone never
    imports agents. Allowing the candidate route does not establish live coverage.
    """
    plan = identify(directory, company, ticker)
    if content_class not in ("real", "synthetic"):
        raise ValueError("Invalid content class")
    if plan.status == "jd_offline":
        if content_class != "real":
            raise ValueError("JD uses the original app boundary")
        from src.agents.research_agent import run_research_with_meta
        return plan, run_research_with_meta("JD", mode="offline")
    if plan.status == "candidate_only" and allow_candidates is True:
        from src.tools.filing_revenue import ALIASES, revenue_only
        profile = ALIASES.get(plan.ticker.casefold())
        if not profile or str(profile.cik).zfill(10) != plan.identity.cik:
            return Lookup(plan.identity, "identity_conflict"), None
        return plan, revenue_only(plan.ticker, mode="offline", content_class=content_class)
    return plan, None
