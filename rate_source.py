"""USD/CLP exchange-rate source.

This is the *only* module that knows about yfinance. Everything else depends on
`get_usd_clp()` returning a `RateSnapshot`. If the data source ever needs to
change (yfinance breaking, switching to mindicador.cl, etc.), this file is the
single place to touch.
"""

import logging
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import List, Optional

import yfinance as yf

import indicators

# yfinance logs a noisy "possibly delisted; no price data" warning whenever the
# intraday history is empty (outside market hours). That case is expected and
# handled below via the fast_info fallback, so quiet its logger.
logging.getLogger("yfinance").setLevel(logging.CRITICAL)

logger = logging.getLogger(__name__)

TICKER = "USDCLP=X"

# Lookback window (trading days) for the cheap/expensive z-score. Kept short so
# "the average" adapts and a structurally trending currency doesn't skew it.
LOOKBACK_DAYS = 60

# The daily-close history changes slowly, so cache it instead of refetching on
# every poll.
_DAILY_TTL_SECONDS = 3600
_daily_cache: dict = {"ts": 0.0, "closes": []}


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
    # How stretched the price is vs its recent history (None if unavailable).
    zscore: Optional[float] = None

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


def _get_daily_closes(days: int = LOOKBACK_DAYS) -> List[float]:
    """Return up to `days` recent daily closes, cached for a while.

    On a fetch error we keep whatever we had cached rather than failing -- the
    z-score is a nice-to-have, not the core rate.
    """
    now = time.time()
    cached = _daily_cache["closes"]
    if cached and now - _daily_cache["ts"] < _DAILY_TTL_SECONDS:
        return cached

    try:
        # Pull extra calendar days to cover weekends/holidays, then keep the
        # last `days` closes.
        start = date.today() - timedelta(days=days * 2)
        history = yf.Ticker(TICKER).history(start=start, interval="1d")
        closes = [float(c) for c in history["Close"].dropna().tolist()][-days:]
    except Exception as exc:  # noqa: BLE001 - degrade gracefully
        logger.warning("Daily history fetch failed, keeping cache: %s", exc)
        return cached

    if closes:
        _daily_cache["ts"] = now
        _daily_cache["closes"] = closes
    return _daily_cache["closes"]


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
            snapshot = _build_snapshot(price, previous_close)
        else:
            # Fallback: no usable intraday history -> use fast_info.
            info = ticker.fast_info
            price = info.get("last_price") or info.get("lastPrice")
            previous_close = info.get("previous_close") or info.get("previousClose")

            if price is None:
                raise RateFetchError(f"No price data available for {TICKER}")
            # If we have no previous close, treat the reading as flat.
            if previous_close is None:
                previous_close = price
            snapshot = _build_snapshot(float(price), float(previous_close))

        # Attach the cheap/expensive z-score (best-effort).
        snapshot.zscore = indicators.zscore(snapshot.price, _get_daily_closes())
        return snapshot

    except RateFetchError:
        raise
    except Exception as exc:  # noqa: BLE001 - wrap any yfinance/network error
        raise RateFetchError(f"Failed to fetch {TICKER}: {exc}") from exc


if __name__ == "__main__":
    # Quick manual check: python rate_source.py
    snap = get_usd_clp()
    arrow = {1: "UP", -1: "DOWN", 0: "FLAT"}[snap.direction]
    z = snap.zscore
    z_text = f"z={z:+.2f} ({indicators.category(z)})" if z is not None else "z=n/a"
    print(
        f"USD/CLP {snap.price}  {arrow} {snap.change:+} "
        f"({snap.change_pct:+}%)  @ {snap.timestamp:%H:%M:%S}  {z_text}"
    )
