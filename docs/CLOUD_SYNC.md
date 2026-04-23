# takemyset 云端同步使用说明

本文档只讲 `cloud push` 和 `cloud pull` 两个命令。其他子命令（`export` / `import` / `snapshot` 等）请参考 [USAGE_GUIDE.md](../USAGE_GUIDE.md)。

---

## 一、前置依赖

### 1. 安装 takemyset

在需要同步配置的**每一台机器**上都要安装：

```bash
pip install -e .
```

安装后确认命令可用：

```bash
takemyset --version
```

### 2. 准备 GitHub Personal Access Token（PAT）

云同步使用 GitHub Gist 作为存储后端，需要一个带 `gist` 权限的 PAT。

**生成步骤：**

1. 打开 <https://github.com/settings/tokens>
2. 点击 **Generate new token → Generate new token (classic)**
3. Note 填写任意名称，例如 `takemyset-cloud-sync`
4. Expiration 按需选择（建议 90 天以上）
5. Scopes **只勾选 `gist`**（其他权限一律不要）
6. 点击底部 **Generate token**
7. 复制生成的 `ghp_xxxxxxxxxxxx...`（**离开页面后就看不到了**）

> PAT 相当于账号钥匙，不要提交到仓库、不要发到聊天群。

### 3. 在每台机器上登录

```bash
takemyset cloud login --token ghp_xxxxxxxxxxxx
```

成功后 token 会保存到 `~/.takemyset/cloud_credentials.json`（仅当前用户可读）。

验证登录状态：

```bash
takemyset cloud status
```

### 4.（可选但推荐）准备一个密码（passphrase）

密码用来给 Gist 打标签，免去复制冗长 Gist ID。

**格式规则：**

- 长度 ≥ 6
- 只允许 ASCII 字母和数字
- **必须同时含字母和数字**
- 大小写不敏感（`Dev42X9` 等价于 `dev42x9`）

合法示例：`dev42x9`、`laptop2025`、`k9m3x7`
非法示例：`abcdef`（无数字）、`123456`（无字母）、`ab12`（不足 6 位）、`dev-42x9`（含连字符）

> 密码只是**发现标识**，不是访问凭证——真正的访问控制仍由 PAT 决定。可以和队友口头分享。

---

## 二、Push：把本机配置推到云端

### 场景

你刚在机器 A 上配好一套顺手的 AI 开发环境（CodeBuddy / Claude Code / VS Code 等），希望备份到云，稍后在机器 B 上恢复。

### 步骤

#### 步骤 1：查看当前本地/云端状态

```bash
takemyset cloud status
```

首次使用时应显示 `Not connected to any Gist`。

#### 步骤 2：预览将要推送的内容

`--dry-run` 只打印会做什么，**不会修改任何东西**。

```bash
takemyset cloud push --dry-run
```

输出示例（条目数量视你的本地配置而定）：

```
[cloud push] Dry run
  add  codebuddy-cn://rules/python.md      (new)
  add  claude://skills/refactor.md          (new)
  ...
```

确认列表里没有不该上传的东西。

#### 步骤 3：正式推送（首次使用带密码）

```bash
takemyset cloud push --passphrase dev42x9
```

首次 push 会：

1. 在你的 GitHub 账号下**新建一个 Gist**
2. 把采集到的配置写入 Gist
3. 将 Gist description 设置为 `takemyset:dev42x9`
4. 把 `gist_id` 和 `passphrase` 记录到 `~/.takemyset/cloud_state.json`

输出最后会打印 Gist ID，例如：

```
[cloud] Pushed to Gist 322ca121f1a98c977218c13b3debfbc4
[cloud] Passphrase: dev42x9
```

#### 步骤 4：后续增量推送

同一台机器上后续 push 不需要再传 `--passphrase`，state 里已经记住了：

```bash
takemyset cloud push
```

只有**变化的文件**会被上传或删除，未变动的条目不会重复传输。

### 常见错误

| 情况 | 错误信息 | 解决方法 |
|------|----------|----------|
| PAT 未登录 | `No cloud credentials` | 执行 `takemyset cloud login --token ...` |
| PAT 权限不足 | `GistError: 404` / `403` | 重新生成 PAT，勾选 `gist` 权限 |
| 密码格式不合法 | `[cloud push] passphrase must be ≥ 6 chars ...` | 改成合法格式（字母+数字、≥6 位） |
| 密码已被其他 Gist 占用 | `[cloud push] passphrase 'dev42x9' already used by Gist <id>` | 换一个密码，或手工删除冲突的 Gist |

---

## 三、Pull：在另一台机器上拉取配置

### 场景

新机器 B 已完成前置依赖（安装 + 登录），现在要把机器 A push 到云端的配置恢复过来。

### 步骤

#### 步骤 1：确认已登录

```bash
takemyset cloud status
```

应显示 `Logged in as <username>`，但 `gist_id` 还是空的。

#### 步骤 2：预览将要拉取的内容（用密码）

```bash
takemyset cloud pull dev42x9 --dry-run
```

这一步会：

1. 用密码去 GitHub 查找带 `takemyset:dev42x9` 标记的 Gist
2. 找到后打印将要下载 / 覆盖 / 删除的条目，**但不落盘**

> 如果你没有用密码，直接改用 Gist ID：
> ```bash
> takemyset cloud connect 322ca121f1a98c977218c13b3debfbc4
> takemyset cloud pull --dry-run
> ```

#### 步骤 3：正式拉取

```bash
takemyset cloud pull dev42x9 --yes
```

`--yes` 表示跳过交互式确认。完成后 state 里会记下 `gist_id` + `passphrase`，之后再 pull 只写 `takemyset cloud pull` 即可。

#### 步骤 4：按需恢复跳过的依赖

大体积二进制、`node_modules` 等不会被 Gist 同步，pull 完成后执行：

```bash
takemyset cloud restore-guide
```

按输出指示手工安装即可。

### ⚠️ v0.1.0 重要须知

当前 `cloud pull` 对**需要更新的文件直接覆盖，不会自动备份**。

**推荐流程：新机器 pull 前先 push**

如果新机器 B 上已经有你想保留的本地配置，按以下顺序操作，避免被云端版本覆盖：

```bash
# B 机：先把本机配置 push 到云端（同一个 Gist/密码）
takemyset cloud push --passphrase dev42x9    # 如果 B 机还没关联
# 或
takemyset cloud pull dev42x9 --dry-run       # 先看看会被覆盖什么，再决定

# 如果 dry-run 显示没有致命冲突
takemyset cloud pull dev42x9 --yes
```

> v0.2.0 将引入 `--safe` 模式（自动备份）和冲突检测，届时这一节可删除。

### 常见错误

| 情况 | 错误信息 | 解决方法 |
|------|----------|----------|
| 密码无匹配 | `[cloud pull] no Gist matches passphrase 'xxx'` | 确认源机器已成功 push；或核对密码拼写 |
| 密码匹配多个 Gist | `[cloud pull] passphrase 'xxx' matches multiple Gists: ...` | 删除多余的 Gist，保证一个密码对应一个 Gist |
| 尚未关联也没给密码 | `[cloud pull] not connected; pass <passphrase> or run cloud connect first` | 加上密码参数，或先 `cloud connect <gist-id>` |

---

## 四、完整示例：两台机器之间同步

```bash
# ── 机器 A（源）─────────────────────────────
pip install -e .
takemyset cloud login --token ghp_AAAA...
takemyset cloud push --dry-run
takemyset cloud push --passphrase dev42x9
takemyset cloud status        # 记下 Gist ID，备用

# ── 机器 B（目标）────────────────────────────
pip install -e .
takemyset cloud login --token ghp_BBBB...    # 可以是同一个 PAT，也可以是另一个账号下能访问该 Gist 的 PAT
takemyset cloud pull dev42x9 --dry-run
takemyset cloud pull dev42x9 --yes
takemyset cloud restore-guide
```

后续两台机器都只需要：

```bash
takemyset cloud push          # 把本机改动推上去
takemyset cloud pull --yes    # 把另一台的改动拉下来
```

---

## 五、命令速查

| 命令 | 作用 |
|------|------|
| `cloud login --token <PAT>` | 保存 GitHub PAT |
| `cloud push --dry-run` | 预览要推送的内容 |
| `cloud push --passphrase <pass>` | 首次推送并打密码标签 |
| `cloud push` | 后续增量推送 |
| `cloud pull <pass> --dry-run` | 用密码预览要拉取的内容 |
| `cloud pull <pass> --yes` | 用密码正式拉取 |
| `cloud pull --yes` | 已关联后直接拉取 |
| `cloud status` | 查看登录 / Gist / 密码状态 |
| `cloud restore-guide` | 查看 pull 后的依赖恢复步骤 |
