# 查询结果解释

上游行情来自 PandaData 的 `futures_main_daily_post`（接口名 `get_future_daily_post`），经本地行情缓存构建。PRODUCTION 只读取快照，不调用接口；PandaData SDK 版本变化不影响已发布快照查询。

## 生产结果数据契约

生产查询只读取 `database.parquet`。每行必须包含 `trade_date`、`build_id`、`build_name`、`target_id`、`result_type`、`result_value`、`result_json`、`data_version`、`update_time`；主键是 `trade_date + build_id + target_id + result_type`。`result_json` 必须是有效 JSON 对象。`result_type=market_environment` 表示商品整体环境，`result_type=instrument_environment` 表示单个品种；`target_id=ALL_COMMODITY` 为商品总体，其他标的为品种代码。发现字段缺失、JSON 解析错误、重复主键或哈希不匹配时必须停止并报告。

- 数据截止日、动态池覆盖、快照新鲜度：取自本地快照，不是实时行情保证。
- 趋势信噪比：窗口净位移相对日常波动的突出程度；不含方向。
- 区间振幅：窗口最高价与最低价之差相对窗口起点价格；表示价格活动大小，不含方向。
- 四象限：按品种自身此前历史中位数暂分高低；报告是相对环境描述，不是收益预测。
- 方向广度：独立报告上涨和下跌品种数。
- 周度轨迹：用于观察状态转换、延续或短期反抽；短周期方向变化不能单独确认为趋势。
- 路径效率：作为辅助解释指标，不与趋势信噪比并列成额外核心轴。
- “环境背景吻合”不等于业绩因果归因。实际归因至少要结合策略/基金收益区间与风险暴露。
