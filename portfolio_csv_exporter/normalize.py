"""Per-exchange trade-history parsers and a unified normaliser.

Each exchange exports trade history in its own column layout. This module maps the
common ones into a single normalised row shape, then emits either the unified CSV
or an IRS Form 8949-friendly CSV (one row per disposal).

The IRS 8949 output is intentionally conservative: it lists each SELL as a
disposal with proceeds and leaves cost basis blank for the user or their tax
software, because lot matching (FIFO/HIFO/specific-ID) is a tax election the user
must make. This tool organises the data; it is not tax advice.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, asdict
from datetime import datetime, timezone

SUPPORTED_EXCHANGES = ["binance", "bybit", "kraken", "alpaca", "mexc"]

UNIFIED_FIELDS = [
    "timestamp", "exchange", "symbol", "base", "quote",
    "side", "amount", "price", "quote_value", "fee", "fee_asset",
]


@dataclass
class UnifiedTrade:
    timestamp: str
    exchange: str
    symbol: str
    base: str
    quote: str
    side: str
    amount: float
    price: float
    quote_value: float
    fee: float
    fee_asset: str


class ParseError(ValueError):
    pass


def _to_iso(value: str) -> str:
    v = (value or "").strip()
    if not v:
        raise ParseError("empty timestamp")
    if v.isdigit():
        n = int(v)
        if n > 10_000_000_000:
            n //= 1000
        return datetime.fromtimestamp(n, tz=timezone.utc).isoformat()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ", "%m/%d/%Y %H:%M:%S",
                "%Y-%m-%d"):
        try:
            return datetime.strptime(v, fmt).replace(tzinfo=timezone.utc).isoformat()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00")).astimezone(timezone.utc).isoformat()
    except ValueError:
        raise ParseError(f"unrecognised timestamp: {value!r}")


def _f(value: str, default: float = 0.0) -> float:
    v = (value or "").strip().replace(",", "")
    if v == "":
        return default
    try:
        return float(v)
    except ValueError:
        raise ParseError(f"not a number: {value!r}")


def _split_symbol(symbol: str, known_quotes=("USDT", "USDC", "USD", "BTC", "ETH", "EUR", "GBP", "BUSD", "DAI")):
    s = symbol.strip().upper()
    for sep in ("/", "-", "_"):
        if sep in s:
            base, quote = s.split(sep, 1)
            return base, quote
    for q in sorted(known_quotes, key=len, reverse=True):
        if s.endswith(q) and len(s) > len(q):
            return s[: -len(q)], q
    return s, ""


def _rows(text: str):
    return list(csv.DictReader(io.StringIO(text)))


def _get(row: dict, *names, default=""):
    lower = {k.lower().strip(): v for k, v in row.items() if k}
    for n in names:
        if n.lower() in lower and lower[n.lower()] not in (None, ""):
            return lower[n.lower()]
    return default


def parse_binance(text: str) -> list[UnifiedTrade]:
    out = []
    for r in _rows(text):
        sym = _get(r, "Pair", "Market", "Symbol")
        base, quote = _split_symbol(sym)
        amount = _f(_get(r, "Executed", "Amount", "Quantity", "Filled"))
        price = _f(_get(r, "Price", "AvgPrice", "Average Price"))
        out.append(UnifiedTrade(
            timestamp=_to_iso(_get(r, "Date(UTC)", "Date", "Time", "UTC_Time")),
            exchange="binance", symbol=sym, base=base, quote=quote,
            side=_get(r, "Side", "Type").lower() or "buy",
            amount=amount, price=price, quote_value=round(amount * price, 10),
            fee=_f(_get(r, "Fee")), fee_asset=_get(r, "Fee Coin", "Fee Currency"),
        ))
    return out


def parse_bybit(text: str) -> list[UnifiedTrade]:
    out = []
    for r in _rows(text):
        sym = _get(r, "Contracts", "Symbol", "Market")
        base, quote = _split_symbol(sym)
        amount = _f(_get(r, "Filled Qty", "Qty", "Quantity", "Order Qty"))
        price = _f(_get(r, "Filled Price", "Exec Price", "Price", "Avg Filled Price"))
        out.append(UnifiedTrade(
            timestamp=_to_iso(_get(r, "Time(UTC)", "Create Time", "Timestamp", "Time")),
            exchange="bybit", symbol=sym, base=base, quote=quote,
            side=_get(r, "Side", "Direction").lower() or "buy",
            amount=amount, price=price, quote_value=round(amount * price, 10),
            fee=_f(_get(r, "Trading Fee", "Fee")), fee_asset=_get(r, "Fee Currency", default=quote),
        ))
    return out


def parse_kraken(text: str) -> list[UnifiedTrade]:
    out = []
    for r in _rows(text):
        sym = _get(r, "pair", "Pair", "Symbol")
        base, quote = _split_symbol(sym)
        amount = _f(_get(r, "vol", "volume", "Amount"))
        price = _f(_get(r, "price", "Price"))
        cost = _f(_get(r, "cost", "Cost"), default=round(amount * price, 10))
        out.append(UnifiedTrade(
            timestamp=_to_iso(_get(r, "time", "Time", "Timestamp")),
            exchange="kraken", symbol=sym, base=base, quote=quote,
            side=_get(r, "type", "Type", "Side").lower() or "buy",
            amount=amount, price=price, quote_value=cost,
            fee=_f(_get(r, "fee", "Fee")), fee_asset=quote,
        ))
    return out


def parse_alpaca(text: str) -> list[UnifiedTrade]:
    out = []
    for r in _rows(text):
        sym = _get(r, "symbol", "Symbol")
        base, quote = (sym.upper(), "USD")
        amount = _f(_get(r, "qty", "filled_qty", "quantity", "Qty"))
        price = _f(_get(r, "filled_avg_price", "price", "avg_price", "Price"))
        out.append(UnifiedTrade(
            timestamp=_to_iso(_get(r, "filled_at", "transaction_time", "created_at", "Time")),
            exchange="alpaca", symbol=sym, base=base, quote=quote,
            side=_get(r, "side", "Side").lower() or "buy",
            amount=amount, price=price, quote_value=round(amount * price, 10),
            fee=_f(_get(r, "fee", "commission")), fee_asset="USD",
        ))
    return out


def parse_mexc(text: str) -> list[UnifiedTrade]:
    out = []
    for r in _rows(text):
        sym = _get(r, "Pairs", "Pair", "Symbol", "Market")
        base, quote = _split_symbol(sym)
        amount = _f(_get(r, "Executed Amount", "Amount", "Quantity", "Filled"))
        price = _f(_get(r, "Price", "Avg Price", "Filled Price"))
        out.append(UnifiedTrade(
            timestamp=_to_iso(_get(r, "Time", "Date", "Create Time", "Timestamp")),
            exchange="mexc", symbol=sym, base=base, quote=quote,
            side=_get(r, "Side", "Direction", "Type").lower() or "buy",
            amount=amount, price=price, quote_value=round(amount * price, 10),
            fee=_f(_get(r, "Fee")), fee_asset=_get(r, "Fee Currency", default=quote),
        ))
    return out


PARSERS = {
    "binance": parse_binance, "bybit": parse_bybit, "kraken": parse_kraken,
    "alpaca": parse_alpaca, "mexc": parse_mexc,
}


def parse(exchange: str, text: str) -> list[UnifiedTrade]:
    key = exchange.strip().lower()
    if key not in PARSERS:
        raise ParseError(f"unsupported exchange {exchange!r}. Supported: {', '.join(SUPPORTED_EXCHANGES)}")
    return PARSERS[key](text)


def to_unified_csv(trades: list[UnifiedTrade]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=UNIFIED_FIELDS)
    w.writeheader()
    for t in sorted(trades, key=lambda x: x.timestamp):
        w.writerow(asdict(t))
    return buf.getvalue()


FORM_8949_FIELDS = [
    "Description", "Date Acquired", "Date Sold", "Proceeds",
    "Cost Basis", "Gain or Loss", "Exchange", "Asset",
]


def to_form_8949_csv(trades: list[UnifiedTrade]) -> str:
    """One disposal row per SELL. Cost basis and acquired-date left blank on
    purpose: lot matching is a tax election the filer must make."""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FORM_8949_FIELDS)
    w.writeheader()
    for t in sorted(trades, key=lambda x: x.timestamp):
        if t.side != "sell":
            continue
        proceeds = round(t.quote_value - (t.fee if t.fee_asset == t.quote else 0.0), 2)
        w.writerow({
            "Description": f"{t.amount} {t.base}", "Date Acquired": "",
            "Date Sold": t.timestamp[:10], "Proceeds": proceeds,
            "Cost Basis": "", "Gain or Loss": "",
            "Exchange": t.exchange, "Asset": t.base,
        })
    return buf.getvalue()
