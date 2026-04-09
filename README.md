# Shakespeare Wiki — Hosting Guide

This guide explains how to host the Pumice wiki application at `datawagon.org/shakespeare` using Caddy as a reverse proxy.

## Prerequisites

- Python 3.10+
- Caddy installed on the server.

## 1. Application & Virtual Environment Setup

Ensure the `pumice.py` script and the `wiki/` directory are in the same folder on your server (e.g., `/home/markv/pumice/`).

### Configuration via Environment Variables

The application can be configured using the following environment variables:

- `WIKI_ROOT_PATH`: The URL prefix for the application (e.g., `/shakespeare`). Defaults to an empty string.
- `WIKI_DIR`: The path to the directory containing your Markdown files. Defaults to `wiki`.
- `WIKI_CACHE_DIR`: The path to the directory where rendered HTML will be cached. Defaults to `cache`.

### Run with a Custom Directory

To serve Markdown contents from a different directory (e.g., `/home/markv/notes/`), you can run the server like this:

```bash
source venv/bin/activate
WIKI_DIR=/home/markv/notes/ python3 wiki_app.py
```

### Create and Configure Virtual Environment

1.  **Create the virtual environment:**
    ```bash
    cd /home/markv/pumice
    python3 -m venv venv
    ```

2.  **Activate the environment and install dependencies:**
    ```bash
    source venv/bin/activate
    pip install fastapi uvicorn markdown pyyaml
    ```

## 2. Systemd Service (Recommended)

To ensure the wiki runs in the background and starts automatically on boot, create a systemd service file.

**File:** `/etc/systemd/system/shakespeare-wiki.service`
```ini
[Unit]
Description=Pumice Wiki FastAPI App
After=network.target

[Service]
User=markv
WorkingDirectory=/home/markv/pumice
Environment="WIKI_ROOT_PATH=/shakespeare"
Environment="WIKI_DIR=wiki"
Environment="WIKI_CACHE_DIR=cache"
# CRITICAL: Ensure this path matches your venv location exactly
ExecStart=/home/markv/pumice/venv/bin/python3 pumice.py
Restart=always

[Install]
WantedBy=multi-user.target
```

**Commands:**
```bash
sudo systemctl daemon-reload
sudo systemctl enable pumice-wiki
sudo systemctl start pumice-wiki
```

## 3. Troubleshooting "Start request repeated too quickly"

If the service fails to start and you see "exit-code" in the logs, check for the following:

1.  **Port Conflict:** Another process may already be using port 8000. Check with:
    ```bash
    sudo lsof -i :8000
    ```
    If you find a running `python3 wiki_app.py`, kill it before starting the service.

2.  **Venv Path:** Double-check that `ExecStart` in the service file points to the absolute path of the `python3` binary *inside* your `venv`.

3.  **Permissions:** Ensure the `User` specified in the service file has read/write permissions for the application directory and the `cache/` folder.

## 4. Caddy Configuration

Add the following to your `Caddyfile` at `datawagon.org`:

```caddy
datawagon.org {
    # ... your existing config ...

    handle_path /shakespeare* {
        reverse_proxy localhost:8000
    }
}
```

## 5. Caching
The application automatically caches rendered HTML in a `cache/` directory. If you update a Markdown file in the `wiki/` folder, the app will detect the change and re-render that page on the next request.
