# 导入所有采集器，触发 @CollectorRegistry.register 装饰器
from takemyset.collectors import (  # noqa: F401
    vscode_mcp,
    vscode_plugins,
    claude_rules,
    claude_skills,
    claude_agents,
    kimi_skills,
    trae,
    codebuddy,
    codebuddy_cn,
    codebuddy_snippets,
    workspace_files,
)
from takemyset.collectors.base import Collector, CollectorRegistry, redact_dict

__all__ = ["Collector", "CollectorRegistry", "redact_dict"]
