# F1 Fantasy Helper

一个在本机运行的 F1 Fantasy 数据分析与组队助手。项目将逐站保存车手、车队的积分与价格快照，解释规则计分，分析趋势，并为下一站给出带不确定区间的预测和阵容建议。

完整的安装、自动更新、推荐生成和复盘说明见 [用户指南](docs/USER_GUIDE.md)。

## 当前进度

- 已实现总览、资产列表、单项趋势、横向对比、数据中心、下一站预测、个人阵容和规则页面。
- 当前本机主数据库已保存 2026 Round 1–15 的 22 位车手与 11 支车队官方 Fantasy 快照；Round 1–14 为最终积分，Round 15 为阿塞拜疆站赛前价格。
- 当前本机主数据库已保存 Round 1–14 的官方排位、Sprint、发车位和正赛结果，并将可计算分项与官方 Fantasy 轮次总分对账。
- 已提供逐站积分/价格变化、近三站均值与波动、每百万积分效率等指标。
- 已实现带固定随机种子的区间预测，以及稳健、均衡、激进三种合法阵容推荐。
- 预测版本会保存模型、随机种子和输入快照，可重复生成并自动复用相同版本；滚动回测严格排除目标站及锁定时间后的数据。
- 预测页已提供“逐站复盘”：模型回测按轮次展示 MAE、偏差、区间覆盖和价格方向；真实推荐只展示用户主动生成并保存的阵容。
- 相同预测、预算和锁定/排除条件会复用同一推荐记录；赛果完整后按保存的 7 个资产计算普通实际总分。
- 系统只复盘用户当时主动生成并保存的推荐阵容，不会用历史重算结果回填或伪造记录。
- 每站保存官方队伍锁定时刻；普通周末按排位赛开始、Sprint 周末按 Sprint 开始计算，并在 Data Center 显示 UTC 时间。
- 当前站锁定后，预测页会自动选择下一场尚未锁定的赛事；历史预测仍保留用于复盘。
- 阵容区间使用联合 Monte Carlo 模拟，保留同一比赛环境对多项资产的共同冲击，不再简单相加单项分位数。
- 最多可保存三套本地阵容，可维护免费转会、Boost 与 Chip 状态，并给出转会、Boost 和附理由的 Chip 建议。
- 已接入官方固定 JSON 数据源与受限本地 JSON 导入；刷新前会检查数量、名称、价格和选择率。

## 首次安装

需要 Python 3.11、Node.js 20 或更高版本。以下首次初始化和历史导入命令只能在 Git 主检出目录运行，不要在 `.worktrees` 下执行，以免写入工作树自己的数据库。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".\backend[dev]"
Set-Location frontend
npm install
Set-Location ..\e2e
npm install
Set-Location ..

Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m app.seed.import_2026
..\.venv\Scripts\python.exe -m app.seed.import_results_2026 --through-round 12
Set-Location ..
```

## 启动

在项目根目录运行：

```powershell
.\scripts\start.ps1
```

脚本会先将规范数据库升级到当前结构，迁移成功后再等待前后端就绪并打开 `http://127.0.0.1:5173`。从 Git 工作树启动时，规范数据库仍是主检出目录的 `backend/data/f1_fantasy.db`。在启动脚本所在的终端按 `Ctrl+C` 即可停止两个服务。

## 数据刷新

后端提供 `POST /api/ingestion/refresh`。`source` 只能选择 `fantasy_public` 或 `manual_json`，不接受任意网址。手工文件应放入 `backend/imports/`，并以相对于该目录的文件名提交；越出该目录的路径会被拒绝。

抓取失败时不修改现有数据；格式错误或记录不完整时只保存原始内容供排查，不会写入资产快照。相同完整数据重复刷新时会复用已有快照。

数据中心会显示 23 站的 Fantasy 快照、比赛结果和评分拆解覆盖情况。页面中的更新按钮只会出现在已加入官方来源白名单的轮次；更新失败不会覆盖已有成功数据。
每站还会显示最近一次刷新尝试。若新响应未通过解析或完整性校验，页面标记“被拒绝，旧数据保留”，便于发现上游结构变化，同时继续使用最后一份有效快照。

若要重新校验或回填官方历史，请先回到 Git 主检出目录，再在 `backend` 目录运行：

```powershell
..\.venv\Scripts\python.exe -m app.seed.import_2026 --validate
..\.venv\Scripts\python.exe -m app.seed.import_2026
..\.venv\Scripts\python.exe -m app.seed.import_results_2026 --through-round 12
```

Fantasy 来源白名单集中在 `backend/app/seed/2026_backfill_manifest.json`，完整赛历集中在 `backend/app/seed/2026_events.json`。赛季推进时先核验并更新来源清单，再从数据中心刷新对应轮次。

## Windows 定时赛季执行

Windows Task Scheduler 可以在当前用户已登录的会话中每两小时执行一次赛季循环；不需要启动常驻的 FastAPI 服务或浏览器。它固定使用项目的 `.venv\Scripts\python.exe`，并在 `backend` 作为工作目录运行：

```powershell
# 仅预览，不注册系统任务
.\scripts\install-season-task.ps1 -Season 2026 -WhatIf

# 确认后注册；重复执行会更新同一个任务
.\scripts\install-season-task.ps1 -Season 2026

# 仅预览移除操作 / 实际移除
.\scripts\uninstall-season-task.ps1 -Season 2026 -WhatIf
.\scripts\uninstall-season-task.ps1 -Season 2026
```

任务名固定为 `F1FantasyHelper-Season-2026`，只接受 `-Season 2026`。安装脚本会先检查绝对项目路径、`backend` 目录、虚拟环境 Python 和数据库；从 Git 工作树安装时显式使用主检出目录的规范数据库，也可用 `-DatabasePath` 覆盖。任务以当前用户的 `InteractiveToken`、`Limited` 权限运行，不保存账号密码，也不请求提权。隐藏的 PowerShell 包装器调用统一的 `run-season-cycle.ps1`；该脚本先迁移同一数据库，成功后才运行赛季闭环。迁移失败不会继续刷新，并按启动异常发送通知。

可用以下命令检查状态、立即触发和查看最近一次结果：

```powershell
Get-ScheduledTask -TaskName "F1FantasyHelper-Season-2026"
Start-ScheduledTask -TaskName "F1FantasyHelper-Season-2026"
Get-ScheduledTaskInfo -TaskName "F1FantasyHelper-Season-2026"

.\scripts\run-season-cycle.ps1 -Season 2026 -DryRun
.\scripts\run-season-cycle.ps1 -Season 2026 -Trigger manual
```

网页中的 Data Center 会显示每次运行和六个步骤的状态、轮次、重试次数及安全化错误摘要。若任务没有运行，先检查 `LastTaskResult`、项目路径和 `.venv\Scripts\python.exe`；若状态是“等待”，表示官方数据尚未完整发布，下一次两小时调度会继续处理。任务使用交互式登录令牌，因此用户注销期间不会显示 Toast；重新登录后 `StartWhenAvailable` 会补跑错过的计划。

终态业务失败由 CLI 尝试发送一次 Windows Toast（退出码 1）；启动或配置异常由包装器通知（退出码 2），避免同一失败重复通知。等待数据发布、正常完成及已有任务运行均返回 0，不发送失败通知。通知使用原生 WinRT 脚本 `scripts\notify-season-failure.ps1`，不依赖额外模块，消息以 XML 文本节点写入。Toast 只能在该用户登录的交互会话中显示；系统通知设置可能影响横幅显示。

## 预测与阵容建议

- 预测使用近期状态、赛季基准和策略偏好，输出期望值、中位数、80% 模拟区间、负分/上行概率与解释因子。
- 组队器严格检查 5 位车手、2 支车队、预算、锁定和排除条件，返回三套经过二次合法性复核的方案。
- 价格方向是启发式概率估计；由于官方未公开价格变化公式，不应视为确定结论。
- 预测页可保存当前版本，并显示历史样本数、MAE、偏差和 80% 区间覆盖率；正式赛果写入后会自动生成预测复盘记录。
- “模型回测”是锁定前数据的历史重算；“真实推荐”只复盘本工具实际保存的推荐，两类证据在页面中分开显示。
- 真实推荐赛果未齐时显示“等待赛果”；完成后显示普通实际总分和资产贡献，明确不计 Boost、Chip 与转会罚分。
- Chip 建议仅用于决策辅助，应用不会替用户在 F1 Fantasy 官方页面提交阵容或 Chip。
- 当前模型是可复现的基准版本，不包含天气、练习赛长跑或赛道级历史特征。后续模型可在 `backend/app/forecasting/` 独立迭代，前端接口无需随之重写。

## 验证

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m pytest -v
..\.venv\Scripts\python.exe -m ruff check app tests
..\.venv\Scripts\python.exe -m alembic check

Set-Location ..\frontend
npm test -- --run
npm run typecheck
npm run build
npm audit

Set-Location ..\e2e
npm test
```

端到端测试使用本机 Microsoft Edge，运行时自动启动并停止前后端服务；测试创建的本地验收阵容会在 `finally` 清理。

## 数据与隐私边界

- 服务默认只监听本机地址 `127.0.0.1`。
- 原始网页快照与标准化赛季记录分开保存，数据来源和抓取时间可追溯。
- 个人阵容由用户手动录入；不会读取或保存 F1 账号密码、Cookie 或访问令牌。
- 已登录账号的只读同步属于可选第二阶段，必须在操作当次由用户明确授权，并与公开数据采集隔离；当前版本不启用该能力。
- 所有个人阵容只保存在本机 SQLite 数据库中，最多三套，可随时删除。
- 不复制 Formula 1 官方图片、车手照片或页面样式。

详细设计与实施计划位于 `docs/superpowers/`，官方来源审计记录位于 `docs/data/2026-sources.md`，当前模型基线与替换门槛位于 `docs/model/2026-baseline.md`。
