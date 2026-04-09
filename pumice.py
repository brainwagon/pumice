import os
import re
import yaml
import markdown
import xml.etree.ElementTree as etree
from pathlib import Path
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
import uvicorn

class WikiIndexer:
    def __init__(self, wiki_dir):
        self.wiki_dir = Path(wiki_dir)
        self.title_to_path = {}
        self.path_to_metadata = {}
        self.slug_to_path = {}
        self.refresh()

    def refresh(self):
        self.title_to_path = {}
        self.path_to_metadata = {}
        self.slug_to_path = {}
        for md_file in self.wiki_dir.rglob("*.md"):
            rel_path = md_file.relative_to(self.wiki_dir)
            slug = str(rel_path.with_suffix(""))
            self.slug_to_path[slug] = rel_path
            
            metadata = self._extract_metadata(md_file)
            title = metadata.get("title")
            if title:
                self.title_to_path[title] = rel_path
                # Also index by parts of title (e.g. Twelfth Night; or, What You Will -> Twelfth Night)
                if ";" in title:
                    self.title_to_path[title.split(";")[0].strip()] = rel_path
                if ":" in title:
                    self.title_to_path[title.split(":")[0].strip()] = rel_path
            
            # Also index by filename-based title
            file_title = rel_path.stem.replace("-", " ").title()
            if file_title not in self.title_to_path:
                self.title_to_path[file_title] = rel_path
            
            self.path_to_metadata[rel_path] = metadata

    def _extract_metadata(self, file_path):
        try:
            content = file_path.read_text()
        except Exception:
            return {"title": file_path.stem, "mtime": 0}
            
        metadata = {}
        # Try to parse frontmatter
        match = re.match(r"^---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
        if match:
            try:
                metadata = yaml.safe_load(match.group(1))
            except Exception:
                pass
        
        # If no title in frontmatter, look for H1
        if "title" not in metadata:
            h1_match = re.search(r"^#\s+(.*)$", content, re.MULTILINE)
            if h1_match:
                metadata["title"] = h1_match.group(1).strip()
        
        if "title" not in metadata:
            metadata["title"] = file_path.stem.replace("-", " ").title()
            
        metadata["mtime"] = file_path.stat().st_mtime
        return metadata

    def get_path_for_title(self, title):
        return self.title_to_path.get(title)

    def get_path_for_slug(self, slug):
        return self.slug_to_path.get(slug)

class WikiLinkExtension(markdown.extensions.Extension):
    def __init__(self, indexer, **kwargs):
        super().__init__(**kwargs)
        self.indexer = indexer

    def extendMarkdown(self, md):
        WIKILINK_RE = r"\[\[([^|\]]+)(?:\|([^\]]+))?\]\]"
        wikilink_pattern = WikiLinkPattern(WIKILINK_RE, self.indexer)
        md.inlinePatterns.register(wikilink_pattern, "wikilink", 175)

ROOT_PATH = os.getenv("WIKI_ROOT_PATH", "").rstrip("/")
WIKI_TITLE = os.getenv("WIKI_TITLE", "Wiki")

class WikiLinkPattern(markdown.inlinepatterns.Pattern):
    def __init__(self, pattern, indexer):
        super().__init__(pattern)
        self.indexer = indexer

    def handleMatch(self, m):
        title = m.group(2).strip()
        label = m.group(3).strip() if m.group(3) else title
        
        rel_path = self.indexer.get_path_for_title(title)
        if rel_path:
            url = f"{ROOT_PATH}/{str(rel_path.with_suffix(''))}"
            el = etree.Element("a")
            el.set("href", url)
            el.text = label
            return el
        else:
            el = etree.Element("span")
            el.set("class", "broken-link")
            el.text = label
            el.set("title", f"Page '{title}' not found")
            return el

def convert_markdown(content, indexer):
    md = markdown.Markdown(extensions=[
        "extra",
        "toc",
        "codehilite",
        "nl2br",
        WikiLinkExtension(indexer=indexer)
    ])
    # Remove frontmatter for rendering
    content = re.sub(r"^---\s*\n.*?\n---\s*\n", "", content, flags=re.DOTALL)
    
    # Pre-process standard markdown links to .md files
    content = re.sub(r"\]\(([^)]+)\.md\)", rf"]({ROOT_PATH}/\1)", content)

    # Convert blockquote blocks to raw HTML so each > line renders as its own line
    def replace_blockquote(m):
        lines = [l[2:] if l.startswith('> ') else l[1:] for l in m.group(0).splitlines()]
        return '<blockquote><p>' + '<br>\n'.join(lines) + '</p></blockquote>'
    content = re.sub(r"^(?:> ?.*\n?)+", replace_blockquote, content, flags=re.MULTILINE)
    
    return md.convert(content)

app = FastAPI(root_path=ROOT_PATH)
WIKI_DIR = Path(os.getenv("WIKI_DIR", "wiki"))
CACHE_DIR = Path(os.getenv("WIKI_CACHE_DIR", "cache"))
CACHE_DIR.mkdir(exist_ok=True)

indexer = WikiIndexer(WIKI_DIR)

TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{title} - {wiki_title}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 800px;
            margin: 0 auto;
            padding: 2rem;
            background-color: #f8f9fa;
        }}
        .content {{
            background: white;
            padding: 2rem;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        h1 {{ border-bottom: 2px solid #eee; padding-bottom: 0.5rem; }}
        a {{ color: #0066cc; text-decoration: none; }}
        a:hover {{ text-decoration: underline; }}
        .broken-link {{ color: #cc0000; border-bottom: 1px dashed #cc0000; cursor: help; }}
        nav {{ margin-bottom: 1rem; }}
        nav a {{ margin-right: 1rem; font-weight: bold; }}
        code {{ background: #f4f4f4; padding: 0.2rem 0.4rem; border-radius: 3px; font-family: monospace; }}
        pre {{ background: #f4f4f4; padding: 1rem; border-radius: 5px; overflow-x: auto; }}
        table {{ border-collapse: collapse; width: 100%; margin: 1rem 0; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #f2f2f2; }}
        blockquote {{ 
            margin: 1rem 0; 
            padding: 0.5rem 1.5rem; 
            border-left: 5px solid #ccc; 
            background: #f9f9f9; 
            font-style: italic;
        }}
    </style>
</head>
<body>
    <nav>
        {breadcrumb}
    </nav>
    <div class="content">
        {content}
    </div>
    <footer style="margin-top: 2rem; font-size: 0.8rem; color: #777; text-align: center;">
        Last updated: {updated} &mdash; Served from Markdown, automatically converted and cached by <a href="https://github.com/brainwagon/pumice" style="color: #999;"><em>pumice</em></a> on {converted}
    </footer>
</body>
</html>
"""

def get_directory_listing(slug: str):
    """Generate an HTML listing for a directory slug, or return None if not a directory."""
    dir_path = WIKI_DIR / slug
    if not dir_path.is_dir():
        return None
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    title = slug.split("/")[-1].replace("-", " ").title()
    items = sorted(dir_path.rglob("*.md"), key=lambda p: p.stem)
    links = []
    for md_file in items:
        rel = md_file.relative_to(WIKI_DIR)
        page_slug = str(rel.with_suffix(""))
        meta = indexer.path_to_metadata.get(rel, {})
        label = meta.get("title", rel.stem.replace("-", " ").title())
        links.append(f'<li><a href="{ROOT_PATH}/{page_slug}">{label}</a></li>')
    html = f"<h1>{title}</h1>\n<ul>\n" + "\n".join(links) + "\n</ul>"
    return html, now, now

def get_rendered_page(slug: str):
    rel_path = indexer.get_path_for_slug(slug)
    if not rel_path:
        # Try finding by title if slug doesn't match
        rel_path = indexer.get_path_for_title(slug.replace("-", " ").title())
        if not rel_path:
            listing = get_directory_listing(slug)
            if listing:
                return listing
            raise HTTPException(status_code=404, detail="Page not found")

    md_file = WIKI_DIR / rel_path
    cache_file = CACHE_DIR / (str(rel_path).replace("/", "_") + ".html")
    
    mtime = md_file.stat().st_mtime
    if cache_file.exists() and cache_file.stat().st_mtime >= mtime:
        converted = datetime.fromtimestamp(cache_file.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        return cache_file.read_text(), datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S"), converted

    # Re-render
    content = md_file.read_text()
    html_content = convert_markdown(content, indexer)

    # Store in cache
    cache_file.write_text(html_content)
    converted = datetime.fromtimestamp(cache_file.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")

    return html_content, datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S"), converted

def make_breadcrumb(path: str) -> str:
    parts = path.strip("/").split("/") if path.strip("/") else []
    crumbs = [f'<a href="{ROOT_PATH}/">{WIKI_TITLE}</a>']
    for i, part in enumerate(parts):
        href = ROOT_PATH + "/" + "/".join(parts[:i+1])
        label = part.replace("-", " ").title()
        if i < len(parts) - 1:
            crumbs.append(f'<a href="{href}">{label}</a>')
        else:
            crumbs.append(f'<span>{label}</span>')
    return " › ".join(crumbs)

@app.get("/", response_class=HTMLResponse)
async def read_index():
    html_content, updated, converted = get_rendered_page("index")
    breadcrumb = f'<a href="{ROOT_PATH}/">{WIKI_TITLE}</a>'
    return HTMLResponse(
        content=TEMPLATE.format(title="Index", wiki_title=WIKI_TITLE, root_path=ROOT_PATH, breadcrumb=breadcrumb, content=html_content, updated=updated, converted=converted),
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"}
    )

@app.get("/{path:path}", response_class=HTMLResponse)
async def read_page(path: str):
    # Remove trailing slash if present
    path = path.rstrip("/")
    html_content, updated, converted = get_rendered_page(path)

    # Try to get title from metadata
    rel_path = indexer.get_path_for_slug(path)
    metadata = indexer.path_to_metadata.get(rel_path, {})
    title = metadata.get("title", path.replace("-", " ").title())

    return HTMLResponse(
        content=TEMPLATE.format(title=title, wiki_title=WIKI_TITLE, root_path=ROOT_PATH, breadcrumb=make_breadcrumb(path), content=html_content, updated=updated, converted=converted),
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"}
    )

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
