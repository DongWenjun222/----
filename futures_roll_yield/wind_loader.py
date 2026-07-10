from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd


CONTRACT_COLUMN_ALIASES = {
    "wind_code": "wind_code",
    "code": "wind_code",
    "contract_code": "wind_code",
    "sec_name": "name",
    "contract_issue_date": "issue_date",
    "start_date": "issue_date",
    "listed_date": "issue_date",
    "last_trade_date": "last_trade_date",
    "lasttradedate": "last_trade_date",
    "expire_date": "last_trade_date",
    "delist_date": "last_trade_date",
}


@dataclass(frozen=True)
class WindLoader:
    cache_dir: Path = Path("data/cache")
    force_refresh: bool = False

    def __post_init__(self) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        (self.cache_dir / "contracts").mkdir(parents=True, exist_ok=True)
        (self.cache_dir / "prices").mkdir(parents=True, exist_ok=True)

    def _wind(self):
        try:
            from WindPy import w
        except ImportError as exc:
            raise RuntimeError(
                "未找到 WindPy。请确认本机已安装 Wind API，并能在当前 Python 环境 import WindPy。"
            ) from exc

        start_result = w.start()
        if getattr(start_result, "ErrorCode", 0) not in (0, None):
            raise RuntimeError(f"Wind API 启动失败，ErrorCode={start_result.ErrorCode}")
        return w

    def get_contracts(self, symbol: str, start: str, end: str) -> pd.DataFrame:
        symbol = symbol.upper()
        cache_file = self.cache_dir / "contracts" / f"{symbol.replace('.', '_')}.csv"
        if cache_file.exists() and not self.force_refresh:
            return self._normalize_contracts(pd.read_csv(cache_file))

        w = self._wind()
        params = f"wind_code={symbol};startdate={start};enddate={end}"
        result = w.wset("futurecc", params)
        if result.ErrorCode != 0:
            raise RuntimeError(f"Wind wset futurecc 失败：{symbol}, ErrorCode={result.ErrorCode}")

        raw = _wind_table_to_frame(result)
        raw.to_csv(cache_file, index=False, encoding="utf-8-sig")
        return self._normalize_contracts(raw)

    def get_prices(
        self,
        codes: Iterable[str],
        start: str,
        end: str,
        fields: Iterable[str] = ("settle", "close", "volume", "oi"),
    ) -> dict[str, pd.DataFrame]:
        result: dict[str, pd.DataFrame] = {}
        for code in codes:
            result[code] = self.get_price(code, start, end, fields)
        return result

    def get_price(
        self,
        code: str,
        start: str,
        end: str,
        fields: Iterable[str] = ("settle", "close", "volume", "oi"),
    ) -> pd.DataFrame:
        code = code.upper()
        fields = tuple(dict.fromkeys(fields))
        cache_file = self.cache_dir / "prices" / f"{code.replace('.', '_')}_{start}_{end}.csv"
        if cache_file.exists() and not self.force_refresh:
            df = pd.read_csv(cache_file, parse_dates=["date"])
            return df.sort_values("date").reset_index(drop=True)

        w = self._wind()
        result = w.wsd(code, ",".join(fields), start, end, "")
        if result.ErrorCode != 0:
            raise RuntimeError(f"Wind wsd 失败：{code}, ErrorCode={result.ErrorCode}")

        df = _wind_timeseries_to_frame(result, code)
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(cache_file, index=False, encoding="utf-8-sig")
        return df

    @staticmethod
    def _normalize_contracts(df: pd.DataFrame) -> pd.DataFrame:
        out = df.copy()
        out.columns = [str(c).strip().lower() for c in out.columns]
        out = out.rename(columns={c: CONTRACT_COLUMN_ALIASES.get(c, c) for c in out.columns})

        if "wind_code" not in out.columns:
            raise ValueError(f"合约列表缺少 wind_code 字段，当前字段：{list(out.columns)}")
        if "last_trade_date" not in out.columns:
            raise ValueError(f"合约列表缺少 last_trade_date 字段，当前字段：{list(out.columns)}")

        if "issue_date" not in out.columns:
            out["issue_date"] = pd.NaT

        out["wind_code"] = out["wind_code"].astype(str).str.upper()
        out["issue_date"] = pd.to_datetime(out["issue_date"], errors="coerce")
        out["last_trade_date"] = pd.to_datetime(out["last_trade_date"], errors="coerce")
        out = out.dropna(subset=["wind_code", "last_trade_date"])
        out = out.sort_values(["last_trade_date", "wind_code"]).drop_duplicates("wind_code")
        return out.reset_index(drop=True)


def _wind_table_to_frame(result) -> pd.DataFrame:
    data = {field: values for field, values in zip(result.Fields, result.Data)}
    return pd.DataFrame(data)


def _wind_timeseries_to_frame(result, code: str) -> pd.DataFrame:
    df = pd.DataFrame({"date": pd.to_datetime(result.Times)})
    for field, values in zip(result.Fields, result.Data):
        df[str(field).lower()] = values
    df["wind_code"] = code
    return df.sort_values("date").reset_index(drop=True)

