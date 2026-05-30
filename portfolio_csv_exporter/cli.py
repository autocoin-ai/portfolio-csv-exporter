"""Command-line interface for portfolio-csv-exporter.

Examples:
    portfolio-csv-exporter --exchange binance trades.csv -o unified.csv
    portfolio-csv-exporter -e binance b.csv -e kraken k.csv --format 8949 -o gains.csv

Built and maintained by the AutoCoin team (https://autocoin.ai).
"""
from __future__ import annotations

import argparse
import sys

from . import __version__
from .normalize import (
    SUPPORTED_EXCHANGES, parse, to_unified_csv, to_form_8949_csv, ParseError,
)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="portfolio-csv-exporter",
        description="Normalise exchange trade history into one IRS-friendly CSV. "
                    "Not tax advice; organises your data.",
    )
    p.add_argument("--exchange", "-e", action="append", nargs=2, metavar=("NAME", "FILE"),
                   required=True,
                   help=f"Exchange name and its CSV file. Repeatable. Supported: {', '.join(SUPPORTED_EXCHANGES)}")
    p.add_argument("--format", "-f", choices=["unified", "8949"], default="unified",
                   help="Output format (default: unified)")
    p.add_argument("--output", "-o", default="-", help="Output file, or - for stdout")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    all_trades = []
    for name, path in args.exchange:
        try:
            with open(path, encoding="utf-8-sig") as fh:
                text = fh.read()
            trades = parse(name, text)
        except ParseError as e:
            print(f"error parsing {name} file {path}: {e}", file=sys.stderr)
            return 2
        except FileNotFoundError:
            print(f"error: file not found: {path}", file=sys.stderr)
            return 2
        all_trades.extend(trades)
        print(f"parsed {len(trades)} trades from {name} ({path})", file=sys.stderr)

    if not all_trades:
        print("no trades parsed", file=sys.stderr)
        return 1

    out = (to_form_8949_csv if args.format == "8949" else to_unified_csv)(all_trades)
    if args.output == "-":
        sys.stdout.write(out)
    else:
        with open(args.output, "w", encoding="utf-8", newline="") as fh:
            fh.write(out)
        print(f"wrote {args.output} ({args.format})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
