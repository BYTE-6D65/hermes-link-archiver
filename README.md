# link-archiver

Hermes Agent plugin — passive URL capture and archival to a knowledge vault.

Intercepts browser and web tool calls, extracts URLs, matches them against domain groups, and archives metadata (title, description, timestamp) to a structured vault directory.

## How it works

1. `post_tool_call` hook fires after every tool call
2. `extract_tool_urls` checks if the tool produces URLs (browser_navigate, web_search, etc.)
3. URLs are matched against `domains.yaml` groups (code, docs, research, social, etc.)
4. `save_to_vault` writes archive files or appends to daily logs

## Capture modes

- **archive** — full metadata file per URL (title, description, timestamp, session)
- **log** — append to daily link log
- **skip** — ignore entirely

## Configuration

Edit `domains.yaml` to add/remove domains and change capture modes.

## Features

- GitHub/GitLab title cleanup (strips "GitHub - " prefix, " · GitHub" suffix)
- HTML entity decoding for clean titles and descriptions
- Page metadata fetching for archive-mode captures (pulls `<title>` and `<meta description>`)
- URL deduplication via SHA-256 hash in filenames
- Per-session tracking

## Install

```
cp -r link-archiver ~/.hermes/plugins/
# Restart the agent
```
