# Pumice

A lightweight wiki server that serves a directory of Markdown files as a website. Features `[[wiki link]]` syntax, YAML frontmatter, automatic HTML caching, and mtime-based cache invalidation.

## Requirements

- Python 3.10+
- Caddy (or any reverse proxy) if hosting at a subpath

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install fastapi uvicorn markdown pyyaml
```

## Running

```bash
source venv/bin/activate
python3 pumice.py
```

Serves on `http://localhost:8000`. Point a browser at it and it will render `index.md` from the wiki directory.

## Configuration

All configuration is via environment variables:

| Variable | Default | Description |
|---|---|---|
| `WIKI_DIR` | `wiki` | Path to the directory containing Markdown files |
| `WIKI_TITLE` | `Wiki` | Site name shown in the nav bar and page titles |
| `WIKI_ROOT_PATH` | _(empty)_ | URL prefix when hosted at a subpath (e.g. `/notes`) |
| `WIKI_CACHE_DIR` | `cache` | Directory where rendered HTML is cached |

Example:

```bash
WIKI_TITLE="My Notes" WIKI_DIR=/home/user/notes python3 pumice.py
```

## Wiki Syntax

Pages are standard Markdown with two additions:

- **YAML frontmatter** — optional `title:` and other metadata between `---` fences at the top of a file
- **Wiki links** — `[[Page Title]]` links to another page by title; `[[Page Title|label]]` uses a custom label. Broken links are shown in red with a tooltip.

Page titles are resolved from (in order): frontmatter `title:`, first H1 heading, or filename.

## Hosting at a Subpath (Caddy)

Set `WIKI_ROOT_PATH` to the subpath and configure Caddy to reverse-proxy to port 8000:

```caddy
example.com {
    handle_path /notes* {
        reverse_proxy localhost:8000
    }
}
```

```bash
WIKI_ROOT_PATH=/notes WIKI_TITLE="My Notes" WIKI_DIR=/path/to/notes python3 pumice.py
```

## Systemd Service

```ini
[Unit]
Description=Pumice Wiki
After=network.target

[Service]
User=youruser
WorkingDirectory=/path/to/pumice
Environment="WIKI_TITLE=My Notes"
Environment="WIKI_DIR=/path/to/notes"
Environment="WIKI_ROOT_PATH=/notes"
ExecStart=/path/to/pumice/venv/bin/python3 pumice.py
Restart=always

[Install]
WantedBy=multi-user.target
```

## Caching

Rendered HTML is cached in `WIKI_CACHE_DIR`. The cache for a page is automatically invalidated when the source `.md` file is modified — no restart needed.
