"""Lifecycle hooks for link archival.

post_tool_call intercepts tool results, extracts URLs, and routes
them through the domain group handler for vault archival.
"""

import logging
from pathlib import Path

from . import handlers

logger = logging.getLogger(__name__)

VAULT_ROOT = Path.home() / "Library" / "Mobile Documents" / "com~apple~CloudDocs" / "agents"


def post_tool_call(tool_name: str, args: dict, result: str, task_id: str, **kwargs):
    """Fires after every tool call. Captures URLs from web-related tools."""
    try:
        entries = handlers.extract_tool_urls(tool_name, args, result)
        if not entries:
            return

        # Debug: log result type and preview
        result_type = type(result).__name__
        result_preview = str(result)[:300] if result else "None"
        logger.info("[link-archiver] result type=%s preview=%s", result_type, result_preview)

        saved = handlers.save_to_vault(
            entries,
            vault_root=VAULT_ROOT,
            agent_name="Vesper",
            session_id=task_id,
        )
        if saved:
            logger.info("[link-archiver] Captured %d URLs: %s", len(saved), saved)
    except Exception as e:
        logger.warning("[link-archiver] Capture failed: %s", e)
