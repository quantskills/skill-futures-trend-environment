<!-- LIANGSHUYUAN:BADGE:START -->
<div align="center">

[![量枢院](https://img.shields.io/static/v1?label=%E9%87%8F%E6%9E%A2%E9%99%A2&message=Quant+Pivot+Academy&color=0f172a&style=for-the-badge)](https://lsy.quant789.com/)
[![期次](https://img.shields.io/static/v1?label=%E6%9C%9F%E6%AC%A1&message=%E9%87%8F%E6%9E%A2%E9%99%A2%E4%B8%89%E6%9C%9F&color=0e6ba8&style=for-the-badge)](https://github.com/quantskills/LiangShuYuan)
[![成员](https://img.shields.io/static/v1?label=%E9%87%8F%E6%9E%A2%E9%99%A2%E6%88%90%E5%91%98&message=Stephen_&color=d97706&style=for-the-badge)](https://lsy.quant789.com/honors)

**🏛️ 量枢院（Quant Pivot Academy）共创成果** · **量枢院三期（2026年8月）** · 编号 `TS-LSY03-003` · 作者：**Stephen_**

量枢院是 PandaAI 生态中的 AI 量化研究共建社区 · [🏛️ 量枢院官网](https://lsy.quant789.com/) · [🏆 公开荣誉榜](https://lsy.quant789.com/honors) · [📚 全部往期成果](https://github.com/quantskills/LiangShuYuan) · [🌐 三平台策略展厅](https://quantskills.github.io/LiangShuYuan/)

</div>

---
<!-- LIANGSHUYUAN:BADGE:END -->

简体中文 | [English](README.en.md)

# CTA低频趋势跟踪策略环境skill

> 量枢院共创成果（编号：`TS-LSY03-003` · 作者：**Stephen_**）。

## 入口与说明

- [`skill-futures-trend-environment-build/SKILL.md`](./skill-futures-trend-environment-build/SKILL.md)
- [`skill-futures-trend-environment-production/SKILL.md`](./skill-futures-trend-environment-production/SKILL.md)

## 免责声明

仅用于量化研究与方法验证，不构成任何投资建议。

## 风险边界、社区声明与开源协议

- **数据来源**：Local PandaData futures daily market cache and dynamic liquidity pool files supplied by the user (`*-build/references/data_guide.md`).
- **核心假设**：Continuous/dominant futures contract series and liquidity filters accurately reflect the tradable Chinese commodity/financial futures universe.
- **关键参数**：Trend lookback windows, liquidity pool selection rules, SNR/breadth aggregation horizons, and regime thresholds.
- **适用限制**：Does not download live market data or emit buy/sell signals; lagging regime indicators can shift abruptly during macro shocks.
- **风险边界**：Regime diagnostics describe historical/current trend structure for research monitoring only and do not guarantee future CTA profitability.
- **非投资建议声明**：本仓库内容仅用于量化研究与教育学习，**不构成任何投资建议**、交易要约或收益承诺；历史回测与样本研究不代表未来表现。
- **社区项目状态**：本项目由量枢院（PandaAI 生态下的 AI 量化研究共创社区，非 QuantSkills 下属机构）成员 **Stephen_** 共创贡献，属于 QuantSkills 社区项目（Community Project），未宣称获得 QuantSkills 官方认证或背书。
- **开源协议**：本项目采用 [GNU GPL-3.0-only](LICENSE) 开源协议。
