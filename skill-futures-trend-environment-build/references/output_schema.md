# 标准输出契约与快照文件

快照位于 production 目录，方法版本为0.2.0。主生产结果 `database.parquet` 遵守 BUILD 通用数据契约：

| 字段 | 类型 | 含义 |
|---|---|---|
| `trade_date` | string | 结果所属交易日，`YYYY-MM-DD` |
| `build_id` | string | 固定为 `B-CTA-TREND-ENV-001` |
| `build_name` | string | 固定为 `期货趋势策略环境` |
| `target_id` | string | `ALL_COMMODITY` 汇总行，或商品/股指品种代码 |
| `result_type` | string | `market_environment` 或 `instrument_environment` |
| `result_value` | string | 状态枚举，见下文 |
| `result_json` | string | 可解析 JSON 对象，保存本行全部指标和来源上下文 |
| `data_version` | string | 方法版本与行情快照日期，例如 `0.2.0:cta-cache:20260909` |
| `update_time` | string | 构建时间，ISO 8601 并含上海时区偏移 |

主键为 `trade_date + build_id + target_id + result_type`；必需字段不得为空。

`market_environment` 汇总行的 `result_value` 固定为 `measured`。`instrument_environment` 行可能为 `trend_clear_amplitude_large`、`trend_clear_amplitude_small`、`trend_unclear_amplitude_large`、`trend_unclear_amplitude_small`、`financial_instrument_separate`、`outside_dynamic_pool` 或 `insufficient_history`。商品方向、数值读数、池内资格和分位数均在 `result_json` 中。

汇总行 JSON 包含有效覆盖、上涨/下跌广度、各象限计数和核心指标中位数。品种行 JSON 包含品种分组、动态池资格、5/10/21/63日累计收益、21日核心读数与历史分位、方向、象限及 OHLC 质量标记。空数值编码为 JSON `null`，绝不编码为字符串或非标准的 `NaN`。

其余明细文件由 `database.parquet` 同次生成，用于研究复核与对账；生产查询只读取 `database.parquet`：

- product_metrics.parquet：date × product 级滚动收益、趋势信噪比、区间振幅、方向效率、动态池资格。
- environment_daily.parquet：商品动态池逐日的有效覆盖、各观察窗口涨跌广度及四象限人数。
- quadrant_products.parquet：date × eligible product 的21日象限、方向和路径效率。
- manifest.json：数据截止日、方法口径、行数、上游 vendor/dataset/API 名称、复权方式与所有 Parquet 的 SHA-256。PandaData SDK 仅在本次离线缓存构建之外才可能需要；本 production 快照不依赖 SDK。

查询前必须核对 manifest 版本和文件哈希。空值代表历史窗口/历史参考不足，不可替换成零。快照不包含策略收益，也不代表回测、交易建议或完整行业归因。
