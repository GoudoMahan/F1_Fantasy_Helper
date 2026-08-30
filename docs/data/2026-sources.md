# 2026 数据来源

## 官方 Fantasy 快照

- 资产历史使用 `https://fantasy.formula1.com/feeds/drivers/{round}_en.json`，Round 1–13 已于 2026-08-30 验证可访问。
- 每个快照必须同时包含 22 位车手和 11 支车队，并通过名称唯一、价格区间和选择率区间检查后才会标准化入库。
- Round 1–12 含官方当轮积分与累计积分；Round 13 是意大利站赛前快照，当轮积分为 0。
- 接口内容按原文保存，标准化记录保留来源 URL、获取时间和 `verified_public` 置信等级。

## 赛历与比赛结果

- 赛历：[Formula 1 2026 官方赛历](https://www.formula1.com/en/racing/2026)
- 比赛结果索引：[Formula 1 2026 官方结果](https://www.formula1.com/en/results/2026/races)

截至 2026-08-30，官方结果索引包含澳大利亚至荷兰共 12 场已完赛比赛；意大利为下一场比赛。完整赛历保存在 `2026_events.json`，日期与名称以官方页面和官方公开 API 为准。

排位、Sprint、发车位和正赛分类来自官方结果页面。系统保留原始 HTML，并把可以由公开分类确认的得分项与官方 Fantasy 当轮总分对账；无法仅凭分类确认的超车、最快圈、DOTD、进站等部分记录为 `unresolved_official_components`，不会伪造分项。

## 可重复导入

在 `backend` 目录运行：

```powershell
..\.venv\Scripts\python.exe -m app.seed.import_2026 --validate
..\.venv\Scripts\python.exe -m app.seed.import_2026 --through-round 13
..\.venv\Scripts\python.exe -m app.seed.import_results_2026 --through-round 12
```

相同官方响应会按内容哈希复用；抓取失败、格式变化或记录不完整时不会覆盖已有完整快照。
