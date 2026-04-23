# takemyset 使用说明（分步指南）

> 换电脑后一键恢复你的 AI 开发环境。采集旧机上所有 IDE 和 AI CLI 的配置，打包为可移植清单，在新机上逐项还原。

---

## 目录

- [前置准备](#前置准备)
- [场景一：换机迁移（完整流程）](#场景一换机迁移完整流程)
- [场景二：快照备份与对比](#场景二快照备份与对比)
- [场景三：云端会话导出](#场景三云端会话导出)
- [场景四：云端同步（Cloud Sync）](#场景四云端同步cloud-sync)
- [进阶配置](#进阶配置)
- [常见问题](#常见问题)
- [命令速查表](#命令速查表)
- [面向 AI 的迁移指引](#面向-ai-的迁移指引) ← AI Agent 请直接看这里
  - [第一步：判断当前场景](#第一步判断当前场景)
  - [场景 A：旧机导出流程](#场景-a旧机导出流程)
  - [场景 B：新机还原流程](#场景-b新机还原流程)

---

## 前置准备

### 1. 确认 Python 环境

工具要求 Python 3.10 或更高版本。打开终端确认：

```bash
python --version
# 输出应为 Python 3.10.x 或更高
```

### 2. 安装 takemyset

进入项目目录，用开发模式安装：

```bash
cd d:\codework\takemyseteverywhere
pip install -e .
```

安装完成后验证：

```bash
takemyset --help
```

如果看到如下输出，说明安装成功：

```
usage: takemyset [-h] <command> ...

Export and restore your AI development environment across machines.

positional arguments:
  <command>
    export            Collect AI config and generate ai-setup.json
    inspect           Inspect ai-setup.json bundle
    import            Restore config from ai-setup.json on new machine
    rollback          Rollback last import using auto-backup
    snapshot          Export structured config snapshot
    diff              Compare current config with a snapshot/bundle
    cloud-sessions    Export cloud conversation metadata
```

### 3. 了解采集范围

takemyset 会自动扫描以下配置内容：

| 类型 | 采集内容 | 来源 IDE / CLI |
|------|---------|---------------|
| `mcp` | MCP Server 配置（`mcp.json`、`settings.json` 中的 MCP 节） | VS Code / Cursor / Windsurf / CodeBuddy / Trae |
| `plugin` | IDE 已安装扩展的 ID 列表 | VS Code / Cursor / Windsurf / CodeBuddy / Trae |
| `rule` | AI 规则文件 | Claude Code（`~/.claude/rules/`） |
| `memory` | AI 记忆文件 | Claude Code（`~/.claude/memories/`）、CodeBuddy（`~/.codebuddy/sessions/`，待修复） |
| `skill` | AI 技能定义 | Claude Code / Kimi Code / CodeBuddy |
| `agent` | AI Agent 定义 | Claude Code（`~/.claude/agents/`） |
| `chat_state` | IDE 聊天会话状态数据库 | CodeBuddy（`state.vscdb`） |
| `binary` | 二进制状态文件 | CodeBuddy |

> 敏感字段（key、token、secret、password 等）会被**自动脱敏**为 `***REDACTED***`，不会泄露到清单中。

---

## 场景一：换机迁移（完整流程）

这是最核心的使用场景——把旧电脑上的 AI 开发环境完整搬到新电脑。

### 第 1 步：在旧机上采集配置

打开旧机的终端，运行：

```bash
takemyset export
```

工具会自动扫描你系统中所有支持的 IDE 和 CLI 配置，输出两个文件：

- `ai-setup.json` — 主清单文件，包含所有小于 1MB 的配置内容（以 base64 编码）
- `ai-setup.zip` — 附件包，包含超过 1MB 的大文件（如果有的话）

你会看到类似这样的输出：

```
[export] Collecting AI config items...
[export] Collected 103 items.
[export] Bundle saved: D:\codework\ai-setup.json
[export] Done. Run `takemyset inspect` to verify the bundle.
```

**可选参数：**

```bash
# 指定输出到特定目录
takemyset export --output D:\backup\ai-config
```

### 第 2 步：验证采集结果

在正式迁移前，建议先检查清单的完整性：

```bash
# 查看汇总摘要
takemyset inspect --file ai-setup.json
```

输出示例：

```
=== AI Setup Bundle ===
Exported at: 2026-03-24T12:07:53+00:00
Source machine: MY-PC
Source OS: Windows
Total items: 103

Type breakdown:
  mcp         : 12
  plugin      : 45
  rule        : 8
  memory      : 3
  skill       : 28
  agent       : 5
  chat_state  : 2
```

**更多检查命令：**

```bash
# 按类型查看详细条目列表
takemyset inspect --file ai-setup.json --type rule

# 预览某个具体条目的内容
takemyset inspect --file ai-setup.json --id "claude-rule-myRule.md"

# 生成完整的检查报告文件
takemyset inspect --file ai-setup.json --report
# → 生成 ai-setup-inspect.md
```

### 第 3 步：将清单传到新机

将以下文件复制到新电脑（用 U 盘、网盘、或任何你喜欢的方式）：

- `ai-setup.json`（必需）
- `ai-setup.zip`（如果导出时生成了的话）

> ⚠️ 这两个文件必须放在**同一个文件夹**里（文件夹位置随意，比如 `C:\temp\migrate\` 或桌面都行），因为 json 通过相对路径引用 zip。只要它俩在一起，import 命令就能自动关联。

### 第 4 步：在新机上预览还原操作

在新机上先 dry-run，预览将会执行哪些操作，**不写入任何文件**：

```bash
takemyset import --file ai-setup.json --dry-run
```

输出示例：

```
[import] Preview (ai-setup.json, mode=default):
  new: 87
  skip: 16

[import] Dry-run complete. No files written.
```

状态说明：

| 状态 | 含义 |
|------|------|
| `new` | 新机上不存在该文件，将会创建 |
| `skip` | 新机上已存在该文件，默认跳过不覆盖 |
| `overwrite` | 使用 `--force` 时，将覆盖已存在的文件 |

### 第 5 步：正式还原

确认 dry-run 结果没问题后，执行正式还原：

```bash
# 交互模式（会询问你确认）
takemyset import --file ai-setup.json

# 自动确认（跳过确认提示）
takemyset import --file ai-setup.json --yes

# 强制覆盖已存在的文件（自动备份原文件后覆盖）
takemyset import --file ai-setup.json --force

# 智能合并模式（合并 settings.json 的键值，而非整体覆盖）
takemyset import --file ai-setup.json --merge
```

还原完成后，工具会生成一份报告文件 `ai-setup-report.md`，记录每个条目的处理结果。

### 第 6 步：出问题了？回滚

如果还原后发现问题，可以一键回滚到还原前的状态：

```bash
takemyset rollback
```

> 回滚功能依赖还原时自动创建的备份。每次 `import --force` 都会在覆盖前备份原文件。

---

## 场景二：快照备份与对比

除了换机迁移，你也可以把 takemyset 当作定期备份和配置审计工具来用。

### 创建结构化快照

与 `export` 不同，`snapshot` 会生成一个**按目录结构组织**的文件夹（而非单个 JSON），更方便人工浏览：

```bash
takemyset snapshot
```

输出一个时间戳目录：

```
snapshot-20260324-120753/
├── ide/              ← MCP 配置、插件列表、聊天状态等
├── snippets/         ← 代码片段
├── openspec/         ← OpenSpec 规范文件
├── workspace/        ← 工作区级配置（.claude/ 等）
└── manifest.json     ← 元数据清单
```

**可选参数：**

```bash
# 指定输出目录
takemyset snapshot --output D:\backups

# 指定工作区目录（采集该工作区的项目级配置）
takemyset snapshot --workspace D:\codework\my-project
```

### 对比当前环境与快照的差异

当你怀疑某个配置被意外修改了，可以用 `diff` 对比：

```bash
# 在终端直接查看差异
takemyset diff --file ai-setup.json

# 生成差异报告文件
takemyset diff --file ai-setup.json --report
# → 生成 diff-report.md
```

输出会按 Added / Removed / Modified / Unchanged 分类展示。

---

## 场景三：云端会话导出

导出 CodeBuddy 云端的会话元数据（标题、时间等，不含消息正文）：

```bash
takemyset cloud-sessions --token YOUR_BEARER_TOKEN
```

> Token 获取方式：从 CodeBuddy IDE 的登录状态中获取，或通过浏览器开发者工具获取 Bearer Token。

**可选参数：**

```bash
# 指定输出文件路径
takemyset cloud-sessions --token YOUR_TOKEN --output D:\backup\sessions.json
```

---

## 进阶配置

### 自定义 IDE/CLI 路径

如果你的 IDE 安装在非默认目录，在 `~/.takemyset/config.toml` 中指定：

```toml
[paths]
"vscode://" = "D:/my-custom/Code/User/"
"claude://" = "D:/my-tools/.claude/"
"cursor://" = "D:/portable-apps/Cursor/User/"
```

支持的 namespace 列表：

| Namespace | 默认路径（Windows） |
|-----------|-------------------|
| `claude://` | `%USERPROFILE%\.claude` |
| `vscode://` | `%APPDATA%\Code\User` |
| `cursor://` | `%APPDATA%\Cursor\User` |
| `windsurf://` | `%APPDATA%\Windsurf\User` |
| `kimi://` | `%APPDATA%\kimi-code` |
| `trae://` | `%APPDATA%\Trae\User` |
| `trae-cn://` | `%APPDATA%\Trae CN\User` |
| `codebuddy://` | `%USERPROFILE%\.codebuddy` |
| `codebuddy-user://` | `%APPDATA%\CodeBuddy\User` |
| `codebuddy-cn://` | `%USERPROFILE%\.codebuddycn` |
| `codebuddy-cn-user://` | `%APPDATA%\CodeBuddy CN\User` |
| `home://` | `%USERPROFILE%` |

### 跨平台迁移

takemyset 使用**语义路径**（如 `claude://rules/myRule.md`）而非绝对路径，因此可以在不同操作系统之间无缝迁移：

- 在 Windows 上导出 → 在 macOS 上导入：路径自动从 `%USERPROFILE%\.claude` 转换为 `~/.claude`
- 在 macOS 上导出 → 在 Linux 上导入：同样自动适配

你不需要手动修改任何路径。

---

## 常见问题

### Q: 导出时提示某个 Collector 失败了怎么办？

```
[warn] Collector VscodePluginCollector failed: ...
```

这表示该 IDE 可能未安装或配置目录不在默认位置。工具会跳过失败的采集器继续运行，其他 IDE 的配置不受影响。如果你确实安装了该 IDE，请在 `~/.takemyset/config.toml` 中配置正确路径。

### Q: 大文件是怎么处理的？

单个文件超过 1MB 时，不会内联到 `ai-setup.json`，而是打包到 `ai-setup.zip` 中。导入时工具会自动从 zip 中提取。

### Q: import 的 force 和 merge 模式有什么区别？

- **默认模式**（不加参数）：遇到已存在的文件直接跳过
- **`--force`**：先备份原文件，然后整体覆盖
- **`--merge`**：智能合并——对 `settings.json` 类文件按键值合并，对 `state.vscdb` 类文件通过 SQLite 写入

### Q: 敏感信息安全吗？

采集时会自动脱敏——字段名中包含 key、token、secret、password 等关键词的值会被替换为 `***REDACTED***`。API 密钥和登录凭证不会出现在导出文件中，到新机后需要重新登录。

### Q: 支持哪些 IDE？

目前支持：VS Code、Cursor、Windsurf、CodeBuddy（国际版和中国版）、Trae（国际版和中国版）、Claude Code CLI、Kimi Code。

---

## 场景四：云端同步（Cloud Sync）

无需 U 盘，通过 GitHub Gist 在多台电脑之间自动同步 CodeBuddy / CodeBuddy CN 配置。

### 前置准备

创建一个 GitHub Personal Access Token（需要 `gist` 权限）：
1. 访问 https://github.com/settings/tokens
2. 点击 "Generate new token (classic)"
3. 勾选 `gist` 权限，生成 Token

### 首次设置

```bash
# 登录（只需执行一次）
takemyset cloud login --token ghp_xxxxxxxxxxxx
```

### 推送配置到云端

```bash
# 预览将推送的内容
takemyset cloud push --dry-run

# 正式推送
takemyset cloud push
```

### 使用密码（passphrase）代替 Gist ID

`cloud push` / `cloud pull` / `cloud connect` 都支持用一串**6 位以上、同时含字母和数字**的
密码（如 `dev42x9`）作为 Gist 的识别标签，免去复制冗长 Gist ID 的麻烦。

```bash
# 旧机：push 时打上密码标签
takemyset cloud push --passphrase dev42x9

# 新机：登录后直接用密码拉取（自动解析并记住对应的 Gist ID）
takemyset cloud login --token ghp_xxxxxxxxxxxx
takemyset cloud pull dev42x9 --yes

# 也可以只关联、不拉取
takemyset cloud connect --passphrase dev42x9
```

**格式规则：**
- 长度 ≥ 6；只允许 ASCII 字母和数字；必须同时含字母和数字
- 大小写不敏感（`Dev42X9` 与 `dev42x9` 等价）
- 首次 push 时密码会写入 Gist description（形如 `takemyset:dev42x9`）并存入本地 state，
  之后的 push 无需再传 `--passphrase`

**冲突处理：**
- push 时若发现远端已有另一个 Gist 使用同一密码，命令会中止并列出冲突的 Gist ID，
  要求你改用另一个密码或手工清理
- pull / connect 时若密码无匹配或匹配到多个 Gist，会报错并提示你执行 push 或换密码

**安全说明：** 密码只是**发现标识**，不是凭证。真正的访问控制仍由 GitHub PAT 决定——
任何人拿到密码但没有 PAT，也访问不了你的 Gist；所以密码可以和队友口头/聊天共享。

### 在新机器上关联（connect）

新机器登录后，需要关联到旧机创建的 Gist（否则 pull 会提示 "No cloud data found"）。

先在**旧机器**上执行 `takemyset cloud status` 获取 Gist ID，然后在新机器上执行：

```bash
# 登录
takemyset cloud login --token ghp_xxxxxxxxxxxx

# 关联到旧机器的 Gist
takemyset cloud connect <Gist ID>

# 例如：
takemyset cloud connect 322ca121f1a98c977218c13b3debfbc4
```

如果当前设备已关联其他 Gist，命令会提示确认（或用 `--yes` 跳过）。

### 在新机器上拉取（推荐：先 push 再 pull）

> ⚠️ **v0.1.0 重要须知**：新设备 `connect` 后没有 base manifest（同步基线），此时无论 push 还是 pull，三路合并都会退化为双路比较——所有内容不同的文件都走 `latest-wins` 直接覆盖。**第一次 push 完成后 base manifest 才会建立**，之后的同步就能正常做增量合并了。

#### 推荐操作流程（安全的增量同步）

```bash
# 1. 先看看本地和云端的差异
takemyset cloud status

# 2. 分别预览 push 和 pull 会做什么
takemyset cloud push --dry-run    # 看看 push 会上传/覆盖哪些文件
takemyset cloud pull --dry-run    # 看看 pull 会下载/覆盖哪些文件

# 3. 确认本地版本是你想保留的，先 push（建立 base manifest）
takemyset cloud push

# 4. 再 pull 获取云端独有的配置
takemyset cloud pull --yes
```

**为什么这样做？**

| 步骤 | 效果 |
|------|------|
| 先 push | ① 本地独有的文件上传到云端；② 本地与云端都有但内容不同的文件，**本地版本覆盖云端**；③ 建立 base manifest |
| 再 pull | ① 云端独有的文件下载到本地；② 因为 push 后本地和云端内容已一致，不会发生覆盖；③ 三路合并从此正常工作 |

**注意事项：**
- push 阶段，对于本地和云端都有但内容不同的文件，**本地版本会覆盖云端版本**。如果云端版本更新（比如另一台设备刚改了配置），请先确认你要保留哪个版本
- 建议在 push 前用 `--dry-run` 仔细检查，确保不会覆盖云端的重要修改
- 完成首次 push + pull 后，后续的同步就是标准的三路增量合并，无需再担心

#### 简单拉取（适用于新设备本地无重要配置的场景）

如果新设备上没有任何你想保留的本地配置，可以直接 pull：

```bash
# 预览将拉取的内容
takemyset cloud pull --dry-run

# 正式拉取
takemyset cloud pull --yes
```

> v0.2.0 将引入 `--safe` 模式（自动备份被覆盖文件）和冲突检测，届时无需手动选择操作顺序。

### 恢复跳过的依赖

某些 skill 依赖（二进制文件、node_modules）因体积过大无法通过 Gist 同步，
pull 后工具会自动检测并输出恢复步骤：

```bash
# 查看恢复指南
takemyset cloud restore-guide

# 输出 JSON 格式（供 AI agent 自动执行）
takemyset cloud restore-guide --json
```

也可以直接告诉你的 AI 助手："help me restore skill dependencies"，
它会根据恢复指南自动执行下载和安装操作。

### 查看同步状态

```bash
takemyset cloud status
```

### 智能过滤

云同步会自动跳过以下不适合 Gist 存储的内容：
- `node_modules/`、`__pycache__/`、`.git/` 等可重建目录
- 二进制文件（`.exe`、`.dll`、`.so` 等）
- 媒体文件、字体、压缩包

这些依赖通过 `restore-guide` 命令指导恢复。

---

## 命令速查表

| 命令 | 用途 | 示例 |
|------|------|------|
| `takemyset export` | 采集配置生成清单 | `takemyset export -o D:\backup` |
| `takemyset inspect` | 检查清单内容 | `takemyset inspect -f ai-setup.json` |
| `takemyset import` | 在新机还原配置 | `takemyset import -f ai-setup.json --force` |
| `takemyset rollback` | 回滚上次还原 | `takemyset rollback` |
| `takemyset snapshot` | 导出结构化快照 | `takemyset snapshot -w D:\project` |
| `takemyset diff` | 对比配置差异 | `takemyset diff -f ai-setup.json --report` |
| `takemyset cloud-sessions` | 导出云端会话 | `takemyset cloud-sessions -t TOKEN` |
| `takemyset cloud login` | GitHub PAT 鉴权 | `takemyset cloud login -t ghp_xxx` |
| `takemyset cloud connect` | 关联已有 Gist（新机） | `takemyset cloud connect <GIST_ID>` |
| `takemyset cloud push` | 推送配置到云端 | `takemyset cloud push` |
| `takemyset cloud pull` | 从云端拉取配置 | `takemyset cloud pull --yes` |
| `takemyset cloud status` | 查看同步状态 | `takemyset cloud status` |
| `takemyset cloud restore-guide` | 查看依赖恢复指南 | `takemyset cloud restore-guide --json` |

---

## 已知限制与路线图

### 当前限制（v0.1.0）

| 限制 | 影响 | 规避方式 |
|------|------|---------|
| `cloud pull` 直接覆盖本地文件 | 在 B 机 pull 时，如果 A 机 push 的版本与 B 机本地不同，会直接覆盖 B 机文件，无备份 | 采用「先 push 再 pull」流程（见[推荐操作流程](#在新机器上拉取推荐先-push-再-pull)） |
| 新设备首次同步无 base manifest | `connect` 到已有 Gist 后没有 base manifest，三路合并退化为双路，所有不同文件走 latest-wins | 先 `push` 建立 base manifest，再 `pull` 获取云端独有文件 |
| 无冲突保护 | 当两台设备同时修改同一文件，后 pull 的设备会被覆盖 | 避免同时在多台设备修改同一配置 |
| 仅同步 CodeBuddy 配置 | MVP 阶段只同步 `codebuddy` 和 `codebuddy-cn` 来源 | 其他 IDE 配置使用 `export/import` 方式迁移 |
| 国际版采集器不完整 | 国际版 CodeBuddy 缺少 Rules 和 Skills 采集器（CN 版有 6 个，国际版只有 4 个），导致规则和技能文件未被导出 | 使用 CN 版 CodeBuddy 或等待 v0.2.0 修复 |
| Memory 采集失败 | CodeBuddy 的 memory / memories 数据未能成功采集。国际版 `CodeBuddySessionsCollector` 存在但采集无结果，CN 版缺少对应采集器 | 等待 v0.2.0 完成 Memory 存储机制调研并修复 |

### v0.2.0 路线图：安全增量同步

将解决 `cloud pull` 的覆盖安全问题：

1. **自动备份** — pull 前自动备份将被修改的本地文件
2. **`--safe` 模式** — 默认行为，备份后再写入
3. **`--merge` 模式** — 对 settings.json 类文件使用键值合并
4. **`--force` 模式** — 当前行为，需显式指定
5. **冲突检测** — 本地和云端同时修改的文件标记为冲突并跳过
6. **Pull 报告** — 生成 `cloud-pull-report.md`，记录每个文件的处理结果
7. **`cloud rollback`** — 回滚上次 pull
8. **补齐国际版采集器** — 国际版 CodeBuddy 补上 Rules / Skills 采集器（与 CN 版对齐）
9. **Memory / Memories 采集** — 调研 CodeBuddy 中所有 memory、memories 相关数据的实际存储机制，设计通用采集与导入还原方案

---

## 面向 AI 的迁移指引

> **本节读者：AI Agent（Claude、GPT、Copilot 等）。**
> 当用户将本文档提供给你并要求你帮助执行迁移操作时，请严格按照以下流程执行。

### 第一步：判断当前场景

**在做任何事情之前，先确定你当前处于哪个场景。** 向用户确认，或根据以下线索自行判断：

| 判断依据 | 场景 A：旧机导出 | 场景 B：新机还原 |
|---------|----------------|----------------|
| 用户说的话 | "导出"、"备份"、"打包"、"迁走" | "还原"、"导入"、"恢复"、"迁入" |
| 本机是否有 AI IDE 在使用 | 是，这台就是日常开发机 | 是新电脑 / 刚装好系统 |
| 是否已有 `ai-setup.json` | 还没有，需要生成 | 已经有了，用户从旧机带过来的 |

确定场景后，直接跳到对应章节：
- **场景 A** → [旧机导出流程](#场景-a旧机导出流程)
- **场景 B** → [新机还原流程](#场景-b新机还原流程)

---

### 环境准备（两个场景通用）

在执行任何 takemyset 命令前，先在终端中验证环境：

```bash
# 1. 检查 Python 版本（需 ≥ 3.10）
python --version

# 2. 检查 takemyset 是否已安装
takemyset --help
```

如果 `takemyset` 命令不存在，先安装：

```bash
cd <takemyseteverywhere项目所在路径>
pip install -e .
takemyset --help   # 验证安装成功
```

---

### 场景 A：旧机导出流程

> 目标：在当前开发机上采集所有 AI IDE 配置，打包为可迁移的文件。

**A1 — 执行导出**

```bash
takemyset export
```

观察输出，确认：
- `Collected N items` 中 N > 0（如果为 0 说明没有扫描到任何 IDE 配置，需排查）
- `Bundle saved: <路径>` 记录下这个路径
- 如果有 `Attachments: <路径>` 也记录下来

**A2 — 验证导出结果**

```bash
takemyset inspect --file ai-setup.json
```

检查输出中的 `Total items` 数量和 `Type breakdown`。如果某个你预期的 IDE 类型（如 mcp、plugin）数量为 0，提醒用户可能该 IDE 未安装或路径不在默认位置。

**A3 — 生成检查报告（可选但推荐）**

```bash
takemyset inspect --file ai-setup.json --report
```

这会生成 `ai-setup-inspect.md`，可供用户审阅。

**A4 — 告知用户需要迁移的文件**

明确告诉用户需要将以下文件传输到新电脑：
1. `ai-setup.json`（必需）
2. `ai-setup.zip`（如果存在的话）

**关键提示**：这两个文件在新电脑上必须放在同一个文件夹内（文件夹位置随意，比如 `C:\temp\migrate\` 或桌面都行），因为 json 通过相对路径引用 zip。只要它俩在一起就可以。

**旧机导出到此结束。** 接下来用户需要把文件传到新电脑，并在新电脑上执行场景 B。

---

### 场景 B：新机还原流程

> 目标：在新电脑上使用旧机导出的文件还原所有 AI IDE 配置。

**B1 — 确认文件就位**

确认 `ai-setup.json`（和 `ai-setup.zip`，如果有的话）已经在新电脑上的某个目录中。切换到该目录：

```bash
cd <ai-setup.json所在的文件夹路径>
```

> 如果用户不确定文件在哪，帮助他们在常见位置搜索（桌面、下载文件夹、U 盘等）。

**B2 — 预览还原（dry-run，不写入任何文件）**

```bash
takemyset import --file ai-setup.json --dry-run
```

检查输出：
- `new: N` — 表示有 N 个文件将被新建，这是正常的
- `skip: N` — 表示有 N 个文件目标位置已存在，默认会跳过
- 如果看到 `unresolved` 或 `error`，说明有路径解析失败，需要排查

**B3 — 选择还原模式并执行**

根据场景选择合适的命令：

| 场景 | 命令 | 说明 |
|------|------|------|
| 全新电脑，目标路径基本为空 | `takemyset import --file ai-setup.json --yes` | 跳过确认，直接写入新文件 |
| 新电脑已有部分配置，只补缺 | `takemyset import --file ai-setup.json --yes` | 默认 skip 模式，已存在的不动 |
| 新电脑已有配置，想用旧机覆盖 | `takemyset import --file ai-setup.json --force --yes` | 先自动备份再覆盖 |
| 想合并 settings.json 的 AI 键值 | `takemyset import --file ai-setup.json --merge --yes` | 智能合并，保留本地路径配置 |

> **推荐**：对于大多数场景，先用 `--yes`（默认 skip 模式）导入，如果发现遗漏再用 `--force` 补一次。

**B4 — 检查还原报告**

还原完成后会在同目录生成 `ai-setup-report.md`，读取该文件检查：
- `created` 条目是否符合预期
- 是否有 `error` 或 `unresolved` 条目需要处理
- 是否有 `skipped` 条目中用户其实想要覆盖的

```bash
# 读取报告（用你能使用的工具读取该文件）
cat ai-setup-report.md        # Linux/macOS
type ai-setup-report.md       # Windows CMD
Get-Content ai-setup-report.md  # PowerShell
```

**B5 — 处理需要手动干预的项目**

报告中可能出现以下需要关注的状态：

| 状态 | 含义 | 处理方式 |
|------|------|---------|
| `unresolved` | 语义路径无法解析到本机目录 | 检查目标 IDE 是否已安装；或在 `~/.takemyset/config.toml` 的 `[paths]` 节添加自定义路径映射 |
| `target_not_found` | 目标数据库文件不存在 | 通常是 `state.vscdb` 不存在，说明目标 IDE 未初始化过，先启动一次 IDE 再重试 |
| `checksum_failed` | 内容校验失败 | 导出文件可能已损坏，建议在旧机重新 export |
| `error` | 写入失败 | 查看 Message 列的具体错误信息，常见原因：权限不足、磁盘空间不够 |

**B6 — 提醒用户手动完成的事项**

还原完成后，告知用户：
1. **敏感信息需重新填写** — API Key、Token、Password 等被自动脱敏为 `***REDACTED***` 的字段，需要在各 IDE 中重新配置
2. **IDE 扩展需重新安装** — `plugin` 类型只导出了扩展 ID 列表，实际扩展需要在 IDE 中重新安装（可参考导出的扩展列表）
3. **重启 IDE** — 配置文件写入后，需要重启对应 IDE 才能生效

**B7 — 回滚（出问题时使用）**

如果还原后发现问题，执行回滚：

```bash
takemyset rollback
```

这会把 `--force` 模式覆盖前自动备份的原始文件还原回去。回滚仅恢复被覆盖的文件，`created`（新建）的文件不会被删除。

---

### AI 操作时的注意事项

**关于命令执行**：
- 所有 `takemyset` 命令都是 CLI 命令，需要在终端/Shell 中执行
- 命令的工作目录很重要：`export` 默认输出到当前目录，`import` 的 `--file` 参数需要指向 `ai-setup.json` 的实际路径
- Windows 下路径用正斜杠 `/` 或反斜杠 `\` 均可

**关于路径解析机制**：
- takemyset 使用「语义路径」（如 `claude://rules/myRule.md`）而非绝对路径，跨平台自动适配
- 内置支持的 namespace：`claude`、`vscode`、`cursor`、`windsurf`、`kimi`、`trae`、`trae-cn`、`codebuddy`、`codebuddy-user`、`codebuddy-cn`、`codebuddy-cn-user`、`home`
- 如果用户的 IDE 安装在非标准位置，需要编辑 `~/.takemyset/config.toml`：

```toml
[paths]
"vscode://" = "D:/custom-path/Code/User/"
"cursor://" = "D:/portable/Cursor/User/"
```

**关于敏感信息**：
- 导出时，字段名包含 `key`、`token`、`secret`、`password`（不区分大小写）的值会被替换为 `***REDACTED***`
- `chat_state` 中的 `secret://` 前缀的键会被完全跳过
- 这意味着还原后用户必须重新登录各服务、重新填写 API Key

**关于 merge 模式的智能行为**：
- `settings.json` 合并时，会保留目标机器的本地路径配置（如 `terminal.integrated.shell.*`、`python.defaultInterpreterPath`、`git.path` 等），只覆盖 AI 功能相关的设置
- `chat_state` 合并时，通过 SQLite 逐键写入 `state.vscdb`，而非直接覆盖文件，更安全

**关于错误处理**：
- 单个条目失败不会阻塞整体还原流程，会记录到报告中继续处理剩余条目
- 如果 `export` 时某个 Collector 失败（如 IDE 未安装），会打印 `[warn]` 警告并跳过，不影响其他 IDE 的采集

### 完整操作示例（AI 可直接参考执行）

以下是一个从头到尾的完整操作示例：

```
=== 场景 A：旧机（Windows）===

> cd D:\codework\takemyseteverywhere
> pip install -e .
> takemyset export --output D:\backup
[export] Collected 103 items.
[export] Bundle saved: D:\backup\ai-setup.json
[export] Attachments: D:\backup\ai-setup.zip

> takemyset inspect --file D:\backup\ai-setup.json
Total items: 103
Type breakdown:
  mcp: 12, plugin: 45, rule: 8, ...

用户将 D:\backup\ai-setup.json 和 D:\backup\ai-setup.zip
复制到新电脑的 C:\temp\migrate\ 目录（放同一个文件夹即可）

=== 场景 B：新机（Windows 或 macOS 或 Linux）===

> cd C:\temp\migrate
> takemyset import --file ai-setup.json --dry-run
[import] Preview: new: 87, skip: 16

> takemyset import --file ai-setup.json --yes
[import] Complete: created: 87, skipped: 16
[import] Report: C:\temp\migrate\ai-setup-report.md

用户手动完成：
1. 重新填写各 IDE 的 API Key
2. 在 VS Code / Cursor 等中安装扩展
3. 重启所有 IDE
```
