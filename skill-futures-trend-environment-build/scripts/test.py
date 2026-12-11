from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from core import (
    DATABASE_COLUMNS,
    build_database,
    build_environment,
    calculate_instrument_metrics,
    load_local_inputs,
)


def test_metric_and_standard_output_contract() -> None:
    n = 330
    dates = pd.bdate_range("2024-01-02", periods=n)
    t = np.arange(n, dtype=float)
    close = 100.0 * np.exp(0.0005 * t + 0.025 * np.sin(t / 8.0) + 0.004 * np.sin(t / 2.7))
    prices = pd.DataFrame(
        {
            "date": dates,
            "product": "TEST",
            "asset_group": "commodity",
            "high": close * 1.01,
            "low": close * 0.99,
            "close": close,
            "ohlc_close_in_range": True,
            "data_source": "pandadata",
            "dataset": "futures_main_daily_post",
            "adjustment_method": "close_pcr",
        }
    )
    pool = pd.DataFrame({"date": dates, "product": "TEST", "eligible": True})
    metrics = calculate_instrument_metrics(prices)
    environment, quadrants = build_environment(metrics, pool)
    metrics_with_pool = metrics.merge(pool, on=["date", "product"], how="left", validate="one_to_one")
    metrics_with_pool["eligible"] = metrics_with_pool["eligible"].astype(bool)
    database = build_database(
        metrics_with_pool,
        environment,
        quadrants,
        as_of_date=pd.Timestamp(environment["date"].max()),
        upstream_vendor=["pandadata"],
        upstream_dataset=["futures_main_daily_post"],
        adjustment_method=["close_pcr"],
    )
    assert list(database.columns) == DATABASE_COLUMNS
    assert not database.duplicated(["trade_date", "build_id", "target_id", "result_type"]).any()
    assert set(database["result_type"]) == {"market_environment", "instrument_environment"}
    assert all(isinstance(json.loads(value), dict) for value in database["result_json"])
    assert database["trade_date"].str.fullmatch(r"\d{4}-\d{2}-\d{2}").all()


def test_duplicate_source_keys_fail_closed() -> None:
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        price_dir = root / "data_store" / "canonical" / "main_adjusted" / "year=2026"
        price_dir.mkdir(parents=True)
        duplicate_prices = pd.DataFrame(
            {
                "date": ["2026-01-02", "2026-01-02"],
                "product": ["AU", "AU"],
                "asset_group": ["commodity", "commodity"],
                "high": [101.0, 101.0],
                "low": [99.0, 99.0],
                "close": [100.0, 100.0],
                "data_source": ["pandadata", "pandadata"],
                "dataset": ["futures_main_daily_post", "futures_main_daily_post"],
                "adjustment_method": ["close_pcr", "close_pcr"],
            }
        )
        duplicate_prices.to_parquet(price_dir / "prices.parquet", engine="fastparquet", index=False)
        try:
            load_local_inputs(root)
        except ValueError as exc:
            assert "重复键" in str(exc)
        else:
            raise AssertionError("重复的 date×product 来源行必须阻止构建")


def test_live_pandadata_smoke() -> None:
    """Small, read-only SDK check; it does not publish or modify a snapshot."""
    username = os.getenv("PANDA_DATA_USERNAME")
    password = os.getenv("PANDA_DATA_PASSWORD")
    if not username or not password:
        raise RuntimeError(
            "真实接口冒烟测试需要环境变量 PANDA_DATA_USERNAME 和 PANDA_DATA_PASSWORD"
        )

    try:
        import panda_data
        from importlib.metadata import version
    except ImportError as exc:
        raise RuntimeError("未安装 panda-data；离线测试不受影响") from exc

    panda_data.init_token(username=username, password=password)
    end = pd.Timestamp.now().normalize()
    start = end - pd.Timedelta(days=90)
    raw = panda_data.get_future_daily_post(
        underlying_symbol="AU",
        start_date=start.strftime("%Y%m%d"),
        end_date=end.strftime("%Y%m%d"),
        method="close_pcr",
        fields=["underlying_symbol", "high", "low", "close", "method"],
    )
    if raw.empty:
        raise AssertionError("PandaData 未返回 AU 后复权行情")

    required = {"date", "underlying_symbol", "high", "low", "close", "method"}
    missing = required.difference(raw.columns)
    if missing:
        raise AssertionError(f"PandaData 返回字段缺失: {sorted(missing)}")
    if not raw["method"].astype(str).eq("close_pcr").all():
        raise AssertionError("PandaData 返回的复权方法与 close_pcr 不一致")

    prices = raw.rename(columns={"underlying_symbol": "product"})[
        ["date", "product", "high", "low", "close"]
    ].copy()
    prices["date"] = pd.to_datetime(
        prices["date"].astype(str), format="%Y%m%d", errors="raise"
    )
    for column in ["high", "low", "close"]:
        prices[column] = pd.to_numeric(prices[column], errors="raise")
    if prices.duplicated(["date", "product"]).any():
        raise AssertionError("PandaData 返回重复 date×product 行")
    if (prices[["high", "low", "close"]] <= 0).any().any():
        raise AssertionError("PandaData 返回非正价格")

    metrics = calculate_instrument_metrics(prices)
    computable = metrics.dropna(subset=["snr_21", "range_amplitude_21"])
    if computable.empty:
        raise AssertionError("真实行情未能进入趋势与振幅指标计算")

    sdk_version = version("panda-data")
    latest = pd.Timestamp(prices["date"].max()).strftime("%Y-%m-%d")
    print(
        "PandaData 真实数据冒烟测试通过: "
        f"sdk={sdk_version}, product=AU, rows={len(prices)}, "
        f"latest={latest}, computed_rows={len(computable)}"
    )


if __name__ == "__main__":
    test_metric_and_standard_output_contract()
    test_duplicate_source_keys_fail_closed()
    print("全部离线测试通过")
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live-smoke",
        action="store_true",
        help="通过当前 PandaData SDK 查询 AU 后复权日线并检查真实行情指标计算",
    )
    if parser.parse_args().live_smoke:
        test_live_pandadata_smoke()
