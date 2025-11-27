from mcp.server.fastmcp import FastMCP
import logging

from ai.Requirements import analyze_phone_request

logging.basicConfig(level=logging.INFO)

# MCP server
server = FastMCP("phone-configurator")


@server.tool()
def phone_request_tool(query: str) -> dict:
    logging.info(f"Poziv alata sa query: {query}")
    return analyze_phone_request(query)


if __name__ == "__main__":
    logging.info("Pokrećem MCP server... (sluša na default portu 8000)")
    server.run()
