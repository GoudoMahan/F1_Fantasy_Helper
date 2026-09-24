# 数据状态与预测可见性实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 复用现有完整闭环，并让 Data Center 和预测页准确呈现已有数据与预测能力。

**Architecture:** 后端只修正 `DataStatusService` 的刷新窗口判断；前端移除旧单轮刷新入口，复用已有完整闭环，并用独立排行和推荐区域呈现预测。保持 Season Run API、数据库模型和基准预测公式不变。

**Tech Stack:** Python 3.11、FastAPI、SQLAlchemy、Pydantic、React 19、TypeScript、TanStack Query 5、Vitest、Playwright。

**Spec:** `docs/superpowers/specs/2026-09-15-data-forecast-clarity-design.md`

## Global Constraints

- 仅支持既有 2026 赛季；跨赛季改造不混入本计划。
- 不新增数据库迁移，不修改 `baseline-2026.1` 计算公式。
- 不伪造历史推荐；推荐只在用户主动点击后持久化。
- Data Center 只暴露已有完整闭环；保留旧单轮 ingestion API 兼容，但前端不得继续调用它。
- 不安装系统任务，不合并或推送分支。

---

### Task 1: 修正数据状态判定

**Files:**
- Modify: `backend/app/services/data_status.py`
- Test: `backend/tests/api/test_ingestion.py`

**Interfaces:**
- Produces: 兼容现有响应结构的正确 `canRefresh`。
- Consumes: 完整 `CalendarEvent` 列表、当前 UTC 时间和下一场赛事。

- [ ] 写失败测试：固定 2026-09-14 时 Round 14/15 可刷新、Round 16 不可刷新。
- [ ] 运行针对性测试并确认失败原因是旧 manifest 白名单。
- [ ] 在 `data_status.py` 内实现最小判断函数，不新增抽象模块。
- [ ] 保持现有状态响应字段兼容，删除生产状态路径对 manifest 的依赖。
- [ ] 运行针对性后端测试和 Ruff。
- [ ] 自审差异并形成任务报告。

### Task 2: Data Center 复用完整闭环并修正文案

**Files:**
- Modify: `frontend/src/api/queries.ts`
- Modify: `frontend/src/pages/DataCenterPage.tsx`
- Test: `frontend/src/pages/DataCenterPage.test.tsx`

**Interfaces:**
- Consumes: 现有 `useStartSeasonRun()` 和数据状态响应。
- Produces: 单一完整闭环入口和可信状态文案。

- [ ] 写失败测试：Round 14 可更新，Round 15 显示赛前就绪，Round 16 显示尚未到刷新窗口。
- [ ] 移除旧逐行刷新 mutation 和按钮，保留已有完整闭环操作。
- [ ] 重写覆盖摘要和行状态文案，明确区分未开赛与缺失。
- [ ] 运行前端测试、类型检查和生产构建。
- [ ] 自审差异并形成任务报告。

### Task 3: 完整预测排行与推荐阵容空状态

**Files:**
- Create: `frontend/src/components/ForecastRankings.tsx`
- Modify: `frontend/src/pages/ForecastPage.tsx`
- Modify: `frontend/src/styles/intelligence.css`
- Test: `frontend/src/pages/ForecastPage.test.tsx`

**Interfaces:**
- Consumes: 现有 `ForecastCollection.drivers` 与 `constructors`。
- Produces: 可切换的完整资产排行和不触发写操作的推荐空状态。

- [ ] 写失败测试：完整车手/车队排行可访问，切换后显示相应全部项目。
- [ ] 写失败测试：初始推荐空状态存在且未发起 POST。
- [ ] 实现紧凑排行组件，复用现有风险与价格方向语义。
- [ ] 增加推荐阵容区域；生成后在该区域呈现 `LineupCard`。
- [ ] 验证锁定后 CTA 禁用、策略切换和约束功能不回归。
- [ ] 运行前端测试、类型检查和生产构建。
- [ ] 自审差异并形成任务报告。

### Task 4: 端到端验收与使用说明

**Files:**
- Modify: `e2e/intelligence.spec.ts`
- Modify: `README.md`
- Modify: `docs/USER_GUIDE.md`

**Interfaces:**
- Consumes: Tasks 1–3 的最终 UI/API。
- Produces: 用户可复现的启动、数据状态和预测使用说明。

- [ ] 扩展 Playwright：验证 Data Center 状态文案和预测排行/推荐空状态。
- [ ] 更新 README 与用户指南，说明未来轮次不是数据缺失以及推荐需主动生成。
- [ ] 运行后端全量测试和 Ruff。
- [ ] 运行前端全量测试、类型检查和生产构建。
- [ ] 连续三次运行两个关键 Playwright 场景。
- [ ] 进行完整分支差异审查，修复所有 Critical/Important 问题。
- [ ] 从本 worktree 启动应用并通过运行中 API/UI 验证 Round 14–16 和 Round 15 预测。
