from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

SCHEMA_VERSION = "0.2.0"
CORE_WINDOW = 21
WINDOWS = (5, 10, 21, 63)
HISTORY_DAYS = 756
MIN_HISTORY = 252
BUILD_ID = "B-CTA-TREND-ENV-001"
BUILD_NAME = "期货趋势策略环境"
DATABASE_COLUMNS = [
    "trade_date", "build_id", "build_name", "target_id", "result_type",
    "result_value", "result_json", "data_version", "update_time",
]


def load_local_inputs(platform_root: Path) -> tuple[pd.DataFrame, pd.DataFrame, list[Path]]:
    """Read the already available CTA platform parquet files; never fetch data."""
    price_root = platform_root / "data_store" / "canonical" / "main_adjusted"
    price_files = sorted(price_root.glob("year=*/*.parquet"))
    if not price_files:
        raise FileNotFoundError(f"未找到主力连续数据: {price_root}")
    frames = []
    required = {
        "date", "product", "asset_group", "high", "low", "close",
        "data_source", "dataset", "adjustment_method",
    }
    for path in price_files:
        frame = pd.read_parquet(path, engine="fastparquet")
        missing = required - set(frame.columns)
        if missing:
            raise ValueError(f"{path.name} 缺少字段: {sorted(missing)}")
        cols = [c for c in ["date", "product", "asset_group", "high", "low", "close", "exchange", "course_product", "wind_product", "adjustment_method", "data_source", "dataset"] if c in frame]
        frames.append(frame[cols])
    prices = pd.concat(frames, ignore_index=True)
    prices["date"] = pd.to_datetime(prices["date"], errors="coerce")
    if prices["date"].isna().any():
        raise ValueError("主力行情 date 存在空值或无法解析的日期")
    if prices["product"].isna().any() or prices["product"].astype(str).str.strip().eq("").any():
        raise ValueError("主力行情 product 存在空值")
    if prices["asset_group"].isna().any():
        raise ValueError("主力行情 asset_group 存在空值")
    prices["product"] = prices["product"].astype(str).str.strip().str.upper()
    for col in ["high", "low", "close"]:
        prices[col] = pd.to_numeric(prices[col], errors="coerce")
    price_values = prices[["high", "low", "close"]].to_numpy(dtype=float)
    if not np.isfinite(price_values).all() or (price_values <= 0).any():
        raise ValueError("主力行情价格存在缺失、非有限值或非正数")
    if (prices["high"] < prices["low"]).any():
        raise ValueError("主力行情 high 小于 low")
    prices["ohlc_close_in_range"] = prices["close"].between(prices["low"], prices["high"])
    expected_provenance = {
        "data_source": {"pandadata"},
        "dataset": {"futures_main_daily_post"},
        "adjustment_method": {"close_pcr"},
    }
    for column, expected in expected_provenance.items():
        actual = set(prices[column].dropna().astype(str).str.lower().unique())
        if prices[column].isna().any() or actual != expected:
            raise ValueError(f"行情来源契约不匹配: {column}={sorted(actual)}，预期 {sorted(expected)}")
    duplicate_mask = prices.duplicated(["date", "product"], keep=False)
    if duplicate_mask.any():
        sample = prices.loc[duplicate_mask, ["date", "product"]].head(5).to_dict("records")
        raise ValueError(f"主力行情 date×product 存在重复键，拒绝静默去重: {sample}")
    prices = prices.sort_values(["product", "date"])
    if prices.empty:
        raise ValueError("清洗后没有有效主力连续日线")

    pool_path = platform_root / "data_store" / "derived" / "universe_v2" / "dynamic_pool_daily.parquet"
    if not pool_path.is_file():
        raise FileNotFoundError(f"未找到动态流动性池: {pool_path}")
    pool = pd.read_parquet(pool_path, engine="fastparquet")
    pool_required = {"date", "product", "eligible"}
    if pool_required - set(pool.columns):
        raise ValueError(f"动态池缺少字段: {sorted(pool_required - set(pool.columns))}")
    pool = pool[[c for c in ["date", "product", "eligible", "pool_size_asof_date", "eligibility_reason"] if c in pool]]
    pool["date"] = pd.to_datetime(pool["date"], errors="coerce")
    if pool[["date", "product", "eligible"]].isna().any().any():
        raise ValueError("动态流动性池 date/product/eligible 存在空值")
    if pool["product"].astype(str).str.strip().eq("").any():
        raise ValueError("动态流动性池 product 存在空值")
    pool["product"] = pool["product"].astype(str).str.strip().str.upper()
    duplicate_pool = pool.duplicated(["date", "product"], keep=False)
    if duplicate_pool.any():
        sample = pool.loc[duplicate_pool, ["date", "product"]].head(5).to_dict("records")
        raise ValueError(f"动态流动性池 date×product 存在重复键，拒绝静默去重: {sample}")
    if not pd.api.types.is_bool_dtype(pool["eligible"]):
        values = set(pool["eligible"].dropna().unique().tolist())
        if not values.issubset({0, 1}):
            raise ValueError(f"动态池 eligible 必须为 bool 或 0/1，实际为: {sorted(map(str, values))}")
        pool["eligible"] = pool["eligible"].astype(bool)
    eligible_keys = pool.loc[pool["eligible"], ["date", "product"]]
    checked_prices = prices.merge(eligible_keys.assign(_eligible=True), on=["date", "product"], how="inner")
    if (~checked_prices["ohlc_close_in_range"]).any():
        sample = checked_prices.loc[~checked_prices["ohlc_close_in_range"], ["date", "product"]].head(5).to_dict("records")
        raise ValueError(f"动态流动性池内主力行情存在 close 超出 [low, high]: {sample}")
    return prices, pool, price_files


def _past_rank(values: pd.Series) -> pd.Series:
    arr = pd.to_numeric(values, errors="coerce").to_numpy(dtype=float)
    out = np.full(len(arr), np.nan, dtype=float)
    for i, current in enumerate(arr):
        if not np.isfinite(current):
            continue
        hist = arr[max(0, i - HISTORY_DAYS):i]
        hist = hist[np.isfinite(hist)]
        if len(hist) < MIN_HISTORY:
            continue
        out[i] = np.searchsorted(np.sort(hist), current, side="right") / len(hist)
    return pd.Series(out, index=values.index)


def calculate_instrument_metrics(prices: pd.DataFrame) -> pd.DataFrame:
    outputs = []
    for product, group in prices.groupby("product", sort=False):
        g = group.sort_values("date").copy()
        r = np.log(g["close"] / g["close"].shift(1))
        g["log_return"] = r
        for n in WINDOWS:
            movement = r.rolling(n, min_periods=n).sum()
            noise = r.rolling(n, min_periods=n).std(ddof=1) * math.sqrt(n)
            path = r.abs().rolling(n, min_periods=n).sum()
            start = g["close"].shift(n)
            amplitude = (g["high"].rolling(n, min_periods=n).max() - g["low"].rolling(n, min_periods=n).min()) / start
            g[f"signed_return_{n}"] = np.expm1(movement)
            g[f"snr_{n}"] = movement.abs() / noise.where(noise > 0)
            g[f"range_amplitude_{n}"] = amplitude
            g[f"path_efficiency_{n}"] = movement.abs() / path.where(path > 0)
        g["snr_rank_21"] = _past_rank(g["snr_21"])
        g["amplitude_rank_21"] = _past_rank(g["range_amplitude_21"])
        g["direction_21"] = np.select(
            [g["signed_return_21"] > 0, g["signed_return_21"] < 0],
            ["up", "down"], default="flat"
        )
        outputs.append(g)
    return pd.concat(outputs, ignore_index=True).sort_values(["date", "product"]).reset_index(drop=True)


def build_environment(metrics: pd.DataFrame, pool: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    joined = metrics.merge(pool, on=["date", "product"], how="left", validate="one_to_one")
    joined["eligible"] = joined["eligible"].eq(True)
    commodity = joined[(joined.get("asset_group", "commodity") == "commodity") & joined["eligible"]].copy()
    pool_sizes = pool.loc[pool["eligible"]].groupby("date")["product"].nunique().to_dict()
    rows = []
    quadrant_rows = []
    for date, day in commodity.groupby("date", sort=True):
        valid = day.dropna(subset=["snr_rank_21", "amplitude_rank_21", "signed_return_21"])
        # The denominator comes from the full date-specific eligible pool, not
        # only products that happened to have a price row on that date.
        active_count = int(pool_sizes.get(date, day["product"].nunique()))
        row = {"date": date, "active_pool_count": active_count, "valid_core_count": int(valid["product"].nunique()),
               "core_coverage": (len(valid) / active_count) if active_count else np.nan,
               "median_snr_21": valid["snr_21"].median(), "median_range_amplitude_21": valid["range_amplitude_21"].median(),
               "median_path_efficiency_21": valid["path_efficiency_21"].median(),
               "median_signed_return_21": valid["signed_return_21"].median()}
        for n in WINDOWS:
            ret = day[f"signed_return_{n}"].dropna()
            row[f"up_count_{n}"] = int((ret > 0).sum())
            row[f"down_count_{n}"] = int((ret < 0).sum())
            row[f"median_return_{n}"] = ret.median() if len(ret) else np.nan
        high_snr = valid["snr_rank_21"] >= 0.50
        high_amp = valid["amplitude_rank_21"] >= 0.50
        labels = np.select(
            [high_snr & high_amp, high_snr & ~high_amp, ~high_snr & high_amp, ~high_snr & ~high_amp],
            ["趋势清晰_振幅较大", "趋势清晰_振幅较小", "趋势不清_振幅较大", "趋势不清_振幅较小"], default="未分类"
        )
        valid = valid.copy()
        valid["quadrant"] = labels
        for quadrant, subset in valid.groupby("quadrant", sort=False):
            key = {
                "趋势清晰_振幅较大": "clear_large",
                "趋势清晰_振幅较小": "clear_small",
                "趋势不清_振幅较大": "noisy_large",
                "趋势不清_振幅较小": "quiet_unclear",
            }.get(quadrant, "unclassified")
            row[f"quadrant_{key}_count"] = int(subset["product"].nunique())
            row[f"quadrant_{key}_up"] = int((subset["signed_return_21"] > 0).sum())
            row[f"quadrant_{key}_down"] = int((subset["signed_return_21"] < 0).sum())
            quadrant_rows.extend({"date": date, "product": item.product, "quadrant": quadrant,
                                  "direction_21": item.direction_21,
                                  "snr_rank_21": item.snr_rank_21,
                                  "amplitude_rank_21": item.amplitude_rank_21,
                                  "signed_return_21": item.signed_return_21,
                                  "path_efficiency_21": item.path_efficiency_21}
                                 for item in subset.itertuples())
        rows.append(row)
    environment = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
    qproducts = pd.DataFrame(quadrant_rows)
    count_cols = [c for c in environment if c.startswith("quadrant_") and c.endswith(("_count", "_up", "_down"))]
    environment[count_cols] = environment[count_cols].fillna(0).astype(int)
    return environment, qproducts


def _json_value(value):
    if value is None or value is pd.NA:
        return None
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if pd.isna(value):
        return None
    return value


def _json_string(values: dict) -> str:
    clean = {str(key): _json_value(value) for key, value in values.items()}
    return json.dumps(clean, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def build_database(
    metrics_with_pool: pd.DataFrame,
    environment: pd.DataFrame,
    quadrants: pd.DataFrame,
    *,
    as_of_date: pd.Timestamp,
    upstream_vendor: list[str],
    upstream_dataset: list[str],
    adjustment_method: list[str],
) -> pd.DataFrame:
    """Convert detailed environment tables to the shared BUILD result contract."""
    built_at = datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")
    data_version = f"{SCHEMA_VERSION}:cta-cache:{pd.Timestamp(as_of_date):%Y%m%d}"
    rows = []

    def append_record(trade_date, target_id, result_type, result_value, payload):
        rows.append({
            "trade_date": pd.Timestamp(trade_date).strftime("%Y-%m-%d"),
            "build_id": BUILD_ID,
            "build_name": BUILD_NAME,
            "target_id": str(target_id),
            "result_type": result_type,
            "result_value": result_value,
            "result_json": _json_string(payload),
            "data_version": data_version,
            "update_time": built_at,
        })

    provenance = {
        "analysis_schema_version": SCHEMA_VERSION,
        "upstream_vendor": upstream_vendor,
        "upstream_dataset": upstream_dataset,
        "adjustment_method": adjustment_method,
    }
    for row in environment.to_dict("records"):
        payload = {key: value for key, value in row.items() if key != "date"}
        payload.update(provenance)
        append_record(row["date"], "ALL_COMMODITY", "market_environment", "measured", payload)

    if not quadrants.empty and quadrants.duplicated(["date", "product"]).any():
        raise ValueError("象限结果 date×product 存在重复键")
    quadrant_labels = (
        quadrants[["date", "product", "quadrant"]]
        if not quadrants.empty
        else pd.DataFrame(columns=["date", "product", "quadrant"])
    )
    product_rows = metrics_with_pool.merge(
        quadrant_labels, on=["date", "product"], how="left", validate="one_to_one"
    )
    detail_columns = [
        "asset_group", "eligible", "signed_return_5", "signed_return_10",
        "signed_return_21", "signed_return_63", "snr_21",
        "range_amplitude_21", "path_efficiency_21", "snr_rank_21",
        "amplitude_rank_21", "direction_21", "quadrant", "exchange",
        "course_product", "wind_product", "data_source", "dataset",
        "adjustment_method", "ohlc_close_in_range",
    ]
    detail_columns = [column for column in detail_columns if column in product_rows]
    quadrant_values = {
        "趋势清晰_振幅较大": "trend_clear_amplitude_large",
        "趋势清晰_振幅较小": "trend_clear_amplitude_small",
        "趋势不清_振幅较大": "trend_unclear_amplitude_large",
        "趋势不清_振幅较小": "trend_unclear_amplitude_small",
    }
    for row in product_rows[["date", "product", *detail_columns]].to_dict("records"):
        quadrant = row.get("quadrant")
        group = str(row.get("asset_group", "")).lower()
        if pd.notna(quadrant):
            result_value = quadrant_values.get(str(quadrant), "unclassified")
        elif group == "financial":
            result_value = "financial_instrument_separate"
        elif bool(row.get("eligible", False)):
            result_value = "insufficient_history"
        else:
            result_value = "outside_dynamic_pool"
        trade_date = row.pop("date")
        product = row.pop("product")
        payload = dict(row)
        payload.update(provenance)
        append_record(trade_date, product, "instrument_environment", result_value, payload)

    database = pd.DataFrame(rows, columns=DATABASE_COLUMNS)
    if database.empty:
        raise ValueError("标准 BUILD 结果为空")
    return database


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
