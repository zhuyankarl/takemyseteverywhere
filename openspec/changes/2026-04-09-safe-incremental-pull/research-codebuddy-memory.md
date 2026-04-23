# T17 调研报告：CodeBuddy Memory 存储机制

> **日期**：2026-04-23
> **对应任务**：T17 — 调研 CodeBuddy memory/memories 实际存储机制
> **状态**：✅ 调研完成，发现 2 处规格未覆盖的新存储路径

---

## 1. 核心结论

规格文档 `openspec/specs/codebuddy-collector-completion/spec.md` 中的以下陈述**已过时**，需要修订：

> ❌ "The international version has `CodeBuddySessionsCollector` (targets `~/.codebuddy/sessions/`), but actual testing failed to collect any data"

**实际验证**：在当前机器上运行 `CodeBuddySessionsCollector().collect()`，**成功采集到 62 个 memory 文件**（覆盖 3 个 workspace、15 个 session）。

因此 T17 的真正产出不是"修复采集失败"，而是：

1. ✅ **确认国际版 sessions 采集已工作**
2. ❌ **确认 CN 版 sessions 采集器仍缺失**（与原规格一致）
3. 🆕 **发现 2 处规格完全未覆盖的新记忆存储**：`inspiration/` 和 `expert-history.json`

---

## 2. CodeBuddy Memory 存储地图（基于真实文件系统勘察）

### 2.1 Path 1：`~/.codebuddy/sessions/` — 会话级记忆 ✅ 已采集

**状态**：国际版采集器正常工作；CN 版缺失。

**目录结构**（按 workspace 分组，再按时间戳分组）：

```
sessions/
├── codework/                          # workspace 名
│   ├── 20260123-100000/               # sessionId（时间戳）
│   │   ├── session.meta.json          # 元数据
│   │   ├── summary.md                 # AI 总结（可能不存在）
│   │   ├── turn-001.md                # 每轮对话一个文件
│   │   └── turn-002.md
│   └── ...（12 个 session）
├── takemyseteverywhere/               # 当前项目（2 个 session）
└── X+project/                         # 1 个 session
```

**`session.meta.json` 样例**：

```json
{
  "sessionId": "20260405-104228",
  "workspace": "codework",
  "workspacePath": "d:/codework",
  "startedAt": "2026-04-05T02:42:28.202Z",
  "lastUpdatedAt": "2026-04-05T03:08:57.662Z",
  "branch": "unknown",
  "turnCount": 4,
  "tags": ["analysis", "code-review", "automation", "..."],
  "title": "excel-link 数据采集流程分析与工作回顾"
}
```

**关键配置文件**：`~/.codebuddy/session-log.config.json`

```json
{
  "storagePath": "C:\\Users\\win\\.codebuddy\\sessions",
  "configuredAt": "2026-03-24T16:15:04.763Z",
  "lastUsedAt": "2026-04-08T15:58:53.462Z"
}
```

> ⚠️ **重要**：`storagePath` 字段允许用户**自定义 sessions 根目录**。当前采集器硬编码 `~/.codebuddy/sessions`，如果用户改过路径就会漏采。

---

### 2.2 Path 2：`~/.codebuddy/inspiration/` — 🆕 灵感卡片 / 账号级知识库（**全新发现**）

**状态**：⚠️ 当前实现**完全未采集**，规格文档也未提及。

**目录结构**：

```
inspiration/
├── cards/                                       # 默认空目录
├── default/
│   └── cards/                                   # 未登录用户的卡片
└── fed6a357-a2f9-4d4b-bf60-5f2242563e80/        # ← UUID = 账号 ID
    └── cards/
```

**观察与推断**：

| 观察 | 推断 |
|---|---|
| 出现 UUID 子目录 | 这是**账号级**持久化存储，按 GitHub/腾讯云账号 ID 隔离 |
| 存在 `default/cards/` | 支持"未登录"状态的本地卡片 |
| 所有 `cards/` 当前都是空的 | 当前用户还没用过这个功能，但目录骨架已由 CodeBuddy 自动创建 |
| 命名 "inspiration/cards" | 对应 CodeBuddy UI 中的"灵感卡片"功能，应为结构化记忆条目 |

**待验证问题**（需要一台用过此功能的机器才能回答）：

- 卡片文件扩展名是什么？（`.json` / `.md` / 自定义？）
- 是否存在跨账号共享卡片？
- 卡片是否有分类/标签层级？

---

### 2.3 Path 3：`~/.codebuddy/expert-history.json` — 🆕 专家历史（**全新发现**）

**状态**：⚠️ 当前实现**完全未采集**。

**当前内容**（用户未使用此功能，内容为空但结构存在）：

```json
{
  "version": 1,
  "sessions": {},
  "lastUpdated": 1775660701620
}
```

**推测**：AI Agent 扮演"专家"角色时的历史记录或用户偏好，sessions 字段是 map 结构，`lastUpdated` 是 Unix 毫秒时间戳。

---

### 2.4 Path 4：`%APPDATA%/CodeBuddy/User/globalStorage/state.vscdb` — 仅配置，**非** memory

**状态**：已由 `CodeBuddyChatStateCollector` + `CodeBuddyVscdbCollector` 覆盖。

**验证方式**：扫描全部 78 个键，过滤 CodeBuddy / Tencent / copilot / memory / history 相关项。

**关键发现**：`Tencent-Cloud.coding-copilot`（296 KB）的 15 个子键**全部是配置与缓存**，没有用户级 memory：

| 子键 | 大小 | 类型 |
|---|---|---|
| `CodeBuddy-Product-Cache` | 235 KB | 产品元数据（agents/commands/prompts 列表） |
| `cloud_product_config_cache` | 30 KB | 云端产品配置 |
| `ACC_SHARE_CACHE_PRODUCT_CLOUD` | 30 KB | 账号共享产品缓存 |
| `chatModeSettings` | 101 B | UI 偏好 |
| `chatModelThinkingGlobalMap` | 34 B | UI 偏好 |
| `chatAutoModelGlobalMap` | 33 B | UI 偏好 |
| `oauth2_auth_cache_v2_lighthouse` | 3 KB | 鉴权缓存 |
| ...（其他均为偏好/缓存） | | |

**结论**：对话历史**确认存储在云端**，本地 vscdb 只保留 UI 偏好和产品元数据缓存。

---

### 2.5 Path 5：CN 版目录 — 基本空置

**当前用户状态**：CN 版几乎未使用。

```
~/.codebuddycn/                       # 只有 argv.json + extensions + extensions.json
%APPDATA%/CodeBuddy CN/User/          # 有 globalStorage + workspaceStorage + settings.json
                                      # + settings_ai.json + snippets + History
```

**关键缺失**：无 `rules/`、`skills/`、`sessions/`、`inspiration/`、`hooks/`、`mcp.json` 等目录。

**推论**：CN 版**结构应与国际版一致**，只是此机器未深度使用。采集器实现应镜像国际版。

---

## 3. 当前采集完整性评估

运行 `CollectorRegistry.collect_all()` 的 memory 类型统计：

```
Total items: 1357

memory       codebuddy       62     ✅ 国际版 sessions 正常
memory       codebuddy-cn    0      ❌ CN 版缺采集器
（无对应类型）inspiration    0      ❌ 全版本都未采集（Path 2）
（无对应类型）expert-history 0      ❌ 全版本都未采集（Path 3）
```

---

## 4. 对下游任务的影响

### 4.1 原 T18 "实现 Memory 采集器" 需拆解

原任务"基于 T17 调研结果实现国际版和 CN 版的 Memory 采集器"过于笼统，应拆为 4 个子任务（见更新后的 `tasks.md`）：

- **T18.1** 🔴 高 — CN 版 sessions 采集器（对齐国际版）
- **T18.2** 🔴 高 — inspiration 采集器（新能力，国际版 + CN 版）
- **T18.3** 🟡 中 — expert-history.json 采集器
- **T18.4** 🟡 中 — 尊重 `session-log.config.json` 的自定义 `storagePath`

### 4.2 原 T19 "导入冲突策略" 需分类型设计

不同 memory 类型的冲突特性不同：

| Memory 类型 | 冲突特性 | 推荐策略 |
|---|---|---|
| sessions | 按时间戳天然不冲突 | `skip`（已有则跳过） |
| inspiration/cards | 按卡片 ID 可能重复 | `merge`（追加新卡片，不覆盖已有） |
| expert-history.json | 单文件，sessions 字段是 map | **键级合并**（类似 `settings.json` 合并） |

### 4.3 规格文档需修订

`openspec/specs/codebuddy-collector-completion/spec.md` 需要：

1. 修订 "CodeBuddy memory/memories comprehensive collection" 下的 Known Issues，移除"actual testing failed"的过时描述
2. 新增 **Requirement: CodeBuddy inspiration cards collection**
3. 新增 **Requirement: CodeBuddy expert history collection**
4. 在 sessions 相关 Requirement 中补充"respects `session-log.config.json` storagePath"场景

---

## 5. 用户反馈纳入

**用户明确指出 T18.1 和 T18.2 价值最高**：

- **T18.1（CN 版 sessions）**：实现成本极低（镜像国际版），价值明显（补齐 CN 版 memory 迁移能力）
- **T18.2（inspiration 采集器）**：解锁一类全新的记忆数据迁移，是当前所有采集器都未覆盖的盲区

T18.3（expert-history）和 T18.4（自定义 storagePath）作为次优先级推进。

---

## 6. 附：调研方法论

为后续类似调研留档：

1. **清单比对**：先读 `codebuddy.py` 中所有 Collector 已覆盖的路径
2. **真实目录扫描**：`dir /b ~/.codebuddy` 对比已知清单，找 delta
3. **sqlite 键扫描**：`SELECT key, LENGTH(value) FROM ItemTable`，用关键词过滤（memor/history/copilot/tencent/codebuddy）
4. **深挖可疑键**：对大体积键（> 10 KB）JSON parse 后枚举 top-level keys，确认是配置还是用户数据
5. **运行采集器验证**：用 `collect_all()` 拿到 type×source 矩阵，和预期对照

---

**调研责任人**：AI Agent
**审阅状态**：待项目维护者确认
