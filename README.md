# Pumice

A lightweight FastAPI wiki server that renders a directory of Markdown files as a website. Features `[[wiki link]]` syntax, YAML frontmatter, automatic HTML caching with mtime-based invalidation, auto-generated directory listings, and breadcrumb navigation.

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

Serves on `http://localhost:8000`. The root renders `index.md` from the wiki directory.

## Configuration

All configuration is via environment variables:

| Variable         | Default   | Description                                           |
|------------------|-----------|-------------------------------------------------------|
| `WIKI_DIR`       | `wiki`    | Path to the directory containing Markdown files       |
| `WIKI_TITLE`     | `Wiki`    | Site name shown in the nav bar and page titles        |
| `WIKI_ROOT_PATH` | (empty)   | URL prefix when hosted at a subpath (e.g. `/notes`)  |
| `WIKI_CACHE_DIR` | `cache`   | Directory where rendered HTML is cached               |

Example:

```bash
WIKI_TITLE="My Notes" WIKI_DIR=/home/user/notes python3 pumice.py
```

## Wiki Syntax

Pages are standard Markdown with two additions:

- **YAML frontmatter** — optional `title:` and other metadata between `---` fences at the top of a file
- **Wiki links** — `[[Page Title]]` links to another page by title; `[[Page Title|label]]` uses a custom label. Broken links render in red with a tooltip.
- **Standard `.md` links** — `[text](path/to/page.md)` links are automatically rewritten to slug-based URLs respecting `WIKI_ROOT_PATH`.

Page titles are resolved from (in order): frontmatter `title:`, first H1 heading, or filename (dashes→spaces, title-cased).

## Directory Listings

Navigating to a path that is a directory (but not a Markdown file) automatically generates a listing of all `.md` files under that directory. No index file needed.

## Breadcrumb Navigation

Every page shows a breadcrumb trail in the nav bar. Each path segment links to its directory listing.

## Caching

Rendered HTML is stored in `WIKI_CACHE_DIR`. The cache for a page is automatically invalidated when the source `.md` file is modified — no restart needed. Call `indexer.refresh()` to pick up newly added files without restarting.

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

## Deployment

```bash
make deploy
```

Runs `ansible-playbook -i inventory.ini deploy.yml`, which syncs project files to the remote host, creates a Python venv, installs dependencies, creates/restarts a systemd service, and updates the Caddy reverse proxy config.

## Systemd Service (manual)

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
