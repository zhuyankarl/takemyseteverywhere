# Changelog

## v0.2.0 — (计划中)

### 目标：安全增量同步

解决 `cloud pull` 直接覆盖本地文件的问题，使多设备同步更安全可靠。

**核心变更：**

- **Cloud sync passphrases** — `cloud push --passphrase <pass>` 用 6 位以上字母+数字组合
  在 Gist description 中打上 `takemyset:<pass>` 标记；其他机器只需 `cloud pull <pass>`
  或 `cloud connect --passphrase <pass>` 即可通过密码解析出 Gist ID，无需复制完整 ID。
  首次 push 时写入本地 state，后续 push 自动复用；push 时检测到不同 Gist 占用同一密码
  会中止并提示冲突。`cloud status` 新增 passphrase 展示。
- **`cloud pull --safe`（默认模式）** — pull 前自动备份将被覆盖的本地文件到 `~/.takemyset/backups/cloud-pull-<timestamp>/`
- **`cloud pull --merge`** — 对 `settings.json` 类文件使用键值合并，对普通文件使用 latest-wins
- **`cloud pull --force`** — 保留当前行为：无条件覆盖（需显式指定）
- **`cloud pull --diff`** — pull 前逐文件显示变更详情（新增/修改/内容差异摘要）
- **冲突检测增强** — 当本地和云端都修改了同一文件（base hash 均不匹配）时，标记为 conflict 并跳过，而非 latest-wins
- **Pull 报告** — 类似 `import` 的 `ai-setup-report.md`，pull 完成后生成 `cloud-pull-report.md`

**采集器补全：**
- **补上国际版 CodeBuddy 的 Rules / Skills 采集器** — CN 版有 6 个采集器，国际版只有 4 个，导致规则和技能文件未被导出
- **研究 Memory / Memories 采集方案** — 国际版已有 `CodeBuddySessionsCollector` 但实际测试未能成功采集到数据；CN 版完全缺少对应采集器。需全面调研 CodeBuddy 中所有 memory、memories 相关数据的实际存储路径与格式，设计通用采集和导入还原策略

**可能的附加改进：**
- `cloud pull --preview` 替代 `--dry-run`，展示更详细的变更摘要
- 冲突文件保存为 `.conflict` 副本供人工裁决
- `cloud rollback` 命令回滚上次 pull

---

## v0.1.0 — 2026-04-05 (MVP)

### Cloud Sync（CodeBuddy 配置云同步）

基于 GitHub Gist 的增量配置同步功能，支持 CodeBuddy / CodeBuddy CN 配置跨机器迁移。

**核心功能：**
- `takemyset cloud login --token <PAT>` — GitHub PAT 鉴权
- `takemyset cloud push` — 推送本地配置到 Gist
- `takemyset cloud pull` — 从 Gist 拉取配置到本地
- `takemyset cloud status` — 查看本地与云端同步状态
- `takemyset cloud restore-guide` — 查看跳过依赖的恢复指南
- `takemyset cloud restore-guide --json` — JSON 格式输出（供 AI agent 自动执行）

**采集范围（CodeBuddy / CodeBuddy CN）：**
- MCP 配置 (`mcp.json`, AI settings)
- 规则文件 (`rules/`)
- 技能文件 (`skills/`)，含递归子目录
- 全局设置 (`settings.json`)
- 自动化钩子 (`hooks/`)
- 会话记录 (`sessions/`)
- 插件列表
- 对话状态 (state.vscdb AI 键提取)
- 代码片段 (snippets)
- MCP 工具禁用配置

**智能过滤（避免 Gist 超限）：**
- `node_modules/`、`__pycache__/`、`.git/`、`.venv/` 等可重建目录
- 二进制文件（`.exe`、`.dll`、`.so`、`.node`、`.wasm` 等）
- 媒体文件（`.png`、`.jpg`、`.mp4` 等）
- 压缩包和字体文件
- `bin/` 目录下无扩展名的可执行文件

**恢复指南系统（`restore_guide.py`）：**
- `cloud pull` 完成后自动检测缺失依赖并输出恢复步骤
- 支持文本和 JSON 两种输出格式
- 已适配的 skill 恢复方案：
  - **anydev** — 自动生成平台对应的 CLI 下载命令（自动获取版本号）
  - **pptx** — `npm install` 恢复 node_modules 依赖

**API 自动重试：**
- 所有 GitHub API 调用遇到 5xx 或网络错误自动重试 3 次
- 退避间隔：2s → 5s → 10s

**已知限制（v0.2.0 解决）：**
- `cloud pull` 对 update 类操作直接覆盖本地文件，不备份
- 新设备首次 `connect` + `pull` 时无 base snapshot，所有不同文件走 latest-wins 直接覆盖
- 无冲突文件保护机制（本地和云端同时修改同一文件时自动覆盖）

### 其他变更

- 所有 skill 采集器（CodeBuddy / CodeBuddy CN / Claude / Kimi）统一应用过滤规则
- 修复 `test_gist_backend.py` 测试以适配重试机制的 mock 目标
- 167 个测试全部通过

### 工程清理

- 移除构建产物：`takemyset.egg-info/`、`.pytest_cache/`
- 移除测试残留：`test-output/`、根目录 `ai-setup.json`、`ai-setup-inspect.md`、`TEST_RECORDS.md`
- 移除无用配置：`.specstory/`
- 归档未完成的旧版 openspec changes 到 `archive/`
- 新增 `.gitignore`
