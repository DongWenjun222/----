from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


def write_excel_report(results: dict[str, pd.DataFrame], output_file: str | Path) -> Path:
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        for sheet_name, df in results.items():
            safe_name = sheet_name[:31]
            df.to_excel(writer, sheet_name=safe_name, index=False)
    return output_path


def plot_roll_nav(daily_nav: pd.DataFrame, output_file: str | Path) -> Path | None:
    if daily_nav.empty:
        return None
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(12, 7))
    for symbol, group in daily_nav.groupby("symbol"):
        ax.plot(pd.to_datetime(group["date"]), group["roll_nav"], label=symbol)
    ax.axhline(1.0, color="#666666", linewidth=0.8)
    ax.set_title("Cumulative Roll Yield")
    ax.set_xlabel("Date")
    ax.set_ylabel("Roll Yield NAV")
    ax.legend()
    ax.grid(True, alpha=0.25)
    fig.tight_layout()
    fig.savefig(output_path, dpi=160)
    plt.close(fig)
    return output_path


def plot_annual_roll_yield(annual: pd.DataFrame, output_file: str | Path) -> Path | None:
    if annual.empty:
        return None
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    pivot = annual.pivot(index="year", columns="symbol", values="annual_roll_yield").sort_index()
    fig_width = max(12, min(22, 0.45 * len(pivot.index) * max(1, len(pivot.columns))))
    fig, ax = plt.subplots(figsize=(fig_width, 7))
    pivot.plot(kind="bar", ax=ax, width=0.82)
    ax.axhline(0.0, color="#666666", linewidth=0.8)
    ax.set_title("Annual Roll Yield")
    ax.set_xlabel("Year")
    ax.set_ylabel("Annual Roll Yield")
    ax.yaxis.set_major_formatter(lambda x, _: f"{x:.0%}")
    ax.legend(title="Symbol", ncols=min(4, max(1, len(pivot.columns))))
    ax.grid(True, axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(output_path, dpi=160)
    plt.close(fig)
    return output_path
