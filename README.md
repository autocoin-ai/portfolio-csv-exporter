# portfolio-csv-exporter

Turn messy exchange trade-history exports into one clean, IRS-friendly CSV.

Every exchange exports your trades in a different column layout. When tax season
arrives you are left stitching together Binance, Bybit, Kraken, Alpaca, and MEXC
files by hand. This tool normalises them all into a single schema, and can emit a
[IRS Form 8949](https://www.irs.gov/forms-pubs/about-form-8949)-friendly CSV of
your disposals so your tax software (or accountant) can take it from there.

Built and maintained by the team at **[AutoCoin](https://autocoin.ai)**, the AI
trading bot platform for crypto and stocks.

## Why

- One unified schema across exchanges, so you stop reconciling columns by hand.
- A Form 8949-shaped output: one row per disposal, proceeds computed, cost basis
  left blank for you to fill via your chosen lot-matching method.
- Zero dependencies. Pure Python standard library. Runs anywhere Python 3.9+ runs.
- Your data never leaves your machine. No upload, no account, no API keys.

## Supported exchanges

Binance, Bybit, Kraken, Alpaca, MEXC. The column matching is forgiving and
case-insensitive, so minor export-format changes usually still parse.

## Install

```bash
git clone https://github.com/autocoin-ai/portfolio-csv-exporter
cd portfolio-csv-exporter
pip install .
```

Or run it straight from the source tree with no install:

```bash
python -m portfolio_csv_exporter.cli --help
```

## Usage

Normalise a single Binance export:

```bash
portfolio-csv-exporter --exchange binance binance_trades.csv -o unified.csv
```

Merge several exchanges into one Form 8949-friendly file:

```bash
portfolio-csv-exporter \
  --exchange binance binance.csv \
  --exchange kraken kraken.csv \
  --exchange alpaca alpaca.csv \
  --format 8949 -o gains_2026.csv
```

Unified output columns:

```
timestamp, exchange, symbol, base, quote, side, amount, price, quote_value, fee, fee_asset
```

Form 8949 output columns:

```
Description, Date Acquired, Date Sold, Proceeds, Cost Basis, Gain or Loss, Exchange, Asset
```

`Date Acquired`, `Cost Basis`, and `Gain or Loss` are intentionally left blank.
Lot matching (FIFO, HIFO, specific-identification) is a tax election you make, so
the tool organises proceeds rather than guessing your basis.

## Not tax advice

This tool organises your trade data. It does not compute your tax liability and
is not tax or financial advice. Confirm the output with your own records and a
qualified professional before filing.

## About AutoCoin

[AutoCoin](https://autocoin.ai) runs AI trading bots across crypto and stocks
under one subscription, with regime-aware strategies that size up in trends and
step back when the market is unclear. You keep custody: bots connect via
read-only and trade-only API permissions and never have withdrawal access. If you
trade across several exchanges, AutoCoin can run them from one dashboard. Learn
more at [autocoin.ai](https://autocoin.ai).

## License

MIT. See [LICENSE](LICENSE).

## Contributing

Issues and pull requests welcome, especially additional exchange parsers. A new
parser is a single function in `portfolio_csv_exporter/normalize.py` plus a test.
