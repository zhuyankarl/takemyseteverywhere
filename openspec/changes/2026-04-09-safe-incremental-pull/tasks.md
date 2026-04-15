# Tasks: 安全增量 Pull

## Phase 1: 核心安全机制

- [ ] T1: `SyncAction` 新增 `conflict` action 类型
- [ ] T2: `compute_pull_plan` 冲突检测增强 — base 缺失时标记 conflict
- [ ] T3: `execute_pull` 添加 `mode` 参数和备份逻辑
- [ ] T4: `execute_pull` safe 模式实现（备份 → 写入）
- [ ] T5: `execute_pull` merge 模式实现（settings 合并，其他 safe）
- [ ] T6: Pull 报告生成（`PullReport` dataclass + markdown 输出）

## Phase 2: CLI 集成

- [ ] T7: `cmd_cloud_pull` 新增 `--safe`/`--merge`/`--force` 参数
- [ ] T8: 新增 `cmd_cloud_rollback` 命令
- [ ] T9: `cli/main.py` 注册新参数和命令

## Phase 3: 测试

- [ ] T10: 测试 conflict 检测（base 缺失场景）
- [ ] T11: 测试 safe 模式备份机制
- [ ] T12: 测试 merge 模式 settings 合并
- [ ] T13: 测试 force 模式行为不变
- [ ] T14: 测试 cloud rollback

## Phase 4: 采集器补全与 Memory 研究

- [ ] T15: 补上国际版 CodeBuddy 的 Rules 采集器（与 CN 版 `CodeBuddyCNRulesCollector` 对齐）
- [ ] T16: 补上国际版 CodeBuddy 的 Skills 采集器（与 CN 版 `CodeBuddyCNSkillsCollector` 对齐）
- [ ] T17: 调研 CodeBuddy memory/memories 实际存储机制 — 排查 `~/.codebuddy/sessions/` 采集失败原因，探查是否有独立的 memory 存储路径
- [ ] T18: 实现 CodeBuddy Memory 采集器 — 基于 T17 调研结果，实现国际版和 CN 版的 Memory 采集器
- [ ] T19: 设计 Memory 导入还原策略 — 避免与目标机已有记忆冲突，支持 merge/append 模式
- [ ] T20: 测试采集器补全和 Memory 采集

## 依赖关系

```
T1 → T2 → T3 → T4 → T5 → T7
                T3 → T6
                          T8 → T9
T10-T14 可在对应功能完成后并行
T15, T16 独立，可随时开始
T17 → T18 → T19 → T20
```
