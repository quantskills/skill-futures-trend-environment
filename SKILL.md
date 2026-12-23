---
name: skill-futures-trend-environment
description: Compute and query low-frequency CTA futures trend-environment snapshots measuring trend signal-to-noise ratio, range amplitude, directional breadth, and regime evolution from local PandaData caches. Use when diagnosing whether futures markets favor trend-following CTA.
quantSkills:
  schema_version: "2.0.0"
  organization: quantskills
  organization_url: https://github.com/quantskills
  repository: skill-futures-trend-environment
  repository_url: https://github.com/quantskills/skill-futures-trend-environment
  project_type: skill
  license: GPL-3.0-only
  maintainer: LiangShuYuan / Stephen_
  catalog:
    category: "04"
    subcategory: 04.market-regime
  workflow:
    primary_stage: monitoring
    workflow_stages:
    - feature-engineering
    - monitoring
    - reporting
  tags:
  - futures
  - cta
  - trend-regime
  - market-environment
  - signal-to-noise
  requires: []
  summary_zh: 基于本地期货行情缓存与动态流动性池计算 CTA 趋势信噪比、区间振幅与方向广度，刻画期货趋势环境状态。
  summary_en: Computes low-frequency CTA futures trend-environment metrics including trend SNR, range amplitude, and directional breadth from local caches.
  status: active
  validation_level: listed
  maintainer_type: community
  platforms:
  - cursor
  - claude-code
  - codex
  - hermes
  - openclaw
  interface:
    mode: natural-language
---

# CTA低频趋势跟踪策略环境skill (`skill-futures-trend-environment`)

> **量枢院（LiangShuYuan）社区共创项目** · 期次：`LSY-03` · 任务编号：`TS-LSY03-003` · 成员作者：**Stephen_**

## 定位与适用场景

- **中文简介**：基于本地期货行情缓存与动态流动性池计算 CTA 趋势信噪比、区间振幅与方向广度，刻画期货趋势环境状态。
- **English Summary**: Computes low-frequency CTA futures trend-environment metrics including trend SNR, range amplitude, and directional breadth from local caches.
- **触发与适用场景**：Compute and query low-frequency CTA futures trend-environment snapshots measuring trend signal-to-noise ratio, range amplitude, directional breadth, and regime evolution from local PandaData caches. Use when diagnosing whether futures markets favor trend-following CTA.

## 仓库入口与结构

本仓库包含以下子模块/执行说明，运行时请以本根目录声明为统一入口并按需加载对应子说明：

- [`skill-futures-trend-environment-build/SKILL.md`](skill-futures-trend-environment-build/SKILL.md)
- [`skill-futures-trend-environment-production/SKILL.md`](skill-futures-trend-environment-production/SKILL.md)

核心文档与证据入口：

- [`README.md`](README.md)
- [`README.en.md`](README.en.md)

主要目录：`skill-futures-trend-environment-build/`、`skill-futures-trend-environment-production/`

## 多端运行时兼容（5 Runtimes）

| 运行时 | 加载入口 | 说明 |
|---|---|---|
| Claude Code | 根目录 `SKILL.md` | 直接读取声明、仓库文档与脚本目录 |
| Codex | 根目录 `SKILL.md` | 作为规范入口指导任务执行与复现 |
| Cursor | 根目录 `SKILL.md` | 结合仓库规则与脚本运行研究流程 |
| Hermes | 根目录 `SKILL.md` | 便携加载并遵守下方风险边界约束 |
| OpenClaw | 根目录 `SKILL.md` | 按声明的分类与工作流阶段调用 |

## 风险边界、社区声明与开源协议

- **数据来源（Data Source）**：Local PandaData futures daily market cache and dynamic liquidity pool files supplied by the user (`*-build/references/data_guide.md`).
- **核心假设（Assumptions）**：Continuous/dominant futures contract series and liquidity filters accurately reflect the tradable Chinese commodity/financial futures universe.
- **关键参数（Parameters）**：Trend lookback windows, liquidity pool selection rules, SNR/breadth aggregation horizons, and regime thresholds.
- **适用限制（Limitations）**：Does not download live market data or emit buy/sell signals; lagging regime indicators can shift abruptly during macro shocks.
- **风险边界（Risk Boundary）**：Regime diagnostics describe historical/current trend structure for research monitoring only and do not guarantee future CTA profitability.
- **研究与教育用途 / 非投资建议**：本项目仅用于量化研究与教育学习，**不构成任何投资建议**、交易推荐或收益承诺；历史回测与样本分析不代表未来表现。
- **社区项目声明**：本项目为量枢院（PandaAI 生态下的 AI 量化研究共创社区，非 QuantSkills 下属机构）成员 **Stephen_** 贡献的 QuantSkills 社区项目（Community Project），未宣称获得 QuantSkills 官方认证或背书。
- **开源协议**：[GNU GPL-3.0-only](LICENSE)
