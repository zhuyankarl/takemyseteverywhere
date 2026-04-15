## 1. 补齐 CodeBuddy 采集器遗漏

- [x] 1.1 在 `takemyset/collectors/codebuddy.py` 中新增 `CodeBuddyRulesCollector`：扫描 `~/.codebuddy/rules/**/*.{md,mdc}`，每个文件生成 type=rule 的 SetupItem（逻辑与 CN 版 `CodeBuddyCNRulesCollector` 对等）
- [x] 1.2 新增 `CodeBuddySkillsCollector`：递归扫描 `~/.codebuddy/skills/` 下所有文件，每个文件生成 type=skill 的 SetupItem（逻辑与 CN 版 `CodeBuddyCNSkillsCollector` 对等）
- [x] 1.3 新增 `CodeBuddySettingsCollector`：采集 `~/.codebuddy/settings.json` 整体内容（model、enabledPlugins、sandbox、trustedDirectories 等），生成 type=mcp 的 SetupItem
- [x] 1.4 新增 `CodeBuddyMCPDisabledToolsCollector`：采集 `~/.codebuddy/mcp-disabled-tools.json`，生成 type=mcp 的 SetupItem
- [x] 1.5 新增 `CodeBuddyHooksCollector`：递归扫描 `~/.codebuddy/hooks/` 下所有文件，每个文件生成 type=rule 的 SetupItem
- [x] 1.6 新增 `CodeBuddySessionsCollector`：扫描 `~/.codebuddy/sessions/` 下的 .json 和 .md 文件，每个文件生成 type=memory 的 SetupItem
- [x] 1.7 为 6 个新增采集器编写单元测试，验证目录存在/不存在、文件采集、ID 生成等场景

## 2. 云同步基础设施

- [x] 2.1 在 `pyproject.toml` 中添加 `requests` 依赖
- [x] 2.2 创建 `takemyset/cloud/__init__.py` 包，定义 `MVP_SOURCES = {"codebuddy", "codebuddy-cn"}` 常量
- [x] 2.3 创建 `takemyset/cloud/local_state.py`：`~/.takemyset/` 目录管理，credentials.json 读写，cloud_state.json 读写，设备标识生成（hostname + OS）

## 3. GitHub Gist 后端

- [x] 3.1 创建 `takemyset/cloud/gist_backend.py`：封装 GitHub Gist API（create / get / update），使用 requests 库
- [x] 3.2 实现 token 验证：调用 GitHub `/user` API 校验 PAT 有效性，返回用户名

## 4. 同步引擎

- [x] 4.1 创建 `takemyset/cloud/manifest.py`：CloudManifest 数据模型（item 索引：id, type, source, sha256, synced_at, pushed_by, skipped）
- [x] 4.2 创建 `takemyset/cloud/sync_engine.py`：实现 `compute_push_plan(local_items, remote_manifest, base_manifest)` — 输出 add/update/skip 列表，自动过滤非白名单 source 和 binary 类型
- [x] 4.3 实现 `compute_pull_plan(remote_manifest, local_items, base_manifest)` — 输出 add/update/skip 列表
- [x] 4.4 实现 `execute_push(plan, items, gist_backend)` — 按 source 分组打包 → 上传 Gist → 更新 manifest → 更新本地 base
- [x] 4.5 实现 `execute_pull(plan, gist_backend, manifest)` — 下载 item 文件 → 解析 target_path 写入本地 → 更新本地 base

## 5. CLI 命令

- [x] 5.1 创建 `takemyset/cli/cloud_commands.py`：实现 `cmd_cloud_login()` 和 `cmd_cloud_logout()`
- [x] 5.2 实现 `cmd_cloud_push(args)`：collect_all → source 过滤 → compute_push_plan → execute 或 dry-run 输出
- [x] 5.3 实现 `cmd_cloud_pull(args)`：下载 manifest → compute_pull_plan → 确认 → execute 或 dry-run 输出，结束后输出缺失插件清单
- [x] 5.4 实现 `cmd_cloud_status(args)`：下载 manifest → 对比本地 → 打印 local-only / cloud-only / in-sync / conflict 统计
- [x] 5.5 在 `takemyset/cli/main.py` 中注册 `cloud` 子命令组（login / logout / push / pull / status）

## 6. 测试

- [x] 6.1 为 `compute_push_plan()` 和 `compute_pull_plan()` 编写单元测试：覆盖 add / update / skip / binary-skip / source-filter 场景
- [x] 6.2 为 `GistBackend` 编写 mock 测试（mock requests 调用，验证 create / get / update 逻辑）
