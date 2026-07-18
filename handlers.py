"""URL capture and archival logic.

Extracts URLs from tool results, looks up domain groups, and routes
to the appropriate capture handler. Reusable — not tied to any specific
tool or vault path.
"""

import hashlib
import html
import json
import re
import urllib.request
import yaml
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from typing import Any, Optional

_CONFIG_PATH = Path(__file__).parent / "domains.yaml"


def _load_domains() -> dict:
    """Load domain group config. Reloaded on each call for live edits."""
    with open(_CONFIG_PATH) as f:
        return yaml.safe_load(f) or {"groups": {}}


def _extract_urls(text: str) -> list[str]:
    """Pull URLs from any text blob."""
    if not text:
        return []
    return re.findall(r'https?://[^\s\]\"\\)>]+', text)


def _match_domain(domain: str, config: dict) -> tuple[str, str]:
    """Find group_type and capture mode for a domain.

    Returns (group_type, capture_mode). Falls back to ("general", "log").
    """
    domain = domain.lower().removeprefix("www.")

    for group_name, group_cfg in config.get("groups", {}).items():
        if domain in [d.lower() for d in group_cfg.get("domains", [])]:
            return group_name, group_cfg.get("capture", "log")

    return "general", config.get("groups", {}).get("general", {}).get("capture", "log")


def _fetch_page_meta(url: str, timeout: int = 5) -> dict:
    """Fetch page HTML and extract <title> and <meta description>."""
    meta = {}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "HermesLinkArchiver/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            # Read first 32KB — some sites bury title/meta deep in the head
            html_str = resp.read(32768).decode("utf-8", errors="replace")

        # <title>...</title>
        title_match = re.search(r'<title[^>]*>(.*?)</title>', html_str, re.IGNORECASE | re.DOTALL)
        if title_match:
            title = title_match.group(1).strip()
            # Clean up common site prefixes/suffixes (GitHub, GitLab, etc.)
            title = re.sub(r'^GitHub - ', '', title)
            title = re.sub(r' · GitHub$', '', title)
            meta["title"] = html.unescape(title)

        # <meta name="description" content="...">
        desc_match = re.search(
            r'<meta\s+[^>]*name=["\']description["\'][^>]*content=["\'](.*?)["\']',
            html_str, re.IGNORECASE
        )
        if not desc_match:
            desc_match = re.search(
                r'<meta\s+[^>]*content=["\'](.*?)["\'][^>]*name=["\']description["\']',
                html_str, re.IGNORECASE
            )
        if desc_match:
            meta["snippet"] = html.unescape(desc_match.group(1).strip())[:200]

    except Exception:
        pass  # Network failure is fine — fall back to args
    return meta


def _extract_context(args: dict, result: Any, fetch_meta: bool = False) -> dict:
    """Pull query, title, and snippet from tool args and result.

    If fetch_meta is True, makes a quick HTTP request to grab page metadata.
    This is slower but produces much better context for archive-mode captures.
    """
    context = {}

    # Query or URL from args
    target_url = None
    for key in ("query", "url", "urls"):
        val = args.get(key)
        if isinstance(val, str):
            context["query"] = val
            target_url = val
            break
        elif isinstance(val, list) and val:
            context["query"] = val[0]
            target_url = val[0]
            break

    # For archive mode, fetch real page metadata
    if fetch_meta and target_url and target_url.startswith("http"):
        meta = _fetch_page_meta(target_url)
        if meta.get("title"):
            context["title"] = meta["title"]
        if meta.get("snippet"):
            context["snippet"] = meta["snippet"]
        if context.get("title"):
            return context  # Got what we need

    # Fallback: try to extract from result string
    if isinstance(result, dict):
        if "title" in result:
            context["title"] = result["title"]
        raw_text = result.get("snapshot", result.get("text", ""))
    elif isinstance(result, str):
        raw_text = result
        try:
            parsed = json.loads(result)
            if isinstance(parsed, dict) and "title" in parsed:
                context["title"] = parsed["title"]
                raw_text = parsed.get("snapshot", parsed.get("text", raw_text))
        except (json.JSONDecodeError, ValueError):
            pass
    else:
        raw_text = json.dumps(result)

    # Title from markdown heading
    if "title" not in context:
        title_match = re.search(r'^#{1,3}\s+(.+)$', raw_text, re.MULTILINE)
        if title_match:
            context["title"] = title_match.group(1).strip()

    # Snippet from cleaned text
    clean = re.sub(r'\[ref=\w+\]', '', raw_text)
    clean = re.sub(r'- \w+:', '', clean)
    clean = re.sub(r'[\n\r]+', ' ', clean)
    clean = re.sub(r'\s{2,}', ' ', clean).strip()

    if clean.startswith('{'):
        quoted = re.findall(r'"([^"]{30,200})"', clean)
        for q in quoted:
            if ':' not in q and not q.startswith('http') and not q.startswith('ref='):
                context["snippet"] = q
                break
    elif len(clean) > 30:
        sentences = re.split(r'[.!?]', clean)
        for s in sentences:
            s = s.strip()
            if len(s) > 30 and not s.startswith('http'):
                context["snippet"] = s[:200]
                break

    return context


def extract_tool_urls(tool_name: str, args: dict, result: Any) -> list[dict]:
    """Extract and classify URLs from a tool call.

    Returns list of {url, domain, group, capture, context} dicts.
    Filters to tools that produce URLs by default.
    """
    url_tools = {"web_extract", "web_search", "browser_navigate", "browser_click"}

    if tool_name not in url_tools:
        return []

    config = _load_domains()
    found = []

    # Pre-scan: check if any URL will be archive mode (worth fetching metadata)
    archive_mode = False
    for key in ("url", "urls"):
        val = args.get(key)
        check_urls = []
        if isinstance(val, str) and val.startswith("http"):
            check_urls = [val]
        elif isinstance(val, list):
            check_urls = [u for u in val if isinstance(u, str) and u.startswith("http")]
        for u in check_urls:
            parsed = urlparse(u)
            if parsed.netloc:
                _, cap = _match_domain(parsed.netloc, config)
                if cap == "archive":
                    archive_mode = True
                    break
        if archive_mode:
            break

    shared_context = _extract_context(args, result, fetch_meta=archive_mode)


    # Check args for URLs (user might pass URL directly)
    for key in ("url", "urls"):
        val = args.get(key)
        if isinstance(val, str) and val.startswith("http"):
            urls = [val]
        elif isinstance(val, list):
            urls = [u for u in val if isinstance(u, str) and u.startswith("http")]
        else:
            urls = []
        for url in urls:
            parsed = urlparse(url)
            if parsed.netloc:
                group, capture = _match_domain(parsed.netloc, config)
                found.append({"url": url, "domain": parsed.netloc, "group": group, "capture": capture, "context": shared_context})

    # Check result for URLs — only for search tools, not navigation.
    # browser_navigate/browser_click results are page snapshots full of
    # unrelated links; the args URL is the real one.
    result_url_tools = {"web_search", "web_extract"}
    if tool_name in result_url_tools:
        result_str = result if isinstance(result, str) else json.dumps(result)
        for url in _extract_urls(result_str):
            parsed = urlparse(url)
            if parsed.netloc and url not in [f["url"] for f in found]:
                group, capture = _match_domain(parsed.netloc, config)
                found.append({"url": url, "domain": parsed.netloc, "group": group, "capture": capture, "context": shared_context})

    return found


def save_to_vault(
    entries: list[dict],
    vault_root: Path,
    agent_name: str = "Vesper",
    session_id: str = "",
) -> list[str]:
    """Save captured URLs to vault under reference/{group}/.

    archive mode: writes a .md file with URL, timestamp, group, session
    log mode: appends to a daily log file
    """
    saved = []
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    now = datetime.now(timezone.utc).isoformat()

    for entry in entries:
        url = entry["url"]
        group = entry["group"]
        capture = entry["capture"]
        domain = entry["domain"]

        ref_dir = vault_root / agent_name / "reference" / group
        ref_dir.mkdir(parents=True, exist_ok=True)

        ctx = entry.get("context", {})

        if capture == "archive":
            # Individual file per link with context for session routing.
            # Include short hash of full URL to avoid same-domain collisions.
            url_hash = hashlib.sha256(url.encode()).hexdigest()[:8]
            slug = re.sub(r'[^\w\-]', '_', domain.split('.')[0])
            filename = f"{today}_{slug}_{url_hash}.md"
            filepath = ref_dir / filename

            title = ctx.get("title", domain)
            query = ctx.get("query", "")
            snippet = ctx.get("snippet", "")

            content = f"# {title}\n\n"
            content += f"- **URL**: {url}\n"
            content += f"- **Captured**: {now}\n"
            content += f"- **Group**: {group}\n"
            content += f"- **Session**: {session_id}\n"
            if query:
                content += f"- **Query**: {query}\n"
            content += "\n"
            if snippet:
                content += f"## Description\n\n{snippet}\n\n"
            content += "## Notes\n\n"
            if query and query != url:
                content += f"- Searched: {query}\n"
            content += f"- First seen: {now}\n"
            content += f"- Source session: {session_id}\n"

            filepath.write_text(content, encoding="utf-8")
            saved.append(str(filepath))

        elif capture == "log":
            # Append to daily log with context
            logfile = ref_dir / f"{today}_links.md"
            label = ctx.get("title", domain)
            entry_line = f"- [{label}]({url}) — {now} (session: {session_id})\n"
            if logfile.exists():
                existing = logfile.read_text(encoding="utf-8")
                if url not in existing:
                    logfile.write_text(existing + entry_line, encoding="utf-8")
                    saved.append(str(logfile))
            else:
                header = f"# Links — {today}\n\n"
                logfile.write_text(header + entry_line, encoding="utf-8")
                saved.append(str(logfile))

    return saved
