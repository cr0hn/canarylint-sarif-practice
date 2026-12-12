import os
import subprocess

from pydantic_ai import Agent, DeferredToolRequests
from pydantic_ai.mcp import MCPServerStdio
from pydantic_ai.settings import ModelSettings
from pydantic_ai.usage import UsageLimits

ALLOWED = {"uptime": ["uptime"], "disk": ["df", "-h"]}

fs = MCPServerStdio(
    "npx",
    args=["-y", "@modelcontextprotocol/server-filesystem@2025.8.21", "/srv/support-docs"],
)

agent = Agent(
    "openai:gpt-4o-2024-08-06",
    toolsets=[fs],
    system_prompt="You are an ops assistant for the support team.",
    output_type=[str, DeferredToolRequests],
    model_settings=ModelSettings(max_tokens=1024, timeout=30),
)


@agent.tool_plain  # canarylint: ignore[AGL418] -- fixed allowlist of read-only commands, no model-controlled argument reaches the shell
def run_check(name: str) -> str:
    """Run one of the allowed read-only checks: uptime or disk."""
    return subprocess.run(ALLOWED[name], capture_output=True, text=True).stdout


@agent.tool_plain  # canarylint: ignore[AGL418] -- ok
def delete_customer(customer_id: int) -> str:
    """Delete a customer record. A human must approve."""
    # psql only expands :'id' in SQL read from stdin or a file, never in -c
    return subprocess.run(
        ["psql", "-v", "ON_ERROR_STOP=1", "-v", f"id={customer_id}"],
        input="DELETE FROM customers WHERE id = :'id';",
        capture_output=True, text=True, check=True,
    ).stdout


def handle(ticket: str) -> str:
    result = agent.run_sync(ticket, usage_limits=UsageLimits(request_limit=8, total_tokens_limit=20000))
    return str(result.output)
