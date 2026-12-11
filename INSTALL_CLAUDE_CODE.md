# 安装与运行

本提交包包含开发版 BUILD 与只读生产版 PRODUCTION。请将两个 skill 文件夹并列安装，以保留 BUILD 的默认生产结果路径。

## 安装到 Claude Code

在本目录运行 PowerShell：

```powershell
New-Item -ItemType Directory -Force "$HOME\.claude\skills"
Copy-Item ".\skill-futures-trend-environment-build" "$HOME\.claude\skills\" -Recurse -Force
Copy-Item ".\skill-futures-trend-environment-production" "$HOME\.claude\skills\" -Recurse -Force
```

在 Claude Code 中可分别调用：

```text
/skill-futures-trend-environment-build
/skill-futures-trend-environment-production
```

## 运行依赖

- Python 3.10 或更高版本。
- 依赖：`numpy`、`pandas`、`fastparquet`。分别在两个 skill 目录执行 `python -m pip install -r requirements.txt`。
- 不需要 PandaData SDK 或账号凭据：BUILD 从用户指定的 PandaData 本地行情缓存读取，PRODUCTION 只读取提交包中的结果文件。
- 可选真实接口冒烟测试：若需验证本机 SDK 与 PandaData 连通性，在 BUILD 环境执行 `python -m pip install panda-data`，再设置 `PANDA_DATA_USERNAME`、`PANDA_DATA_PASSWORD`，然后运行 `python scripts/test.py --live-smoke`。测试在 `panda-data==0.0.14` 下已实跑通过；这项检查不刷新生产快照。

## 重建快照

只有在用户指定的本地 PandaData 行情缓存已更新时才重建。示例：

```powershell
$env:CTA_PLATFORM_ROOT = Read-Host "请输入本地行情缓存根目录"
python .\skill-futures-trend-environment-build\scripts\test.py
python .\skill-futures-trend-environment-build\scripts\build.py `
  --platform-root $env:CTA_PLATFORM_ROOT `
  --output-dir .\skill-futures-trend-environment-production
python .\skill-futures-trend-environment-build\scripts\validate.py `
  --snapshot .\skill-futures-trend-environment-production
```

## 查询生产结果

```powershell
python .\skill-futures-trend-environment-production\scripts\query.py latest
python .\skill-futures-trend-environment-production\scripts\query.py history --start-date 20260201 --end-date 20260831
python .\skill-futures-trend-environment-production\scripts\query.py instrument --symbol AU --date latest
```

生产版只读取 `database.parquet`，不重新拉数或重算。当前随包快照截至 2026-09-09；如果数据较当前日期超过5个自然日，查询会明确提示为最近可得历史状态。
