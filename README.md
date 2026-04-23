# takemyset

换电脑后一键恢复 AI 开发环境配置的工具。采集旧机上 IDE 和 AI CLI 的所有 AI 相关配置，打包为可移植清单，在新机上逐项还原。支持文件迁移和 GitHub Gist 云同步两种方式。

## 安装

```bash
pip install -e .
```

## 采集范围

| 类型 | 内容 | 来源 |
|------|------|------|
| `mcp` | MCP Server 配置 | VS Code / Cursor / Windsurf / CodeBuddy / Trae |
| `plugin` | IDE 扩展插件 ID 列表 | VS Code / Cursor / Windsurf / CodeBuddy / Trae |
| `rule` | AI 规则文件 | Claude Code / CodeBuddy |
| `memory` | AI 记忆文件 | Claude Code / CodeBuddy（待修复） |
| `skill` | AI 技能定义 | Claude Code / Kimi Code / CodeBuddy |
| `agent` | AI Agent 定义 | Claude Code |
| `chat_state` | IDE 聊天会话状态 | CodeBuddy |

## 两种迁移方式

### 方式一：文件迁移（export → import）

```bash
# 旧机：采集并导出
takemyset export

# 新机：预览 + 还原
takemyset import --file ai-setup.json --dry-run
takemyset import --file ai-setup.json --yes
```

### 方式二：云端同步（Cloud Sync）

通过 GitHub Gist 在多台电脑之间增量同步 CodeBuddy 配置，无需手动传文件。

```bash
# 登录（需要 GitHub PAT，gist 权限）
takemyset cloud login --token ghp_xxxxxxxxxxxx

# 推送（用密码标记 Gist，便于在其他机器上识别）
takemyset cloud push --passphrase dev42x9

# 在另一台机器上用同一密码直接拉取（无需复制 Gist ID）
takemyset cloud pull dev42x9 --yes

# 或使用原始 Gist ID 方式
takemyset cloud connect <Gist ID>
takemyset cloud pull --yes

# 查看跳过依赖的恢复步骤
takemyset cloud restore-guide
```

Cloud Sync 会智能过滤二进制文件和 `node_modules` 等可重建内容，
pull 后通过 `restore-guide` 命令指导恢复。

> ⚠️ **v0.1.0 注意**：当前 `cloud pull` 对需更新的文件直接覆盖，不会自动备份。
> 建议 pull 前先执行 `cloud push` 保存本地修改，或使用 `--dry-run` 预览变更。
> v0.2.0 将引入自动备份和智能合并机制。

## 更多命令

```bash
takemyset inspect --file ai-setup.json    # 检查清单
takemyset rollback                         # 回滚上次还原
takemyset snapshot                         # 结构化快照备份
takemyset diff --file ai-setup.json       # 配置差异对比
takemyset cloud status                     # 云同步状态
takemyset cloud restore-guide --json      # 恢复指南（JSON，供 agent 用）
```

## 跨平台

工具使用语义路径（如 `claude://rules/myRule.md`），自动处理 Windows / macOS / Linux 路径差异。

## 详细文档

- [USAGE_GUIDE.md](USAGE_GUIDE.md) — 完整使用指南（含 AI Agent 操作指引）
- [docs/CLOUD_SYNC.md](docs/CLOUD_SYNC.md) — 云同步零基础指南（新电脑从零到完成 push/pull）
- [CHANGELOG.md](CHANGELOG.md) — 变更日志

## 路线图

### v0.2.0 — 安全增量同步 + 采集器补全

- `cloud pull` 自动备份被覆盖的文件
- `--safe`（默认）/ `--merge` / `--force` 三种 pull 模式
- 冲突检测与保护（同时修改的文件不自动覆盖）
- Pull 报告与 `cloud rollback` 命令
- 补上国际版 CodeBuddy 的 Rules / Skills 采集器（与 CN 版对齐）
- 研究并实现 Memory / Memories 采集方案（调研 CodeBuddy 的 memory 实际存储机制）
