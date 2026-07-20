# 2026 数据来源

## 官方 Fantasy 快照

- 资产历史使用 `https://fantasy.formula1.com/feeds/drivers/{round}_en.json`，Round 1–11 均于 2026-07-20 验证可访问。
- 每个快照必须同时包含 22 位车手和 11 支车队，并通过名称唯一、价格区间和选择率区间检查后才会标准化入库。
- Round 1–10 含官方当轮积分与累计积分；Round 11 是匈牙利站赛前快照，当轮积分为 0。
- 接口内容按原文保存，标准化记录保留来源 URL、获取时间和 `verified_public` 置信等级。

## 赛历与比赛结果

- 赛历：[Formula 1 2026 官方赛历](https://www.formula1.com/en/racing/2026)
- 比赛结果索引：[Formula 1 2026 官方结果](https://www.formula1.com/en/results/2026/races)

截至 2026-07-20，官方结果索引包含澳大利亚至比利时共 10 场已完赛比赛；匈牙利为下一场比赛。历史回填清单中的轮次名称、日期与状态以这两个官方页面为准。

## 可重复导入

在 `backend` 目录运行：

```powershell
..\.venv\Scripts\python.exe -m app.seed.import_2026 --validate
..\.venv\Scripts\python.exe -m app.seed.import_2026 --through-round 11
```

相同官方响应会按内容哈希复用；抓取失败、格式变化或记录不完整时不会覆盖已有完整快照。
