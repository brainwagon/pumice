# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Pumice** is a lightweight FastAPI-based wiki application that renders Markdown files as HTML, with support for custom `[[wiki links]]` syntax. It's designed to host knowledge bases (like the Shakespeare Wiki) and includes automatic HTML caching, YAML frontmatter parsing, and Caddy reverse proxy deployment.

## Development Setup

### Prerequisites
- Python 3.10+
- Virtual environment (already created at `venv/`)

### Install Dependencies
```bash
source venv/bin/activate
pip install fastapi uvicorn markdown PyYAML
```

### Run Locally
```bash
source venv/bin/activate
python3 pumice.py
```

The app serves on `http://localhost:8000` (or at a custom `WIKI_ROOT_PATH` if set).

### Configuration via Environment Variables
- `WIKI_TITLE`: Site name shown in nav and page titles (defaults to `Wiki`)
- `WIKI_ROOT_PATH`: URL prefix for the app (e.g., `/shakespeare`, defaults to empty string)
- `WIKI_DIR`: Path to Markdown content directory (defaults to `wiki`)
- `WIKI_CACHE_DIR`: Path to HTML cache directory (defaults to `cache`)

### Run with Custom Content Directory
```bash
source venv/bin/activate
WIKI_DIR=/path/to/content python3 pumice.py
```

## Architecture

### Core Components

**WikiIndexer** (`pumice.py`, line 12–77)
- Scans `WIKI_DIR` recursively for `.md` files
- Maintains three indexes:
  - `slug_to_path`: Maps URL slugs (e.g., `entities/hamlet`) to file paths
  - `title_to_path`: Maps page titles (from frontmatter `title` or H1) to file paths; also indexes partial titles (e.g., `Twelfth Night` from `Twelfth Night; or, What You Will`)
  - `path_to_metadata`: Stores YAML frontmatter and modification time for each file
- `refresh()` is called on initialization; manually calling `indexer.refresh()` picks up newly added files without restarting

**WikiLinkExtension & WikiLinkPattern** (`pumice.py`, line 79–112)
- Custom Markdown inline pattern for `[[title]]` and `[[title|label]]` syntax
- Resolves links using the WikiIndexer's `title_to_path` map
- Returns `<a>` elements for found pages, `<span class="broken-link">` for missing pages (with title tooltip)

**Caching** (`pumice.py`, line 195–217)
- HTML rendered once, stored in `CACHE_DIR`
- Cache invalidated by comparing file modification time (`mtime`)
- If a source `.md` file is modified after its cache file, the cache is regenerated on the next request
- Cache file names use underscores for path separators (e.g., `entities_hamlet.md.html`)

**Routes**
- `GET /` → Renders `wiki/index.md` (line 219–225)
- `GET /{path}` → Renders any page by slug or title (line 227–241)
  - Tries slug lookup first, then title lookup (with slug reformatted as title-cased words)
  - Returns 404 if page not found

### Markdown Processing

The app uses `convert_markdown()` (`pumice.py`, line 114–128):
1. Strips YAML frontmatter (lines 3–5)
2. Converts standard Markdown links from `.md` files to slug-based links (preserves `WIKI_ROOT_PATH`)
3. Applies extensions: `extra`, `toc`, `codehilite`, `nl2br`, and custom `WikiLinkExtension`

### Frontmatter & Metadata

Pages can include YAML frontmatter:
```yaml
---
title: Page Title
---
# Content starts here
```

If no `title` in frontmatter, the first H1 is used. If neither exists, the filename (with dashes replaced by spaces, title-cased) is used.

### HTML Template

Single-template design (`pumice.py`, line 137–193) includes:
- Fixed navigation bar with Home, Overview, and Tragedies links
- Hardcoded `ROOT_PATH` in nav links (must be updated if changing deployment path)
- Centered content pane with responsive typography and code styling
- Table styling, blockquote styling, and broken-link styling (red dashed underline)
- "Last updated" footer showing file's modification time

**Note:** Navigation links are currently hardcoded; adding new top-level sections requires template changes.

## Deployment

### Local Testing Before Deploy
```bash
# Test with custom content directory and root path
WIKI_TITLE="Shakespeare" WIKI_ROOT_PATH=/shakespeare WIKI_DIR=wiki python3 pumice.py
```

### Deploy to Production
```bash
make deploy
```

Runs `ansible-playbook -i inventory.ini deploy.yml`, which:
1. Syncs project files to the remote server (excludes `venv`, `cache`, `.git`, `__pycache__`)
2. Ensures Python 3 venv is installed on the server
3. Creates/updates the virtual environment and installs dependencies
4. Creates a systemd service file for `shakespeare-wiki`
5. Reloads systemd and restarts the service
6. Updates Caddy reverse proxy config (under `datawagon.org` block)
7. Reloads Caddy if config changed

**Deployment Config:**
- Host: `datawagon.org` (defined in `inventory.ini`)
- Project root: `/home/mvandewettering/pumice` (in `deploy.yml`)
- Service user: `mvandewettering`
- Caddy path: `/shakespeare`

## Key Design Decisions

- **Single HTML Template:** Simplicity over per-page templates. Navigation is hardcoded (trade-off: easy to deploy, harder to customize navigation without code change).
- **Automatic Cache Invalidation:** File `mtime` is authoritative; no manual cache clearing needed.
- **Title-Based Linking:** Wiki links use page titles (`[[Hamlet]]`), not file paths. This decouples link targets from file organization.
- **Frontmatter Optional:** Pages work without frontmatter; H1 or filename provides a title fallback.
- **Synchronous Caching:** Cache is written synchronously during request handling (acceptable for small-medium wikis, could become a bottleneck for large ones).

## Common Workflows

### Add a New Page
1. Create a `.md` file in `wiki/` directory (or subdirectory)
2. Add YAML frontmatter with `title:` (optional, but recommended)
3. Write content using standard Markdown
4. Use `[[Title]]` to link to other pages by title
5. On next request, page appears in the wiki (WikiIndexer builds it dynamically); run `indexer.refresh()` if adding files programmatically

### Update Wiki Content
1. Edit `.md` files in the `wiki/` directory
2. App detects changes on next request (cache invalidation by mtime)
3. No restart needed

### Add a New Navigation Link
1. Edit the `TEMPLATE` string in `pumice.py` (lines 137–193)
2. Update the `<nav>` section with new links
3. Restart the app or redeploy

### Debug Wiki Links
- Use `WikiIndexer.title_to_path` to check if a title is indexed
- Inspect the rendered HTML to see `<span class="broken-link">` for missing pages
- Run `indexer.refresh()` to reload all file metadata if titles/files change

## Testing

No automated tests exist in the codebase. Manual testing workflow:
1. Start the app with `python3 pumice.py`
2. Navigate to pages and check for broken wiki links
3. Edit content and verify cache is invalidated
4. Test `WIKI_ROOT_PATH` changes to ensure nav links render correctly
