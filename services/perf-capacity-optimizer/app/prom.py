import httpx
from typing import Any, Dict, Optional
import asyncio
import math

class PromClient:
    def __init__(self, base_url: str, default_step: str = "60s"):
        self.base_url = base_url.rstrip("/")
        self.default_step = default_step
        self._client = httpx.AsyncClient(timeout=30)

    async def instant(self, query: str) -> Dict[str, Any]:
        url = f"{self.base_url}/api/v1/query"
        r = await self._client.get(url, params={"query": query})
        r.raise_for_status()
        return r.json()

    async def range(self, query: str, start: float, end: float, step: Optional[str] = None) -> Dict[str, Any]:
        url = f"{self.base_url}/api/v1/query_range"
        step = step or self.default_step
        params = {"query": query, "start": start, "end": end, "step": step}
        r = await self._client.get(url, params=params)
        r.raise_for_status()
        return r.json()

    async def close(self):
        await self._client.aclose()
