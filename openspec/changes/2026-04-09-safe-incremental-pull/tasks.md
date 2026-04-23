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

### T17: 调研 CodeBuddy memory/memories 实际存储机制 ✅

- [x] T17: 调研完成 — 详见 [`research-codebuddy-memory.md`](./research-codebuddy-memory.md)

**核心发现**：
1. ✅ 国际版 `CodeBuddySessionsCollector` 实际工作正常（本机采到 62 个 memory 文件），规格文档的"采集失败"描述已过时
2. ❌ CN 版 sessions 采集器确认缺失
3. 🆕 发现 2 处规格未覆盖的新记忆存储：
   - `~/.codebuddy/inspiration/` — 账号级灵感卡片（按 UUID 子目录隔离）
   - `~/.codebuddy/expert-history.json` — 专家历史
4. ⚠️ `sessions/` 根路径可被 `~/.codebuddy/session-log.config.json` 的 `storagePath` 字段自定义，当前硬编码存在漏采风险

### T18: 实现 Memory 采集器（基于 T17 拆解为 4 个子任务）

> **用户评估**：T18.1 和 T18.2 价值最高，优先推进。

- [ ] **T18.1** 🔴 高优先级 — 新增 `CodeBuddyCNSessionsCollector`，镜像国际版实现，target_path 前缀 `codebuddy-cn://sessions/`
- [ ] **T18.2** 🔴 高优先级 — 新增 `CodeBuddyInspirationCollector`（国际版 + CN 版）
  - 递归扫描 `~/.codebuddy/inspiration/**`（国际版）和 `~/.codebuddycn/inspiration/**`（CN 版）
  - 保留 UUID 子目录结构（账号隔离语义）
  - 采集所有文件（暂不过滤扩展名，等有真实卡片样例后再优化）
  - type="memory"，target_path 形如 `codebuddy://inspiration/{uuid}/cards/{file}`
- [ ] **T18.3** 🟡 中优先级 — 新增 `CodeBuddyExpertHistoryCollector` 采集 `expert-history.json`
  - type="memory"，单文件，国际版 + CN 版各一个
- [ ] **T18.4** 🟡 中优先级 — 让 sessions 采集器尊重 `session-log.config.json` 的自定义 `storagePath`
  - 读取配置文件 → 回退到默认路径 → 扫描
  - 国际版和 CN 版采集器同步更新

### T19: 设计 Memory 导入还原策略（按类型分类）

- [ ] **T19.1** sessions 使用 `skip` 策略（按时间戳天然不冲突）
- [ ] **T19.2** inspiration/cards 使用 `merge` 策略（按文件名去重，追加不覆盖）
- [ ] **T19.3** expert-history.json 使用**键级合并**（sessions map 合并，`lastUpdated` 取最大值）

### T20: 测试采集器补全和 Memory 采集

- [ ] **T20.1** T18.1 测试：CN 版 sessions 采集器（镜像国际版测试用例）
- [ ] **T20.2** T18.2 测试：inspiration 采集器（构造 UUID 目录 + 空/非空 cards）
- [ ] **T20.3** T18.3 测试：expert-history 采集器（存在/不存在）
- [ ] **T20.4** T18.4 测试：自定义 storagePath 回退逻辑
- [ ] **T20.5** T19 测试：三种 memory 类型的 import 冲突场景

### Phase 4 附加：规格文档修订

- [ ] **T21** 修订 `openspec/specs/codebuddy-collector-completion/spec.md`：
  - 移除 "actual testing failed to collect any data" 过时描述
  - 新增 Requirement: CodeBuddy inspiration cards collection
  - 新增 Requirement: CodeBuddy expert history collection
  - 在 sessions Requirement 中补充 "respects session-log.config.json storagePath" 场景

## 依赖关系

```
T1 → T2 → T3 → T4 → T5 → T7
                T3 → T6
                          T8 → T9
T10-T14 可在对应功能完成后并行

Phase 4 依赖链：
T15, T16 独立，可随时开始
T17 ✅ 已完成（调研产出为 research-codebuddy-memory.md）
  ├─ T18.1 🔴 (独立，可立即开始)
  ├─ T18.2 🔴 (独立，可立即开始)
  ├─ T18.3 🟡
  └─ T18.4 🟡 (影响 T18.1 实现细节，建议先于 T18.1)
T18.* → T19.* → T20.*
T21 可与 T18.* 并行（文档先行锁定接口）
```
