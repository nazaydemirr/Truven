from time import perf_counter
from typing import Callable

from app.core.errors import ErrorCode, TruvenError


class SandboxExecutor:
    """Runs only registered callables; no shell, SQL, Python source or network input is accepted."""

    network_enabled = False

    def __init__(self, registry):
        self._registry = registry

    def execute(self, tool_name: str, arguments: dict, callable_tool: Callable) -> dict:
        spec = self._registry.require(tool_name)
        self._registry.validate(spec.input_schema, arguments)
        started = perf_counter()
        result = callable_tool(**arguments)
        if (perf_counter() - started) * 1000 > spec.timeout_ms:
            raise TruvenError(ErrorCode.TOOL_TIMEOUT, "Tool güvenli süre sınırını aştı.")
        self._registry.validate(spec.output_schema, result)
        return result
