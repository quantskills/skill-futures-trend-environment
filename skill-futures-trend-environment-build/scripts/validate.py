from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

VERSION = "0.2.0"
REQUIRED = ["database.parquet", "product_metrics.parquet", "environment_daily.parquet", "quadrant_products.parquet"]
DATABASE_COLUMNS = [
    "trade_date", "build_id", "build_name", "target_id", "result_type",
    "result_value", "result_json", "data_version", "update_time",
]


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def validate(root: Path) -> list[str]:
    errors = []
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        return ["缺少 manifest.json"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("analysis_schema_version") != VERSION:
        errors.append("manifest 方法版本错误")
    if manifest.get("upstream_vendor") != ["pandadata"]:
        errors.append("manifest 上游数据源不是已核验的 PandaData")
    if manifest.get("upstream_dataset") != ["futures_main_daily_post"]:
        errors.append("manifest 行情数据集与契约不一致")
    if manifest.get("adjustment_method") != ["close_pcr"]:
        errors.append("manifest 复权方式与契约不一致")
    for name in REQUIRED:
        path = root / name
        if not path.is_file():
            errors.append(f"缺少 {name}")
        elif manifest.get("files", {}).get(name) != digest(path):
            errors.append(f"{name} 哈希不匹配")
    if errors:
        return errors
    database = pd.read_parquet(root / REQUIRED[0], engine="fastparquet")
    product = pd.read_parquet(root / REQUIRED[1], engine="fastparquet")
    env = pd.read_parquet(root / REQUIRED[2], engine="fastparquet")
    q = pd.read_parquet(root / REQUIRED[3], engine="fastparquet")
    missing_columns = set(DATABASE_COLUMNS) - set(database.columns)
    if missing_columns:
        errors.append(f"database.parquet 缺少标准结果字段: {sorted(missing_columns)}")
    elif database.empty:
        errors.append("database.parquet 为空")
    else:
        if database.duplicated(["trade_date", "build_id", "target_id", "result_type"]).any():
            errors.append("database.parquet 主键重复")
        if database[DATABASE_COLUMNS].isna().any().any():
            errors.append("database.parquet 必需字段存在空值")
        for column in DATABASE_COLUMNS:
            if not database[column].map(lambda value: isinstance(value, str)).all():
                errors.append(f"database.parquet {column} 必须为字符串")
                break
        if not database["build_id"].eq("B-CTA-TREND-ENV-001").all():
            errors.append("database.parquet build_id 与 BUILD 契约不一致")
        try:
            pd.to_datetime(database["trade_date"], format="%Y-%m-%d", errors="raise")
            pd.to_datetime(database["update_time"], errors="raise", utc=True)
        except (TypeError, ValueError) as exc:
            errors.append(f"database.parquet 日期/更新时间无法解析: {exc}")
        try:
            for value in database["result_json"]:
                if not isinstance(json.loads(value), dict):
                    raise ValueError("result_json 必须是 JSON 对象")
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"database.parquet result_json 无法解析: {exc}")
        if set(database["result_type"].unique()) != {"market_environment", "instrument_environment"}:
            errors.append("database.parquet result_type 不符合 BUILD 结果类型契约")
        allowed_values = {
            "measured", "trend_clear_amplitude_large", "trend_clear_amplitude_small",
            "trend_unclear_amplitude_large", "trend_unclear_amplitude_small",
            "financial_instrument_separate", "outside_dynamic_pool", "insufficient_history",
        }
        if not set(database["result_value"].unique()).issubset(allowed_values):
            errors.append("database.parquet result_value 出现未定义枚举")
        if not database.loc[database["result_type"].eq("market_environment"), "result_value"].eq("measured").all():
            errors.append("整体环境 result_value 必须为 measured")
        if not set(database.loc[database["result_type"].eq("instrument_environment"), "result_value"].unique()).issubset(allowed_values - {"measured"}):
            errors.append("品种环境 result_value 出现未定义枚举")
        if not database.loc[database["result_type"].eq("market_environment"), "target_id"].eq("ALL_COMMODITY").all():
            errors.append("整体环境行的 target_id 必须为 ALL_COMMODITY")
    if int(manifest.get("database_rows", -1)) != len(database):
        errors.append("manifest database_rows 与 database.parquet 行数不一致")
    if env.empty or env.date.duplicated().any():
        errors.append("environment_daily 为空或日期不唯一")
    if product.duplicated(["date", "product"]).any():
        errors.append("product_metrics 日期×品种不唯一")
    if not q.empty and q.duplicated(["date", "product"]).any():
        errors.append("quadrant_products 日期×品种不唯一")
    for col in ["core_coverage"]:
        if col in env and not env[col].dropna().between(0, 1).all():
            errors.append(f"{col} 超出0到1")
    if not q.empty:
        counts = q.groupby("date").product.nunique()
        check = env.set_index("date")["valid_core_count"]
        common = counts.index.intersection(check.index)
        if not (counts.loc[common].astype(int) == check.loc[common].astype(int)).all():
            errors.append("象限品种行数与有效核心品种数无法对账")
    if manifest.get("as_of_date") != pd.Timestamp(env.date.max()).strftime("%Y-%m-%d"):
        errors.append("manifest 数据截止日期与环境表不一致")
    if len(database) != len(product) + len(env):
        errors.append("database.parquet 行数与整体/品种结果行数不一致")
    if int(database["result_type"].eq("market_environment").sum()) != len(env):
        errors.append("database.parquet 整体环境结果数与环境表不一致")
    if int(database["result_type"].eq("instrument_environment").sum()) != len(product):
        errors.append("database.parquet 品种环境结果数与指标表不一致")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="校验期货趋势环境快照文件、哈希和主键")
    parser.add_argument("--snapshot", required=True)
    args = parser.parse_args()
    root = Path(args.snapshot).expanduser().resolve()
    errors = validate(root)
    if errors:
        for error in errors:
            print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print(f"PASS: 版本、哈希、日期、主键和象限覆盖均一致；{root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
