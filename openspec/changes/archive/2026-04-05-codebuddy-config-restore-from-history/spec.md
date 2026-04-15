# CodeBuddy IDE 配置回溯恢复工具

## 背景与可行性结论

经过对 CodeBuddy IDE（codebuddy.ai，Electron 应用）的深度探查，得出以下关键结论：

### 云端 API 现状（已探查）

- **`GET /console/as/conversations/`** — 仅返回会话元数据（id、title、status、创建时间），**不含消息内容**
- **`GET /console/as/conversations/{id}/session`** — 返回沙箱连接信息（e2bEndpoint、sandboxId、token），**不含历史消息**
- 消息内容通过 **SSE 流**（text/event-stream）实时传输，**没有独立的消息历史查询接口**
- 结论：**云端 API 无法下载完整聊天记录内容**

### 本地存储现状（已探查）

CodeBuddy IDE 是基于 VS Code 架构的 Electron 应用，本地数据存储在：

| 路径 | 内容 |
|------|------|
| `%APPDATA%\CodeBuddy\User\settings.json` | 用户设置（完整可读） |
| `%APPDATA%\CodeBuddy\User\globalStorage\state.vscdb` | 扩展全局状态（SQLite），含模型配置、产品配置、token |
| `%APPDATA%\CodeBuddy\User\workspaceStorage\*\state.vscdb` | 工作区状态（每个工作区一个 SQLite） |
| `%APPDATA%\CodeBuddy\User\globalStorage\storage.json` | IDE 全局状态（主题、窗口布局、遥测 ID 等） |
| `%APPDATA%\CodeBuddy\User\snippets\` | 用户代码片段 |
| `%LOCALAPPDATA%\Programs\CodeBuddy\resources\` | 扩展资源（只读） |

**关键发现**：
- `interactive.sessions` 为空数组——聊天会话不在本地 SQLite 中持久化
- `Tencent-Cloud.coding-copilot` key 存有：chat 模式选择、模型选择、自动模式配置、工作区登录记录
- `CodeBuddy.settings` 存有：完整的功能开关、chat 行为、自动运行模式等配置
- secret 类 key（token、产品缓存）以加密 Buffer 存储，无法直接读取

### 可恢复 vs 不可恢复

| 数据类型 | 可恢复性 | 来源 |
|---------|---------|------|
| IDE 用户设置（字体、主题、功能开关） | ✅ 完全可恢复 | `settings.json` |
| Chat 模式/模型偏好 | ✅ 完全可恢复 | `state.vscdb` ItemTable |
| 自动运行/保护配置 | ✅ 完全可恢复 | `state.vscdb` CodeBuddy.settings |
| 代码片段（snippets） | ✅ 完全可恢复 | `snippets/` 目录 |
| openspec 规则/技能/配置 | ✅ 完全可恢复 | 项目目录文件 |
| CLAUDE.md / .cursor/rules | ✅ 完全可恢复 | 工作区文件 |
| 聊天历史消息内容 | ❌ 不可恢复 | 无持久化存储，仅 SSE 流 |
| 云端 agent 对话回放 | ❌ 不可恢复 | 云端无历史消息 API |
| 加密 secret（token/产品配置） | ⚠️ 需重新登录 | 加密 Buffer，不可直接迁移 |

---

## 功能定义

**名称**：`takemyseteverywhere` — CodeBuddy IDE 配置快照与恢复工具

**核心思路**：由于聊天记录本身不可从云端恢复，转而实现**配置状态的完整快照与跨机器恢复**。用户可以将当前所有可恢复的配置导出为一个可移植快照，在新机器上一键恢复。

---

## 功能需求

### F1：配置快照导出（snapshot export）

从本地 CodeBuddy IDE 数据目录提取所有可恢复配置，生成结构化快照文件。

**导出内容**：
1. `settings.json` — IDE 用户设置全量
2. `state.vscdb` 中的 `CodeBuddy.settings`、`Tencent-Cloud.coding-copilot`（chat 模式/模型偏好）
3. `snippets/` 目录下所有代码片段
4. 当前工作区的 `openspec/` 配置（config.yaml、specs/、schema）
5. 工作区 `.claude/` 目录（CLAUDE.md、rules、skills、commands）
6. 工作区根目录的 `AGENTS.md`、`.cursorrules` 等 AI 指令文件

**快照格式**：
```
snapshot-{timestamp}/
├── manifest.json          # 快照元信息（机器ID、时间、版本、内容目录）
├── ide/
│   ├── settings.json      # 用户设置
│   └── state_items.json   # state.vscdb 中的可读 key-value
├── snippets/              # 代码片段文件
├── openspec/              # openspec 配置
└── workspace/
    ├── .claude/           # Claude/CodeBuddy 规则与技能
    └── agent_files/       # AGENTS.md 等 AI 指令文件
```

### F2：配置恢复（restore）

从快照文件恢复到当前机器的 CodeBuddy IDE。

**恢复策略**：
- `settings.json`：合并写入（保留目标机器的特定本地路径配置，覆盖功能开关）
- `state.vscdb`：通过 SQLite UPDATE/INSERT 写入对应 key
- `snippets/`：直接复制
- `openspec/`：直接复制（可选择是否覆盖）
- `.claude/`：直接复制（可选择是否覆盖）
- 加密 secret 类 key：跳过，提示用户重新登录

**冲突处理**：提供 `--merge`（合并）和 `--overwrite`（覆盖）两种模式，默认 merge。

### F3：配置差异对比（diff）

对比当前环境与快照的差异，输出变化摘要。

### F4：云端会话列表导出（metadata only）

虽然消息内容不可恢复，但可通过 `/console/as/conversations/` API 导出**会话元数据清单**（id、title、创建时间、状态），作为历史索引保存。

**前提**：用户提供 CodeBuddy IDE 的 Bearer token（从 `state.vscdb` 的 secret key 解密，或用户手动粘贴）。

---

## 技术方案

### 入口脚本

```
takemyseteverywhere/
├── restore.py              # 主 CLI 入口
├── commands/
│   ├── export.py           # F1：快照导出
│   ├── restore.py          # F2：配置恢复
│   ├── diff.py             # F3：差异对比
│   └── cloud_sessions.py   # F4：云端会话元数据导出
├── core/
│   ├── codebuddy_paths.py  # 平台路径解析（Win/Mac/Linux）
│   ├── vscdb_reader.py     # SQLite state.vscdb 读写
│   └── snapshot.py         # 快照序列化/反序列化
└── tests/
```

### 平台路径

| 平台 | IDE 数据目录 |
|------|------------|
| Windows | `%APPDATA%\CodeBuddy\User\` |
| macOS | `~/Library/Application Support/CodeBuddy/User/` |
| Linux | `~/.config/CodeBuddy/User/` |

---

## 验收标准

1. `python restore.py export` 在 Windows 上成功导出快照，manifest.json 列出所有导出项
2. `python restore.py restore <snapshot-dir>` 正确写入 settings.json 和 state.vscdb
3. `python restore.py diff <snapshot-dir>` 输出当前与快照的差异项
4. 加密 secret key 在导出/恢复时被明确跳过并给出提示
5. 跨平台路径解析正确（至少 Win/Mac）

---

## 不在范围内

- 聊天消息内容的恢复（技术上不可行）
- VS Code 扩展版 CodeBuddy 的配置（另立需求）
- 自动定时备份（v2 功能）
