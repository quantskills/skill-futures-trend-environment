---
name: skill-futures-trend-environment-production
description: 查询商品期货中低频趋势跟踪环境、趋势与振幅四象限、近期环境变化，或评估CTA策略/CTA-FOF回撤是否与市场环境吻合时使用。只读已验证本地快照，不下载行情、不提供交易建议。
metadata:
  short-description: 查询期货趋势环境
  tags: [quant, build, production, futures]
---

# 期货趋势策略环境 PRODUCTION

生产版查询随包提供的环境结果：`database.parquet` 保存结果，`manifest.json` 记录数据来源、方法版本和数据日期，供查询前核对。生产版不重新获取行情或计算指标；文件缺失或检查失败时停止并说明原因。快照超过5个自然日时，说明为最近可得历史状态，不称为实时环境。

## 查询

    python scripts/query.py latest
    python scripts/query.py history --start-date 20260201 --end-date 20260831
    python scripts/query.py instrument --symbol AU --date latest

如 `database.parquet` 不存在或校验失败，停止并说明需要由 sibling BUILD skill 重新构建；不得依赖开发侧重算、用手工印象或旧数字冒充当前状态。研究明细 Parquet 不是生产查询的必需输入。

## 回答顺序

1. 先说明数据日期、覆盖及新鲜度。快照超过5个自然日时，称“最近可得历史截面”，不称实时环境。
2. 先用一句话说明趋势信噪比 × 区间振幅的整体结构和是否有近期回撤时段。
3. 展示四象限品种数，并分开报告上涨/下跌方向；然后展示周度状态变化，说明短期转向与中期确认的区别。
4. 整体商品优先，之后重点提及 AU、SC、CU；用户点名品种时聚焦该品种。IF/IH/IC/IM 单列，不并入商品统计。
5. 默认回答“环境背景是否吻合”；没有策略或基金净值、持仓暴露时，不计算归因比例，不断言市场环境导致亏损或策略未失效。
6. 自营策略解释信号方向、品种暴露和反转滞后；FOF 解释共同市场暴露与基金间分化。不给买卖、仓位或配置建议。

环境状态用于描述市场，不代表所有趋势 CTA 有相同收益。下跌趋势可能对多头不利、对能做空的趋势策略有利。指标窗口及历史中位数分界是原型口径，不是已验证策略阈值。板块映射不完整时披露限制，不作全市场板块结论。
