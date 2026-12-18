"""Optional extra: expose the assistant as MCP tools (for Claude Desktop, Cursor, etc.).

Run:  pip install mcp   then   python -m solution.mcp_server
The tools respect the same access rules: `view_ticket` takes the viewer's role from the
tool arguments set by the client application, never from ticket text.
"""
import json

from mcp.server.fastmcp import FastMCP

from . import access, config, pipeline
from .retrieval import load_index
from .text import error_codes

mcp = FastMCP("erp-support-assistant")
_PREDICTIONS: dict[str, dict] = {}


@mcp.tool()
def search_knowledge_base(query: str, k: int = 5) -> str:
    """Search past support tickets and module notes. Returns IDs, relevance and the public (safe) solution."""
    idx = load_index()
    hits = idx.search(query, error_codes(query), k)
    return json.dumps([{"id": h["doc"].id, "type": h["doc"].source_type, "relevance": h["relevance"],
                        "public_solution": h["doc"].public_summary[:300]} for h in hits], indent=2)


@mcp.tool()
def analyse_ticket(ticket_id: str, subject: str, description: str, attachments_text: str = "") -> str:
    """Analyse a new ticket. Returns the client-safe result (never the developer fix)."""
    pred = pipeline.analyse({"ticket_id": ticket_id, "created_at": "", "client_id": "mcp",
                             "subject": subject, "description": description,
                             "attachments_text": attachments_text or None})
    _PREDICTIONS[ticket_id] = pred
    return json.dumps(access.render_view(pred, "support"), indent=2)


@mcp.tool()
def view_ticket(ticket_id: str, role: str, user: str = "", assigned_to: str = "") -> str:
    """Show an analysed ticket as a given viewer would see it (client, support, functional, developer)."""
    if ticket_id not in _PREDICTIONS:
        return json.dumps({"error": "analyse the ticket first"})
    return json.dumps(access.render_view(_PREDICTIONS[ticket_id], role, user or None, assigned_to or None), indent=2)


if __name__ == "__main__":
    mcp.run()
