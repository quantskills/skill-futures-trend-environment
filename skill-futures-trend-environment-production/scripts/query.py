from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

SCHEMA_VERSION = "0.2.0"
ROOT = Path(__file__).resolve().parents[1]
DATABASE_COLUMNS = [
    "trade_date", "build_id", "build_name", "target_id", "result_type",
    "result_value", "result_json", "data_version", "update_time",
]
QUADRANTS = {
    "trend_clear_amplitude_large": "趋势清晰_振幅较大",
    "trend_clear_amplitude_small": "趋势清晰_振幅较小",
    "trend_unclear_amplitude_large": "趋势不清_振幅较大",
    "trend_unclear_amplitude_small": "趋势不清_振幅较小",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_snapshot(root: Path):
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        raise RuntimeError("快照不存在；请先用 BUILD skill 从本地平台数据构建。")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("analysis_schema_version") != SCHEMA_VERSION:
        raise RuntimeError("方法版本与快照不一致，停止查询。")
    if manifest.get("upstream_vendor") != ["pandadata"] or manifest.get("upstream_dataset") != ["futures_main_daily_post"]:
        raise RuntimeError("快照数据来源与已核验的 PandaData 数据契约不一致。")
    if manifest.get("adjustment_method") != ["close_pcr"]:
        raise RuntimeError("快照复权口径与已核验的数据契约不一致。")
    database_path = root / "database.parquet"
    if not database_path.is_file() or manifest.get("files", {}).get("database.parquet") != sha256(database_path):
        raise RuntimeError("database.parquet 缺失或哈希校验失败。")
    database = pd.read_parquet(database_path, engine="fastparquet")
    missing = set(DATABASE_COLUMNS) - set(database.columns)
    if missing:
        raise RuntimeError(f"database.parquet 缺少标准结果字段: {sorted(missing)}")
    if database[DATABASE_COLUMNS].isna().any().any():
        raise RuntimeError("database.parquet 标准字段存在空值。")
    if not all(database[column].map(lambda value: isinstance(value, str)).all() for column in DATABASE_COLUMNS):
        raise RuntimeError("database.parquet 标准字段必须全部为字符串。")
    if database.duplicated(["trade_date", "build_id", "target_id", "result_type"]).any():
        raise RuntimeError("database.parquet 主键重复。")
    if not database["build_id"].eq("B-CTA-TREND-ENV-001").all():
        raise RuntimeError("database.parquet build_id 与契约不一致。")
    if set(database["result_type"].unique()) != {"market_environment", "instrument_environment"}:
        raise RuntimeError("database.parquet result_type 不符合契约。")
    try:
        pd.to_datetime(database["trade_date"], format="%Y-%m-%d", errors="raise")
        pd.to_datetime(database["update_time"], errors="raise", utc=True)
    except (TypeError, ValueError) as exc:
        raise RuntimeError(f"database.parquet 日期或更新时间无法解析: {exc}") from exc
    try:
        payloads = [json.loads(value) for value in database["result_json"]]
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"database.parquet result_json 无法解析: {exc}") from exc
    if any(not isinstance(payload, dict) for payload in payloads):
        raise RuntimeError("database.parquet result_json 必须是 JSON 对象。")
    database = database.copy()
    database["_payload"] = payloads
    database["date"] = pd.to_datetime(database["trade_date"], errors="raise")
    market_rows = database[database["result_type"].eq("market_environment")]
    product_rows = database[database["result_type"].eq("instrument_environment")]
    env = pd.DataFrame([
        {"date": trade_date, **payload}
        for trade_date, payload in zip(market_rows["date"], market_rows["_payload"])
    ])
    product_records = []
    for trade_date, target_id, payload_value in zip(
        product_rows["date"], product_rows["target_id"], product_rows["_payload"]
    ):
        payload = {"date": trade_date, "product": target_id, **payload_value}
        if payload.get("quadrant") not in QUADRANTS.values():
            payload["quadrant"] = None
        product_records.append(payload)
    product = pd.DataFrame(product_records)
    product["date"] = pd.to_datetime(product["date"])
    if "eligible" in product:
        product["eligible"] = product["eligible"].fillna(False).astype(bool)
    quadrant = product[product["quadrant"].notna()].copy()
    if env.empty or env["date"].duplicated().any():
        raise RuntimeError("市场环境数据为空或日期重复。")
    if product.duplicated(["date", "product"]).any():
        raise RuntimeError("品种指标存在重复的日期-品种。")
    if manifest.get("as_of_date") != env["date"].max().strftime("%Y-%m-%d"):
        raise RuntimeError("快照截止日期与市场环境结果不一致。")
    return manifest, product, env, quadrant


def pct(value):
    return "—" if pd.isna(value) else f"{float(value) * 100:.1f}%"


def return_pct(value):
    return "—" if pd.isna(value) else f"{float(value) * 100:+.1f}%"


def freshness(as_of):
    age = (datetime.now(ZoneInfo("Asia/Shanghai")).date() - pd.Timestamp(as_of).date()).days
    return age


def weekly_rows(env: pd.DataFrame, count: int = 8) -> pd.DataFrame:
    x = env.sort_values("date").copy()
    x["week"] = x["date"].dt.to_period("W-FRI")
    return x.groupby("week", sort=True).tail(1).tail(count)


def render_latest(manifest, products, env, quadrants):
    row = env.sort_values("date").iloc[-1]
    dt = pd.Timestamp(row["date"])
    age = freshness(dt)
    q = quadrants[quadrants["date"].eq(dt)]
    names = {
        "趋势清晰_振幅较大": "趋势较清晰、区间振幅较大",
        "趋势清晰_振幅较小": "趋势较清晰、区间振幅较小",
        "趋势不清_振幅较大": "趋势不够清晰、区间振幅较大",
        "趋势不清_振幅较小": "趋势不够清晰、区间振幅较小",
    }
    out = [
        f"数据日期：{dt:%Y-%m-%d}（距今 {age} 个日历日）",
        f"覆盖：动态流动性池 {int(row['valid_core_count'])}/{int(row['active_pool_count'])} 个品种有完整核心读数。",
        "核心环境：按21个交易日的试运行口径，观察趋势信噪比 × 区间振幅；不输出单一好坏分数。",
    ]
    if age > 5:
        out.append("注意：本地快照超过5个日历日，以下是最近可得历史截面，不代表当前实时环境。")
    out.extend(["", "四象限分布（以各品种自身历史中位数暂作分界，属于研究口径，不是策略收益阈值）："])
    for label in names:
        part = q[q["quadrant"].eq(label)]
        n = int(len(part))
        up = int((part["direction_21"] == "up").sum()) if n else 0
        down = int((part["direction_21"] == "down").sum()) if n else 0
        out.append(f"- {names[label]}：{n} 个；其中近21日上涨 {up} 个、下跌 {down} 个。")
    out.extend([
        "", "方向与时间变化：",
        f"- 近5/10/21/63个交易日上涨品种数：{int(row['up_count_5'])}/{int(row['up_count_10'])}/{int(row['up_count_21'])}/{int(row['up_count_63'])}。",
        "- 下表按周展示状态变化；短周期先转向不等于中期趋势已确认。",
        "", "最近周度环境轨迹：",
        "| 日期 | 有效品种 | 近5日上涨 | 近21日上涨 | 清晰且大振幅 | 不清晰且大振幅 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ])
    for r in weekly_rows(env).itertuples():
        out.append(f"| {pd.Timestamp(r.date):%Y-%m-%d} | {int(r.valid_core_count)}/{int(r.active_pool_count)} | {int(r.up_count_5)} | {int(r.up_count_21)} | {int(r.quadrant_clear_large_count)} | {int(r.quadrant_noisy_large_count)} |")
    out.extend(["", "重点商品（先给整体，再看主要品种）："])
    current_products = products[products["date"].eq(dt)]
    for symbol in ["AU", "SC", "CU"]:
        item = current_products[current_products["product"].eq(symbol)]
        if not item.empty:
            r = item.iloc[-1]
            pool_note = "动态池内" if bool(r.get("eligible", False)) else "不在当日商品动态池"
            out.append(f"- {symbol}：近21日 {return_pct(r.get('signed_return_21'))}；{pool_note}。")
    indexes = current_products[current_products["product"].isin(["IF", "IH", "IC", "IM"])]
    if not indexes.empty:
        out.append("- 股指期货单列观察，不并入商品整体广度。")
        for _, r in indexes.iterrows():
            out.append(f"  - {r['product']}：近21日 {return_pct(r.get('signed_return_21'))}。")
    out.extend([
        "", "回撤解释边界：若用户提供了具体回撤时段，比较该时段的市场状态与策略方向/品种暴露。环境只能说明回撤是否与市场结构相符，不能单独证明策略失效或完成业绩归因。",
    ])
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description="只读查询期货趋势策略市场环境")
    parser.add_argument("--data-dir", default=str(ROOT), help="production快照目录")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("latest", help="查询最近可得环境截面")
    hist = sub.add_parser("history", help="查看日期区间周度变化")
    hist.add_argument("--start-date", required=True)
    hist.add_argument("--end-date", required=True)
    inst = sub.add_parser("instrument", help="查看单一品种，不作交易推荐")
    inst.add_argument("--symbol", required=True)
    inst.add_argument("--date", default="latest")
    args = parser.parse_args()
    manifest, products, env, quadrants = load_snapshot(Path(args.data_dir).expanduser().resolve())
    if args.command == "latest":
        print(render_latest(manifest, products, env, quadrants))
        return 0
    if args.command == "history":
        start, end = pd.to_datetime(args.start_date), pd.to_datetime(args.end_date)
        if start > end:
            raise SystemExit("start-date 不能晚于 end-date")
        selected = weekly_rows(env[(env.date >= start) & (env.date <= end)], count=500)
        cols = ["date", "active_pool_count", "valid_core_count", "up_count_5", "up_count_21", "quadrant_clear_large_count", "quadrant_noisy_large_count", "quadrant_quiet_unclear_count"]
        print(selected[cols].to_string(index=False))
        return 0
    symbol_rows = products[products["product"].eq(args.symbol.upper())]
    if args.date.lower() == "latest":
        if symbol_rows.empty:
            raise SystemExit(f"没有 {args.symbol.upper()} 的指标记录")
        date_value = pd.to_datetime(symbol_rows.date.max())
        selected = symbol_rows[symbol_rows.date.eq(date_value)]
    else:
        date_value = pd.to_datetime(args.date)
        selected = symbol_rows[symbol_rows.date.eq(date_value)]
    if selected.empty:
        raise SystemExit(f"{date_value:%Y-%m-%d} 没有 {args.symbol.upper()} 的指标记录")
    cols = [c for c in ["date", "product", "asset_group", "eligible", "signed_return_5", "signed_return_10", "signed_return_21", "signed_return_63", "snr_21", "range_amplitude_21", "path_efficiency_21", "snr_rank_21", "amplitude_rank_21", "ohlc_close_in_range"] if c in selected]
    print(selected[cols].to_string(index=False))
    latest = selected.iloc[-1]
    age = freshness(latest["date"])
    if age > 5:
        print(f"数据新鲜度提示：该品种最后可得记录距今 {age} 个日历日；以下为历史读数。")
    if str(latest.get("asset_group", "")).lower() == "financial":
        print("说明：股指期货作为单品种补充，不进入商品动态池整体统计。")
    elif not bool(latest.get("eligible", False)):
        print("提示：该品种不在该日商品动态流动性池内；单品种读数仅供参考，并应考虑流动性较低。")
    if pd.notna(latest.get("ohlc_close_in_range")) and not bool(latest.get("ohlc_close_in_range")):
        print("数据质量提示：该日收盘价超出日内 high/low 范围，相关区间振幅可能失真；不应作为可靠环境证据。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
