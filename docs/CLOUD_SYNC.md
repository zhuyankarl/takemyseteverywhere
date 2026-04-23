# takemyset 云端同步使用说明（零基础版）

本文档只讲 `cloud push`（把本机配置上传到云）和 `cloud pull`（把云端配置下载到本机）。适合**从未用过命令行、也没装过 Python** 的用户在一台全新电脑上从头跟着做。

> 其他子命令（`export` / `import` / `snapshot` 等）请参考 [USAGE_GUIDE.md](../USAGE_GUIDE.md)。

---

## 零、开始之前：你需要准备什么

- 一台能联网的电脑（Windows 10/11、macOS 或 Linux 均可）
- 一个 GitHub 账号（没有就去 <https://github.com/signup> 注册，免费）
- 大约 20 分钟

> 整个过程全部在**终端（Terminal / PowerShell）**里敲命令完成。下面每一步都会告诉你怎么打开终端、敲什么、看到什么结果算成功。

### 如何打开终端

| 操作系统 | 怎么打开 |
|----------|----------|
| **Windows 10/11** | 按下 `Win` 键，输入 `PowerShell`，回车 |
| **macOS** | 按下 `⌘ + Space`，输入 `Terminal`，回车 |
| **Linux** | `Ctrl + Alt + T`（大多数发行版） |

打开后会看到一个黑色 / 白色窗口里有一个闪烁的光标。下面所有代码块里的命令，都**逐行复制粘贴**进这个窗口、按回车执行即可。

> **粘贴小技巧：** Windows PowerShell 里用鼠标右键粘贴；macOS/Linux 用 `Cmd/Ctrl + Shift + V`。

---

## 一、前置依赖（只在新电脑上做一次）

### 1.1 安装 Python（3.10 及以上）

先在终端里敲：

```bash
python --version
```

如果显示 `Python 3.10.x` 或更高版本，跳到 1.2。否则按下表安装：

| 系统 | 安装方式 |
|------|----------|
| **Windows** | 去 <https://www.python.org/downloads/> 下载最新 Python 安装包，**安装第一步务必勾选 ☑️ "Add python.exe to PATH"**，再点 Install Now |
| **macOS** | 先装 Homebrew（<https://brew.sh>），然后 `brew install python` |
| **Ubuntu/Debian** | `sudo apt update && sudo apt install -y python3 python3-venv python3-pip` |

安装完**关掉终端窗口、重新打开**，再次 `python --version` 验证。

> Windows 上如果看到 `Python was not found; run without arguments to install from the Microsoft Store`，说明 PATH 没配好。请回到安装器重新运行并勾选 Add to PATH。

### 1.2 安装 Git

```bash
git --version
```

看到版本号就 OK。否则：

| 系统 | 安装方式 |
|------|----------|
| **Windows** | 下载 <https://git-scm.com/download/win>，一路 Next 默认安装即可 |
| **macOS** | `brew install git`（或首次运行 `git` 时系统会弹窗引导安装 Xcode Command Line Tools） |
| **Ubuntu/Debian** | `sudo apt install -y git` |

### 1.3 克隆仓库 + 创建虚拟环境 + 安装 takemyset

下面的命令**依次执行**。任何一步报错都先解决再继续，不要跳过。

```bash
# 1) 克隆代码仓库到你用户目录下（也可以放在别处）
cd ~
git clone https://github.com/zhuyankarl/codework.git
cd codework/takemyseteverywhere
```

> Windows PowerShell 里 `cd ~` 同样有效，相当于 `cd $HOME`。

```bash
# 2) 为本项目创建一个独立的 Python 环境（叫 .venv），避免污染系统 Python
python -m venv .venv
```

```bash
# 3) 激活这个环境（激活后提示符前面会出现 (.venv) 前缀）
#    Windows PowerShell：
.\.venv\Scripts\Activate.ps1
#    macOS / Linux：
#    source .venv/bin/activate
```

> **Windows 首次激活报错 "running scripts is disabled on this system"？**
> 这是 PowerShell 的默认安全策略。**只需执行一次**下面的命令（允许运行用户自己的脚本，但仍拒绝网上下载的未签名脚本）：
>
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
> ```
>
> 回答 `Y` 确认后，再重新执行 `Activate.ps1` 就可以了。

```bash
# 4) 安装 takemyset（可编辑模式）
python -m pip install -e .
```

> 这里用 `python -m pip` 而不是 `pip`，可以避免 "`pip` 不在 PATH 里" 的各种坑。

```bash
# 5) 验证安装
takemyset --help
```

看到一份使用帮助（列出 `export / import / cloud / ...` 子命令）就说明安装成功。

> **⚠️ 以后每次打开新终端窗口，想继续用 takemyset，都要先：**
>
> ```bash
> cd ~/codework/takemyseteverywhere
> .\.venv\Scripts\Activate.ps1    # Windows；*nix 用 source .venv/bin/activate
> ```
>
> **否则 `takemyset` 命令会提示"找不到"。** 看到提示符前有 `(.venv)` 才算激活好了。

### 1.4 申请一个 GitHub Personal Access Token（PAT）

云同步用 GitHub Gist 作为存储空间，需要一个只带 **gist 权限**的 token 来授权 takemyset 访问你的 Gist。

**步骤：**

1. 用浏览器打开 <https://github.com/settings/tokens>（没登录会先让你登录）
2. 点击右上角 **Generate new token → Generate new token (classic)**
3. **Note**：填个好记的名字，例如 `takemyset-cloud-sync`
4. **Expiration**：建议选 90 天或以上
5. **Select scopes**：**只勾选 `gist`**（下方别的一律不要勾）
6. 拉到最底点 **Generate token**
7. 新页面会出现一串 `ghp_xxxxxxxxxxxxxxxxxxxxxxxx`。**立刻复制**并先粘贴到记事本里——离开这个页面就永远看不到了

> 🔒 **安全提示：** PAT 相当于账号钥匙，只用于你自己的机器。不要提交到任何 Git 仓库、不要发到微信 / QQ / Discord。丢失或泄露了就回 tokens 页面把它 Revoke 掉再重新生成。

### 1.5 在当前机器上登录

回到已激活 venv 的终端，执行：

```bash
takemyset cloud login --token ghp_你刚才复制的那串
```

成功应看到：

```
[cloud] Logged in as: <你的 GitHub 用户名>
[cloud] Credentials saved to: C:\Users\你\.takemyset\cloud_credentials.json
```

> 凭证保存在 **`%USERPROFILE%\.takemyset\`**（Windows）或 **`~/.takemyset/`**（mac/Linux），只有当前用户可读。

### 1.6（强烈推荐）想好一个"密码"（passphrase）

这个"密码"不是拿来加密的，而是给你的云端 Gist 起个**容易记的标签**，免得每次在新电脑上都要去复制那串 32 位长的 Gist ID。

**格式规则：**

- 长度 **≥ 6**
- 只允许 **ASCII 字母和数字**（不能含空格、中划线、下划线、中文等）
- **必须同时含字母和数字**
- 不区分大小写（`Dev42X9` 与 `dev42x9` 等价）

✅ 合法示例：`dev42x9`、`laptop2025`、`k9m3x7`、`karl0423`
❌ 非法示例：`abcdef`（无数字）、`123456`（无字母）、`ab12`（不足 6 位）、`dev-42x9`（含连字符）、`开发2025`（含中文）

> 密码**不是凭证**，只是发现标识。真正的访问控制仍由 PAT 决定——没有 PAT，光知道密码访问不了你的 Gist。所以密码可以口头 / 聊天告诉队友。

想好一个先记下来，下面会用到。本文档用 `dev42x9` 演示。

---

## 二、Push：把当前电脑的配置上传到云端

### 场景

你刚在**机器 A**（通常是旧电脑、主力电脑）上配好了顺手的 AI 开发环境（CodeBuddy / Claude Code / VS Code 等），想把这些配置备份到云，之后换电脑时能快速恢复。

### 前提

机器 A 已经完成【一、前置依赖】的全部步骤，`takemyset --help` 能正常输出，`takemyset cloud login` 已执行过。

### 步骤

#### 步骤 1：查看当前状态

```bash
takemyset cloud status
```

首次使用时大致会看到：

```
[cloud] Device: <随机生成的设备 ID>
[cloud] Gist ID: (none)
[cloud] Last push: (never)
[cloud] Last pull: (never)

[cloud] No cloud data. Run `takemyset cloud push` to initialize.
```

这些都是正常的——还没 push 过，云端自然是空的。

#### 步骤 2：预览将要上传的内容（绝不改动任何东西）

```bash
takemyset cloud push --dry-run
```

会打印一份 plan，列出所有将被上传的条目，例如：

```
[cloud push] Collecting local config...
[cloud push] 48 CodeBuddy items (from 126 total)

[cloud push] Plan: 48 add, 0 update, 0 skip
  + codebuddy-cn://rules/python.md (new)
  + claude://skills/refactor.md (new)
  ...

[cloud push] Dry-run complete. No changes made.
```

**请花 30 秒扫一眼列表**，确认没有误把不想同步的东西列进去（比如某些私有项目的临时规则）。

#### 步骤 3：正式推送（首次使用带上密码）

```bash
takemyset cloud push --passphrase dev42x9
```

首次 push 会依次做：

1. 在你的 GitHub 账号下**新建一个 Gist**（默认 secret Gist，不公开）
2. 把采集到的配置文件上传到 Gist
3. 将 Gist 的 description 设置为 `takemyset:dev42x9`（这就是后面能用密码找到它的关键）
4. 把 `gist_id` 和 `passphrase` 记录到本机 `~/.takemyset/cloud_state.json`

成功结束大致会看到：

```
[cloud push] Uploading...
[cloud push] Done. Gist ID: 322ca121f1a98c977218c13b3debfbc4
[cloud push] Passphrase: dev42x9
```

> 把这个 Gist ID 和密码都抄在笔记里。密码用于换电脑拉取；Gist ID 是兜底方案（万一密码忘了，也能直接用它）。

#### 步骤 4（可选）：去 GitHub 网页确认

浏览器打开 <https://gist.github.com/>，应能看到一个新 Gist，描述是 `takemyset:dev42x9`，里面有一堆 JSON / Markdown 文件。

#### 步骤 5：日常增量推送

**同一台机器**上之后再改了本地配置，只需：

```bash
takemyset cloud push
```

不需要再传 `--passphrase`，本地 state 已经记住了。只有**变化的文件**会被重传，未变动的条目不会重复传输。

### 常见错误与对策

| 现象 | 原因 | 解决 |
|------|------|------|
| `[error] Not logged in. Run takemyset cloud login ...` | 还没登录或 venv 未激活 | 确认看到 `(.venv)` 前缀，然后 `takemyset cloud login --token ...` |
| `GistError: 404` / `403` | PAT 没勾 `gist` 权限，或 token 已过期 | 回 GitHub tokens 页面重新生成，勾上 gist，再 `cloud login` 一次 |
| `[cloud push] passphrase must be at least 6 characters long` / `... must contain only ASCII letters and digits` / `... must contain at least one letter` / `... at least one digit` | 密码格式不合法 | 按 1.6 的规则改（字母+数字、≥6 位、无特殊字符） |
| `[cloud push] Passphrase 'dev42x9' is already used by another Gist (<id>)` / `Multiple Gists already advertise passphrase ...` | 云端已有别的 Gist 占用了同一密码 | 换个密码再试；或按提示 `takemyset cloud connect --passphrase dev42x9` 关联到现有 Gist；或手工去 GitHub 删掉冲突的 Gist |
| `takemyset: command not found` / `not recognized` | venv 没激活，或开新终端忘了激活 | `cd` 回项目目录，重新 `Activate.ps1` 或 `source .venv/bin/activate` |

---

## 三、Pull：在另一台电脑上拉取配置

### 场景

**机器 B** 是你刚到手的新电脑（或同事的电脑）。你希望把机器 A 已经推到云端的那套配置恢复过来。

### 前提

机器 B 已经完成【一、前置依赖】全部步骤，并且：

- 已 `takemyset cloud login` 成功（用**能读到那个 Gist 的** PAT——通常就是机器 A 用的那个 GitHub 账号的 PAT）
- 你手头有机器 A push 时用的那个**密码**（本文档示例 `dev42x9`）

### 步骤

#### 步骤 1：确认登录状态

```bash
takemyset cloud status
```

应该看到 `Gist ID: (none)` —— 新机器还没关联过任何 Gist，这是正常的。如果连 `[error] Not logged in` 都跳出来，说明没登录，回 1.5 做登录。

#### 步骤 2：预览将要拉取的内容（不落盘）

```bash
takemyset cloud pull dev42x9 --dry-run
```

这步会：

1. 用密码 `dev42x9` 去 GitHub 找带 `takemyset:dev42x9` 标记的 Gist
2. 找到后打印将要下载 / 覆盖 / 删除的条目，但**不会真的写磁盘**

如果预览里发现会**覆盖你不想丢的本地文件**，**先别按下一步**，去看 "⚠️ v0.1.0 重要须知" 一节。

> 如果忘了密码但记得 Gist ID，可用：
>
> ```bash
> takemyset cloud connect 322ca121f1a98c977218c13b3debfbc4
> takemyset cloud pull --dry-run
> ```

#### 步骤 3：正式拉取

```bash
takemyset cloud pull dev42x9 --yes
```

`--yes` 表示跳过交互确认。完成后 state 里会记下 `gist_id` + `passphrase`，之后在**这台机器上**再拉取只需要：

```bash
takemyset cloud pull --yes
```

#### 步骤 4：按需恢复跳过的依赖

大体积二进制、`node_modules` 之类**不会**被 Gist 同步。pull 完成后执行：

```bash
takemyset cloud restore-guide
```

按输出指示手工装依赖（例如 `npm install`、下载某个模型权重等）即可。

### ⚠️ v0.1.0 重要须知（一定要读）

当前 `cloud pull` **会直接覆盖需要更新的文件，不会自动备份**。

#### 情况 A：机器 B 是全新电脑，本地没有你想保留的配置

直接 pull 即可，一步到位。

#### 情况 B：机器 B 已经有一些你想保留的本地配置

**推荐"先 push 再 pull"**：

```bash
# 1) 先把 B 机的本地配置也推到同一个 Gist（同一密码会自动识别为同一个 Gist）
takemyset cloud push --passphrase dev42x9
#    如果 push 提示 "already used by Gist <id>" 且那个 id 就是 A 机的 Gist，说明识别成功；
#    否则说明存在冲突，需要先处理。

# 2) 预览要拉什么，看看有没有可接受的覆盖
takemyset cloud pull dev42x9 --dry-run

# 3) 没问题就正式拉
takemyset cloud pull dev42x9 --yes
```

> v0.2.0 将引入 `--safe` 模式（自动备份被覆盖文件）和冲突检测，届时这一节可简化。

### 常见错误与对策

| 现象 | 原因 | 解决 |
|------|------|------|
| `[cloud pull] No Gist found for passphrase '...'` | 源机器还没 push，或密码拼错，或登录的 PAT 看不到那个 Gist | 确认机器 A 已成功 push；核对密码；确认两端用的是同一个 GitHub 账号的 PAT |
| `[cloud pull] Multiple Gists match passphrase '...': <id1>, <id2>` | 云端有多个 Gist 被贴了同一密码（通常是以前试验留下的） | 去 <https://gist.github.com/> 删除多余的 Gist，只保留一个 |
| `[cloud pull] Not connected to any Gist` | 没给密码也没 connect 过 | 命令里加上密码参数，或先 `takemyset cloud connect <gist-id>` |
| `Not logged in` | PAT 没登录 | 回 1.5 做登录 |

---

## 四、完整示例：从两台全新电脑开始同步

以下是一个**从零到完成同步**的完整命令流，每条都能直接照敲。示例密码为 `dev42x9`。

### 机器 A（源，已有你想同步的配置）

```bash
# 装 Python / Git 后，重新打开终端
cd ~
git clone https://github.com/zhuyankarl/codework.git
cd codework/takemyseteverywhere
python -m venv .venv
# Windows
.\.venv\Scripts\Activate.ps1
# macOS/Linux（选上面一个）
# source .venv/bin/activate

python -m pip install -e .
takemyset --help                                 # 验证

takemyset cloud login --token ghp_AAAA...        # 替换成你的 PAT
takemyset cloud push --dry-run                   # 看清楚要传什么
takemyset cloud push --passphrase dev42x9        # 正式推送
takemyset cloud status                           # 记下 Gist ID 留底
```

### 机器 B（目标，全新电脑）

```bash
# 装 Python / Git 后，重新打开终端
cd ~
git clone https://github.com/zhuyankarl/codework.git
cd codework/takemyseteverywhere
python -m venv .venv
.\.venv\Scripts\Activate.ps1                     # 或 source .venv/bin/activate

python -m pip install -e .
takemyset --help

takemyset cloud login --token ghp_BBBB...        # 同一 GitHub 账号的 PAT（可以就是机器 A 用的那个）
takemyset cloud pull dev42x9 --dry-run           # 看看会拉到什么 / 覆盖什么
takemyset cloud pull dev42x9 --yes               # 正式拉取
takemyset cloud restore-guide                    # 按提示装二进制 / node_modules 等依赖
```

### 日常使用（两台机器都已完成初始化后）

每次想同步时，**记得先激活 venv**，然后：

```bash
takemyset cloud push          # 把本机改动推上去
takemyset cloud pull --yes    # 把另一台的改动拉下来
```

---

## 五、命令速查

| 命令 | 作用 |
|------|------|
| `takemyset cloud login --token <PAT>` | 保存 GitHub PAT |
| `takemyset cloud status` | 查看登录 / Gist / 密码 / 上次同步时间 |
| `takemyset cloud push --dry-run` | 预览要推送的内容 |
| `takemyset cloud push --passphrase <pass>` | 首次推送并打密码标签 |
| `takemyset cloud push` | 日常增量推送 |
| `takemyset cloud pull <pass> --dry-run` | 用密码预览要拉取的内容 |
| `takemyset cloud pull <pass> --yes` | 用密码正式拉取 |
| `takemyset cloud pull --yes` | 已关联后再次拉取 |
| `takemyset cloud connect <gist-id>` | 用裸 Gist ID 关联（密码方案的兜底） |
| `takemyset cloud restore-guide` | 查看 pull 后的依赖恢复步骤 |
| `takemyset cloud logout` | 删除本机保存的 PAT |

---

## 六、故障排查速查

| 问题 | 去哪看 |
|------|--------|
| `takemyset: command not found / not recognized` | venv 没激活。`cd` 回项目目录 → 重新 Activate |
| PowerShell "running scripts is disabled" | 见 1.3 步骤 3 的 `Set-ExecutionPolicy` |
| `python: command not found` | 没装 Python 或没勾 Add to PATH，见 1.1 |
| `git: command not found` | 没装 Git，见 1.2 |
| Push 报 `403` / `404` | PAT 过期或没 `gist` 权限，见 1.4 重新生成 |
| 密码格式错 | 见 1.6 的规则 |
| Pull 提示 no match / multi match | 见第三节 "常见错误" |
# takemyset 云端同步使用说明

本文档只讲 `cloud push` 和 `cloud pull` 两个命令。其他子命令（`export` / `import` / `snapshot` 等）请参考 [USAGE_GUIDE.md](../USAGE_GUIDE.md)。

---

## 一、前置依赖

### 1. 安装 takemyset

在需要同步配置的**每一台机器**上都要安装。目前仓库未发布到 PyPI，只能从源码安装，需先克隆仓库并 `cd` 到项目根目录（包含 `pyproject.toml` 的那一层），再执行 `pip install -e .`：

```bash
# 1) 克隆仓库到任意位置
git clone https://github.com/zhuyankarl/codework.git
cd codework/takemyseteverywhere        # 必须进到含 pyproject.toml 的目录

# 2) （推荐）创建并激活虚拟环境
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

# 3) 以可编辑模式安装（用 python -m pip 最稳，无需担心 pip 是否在 PATH 中）
python -m pip install -e .
```

> - `.` 代表"当前目录"。如果不在含 `pyproject.toml` 的目录下执行，会报 `ERROR: file:///... does not appear to be a Python project`。
> - 如果报 `python: command not found`，说明 Python 未安装或未加入 PATH。Windows 下去 <https://www.python.org/downloads/> 安装时**务必勾选 "Add python.exe to PATH"**；Linux 用 `sudo apt install python3 python3-venv python3-pip`。
> - 激活了 venv 之后，`pip` 和 `python -m pip` 等价，都指向 venv 内部的 pip。

安装后在**同一个虚拟环境下**确认命令可用：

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
git clone https://github.com/zhuyankarl/codework.git
cd codework/takemyseteverywhere
python -m venv .venv && .\.venv\Scripts\Activate.ps1   # Windows；*nix 用 source .venv/bin/activate
python -m pip install -e .
takemyset cloud login --token ghp_AAAA...
takemyset cloud push --dry-run
takemyset cloud push --passphrase dev42x9
takemyset cloud status        # 记下 Gist ID，备用

# ── 机器 B（目标）────────────────────────────
git clone https://github.com/zhuyankarl/codework.git
cd codework/takemyseteverywhere
python -m venv .venv && .\.venv\Scripts\Activate.ps1
python -m pip install -e .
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
