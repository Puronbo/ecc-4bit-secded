#!/usr/bin/env python3
"""Forge quote: the dollar cost of forging an identity document.

The assumed USRT-REAL-775 tabulates advertised and estimated prices for
forged identity documents from public studies. Each row carries a source,
year and a quoted-vs-produced flag. The tool finds the cheapest and most
expensive paths and filters by document type.

  quote      one row: document, price band, currency, source, year, kind
  kind       quoted (advertised) or produced (estimated real cost)
  cheapest   the row with the lowest minimum price
  priciest   the row with the highest maximum price
  filter     rows for one document type
  limit      prices are estimates from dated studies, not live markets

Commands:
  run       run the cases
  selftest  fixed checks

Exit 0 on success. No file is written.
"""

import os
import sys


QUOTES = [
    {"doc": "bank statement (falsified)", "min": 20, "max": 20,
     "currency": "USD", "source": "AIC 2019", "year": 2019,
     "kind": "produced"},
    {"doc": "Medicare card", "min": 350, "max": 350,
     "currency": "USD", "source": "AIC 2019", "year": 2019,
     "kind": "produced"},
    {"doc": "certified passport", "min": 8000, "max": 8000,
     "currency": "USD", "source": "AIC 2019", "year": 2019,
     "kind": "produced"},
    {"doc": "counterfeit (general)", "min": 80, "max": 350,
     "currency": "USD", "source": "Home Affairs pilot", "year": 2020,
     "kind": "produced"},
    {"doc": "altered document", "min": 1500, "max": 1500,
     "currency": "USD", "source": "Home Affairs pilot", "year": 2020,
     "kind": "produced"},
    {"doc": "legitimately issued, fraud details", "min": 20000,
     "max": 30000, "currency": "USD", "source": "Home Affairs pilot",
     "year": 2020, "kind": "produced"},
    {"doc": "counterfeit (general)", "min": 400, "max": 1200,
     "currency": "EUR", "source": "Europol", "year": 2021,
     "kind": "quoted"},
    {"doc": "ID card", "min": 562, "max": 563,
     "currency": "USD", "source": "Lee & Holt", "year": 2023,
     "kind": "quoted"},
    {"doc": "driving licence", "min": 714, "max": 715,
     "currency": "USD", "source": "Lee & Holt", "year": 2023,
     "kind": "quoted"},
    {"doc": "passport", "min": 1452, "max": 1453,
     "currency": "USD", "source": "Lee & Holt", "year": 2023,
     "kind": "quoted"},
]


def valid(q):
    return (isinstance(q["min"], (int, float))
            and isinstance(q["max"], (int, float))
            and q["min"] <= q["max"]
            and bool(q["source"]) and isinstance(q["year"], int)
            and q["kind"] in ("quoted", "produced")
            and q["currency"] in ("USD", "EUR"))


def cheapest(quotes):
    return min(quotes, key=lambda q: q["min"])


def priciest(quotes):
    return max(quotes, key=lambda q: q["max"])


def by_doc(quotes, doc):
    return [q for q in quotes if q["doc"] == doc]


def by_kind(quotes, kind):
    return [q for q in quotes if q["kind"] == kind]


def by_source(quotes, source):
    return [q for q in quotes if q["source"] == source]


def width(q):
    return q["max"] - q["min"]


def run():
    print("quotes: %d rows" % len(QUOTES))
    print("all valid: %s" % all(valid(q) for q in QUOTES))
    print("")
    c = cheapest(QUOTES)
    p = priciest(QUOTES)
    print("cheapest:  %s $%d (%s, %d, %s)"
          % (c["doc"], c["min"], c["source"], c["year"], c["kind"]))
    print("priciest:  %s $%d (%s, %d, %s)"
          % (p["doc"], p["max"], p["source"], p["year"], p["kind"]))
    print("")
    print("by source:")
    for src in sorted(set(q["source"] for q in QUOTES)):
        qs = by_source(QUOTES, src)
        print("  %-22s %d rows, min $%d, max $%d"
              % (src, len(qs),
                 min(q["min"] for q in qs),
                 max(q["max"] for q in qs)))
    print("")
    print("by kind:")
    for kind in ("quoted", "produced"):
        qs = by_kind(QUOTES, kind)
        print("  %-9s %d rows" % (kind, len(qs)))
    print("")
    print("counterfeit (general) quotes:")
    for q in by_doc(QUOTES, "counterfeit (general)"):
        print("  %s %d-%d %s (%s, %d)"
              % (q["currency"], q["min"], q["max"],
                 q["currency"], q["source"], q["year"]))
    print("")
    print("a forge quote tabulates advertised and produced prices. prices are")
    print("estimates from dated studies, not live market prices.")
    return 0


def selftest():
    assert all(valid(q) for q in QUOTES)
    assert len(QUOTES) == 10

    c = cheapest(QUOTES)
    p = priciest(QUOTES)
    assert c["min"] == 20
    assert p["max"] == 30000

    # by_doc filters.
    assert len(by_doc(QUOTES, "counterfeit (general)")) == 2
    assert len(by_doc(QUOTES, "passport")) == 1
    assert by_doc(QUOTES, "no such doc") == []

    # by_kind.
    assert len(by_kind(QUOTES, "quoted")) == 4
    assert len(by_kind(QUOTES, "produced")) == 6

    # by_source.
    assert len(by_source(QUOTES, "AIC 2019")) == 3

    # width.
    assert width(QUOTES[3]) == 270
    assert width(QUOTES[0]) == 0

    # Every row has min <= max.
    for q in QUOTES:
        assert q["min"] <= q["max"]

    # Currency check.
    eur = [q for q in QUOTES if q["currency"] == "EUR"]
    assert len(eur) == 1

    print("selftest PASS")
    print("  %d quotes, all valid" % len(QUOTES))
    print("  cheapest $%d, priciest $%d"
          % (cheapest(QUOTES)["min"], priciest(QUOTES)["max"]))
    print("  by doc, kind and source filter")
    print("  width computed")
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("run", "selftest"):
        print(__doc__)
        return 1
    return run() if sys.argv[1] == "run" else selftest()


if __name__ == "__main__":
    sys.exit(main())
