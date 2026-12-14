# 2026 F1 Fantasy 策略研究 · 12 月 14 日

本轮优先解决两个问题。赛前涨价判断是否有可检验的依据？现有积分模型比简单均值好多少？结论仅适用于本次本地数据和项目赛历，尚未改动线上或本地推荐逻辑。

## 给选阵容的人

得分与涨价分开看。R4 Lawson 拿到 −12 分，价格仍涨 0.6M。R5 Albon 看涨却拿到 −8 分并跌 0.6M。即使方向猜对，也不能据此判断转会划算。先比较新旧阵容预计得分差减净罚分，再看涨价是否足以解锁下一轮目标组合。R17 的三倍方案承担 20 分罚分，换人和倍率合计需要多拿 **超过 20 分** 才能胜过不扣分方案，尚未计入未来使用芯片的机会成本。

## 视频样本

依据本地字幕和学习目录进行主题筛查，未逐帧核对视频。按 BV 去重，R15 使用字幕补充。[入门课](https://www.bilibili.com/video/BV1C4421U7ei) 发布于 2024 年，仅作概念参考。下表含整理者提出的验证问题，不能全部归为作者原话。0 代表此次未编码可计数的价格判断。

| 来源 | 研究主题 | 判断数 |
|---|---|---:|
| [R2](https://www.bilibili.com/video/BV1nPwWzREnQ) | 三倍加成给 Russell，比较低价席跌幅 | 3 |
| [R3](https://www.bilibili.com/video/BV1qaXgBdEcZ) | Lawson 与 Bearman 的预算增长预期 | 5 |
| [R4](https://www.bilibili.com/video/BV1xKREBYEef) | 接受额外扣分的换人是否值得 | 3 |
| [R5](https://www.bilibili.com/video/BV1ySGq6mE2E) | 罚退追位和价格方向可能冲突 | 5 |
| [R6](https://www.bilibili.com/video/BV1SBEJ6XEPN) | 摩纳哥使用 Limitless 的机会成本 | 4 |
| [R7](https://www.bilibili.com/video/BV1ucJN62EGR) | 复盘 Limitless，低价席的下行空间 | 2 |
| [R8](https://www.bilibili.com/video/BV1qp7s6LEvy) | 3M 地板与低价席占位成本 | 5 |
| [R9](https://www.bilibili.com/video/BV1KuMA6VEDM) | Hamilton 双倍，额外转会的分数门槛 | 2 |
| [R10](https://www.bilibili.com/video/BV1zUKA6ZEvA) | 队尾发车的追位收益与退赛风险 | 0 |
| [R11](https://www.bilibili.com/video/BV15Q3u6UEeJ) | Leclerc 与 Lindblad 涨价判断 | 2 |
| [R12](https://www.bilibili.com/video/BV1KH816DE8n) | 四个高价席的预算取舍、Norris 双倍 | 0 |
| [R13](https://www.bilibili.com/video/BV1eKbj6LESH) | Bearman 跌幅与低价替代 | 3 |
| [R14](https://www.bilibili.com/video/BV1Z6YR6uEy8) | Leclerc 去留与跨阵容分散 | 3 |
| [R15](https://www.bilibili.com/video/BV1A6h26nENN) | 用掉上轮保留的转会，换走 Leclerc | 2 |
| [R16](https://www.bilibili.com/video/BV1m3HY68ETW) | 罚退与预算约束，站名按项目轮次对齐 | 1 |
| [R17](https://www.bilibili.com/video/BV1k5pv6FE3y) | 三倍加成伴随 20 分换人扣分 | 1 |
| [R18](https://www.bilibili.com/video/BV1CvHu6dEhC) | Leclerc 和 Hülkenberg 的价格预期 | 2 |
| [R19](https://www.bilibili.com/video/BV1wdxH6vEvA) | 低价车手完赛条件，停止公开完整阵容 | 0 |
| [R20](https://www.bilibili.com/video/BV1644p6TEQ9) | 罚退追位与实际超车要分开 | 3 |
| [R21](https://www.bilibili.com/video/BV1R3yhz3EZJ) | 法拉利去留，Piastri 罚退后的价值 | 2 |
| [R22](https://www.bilibili.com/video/BV1LW13zxE4P) | 只剩两轮，涨价能否改变末站可买组合 | 0 |
| [R23](https://www.bilibili.com/video/BV1W7CAz6ENM) | 领先 26 分的自述，末站高价席和预算 | 0 |

[calls.csv](calls.csv) 按轮次和车手各记一次，1 / 0 / −1 表示涨 / 平 / 跌，空白表示无模型输出。手选字幕中有方向的表达，包括“可能”，不将单纯选入视为看涨。别称按语境推断，如熊人对应 Bearman、可乐瓶对应 Colapinto、头哥对应 Alonso。条件不明和指代不明的段落未强行计分。R16 笔记标题与项目赛历有出入，仅按轮次匹配。

- 48 条中方向相符 40 条，同样本沿用上一轮方向为 31 条。R11 以后有模型对照的 19 条中视频相符 18 条，沿用上一轮为 13 条，均衡模型为 9 条。视频、模型的信息时点不相同。
- 按笔记发布日期视为北京时间日期，与项目 lock_at 转北京时间比较。仅 R4、R5 明确在锁定日前，命中 4/8。R7 晚于锁定日，其他样本同日缺时分。未独立核实上传时间与实际官方锁定时间。
- 提取没有预先注册，且研究中已可见部分结果。作者谈论的车手有选择性，字幕有识别错误。以上是回顾性核对，不能用于宣称玩家胜率。缺少完整阵容、预算和换人历史，未估算玩家赛季净得分。

## 涨跌规律

[rounds.csv](rounds.csv) 含每轮每项资产的最终积分、价格和来源涨跌额（M），以及模型可用时的均衡预测。探索指标 previous2_pts_per_M = 前两轮积分均值 ÷ 上轮价格。要求同一资产连续出现三轮且两次价格衔接均正确。后者用到本轮收盘信息，仅作事后数据质量过滤，不能直接模拟部署。

按 R3–14 与 R15–23 分段观察。前段车手指标低于 1 时仅 23/140 上涨，达到 1 时 100/120 上涨。后段对应 13/106 和 73/85。用 1 作简单分界，达到时预测涨，否则预测跌，持平算错。

| R15–23 | 两站均分 / 价格 | 沿用上轮涨跌 |
|---|---:|---:|
| 车手 | 148/191 | 141/191 |
| 车队 | 73/99 | 85/99 |
| 合计 | 221/290 | 226/290 |

阈值来自探索，没有独立盲测。车队暂保留上一轮方向作基线。车手值得继续测试持平区间和价格下限。两类资产不宜共用这条规则。没有推导出官方公式。

## 积分回测

沿用项目 399aed6 的 rolling_backtest 与输入构造，R11–23 共 423 项。均衡模型 MAE 为 14.41 分，平均预测减实际为 −5.01 分，P10–P90 覆盖 73.05%。相同模型输入序列末尾最多三项的均值 MAE 为 14.99，末项为 21.91。稳健和激进策略 MAE 分别为 15.33 和 13.98。策略选择仍应按阵容净收益评估。

关键局限：R17–23 全部 226 个样本的输入轮次最晚为 R15。历史补采发生在锁定后，不能把补采时间改成赛前时间。输入序列可能有赛前零分或较早版本，与最终积分不完全相同。model_latest_input 为模型所用最新轮次，model_last3_mean 使用相同输入序列，只有 1–2 项时取可用均值。该回测不能代表每周及时刷新的表现。下一步分别报告真实时点回放和使用前轮最终成绩的模拟，禁止混合评价。

## 数据来源及例外

- 项目内置 2026 赛历，Fantasy 公开 [R19 样例](https://fantasy.formula1.com/feeds/drivers/19_en.json) 和项目官方赛果适配器。本地副本 backend/data/research-20261214.db，不纳入版本管理。原库保留不动。23 轮各 33 项最终资产、22 条正赛记录，3,536 行积分拆解。条数检查不能证明所有积分项正确。排位 R1/R14 为 19/20 条，冲刺排位 R2/R4/R5 为 21/21/20 条，原因待核。
- 首次副本闭环 run 6 失败，随后在独立进程中补跑失败步骤。SQLite 临时排序改用内存后复盘成功。R19 Ryo Hirakawa 的 SelectedPercentage 为空，仅在副本解析时以 0 占位，原始响应保留。该值未知，禁止用于选用率统计。R20–23 仅将赛果 Rafael Camara 匹配到同名带重音的 Rafael Câmara。均未永久修改程序，副本运行历史保留失败状态，系统通知脚本也曾失败。
- feed_delta_M 来自 Value − OldPlayerValue。R19 Hirakawa 和 R20 Câmara 首次出现的 +6.0M 是零旧价差，不代表投资收益。Lawson R12、R15 的来源旧价与前站末价不一致。以上记录保留原始差额，连续性筛选排除断点。不计算跨替补交易收益。
- 后续优先处理空选用率、名字映射、复盘查询与数据时效；再按锁定时点记录新一季的判断与基线。跨轮预算、Chip 和追分策略需收集实际转会、初始持仓、罚分及倍率后再验证。
