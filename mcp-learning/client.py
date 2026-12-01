"""A beginner-friendly MCP client for the Training Progress Tracker server.

What this script does, step by step:
  1. Connects to the server and shows its name and capabilities.
  2. Lists the tools the server offers.
  3. Calls the get_training_summary tool.
  4. Calls get_department_progress for the DIS department.
  5. Lists the resources (and resource templates) the server offers.
  6. Lists prompts and fetches generate_training_report for DIS.

Before running it, start the server in another terminal:
    python server.py            (listens on http://localhost:8000/mcp)
Then run this client:
    python client.py
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any

import anyio  # MCP's async library: we use it to run our async main()
from mcp.client import Client  # The v2 client class

SERVER_URL = "http://localhost:8000/mcp"


# ---------------------------------------------------------------------------
# Small display helpers (keep the main code easy to read)
# ---------------------------------------------------------------------------


def heading(title: str) -> None:
    """Print a clear section heading."""
    print(f"\n{'=' * 70}\n{title}\n{'=' * 70}")


def show_json(data: Any) -> None:
    """Pretty-print any JSON-compatible value (dicts, lists, strings...)."""
    print(json.dumps(data, indent=2, default=str))


def root_cause(exc: BaseException) -> BaseException:
    """Dig out the real error from an ExceptionGroup.

    Async libraries often wrap errors in an "ExceptionGroup", whose message is
    unhelpful. This returns the first underlying error instead.
    """
    while isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        exc = exc.exceptions[0]
    return exc


def first_line(text: str | None) -> str:
    """Return just the first line of a (possibly multi-line) description."""
    return (text or "(no description)").strip().splitlines()[0]


async def run_step(title: str, step: Callable[[], Awaitable[None]]) -> None:
    """Run one step; if it fails, report the error and carry on with the next one.

    Without this, one failing call would stop the whole script.
    """
    heading(title)
    try:
        await step()
    except Exception as exc:  # noqa: BLE001 - we want to show ANY error to the learner
        print(f"  [ERROR] {type(exc).__name__}: {exc}")


# ---------------------------------------------------------------------------
# The steps. Each one receives the connected `client`.
# ---------------------------------------------------------------------------


async def step_server_info(client: Client) -> None:
    """Step 1: the server told us who it is when we connected."""
    info = client.server_info  # name, title, version
    print(f"Server name : {info.name}")
    print(f"Title       : {getattr(info, 'title', None)}")
    print(f"Version     : {getattr(info, 'version', None)}")

    print("\nCapabilities (what this server supports):")
    # model_dump turns the capabilities object into a plain dict; we drop empty fields.
    show_json(client.server_capabilities.model_dump(exclude_none=True))

    if client.instructions:
        print(f"\nServer instructions: {client.instructions}")


async def step_list_tools(client: Client) -> None:
    """Step 2: discover the tools (actions) the server offers."""
    result = await client.list_tools()
    print(f"Found {len(result.tools)} tool(s):\n")
    for tool in result.tools:
        print(f"  - {tool.name}")
        print(f"      {first_line(tool.description)}")


async def step_call_tool(client: Client, name: str, arguments: dict[str, Any]) -> None:
    """Call one tool and print its result. Used by steps 3 and 4."""
    print(f"Calling tool: {name}({arguments})\n")
    result = await client.call_tool(name, arguments)

    # A tool can fail without raising an exception: it sets is_error instead.
    if result.is_error:
        message = result.content[0].text if result.content else "unknown error"
        print(f"  [TOOL ERROR] {message}")
        return

    # structured_content holds the tool's JSON result; text content is the fallback.
    if result.structured_content is not None:
        show_json(result.structured_content)
    else:
        for block in result.content:
            print(getattr(block, "text", block))


async def step_resources(client: Client) -> None:
    """Step 5: list the resources and resource templates the server offers.

    A resource is read-only data identified by a URI (like a web address).
    A resource TEMPLATE is a URI with {placeholders} that you fill in, e.g.
    training://departments/{department}/learners.
    """
    listed = (await client.list_resources()).resources
    print(f"Found {len(listed)} resource(s):")
    for res in listed:
        print(f"  - {res.uri}")
        print(f"      {first_line(res.description)}")

    templates = (await client.list_resource_templates()).resource_templates
    print(f"\nFound {len(templates)} resource template(s) (URIs with {{placeholders}}):")
    for tpl in templates:
        print(f"  - {tpl.uri_template}")
        print(f"      {first_line(tpl.description)}")


async def step_prompts(client: Client) -> None:
    """Step 6: list prompts, then fetch generate_training_report for DIS."""
    listed = (await client.list_prompts()).prompts
    print(f"Found {len(listed)} prompt(s):")
    for prompt in listed:
        args = ", ".join(a.name for a in (prompt.arguments or []))
        print(f"  - {prompt.name}({args})")
        print(f"      {first_line(prompt.description)}")

    print("\nGetting prompt: generate_training_report(department='DIS')\n")
    result = await client.get_prompt("generate_training_report", {"department": "DIS"})
    for message in result.messages:
        # Each message has a role (user/assistant) and content (usually text).
        print(f"[{message.role}]")
        print(getattr(message.content, "text", message.content))


# ---------------------------------------------------------------------------
# Main program
# ---------------------------------------------------------------------------


async def main() -> None:
    """Connect to the server and run every step."""
    print(f"Connecting to {SERVER_URL} ...")
    try:
        # `async with` opens the connection and closes it cleanly when we leave.
        async with Client(SERVER_URL) as client:
            await run_step("1. SERVER NAME AND CAPABILITIES", lambda: step_server_info(client))
            await run_step("2. AVAILABLE TOOLS", lambda: step_list_tools(client))
            await run_step("3. CALL get_training_summary", lambda: step_call_tool(client, "get_training_summary", {}))
            await run_step(
                "4. CALL get_department_progress (DIS)",
                lambda: step_call_tool(client, "get_department_progress", {"department": "DIS"}),
            )
            await run_step("5. RESOURCES", lambda: step_resources(client))
            await run_step("6. PROMPTS", lambda: step_prompts(client))
    except Exception as exc:  # noqa: BLE001
        # Most likely cause: the server is not running yet.
        cause = root_cause(exc)
        print(f"\n[CONNECTION FAILED] {type(cause).__name__}: {cause}")
        print(f"Is the server running? Start it with:  python server.py   (expects {SERVER_URL})")
        raise SystemExit(1) from exc

    print("\nDone.")


if __name__ == "__main__":
    anyio.run(main)  # starts the event loop and runs main()
