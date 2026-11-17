import json

import pytest

from core.mcp_server import (
    handle_call_tool,
    handle_initialize,
    handle_list_tools,
)
from core.models import Notebook


@pytest.mark.unit
def test_mcp_initialize():
    res = handle_initialize(req_id=1)
    assert res["jsonrpc"] == "2.0"
    assert res["id"] == 1
    assert res["result"]["protocolVersion"] == "2024-11-05"
    assert res["result"]["serverInfo"]["name"] == "notebooklm-mcp-server"


@pytest.mark.unit
def test_mcp_list_tools():
    res = handle_list_tools(req_id="req_tools")
    assert res["id"] == "req_tools"
    tools = res["result"]["tools"]
    tool_names = [t["name"] for t in tools]

    assert "list_notebooks" in tool_names
    assert "search_notebook" in tool_names
    assert "get_notebook_sources" in tool_names
    assert "get_source_chunks" in tool_names
    assert "list_notes" in tool_names


@pytest.mark.unit
def test_mcp_call_tool_list_notebooks(db_session):
    # Ensure at least one notebook exists
    nb = Notebook(title="MCP Test Notebook")
    db_session.add(nb)
    db_session.commit()

    res = handle_call_tool(
        req_id=42,
        params={"name": "list_notebooks", "arguments": {}},
        db=db_session
    )
    assert not res["result"]["isError"]
    content = json.loads(res["result"]["content"][0]["text"])
    assert isinstance(content, list)
    assert any(n["title"] == "MCP Test Notebook" for n in content)


@pytest.mark.unit
def test_mcp_call_tool_invalid():
    res = handle_call_tool(
        req_id=99,
        params={"name": "non_existent_tool", "arguments": {}}
    )
    assert res["result"]["isError"]
    assert "Unknown tool name" in res["result"]["content"][0]["text"]
