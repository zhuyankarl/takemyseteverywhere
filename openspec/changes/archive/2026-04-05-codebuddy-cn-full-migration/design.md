# 技术设计：CodeBuddy CN 全量迁移

## 设计原则

1. **与国际版完全平行** — CN 版采集器复用相同的采集逻辑模式，仅路径和命名空间不同
2. **独立文件、独立模块** — CN 版采集器独立为 `codebuddy_cn.py`，不修改现有 `codebuddy.py`
3. **向后兼容** — 新增 namespace 不影响已有清单的导入/导出

## 1. 路径命名空间设计

在 `_BUILTIN_NAMESPACES` 中新增两个 namespace：

```python
"codebuddy-cn": {
    "Windows": r"%USERPROFILE%\.codebuddycn",
    "Darwin":  "~/.codebuddycn",
    "Linux":   "~/.codebuddycn",
},
"codebuddy-cn-user": {
    "Windows": r"%APPDATA%\CodeBuddy CN\User",
    "Darwin":  "~/Library/Application Support/CodeBuddy CN/User",
    "Linux":   "~/.config/CodeBuddy CN/User",
},
```

语义路径示例：
- `codebuddy-cn://mcp.json` → `~/.codebuddycn/mcp.json`
- `codebuddy-cn://extensions.json` → `~/.codebuddycn/extensions.json`（虚拟文件）
- `codebuddy-cn://rules/my-rule.mdc` → `~/.codebuddycn/rules/my-rule.mdc`
- `codebuddy-cn://skills/my-skill/SKILL.md` → `~/.codebuddycn/skills/my-skill/SKILL.md`
- `codebuddy-cn-user://settings_ai.json` → `%APPDATA%/CodeBuddy CN/User/settings_ai.json`（虚拟文件）
- `codebuddy-cn-user://globalStorage/state.vscdb` → `%APPDATA%/CodeBuddy CN/User/globalStorage/state.vscdb`

## 2. 采集器设计

### 2.1 辅助函数

```python
def _codebuddy_cn_home() -> Path:
    """返回 ~/.codebuddycn 目录路径。"""
    return Path.home() / ".codebuddycn"

def _codebuddy_cn_user_dir() -> Path:
    """返回 CodeBuddy CN 的 User 配置目录。"""
    # Windows: %APPDATA%/CodeBuddy CN/User
    # macOS:   ~/Library/Application Support/CodeBuddy CN/User
    # Linux:   ~/.config/CodeBuddy CN/User
```

### 2.2 CodeBuddyCNMCPCollector

采集 `~/.codebuddycn/mcp.json` 和 `settings.json` 中的 AI 相关键。

- source: `"codebuddy-cn"`
- 逻辑与 `CodeBuddyMCPCollector` 完全相同，调用 `_codebuddy_cn_home()` 和 `_codebuddy_cn_user_dir()`
- 生成 item id 使用 `codebuddy_cn_` 前缀
- target_path 使用 `codebuddy-cn://` 和 `codebuddy-cn-user://` 命名空间

### 2.3 CodeBuddyCNPluginCollector

采集 `~/.codebuddycn/extensions/` 下的扩展目录列表。

- source: `"codebuddy-cn"`
- target_path: `codebuddy-cn://extensions.json`

### 2.4 CodeBuddyCNChatStateCollector

从 `%APPDATA%/CodeBuddy CN/User/globalStorage/state.vscdb` 和 `workspaceStorage/*/state.vscdb` 提取 AI 相关键值。

- 复用 `_read_vscdb_ai_keys()` 函数（从 `codebuddy.py` 导入）
- source: `"codebuddy-cn"`
- target_path: `codebuddy-cn-user://globalStorage/chat_state.json` 和 `codebuddy-cn-user://workspaceStorage/{id}/chat_state.json`

### 2.5 CodeBuddyCNVscdbCollector

将 `globalStorage/state.vscdb` 整体打包为 binary item。

- 使用 `make_item_from_file()` 生成
- target_path: `codebuddy-cn-user://globalStorage/state.vscdb`

### 2.6 CodeBuddyCNRulesCollector

采集 `~/.codebuddycn/rules/` 下的所有规则文件。

- 扫描 `**/*.md` 和 `**/*.mdc` 文件
- source: `"codebuddy-cn"`
- target_path: `codebuddy-cn://rules/{relative_path}`
- item type: `"rule"`

### 2.7 CodeBuddyCNSkillsCollector

采集 `~/.codebuddycn/skills/` 下的所有技能文件。

- 递归扫描每个 skill 目录下的所有文件
- source: `"codebuddy-cn"`
- target_path: `codebuddy-cn://skills/{relative_path}`
- item type: `"skill"`

## 3. 函数复用策略

`_read_vscdb_ai_keys()` 是 `codebuddy.py` 中的模块级函数，CN 版需要复用。方案：

**方案 A（推荐）**：在 `codebuddy_cn.py` 中直接从 `codebuddy.py` 导入：
```python
from takemyset.collectors.codebuddy import _read_vscdb_ai_keys, _AI_KEY_PATTERNS
```

这避免了代码重复，且两个版本的 AI 键过滤逻辑始终保持一致。

## 4. 注册

在 `__init__.py` 中新增导入：
```python
from takemyset.collectors import codebuddy_cn  # noqa: F401
```

## 5. 测试策略

独立测试文件 `tests/test_collectors_codebuddy_cn.py`，测试结构与 `test_collectors_trae_codebuddy.py` 中 CodeBuddy 部分平行：

1. `TestCodeBuddyCNNamespaces` — 验证 `codebuddy-cn` 和 `codebuddy-cn-user` namespace 注册和跨平台解析
2. `TestCodeBuddyCNMCPCollector` — MCP 配置采集（空目录、mcp.json、AI settings、双项、无 AI 键）
3. `TestCodeBuddyCNPluginCollector` — 扩展列表采集（空目录、有扩展、空扩展目录）
4. `TestCodeBuddyCNChatStateCollector` — state.vscdb AI 键提取、secret 脱敏、workspace 级采集
5. `TestCodeBuddyCNVscdbCollector` — 二进制打包
6. `TestCodeBuddyCNRulesCollector` — 规则文件扫描（空目录、有规则、嵌套目录）
7. `TestCodeBuddyCNSkillsCollector` — 技能文件扫描（空目录、有技能、多文件技能）

所有测试使用 `tmp_path` fixture 和 `unittest.mock.patch` 隔离。
