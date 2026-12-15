# 2026 逐站回测

在预测页选择策略和口径，或调用 GET /api/forecasts/backtest?strategy=balanced&mode=reconstructed。
策略可以是 stable、balanced、aggressive。逐站明细请使用返回的 roundDetails；
/reviews 只提供严格回测缓存和真实推荐记录，不混入另外两种口径。

| mode | 使用的历史信息 | 全季验证库上的目标站 / 样本 |
| --- | --- | --- |
| strict（接口默认） | 锁阵前在本地采集到的 final | R13、R15 / 65 |
| archive | 锁阵前已提交的公开积分和末价 | R12–23 / 392 |
| reconstructed（演示版默认） | 此前各站的最终结果，允许事后补采和修订 | R2–23 / 722 |

只有上站有记录且本站能结算的同一资产才进入评估。R1 缺本年度上站输入，不用零分替代。
R12、R15、R19、R20 各有一处参赛人选变化。不能据此还原实际锁阵名单或交易收益。
公开存档缺少原始旧价，不展示价格方向和命中率。全年模拟的方向以官方单轮变化衡量，重定价不等于可交易收益。
不同口径样本不同，不能直接以误差高低判定哪个预测模型更优。实际展示随本地最终结果覆盖而变化。

## 公开档案

[来源](https://github.com/mzafram2001/f1-fantasy)。
[固定版本数据](../../backend/app/seed/2026_public_archive.json) 每行对应上游 data/2026/round_NN.json，
包含 commit、提交时间 published、文件时间 generated、原始字节 SHA256 和姓名到 [当站积分, 末价×10] 的映射。
例如 [R13 的 R14 锁阵前版本](https://github.com/mzafram2001/f1-fantasy/blob/29230105ea043d031557520d12a066a188196bf3/data/2026/round_13.json)。
可用 gh api repos/mzafram2001/f1-fantasy/contents/data/2026/round_NN.json?ref=COMMIT
并指定 Accept: application/vnd.github.raw+json 读取原文件。核对摘要时不要改变行尾。

R1–11 固定在 R12 锁阵前的同一提交，之后逐站选下一站锁阵前的提交。
取文件生成时间（按 UTC）和 Git 提交时间中较晚者，必须严格早于目标站锁阵。
Git 提交时间不是本地抓取时间，也不是独立的上线时间证明。
R12、R13 排除 HAD / Red Bull Racing 与 LAW / Racing Bulls 两个失效席位，
保留 LAW / Red Bull Racing。其余零分记录不因分数剔除。
2026 全季验证库中逐项核对了 22 × 33 条记录的姓名、积分与末价。输入来自独立档案，
不改写数据库中的采集时间。原始许可如下：

MIT License

Copyright (c) 2026 Miguel Zafra

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
