# 变更提案：安全增量 Pull

## 背景

v0.1.0 的 `cloud pull` 存在一个重要的安全隐患：当执行 `execute_pull` 时，对于计划中标记为 `update` 的文件，直接 `write_bytes()` 覆盖本地文件，不做任何备份。

### 问题场景

1. **公司 → 家里**：在公司 push 了配置，回家 pull，家里修改过的配置被直接覆盖，无法恢复
2. **新设备首次 pull**：`connect` 到 Gist 后，由于无 base snapshot，所有 sha256 不同的文件全部走 `latest-wins` 覆盖
3. **双向修改**：两台设备同时修改了同一文件，后 pull 的设备丢失修改

### 根因分析

```
sync_engine.py → execute_pull():
    L276: resolved.write_bytes(base64.b64decode(content_b64))  # 直接覆盖，无备份
```

对比 `installer.py` 的 `apply(force=True)` 已经有完善的备份机制（`~/.takemyset/backups/`），但 `execute_pull` 没有复用这套逻辑。

## 变更目标

使 `cloud pull` 的安全性与 `import --force` 对齐，同时保持增量同步的高效性。

## 详细设计

### 1. Pull 模式

| 模式 | 参数 | 默认 | 行为 |
|------|------|------|------|
| Safe | `--safe` | ✅ 默认 | update 前备份原文件到 `~/.takemyset/backups/cloud-pull-<timestamp>/` |
| Merge | `--merge` | | 对 settings_ai.json 用键值合并，其他文件 safe 模式 |
| Force | `--force` | | 当前行为，直接覆盖不备份（需显式指定） |

### 2. 冲突检测增强

当前的三路合并在 base 缺失时的 fallback 太激进。改进：

```
当 base_entry 不存在（首次 pull 或 base 丢失）时：
  - 如果 local sha256 != remote sha256：
    - 标记为 "conflict"（而非 "update"）
    - 默认行为：跳过，输出警告
    - --force 模式：覆盖
    - --merge 模式：尝试合并（仅 settings 类），其他跳过
```

### 3. 备份机制

复用 `installer.py` 的 `BACKUP_ROOT` 机制：

```python
BACKUP_ROOT = Path.home() / ".takemyset" / "backups"

def _backup_before_pull(resolved: Path, timestamp: str) -> Path:
    backup_dir = BACKUP_ROOT / f"cloud-pull-{timestamp}"
    # 保留目录结构
    rel = resolved.relative_to(resolved.anchor)
    dest = backup_dir / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(resolved, dest)
    return dest
```

### 4. Pull 报告

pull 完成后生成 `~/.takemyset/cloud-pull-report.md`：

```markdown
# Cloud Pull Report
Time: 2026-04-09T10:30:00+08:00
Device: LAPTOP/Windows
Gist: abc123

| Item ID | Action | Target Path | Backup |
|---------|--------|-------------|--------|
| codebuddy_rule_foo | created | codebuddy://rules/foo.md | - |
| codebuddy_mcp_json | updated | codebuddy://mcp.json | ~/.takemyset/backups/cloud-pull-.../mcp.json |
| codebuddy_settings | conflict | codebuddy-user://settings.json | skipped |
```

### 5. Cloud Rollback

新增 `takemyset cloud rollback` 命令，从 `backups/cloud-pull-*` 恢复最近一次 pull 的备份。

## 实现范围

| 文件 | 变更 |
|------|------|
| `sync_engine.py` | `execute_pull` 新增 `mode` 参数（safe/merge/force），添加备份逻辑 |
| `sync_engine.py` | `compute_pull_plan` 冲突检测增强，新增 `conflict` action 类型 |
| `cloud_commands.py` | `cmd_cloud_pull` 新增 `--safe`/`--merge`/`--force` 参数 |
| `cloud_commands.py` | 新增 `cmd_cloud_rollback` |
| `cli/main.py` | 注册新参数和 rollback 命令 |
| `tests/test_sync_engine.py` | 新增备份和冲突测试 |

## 验收标准

1. `cloud pull`（默认/`--safe`）在覆盖文件前自动备份
2. 首次 pull（无 base）时，冲突文件不自动覆盖
3. `cloud pull --force` 保持现有行为
4. `cloud rollback` 能恢复最近一次 pull 的备份
5. Pull 报告生成并包含完整操作记录
6. 现有测试不回归
