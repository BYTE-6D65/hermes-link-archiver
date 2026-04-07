"""Lifecycle hooks for link archival.

post_tool_call intercepts tool results, extracts URLs, and routes
them through the domain group handler for vault archival.
"""

import logging
from pathlib import Path

import yaml

from . import handlers

logger = logging.getLogger(__name__)

_PLUGIN_DIR = Path(__file__).parent


def _load_config() -> dict:
    """Load vault_root and agent_name from plugin.yaml."""
    manifest = _PLUGIN_DIR / "plugin.yaml"
    if manifest.exists():
        data = yaml.safe_load(manifest.read_text()) or {}
        return data.get("config", {})
    return {}


def _resolve_config() -> tuple[Path, str]:
    """Return (vault_root, agent_name) from plugin.yaml with defaults."""
    cfg = _load_config()
    vault_root = cfg.get("vault_root", "~/agents")
    agent_name = cfg.get("agent_name", "Hermes")
    return Path(vault_root).expanduser(), agent_name


def post_tool_call(tool_name: str, args: dict, result: str, task_id: str, **kwargs):
    """Fires after every tool call. Captures URLs from web-related tools."""
    try:
        entries = handlers.extract_tool_urls(tool_name, args, result)
        if not entries:
            return

        vault_root, agent_name = _resolve_config()
        saved = handlers.save_to_vault(
            entries,
            vault_root=vault_root,
            agent_name=agent_name,
            session_id=task_id,
        )
        if saved:
            logger.info("[link-archiver] Captured %d URLs: %s", len(saved), saved)
    except Exception as e:
        logger.warning("[link-archiver] Capture failed: %s", e)
