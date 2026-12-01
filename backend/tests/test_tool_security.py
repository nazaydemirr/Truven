import time

import pytest

from app.core.errors import ErrorCode, TruvenError
from app.tools.registry import ToolRegistry, ToolSpec
from app.tools.sandbox import SandboxExecutor


def test_sandbox_executes_only_allowlisted_registered_tool_with_valid_arguments():
    registry = ToolRegistry()
    registry.register(ToolSpec("row_count", "1", {"rows": list}, {"count": int}, 100, {"cpu_ms": 100}))
    executor = SandboxExecutor(registry)

    result = executor.execute("row_count", {"rows": ["a", "b"]}, lambda rows: {"count": len(rows)})

    assert result == {"count": 2}


def test_sandbox_rejects_shell_like_unknown_tool_and_schema_extra_fields():
    registry = ToolRegistry()
    registry.register(ToolSpec("row_count", "1", {"rows": list}, {"count": int}, 100, {"cpu_ms": 100}))
    executor = SandboxExecutor(registry)

    with pytest.raises(TruvenError) as unknown:
        executor.execute("python -c 'import os'", {}, lambda: {})
    with pytest.raises(TruvenError) as invalid:
        executor.execute("row_count", {"rows": [], "sql": "SELECT * FROM users"}, lambda rows: {"count": len(rows)})

    assert unknown.value.code == ErrorCode.TOOL_VALIDATION_ERROR
    assert invalid.value.code == ErrorCode.TOOL_VALIDATION_ERROR


def test_sandbox_returns_safe_timeout_without_running_unbounded_tool():
    registry = ToolRegistry()
    registry.register(ToolSpec("slow_count", "1", {}, {"count": int}, 1, {"cpu_ms": 1}))
    executor = SandboxExecutor(registry)

    with pytest.raises(TruvenError) as failure:
        executor.execute("slow_count", {}, lambda: (time.sleep(0.02), {"count": 1})[1])

    assert failure.value.code == ErrorCode.TOOL_TIMEOUT
