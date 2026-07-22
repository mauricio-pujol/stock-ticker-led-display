"""USD/CLP exchange-rate source.

This is the *only* module that knows about yfinance. Everything else depends on
`get_usd_clp()` returning a `RateSnapshot`. If the data source ever needs to
change (yfinance breaking, switching to mindicador.cl, etc.), this file is the
single place to touch.
"""

import logging
from dataclasses import dataclass
from datetime import datetime

import yfinance as yf

# yfinance logs a noisy "possibly delisted; no price data" warning whenever the
# intraday history is empty (outside market hours). That case is expected and
# handled below via the fast_info fallback, so quiet its logger.
logging.getLogger("yfinance").setLevel(logging.CRITICAL)

TICKER = "USDCLP=X"


class RateFetchError(Exception):
    """Raised when the exchange rate cannot be fetched. We never return fake or
    zero data -- callers decide how to handle a failed fetch."""


@dataclass
class RateSnapshot:
    """A single point-in-time reading of the USD/CLP rate."""

    price: float
    previous_close: float
    change: float
    change_pct: float
    timestamp: datetime

    @property
    def direction(self) -> int:
        """+1 up, -1 down, 0 flat, versus the previous close."""
        if self.change > 0:
            return 1
        if self.change < 0:
            return -1
        return 0


def _build_snapshot(price: float, previous_close: float) -> RateSnapshot:
    change = price - previous_close
    change_pct = (change / previous_close * 100) if previous_close else 0.0
    return RateSnapshot(
        price=round(price, 2),
        previous_close=round(previous_close, 2),
        change=round(change, 2),
        change_pct=round(change_pct, 2),
        timestamp=datetime.now(),
    )


def get_usd_clp() -> RateSnapshot:
    """Fetch the current USD -> CLP rate.

    Strategy: pull today's 1-minute history and use the last two closes for the
    current price and a reference to compute the change. Fall back to
    `fast_info` when intraday history is empty (e.g. before market open or on a
    data gap). Raises `RateFetchError` on any failure.
    """
    try:
        ticker = yf.Ticker(TICKER)
        history = ticker.history(period="1d", interval="1m")

        closes = history["Close"].dropna() if not history.empty else None
        if closes is not None and len(closes) >= 2:
            price = float(closes.iloc[-1])
            previous_close = float(closes.iloc[-2])
            return _build_snapshot(price, previous_close)

        # Fallback: no usable intraday history -> use fast_info.
        info = ticker.fast_info
        price = info.get("last_price") or info.get("lastPrice")
        previous_close = info.get("previous_close") or info.get("previousClose")

        if price is None:
            raise RateFetchError(f"No price data available for {TICKER}")
        # If we have no previous close, treat the reading as flat.
        if previous_close is None:
            previous_close = price
        return _build_snapshot(float(price), float(previous_close))

    except RateFetchError:
        raise
    except Exception as exc:  # noqa: BLE001 - wrap any yfinance/network error
        raise RateFetchError(f"Failed to fetch {TICKER}: {exc}") from exc


if __name__ == "__main__":
    # Quick manual check: python rate_source.py
    snap = get_usd_clp()
    arrow = {1: "UP", -1: "DOWN", 0: "FLAT"}[snap.direction]
    print(
        f"USD/CLP {snap.price}  {arrow} {snap.change:+} "
        f"({snap.change_pct:+}%)  @ {snap.timestamp:%H:%M:%S}"
    )
