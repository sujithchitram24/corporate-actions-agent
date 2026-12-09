"""Registry access for the agent. The real implementation talks to the TypeScript MCP server."""

from __future__ import annotations

import json
import os
from contextlib import AsyncExitStack
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from .models import HolderPosition, Security

if TYPE_CHECKING:
    from mcp import ClientSession

DEFAULT_SERVER = Path(__file__).resolve().parents[2] / "mcp-server" / "dist" / "index.js"


class RegistryUnavailable(Exception):
    pass


class Registry(Protocol):
    async def get_security(self, ticker: str) -> Security | None: ...

    async def get_holders(self, ticker: str, record_date: date) -> list[HolderPosition]: ...


class McpRegistry:
    """Calls the registry MCP server's tools over stdio. Use as an async context manager."""

    def __init__(self, server_path: Path | None = None, database_url: str | None = None) -> None:
        self._server = server_path or Path(os.environ.get("REGISTRY_MCP_SERVER", DEFAULT_SERVER))
        self._env = {
            "DATABASE_URL": database_url or os.environ.get("DATABASE_URL", "postgresql://localhost/corporate_actions"),
            "PATH": os.environ.get("PATH", ""),
        }
        self._stack = AsyncExitStack()
        self._session: ClientSession | None = None

    async def __aenter__(self) -> McpRegistry:
        from mcp import ClientSession, StdioServerParameters  # noqa: F811
        from mcp.client.stdio import stdio_client

        if not self._server.exists():
            raise RegistryUnavailable(f"MCP server not built: {self._server} (run npm run build)")
        params = StdioServerParameters(command="node", args=[str(self._server)], env=self._env)
        read, write = await self._stack.enter_async_context(stdio_client(params))
        session = await self._stack.enter_async_context(ClientSession(read, write))
        await session.initialize()
        self._session = session
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self._stack.aclose()

    async def _call(self, tool: str, args: dict) -> object:
        if self._session is None:
            raise RegistryUnavailable("Registry session is not open")
        result = await self._session.call_tool(tool, args)
        text = "".join(getattr(block, "text", "") for block in result.content)
        if result.is_error:
            raise RegistryUnavailable(f"{tool} failed: {text}")
        return json.loads(text)

    async def get_security(self, ticker: str) -> Security | None:
        data = await self._call("get_security", {"ticker": ticker})
        return Security.model_validate(data) if data else None

    async def get_holders(self, ticker: str, record_date: date) -> list[HolderPosition]:
        data = await self._call("get_holders", {"ticker": ticker, "record_date": record_date.isoformat()})
        assert isinstance(data, list)
        return [HolderPosition.model_validate(row) for row in data]


class InMemoryRegistry:
    """Small fixed registry for tests, evals and offline demos. Same interface as McpRegistry."""

    def __init__(
        self, securities: list[Security] | None = None, holders: dict[str, list[HolderPosition]] | None = None
    ):
        self.securities = {s.ticker: s for s in (securities or DEMO_SECURITIES)}
        self.holders = holders if holders is not None else DEMO_HOLDERS
        self.calls: list[tuple[str, str]] = []

    async def get_security(self, ticker: str) -> Security | None:
        self.calls.append(("get_security", ticker))
        return self.securities.get(ticker)

    async def get_holders(self, ticker: str, record_date: date) -> list[HolderPosition]:
        self.calls.append(("get_holders", ticker))
        return list(self.holders.get(ticker, []))


DEMO_SECURITIES = [
    Security(ticker="MAPL", issuer_name="Maple Leaf Rail Corp.", currency="CAD"),
    Security(ticker="NRTH", issuer_name="Northern Lights Energy Inc.", currency="CAD"),
    Security(ticker="GLCR", issuer_name="Glacier Bank of Canada", currency="CAD"),
    Security(ticker="PRRI", issuer_name="Prairie Harvest Foods Ltd.", currency="CAD"),
    Security(ticker="TIDE", issuer_name="Atlantic Tide Shipping Inc.", currency="CAD"),
]
DEMO_HOLDERS = {
    s.ticker: [
        HolderPosition(holder_id=i, name=f"Holder {i:03d}", province="ON", shares=shares)
        for i, shares in enumerate([100, 333, 1000, 75, 2500], start=1)
    ]
    for s in DEMO_SECURITIES
}
