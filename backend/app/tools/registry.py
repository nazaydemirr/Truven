from dataclasses import dataclass
from typing import Dict

from app.core.errors import ErrorCode, TruvenError


@dataclass(frozen=True)
class ToolSpec:
    name: str
    version: str
    input_schema: dict
    output_schema: dict
    timeout_ms: int
    resource_limit: dict


class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def require(self, name: str) -> ToolSpec:
        spec = self._tools.get(name)
        if spec is None:
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Tool allowlist içinde değil.")
        return spec

    @staticmethod
    def validate(schema: dict, values: dict) -> None:
        if set(values) != set(schema):
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Tool argümanları şemayla eşleşmiyor.")
        if any(not isinstance(values[key], expected) for key, expected in schema.items()):
            raise TruvenError(ErrorCode.TOOL_VALIDATION_ERROR, "Tool argüman türü geçersiz.")
