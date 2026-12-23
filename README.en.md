[简体中文](README.md) | English

> **LiangShuYuan (量枢院) Community Contribution** · Contributor: **Stephen_** · Program: Cohort 3 (LSY-03) (`TS-LSY03-003`)  
> [LiangShuYuan](https://lsy.quant789.com/) is an AI quantitative research co-creation community in the PandaAI ecosystem (independent of and not subordinate to QuantSkills). Full community showcase: [quantskills/LiangShuYuan](https://github.com/quantskills/LiangShuYuan).

# CTA Futures Trend Environment Regime Skill

A market-regime diagnostic skill split into a build package (`skill-futures-trend-environment-build/`) and a read-only production query package (`skill-futures-trend-environment-production/`). From local PandaData futures caches and dynamic liquidity pools, it computes trend signal-to-noise ratio, range amplitude, directional breadth, and regime shifts without generating trade signals.

## Key Highlights

- Quantifies futures CTA trend friendliness via trend SNR, amplitude, and cross-commodity directional breadth.
- Cleanly separates snapshot construction/validation (`*-build/scripts/`) from read-only snapshot consumption (`*-production/`).
- Includes methodology, data guide, output schema references, and automated validation tests.

## Entrypoint & Repository Layout

- **Canonical Declaration**: [`SKILL.md`](SKILL.md)
- **Primary Chinese Documentation**: [`README.md`](README.md)

### Sub-module Entrypoints

- [`skill-futures-trend-environment-build/SKILL.md`](skill-futures-trend-environment-build/SKILL.md)
- [`skill-futures-trend-environment-production/SKILL.md`](skill-futures-trend-environment-production/SKILL.md)

### Top-Level Files & Directories

- `skill-futures-trend-environment-build/`
- `skill-futures-trend-environment-production/`
- `.gitignore`
- `INSTALL_CLAUDE_CODE.md`
- `LICENSE`
- `README.en.md`
- `README.md`
- `SKILL.md`

## Multi-Runtime Compatibility

| Runtime | Entrypoint | Notes |
|---|---|---|
| Claude Code | `SKILL.md` | Load the root declaration and inspect local docs/scripts |
| Codex | `SKILL.md` | Use root declaration and scripts for reproducible execution |
| Cursor | `SKILL.md` | Reference root declaration alongside repository workflows |
| Hermes | `SKILL.md` | Portable root declaration with explicit risk boundaries |
| OpenClaw | `SKILL.md` | Invoked by declared catalog category and workflow stage |

## Quant Risk & Methodological Boundaries

- **Data Source**: Local PandaData futures daily market cache and dynamic liquidity pool files supplied by the user (`*-build/references/data_guide.md`).
- **Assumptions**: Continuous/dominant futures contract series and liquidity filters accurately reflect the tradable Chinese commodity/financial futures universe.
- **Parameters**: Trend lookback windows, liquidity pool selection rules, SNR/breadth aggregation horizons, and regime thresholds.
- **Limitations**: Does not download live market data or emit buy/sell signals; lagging regime indicators can shift abruptly during macro shocks.
- **Risk Boundary**: Regime diagnostics describe historical/current trend structure for research monitoring only and do not guarantee future CTA profitability.

## Community Project Status & Disclaimer

- **Research & Education Only**: This repository is published strictly for quantitative research and education. It **does not constitute investment advice**, a solicitation, or a guarantee of future returns.
- **Community Project**: This is an independent community contribution from LiangShuYuan member **Stephen_** to the QuantSkills catalog (`maintainer_type: community`, `validation_level: listed`). It does not claim official QuantSkills verification or endorsement.
- **Third-Party Data**: Any external data accessed via PandaData or public sources remains subject to the respective provider's terms of use.

## License

This repository is licensed under the [GNU General Public License v3.0 only (GPL-3.0-only)](LICENSE).
