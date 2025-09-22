
from abc import ABC, abstractmethod
from typing import Any, Dict

class McpTool(ABC):
    name: str
    description: str
    params_schema: Dict[str, Any]

    @abstractmethod
    async def invoke(self, **kwargs) -> Dict[str, Any]:
        ...
