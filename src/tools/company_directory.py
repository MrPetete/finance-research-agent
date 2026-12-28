"""Offline issuer identification. Python standard library only.

The built-in sample is deliberately small. Load a local SEC company_tickers.json
or company_tickers_exchange.json for a larger index. No automatic downloads.
"""
import argparse
from collections import defaultdict
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import re
import unicodedata


class DirectoryError(ValueError):
    """The source cannot be indexed without guessing."""


@dataclass(frozen=True, order=True)
class Listing:
    ticker: str
    cik: str
    name: str
    exchange: str = ""


@dataclass(frozen=True)
class Match:
    status: str
    listings: tuple[Listing, ...]

    @property
    def cik(self):
        return self.listings[0].cik if self.status == "matched" else None


# Manually assembled examples for development. No extracted financial data.
_EXAMPLES = (
    ("JD", 1549802, "JD.com, Inc."),
    ("BABA", 1577552, "Alibaba Group Holding Limited"),
    ("BIDU", 1329099, "Baidu, Inc."),
    ("AAPL", 320193, "Apple Inc."),
    ("MSFT", 789019, "Microsoft Corporation"),
)
# Exact SEC directory spelling and the existing application display name.
# Scope the alias to a single issuer. Never expand corporate suffixes globally.
BABA_NAMES = ("Alibaba Group Holding Limited", "Alibaba Group Holding Ltd")


def baba_registrant(name):
    return isinstance(name, str) and name.strip().casefold() in {n.casefold() for n in BABA_NAMES}


# A short name is eligible only when its ticker and CIK agree in this snapshot.
_ALIASES = {
    ("BABA", "0001577552"): ("Alibaba", *BABA_NAMES),
    ("BIDU", "0001329099"): ("Baidu",),
    ("JD", "0001549802"): ("JD.com",),
    ("AAPL", "0000320193"): ("Apple",),
    ("MSFT", "0000789019"): ("Microsoft",),
}
_TICKER = re.compile(r"[A-Z0-9][A-Z0-9.\-/^+_$:=]{0,31}", re.ASCII)
_LIMIT = 16 * 1024 * 1024


def _clean(value, length=512):
    if not isinstance(value, str) or not 0 < len(value) <= length:
        raise DirectoryError("Missing or overlong text")
    if any(unicodedata.category(c).startswith("C") for c in value):
        raise DirectoryError("Control character in text")
    text = " ".join(value.split())
    if not text:
        raise DirectoryError("Empty field")
    return text


def _cik(value):
    if type(value) not in (str, int) or not re.fullmatch(r"[0-9]{1,10}", str(value)):
        raise DirectoryError("Expected one to ten CIK digits")
    if int(value) == 0:
        raise DirectoryError("Zero CIK")
    return str(value).zfill(10)


def _listing(ticker, cik, name, exchange=None):
    ticker = _clean(ticker, 32)
    if not ticker.isascii() or not _TICKER.fullmatch(ticker.upper()):
        raise DirectoryError("Invalid ticker")
    venue = "" if exchange in (None, "") else _clean(exchange, 80)
    return Listing(ticker.upper(), _cik(cik), _clean(name), venue)


def _object(pairs):
    row = dict(pairs)
    if len(pairs) != len(row):
        raise DirectoryError("Duplicate JSON key")
    return row


def _rows(payload):
    if not isinstance(payload, dict) or not payload:
        raise DirectoryError("Expected a nonempty SEC directory object")
    if set(payload) == {"fields", "data"}:
        keys, rows = payload["fields"], payload["data"]
        if (not isinstance(keys, list) or not all(isinstance(k, str) for k in keys)
                or len(keys) != 4 or set(keys) != {"cik", "name", "ticker", "exchange"}
                or not isinstance(rows, list)):
            raise DirectoryError("Unrecognized exchange directory")
        for row in rows:
            if not isinstance(row, list) or len(row) != len(keys):
                raise DirectoryError("Incorrect exchange row width")
            yield _listing(**dict(zip(keys, row)))
    else:
        for key, row in payload.items():
            if (not re.fullmatch(r"[0-9]+", key) or not isinstance(row, dict)
                    or set(row) != {"cik_str", "ticker", "title"}):
                raise DirectoryError("Unrecognized ticker directory row")
            yield _listing(row["ticker"], row["cik_str"], row["title"])


class CompanyDirectory:
    """One immutable set of listings per load. Exact lookup and sorted suggestions."""

    def __init__(self, rows, source, sha256):
        unique = tuple(sorted(set(rows)))
        if not unique:
            raise DirectoryError("No listings")
        self.listings = unique
        self.source = source
        self.sha256 = sha256
        self._exact = defaultdict(set)
        self._tickers = defaultdict(set)
        for row in unique:
            self._tickers[row.ticker].add(row)
            keys = (row.ticker, row.name, *_ALIASES.get((row.ticker, row.cik), ()))
            for value in keys:
                self._exact[value.casefold()].add(row)
            self._exact["cik:" + row.cik].add(row)

    @classmethod
    def examples(cls):
        digest = hashlib.sha256(json.dumps(_EXAMPLES).encode()).hexdigest()
        return cls((_listing(*row) for row in _EXAMPLES), "five-example sample", digest)

    @classmethod
    def from_file(cls, path, *, expected_sha256=None):
        """Load only the explicitly supplied local JSON. No fallback on error or miss."""
        if str(path).startswith(("//", "\\\\")):
            raise DirectoryError("Local file required")
        p = Path(path)
        if p.suffix.lower() != ".json" or p.is_symlink() or not p.is_file():
            raise DirectoryError("Supply a regular local JSON file")
        with p.open("rb") as src:
            body = src.read(_LIMIT + 1)
        if len(body) > _LIMIT:
            raise DirectoryError("Directory exceeds 16 MiB")
        digest = hashlib.sha256(body).hexdigest()
        if expected_sha256 is not None and digest != expected_sha256:
            raise DirectoryError("Directory checksum mismatch")
        try:
            payload = json.loads(body.decode("utf-8-sig"), object_pairs_hook=_object)
            return cls(_rows(payload), "local JSON", digest)
        except DirectoryError:
            raise
        except (ValueError, RecursionError) as exc:
            raise DirectoryError("Malformed directory JSON") from exc

    @staticmethod
    def _match(rows):
        hits = tuple(sorted(rows))
        if not hits:
            return Match("unknown", ())
        return Match("matched" if len({r.cik for r in hits}) == 1 else "ambiguous", hits)

    def resolve_ticker(self, ticker):
        """Only an exact symbol resolves. A name, substring or conflict yields no CIK."""
        try:
            symbol = _clean(ticker, 32)
        except DirectoryError:
            return Match("invalid", ())
        if not symbol.isascii() or not _TICKER.fullmatch(symbol.upper()):
            return Match("invalid", ())
        return self._match(self._tickers.get(symbol.upper(), ()))

    def resolve(self, query):
        """An unqualified name/symbol collision requires explicit disambiguation."""
        try:
            key = _clean(query).casefold()
            if key.startswith("cik:"):
                key = "cik:" + _cik(key[4:].strip())
        except DirectoryError:
            return Match("invalid", ())
        return self._match(self._exact.get(key, ()))

    def search(self, fragment, limit=10):
        """Alphabetical suggestions only. A suggestion never initiates a lookup."""
        if type(limit) is not int or not 1 <= limit <= 100:
            raise DirectoryError("Choose a limit from 1 to 100")
        key = _clean(fragment).casefold()
        hits = []
        for row in self.listings:
            if key in row.name.casefold() or key in row.ticker.casefold():
                hits.append(row)
                if len(hits) == limit:
                    break
        return tuple(hits)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline SEC company identification only")
    parser.add_argument("query", help="ticker, exact name, or CIK:123")
    parser.add_argument("--file", help="approved local SEC-format JSON, otherwise five examples")
    parser.add_argument("--sha256", help="require a particular file checksum")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--search", action="store_true", help="up to ten suggestions")
    modes.add_argument("--ticker", action="store_true", help="exact symbol only")
    args = parser.parse_args(argv)
    if args.sha256 and not args.file:
        parser.error("--sha256 requires --file")
    try:
        directory = (CompanyDirectory.from_file(args.file, expected_sha256=args.sha256)
                     if args.file else CompanyDirectory.examples())
        if args.search:
            result = Match("suggestions", directory.search(args.query))
        elif args.ticker:
            result = directory.resolve_ticker(args.query)
        else:
            result = directory.resolve(args.query)
    except (DirectoryError, OSError) as exc:
        parser.error(str(exc) if isinstance(exc, DirectoryError) else "Cannot read local JSON")
    print(json.dumps({"source": directory.source, "sha256": directory.sha256,
                      "status": result.status, "cik": result.cik,
                      "listings": [asdict(row) for row in result.listings],
                      "analysis": "Identification only. No filings requested."}, indent=2))
    return 0 if result.status in ("matched", "suggestions") else 1


if __name__ == "__main__":
    raise SystemExit(main())
