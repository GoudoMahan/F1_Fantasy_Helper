# F1 Fantasy Helper

一个在本机运行的 F1 Fantasy 数据分析与组队助手。项目将逐站保存车手、车队的积分与价格快照，解释规则计分，分析趋势，并为下一站给出带不确定区间的预测和阵容建议。

## 当前进度

- 已建立 FastAPI 后端与 React 前端基础框架。
- 已提供本地健康检查和一键启动脚本。
- 已加入版本化 2026 规则、SQLite 迁移和 Round 11 的 33 条官方公开资产快照。
- 已接入官方固定 JSON 数据源与受限本地 JSON 导入；刷新前会检查数量、名称、价格和选择率。
- 趋势、预测与组队模块将按版本化接口逐步接入。

## 首次安装

需要 Python 3.11、Node.js 20 或更高版本。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".\backend[dev]"
Set-Location frontend
npm install
Set-Location ..

Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -c "from pathlib import Path; from app.db import SessionFactory; from app.seed.load_seed import load_seed; s=SessionFactory(); load_seed(s, Path('app/seed/2026_round_11.json')); s.close()"
Set-Location ..
```

## 启动

在项目根目录运行：

```powershell
.\scripts\start.ps1
```

脚本会等待前后端就绪，然后打开 `http://127.0.0.1:5173`。在启动脚本所在的终端按 `Ctrl+C` 即可停止两个服务。

## 数据刷新

后端提供 `POST /api/ingestion/refresh`。`source` 只能选择 `fantasy_public` 或 `manual_json`，不接受任意网址。手工文件应放入 `backend/imports/`，并以相对于该目录的文件名提交；越出该目录的路径会被拒绝。

抓取失败时不修改现有数据；格式错误或记录不完整时只保存原始内容供排查，不会写入资产快照。相同完整数据重复刷新时会复用已有快照。

## 验证

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m pytest -v
..\.venv\Scripts\python.exe -m ruff check app tests

Set-Location ..\frontend
npm test -- --run
npm run build
npm audit
```

## 数据与隐私边界

- 服务默认只监听本机地址 `127.0.0.1`。
- 原始网页快照与标准化赛季记录分开保存，数据来源和抓取时间可追溯。
- 第一版个人阵容由用户手动录入；不会保存 F1 账号密码、Cookie 或访问令牌。
- 不复制 Formula 1 官方图片、车手照片或页面样式。

详细设计与实施计划位于 `docs/superpowers/`。
