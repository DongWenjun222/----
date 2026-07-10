from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pandas as pd


RollRuleName = Literal["fixed", "volume", "oi"]


@dataclass(frozen=True)
class RollRule:
    name: RollRuleName = "fixed"
    roll_days: int = 5
    confirm_days: int = 3


def build_position_chain(
    contracts: pd.DataFrame,
    price_panel: pd.DataFrame,
    rule: RollRule,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    dates = sorted(price_panel["date"].dropna().unique())
    contracts = contracts.sort_values(["last_trade_date", "wind_code"]).reset_index(drop=True)

    current: str | None = None
    rows: list[dict] = []
    events: list[dict] = []
    signal_streak = 0

    for date in dates:
        tradable = _tradable_contracts(contracts, pd.Timestamp(date), price_panel)
        if tradable.empty:
            continue

        if current not in set(tradable["wind_code"]):
            current = tradable.iloc[0]["wind_code"]
            signal_streak = 0

        next_contract = _next_contract(contracts, current)
        should_roll = False

        if next_contract and next_contract in set(tradable["wind_code"]):
            if rule.name == "fixed":
                last_trade_date = contracts.loc[
                    contracts["wind_code"] == current, "last_trade_date"
                ].iloc[0]
                remaining = _trading_days_between(dates, pd.Timestamp(date), pd.Timestamp(last_trade_date))
                should_roll = remaining <= rule.roll_days
            else:
                signal_field = "volume" if rule.name == "volume" else "oi"
                if _next_beats_current(price_panel, pd.Timestamp(date), current, next_contract, signal_field):
                    signal_streak += 1
                else:
                    signal_streak = 0
                should_roll = signal_streak >= rule.confirm_days

        if should_roll and next_contract:
            events.append({"date": pd.Timestamp(date), "old_contract": current, "new_contract": next_contract})
            current = next_contract
            signal_streak = 0

        rows.append({"date": pd.Timestamp(date), "contract": current})

    return pd.DataFrame(rows), pd.DataFrame(events)


def _tradable_contracts(
    contracts: pd.DataFrame,
    date: pd.Timestamp,
    price_panel: pd.DataFrame,
) -> pd.DataFrame:
    has_price = set(price_panel.loc[price_panel["date"] == date, "wind_code"])
    issue_ok = contracts["issue_date"].isna() | (contracts["issue_date"] <= date)
    expiry_ok = contracts["last_trade_date"] >= date
    code_ok = contracts["wind_code"].isin(has_price)
    return contracts.loc[issue_ok & expiry_ok & code_ok].sort_values(["last_trade_date", "wind_code"])


def _next_contract(contracts: pd.DataFrame, current: str | None) -> str | None:
    if current is None:
        return None
    codes = list(contracts.sort_values(["last_trade_date", "wind_code"])["wind_code"])
    if current not in codes:
        return None
    idx = codes.index(current)
    if idx + 1 >= len(codes):
        return None
    return codes[idx + 1]


def _trading_days_between(dates: list, start: pd.Timestamp, end: pd.Timestamp) -> int:
    return sum(1 for d in dates if start < pd.Timestamp(d) <= end)


def _next_beats_current(
    price_panel: pd.DataFrame,
    date: pd.Timestamp,
    current: str,
    next_contract: str,
    field: str,
) -> bool:
    day = price_panel[price_panel["date"] == date].set_index("wind_code")
    if current not in day.index or next_contract not in day.index:
        return False
    cur = day.at[current, field] if field in day.columns else None
    nxt = day.at[next_contract, field] if field in day.columns else None
    if pd.isna(cur) or pd.isna(nxt):
        return False
    return float(nxt) > float(cur)

