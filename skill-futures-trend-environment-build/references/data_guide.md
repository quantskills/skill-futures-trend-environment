# 本地数据契约

## 来源

上游来源：PandaData 商品期货后复权日线；本地落盘位置由用户指定的行情缓存根目录决定。默认读取：

- 主力连续行情：data_store/canonical/main_adjusted/year=*/下的 Parquet。
- 动态商品流动性池：data_store/derived/universe_v2/dynamic_pool_daily.parquet。

已核对行情 Parquet 的来源字段：`data_source=pandadata`、`dataset=futures_main_daily_post`、`adjustment_method=close_pcr`。对应 PandaData 接口为 `get_future_daily_post`。BUILD 从用户指定缓存读取行情，不在本步骤调用接口或重复下载；动态流动性池由同一数据缓存体系派生。若需刷新上游数据，应由数据接入层按当前 SDK 版本和接口签名更新缓存，再运行 BUILD。

## 必需字段

主力行情必须含 `date`、`product`、`asset_group`、`high`、`low`、`close`、`data_source`、`dataset`、`adjustment_method`。当前契约限定来源标记分别为 `pandadata`、`futures_main_daily_post`、`close_pcr`。日期、品种、分组和价格不允许为空；价格必须为有限正数，且 `high >= low`。每日处于动态池内的品种还要求 `high >= close >= low`。不在池内的历史低流动性记录如有收盘价越出日内高低范围，会保留数据质量标记，查询该品种时提示该限制，不参与商品整体环境统计。主键 `date × product` 必须唯一，任何重复都停止构建，不静默保留某一条。

动态池必须含 `date`、`product`、布尔型（或0/1）`eligible`；主键 `date × product` 必须唯一且关键字段不得为空。每日 `eligible=true` 的商品构成当天动态观察池。仅当日有价格且指标完整的品种进入当日有效读数分子，池内 eligible 商品总数作覆盖分母。

来源序列使用主力连续后复权口径。收益和相对振幅用于环境描述，不等于具体可成交合约收益。禁止跨品种前向填价、把缺失数据替换为零或混用不同复权口径。

## 日期与数据质量

每个文件先检查字段、价格有限且大于零、date × product 唯一。存在重复冲突、价格错误或关键文件缺失时停止。所有指标只使用当日及更早数据，历史百分位排除当前日。

当前本地快照截止日期由构建产物记录。查询时若距离当前日期超过5个自然日，应说明是最近可得历史状态，不称为实时行情。动态池的历史资格依据现存数据中的逐日 eligible 字段；不得用今天的资格反推过去。

## 覆盖限制

当前主力连续表的行业字段并非完整可用。不得用不完整示例映射声称覆盖整个商品市场。股指期货若在行情表中出现，仅能单品种补充，不参与商品动态池统计。
