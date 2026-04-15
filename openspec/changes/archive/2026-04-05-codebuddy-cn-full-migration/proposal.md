# CodeBuddy CN 版本 IDE 全量迁移支持

## 背景

`takemyseteverywhere` 项目目前已支持 CodeBuddy 国际版（`~/.codebuddy` + `%APPDATA%\CodeBuddy\User`）的 MCP 配置、插件列表、AI 设置、对话状态和 state.vscdb 二进制打包。

然而，CodeBuddy 存在一个独立的中国版（CodeBuddy CN），其目录体系与国际版完全独立：

| 数据位置 | 国际版 | CN 版 |
|---------|-------|------|
| 用户级配置 Home | `~/.codebuddy/` | `~/.codebuddycn/` |
| IDE 数据目录 | `%APPDATA%\CodeBuddy\User\` | `%APPDATA%\CodeBuddy CN\User\` |
| 扩展目录 | `~/.codebuddy/extensions/` | `~/.codebuddycn/extensions/` |
| MCP 配置 | `~/.codebuddy/mcp.json` | `~/.codebuddycn/mcp.json` |
| macOS IDE 数据 | `~/Library/Application Support/CodeBuddy/User/` | `~/Library/Application Support/CodeBuddy CN/User/` |
| Linux IDE 数据 | `~/.config/CodeBuddy/User/` | `~/.config/CodeBuddy CN/User/` |

通过实际探查确认，CN 版的目录结构包含：
- `~/.codebuddycn/extensions/` — 扩展插件（如 basedpyright、rainbow-csv、python、rust-analyzer 等）
- `~/.codebuddycn/argv.json` — 启动参数
- `%APPDATA%/CodeBuddy CN/User/settings.json` — 用户设置（含 AI 相关键如 `CodeBuddy.preferredLanguage`、`codingcopilot.*`）
- `%APPDATA%/CodeBuddy CN/User/globalStorage/state.vscdb` — 全局状态数据库
- `%APPDATA%/CodeBuddy CN/User/workspaceStorage/*/state.vscdb` — 工作区状态
- `%APPDATA%/CodeBuddy CN/User/snippets/` — 代码片段
- `%APPDATA%/CodeBuddy CN/User/globalStorage/storage.json` — 全局存储

此外，CN 版可能还包含：
- `~/.codebuddycn/mcp.json` — MCP 服务器配置（与国际版相同位置模式）
- `~/.codebuddycn/rules/` — 自定义规则
- `~/.codebuddycn/skills/` — 技能定义
- `~/.codebuddycn/plugins/` — 插件市场安装的插件

## 问题

当用户同时使用 CodeBuddy CN 和国际版，或从一个版本迁移到另一个版本时，现有工具无法采集 CN 版本的配置。这意味着 CN 版的所有自定义配置、AI 偏好、MCP 服务和插件列表都会在迁移中丢失。

## 方案

新增两个 namespace（`codebuddy-cn` 和 `codebuddy-cn-user`）及对应的六个采集器，与现有 CodeBuddy 国际版采集器完全平行，复用相同的采集逻辑但指向 CN 版的独立目录。

### 采集范围

| 采集器 | 类型 | 采集内容 |
|--------|------|---------|
| `CodeBuddyCNMCPCollector` | mcp | `~/.codebuddycn/mcp.json` + `settings.json` 中 AI 键 |
| `CodeBuddyCNPluginCollector` | plugin | `~/.codebuddycn/extensions/` 扩展列表 |
| `CodeBuddyCNChatStateCollector` | chat_state | `globalStorage/state.vscdb` + `workspaceStorage/*/state.vscdb` 中 AI 键 |
| `CodeBuddyCNVscdbCollector` | binary | `globalStorage/state.vscdb` 整体打包 |
| `CodeBuddyCNRulesCollector` | rule | `~/.codebuddycn/rules/` 下的规则文件 |
| `CodeBuddyCNSkillsCollector` | skill | `~/.codebuddycn/skills/` 下的技能文件 |

## 非目标

- 不处理 CN 版与国际版之间的配置转换/同步
- 不处理 CN 版特有的云端 API（如果有差异）
- 不处理 CN 版的 session/conversation 历史（与国际版同样不可恢复）

## 影响范围

- `takemyset/core/path_resolver.py` — 新增 2 个 namespace
- `takemyset/collectors/codebuddy_cn.py` — 新文件，6 个采集器
- `takemyset/collectors/__init__.py` — 注册新模块
- `tests/test_collectors_codebuddy_cn.py` — 新测试文件
