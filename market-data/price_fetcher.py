from datetime import date
from decimal import Decimal

import yfinance as yf


class PriceFetchError(Exception):
    pass


def fetch_daily_closes(symbol: str, period: str = "3mo") -> list[dict]:
    try:
        ticker = yf.Ticker(symbol)
        history = ticker.history(period=period)
    except Exception as err:
        raise PriceFetchError(f"Errore nello scaricare i prezzi di {symbol}") from err

    required_cols = {"Open", "High", "Low", "Close", "Volume"}
    if history.empty or not required_cols.issubset(history.columns):
        return []

    clean_history = history[list(required_cols)].dropna()

    results: list[dict] = []
    for timestamp, row in clean_history.iterrows():
        results.append(
            {
                "trade_date": timestamp.date(),
                "open": Decimal(f"{float(row['Open']):.4f}"),
                "high": Decimal(f"{float(row['High']):.4f}"),
                "low": Decimal(f"{float(row['Low']):.4f}"),
                "close": Decimal(f"{float(row['Close']):.4f}"),
                "volume": int(row["Volume"]),
            }
        )

    return results