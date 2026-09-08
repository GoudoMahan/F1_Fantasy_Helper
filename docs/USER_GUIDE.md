# F1 Fantasy Helper 使用说明

本工具在 Windows 本机保存公开比赛数据、预测版本和你主动生成的推荐阵容。它不会登录 F1 Fantasy，也不会替你提交阵容。

## 1. 首次安装

运行应用需要 Python 3.11、Node.js 20 或更高版本；只有执行 Playwright E2E 验收时才需要 Microsoft Edge。以下命令均在项目根目录执行：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".\backend[dev]"

Set-Location frontend
npm ci
Set-Location ..\e2e
npm ci
Set-Location ..

Set-Location backend
..\.venv\Scripts\alembic.exe upgrade head
..\.venv\Scripts\python.exe -m app.seed.import_2026
..\.venv\Scripts\python.exe -m app.seed.import_results_2026 --through-round 12
Set-Location ..
```

再次拉取代码后，通常只需重新执行 `alembic upgrade head`。`backend/pyproject.toml` 变化时重新执行 `pip install`；`frontend/package-lock.json` 或 `e2e/package-lock.json` 变化时在对应目录重新执行 `npm ci`。

## 2. 启动与停止

在项目根目录运行：

```powershell
.\scripts\start.ps1
```

脚本会启动本机后端和前端，并打开 `http://127.0.0.1:5173`。在该 PowerShell 窗口按 `Ctrl+C` 会停止两个服务。

## 3. 更新一轮数据

网页的“数据中心”可运行完整闭环，并显示 Fantasy 快照、官方赛果、积分拆解、预测复盘、回测缓存和下一站预测六个步骤。若需直接运行一次 CLI：

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m app.jobs.season_cycle --season 2026 --dry-run
..\.venv\Scripts\python.exe -m app.jobs.season_cycle --season 2026 --trigger manual
Set-Location ..
```

`--dry-run` 只显示候选轮次。正式命令不要求 FastAPI 或浏览器常驻；官方数据尚未完整发布时会记录“等待”，保留上一份有效数据，并由下一次运行继续处理。

## 4. 可选：每两小时自动运行

安装脚本仅支持 2026 赛季，以当前用户的有限权限注册任务 `F1FantasyHelper-Season-2026`：

```powershell
# 先预览
.\scripts\install-season-task.ps1 -Season 2026 -WhatIf

# 安装或更新同名任务
.\scripts\install-season-task.ps1 -Season 2026

# 检查或立即运行
Get-ScheduledTask -TaskName "F1FantasyHelper-Season-2026"
Start-ScheduledTask -TaskName "F1FantasyHelper-Season-2026"
Get-ScheduledTaskInfo -TaskName "F1FantasyHelper-Season-2026"

# 先预览，再卸载
.\scripts\uninstall-season-task.ps1 -Season 2026 -WhatIf
.\scripts\uninstall-season-task.ps1 -Season 2026
```

任务在用户已登录时每两小时运行一次。只有终态失败才尝试发送 Windows Toast；“等待数据”不会通知。

## 5. 生成下一站推荐

1. 打开“预测”，选择“稳健”“均衡”或“激进”。
2. 可选：在“锁定与排除”中设置必须使用或不得使用的资产。
3. 点击“生成推荐阵容”。系统检查 5 位车手、2 支车队、预算和重复资产，并保存对应预测版本、约束与推荐阵容。
4. 看到“合法性已复核”后，再到 F1 Fantasy 官方页面自行核对并提交。

相同预测版本、预算和约束重复生成时会复用已有记录。锁定时间之后按钮停用；已有记录仍可查看。

## 6. 理解“逐站复盘”

“模型回测”和“真实推荐”是两类不同证据，不能合并解释：

- **模型回测**：用目标站锁定时间之前的数据重算历史预测，展示 MAE、偏差、80% 区间覆盖率、价格方向准确率和最大误差资产。它用于评价模型，不表示当时保存过推荐阵容。
- **真实推荐**：只展示你在本工具中实际点击“生成推荐阵容”后保存的记录。Round 1–12 没有真实保存的推荐历史，系统不会回填或伪造这些阵容。

赛果尚未完整时，真实推荐显示“等待赛果”并保留原始阵容。完整最终 Fantasy 快照到达后，系统计算 7 个保存资产的普通实际总分及预测误差。该分数**未计 Boost、Chip 和转会罚分**，也不代表你已在官方游戏中提交或获得该分数。

## 7. 数据与隐私边界

- 服务默认只监听 `127.0.0.1`，数据保存在 `backend/data/f1_fantasy.db`。
- 只使用公开来源或你明确导入的本地 JSON；不会读取任意网址。
- 不保存 F1 账号、密码、Cookie 或 token，也不读取官方账号中的已提交阵容。
- 预测与价格方向属于决策辅助。官方未公开价格算法，天气、练习赛长跑和赛道级特征目前也未纳入基准模型。

## 8. 常见问题

- **启动提示缺少 Python 或 Vite**：重新执行首次安装中的 `pip install` 与 `npm ci`，确认命令在项目根目录运行。
- **数据库结构错误**：在 `backend` 目录运行 `..\.venv\Scripts\alembic.exe upgrade head`，再重试。
- **端口 8000 或 5173 已占用**：停止占用端口的旧进程，再运行 `start.ps1`。
- **没有历史回测**：先导入或刷新足够的历史 Fantasy 快照与赛果；回测不会使用目标站锁定后的数据补样本。
- **真实推荐为空**：只有点击“生成推荐阵容”后才会保存；Round 1–12 不存在真实历史记录。
- **一直显示“等待赛果”**：到“数据中心”检查该轮最终 Fantasy 快照和积分拆解是否完整，并运行完整闭环。
- **生成按钮显示“阵容已锁定”**：该站截止时间已过，系统按设计拒绝新增推荐；等待下一站预测生成。
- **定时任务未运行**：检查 `Get-ScheduledTaskInfo` 的 `LastTaskResult`、项目绝对路径和 `.venv\Scripts\python.exe`。用户注销期间 Toast 不可见，但 `StartWhenAvailable` 会在重新登录后补跑。
