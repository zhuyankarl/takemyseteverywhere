# 实施任务清单

> 基于 spec.md 与现有项目架构分析。现有框架已有 export/import/inspect/rollback，
> 本变更在此基础上扩展新采集器和新子命令。

## T1: 新增 Snippets 采集器

- [x] 创建 `takemyset/collectors/codebuddy_snippets.py`
- [x] `CodeBuddySnippetsCollector`：采集 `%APPDATA%/CodeBuddy/User/snippets/*.json`
- [x] `CodeBuddyCNSnippetsCollector`：采集 `%APPDATA%/CodeBuddy CN/User/snippets/*.json`
- [x] 每个 snippet 文件生成一个 `rule` 类型 SetupItem（target_path: `codebuddy-user://snippets/{filename}`）
- [x] 注册到 `collectors/__init__.py`

## T2: 新增工作区文件采集器

- [x] 创建 `takemyset/collectors/workspace_files.py`
- [x] `WorkspaceOpenspecCollector`：采集当前工作区的 `openspec/` 目录（config.yaml、specs/、changes/）
- [x] `WorkspaceClaudeCollector`：采集 `.claude/` 目录（rules、skills、commands）
- [x] `WorkspaceAgentFilesCollector`：采集根目录的 `AGENTS.md`、`.cursorrules`、`CLAUDE.md` 等 AI 指令文件
- [x] 工作区路径通过 CLI 参数 `--workspace` 传入（默认 cwd）
- [x] 注册到 `collectors/__init__.py`

## T3: 新增 `snapshot` 子命令（快照导出，对应 F1）

- [x] 在 `cli/main.py` 中新增 `takemyset snapshot` 子命令
- [x] 输出目录格式：`snapshot-{YYYYMMDD-HHMMSS}/`
- [x] 内部调用现有采集器 + 新增采集器
- [x] 生成 `manifest.json`（机器 ID、时间、版本、内容目录）
- [x] 将采集结果分目录存放：`ide/`、`snippets/`、`openspec/`、`workspace/`
- [x] 加密 secret key 明确跳过并给出提示

## T4: 新增 `diff` 子命令（差异对比，对应 F3）

- [x] 创建 `takemyset/core/differ.py`
- [x] 实现 `Differ` 类：对比当前环境与快照（或 ai-setup.json）的差异
- [x] 比较逻辑：当前采集结果 vs 快照中的 items（按 target_path 匹配，sha256 比对）
- [x] 输出：新增、删除、修改、未变更四类摘要
- [x] 在 `cli/main.py` 中注册 `takemyset diff --file <snapshot-or-json>` 子命令

## T5: 新增 `cloud-sessions` 子命令（云端会话列表，对应 F4）

- [x] 实现 `cmd_cloud_sessions()` 函数（内联在 `cli/main.py` 中）
- [x] 使用 `GET /console/as/conversations/` API 获取会话元数据
- [x] 输入：`--token <bearer_token>`（手动粘贴）
- [x] 输出：会话列表 JSON（id、title、创建时间、状态）
- [x] 在 `cli/main.py` 中注册 `takemyset cloud-sessions --token <TOKEN>` 子命令
- [x] 明确提示：消息内容不可恢复，仅导出元数据索引

## T6: 增强 installer — settings.json 合并恢复

- [x] 在 `installer.py` 中为 `settings_ai.json` 类型实现 `merge` 策略
- [x] 合并规则：保留目标机器的本地路径配置（`_LOCAL_PATH_KEYS` 正则匹配），覆盖 AI 功能开关
- [x] 支持 `--merge` 模式参数（CLI `import --merge`）

## T7: 增强 installer — state.vscdb SQLite 恢复

- [x] 创建 `takemyset/core/vscdb_writer.py`
- [x] 实现 `write_vscdb_keys(db_path, data_dict)` — 通过 SQLite UPDATE/INSERT 写入 key-value
- [x] 在 installer 中识别 `chat_state` 类型，调用 vscdb_writer 而非直接文件覆盖
- [x] 跳过 secret:// 前缀的键，提示用户重新登录

## T8: 测试

- [x] 创建 `tests/test_collectors_snippets.py`
- [x] 创建 `tests/test_collectors_workspace.py`
- [x] 创建 `tests/test_differ.py`
- [x] 创建 `tests/test_vscdb_writer.py`
- [x] 运行完整测试套件确认无回归（128 passed）

## T9: 运行验证

- [x] `takemyset export` 在 Windows 真实环境成功导出 103 items
- [x] `takemyset diff --file ./test-output/ai-setup.json` 输出差异摘要（103 unchanged）
- [x] 完整测试套件通过（128 passed in 1.01s）
