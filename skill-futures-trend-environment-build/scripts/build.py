from __future__ import annotations

import argparse
import os
from datetime import date
from pathlib import Path

import pandas as pd

try:
    from .core import BUILD_ID, BUILD_NAME, CORE_WINDOW, SCHEMA_VERSION, build_database, build_environment, calculate_instrument_metrics, load_local_inputs, sha256, write_json
except ImportError:
    from core import BUILD_ID, BUILD_NAME, CORE_WINDOW, SCHEMA_VERSION, build_database, build_environment, calculate_instrument_metrics, load_local_inputs, sha256, write_json

HERE = Path(__file__).resolve().parents[1]
DEFAULT_PLATFORM = os.environ.get("CTA_PLATFORM_ROOT")
DEFAULT_OUTPUT = HERE.parent / "skill-futures-trend-environment-production"


def run(platform_root: str | Path | None = DEFAULT_PLATFORM, output_dir: str | Path = DEFAULT_OUTPUT) -> Path:
    """Build and publish one production snapshot from the configured local cache."""
    configured_root = platform_root or os.environ.get("CTA_PLATFORM_ROOT")
    if not configured_root:
        raise SystemExit(
            "请通过 --platform-root 或 CTA_PLATFORM_ROOT 指定本地 PandaData 行情缓存根目录"
        )
    platform = Path(configured_root).expanduser().resolve()
    output = Path(output_dir).expanduser().resolve()
    if not platform.is_dir():
        raise SystemExit(f"平台目录不存在: {platform}")
    prices, pool, price_files = load_local_inputs(platform)
    metrics = calculate_instrument_metrics(prices)
    metrics_with_pool = metrics.merge(pool, on=["date", "product"], how="left", validate="one_to_one")
    metrics_with_pool["eligible"] = metrics_with_pool["eligible"].eq(True)
    environment, quadrants = build_environment(metrics, pool)
    if environment.empty:
        raise SystemExit("动态池与行情没有可用交集；没有生成快照")
    latest = pd.Timestamp(environment["date"].max())
    upstream_vendor = sorted(prices["data_source"].dropna().astype(str).str.lower().unique().tolist())
    upstream_dataset = sorted(prices["dataset"].dropna().astype(str).unique().tolist())
    adjustment_method = sorted(prices["adjustment_method"].dropna().astype(str).unique().tolist())
    database = build_database(
        metrics_with_pool,
        environment,
        quadrants,
        as_of_date=latest,
        upstream_vendor=upstream_vendor,
        upstream_dataset=upstream_dataset,
        adjustment_method=adjustment_method,
    )
    snapshot_files = {
        "database.parquet": database,
        "product_metrics.parquet": metrics_with_pool,
        "environment_daily.parquet": environment,
        "quadrant_products.parquet": quadrants,
    }
    output.mkdir(parents=True, exist_ok=True)
    for name, frame in snapshot_files.items():
        frame.to_parquet(output / name, index=False, engine="fastparquet", compression="snappy")
    source_mtimes = [Path(f).stat().st_mtime for f in price_files]
    pool_source = platform / "data_store" / "derived" / "universe_v2" / "dynamic_pool_daily.parquet"
    input_files = [
        {
            "path": str(Path(path).resolve().relative_to(platform)),
            "sha256": sha256(Path(path)),
            "mtime_epoch": Path(path).stat().st_mtime,
        }
        for path in price_files
    ]
    input_files.append({
        "path": str(pool_source.resolve().relative_to(platform)),
        "sha256": sha256(pool_source),
        "mtime_epoch": pool_source.stat().st_mtime,
    })
    manifest = {
        "skill": "skill-futures-trend-environment",
        "analysis_schema_version": SCHEMA_VERSION,
        "build_id": BUILD_ID,
        "build_name": BUILD_NAME,
        "built_on": date.today().isoformat(),
        "as_of_date": latest.strftime("%Y-%m-%d"),
        "source": "行情上游为 PandaData；BUILD 从指定的本地行情缓存读取，不在本次运行中调用 SDK 或下载数据",
        "upstream_vendor": upstream_vendor,
        "upstream_dataset": upstream_dataset,
        "upstream_method": "get_future_daily_post（根据本地 futures_main_daily_post 数据集标识；本次 BUILD 未直接调用）",
        "adjustment_method": adjustment_method,
        "dynamic_pool_source": "data_store/derived/universe_v2/dynamic_pool_daily.parquet",
        "data_downloaded_by_skill": False,
        "source_file_count": len(price_files),
        "input_file_count": len(input_files),
        "source_latest_file_mtime_epoch": max(source_mtimes) if source_mtimes else None,
        "input_files": input_files,
        "price_rows": int(len(prices)),
        "product_metric_rows": int(len(metrics_with_pool)),
        "environment_rows": int(len(environment)),
        "database_rows": int(len(database)),
        "database_contract": {
            "file": "database.parquet",
            "primary_key": ["trade_date", "build_id", "target_id", "result_type"],
            "required_columns": list(database.columns),
        },
        "core_window_days": CORE_WINDOW,
        "exploratory_threshold": "各品种自身过去最多756个有效观测的中位数；至少252个历史观测；不代表策略收益门槛",
        "formulas": {
            "trend_signal_to_noise": "abs(窗口累计对数收益)/(日对数收益标准差*sqrt(窗口交易日数))",
            "range_amplitude": "(窗口最高价-窗口最低价)/窗口起点收盘价",
            "direction": "窗口累计收益正负单独报告",
            "path_efficiency_auxiliary": "abs(累计对数收益)/窗口每日对数收益绝对值之和",
        },
        "sector_mapping": "本地主力行情的行业映射不完整时不输出全市场板块比例",
        "files": {},
    }
    for name in snapshot_files:
        manifest["files"][name] = sha256(output / name)
    write_json(output / "manifest.json", manifest)
    print(f"快照完成: {output}")
    print(f"数据截止: {latest:%Y-%m-%d}；商品环境日数: {len(environment)}；指标品种行数: {len(metrics_with_pool)}")
    print("数据来自已验证的 PandaData 本地缓存；本脚本未调用 API，也未下载数据。")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description="使用指定的 PandaData 本地行情缓存构建趋势环境快照")
    parser.add_argument("--platform-root", default=DEFAULT_PLATFORM, help="本地行情缓存根目录；也可由 CTA_PLATFORM_ROOT 指定")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT), help="production 快照目录")
    args = parser.parse_args()
    run(args.platform_root, args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
