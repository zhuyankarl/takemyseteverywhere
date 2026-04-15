## Why

takemyset 目前只能通过文件（ai-setup.json / snapshot）在设备间手动搬运配置。当用户在多台开发机上使用 CodeBuddy 时，每台机器可能独立安装了不同的插件、MCP 配置、规则、技能等，没有自动聚合的手段。

同时，现有 CodeBuddy 国际版的采集器存在显著遗漏——CN 版已有的规则和技能采集器在国际版中缺失，且 `~/.codebuddy/settings.json`（模型选择、启用的插件列表、sandbox 配置）、hooks、MCP 工具禁用配置、会话记录等均未覆盖。

此变更包含两部分工作：
1. **补齐采集遗漏**：完善 CodeBuddy 国际版采集器，达到与 CN 版对等并覆盖新增配置项
2. **实现云同步 MVP**：先跑通 CodeBuddy 的云同步闭环，验证后再逐步添加其他工具

## What Changes

### Part A: 补齐 CodeBuddy 采集遗漏

- **新增 `CodeBuddyRulesCollector`**：采集 `~/.codebuddy/rules/` 下的 .md/.mdc 规则文件（与 CN 版对等）
- **新增 `CodeBuddySkillsCollector`**：采集 `~/.codebuddy/skills/` 下的所有技能目录及文件（与 CN 版对等）
- **新增 `CodeBuddySettingsCollector`**：采集 `~/.codebuddy/settings.json` 中的模型配置、enabledPlugins、trustedDirectories、sandbox 规则等
- **新增 `CodeBuddyMCPDisabledToolsCollector`**：采集 `~/.codebuddy/mcp-disabled-tools.json`
- **新增 `CodeBuddyHooksCollector`**：采集 `~/.codebuddy/hooks/` 下的自动化钩子脚本
- **新增 `CodeBuddySessionsCollector`**：采集 `~/.codebuddy/sessions/` 下的会话记录（session.meta.json + summary.md + turn-*.md）

### Part B: 云同步 MVP

- **新增 `takemyset cloud login` 命令**：通过 GitHub PAT 登录，凭证持久化
- **新增 `takemyset cloud push` 命令**：采集本机 CodeBuddy 配置，增量上传到 GitHub Gist
- **新增 `takemyset cloud pull` 命令**：从云端拉取配置并增量合并到本机
- **新增 `takemyset cloud status` 命令**：对比本机与云端差异摘要
- **新增 `takemyset cloud logout` 命令**：清除本地凭证
- **MVP 范围限定**：仅同步 source 为 `codebuddy` 和 `codebuddy-cn` 的 items

## Capabilities

### New Capabilities
- `codebuddy-collector-completion`: 补齐 CodeBuddy 国际版采集器遗漏，新增 rules/skills/settings/hooks/mcp-disabled-tools/sessions 六个采集器
- `cloud-storage`: 云端存储后端，初期实现 GitHub Gist 后端
- `incremental-sync`: 增量同步引擎，基于 ID+SHA256 合并，实现多设备 CodeBuddy 配置的 union 聚合

### Modified Capabilities

（无——openspec/specs/ 当前为空）

## Impact

- **新增文件**：`takemyset/cloud/` 模块（auth、gist backend、sync engine）
- **修改文件**：`takemyset/collectors/codebuddy.py`（新增 6 个采集器）、`takemyset/cli/main.py`（注册 cloud 子命令组）、`pyproject.toml`（新增 `requests` 依赖）
- **本地状态**：新增 `~/.takemyset/` 目录（credentials.json + cloud_state.json）
- **外部依赖**：GitHub Gist API（需 GitHub PAT）
- **MVP 边界**：仅处理 codebuddy / codebuddy-cn，排除 binary 类型（state.vscdb）
