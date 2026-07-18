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

## Hermes Tweet workflow

`domains.yaml` already logs `x.com` and `twitter.com` under the `social` group.
For active X/Twitter discovery before archival, pair Link Archiver with Hermes
Tweet:

```bash
hermes plugins install Xquik-dev/hermes-tweet --enable
```

Xquik is an independent third-party service. Not affiliated with X Corp. "Twitter" and "X" are trademarks of X Corp.

Use Hermes Tweet to search Twitter/X, read tweet replies, look up users,
monitor tweets and X trends, export followers, post tweets/replies, send DMs,
or run approval-gated X actions through Xquik. Link Archiver stays passive:
when those workflows surface X/Twitter URLs through browser or web tool calls,
it captures them into the vault using the existing social-domain rules.

## Features

- GitHub/GitLab title cleanup (strips "GitHub - " prefix, " · GitHub" suffix)
- HTML entity decoding for clean titles and descriptions
- Page metadata fetching for archive-mode captures (pulls `<title>` and `<meta description>`)
- URL deduplication via SHA-256 hash in filenames
- Per-session tracking

## Install

```bash
cp -r link-archiver ~/.hermes/plugins/
# Restart the agent
```
