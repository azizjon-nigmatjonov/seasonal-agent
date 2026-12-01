"""MCP server ``seasonal``: the platform's API as tools, over stdio.

python -m seasonal_agent.mcp_server
"""

from .core.tools import mcp


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
