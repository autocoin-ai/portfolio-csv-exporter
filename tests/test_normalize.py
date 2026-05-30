"""Tests for the exchange parsers and output formatters."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from portfolio_csv_exporter.normalize import (  # noqa: E402
    parse, to_unified_csv, to_form_8949_csv, _split_symbol, _to_iso,
)

BINANCE = """Date(UTC),Pair,Side,Price,Executed,Fee,Fee Coin
2026-01-15 10:30:00,BTCUSDT,BUY,42000,0.5,0.0005,BTC
2026-02-20 14:00:00,BTCUSDT,SELL,48000,0.5,12,USDT
"""

KRAKEN = """time,pair,type,price,vol,cost,fee
2026-01-10 09:00:00,ETHUSD,buy,2500,2,5000,8
2026-03-01 12:00:00,ETHUSD,sell,3000,2,6000,9
"""

ALPACA = """filled_at,symbol,side,filled_avg_price,qty,fee
2026-01-05T15:30:00,AAPL,buy,180.5,10,0
2026-04-01T15:30:00,AAPL,sell,200.0,10,0
"""


def test_split_symbol():
    assert _split_symbol("BTCUSDT") == ("BTC", "USDT")
    assert _split_symbol("BTC/USDT") == ("BTC", "USDT")
    assert _split_symbol("ETH-USD") == ("ETH", "USD")


def test_to_iso_string():
    assert _to_iso("2026-01-15 10:30:00").startswith("2026-01-15T10:30:00")


def test_parse_binance():
    trades = parse("binance", BINANCE)
    assert len(trades) == 2
    assert trades[0].base == "BTC" and trades[0].quote == "USDT"
    assert trades[0].side == "buy"
    assert abs(trades[0].quote_value - 21000.0) < 1e-6


def test_parse_kraken_uses_cost():
    trades = parse("kraken", KRAKEN)
    assert trades[0].quote_value == 5000.0
    assert trades[1].side == "sell"


def test_parse_alpaca():
    trades = parse("alpaca", ALPACA)
    assert trades[0].base == "AAPL" and trades[0].quote == "USD"
    assert trades[1].side == "sell"


def test_unified_csv_roundtrip():
    csv_out = to_unified_csv(parse("binance", BINANCE))
    assert "timestamp,exchange,symbol" in csv_out
    assert "binance" in csv_out
    assert csv_out.strip().count("\n") == 2


def test_form_8949_only_sells():
    trades = parse("binance", BINANCE) + parse("kraken", KRAKEN) + parse("alpaca", ALPACA)
    out = to_form_8949_csv(trades)
    lines = [l for l in out.strip().split("\n") if l]
    assert len(lines) == 4  # header + 3 sells
    assert "Proceeds" in lines[0] and "Cost Basis" in lines[0]


if __name__ == "__main__":
    import traceback
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except Exception:
                failures += 1
                print(f"FAIL {name}")
                traceback.print_exc()
    raise SystemExit(1 if failures else 0)
