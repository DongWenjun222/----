from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from futures_roll_yield.backtest import BacktestConfig, run_backtest
from futures_roll_yield.config import load_config
from futures_roll_yield.presets import DEFAULT_CN_FUTURES
from futures_roll_yield.report import (
    plot_annual_roll_yield,
    plot_roll_nav,
    write_excel_report,
)
from futures_roll_yield.roll_rules import RollRule
from futures_roll_yield.wind_loader import WindLoader


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Wind futures roll-yield backtest")
    parser.add_argument("--config", default="config.json", help="Path to config JSON file")
    parser.add_argument("--symbols", help="Comma-separated symbols, for example RB.SHF,CU.SHF, or all")
    parser.add_argument("--start", help="Start date, for example 2015-01-01")
    parser.add_argument("--end", help="End date, for example 2026-07-10")
    parser.add_argument("--rule", choices=["fixed", "volume", "oi"], help="Roll rule")
    parser.add_argument("--roll-days", type=int, help="Trading days before last trade date for fixed roll")
    parser.add_argument("--confirm-days", type=int, help="Confirmation days for volume/oi roll")
    parser.add_argument("--price-field", choices=["settle", "close"], help="Price field for roll yield")
    parser.add_argument("--out", help="Excel output path")
    parser.add_argument("--refresh", action="store_true", default=None, help="Refresh Wind data cache")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    raw_config = load_config(args.config)
    raw_config = apply_cli_overrides(raw_config, args)

    symbols = parse_symbols(raw_config["symbols"])
    config = BacktestConfig(
        start=raw_config["start"],
        end=raw_config["end"],
        symbols=symbols,
        rule=RollRule(
            name=raw_config["rule"],
            roll_days=int(raw_config["roll_days"]),
            confirm_days=int(raw_config["confirm_days"]),
        ),
        price_field=raw_config["price_field"],
    )
    loader = WindLoader(force_refresh=bool(raw_config["refresh"]))
    results = run_backtest(config, loader)

    excel_path = write_excel_report(results, raw_config["output_excel"])
    plot_paths = []
    roll_nav_path = plot_roll_nav(results["daily_nav"], raw_config["plots"]["roll_nav"])
    annual_path = plot_annual_roll_yield(results["annual"], raw_config["plots"]["annual"])
    for path in (roll_nav_path, annual_path):
        if path:
            plot_paths.append(path)

    print(f"Excel report: {excel_path}")
    for path in plot_paths:
        print(f"Chart: {path}")
    if results["summary"].empty:
        print("No summary generated. Please check Wind fields, symbols, and date range.")
    else:
        print(results["summary"].to_string(index=False))


def apply_cli_overrides(config: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    out = dict(config)
    overrides = {
        "symbols": args.symbols,
        "start": args.start,
        "end": args.end,
        "rule": args.rule,
        "roll_days": args.roll_days,
        "confirm_days": args.confirm_days,
        "price_field": args.price_field,
        "output_excel": args.out,
        "refresh": args.refresh,
    }
    for key, value in overrides.items():
        if value is not None:
            out[key] = value
    return out


def parse_symbols(value: str | list[str]) -> list[str]:
    if isinstance(value, str):
        if value.lower() == "all":
            return DEFAULT_CN_FUTURES
        return [item.strip().upper() for item in value.split(",") if item.strip()]
    return [str(item).strip().upper() for item in value if str(item).strip()]


if __name__ == "__main__":
    main()
