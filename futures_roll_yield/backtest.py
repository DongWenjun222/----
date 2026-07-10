from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .roll_rules import RollRule, build_position_chain
from .wind_loader import WindLoader


@dataclass(frozen=True)
class BacktestConfig:
    start: str
    end: str
    symbols: list[str]
    rule: RollRule
    price_field: str = "settle"
    min_contracts: int = 2


def run_backtest(config: BacktestConfig, loader: WindLoader) -> dict[str, pd.DataFrame]:
    all_events: list[pd.DataFrame] = []
    all_positions: list[pd.DataFrame] = []
    all_daily_nav: list[pd.DataFrame] = []

    for symbol in config.symbols:
        contracts = loader.get_contracts(symbol, config.start, config.end)
        if len(contracts) < config.min_contracts:
            continue

        prices = loader.get_prices(
            contracts["wind_code"],
            config.start,
            config.end,
            fields=(config.price_field, "settle", "close", "volume", "oi"),
        )
        price_panel = pd.concat(prices.values(), ignore_index=True)
        price_panel["date"] = pd.to_datetime(price_panel["date"])
        price_panel = price_panel.dropna(subset=[config.price_field])

        positions, events = build_position_chain(contracts, price_panel, config.rule)
        positions["symbol"] = symbol
        events = _calculate_roll_yield(events, price_panel, config.price_field)
        events["symbol"] = symbol

        daily_nav = _roll_yield_nav(symbol, positions, events)
        all_events.append(events)
        all_positions.append(positions)
        all_daily_nav.append(daily_nav)

    roll_events = _concat_or_empty(all_events)
    positions = _concat_or_empty(all_positions)
    daily_nav = _concat_or_empty(all_daily_nav)
    summary = summarize_events(roll_events, config.start, config.end)
    annual = summarize_annual(roll_events)
    return {
        "summary": summary,
        "roll_events": roll_events,
        "daily_positions": positions,
        "daily_nav": daily_nav,
        "annual": annual,
    }


def _calculate_roll_yield(events: pd.DataFrame, price_panel: pd.DataFrame, price_field: str) -> pd.DataFrame:
    if events.empty:
        return pd.DataFrame(
            columns=[
                "date",
                "old_contract",
                "new_contract",
                "old_price",
                "new_price",
                "roll_yield",
            ]
        )

    panel = price_panel.set_index(["date", "wind_code"])
    rows = []
    for row in events.itertuples(index=False):
        old_key = (pd.Timestamp(row.date), row.old_contract)
        new_key = (pd.Timestamp(row.date), row.new_contract)
        if old_key not in panel.index or new_key not in panel.index:
            continue
        old_price = panel.at[old_key, price_field]
        new_price = panel.at[new_key, price_field]
        if pd.isna(old_price) or pd.isna(new_price) or float(new_price) == 0:
            continue
        roll_yield = float(old_price) / float(new_price) - 1.0
        rows.append(
            {
                "date": pd.Timestamp(row.date),
                "old_contract": row.old_contract,
                "new_contract": row.new_contract,
                "old_price": float(old_price),
                "new_price": float(new_price),
                "roll_yield": roll_yield,
            }
        )
    return pd.DataFrame(rows)


def _roll_yield_nav(symbol: str, positions: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    if positions.empty:
        return pd.DataFrame(columns=["date", "symbol", "contract", "roll_yield", "roll_nav"])
    out = positions.copy()
    event_returns = events[["date", "roll_yield"]] if not events.empty else pd.DataFrame(columns=["date", "roll_yield"])
    out = out.merge(event_returns, on="date", how="left")
    out["roll_yield"] = out["roll_yield"].fillna(0.0)
    out["roll_nav"] = (1.0 + out["roll_yield"]).cumprod()
    out["symbol"] = symbol
    return out


def summarize_events(events: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
    columns = [
        "symbol",
        "roll_count",
        "cumulative_roll_yield",
        "annualized_roll_yield",
        "avg_roll_yield",
        "median_roll_yield",
        "win_rate",
        "best_roll",
        "worst_roll",
    ]
    if events.empty:
        return pd.DataFrame(columns=columns)

    years = max((pd.Timestamp(end) - pd.Timestamp(start)).days / 365.25, 1 / 365.25)
    rows = []
    for symbol, group in events.groupby("symbol"):
        cumulative = float((1.0 + group["roll_yield"]).prod() - 1.0)
        annualized = float((1.0 + cumulative) ** (1.0 / years) - 1.0)
        rows.append(
            {
                "symbol": symbol,
                "roll_count": int(len(group)),
                "cumulative_roll_yield": cumulative,
                "annualized_roll_yield": annualized,
                "avg_roll_yield": float(group["roll_yield"].mean()),
                "median_roll_yield": float(group["roll_yield"].median()),
                "win_rate": float((group["roll_yield"] > 0).mean()),
                "best_roll": float(group["roll_yield"].max()),
                "worst_roll": float(group["roll_yield"].min()),
            }
        )
    return pd.DataFrame(rows, columns=columns).sort_values("annualized_roll_yield", ascending=False)


def summarize_annual(events: pd.DataFrame) -> pd.DataFrame:
    if events.empty:
        return pd.DataFrame(columns=["symbol", "year", "roll_count", "annual_roll_yield", "avg_roll_yield", "win_rate"])
    out = events.copy()
    out["year"] = pd.to_datetime(out["date"]).dt.year
    rows = []
    for (symbol, year), group in out.groupby(["symbol", "year"]):
        rows.append(
            {
                "symbol": symbol,
                "year": int(year),
                "roll_count": int(len(group)),
                "annual_roll_yield": float(np.prod(1.0 + group["roll_yield"]) - 1.0),
                "avg_roll_yield": float(group["roll_yield"].mean()),
                "win_rate": float((group["roll_yield"] > 0).mean()),
            }
        )
    return pd.DataFrame(rows).sort_values(["symbol", "year"])


def _concat_or_empty(frames: list[pd.DataFrame]) -> pd.DataFrame:
    frames = [df for df in frames if df is not None and not df.empty]
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)

