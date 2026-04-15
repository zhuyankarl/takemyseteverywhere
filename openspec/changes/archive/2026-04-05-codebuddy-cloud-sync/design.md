## Context

takemyset 已有 Collector 体系采集 CodeBuddy 配置。但经实测发现，CodeBuddy 国际版的采集器相比 CN 版有明显遗漏：

**现有 `~/.codebuddy/` 目录实际内容（实测结果）：**

| 目录/文件 | 说明 | 当前采集状态 |
|-----------|------|------------|
| `mcp.json` | MCP 服务器配置 | ✅ 已采集 |
| `extensions/` | 扩展插件目录 | ✅ 已采集（仅目录名列表） |
| `settings.json` | 模型选择、enabledPlugins、sandbox、trustedDirs | ❌ **遗漏** |
| `rules/` | 6 个 .mdc 规则文件 | ❌ **遗漏**（CN 版有） |
| `skills/` | 43+ 个技能目录（含所有用户自建和市场安装技能） | ❌ **遗漏**（CN 版有） |
| `mcp-disabled-tools.json` | MCP 工具禁用配置 | ❌ **遗漏** |
| `hooks/` | 自动化钩子（run-hook.cmd, session-start/） | ❌ **遗漏** |
| `sessions/` | 会话记录（session.meta.json + summary.md + turn-*.md） | ❌ **遗漏** |
| `plugins/` | 市场插件本体（数千文件） | 跳过——由 CodeBuddy 自身管理 |
| `skills-marketplace/` | 技能市场源 | 跳过——由 CodeBuddy 自身管理 |
| `projects/` | 项目级对话历史 | 跳过——属于运行时数据 |
| `local_storage/` | 本地缓存 | 跳过 |
| `logs/` | 日志 | 跳过 |

本次变更分两部分：先补齐采集遗漏，再实现云同步。

## Goals / Non-Goals

**Goals:**

- 补齐 CodeBuddy 国际版 6 个缺失采集器（rules/skills/settings/mcp-disabled-tools/hooks/sessions）
- 5 个 CLI 命令（login / logout / push / pull / status）形成完整云同步闭环
- 增量同步：云端保持 union，pull 只写缺失/更新的条目
- 仅处理 source 为 `codebuddy` 和 `codebuddy-cn` 的 items

**Non-Goals:**

- 不同步其他工具（Cursor / Claude Code / Kimi 等后续添加）
- 不同步 binary 类型（state.vscdb）
- 不同步 `plugins/` 和 `skills-marketplace/` 目录（由 CodeBuddy 管理）
- 不自动安装插件（仅输出缺失清单）
- 不实现冲突解决 UI（union + latest-wins 自动处理）

## Decisions

### D1: 新增采集器设计

新增 6 个采集器，全部挂在 `source = "codebuddy"`，写入 `codebuddy.py`：

| 采集器 | 目标路径 | item type | 说明 |
|--------|----------|-----------|------|
| `CodeBuddyRulesCollector` | `~/.codebuddy/rules/**/*.{md,mdc}` | `rule` | 与 CN 版 `CodeBuddyCNRulesCollector` 对等 |
| `CodeBuddySkillsCollector` | `~/.codebuddy/skills/**/*` | `skill` | 与 CN 版 `CodeBuddyCNSkillsCollector` 对等 |
| `CodeBuddySettingsCollector` | `~/.codebuddy/settings.json` | `mcp` | 整体采集（含 model、enabledPlugins、sandbox 等） |
| `CodeBuddyMCPDisabledToolsCollector` | `~/.codebuddy/mcp-disabled-tools.json` | `mcp` | MCP 工具禁用列表 |
| `CodeBuddyHooksCollector` | `~/.codebuddy/hooks/**/*` | `rule` | 自动化钩子脚本 |
| `CodeBuddySessionsCollector` | `~/.codebuddy/sessions/**/*` | `memory` | 会话元数据 + 摘要 + 对话轮次 |

`settings.json` 中可能包含绝对路径（如 `trustedDirectories`、`sandbox.filesystem.allowWrite`），采集时标记为 `overwrite_policy="merge"`，导入时需要适配路径。

### D2: 存储后端 — GitHub Gist

使用 GitHub Gist API。免费、API 简单、开发者普遍有 GitHub 账号。Secret Gist 不出现在公开搜索。

### D3: 同步策略 — Union + Latest-Wins

三路合并：Local vs Remote vs Base（上次同步快照）。

| 场景 | 行为 |
|------|------|
| 本机有、云端无 | push 时上传 |
| 云端有、本机无 | pull 时写入 |
| 双方相同（SHA256 一致） | 跳过 |
| 双方不同 | latest-wins（比较时间戳） |
| 一方删除 | 不传播删除（union 保留） |

### D4: Source 白名单过滤

```python
MVP_SOURCES = {"codebuddy", "codebuddy-cn"}
```

`collect_all()` 返回所有 items 后，sync engine 按 source 过滤。后续添加新工具只需扩展白名单。

### D5: Gist 数据结构

单个 Gist：`manifest.json` + `items_{source}.json`。后续添加新 source 只需新增文件。

### D6: 本地状态

`~/.takemyset/credentials.json` + `~/.takemyset/cloud_state.json`。

## Risks / Trade-offs

- **[settings.json 含绝对路径]** → 采集时保留原始内容，导入时需路径适配。MVP 阶段先跳过路径转换，仅原样还原
- **[sessions 目录可能较大]** → 按单文件采集，仅同步 .json/.md 文件，跳过二进制附件
- **[Gist 单文件 10MB 限制]** → 排除 binary 类型 + 按 source 分文件存储
- **[Token 安全]** → credentials.json 仅存本地 `~/.takemyset/`，不纳入 bundle

## Open Questions

1. `settings.json` 中的 `trustedDirectories` 和 `sandbox` 路径在跨设备同步时应如何处理？（MVP 先原样还原，后续可实现路径适配）
2. sessions 目录的会话记录是否值得跨设备同步？（用户确认需要——作为"记忆"的一部分）
