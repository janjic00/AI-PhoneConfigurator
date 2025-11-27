from fastapi import FastAPI
import uvicorn

from mcp.server.fastmcp import FastMCP
from ai.Requirements import analyze_phone_request

app = FastAPI()

# MCP server instance
mcp_server = FastMCP("phone-configurator")

# Register tool
@mcp_server.tool()
def phone_request_tool(query: str) -> dict:
    return analyze_phone_request(query)


@app.post("/tool/phone_request_tool")
async def http_tool(query: dict):
    result = phone_request_tool(query["query"])
    return result


if __name__ == "__main__":
    print("Pokrećem HTTP bridge na http://localhost:8000 ...")
    uvicorn.run(app, host="localhost", port=8000)
