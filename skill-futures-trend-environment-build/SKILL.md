---
name: skill-futures-trend-environment-build
description: 构建或更新期货趋势策略环境快照时使用。读取指定的 PandaData 本地行情缓存及动态流动性池，计算趋势信噪比、区间振幅、方向广度和时间变化；不下载行情、不输出交易建议。
metadata:
  short-description: 构建期货趋势环境
  tags: [quant, build, development, futures]
---

# 期货趋势策略环境 BUILD

为运行双均线、通道突破、趋势动量等中低频趋势策略的人，生成可追溯的商品市场环境快照。重点回答：趋势机会是否广泛、走势是否清晰、区间活动是否充足，以及近期环境如何变化。

## 数据与运行

读取用户指定的 PandaData 本地行情缓存，不在本 BUILD 中重复调用 API 或下载：主力连续日线位于 `data_store/canonical/main_adjusted`，动态流动性池位于 `data_store/derived/universe_v2/dynamic_pool_daily.parquet`。数据契约见 references/data_guide.md。

通过环境变量 `CTA_PLATFORM_ROOT` 或命令参数 `--platform-root` 指定本地行情缓存根目录；本 skill 不包含任何固定机器路径。

运行：

    python scripts/build.py --platform-root "<本地行情缓存根目录>" --output-dir "../skill-futures-trend-environment-production"

也可从 BUILD 目录调用 `from scripts.build import run`，传入 `platform_root` 与 `output_dir`；该函数返回生成目录路径。

上游日线来自 PandaData，并由本地行情缓存保存。本 BUILD 直接使用该缓存，避免重复下载；因此本地模式不依赖 panda_data SDK 版本。若数据文件缺失、来源标记不符、字段不兼容、重复键或价格非法，立即停止；不以零值、旧数据或手工数字补齐。构建后可运行以下快照完整性校验：

    python scripts/test.py
    python scripts/validate.py --snapshot "../skill-futures-trend-environment-production"

如需核对本机 PandaData SDK 和真实行情接口，可运行 `python scripts/test.py --live-smoke`。该检查只读取 AU 后复权行情并验证指标计算，不发布或修改生产快照；需要设置 `PANDA_DATA_USERNAME`、`PANDA_DATA_PASSWORD` 并安装兼容版本的 `panda-data`。

## 方法与输出

计算规则见 references/methodology.md；文件及字段契约见 references/output_schema.md。核心为趋势信噪比 × 区间振幅，方向、覆盖面和路径连续性作为辅助读数。当前21日窗口和历史中位数分界是可运行的试验口径，不是经过策略收益验证的参数。

解释市场环境与策略回撤时，先给环境是否与回撤时段相符，再结合策略/基金实际方向与品种暴露。没有收益或持仓信息时，不作收益归因；不声称环境证明了策略有效或失效。股指期货单独观察，不混入商品整体广度。行业映射不完整时不报全市场板块结论。

## 标准 BUILD 结果

BUILD 将通用结果契约写入同级 PRODUCTION 的 `database.parquet`：每行包含 `trade_date`、`build_id`、`build_name`、`target_id`、`result_type`、`result_value`、`result_json`、`data_version`、`update_time`。主键为 `trade_date + build_id + target_id + result_type`。`result_json` 是可解析 JSON 对象。其他按日期展开的 Parquet 是研究明细与校验副本；生产查询以 `database.parquet` 为唯一运行输入。
