"""Link Archiver — Hermes plugin.

Watches tool calls for URLs, classifies them by domain group,
and saves to vault reference directory. Configurable via domains.yaml.
"""

import logging

from . import hooks

logger = logging.getLogger(__name__)


def register(ctx):
    """Register the post_tool_call hook for URL capture."""
    ctx.register_hook("post_tool_call", hooks.post_tool_call)
