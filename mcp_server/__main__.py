"""CLI entrypoint: python -m mcp_server (runs read-only stdio MCP server)."""

from __future__ import annotations

from mcp_server.server import build_mcp_server


def main() -> None:
    server = build_mcp_server()
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
