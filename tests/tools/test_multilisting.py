"""An issuer can have multiple listings. Require a compatible explicit selection."""
import pytest

from src.tools.annual_preview import preview
from tests.tools.test_company_directory import load, row
from tests.tools.test_annual_preview import case  # noqa: F401

NAME = "Alibaba Group Holding Ltd"


@pytest.fixture
def multi(case, tmp_path):
    _, summary, files = case
    symbols = ["BBAAY", "BABAF", "BABA"]
    d = load(tmp_path, {str(i): row(s, 1577552, NAME) for i, s in enumerate(symbols)})
    summary["validation"]["directory"]["sha256"] = d.sha256

    def get(q, t=None, evidence=True):
        return preview(d, q, t, content_class="synthetic", summary=summary if evidence else None)
    return get, files


@pytest.mark.parametrize("q", [NAME, "CIK:1577552"])
def test_ask_for_ticker(multi, q):
    view = multi[0](q)
    assert view["lookup"]["status"] == "specify_ticker"
    assert view["lookup"]["ticker"] is None and not view["lookup"]["analysis_supported"]
    assert "analysis_status" not in view["lookup"]
    assert view["meta"] is None and not view["result"]["raw_data"]


def test_baba_explicit_hint(multi):
    get, _ = multi
    v = get(NAME, "baba")
    assert v == get("BABA") == get("Alibaba") == get("Alibaba Group Holding Limited")
    assert v["lookup"]["analysis_status"] == "available" and v["lookup"]["analysis_supported"]
    assert list(v["meta"]["by_source"]) == ["S03"]


@pytest.mark.parametrize("q", ["BBAAY", "BABAF"])
def test_no_sibling_upgrade(multi, q):
    get, _ = multi
    v = get(q)
    assert v == get(NAME, q)
    assert v["lookup"]["analysis_status"] == "unsupported"
    assert v["lookup"]["ticker"] == q and not v["lookup"]["analysis_supported"]
    assert v["meta"] is None and not v["result"]["sources"]


@pytest.mark.parametrize("q,t", [("BABAF", "BABA"), ("BABA", "BBAAY"), (NAME, "AAPL")])
def test_reject_conflicting_symbol(multi, q, t):
    v = multi[0](q, t)
    assert v["lookup"]["status"] == "identity_conflict"
    assert not v["lookup"]["analysis_supported"] and not v["result"]["raw_data"]


def test_pending_without_review_or_cache(multi):
    get, files = multi
    assert get("BABA", evidence=False)["lookup"]["analysis_status"] == "pending_validation"
    files["S03"].unlink()
    v = get("BABA")
    assert v["lookup"]["analysis_status"] == "pending_validation"
    assert not v["lookup"]["analysis_supported"] and not v["result"]["raw_data"]


def test_supported_and_directory_only(case):
    view, _, files = case
    for symbol in ("JD", "BABA", "BIDU"):
        assert view(symbol)["lookup"]["analysis_status"] == "available"
    assert view("Apple")["lookup"]["analysis_status"] == "unsupported"
    files["S01"].unlink()
    v = view("JD")
    assert v["lookup"]["analysis_status"] == "available"
    assert v["lookup"]["revenue_period_ends"] == ["2025-12-31"]
