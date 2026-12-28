"""Offline issuer directory tests. No network access or real snapshot required."""
import hashlib
import json

import pytest

from src.tools.company_directory import CompanyDirectory, DirectoryError, main


def load(tmp_path, payload):
    f = tmp_path / "directory.json"
    f.write_text(json.dumps(payload), encoding="utf-8")
    return CompanyDirectory.from_file(f)


def row(ticker="WXYZ", cik=42, title="Example Ltd"):
    return dict(ticker=ticker, cik_str=cik, title=title)


@pytest.mark.parametrize("query, expected", [
    ("  bAbA ", "0001577552"), ("BIDU", "0001329099"), ("JD", "0001549802"),
    ("aapl", "0000320193"), ("MSFT", "0000789019"),
])
def test_ticker(query, expected):
    directory = CompanyDirectory.examples()
    assert directory.resolve_ticker(query).cik == directory.resolve(query).cik == expected


def test_exact_company_name_and_alias():
    directory = CompanyDirectory.examples()
    assert directory.resolve("alibaba  GROUP holding Limited") == directory.resolve("Alibaba")
    assert directory.resolve("CIK:1577552").cik == directory.resolve("BABA").cik
    assert directory.resolve_ticker("Alibaba").cik is None
    assert directory.resolve("JD.com").cik == "0001549802"
    assert directory.resolve("JD Sports").status == "unknown"
    assert directory.resolve("Bai").status == "unknown"
    assert directory.resolve("ＡＡＰＬ").status == "unknown"
    assert directory.resolve_ticker("ＡＡＰＬ").status == "invalid"


def test_real_file_shape_and_version(tmp_path):
    directory = load(tmp_path, {"7": row("Q-A", "0000000042"), "9": row("Q-B")})
    assert directory.resolve_ticker("Q-A").cik == "0000000042"
    assert directory.resolve_ticker("Q.A").status == "unknown"
    assert directory.resolve("Example Ltd").cik == "0000000042"
    assert len(directory.resolve("CIK:42").listings) == 2
    assert directory.resolve("JD").status == "unknown"  # no implicit sample fallback
    f = tmp_path / "directory.json"
    assert directory.sha256 == hashlib.sha256(f.read_bytes()).hexdigest()
    with pytest.raises(DirectoryError):
        CompanyDirectory.from_file(f, expected_sha256="0" * 64)
    d2 = load(tmp_path, {"1": row("NEW", 101)})
    assert directory.resolve("NEW").status == "unknown" and d2.sha256 != directory.sha256


def test_exchange_columns_and_duplicate_records(tmp_path):
    listing = ["DEMO", "Exchange", "Synthetic", 709]
    directory = load(tmp_path, {"fields": ["ticker", "exchange", "name", "cik"],
                                "data": [listing, listing, ["TEST", None, "Testing", "712"]]})
    assert len(directory.listings) == 2
    assert directory.resolve("demo").listings[0].exchange == "Exchange"
    assert directory.resolve("test").cik == "0000000712"


def test_collisions_never_choose_first(tmp_path):
    d = load(tmp_path, {"0": row("A", 1, "Demo"), "1": row("A", 2, "Other"),
                        "2": row("B", 3, "Demo"), "3": row("C", 4, "B")})
    for key in ("A", "B", "Demo"):
        assert d.resolve(key).status == "ambiguous" and d.resolve(key).cik is None
    assert d.resolve_ticker("a").status == "ambiguous"
    assert d.resolve_ticker("b").cik == "0000000003"


def test_search_is_sorted_and_never_resolves_partial_name(tmp_path):
    d = load(tmp_path, {"0": row("Z", 21, "Sky North"), "1": row("AAA", 20, "Sky South")})
    assert d.resolve("sky").status == "unknown"
    assert [x.ticker for x in d.search("sky")] == ["AAA", "Z"]
    assert d.search("SKY", 1)[0].ticker == "AAA"
    with pytest.raises(DirectoryError):
        d.search("", 10)


@pytest.mark.parametrize("bad", [
    {}, [], {"1": row(cik=True)}, {"1": row(cik=-10)}, {"1": row(cik="00000000000")},
    {"1": row(cik=0)}, {"1": row(cik=42.5)}, {"1": row(ticker="A B")}, {"1": row(title=" ")},
    {"fields": ["ticker", "cik", "name", "exchange"], "data": [["X", 42]]},
    {"fields": ["ticker", "name", "cik", "cik"], "data": []},
    {"0": row(), "1": {"ticker": "X"}},
])
def test_malformed_snapshot_rejected(tmp_path, bad):
    with pytest.raises(DirectoryError):
        load(tmp_path, bad)


def test_duplicate_keys_and_bad_bytes(tmp_path):
    f = tmp_path / "c.json"
    for data in (b'{"1": {}, "1": {"ticker":"A","cik_str":2,"title":"A"}}', b"{", b"\xff"):
        f.write_bytes(data)
        with pytest.raises(DirectoryError):
            CompanyDirectory.from_file(f)


def test_cli(tmp_path, capsys):
    assert main(["BABA", "--ticker"]) == 0
    assert json.loads(capsys.readouterr().out)["cik"] == "0001577552"
    assert main(["Bai", "--search"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["cik"] is None and result["listings"][0]["ticker"] == "BIDU"
    load(tmp_path, {"0": row()})
    assert main(["WXYZ", "--file", str(tmp_path / "directory.json")]) == 0
    assert json.loads(capsys.readouterr().out)["cik"] == "0000000042"
    assert main(["unknown"]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "unknown"
    with pytest.raises(SystemExit) as exc:
        main(["JD", "--file", str(tmp_path / "missing.json")])
    assert exc.value.code == 2


def test_ten_thousand_generated_rows(tmp_path):
    d = load(tmp_path, {str(i): row(f"ZX{i}", 1000000 + i, f"Example {i}")
                        for i in range(10000)})
    assert len(d.listings) == 10000 and d.resolve_ticker("zx9999").cik == "0001009999"
    assert d.resolve("Example 135").cik == "0001000135"
    assert d.resolve("JD").status == "unknown"
