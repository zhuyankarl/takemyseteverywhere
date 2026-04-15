# 实施任务清单

## T1: 路径解析器 — 新增 namespace

- [x] 在 `takemyset/core/path_resolver.py` 的 `_BUILTIN_NAMESPACES` 字典中新增 `"codebuddy-cn"` 和 `"codebuddy-cn-user"` 两个 namespace，包含 Windows/Darwin/Linux 三套路径模板
- [x] 在 `tests/test_collectors_codebuddy_cn.py` 中新增测试用例验证两个新 namespace 的注册和跨平台解析

## T2: 采集器模块 — codebuddy_cn.py

- [x] 创建 `takemyset/collectors/codebuddy_cn.py`，实现以下六个采集器类：

### T2.1: 辅助函数
- [x] `_codebuddy_cn_home()` — 返回 `~/.codebuddycn` 路径
- [x] `_codebuddy_cn_user_dir()` — 返回 `%APPDATA%/CodeBuddy CN/User` 等价路径（跨平台）

### T2.2: CodeBuddyCNMCPCollector
- [x] 采集 `~/.codebuddycn/mcp.json`（MCP 配置，脱敏后序列化）
- [x] 采集 `%APPDATA%/CodeBuddy CN/User/settings.json` 中以 `CodeBuddy.`/`codingcopilot.`/`codebuddy.` 开头的 AI 相关键
- [x] source 设为 `"codebuddy-cn"`，target_path 使用 `codebuddy-cn://` 和 `codebuddy-cn-user://` 命名空间

### T2.3: CodeBuddyCNPluginCollector
- [x] 采集 `~/.codebuddycn/extensions/` 下的扩展目录列表
- [x] 输出格式与 CodeBuddyPluginCollector 一致：`{"extensions": [...]}`

### T2.4: CodeBuddyCNChatStateCollector
- [x] 从 `globalStorage/state.vscdb` 提取 AI 相关键值（复用 `_read_vscdb_ai_keys`）
- [x] 从 `workspaceStorage/*/state.vscdb` 提取 AI 相关键值
- [x] secret 键值脱敏为 `<redacted>`

### T2.5: CodeBuddyCNVscdbCollector
- [x] 将 `globalStorage/state.vscdb` 整体打包为 binary item
- [x] 使用 `make_item_from_file()` 生成，overwrite_policy 为 `"skip"`

### T2.6: CodeBuddyCNRulesCollector
- [x] 扫描 `~/.codebuddycn/rules/` 下的 `**/*.md` 和 `**/*.mdc` 文件
- [x] 每个文件生成一个 `rule` 类型 SetupItem
- [x] target_path 格式：`codebuddy-cn://rules/{relative_path}`

### T2.7: CodeBuddyCNSkillsCollector
- [x] 递归扫描 `~/.codebuddycn/skills/` 下每个 skill 目录的所有文件
- [x] 每个文件生成一个 `skill` 类型 SetupItem
- [x] target_path 格式：`codebuddy-cn://skills/{relative_path}`

## T3: 注册新采集器模块

- [x] 在 `takemyset/collectors/__init__.py` 中新增 `from takemyset.collectors import codebuddy_cn`

## T4: 测试

- [x] 创建 `tests/test_collectors_codebuddy_cn.py`，覆盖以下测试场景：
  - 新 namespace 注册验证（`codebuddy-cn`、`codebuddy-cn-user`）
  - MCP 采集器：空目录、mcp.json 存在、AI settings、双项采集、无 AI 键
  - Plugin 采集器：空目录、有扩展、空扩展目录
  - ChatState 采集器：globalStorage AI 键提取、secret 脱敏、workspaceStorage 采集
  - Vscdb 采集器：文件不存在、小文件 inline base64
  - Rules 采集器：空目录、有规则文件、嵌套目录、.mdc 文件
  - Skills 采集器：空目录、有技能目录、多文件技能

## T5: 运行测试验证

- [x] 运行完整测试套件确认无回归：`pytest tests/ -v` — **92/92 passed**
- [x] 确认新采集器在真实环境中可正确采集 — **14 items collected (plugin=1, mcp=1, chatstate=11, vscdb=1)**
